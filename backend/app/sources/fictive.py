"""Source fictive : données en mémoire, mêmes formules que la future source réelle (débit, niveaux, indicateurs)."""

from __future__ import annotations

import heapq
import unicodedata
from collections import defaultdict
from datetime import UTC, datetime

from app.config import Settings
from app.erreurs import NonTrouve
from app.schemas.admin import IndicateursOut, SimulationOut, TrajetDevieOut
from app.schemas.auth import Utilisateur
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
from app.services import securite
from app.services.debit import LigneComptage, debit_point_comptage, debit_vehicules_par_heure
from app.services.geo import BBox, LatLon, distance_m
from app.services.indicateurs import calculer_indicateurs
from app.services.niveaux import coefficient_duree, niveau_arc
from app.sources import donnees_fictives as d
from app.sources.base import Source


def _normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFD", texte)
    return "".join(c for c in sans_accents if unicodedata.category(c) != "Mn").lower()


def _pos(lat: float, lon: float) -> Position:
    return Position(lat=lat, lon=lon)


def _dans(bbox: BBox | None, lat: float, lon: float) -> bool:
    return bbox is None or bbox.contient(LatLon(lat, lon))


def _noeud(nid: int) -> LatLon:
    lon, lat = d.NOEUDS[nid]
    return LatLon(lat, lon)


def _long_arc(arc_id: int) -> float:
    s, t = d.ARCS[arc_id]
    return distance_m(_noeud(s), _noeud(t))


