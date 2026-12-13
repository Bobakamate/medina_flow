"""Trafic et points de comptage sur de vraies requêtes PostGIS. Ignorés sans TEST_DATABASE_URL.

- Trafic : graphe de tests/graphe_test.py (charge_pct 20/50/30/80/10/20/20, arc 108 sans charge_pct, comptage sur l'arc 101).
- Points de comptage : jeu dédié ci-dessous, aux chiffres calculés à la main (voir le commentaire de POINTS).
"""

import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.erreurs import NonTrouve
from app.main import create_app
from app.schemas.commun import Creneau
from app.sources.base_de_donnees import SourceBaseDeDonnees
from tests.conftest import (
    SEUIL_DEBIT_CHARGE_VH_DE_TEST,
    SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST,
    SEUILS_DEBIT_DE_TEST,
)
from tests.graphe_test import GRAPHE
from tests.outils_base import schema_temporaire

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL non défini : tests d'intégration ignorés")

# Points de comptage. Tranches de 15 min. Débits en véhicules/heure = somme / minutes comptées x 60.
#
# P1 / B1, matin, le 10/03 : t1 entrant 30+10 (voiture, moto), t1 sortant 20 ; t2 entrant 50, t2 sortant 10 ;
#                            t3 SORTANT seulement (camion 30).
#     deux sens : 150 véhicules / 3 tranches = 45 min  -> 200,0 véh/h
#     entrant   :  90 véhicules / 2 tranches = 30 min  -> 180,0 véh/h (la tranche 3 n'a aucun comptage entrant)
# P1 / B2, matin, deux jours : 10/03 t1 entrant 15 et sortant 15 ; 11/03 t1 entrant 30.
#     deux sens : 60 / 2 (jour, tranche) = 30 min -> 120,0 ;  entrant : 45 / 30 min -> 90,0
# P1 / B1, soir : t1 entrant 45 -> 180,0 (les deux sens) ; B2 n'a aucun comptage le soir. Pas de comptage le week-end.
#
# Débit du point P1 = somme des débits ENTRANTS des branches : matin 180 + 90 = 270,0 ; soir 180,0 ; week-end : aucun.
# (Additionner les deux sens donnerait 200 + 120 = 320 au matin : chaque véhicule serait compté deux fois.)
# P2 : une branche sans aucun comptage. P10 : sans branche (sert à vérifier le tri P1, P2, P10).
POINTS = """
INSERT INTO point_comptage (id, nom, noeud_id, type_carrefour, feux, cause_observee, photo, geom) VALUES
  ('P1',  'Carrefour test', NULL, 'croisement', true,  'Stationnement en double file', 'p1.jpg', ST_SetSRID(ST_MakePoint(-5.81, 35.78), 4326)),
  ('P2',  'Sans comptage',  NULL, NULL,         NULL,  NULL,                           NULL,     ST_SetSRID(ST_MakePoint(-5.82, 35.79), 4326)),
  ('P10', 'Dixième',        NULL, 'giratoire',  false, NULL,                           NULL,     ST_SetSRID(ST_MakePoint(-5.83, 35.77), 4326));
INSERT INTO branche (id, point_id, code, rue, direction, arc_id) VALUES
  (11, 'P1', 'B1', 'Rue A', 'nord', NULL),
  (12, 'P1', 'B2', 'Rue B', NULL,   NULL),
  (13, 'P2', 'B1', 'Rue C', 'est',  NULL);
INSERT INTO comptage (branche_id, jour, creneau, tranche, sens, type_vehicule, nombre) VALUES
  (11, '2026-03-10', 'matin', 1, 'entrant', 'voiture', 30),
  (11, '2026-03-10', 'matin', 1, 'entrant', 'moto',    10),
  (11, '2026-03-10', 'matin', 1, 'sortant', 'voiture', 20),
  (11, '2026-03-10', 'matin', 2, 'entrant', 'voiture', 50),
  (11, '2026-03-10', 'matin', 2, 'sortant', 'voiture', 10),
  (11, '2026-03-10', 'matin', 3, 'sortant', 'camion',  30),
  (11, '2026-03-10', 'soir',  1, 'entrant', 'voiture', 45),
  (12, '2026-03-10', 'matin', 1, 'entrant', 'voiture', 15),
  (12, '2026-03-10', 'matin', 1, 'sortant', 'voiture', 15),
  (12, '2026-03-11', 'matin', 1, 'entrant', 'voiture', 30);
"""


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
def conninfo_graphe():
    with schema_temporaire(URL, GRAPHE) as c:
        yield c


