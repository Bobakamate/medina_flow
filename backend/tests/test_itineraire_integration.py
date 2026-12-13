"""Itinéraire (pgr_dijkstra) et lignes de bus, sur le graphe fictif de tests/graphe_test.py. Ignorés sans TEST_DATABASE_URL."""

import json
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.erreurs import NonTrouve
from app.main import create_app
from app.schemas.commun import Creneau, Mode
from app.services.geo import LatLon
from app.sources.base_de_donnees import SourceBaseDeDonnees
from tests.conftest import SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST, SEUILS_DEBIT_DE_TEST
from tests.graphe_test import A, B, C, D, E, F, GRAPHE, H, MILIEU_105, _ll
from tests.outils_base import schema_temporaire

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL non défini : tests d'intégration ignorés")

LIGNES = """
INSERT INTO arret_bus (id, nom, geom) VALUES
  (1, 'Milieu', ST_SetSRID(ST_MakePoint(-5.88, 35.80), 4326)),
  (2, 'Fin',    ST_SetSRID(ST_MakePoint(-5.86, 35.80), 4326)),
  (3, 'Début',  ST_SetSRID(ST_MakePoint(-5.90, 35.80), 4326)),
  (4, 'Isolé',  ST_SetSRID(ST_MakePoint(-5.76, 35.72), 4326));
INSERT INTO ligne_bus (id, code, nom, depart, arrivee, geom) VALUES
  (1, 'X1', 'Fusionnable',  'Début', 'Fin', ST_GeomFromText('MULTILINESTRING((-5.90 35.80, -5.88 35.80), (-5.88 35.80, -5.86 35.80))', 4326)),
  (2, 'X2', 'Deux morceaux', 'a', 'b',     ST_GeomFromText('MULTILINESTRING((-5.90 35.80, -5.88 35.80), (-5.76 35.72, -5.74 35.72))', 4326)),
  (3, 'X3', 'Sans tracé',   'a', 'b',      NULL),
  (4, 'X4', 'Sans arrêt',   'a', 'b',      ST_GeomFromText('MULTILINESTRING((-5.90 35.80, -5.88 35.80))', 4326));
INSERT INTO ligne_arret (ligne_id, arret_id) VALUES (1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (2, 4), (3, 1), (3, 2);
"""


@pytest.fixture(scope="module")
def conninfo():
    with schema_temporaire(URL, GRAPHE, LIGNES) as c:
        yield c


def _settings(conninfo, tmp_path, **autres):
    return Settings(
        _env_file=None, mode_fictif=False, jwt_secret="x" * 40, database_url=conninfo,
        photos_dossier=str(tmp_path / "photos"), **autres,
    )


def _source(conninfo, tmp_path, **autres):
    s = SourceBaseDeDonnees(_settings(conninfo, tmp_path, **autres))
    s.ouvrir()
    return s


@pytest.fixture(scope="module")
def source(conninfo, tmp_path_factory):
    s = _source(conninfo, tmp_path_factory.mktemp("s"))
    yield s
    s.fermer()


@pytest.fixture(scope="module")
def L(conninfo):
    """Longueur de chaque arc, telle que PostGIS la calcule."""
    with psycopg.connect(conninfo) as c:
        return dict(c.execute("SELECT id, long_m FROM arc").fetchall())


def _coords(itineraire):
    return [tuple(p) for p in itineraire.trace.coordinates]


# --------------------------------------------------------------------- sens unique

def test_voiture_respecte_le_sens_unique(source, L):
    # D -> E : le sens autorisé de 105, trajet direct.
    direct = source.itineraire(_ll(D), _ll(E), Mode.voiture, Creneau.matin)
    assert direct.distance_m == round(L[105])
    # E -> D : 105 est interdit dans ce sens, il faut contourner par 104, 101, 103.
    retour = source.itineraire(_ll(E), _ll(D), Mode.voiture, Creneau.matin)
    assert retour.distance_m == round(L[104] + L[101] + L[103])
    assert retour.distance_m > 2 * direct.distance_m
    assert MILIEU_105 not in _coords(retour)  # le tracé ne passe pas par l'arc interdit


def test_a_pied_ignore_le_sens_unique(source, L):
    retour = source.itineraire(_ll(E), _ll(D), Mode.pied, Creneau.matin)
    assert retour.distance_m == round(L[105])  # à pied, 105 se prend dans les deux sens
    assert MILIEU_105 in _coords(retour)


