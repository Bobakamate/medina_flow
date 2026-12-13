"""Source réelle : PostgreSQL + PostGIS + pgRouting (psycopg 3).

Règles : requêtes toujours paramétrées (les morceaux de SQL assemblés en Python sont des constantes,
jamais des valeurs reçues) ; géométries en EPSG:4326 ; distances en mètres via le type geography.

Les 16 routes sont implémentées : lieux, arrêts, stations, stations proches (étape 2) ; itinéraire et lignes
(étape 3) ; trafic et points de comptage (étape 4) ; signalements, connexion, indicateurs, simulation et saisie
des comptages (étape 5).
"""

from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg_pool import ConnectionPool, PoolClosed, PoolTimeout

from app.config import Settings
from app.erreurs import Conflit, NonAuthentifie, NonTrouve, ServiceIndisponible
from app.schemas.commun import (
    Creneau,
    Feature,
    FeatureCollection,
    LineString,
    Mode,
    MultiLineString,
    Point,
    Position,
    Role,
    Statut,
)
from app.schemas.admin import IndicateursOut, SimulationOut, TrajetDevieOut
from app.schemas.auth import Utilisateur
from app.schemas.signalements import SignalementOut
from app.schemas.trafic import (
    ArcTraficProps,
    BrancheOut,
    ComptageIn,
    ComptageOut,
    DebitsParCreneau,
    FicheCreneauOut,
    FichePointOut,
    PointComptageOut,
    TraficOut,
)
from app.schemas.transport import (
    ArretLigneOut,
    ArretProps,
    ArretsOut,
    ItineraireOut,
    LieuOut,
    LigneOut,
    ProcheOut,
    StationProps,
    StationsOut,
    TypeProche,
)
from app.services.debit import sommer_debits_branches
from app.services.geo import BBox, LatLon
from app.services.indicateurs import calculer_indicateurs
from app.services.itineraire import assembler_trace, duree_minutes
from app.services.niveaux import coefficient_duree, niveau_arc, seuils_debit_configures
from app.services import securite
from app.sources.base import Source

log = logging.getLogger(__name__)

# Les candidats sont d'abord choisis par l'index spatial (opérateur <->, en degrés, rapide), puis reclassés
# par la vraie distance en mètres : en degrés, 1° de longitude est plus court que 1° de latitude à Tanger,
# donc l'ordre en degrés peut se tromper de quelques rangs.
_FACTEUR_CANDIDATS = 5
_MIN_CANDIDATS = 20

_ENVELOPPE = "ST_MakeEnvelope(%s, %s, %s, %s, 4326)"
_POINT = "ST_SetSRID(ST_MakePoint(%s, %s), 4326)"  # (lon, lat)

# Coûts des arcs pour pgRouting. Ces textes sont des constantes : aucune valeur reçue n'y entre.
# Voiture : sens uniques respectés (cout_inverse = -1 interdit le sens inverse), graphe orienté.
_ARCS_VOITURE = "SELECT id, source, target, cout AS cost, cout_inverse AS reverse_cost FROM arc"
# À pied : les sens sont ignorés, longueur dans les deux sens, graphe non orienté.
_ARCS_PIED = "SELECT id, source, target, long_m AS cost, long_m AS reverse_cost FROM arc"

# Géométrie de chaque arc parcouru, orientée dans le sens du trajet : pgr_dijkstra donne dans `node` le nœud
# de départ du pas ; si c'est la target de l'arc, on parcourt l'arc à l'envers et on retourne sa géométrie.
# Le dernier pas de pgr_dijkstra (edge = -1) disparaît à la jointure.
_SQL_ITINERAIRE = (
    "SELECT a.id, a.long_m, a.charge_pct, "
    "ST_AsGeoJSON(CASE WHEN r.node = a.source THEN a.geom ELSE ST_Reverse(a.geom) END) "
    "FROM pgr_dijkstra(%s::text, %s::bigint, %s::bigint, directed := {directed}) r "
    "JOIN arc a ON a.id = r.edge ORDER BY r.seq"
)

# Nœud le plus proche : candidats par l'index spatial (degrés) puis classement par la vraie distance en mètres.
_SQL_NOEUD_PROCHE = (
    "SELECT id FROM ("
    f"  SELECT id, geom FROM noeud ORDER BY geom <-> {_POINT} LIMIT 10"
    f") c ORDER BY ST_Distance(geom::geography, {_POINT}::geography), id LIMIT 1"
)