class SourceFictive(Source):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._signalements: list[SignalementOut] = []
        self._comptages: list[tuple[int, int, LigneComptage, str]] = []  # (id, branche, ligne, creneau)
        self._prochain_comptage = 1
        for branche, jour, creneau, tranche, sens, type_v, nombre in d.comptages_fictifs():
            self._ajouter_comptage(branche, creneau, LigneComptage(jour, tranche, sens, type_v, nombre))
        self._comptes: dict[str, tuple[Utilisateur, str]] = {}
        self._empreinte_factice = securite.hacher_mot_de_passe("mot-de-passe-factice")
        for ident, email, mdp, role in (
            (1, settings.demo_email_gestionnaire, settings.demo_mdp_gestionnaire, Role.gestionnaire),
            (2, settings.demo_email_admin, settings.demo_mdp_admin, Role.admin),
        ):
            if mdp:  # sans mot de passe configuré, le compte n'existe pas
                self._comptes[email.lower()] = (Utilisateur(ident, email, role), securite.hacher_mot_de_passe(mdp))

    # ------------------------------------------------------------------ usager

    def lieux(self, q: str) -> list[LieuOut]:
        cle = _normaliser(q)
        trouves = [
            LieuOut(id=i, nom=nom, categorie=cat, position=_pos(lat, lon))
            for i, nom, cat, lat, lon in d.LIEUX
            if cle in _normaliser(nom)
        ]
        return trouves[: self.settings.nb_max_lieux]

    def _lignes_de_l_arret(self, arret_id: int) -> list[str]:
        return [code for code, (_, _, _, ids) in d.LIGNES.items() if arret_id in ids]

    def arrets(self, bbox: BBox | None) -> ArretsOut:
        return FeatureCollection(
            features=[
                Feature(
                    geometry=Point.de(lat, lon),
                    properties=ArretProps(id=i, nom=nom, lignes=self._lignes_de_l_arret(i)),
                )
                for i, nom, lat, lon in d.ARRETS
                if _dans(bbox, lat, lon)
            ]
        )

    def stations(self, bbox: BBox | None) -> StationsOut:
        return FeatureCollection(
            features=[
                Feature(geometry=Point.de(lat, lon), properties=StationProps(id=i, nom=nom, type=type_))
                for i, nom, type_, lat, lon in d.STATIONS
                if _dans(bbox, lat, lon)
            ]
        )

    def proches(self, pos: LatLon, type_: TypeProche, n: int) -> list[ProcheOut]:
        if type_ == TypeProche.taxi:
            candidats = [
                ProcheOut(
                    id=i, nom=nom, type=type_, distance_m=0, position=_pos(lat, lon), type_station=t
                )
                for i, nom, t, lat, lon in d.STATIONS
            ]
        else:
            candidats = [
                ProcheOut(
                    id=i, nom=nom, type=type_, distance_m=0, position=_pos(lat, lon), lignes=self._lignes_de_l_arret(i)
                )
                for i, nom, lat, lon in d.ARRETS
            ]
        for c in candidats:
            c.distance_m = round(distance_m(pos, LatLon(c.position.lat, c.position.lon)))
        return sorted(candidats, key=lambda c: c.distance_m)[:n]

    def itineraire(self, dep: LatLon, arr: LatLon, mode: Mode, creneau: Creneau) -> ItineraireOut:
        # Tracé fictif : départ -> point intermédiaire décalé -> arrivée (pas de vrai graphe en mode fictif).
        milieu = LatLon((dep.lat + arr.lat) / 2 + 0.0004, (dep.lon + arr.lon) / 2 - 0.0004)
        points = [dep, milieu, arr]
        longueur = sum(distance_m(a, b) for a, b in zip(points, points[1:]))
        if mode == Mode.pied:
            minutes = longueur / (self.settings.vitesse_pied_kmh * 1000 / 60)
        else:
            niveau_moyen = {"matin": 0.5, "soir": 0.9, "weekend": 0.1}[creneau.value]
            niveau, _ = niveau_arc(niveau_moyen * 100, None, self.settings)
            minutes = longueur / (self.settings.vitesse_voiture_kmh * 1000 / 60) * coefficient_duree(niveau, self.settings)
        return ItineraireOut(
            mode=mode,
            distance_m=round(longueur),
            duree_min=max(1, round(minutes)),
            trace=LineString(coordinates=[(round(p.lon, 6), round(p.lat, 6)) for p in points]),
        )

    def ligne(self, code: str) -> LigneOut:
        if code not in d.LIGNES:
            raise NonTrouve(f"Ligne « {code} » introuvable.")
        nom, depart, arrivee, ids = d.LIGNES[code]
        arrets = {i: (n, lat, lon) for i, n, lat, lon in d.ARRETS}
        return LigneOut(
            code=code,
            nom=nom,
            depart=depart,
            arrivee=arrivee,
            trace=MultiLineString(coordinates=[[(arrets[i][2], arrets[i][1]) for i in ids]]),
            arrets=[
                ArretLigneOut(id=i, nom=arrets[i][0], position=_pos(arrets[i][1], arrets[i][2]), ordre=rang)
                for rang, i in enumerate(ids, start=1)
            ],
        )

    # ------------------------------------------------------------------ comptages et trafic

    def _ajouter_comptage(self, branche: int, creneau: str, ligne: LigneComptage) -> int:
        ident = self._prochain_comptage
        self._prochain_comptage += 1
        self._comptages.append((ident, branche, ligne, creneau))
        return ident

    def _lignes(self, branche: int, creneau: str) -> list[LigneComptage]:
        return [l for _, b, l, c in self._comptages if b == branche and c == creneau]

    def _debit_branche(self, branche: int, creneau: str) -> float | None:
        return debit_vehicules_par_heure(self._lignes(branche, creneau), self.settings.duree_tranche_min)

    def _debit_arc(self, arc_id: int, creneau: str) -> float | None:
        # Deux branches peuvent se trouver sur le même arc : on retient le plus grand débit.
        debits = [
            v
            for bid, _, _, _, _, a in d.BRANCHES
            if a == arc_id and (v := self._debit_branche(bid, creneau)) is not None
        ]
        return max(debits) if debits else None

    def trafic(self, creneau: Creneau) -> TraficOut:
        features = []
        for arc_id, (s, t) in d.ARCS.items():
            charge = min(100.0, round(d.CHARGE_PCT[arc_id] * d.FACTEUR_CHARGE_CRENEAU[creneau.value], 1))
            debit = self._debit_arc(arc_id, creneau.value)
            niveau, source = niveau_arc(charge, debit, self.settings)
            (lon1, lat1), (lon2, lat2) = d.NOEUDS[s], d.NOEUDS[t]
            features.append(
                Feature(
                    geometry=LineString(coordinates=[(lon1, lat1), (lon2, lat2)]),
                    properties=ArcTraficProps(id=arc_id, niveau=niveau, source=source, charge_pct=charge, debit_vh=debit),
                )
            )
        return TraficOut(creneau=creneau, arcs=FeatureCollection(features=features))

    def _debit_point(self, point_id: str, creneau: str) -> float | None:
        # Sens « entrant » seulement : sinon chaque véhicule serait compté deux fois (voir services/debit.py).
        return debit_point_comptage(
            (self._lignes(bid, creneau) for bid, pid, *_ in d.BRANCHES if pid == point_id),
            self.settings.duree_tranche_min,
        )

    def points_comptage(self) -> list[PointComptageOut]:
        resultat = []
        for pid, (nom, noeud, type_carrefour, _feux, _cause, _photo) in d.POINTS_COMPTAGE.items():
            pos = _noeud(noeud)
            resultat.append(
                PointComptageOut(
                    id=pid,
                    nom=nom,
                    position=_pos(pos.lat, pos.lon),
                    type_carrefour=type_carrefour,
                    debit_vh=DebitsParCreneau(**{c.value: self._debit_point(pid, c.value) for c in Creneau}),
                )
            )
        return resultat

    def fiche_point_comptage(self, point_id: str, creneau: Creneau | None) -> FichePointOut:
        if point_id not in d.POINTS_COMPTAGE:
            raise NonTrouve(f"Point de comptage « {point_id} » introuvable.")
        nom, noeud, type_carrefour, feux, cause, photo = d.POINTS_COMPTAGE[point_id]
        pos = _noeud(noeud)
        creneaux = []
        for c in [creneau] if creneau else list(Creneau):
            branches = []
            for bid, pid, code, rue, direction, arc_id in d.BRANCHES:
                if pid != point_id:
                    continue
                vehicules: dict[str, int] = defaultdict(int)
                for ligne in self._lignes(bid, c.value):
                    vehicules[ligne.type_vehicule] += ligne.nombre
                branches.append(
                    BrancheOut(
                        id=bid, code=code, rue=rue, direction=direction, arc_id=arc_id,
                        debit_vh=self._debit_branche(bid, c.value), vehicules=dict(vehicules),
                    )
                )
            creneaux.append(FicheCreneauOut(creneau=c, debit_vh=self._debit_point(point_id, c.value), branches=branches))
        return FichePointOut(
            id=point_id, nom=nom, position=_pos(pos.lat, pos.lon), type_carrefour=type_carrefour,
            feux=feux, cause_observee=cause, photo_url=f"/photos/{photo}" if photo else None, creneaux=creneaux,
        )

    def creer_comptage(self, comptage: ComptageIn) -> ComptageOut:
        if comptage.branche not in {b[0] for b in d.BRANCHES}:
            raise NonTrouve(f"Branche {comptage.branche} introuvable.")
        ligne = LigneComptage(comptage.jour, comptage.tranche, comptage.sens.value, comptage.type, comptage.nombre)
        ident = self._ajouter_comptage(comptage.branche, comptage.creneau.value, ligne)
        return ComptageOut(id=ident, **comptage.model_dump())

    # ------------------------------------------------------------------ signalements

    def creer_signalement(self, type_: str, commentaire: str | None, photo_url: str | None, pos: LatLon) -> SignalementOut:
        s = SignalementOut(
            id=len(self._signalements) + 1,
            type=type_,
            commentaire=commentaire,
            photo_url=photo_url,
            statut=Statut.en_attente,
            cree_le=datetime.now(UTC),
            position=_pos(pos.lat, pos.lon),
        )
        self._signalements.append(s)
        return s

    def lister_signalements(self, statut: Statut | None, seulement_valides: bool) -> list[SignalementOut]:
        return [
            s for s in self._signalements
            if (statut is None or s.statut == statut) and (not seulement_valides or s.statut == Statut.valide)
        ]

    def maj_signalement(self, signalement_id: int, statut: Statut, par: Utilisateur) -> SignalementOut:
        for i, s in enumerate(self._signalements):
            if s.id == signalement_id:
                self._signalements[i] = s.model_copy(update={"statut": statut})
                return self._signalements[i]
        raise NonTrouve(f"Signalement {signalement_id} introuvable.")

    # ------------------------------------------------------------------ connexion, indicateurs, simulation

    def authentifier(self, email: str, mot_de_passe: str) -> Utilisateur | None:
        compte = self._comptes.get(email.strip().lower())
        # Toujours une vérification, même si le compte n'existe pas (temps de réponse comparable).
        empreinte = compte[1] if compte else self._empreinte_factice
        ok = securite.verifier_mot_de_passe(empreinte, mot_de_passe)
        return compte[0] if compte and ok else None

    def indicateurs(self) -> IndicateursOut:
        # Effectifs annoncés par le guide pour le vrai graphe : 4 947 nœuds, 6 988 arcs. p fictif.
        return calculer_indicateurs(v=4947, e=6988, p=1)

    def _plus_court(self, depart: int, arrivee: int, fermes: set[int]) -> tuple[float, list[int]] | None:
        """Dijkstra non orienté sur le mini-graphe fictif. Renvoie (longueur, suite de nœuds)."""
        voisins: dict[int, list[tuple[int, float]]] = defaultdict(list)
        for arc_id, (s, t) in d.ARCS.items():
            if arc_id not in fermes:
                voisins[s].append((t, _long_arc(arc_id)))
                voisins[t].append((s, _long_arc(arc_id)))
        dist = {depart: 0.0}
        prec: dict[int, int] = {}
        file = [(0.0, depart)]
        while file:
            dn, n = heapq.heappop(file)
            if n == arrivee:
                chemin = [n]
                while chemin[-1] != depart:
                    chemin.append(prec[chemin[-1]])
                return dn, chemin[::-1]
            if dn > dist.get(n, float("inf")):
                continue
            for m, w in voisins[n]:
                if dn + w < dist.get(m, float("inf")):
                    dist[m] = dn + w
                    prec[m] = n
                    heapq.heappush(file, (dn + w, m))
        return None

    def _noeuds_isoles(self, fermes: set[int]) -> list[int]:
        reste: dict[int, set[int]] = {n: set() for n in d.NOEUDS}
        for arc_id, (s, t) in d.ARCS.items():
            if arc_id not in fermes:
                reste[s].add(t)
                reste[t].add(s)
        vus: set[int] = set()
        composantes = []
        for n in d.NOEUDS:
            if n in vus:
                continue
            pile, comp = [n], set()
            while pile:
                x = pile.pop()
                if x not in comp:
                    comp.add(x)
                    pile.extend(reste[x] - comp)
            vus |= comp
            composantes.append(comp)
        plus_grande = max(composantes, key=len)
        return sorted(n for n in d.NOEUDS if n not in plus_grande)

    def simulation(self, arcs_fermes: list[int]) -> SimulationOut:
        inconnus = sorted(set(arcs_fermes) - set(d.ARCS))
        if inconnus:
            raise NonTrouve(f"Arc(s) introuvable(s) : {', '.join(map(str, inconnus))}.")
        fermes = set(arcs_fermes)
        ids = list(d.POINTS_COMPTAGE)
        paires = [(a, b) for a in ids for b in ids if a != b]  # trajets ordonnés entre points de comptage (comme la vraie base)
        devies, impossibles, analyses = [], 0, 0
        for a, b in paires:
            na, nb = d.POINTS_COMPTAGE[a][1], d.POINTS_COMPTAGE[b][1]
            normal = self._plus_court(na, nb, set())
            apres = self._plus_court(na, nb, fermes)
            if normal is None:
                continue  # aucun chemin même sans fermeture : hors analyse
            analyses += 1
            if apres is None:
                impossibles += 1
            elif round(apres[0]) != round(normal[0]):
                devies.append(
                    TrajetDevieOut(
                        origine=a, destination=b,
                        distance_normale_m=round(normal[0]), distance_deviee_m=round(apres[0]),
                        detour_m=round(apres[0]) - round(normal[0]),
                        trace=LineString(coordinates=[d.NOEUDS[n] for n in apres[1]]),
                    )
                )
        detour = round(sum(t.detour_m for t in devies) / len(devies), 1) if devies else 0.0
        return SimulationOut(
            arcs_fermes=sorted(fermes),
            nb_trajets_analyses=analyses,
            trajets_devies=devies,
            nb_trajets_impossibles=impossibles,
            detour_moyen_m=detour,
            noeuds_isoles=self._noeuds_isoles(fermes),
        )