def test_voiture_dans_le_sens_permis_de_l_impasse_a_pied_dans_les_deux(source):
    assert source.itineraire(_ll(A), _ll(H), Mode.voiture, Creneau.matin).distance_m > 0   # A -> H permis
    assert source.itineraire(_ll(H), _ll(A), Mode.pied, Creneau.matin).distance_m > 0      # H -> A à pied


# --------------------------------------------------------------------- tracé continu, arcs parcourus à l'envers

def test_trace_continu_arc_parcouru_de_target_vers_source(source):
    # À pied, E -> D prend 105 de sa target (E) vers sa source (D) : la géométrie doit être retournée.
    trace = _coords(source.itineraire(_ll(E), _ll(D), Mode.pied, Creneau.matin))
    assert trace == [E, MILIEU_105, D]  # et non [D, milieu, E]
    # Même arc dans son sens naturel : D -> E.
    assert _coords(source.itineraire(_ll(D), _ll(E), Mode.pied, Creneau.matin)) == [D, MILIEU_105, E]


def test_trace_continu_plusieurs_arcs_sans_doublon_aux_jonctions(source):
    # E -> B (104 à l'envers) puis B -> C (102 à l'endroit) : le nœud B n'apparaît qu'une fois.
    assert _coords(source.itineraire(_ll(E), _ll(C), Mode.voiture, Creneau.matin)) == [E, B, C]
    # C -> B (102 à l'envers), B -> A (101 à l'envers), A -> D (103 à l'endroit).
    assert _coords(source.itineraire(_ll(C), _ll(D), Mode.pied, Creneau.matin)) == [C, B, A, D]


def test_trace_commence_et_finit_aux_noeuds_les_plus_proches(source):
    decale = LatLon(E[1] + 0.0003, E[0] + 0.0002)  # un peu à côté du nœud E
    trace = _coords(source.itineraire(decale, _ll(C), Mode.voiture, Creneau.matin))
    assert trace[0] == E and trace[-1] == C


def test_meme_noeud_donne_un_trajet_nul(source):
    proche = LatLon(E[1] + 0.0001, E[0])
    r = source.itineraire(_ll(E), proche, Mode.pied, Creneau.matin)
    assert (r.distance_m, r.duree_min) == (0, 1) and _coords(r) == [E, E]


# --------------------------------------------------------------------- 404

@pytest.mark.parametrize("mode", [Mode.pied, Mode.voiture])
def test_aucun_chemin_vers_une_ile_donne_404(source, mode):
    with pytest.raises(NonTrouve, match="Aucun itinéraire"):
        source.itineraire(_ll(A), _ll(F), mode, Creneau.matin)


def test_aucun_chemin_a_cause_du_sens_unique_donne_404_en_voiture_seulement(source):
    with pytest.raises(NonTrouve, match="en voiture"):
        source.itineraire(_ll(H), _ll(A), Mode.voiture, Creneau.matin)  # 107 ne se prend que de A vers H
    assert source.itineraire(_ll(H), _ll(A), Mode.pied, Creneau.matin).distance_m > 0


def test_http_404_en_francais_et_200(conninfo, tmp_path, L):
    with TestClient(create_app(_settings(conninfo, tmp_path))) as c:
        def appeler(dep, arr, mode):
            return c.get("/api/itineraire", params={"dep": f"{dep[1]},{dep[0]}", "arr": f"{arr[1]},{arr[0]}", "mode": mode})

        ile = appeler(A, F, "voiture")
        assert ile.status_code == 404 and ile.json() == {"detail": "Aucun itinéraire en voiture entre ces deux positions."}
        assert appeler(A, F, "pied").json() == {"detail": "Aucun itinéraire à pied entre ces deux positions."}
        assert appeler(H, A, "voiture").status_code == 404

        ok = appeler(E, D, "pied")
        assert ok.status_code == 200
        corps = ok.json()
        assert set(corps) == {"mode", "distance_m", "duree_min", "trace"} and corps["distance_m"] == round(L[105])
        assert corps["trace"] == {"type": "LineString", "coordinates": [list(E), list(MILIEU_105), list(D)]}  # lon, lat
        assert c.get("/api/itineraire", params={"dep": "48.85,2.35", "arr": f"{D[1]},{D[0]}", "mode": "pied"}).status_code == 422


# --------------------------------------------------------------------- durées