# Débit d'un arc au créneau : max des débits de ses branches (les deux sens comptés).
# Même formule que services/debit.py : somme / (couples (jour, tranche) distincts x durée de tranche) x 60.
# Paramètres : durée d'une tranche (min), créneau [, liste d'arcs].
_SQL_DEBITS_PAR_ARC = (
    "SELECT arc_id, max(debit) AS debit FROM ("
    "  SELECT b.id, b.arc_id, "
    "         sum(c.nombre)::float8 / (count(DISTINCT (c.jour, c.tranche)) * %s) * 60 AS debit "
    "  FROM branche b JOIN comptage c ON c.branche_id = b.id "
    "  WHERE c.creneau = %s{filtre_arcs} GROUP BY b.id, b.arc_id"
    ") t GROUP BY arc_id"
)
_SQL_DEBITS_ARCS = _SQL_DEBITS_PAR_ARC.format(filtre_arcs=" AND b.arc_id = ANY(%s)")

# Trafic : tous les arcs, avec leur débit compté au créneau s'il y en a un (LEFT JOIN : les autres gardent NULL).
_SQL_TRAFIC = (
    f"WITH debits AS ({_SQL_DEBITS_PAR_ARC.format(filtre_arcs='')}) "
    "SELECT a.id, a.charge_pct, d.debit, ST_AsGeoJSON(a.geom, 6) "
    "FROM arc a LEFT JOIN debits d ON d.arc_id = a.id ORDER BY a.id"
)

# Débit par branche et par créneau. {filtres} ne reçoit que des morceaux constants ; les valeurs passent en paramètres.
# Paramètres : durée d'une tranche (min) [, point] [, créneau].
_SQL_DEBITS_BRANCHES = (
    "SELECT c.branche_id, c.creneau, "
    "       sum(c.nombre)::float8 / (count(DISTINCT (c.jour, c.tranche)) * %s) * 60 "
    "FROM comptage c JOIN branche b ON b.id = c.branche_id "
    "WHERE true{filtres} GROUP BY c.branche_id, c.creneau"
)


# Signalements. La colonne photo ne garde que le nom de fichier ; l'URL (/photos/<nom>) est reconstruite à la lecture.
_COLONNES_SIGNALEMENT = "id, type, commentaire, photo, statut, cree_le, ST_Y(geom), ST_X(geom)"

# --- Simulation -------------------------------------------------------------------------------------------------------
# pgRouting prend ses requêtes sous forme de TEXTE, sans paramètres liés. Pour que les valeurs reçues (arcs fermés) ne
# soient jamais collées dans du SQL, elles passent par des réglages de session (set_config, paramétré, valables pour la
# transaction) que ces textes CONSTANTS relisent avec current_setting().
_FERMES = "string_to_array(current_setting('app.arcs_fermes'), ',')::int[]"
# Coût -1 dans les deux sens sur les arcs fermés (arc exclu par pgRouting) ; voiture : sens uniques respectés.
_ARCS_SIMULATION = (
    "SELECT id, source, target, "
    f"CASE WHEN id = ANY({_FERMES}) THEN -1 ELSE cout END AS cost, "
    f"CASE WHEN id = ANY({_FERMES}) THEN -1 ELSE cout_inverse END AS reverse_cost FROM arc"
)
# pgr_connectedComponents (graphe non orienté) exige des colonnes cost et reverse_cost : seuls les arcs comptent ici.
_ARCS_RESTANTS = f"SELECT id, source, target, 1 AS cost, 1 AS reverse_cost FROM arc WHERE NOT (id = ANY({_FERMES}))"
_TOUS_LES_ARCS = "SELECT id, source, target, 1 AS cost, 1 AS reverse_cost FROM arc"
_PAIRES_SIMULATION = (
    "SELECT o AS source, d AS target FROM unnest("
    "string_to_array(current_setting('app.origines'), ',')::int[], "
    "string_to_array(current_setting('app.destinations'), ',')::int[]) AS t(o, d)"
)
_SQL_DISTANCES_SIMULATION = (
    "SELECT r.start_vid, r.end_vid, sum(a.long_m) "
    "FROM pgr_dijkstra(%s::text, %s::text, directed := true) r JOIN arc a ON a.id = r.edge "
    "GROUP BY r.start_vid, r.end_vid"
)
_SQL_TRACES_SIMULATION = (
    "SELECT r.start_vid, r.end_vid, "
    "ST_AsGeoJSON(CASE WHEN r.node = a.source THEN a.geom ELSE ST_Reverse(a.geom) END) "
    "FROM pgr_dijkstra(%s::text, %s::text, directed := true) r JOIN arc a ON a.id = r.edge "
    "ORDER BY r.start_vid, r.end_vid, r.seq"
)