@pytest.fixture(scope="module")
def conninfo_points():
    with schema_temporaire(URL, POINTS) as c:
        yield c


@pytest.fixture(scope="module")
def source_graphe(conninfo_graphe, tmp_path_factory):
    s = _source(conninfo_graphe, tmp_path_factory.mktemp("g"))
    yield s
    s.fermer()


@pytest.fixture(scope="module")
def source_points(conninfo_points, tmp_path_factory):
    s = _source(conninfo_points, tmp_path_factory.mktemp("p"))
    yield s
    s.fermer()


def _arcs(trafic):
    return {f.properties.id: f.properties for f in trafic.arcs.features}


# --------------------------------------------------------------------- trafic

def test_seuils_de_debit_vides_par_defaut():
    assert Settings(_env_file=None, mode_fictif=True).seuil_debit_charge_vh is None
    assert Settings(_env_file=None, mode_fictif=True).seuil_debit_tres_charge_vh is None


def test_trafic_sans_seuils_de_debit_replie_sur_charge_pct(source_graphe):
    arcs = _arcs(source_graphe.trafic(Creneau.matin))
    niveaux = {i: p.niveau.value for i, p in arcs.items()}
    assert niveaux == {101: "fluide", 102: "chargé", 103: "fluide", 104: "très chargé", 105: "fluide", 106: "fluide", 107: "fluide"}
    assert {p.source.value for p in arcs.values()} == {"charge_theorique"}  # tous, y compris l'arc 101 pourtant compté
    assert [arcs[i].charge_pct for i in (101, 102, 104)] == [20.0, 50.0, 80.0]


def test_trafic_affiche_le_debit_compte_meme_sans_seuils(source_graphe):
    matin = _arcs(source_graphe.trafic(Creneau.matin))
    assert matin[101].debit_vh == 600.0  # 450 véhicules / 45 min x 60
    assert [matin[i].debit_vh for i in (102, 103, 104)] == [None, None, None]
    assert _arcs(source_graphe.trafic(Creneau.soir))[101].debit_vh is None  # pas de comptage le soir


def test_trafic_sans_seuils_le_creneau_ne_change_pas_les_niveaux(source_graphe):
    niveaux = [{i: p.niveau for i, p in _arcs(source_graphe.trafic(c)).items()} for c in Creneau]
    assert niveaux[0] == niveaux[1] == niveaux[2]


def test_arc_sans_charge_pct_ni_debit_est_omis(source_graphe):
    assert 108 not in _arcs(source_graphe.trafic(Creneau.matin))


def test_trafic_avec_seuils_de_test_utilise_le_debit_compte(conninfo_graphe, tmp_path):
    s = _source(conninfo_graphe, tmp_path, **SEUILS_DEBIT_DE_TEST)
    try:
        assert 600.0 > SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST > SEUIL_DEBIT_CHARGE_VH_DE_TEST
        matin = _arcs(s.trafic(Creneau.matin))
        assert (matin[101].niveau.value, matin[101].source.value) == ("très chargé", "comptage")  # malgré charge_pct = 20
        assert matin[102].source.value == "charge_theorique"  # arc non compté : charge théorique
        soir = _arcs(s.trafic(Creneau.soir))
        assert (soir[101].niveau.value, soir[101].source.value) == ("fluide", "charge_theorique")  # pas de comptage le soir
    finally:
        s.fermer()


def test_trafic_geojson_lon_lat(source_graphe):
    arc = next(f for f in source_graphe.trafic(Creneau.matin).arcs.features if f.properties.id == 101)
    assert arc.geometry.type == "LineString" and arc.geometry.coordinates == [(-5.90, 35.80), (-5.88, 35.80)]


def test_http_trafic(conninfo_graphe, tmp_path):
    with TestClient(create_app(_settings(conninfo_graphe, tmp_path))) as c:
        r = c.get("/api/trafic", params={"creneau": "soir"})
        assert r.status_code == 200 and r.json()["creneau"] == "soir"
        assert len(r.json()["arcs"]["features"]) == 7
        assert c.get("/api/trafic").status_code == 422  # créneau obligatoire


# --------------------------------------------------------------------- points de comptage

def test_liste_des_points_tri_naturel_et_debit_entrant(source_points):
    points = source_points.points_comptage()
    assert [p.id for p in points] == ["P1", "P2", "P10"]  # et non P1, P10, P2
    p1 = points[0]
    assert (p1.nom, p1.type_carrefour) == ("Carrefour test", "croisement")
    assert (p1.position.lat, p1.position.lon) == (35.78, -5.81)
    assert p1.debit_vh.model_dump() == {"matin": 270.0, "soir": 180.0, "weekend": None}
    assert points[1].debit_vh.model_dump() == {"matin": None, "soir": None, "weekend": None}  # P2 : aucun comptage
    assert points[2].debit_vh.model_dump() == {"matin": None, "soir": None, "weekend": None}  # P10 : aucune branche