def test_duree_a_pied_5_kmh(source, L):
    r = source.itineraire(_ll(E), _ll(D), Mode.pied, Creneau.matin)
    assert r.duree_min == round(L[105] / (5000 / 60))


def test_duree_voiture_allongee_sur_les_arcs_charges(source, L):
    # E -> C : arc 104 (charge_pct 80 : très chargé, x1,5) puis arc 102 (50 : chargé, x1,25), à 20 km/h.
    r = source.itineraire(_ll(E), _ll(C), Mode.voiture, Creneau.matin)
    attendu = (L[104] * 1.5 + L[102] * 1.25) / (20000 / 60)
    assert r.duree_min == round(attendu)
    assert r.distance_m == round(L[104] + L[102])
    # Sans allongement, la durée serait nettement plus courte.
    assert r.duree_min > round((L[104] + L[102]) / (20000 / 60))


def test_creneau_sans_effet_tant_que_les_seuils_de_debit_manquent(source, L):
    matin = source.itineraire(_ll(A), _ll(B), Mode.voiture, Creneau.matin)
    soir = source.itineraire(_ll(A), _ll(B), Mode.voiture, Creneau.soir)
    assert matin == soir
    assert matin.duree_min == round(L[101] / (20000 / 60))  # arc 101 : charge_pct 20, fluide


def test_creneau_utilise_le_debit_compte_quand_les_seuils_sont_configures(conninfo, tmp_path, L):
    s = _source(conninfo, tmp_path, **SEUILS_DEBIT_DE_TEST)
    try:
        assert s._debits_arcs(Creneau.matin, [101, 102]) == {101: 600.0}  # 450 véhicules / 45 min x 60
        matin = s.itineraire(_ll(A), _ll(B), Mode.voiture, Creneau.matin)
        soir = s.itineraire(_ll(A), _ll(B), Mode.voiture, Creneau.soir)
        base = L[101] / (20000 / 60)
        assert 600.0 > SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST
        assert matin.duree_min == round(base * 1.5)   # 600 véh/h au-dessus du seuil de test : très chargé
        assert soir.duree_min == round(base)          # aucun comptage le soir : charge_pct 20, fluide
        assert matin.duree_min > soir.duree_min
        # À pied, le créneau n'a aucun effet.
        assert s.itineraire(_ll(A), _ll(B), Mode.pied, Creneau.matin) == s.itineraire(_ll(A), _ll(B), Mode.pied, Creneau.soir)
    finally:
        s.fermer()


def test_debit_sql_identique_a_la_formule_python(conninfo, tmp_path):
    from datetime import date

    from app.services.debit import LigneComptage, debit_vehicules_par_heure

    s = _source(conninfo, tmp_path)
    try:
        lignes = [LigneComptage(date(2026, 3, 10), t, "entrant", "voiture", 150) for t in (1, 2, 3)]
        assert s._debits_arcs(Creneau.matin, [101])[101] == debit_vehicules_par_heure(lignes, 15)
    finally:
        s.fermer()


# --------------------------------------------------------------------- lignes de bus

def test_ligne_fusionnable_arrets_ordonnes_selon_le_trace_et_non_selon_les_id(source):
    ligne = source.ligne("X1")
    assert [(a.ordre, a.nom) for a in ligne.arrets] == [(1, "Début"), (2, "Milieu"), (3, "Fin")]  # ids 3, 1, 2
    assert len(ligne.trace.coordinates) == 2  # le tracé d'origine est renvoyé tel quel (deux morceaux)


def test_ligne_non_fusionnable_arrets_sans_ordre(source):
    ligne = source.ligne("X2")
    assert len(ligne.trace.coordinates) == 2
    assert [a.ordre for a in ligne.arrets] == [None, None, None]
    assert [a.id for a in ligne.arrets] == [1, 3, 4]  # ordre déterministe (par id), mais non significatif


def test_ligne_sans_trace_ou_sans_arret(source):
    sans_trace = source.ligne("X3")
    assert sans_trace.trace.coordinates == [] and [a.ordre for a in sans_trace.arrets] == [None, None]
    assert source.ligne("X4").arrets == []


def test_http_ligne(conninfo, tmp_path):
    with TestClient(create_app(_settings(conninfo, tmp_path))) as c:
        corps = c.get("/api/lignes/X1").json()
        assert corps["code"] == "X1" and corps["depart"] == "Début" and corps["trace"]["type"] == "MultiLineString"
        assert c.get("/api/lignes/ZZ").status_code == 404
