"""Source PostgreSQL contre une vraie base (PostGIS). Ignorés si TEST_DATABASE_URL n'est pas défini.

    docker compose up -d
    $env:TEST_DATABASE_URL = "postgresql://rxt:rxt_dev_seulement@127.0.0.1:55432/rxt"
    .venv\\Scripts\\python -m pytest tests/test_base_integration.py

Sécurité : les tests ne touchent jamais aux tables existantes. Ils créent un schéma temporaire (test_xxxx) dans la base
cible, y chargent dev/schema.sql et dev/donnees_fictives.sql, s'y limitent par search_path, puis le suppriment.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas.commun import Creneau
from app.schemas.transport import TypeProche
from app.services.geo import BBox, LatLon
from app.sources.base_de_donnees import SourceBaseDeDonnees
from app.sources.fictive import SourceFictive
from tests.outils_base import DEV, schema_temporaire

URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL non défini : tests d'intégration ignorés")


@pytest.fixture(scope="module")
def conninfo():
    with schema_temporaire(URL, (DEV / "donnees_fictives.sql").read_text(encoding="utf-8")) as c:
        yield c


def _settings(conninfo, tmp_path, **autres):
    return Settings(
        _env_file=None, mode_fictif=False, jwt_secret="x" * 40, database_url=conninfo,
        photos_dossier=str(tmp_path / "photos"), **autres,
    )


@pytest.fixture(scope="module")
def source(conninfo, tmp_path_factory):
    s = SourceBaseDeDonnees(_settings(conninfo, tmp_path_factory.mktemp("p")))
    s.ouvrir()
    yield s
    s.fermer()


@pytest.fixture(scope="module")
def mock(tmp_path_factory):
    return SourceFictive(Settings(_env_file=None, mode_fictif=True, photos_dossier=str(tmp_path_factory.mktemp("m"))))


@pytest.fixture
def client(conninfo, tmp_path):
    with TestClient(create_app(_settings(conninfo, tmp_path))) as c:
        yield c


# --------------------------------------------------------------------- parité avec le mode fictif (mêmes données)

def test_arrets_et_stations_identiques_au_mode_fictif(source, mock):
    bbox = BBox(-5.82, 35.78, -5.81, 35.79)
    for b in (None, bbox):
        assert source.arrets(b).model_dump() == mock.arrets(b).model_dump()
        assert source.stations(b).model_dump() == mock.stations(b).model_dump()


def test_arret_sans_ligne_renvoie_une_liste_vide(source):
    arret6 = next(f for f in source.arrets(None).features if f.properties.id == 6)
    assert arret6.properties.lignes == []


def test_lieux_memes_resultats_que_le_mode_fictif(source, mock):
    for q in ("socco", "hopital", "HÔPITAL", "tanger", "a", "zzz"):
        assert {l.id for l in source.lieux(q)} == {l.id for l in mock.lieux(q)}, q


def test_lieux_noms_commencant_par_q_en_premier(source):
    noms = [l.nom for l in source.lieux("g")]
    assert noms[:2] == ["Gare de Tanger-Ville", "Grand Socco"] and len(noms) > 2


def test_lieux_sans_unaccent_les_accents_comptent(source):
    source._extension_unaccent()
    vrai = source._unaccent
    try:
        source._unaccent = False  # simule une base sans l'extension
        assert source.lieux("hopital") == [] and len(source.lieux("hôpital")) == 1
    finally:
        source._unaccent = vrai


@pytest.mark.parametrize("q", ["%", "_", "\\", "'; DROP TABLE lieu; --", "Grand Socco' OR '1'='1"])
def test_lieux_caracteres_speciaux_et_injection(source, q):
    assert source.lieux(q) == []
    assert [l.nom for l in source.lieux("grand socco")] == ["Grand Socco"]  # la table existe toujours


def test_stations_proches_meme_ordre_et_distances_proches(source, mock):
    for pos in (LatLon(35.7843, -5.8131), LatLon(35.7760, -5.7990), LatLon(35.7905, -5.8205)):
        for t in TypeProche:
            for n in (1, 3, 20):
                reel = source.proches(pos, t, n)
                fictif = mock.proches(pos, t, n)
                assert [p.id for p in reel] == [p.id for p in fictif], (pos, t, n)
                for a, b in zip(reel, fictif):
                    assert a.distance_m == pytest.approx(b.distance_m, rel=0.01, abs=2)  # ellipsoïde ou sphère
                    assert (a.lignes, a.type_station) == (b.lignes, b.type_station)


def test_stations_proches_distance_geography_en_metres(source, conninfo):
    reel = source.proches(LatLon(35.7843, -5.8131), TypeProche.taxi, 1)[0]
    with psycopg.connect(conninfo) as c:
        attendu = c.execute(
            "SELECT ST_Distance(geom::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography) "
            "FROM station_taxi WHERE id = %s", (-5.8131, 35.7843, reel.id),
        ).fetchone()[0]
    assert reel.distance_m == round(attendu)


# --------------------------------------------------------------------- de bout en bout par HTTP

def test_http_lieux_arrets_stations_proches(client):
    assert [l["nom"] for l in client.get("/api/lieux", params={"q": "hopital"}).json()] == ["Hôpital Mohammed V"]
    assert len(client.get("/api/arrets").json()["features"]) == 6
    assert len(client.get("/api/stations", params={"bbox": "-5.82,35.78,-5.81,35.79"}).json()["features"]) == 1
    r = client.get("/api/stations/proches", params={"lat": 35.7843, "lon": -5.8131, "type": "taxi", "n": 2})
    assert r.status_code == 200 and len(r.json()) == 2 and r.json()[0]["distance_m"] <= r.json()[1]["distance_m"]
    assert client.get("/api/stations/proches", params={"lat": 48.85, "lon": 2.35, "type": "taxi"}).status_code == 422


def test_http_aucune_route_ne_renvoie_501(client):
    assert client.get("/api/signalements").status_code == 200  # toutes les routes sont faites (étape 5)


# --------------------------------------------------------------------- trafic et points (jeu de dev, comparé au mode fictif)

def test_points_et_fiches_identiques_au_mode_fictif(source, mock):
    assert [p.model_dump() for p in source.points_comptage()] == [p.model_dump() for p in mock.points_comptage()]
    for point_id in ("P1", "P2"):
        for creneau in (None, *Creneau):
            assert source.fiche_point_comptage(point_id, creneau).model_dump() == mock.fiche_point_comptage(point_id, creneau).model_dump()


def test_trafic_identique_au_mode_fictif_au_matin_et_meme_debit_aux_autres_creneaux(source, mock):
    # Le mode fictif fait varier charge_pct selon le créneau (pour le frontend) ; la vraie base non.
    # Le matin (facteur 1,0) les deux coïncident ; ensuite on compare seulement ce qui est réel : géométrie et débits.
    assert source.trafic(Creneau.matin).model_dump() == mock.trafic(Creneau.matin).model_dump()
    for creneau in (Creneau.soir, Creneau.weekend):
        reel, fictif = source.trafic(creneau), mock.trafic(creneau)
        assert [(f.properties.id, f.properties.debit_vh, f.geometry) for f in reel.arcs.features] == \
               [(f.properties.id, f.properties.debit_vh, f.geometry) for f in fictif.arcs.features]


# --------------------------------------------------------------------- lignes (jeu de dev, comparé au mode fictif)

def test_ligne_identique_au_mode_fictif(source, mock):
    for code in ("L14", "L18", "L21"):
        assert source.ligne(code).model_dump() == mock.ligne(code).model_dump(), code


def test_ligne_arrets_ordonnes_le_long_du_trace(source):
    ligne = source.ligne("L14")
    assert [a.nom for a in ligne.arrets] == ["Marshan", "Place de la Kasbah", "Grand Socco", "Port", "Gare Tanger-Ville"]
    assert [a.ordre for a in ligne.arrets] == [1, 2, 3, 4, 5]


def test_http_ligne_et_404(client):
    assert client.get("/api/lignes/L14").status_code == 200
    r = client.get("/api/lignes/L999")
    assert r.status_code == 404 and r.json()["detail"] == "Ligne « L999 » introuvable."
    assert client.get("/api/lignes/' OR 1=1 --").status_code == 404