# Indicateurs : p = composantes connexes du graphe non orienté, y compris les nœuds sans aucun arc (chacun est une
# composante), que pgr_connectedComponents ne voit pas puisqu'il part des arcs.
_SQL_INDICATEURS = (
    "SELECT (SELECT count(*) FROM noeud), (SELECT count(*) FROM arc), "
    "       (SELECT count(DISTINCT component) FROM pgr_connectedComponents(%s::text)), "
    "       (SELECT count(*) FROM noeud n WHERE NOT EXISTS "
    "          (SELECT 1 FROM arc a WHERE a.source = n.id OR a.target = n.id))"
)


def _cle_naturelle(texte: str) -> list:
    """Tri « naturel » : P1, P2, P10 (et non P1, P10, P2)."""
    return [int(m) if m.isdigit() else m for m in re.split(r"(\d+)", texte)]


def _echapper_like(texte: str) -> str:
    return texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SourceBaseDeDonnees(Source):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._pool = ConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=settings.db_pool_max,
            timeout=settings.db_timeout_s,
            kwargs={"autocommit": True},
            configure=self._configurer_connexion,
            open=False,
        )
        self._unaccent: bool | None = None
        self._empreinte_factice = securite.hacher_mot_de_passe("mot-de-passe-factice")

    def ouvrir(self) -> None:
        self._pool.open(wait=False)  # l'application démarre même si la base tarde : 503 tant qu'elle est injoignable

    def fermer(self) -> None:
        self._pool.close()

    # ------------------------------------------------------------------ accès base

    def _configurer_connexion(self, conn: psycopg.Connection) -> None:
        """Délai maximal d'une requête SQL sur chaque connexion du pool (0 : illimité)."""
        ms = int(self.settings.db_requete_timeout_s * 1000)
        conn.execute("SELECT set_config('statement_timeout', %s, false)", (str(ms),))

    @contextmanager
    def _acces(self) -> Iterator[psycopg.Connection]:
        """Une connexion du pool. Les pannes de base deviennent des 503 en français ; les autres erreurs passent."""
        try:
            with self._pool.connection() as conn:
                yield conn
        except psycopg.errors.QueryCanceled as e:
            log.error("Requête annulée (délai dépassé) : %s", e)
            raise ServiceIndisponible("Le calcul a pris trop de temps et a été interrompu.") from e
        except (PoolTimeout, PoolClosed, psycopg.OperationalError) as e:
            log.error("Base de données injoignable : %s", e)
            raise ServiceIndisponible("Base de données indisponible : réessayez dans un instant.") from e

    def _lire(self, sql: str, params: tuple | list = ()) -> list[tuple[Any, ...]]:
        """Exécute une requête et renvoie toutes ses lignes (aussi pour INSERT/UPDATE ... RETURNING)."""
        with self._acces() as conn:
            return conn.execute(sql, params).fetchall()

    def _extension_unaccent(self) -> bool:
        """La recherche de lieux ignore les accents si l'extension « unaccent » est installée (sinon, accents significatifs)."""
        if self._unaccent is None:
            ligne = self._lire("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'unaccent')")[0]
            self._unaccent = bool(ligne[0])
            if not self._unaccent:
                log.warning("Extension PostgreSQL « unaccent » absente : la recherche de lieux tient compte des accents.")
        return self._unaccent

    # ------------------------------------------------------------------ usager

    def lieux(self, q: str) -> list[LieuOut]:
        nom, motif = ("unaccent(nom)", "unaccent(%s)") if self._extension_unaccent() else ("nom", "%s")
        sql = (
            f"SELECT id, nom, COALESCE(categorie, ''), ST_Y(geom), ST_X(geom) FROM lieu "
            f"WHERE {nom} ILIKE {motif} "
            f"ORDER BY ({nom} ILIKE {motif}) DESC, nom, id LIMIT %s"  # les noms qui commencent par q d'abord
        )
        q = _echapper_like(q)
        lignes = self._lire(sql, (f"%{q}%", f"{q}%", self.settings.nb_max_lieux))
        return [LieuOut(id=i, nom=n, categorie=c, position=Position(lat=lat, lon=lon)) for i, n, c, lat, lon in lignes]

    def arrets(self, bbox: BBox | None) -> ArretsOut:
        filtre, params = ("", []) if bbox is None else (f"WHERE a.geom && {_ENVELOPPE}", list(bbox))
        sql = (
            "SELECT a.id, a.nom, ST_X(a.geom), ST_Y(a.geom), "
            "COALESCE(array_agg(l.code ORDER BY l.code) FILTER (WHERE l.code IS NOT NULL), '{}') "
            "FROM arret_bus a "
            "LEFT JOIN ligne_arret la ON la.arret_id = a.id "
            "LEFT JOIN ligne_bus l ON l.id = la.ligne_id "
            f"{filtre} GROUP BY a.id, a.nom, a.geom ORDER BY a.id"
        )
        return FeatureCollection(
            features=[
                Feature(geometry=Point(coordinates=(lon, lat)), properties=ArretProps(id=i, nom=n, lignes=lignes))
                for i, n, lon, lat, lignes in self._lire(sql, params)
            ]
        )

    def stations(self, bbox: BBox | None) -> StationsOut:
        filtre, params = ("", []) if bbox is None else (f"WHERE geom && {_ENVELOPPE}", list(bbox))
        sql = f"SELECT id, nom, type, ST_X(geom), ST_Y(geom) FROM station_taxi {filtre} ORDER BY id"
        return FeatureCollection(
            features=[
                Feature(geometry=Point(coordinates=(lon, lat)), properties=StationProps(id=i, nom=n, type=t))
                for i, n, t, lon, lat in self._lire(sql, params)
            ]
        )

    def proches(self, pos: LatLon, type_: TypeProche, n: int) -> list[ProcheOut]:
        candidats = max(n * _FACTEUR_CANDIDATS, _MIN_CANDIDATS)
        # Le point de référence apparaît deux fois dans la requête (distance, puis tri) : (lon, lat) à chaque fois.
        point = (pos.lon, pos.lat)
        if type_ == TypeProche.taxi:
            sql = (
                "SELECT id, nom, type, ST_Y(geom), ST_X(geom), distance_m FROM ("
                f"  SELECT id, nom, type, geom, ST_Distance(geom::geography, {_POINT}::geography) AS distance_m"
                f"  FROM station_taxi ORDER BY geom <-> {_POINT} LIMIT %s"
                ") c ORDER BY distance_m, id LIMIT %s"
            )
            lignes = self._lire(sql, (*point, *point, candidats, n))
            return [
                ProcheOut(
                    id=i, nom=nom, type=type_, distance_m=round(d), position=Position(lat=lat, lon=lon), type_station=t
                )
                for i, nom, t, lat, lon, d in lignes
            ]
        sql = (
            "SELECT c.id, c.nom, ST_Y(c.geom), ST_X(c.geom), c.distance_m, "
            "COALESCE(array_agg(l.code ORDER BY l.code) FILTER (WHERE l.code IS NOT NULL), '{}') FROM ("
            f"  SELECT id, nom, geom, ST_Distance(geom::geography, {_POINT}::geography) AS distance_m"
            f"  FROM arret_bus ORDER BY geom <-> {_POINT} LIMIT %s"
            ") c "
            "LEFT JOIN ligne_arret la ON la.arret_id = c.id "
            "LEFT JOIN ligne_bus l ON l.id = la.ligne_id "
            "GROUP BY c.id, c.nom, c.geom, c.distance_m ORDER BY c.distance_m, c.id LIMIT %s"
        )
        lignes = self._lire(sql, (*point, *point, candidats, n))
        return [
            ProcheOut(id=i, nom=nom, type=type_, distance_m=round(d), position=Position(lat=lat, lon=lon), lignes=codes)
            for i, nom, lat, lon, d, codes in lignes
        ]

    # ------------------------------------------------------------------ itinéraire

    def _noeud_le_plus_proche(self, pos: LatLon) -> int:
        point = (pos.lon, pos.lat)
        lignes = self._lire(_SQL_NOEUD_PROCHE, (*point, *point))
        if not lignes:
            raise NonTrouve("Aucun nœud du réseau : impossible de calculer un itinéraire.")
        return lignes[0][0]

    def _debits_arcs(self, creneau: Creneau, arc_ids: list[int]) -> dict[int, float]:
        lignes = self._lire(_SQL_DEBITS_ARCS, (self.settings.duree_tranche_min, creneau.value, arc_ids))
        return {arc: round(debit, 1) for arc, debit in lignes if debit is not None}

    def itineraire(self, dep: LatLon, arr: LatLon, mode: Mode, creneau: Creneau) -> ItineraireOut:
        depart, arrivee = self._noeud_le_plus_proche(dep), self._noeud_le_plus_proche(arr)

        if depart == arrivee:
            # Même nœud : trajet nul. Un tracé GeoJSON a besoin de deux points, on répète donc le nœud.
            lon, lat = self._lire(
                "SELECT ST_X(geom), ST_Y(geom) FROM noeud WHERE id = %s", (depart,)
            )[0]
            return ItineraireOut(mode=mode, distance_m=0, duree_min=1, trace=LineString(coordinates=[(lon, lat), (lon, lat)]))

        voiture = mode == Mode.voiture
        sql = _SQL_ITINERAIRE.format(directed="true" if voiture else "false")
        lignes = self._lire(sql, (_ARCS_VOITURE if voiture else _ARCS_PIED, depart, arrivee))
        if not lignes:
            raise NonTrouve(
                "Aucun itinéraire " + ("en voiture" if voiture else "à pied") + " entre ces deux positions."
            )

        arcs = [(arc_id, long_m, charge) for arc_id, long_m, charge, _ in lignes]
        trace = assembler_trace(json.loads(geojson)["coordinates"] for *_, geojson in lignes)
        distance = sum(long_m for _, long_m, _ in arcs)

        if voiture:
            minutes = duree_minutes(self._troncons_voiture(arcs, creneau), self.settings.vitesse_voiture_kmh)
        else:
            minutes = duree_minutes([(distance, 1.0)], self.settings.vitesse_pied_kmh)
        return ItineraireOut(
            mode=mode, distance_m=round(distance), duree_min=max(1, round(minutes)), trace=LineString(coordinates=trace)
        )

    def _troncons_voiture(self, arcs: list[tuple[int, float, float | None]], creneau: Creneau) -> list[tuple[float, float]]:
        """(longueur, coefficient d'allongement) de chaque arc. Niveau : débit compté du créneau si les seuils de
        débit sont configurés et que l'arc est compté, sinon charge_pct (pas de notion de créneau dans charge_pct)."""
        debits = self._debits_arcs(creneau, [a for a, _, _ in arcs]) if seuils_debit_configures(self.settings) else {}
        troncons = []
        for arc_id, long_m, charge in arcs:
            try:
                niveau, _ = niveau_arc(charge, debits.get(arc_id), self.settings)
                coef = coefficient_duree(niveau, self.settings)
            except ValueError:  # ni charge ni débit connus pour cet arc : pas d'allongement
                coef = 1.0
            troncons.append((long_m, coef))
        return troncons

    # ------------------------------------------------------------------ trafic

    def trafic(self, creneau: Creneau) -> TraficOut:
        """Niveau de chaque arc : débit compté du créneau si les seuils de débit sont configurés et que l'arc est compté,
        sinon charge_pct (qui ne dépend pas du créneau). Un arc sans charge_pct ni débit exploitable est omis."""
        lignes = self._lire(_SQL_TRAFIC, (self.settings.duree_tranche_min, creneau.value))
        features = []
        for arc_id, charge, debit, geojson in lignes:
            debit = round(debit, 1) if debit is not None else None
            try:
                niveau, source = niveau_arc(charge, debit, self.settings)
            except ValueError:
                continue
            features.append(
                Feature(
                    geometry=LineString(coordinates=json.loads(geojson)["coordinates"]),
                    properties=ArcTraficProps(
                        id=arc_id, niveau=niveau, source=source,
                        charge_pct=float(charge) if charge is not None else None, debit_vh=debit,
                    ),
                )
            )
        return TraficOut(creneau=creneau, arcs=FeatureCollection(features=features))

    # ------------------------------------------------------------------ points de comptage

    def _debits_branches(
        self, entrant_seulement: bool, point_id: str | None = None, creneau: Creneau | None = None
    ) -> dict[tuple[int, str], float]:
        """{(branche, créneau): véhicules/heure}. Les branches sans comptage n'ont pas d'entrée."""
        filtres, params = "", [self.settings.duree_tranche_min]
        if entrant_seulement:
            filtres += " AND c.sens = 'entrant'"
        if point_id is not None:
            filtres += " AND b.point_id = %s"
            params.append(point_id)
        if creneau is not None:
            filtres += " AND c.creneau = %s"
            params.append(creneau.value)
        lignes = self._lire(_SQL_DEBITS_BRANCHES.format(filtres=filtres), params)
        return {(branche, c): round(debit, 1) for branche, c, debit in lignes}

    def points_comptage(self) -> list[PointComptageOut]:
        points = self._lire("SELECT id, nom, ST_Y(geom), ST_X(geom), type_carrefour FROM point_comptage")
        branches: dict[str, list[int]] = {}
        for branche_id, point_id in self._lire("SELECT id, point_id FROM branche"):
            branches.setdefault(point_id, []).append(branche_id)
        entrants = self._debits_branches(entrant_seulement=True)  # le point ne compte que le sens « entrant »
        resultat = []
        for pid, nom, lat, lon, type_carrefour in sorted(points, key=lambda p: _cle_naturelle(p[0])):
            debits = {
                c.value: sommer_debits_branches(entrants.get((b, c.value)) for b in branches.get(pid, []))
                for c in Creneau
            }
            resultat.append(
                PointComptageOut(
                    id=pid, nom=nom or "", position=Position(lat=lat, lon=lon), type_carrefour=type_carrefour,
                    debit_vh=DebitsParCreneau(**debits),
                )
            )
        return resultat

    def fiche_point_comptage(self, point_id: str, creneau: Creneau | None) -> FichePointOut:
        points = self._lire(
            "SELECT id, nom, ST_Y(geom), ST_X(geom), type_carrefour, feux, cause_observee, photo "
            "FROM point_comptage WHERE id = %s",
            (point_id,),
        )
        if not points:
            raise NonTrouve(f"Point de comptage « {point_id} » introuvable.")
        pid, nom, lat, lon, type_carrefour, feux, cause, photo = points[0]
        branches = self._lire(
            "SELECT id, code, COALESCE(rue, ''), COALESCE(direction, ''), arc_id FROM branche WHERE point_id = %s ORDER BY id",
            (pid,),
        )
        deux_sens = self._debits_branches(entrant_seulement=False, point_id=pid, creneau=creneau)
        entrants = self._debits_branches(entrant_seulement=True, point_id=pid, creneau=creneau)

        filtre, params = ("", [pid]) if creneau is None else (" AND c.creneau = %s", [pid, creneau.value])
        vehicules: dict[tuple[int, str], dict[str, int]] = {}
        for branche, c, type_v, total in self._lire(
            "SELECT c.branche_id, c.creneau, c.type_vehicule, sum(c.nombre) FROM comptage c "
            f"JOIN branche b ON b.id = c.branche_id WHERE b.point_id = %s{filtre} "
            "GROUP BY c.branche_id, c.creneau, c.type_vehicule ORDER BY c.type_vehicule",
            params,
        ):
            vehicules.setdefault((branche, c), {})[type_v] = int(total)

        creneaux = []
        for c in [creneau] if creneau else list(Creneau):
            creneaux.append(
                FicheCreneauOut(
                    creneau=c,
                    debit_vh=sommer_debits_branches(entrants.get((b[0], c.value)) for b in branches),
                    branches=[
                        BrancheOut(
                            id=b_id, code=code, rue=rue, direction=direction, arc_id=arc_id,
                            debit_vh=deux_sens.get((b_id, c.value)), vehicules=vehicules.get((b_id, c.value), {}),
                        )
                        for b_id, code, rue, direction, arc_id in branches
                    ],
                )
            )
        return FichePointOut(
            id=pid, nom=nom or "", position=Position(lat=lat, lon=lon), type_carrefour=type_carrefour, feux=feux,
            cause_observee=cause, photo_url=f"/photos/{photo}" if photo else None, creneaux=creneaux,
        )

    # ------------------------------------------------------------------ lignes de bus

    def ligne(self, code: str) -> LigneOut:
        lignes = self._lire(
            "SELECT id, code, nom, COALESCE(depart, ''), COALESCE(arrivee, ''), ST_AsGeoJSON(geom), "
            "GeometryType(ST_LineMerge(geom)) FROM ligne_bus WHERE code = %s",
            (code,),
        )
        if not lignes:
            raise NonTrouve(f"Ligne « {code} » introuvable.")
        ligne_id, code, nom, depart, arrivee, geojson, type_fusion = lignes[0]
        trace = MultiLineString(coordinates=json.loads(geojson)["coordinates"] if geojson else [])

        # Position de chaque arrêt le long du tracé, seulement si le tracé se fusionne en une seule ligne.
        arrets = self._lire(
            "SELECT a.id, a.nom, ST_Y(a.geom), ST_X(a.geom), "
            "  CASE WHEN %s THEN ST_LineLocatePoint("
            "    (SELECT ST_LineMerge(geom) FROM ligne_bus WHERE id = %s), a.geom) END "
            "FROM ligne_arret la JOIN arret_bus a ON a.id = la.arret_id "
            "WHERE la.ligne_id = %s ORDER BY 5, a.id",
            (type_fusion == "LINESTRING", ligne_id, ligne_id),
        )
        ordonne = type_fusion == "LINESTRING"
        return LigneOut(
            code=code, nom=nom, depart=depart, arrivee=arrivee, trace=trace,
            arrets=[
                ArretLigneOut(id=i, nom=n, position=Position(lat=lat, lon=lon), ordre=rang if ordonne else None)
                for rang, (i, n, lat, lon, _) in enumerate(arrets, start=1)
            ],
        )

    # ------------------------------------------------------------------ signalements

    @staticmethod
    def _signalement(ligne: tuple[Any, ...]) -> SignalementOut:
        ident, type_, commentaire, photo, statut, cree_le, lat, lon = ligne
        return SignalementOut(
            id=ident, type=type_, commentaire=commentaire, photo_url=f"/photos/{photo}" if photo else None,
            statut=Statut(statut), cree_le=cree_le, position=Position(lat=lat, lon=lon),
        )

    def creer_signalement(self, type_: str, commentaire: str | None, photo_url: str | None, pos: LatLon) -> SignalementOut:
        photo = photo_url.removeprefix("/photos/") if photo_url else None
        lignes = self._lire(
            "INSERT INTO signalement (type, commentaire, photo, statut, geom) "
            "VALUES (%s, %s, %s, 'en_attente', ST_SetSRID(ST_MakePoint(%s, %s), 4326)) "
            f"RETURNING {_COLONNES_SIGNALEMENT}",
            (type_, commentaire, photo, pos.lon, pos.lat),
        )
        return self._signalement(lignes[0])

    def lister_signalements(self, statut: Statut | None, seulement_valides: bool) -> list[SignalementOut]:
        filtres, params = "", []
        if seulement_valides:  # sans jeton : seulement les validés, quel que soit le statut demandé
            filtres += " AND statut = 'valide'"
        if statut is not None:
            filtres += " AND statut = %s"
            params.append(statut.value)
        lignes = self._lire(f"SELECT {_COLONNES_SIGNALEMENT} FROM signalement WHERE true{filtres} ORDER BY id", params)
        return [self._signalement(ligne) for ligne in lignes]

    def maj_signalement(self, signalement_id: int, statut: Statut, par: Utilisateur) -> SignalementOut:
        """Valide ou refuse ; valide_par garde l'auteur de la décision, dans les deux cas."""
        try:
            lignes = self._lire(
                f"UPDATE signalement SET statut = %s, valide_par = %s WHERE id = %s RETURNING {_COLONNES_SIGNALEMENT}",
                (statut.value, par.id, signalement_id),
            )
        except psycopg.errors.ForeignKeyViolation:
            raise NonAuthentifie("Compte introuvable : reconnectez-vous.") from None
        if not lignes:
            raise NonTrouve(f"Signalement {signalement_id} introuvable.")
        return self._signalement(lignes[0])

    # ------------------------------------------------------------------ connexion

    def authentifier(self, email: str, mot_de_passe: str) -> Utilisateur | None:
        lignes = self._lire(
            "SELECT id, email, mot_de_passe_hash, role FROM utilisateur WHERE lower(email) = lower(%s) "
            "ORDER BY (email = %s) DESC, id LIMIT 1",
            (email.strip(), email.strip()),
        )
        # Toujours une vérification, même sans compte (temps de réponse comparable : pas de fuite sur l'existence).
        empreinte = lignes[0][2] if lignes else self._empreinte_factice
        ok = securite.verifier_mot_de_passe(empreinte, mot_de_passe)
        if not lignes or not ok:
            return None
        try:
            return Utilisateur(id=lignes[0][0], email=lignes[0][1], role=Role(lignes[0][3]))
        except ValueError:  # rôle inconnu en base : pas d'accès
            log.error("Compte %s : rôle inconnu en base, connexion refusée.", lignes[0][0])
            return None

    # ------------------------------------------------------------------ indicateurs

    def indicateurs(self) -> IndicateursOut:
        v, e, composantes, sans_arc = self._lire(_SQL_INDICATEURS, (_TOUS_LES_ARCS,))[0]
        try:
            return calculer_indicateurs(v=v, e=e, p=composantes + sans_arc)
        except ValueError as err:
            raise Conflit(f"Graphe trop petit pour calculer les indicateurs ({v} nœuds).") from err

    # ------------------------------------------------------------------ simulation

    def _noeud_du_point(self, noeud_id: int | None, lat: float, lon: float) -> int:
        return noeud_id if noeud_id is not None else self._noeud_le_plus_proche(LatLon(lat, lon))

    def simulation(self, arcs_fermes: list[int]) -> SimulationOut:
        """Plus courts chemins en voiture (sens uniques respectés) entre les points de comptage, avant et après fermeture.

        Les arcs fermés reçoivent un coût de -1 dans les deux sens. Une paire est analysée si elle a un chemin en
        situation normale ; elle est déviée si sa longueur change, impossible si elle n'a plus de chemin.
        Nœuds isolés = nœuds hors de la plus grande composante connexe (non orientée) une fois les arcs fermés.
        """
        fermes = sorted({int(a) for a in arcs_fermes})
        inconnus = sorted(set(fermes) - {r[0] for r in self._lire("SELECT id FROM arc WHERE id = ANY(%s)", (fermes,))})
        if inconnus:
            raise NonTrouve(f"Arc(s) introuvable(s) : {', '.join(map(str, inconnus))}.")

        points = sorted(
            self._lire("SELECT id, noeud_id, ST_Y(geom), ST_X(geom) FROM point_comptage"), key=lambda p: _cle_naturelle(p[0])
        )
        noeud_de = {pid: self._noeud_du_point(noeud, lat, lon) for pid, noeud, lat, lon in points}
        trajets = [(a, b) for a in noeud_de for b in noeud_de if a != b and noeud_de[a] != noeud_de[b]]  # ordonnés
        paires_noeuds = sorted({(noeud_de[a], noeud_de[b]) for a, b in trajets})

        def regler(conn, **valeurs: list[int]) -> None:
            for nom, liste in valeurs.items():
                conn.execute("SELECT set_config(%s, %s, true)", (f"app.{nom}", ",".join(map(str, liste))))

        def distances(conn, paires: list[tuple[int, int]], arcs: list[int]) -> dict[tuple[int, int], float]:
            regler(conn, arcs_fermes=arcs, origines=[o for o, _ in paires], destinations=[d for _, d in paires])
            lignes = conn.execute(_SQL_DISTANCES_SIMULATION, (_ARCS_SIMULATION, _PAIRES_SIMULATION)).fetchall()
            return {(o, d): float(m) for o, d, m in lignes}

        with self._acces() as conn, conn.transaction():  # une seule photographie de la base pour tous les calculs
            normales = distances(conn, paires_noeuds, [])
            apres = distances(conn, paires_noeuds, fermes)
            deviees = [p for p, d in normales.items() if p in apres and round(apres[p]) != round(d)]
            traces: dict[tuple[int, int], list] = defaultdict(list)
            if deviees:
                regler(conn, arcs_fermes=fermes, origines=[o for o, _ in deviees], destinations=[d for _, d in deviees])
                for o, d, geojson in conn.execute(_SQL_TRACES_SIMULATION, (_ARCS_SIMULATION, _PAIRES_SIMULATION)).fetchall():
                    traces[(o, d)].append(json.loads(geojson)["coordinates"])
            regler(conn, arcs_fermes=fermes)
            composantes = conn.execute("SELECT component, node FROM pgr_connectedComponents(%s::text)", (_ARCS_RESTANTS,)).fetchall()
            tous_les_noeuds = {r[0] for r in conn.execute("SELECT id FROM noeud").fetchall()}

        trajets_devies, impossibles, analyses = [], 0, 0
        for a, b in trajets:
            paire = (noeud_de[a], noeud_de[b])
            if paire not in normales:
                continue  # aucun chemin même sans fermeture : hors analyse
            analyses += 1
            if paire not in apres:
                impossibles += 1
            elif paire in traces:
                normale, deviee = round(normales[paire]), round(apres[paire])
                trajets_devies.append(
                    TrajetDevieOut(
                        origine=a, destination=b, distance_normale_m=normale, distance_deviee_m=deviee, detour_m=deviee - normale,
                        trace=LineString(coordinates=assembler_trace(traces[paire])),
                    )
                )
        detour = round(sum(t.detour_m for t in trajets_devies) / len(trajets_devies), 1) if trajets_devies else 0.0
        return SimulationOut(
            arcs_fermes=fermes, nb_trajets_analyses=analyses, trajets_devies=trajets_devies,
            nb_trajets_impossibles=impossibles, detour_moyen_m=detour,
            noeuds_isoles=self._noeuds_isoles(composantes, tous_les_noeuds),
        )

    @staticmethod
    def _noeuds_isoles(composantes: list[tuple[int, int]], tous_les_noeuds: set[int]) -> list[int]:
        groupes: dict[int, set[int]] = defaultdict(set)
        for composante, noeud in composantes:
            groupes[composante].add(noeud)
        groupes_listes = list(groupes.values()) + [{n} for n in tous_les_noeuds - {n for g in groupes.values() for n in g}]
        if not groupes_listes:
            return []
        plus_grande = max(groupes_listes, key=lambda g: (len(g), -min(g)))  # à taille égale : celle du plus petit id
        return sorted(tous_les_noeuds - plus_grande)

    # ------------------------------------------------------------------ comptages

    def creer_comptage(self, comptage: ComptageIn) -> ComptageOut:
        try:
            lignes = self._lire(
                "INSERT INTO comptage (branche_id, jour, creneau, tranche, sens, type_vehicule, nombre) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (comptage.branche, comptage.jour, comptage.creneau.value, comptage.tranche, comptage.sens.value,
                 comptage.type, comptage.nombre),
            )
        except psycopg.errors.ForeignKeyViolation:
            raise NonTrouve(f"Branche {comptage.branche} introuvable.") from None
        return ComptageOut(id=lignes[0][0], **comptage.model_dump())