def test_debit_du_point_ne_double_pas_les_vehicules(source_points):
    fiche = source_points.fiche_point_comptage("P1", Creneau.matin).creneaux[0]
    assert fiche.debit_vh == 270.0
    assert sum(b.debit_vh for b in fiche.branches) == 320.0  # les branches gardent les deux sens : 200 + 120
    assert fiche.debit_vh < sum(b.debit_vh for b in fiche.branches)


def test_fiche_tous_les_creneaux(source_points):
    fiche = source_points.fiche_point_comptage("P1", None)
    assert [c.creneau.value for c in fiche.creneaux] == ["matin", "soir", "weekend"]
    matin, soir, weekend = fiche.creneaux
    assert [(b.code, b.debit_vh) for b in matin.branches] == [("B1", 200.0), ("B2", 120.0)]
    assert matin.branches[0].vehicules == {"camion": 30, "moto": 10, "voiture": 110}
    assert matin.branches[1].vehicules == {"voiture": 60}
    assert (soir.debit_vh, [b.debit_vh for b in soir.branches]) == (180.0, [180.0, None])
    assert soir.branches[1].vehicules == {}
    assert weekend.debit_vh is None and [b.debit_vh for b in weekend.branches] == [None, None]


def test_fiche_un_seul_creneau(source_points):
    fiche = source_points.fiche_point_comptage("P1", Creneau.soir)
    assert [c.creneau.value for c in fiche.creneaux] == ["soir"]
    assert fiche.creneaux[0].debit_vh == 180.0


def test_fiche_champs_du_point(source_points):
    fiche = source_points.fiche_point_comptage("P1", Creneau.matin)
    assert (fiche.feux, fiche.cause_observee, fiche.photo_url) == (True, "Stationnement en double file", "/photos/p1.jpg")
    assert [(b.id, b.rue, b.direction, b.arc_id) for b in fiche.creneaux[0].branches] == [
        (11, "Rue A", "nord", None), (12, "Rue B", "", None),  # direction NULL -> chaîne vide
    ]
    sans = source_points.fiche_point_comptage("P2", None)
    assert (sans.feux, sans.cause_observee, sans.photo_url, sans.type_carrefour) == (None, None, None, None)
    assert all(b.debit_vh is None and b.vehicules == {} for c in sans.creneaux for b in c.branches)


@pytest.mark.parametrize("identifiant", ["P99", "p1", "' OR '1'='1", "P1; DROP TABLE point_comptage"])
def test_fiche_inconnue_404_et_injection(source_points, identifiant):
    with pytest.raises(NonTrouve, match="introuvable"):
        source_points.fiche_point_comptage(identifiant, None)
    assert len(source_points.points_comptage()) == 3  # la table existe toujours


def test_duree_de_tranche_reglable(conninfo_points, tmp_path):
    s = _source(conninfo_points, tmp_path, duree_tranche_min=30)
    try:
        # Tranches de 30 min : B1 matin, les deux sens = 150 véhicules / (3 tranches x 30 min) x 60 = 100,0
        assert s.fiche_point_comptage("P1", Creneau.matin).creneaux[0].branches[0].debit_vh == pytest.approx(100.0)
    finally:
        s.fermer()


def test_http_points_de_comptage(conninfo_points, tmp_path):
    with TestClient(create_app(_settings(conninfo_points, tmp_path))) as c:
        liste = c.get("/api/points-comptage")
        assert liste.status_code == 200 and [p["id"] for p in liste.json()] == ["P1", "P2", "P10"]
        assert liste.json()[0]["debit_vh"] == {"matin": 270.0, "soir": 180.0, "weekend": None}
        fiche = c.get("/api/points-comptage/P1", params={"creneau": "matin"})
        assert fiche.status_code == 200 and [x["creneau"] for x in fiche.json()["creneaux"]] == ["matin"]
        assert len(c.get("/api/points-comptage/P1").json()["creneaux"]) == 3
        r = c.get("/api/points-comptage/P99")
        assert r.status_code == 404 and r.json() == {"detail": "Point de comptage « P99 » introuvable."}
        assert c.get("/api/points-comptage/P1", params={"creneau": "nuit"}).status_code == 422
