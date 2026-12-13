"""Les 16 routes du contrat, en mode fictif."""

import pytest

from app.main import create_app
from tests.conftest import PNG

DEP, ARR = "35.7843,-5.8131", "35.7814,-5.8208"

CONTRAT = {
    ("GET", "/api/lieux"), ("GET", "/api/arrets"), ("GET", "/api/stations"), ("GET", "/api/stations/proches"),
    ("GET", "/api/itineraire"), ("GET", "/api/lignes/{code}"), ("GET", "/api/trafic"),
    ("GET", "/api/points-comptage"), ("GET", "/api/points-comptage/{id}"),
    ("POST", "/api/signalements"), ("GET", "/api/signalements"), ("POST", "/api/auth/connexion"),
    ("PATCH", "/api/signalements/{id}"), ("GET", "/api/indicateurs"), ("POST", "/api/simulation"),
    ("POST", "/api/comptages"),
}


def test_exactement_les_16_routes_du_contrat(settings):
    app = create_app(settings)
    chemins = app.openapi()["paths"]
    trouvees = {(m.upper(), p) for p, ops in chemins.items() for m in ops}
    assert trouvees == CONTRAT


# --------------------------------------------------------------------- usager

def test_lieux_sans_tenir_compte_des_accents_ni_de_la_casse(client):
    r = client.get("/api/lieux", params={"q": "hopital"})
    assert r.status_code == 200
    assert [l["nom"] for l in r.json()] == ["Hôpital Mohammed V"]
    assert set(r.json()[0]) == {"id", "nom", "categorie", "position"}
    assert client.get("/api/lieux").status_code == 422  # q obligatoire


def test_arrets_geojson_avec_lignes_et_bbox(client):
    tout = client.get("/api/arrets").json()
    assert tout["type"] == "FeatureCollection" and len(tout["features"]) == 6
    assert next(f for f in tout["features"] if f["properties"]["id"] == 6)["properties"]["lignes"] == []
    grand_socco = next(f for f in tout["features"] if f["properties"]["nom"] == "Grand Socco")
    assert grand_socco["geometry"] == {"type": "Point", "coordinates": [-5.8136, 35.7862]}  # lon, lat
    assert grand_socco["properties"]["lignes"] == ["L14", "L18"]
    zone = client.get("/api/arrets", params={"bbox": "-5.82,35.78,-5.81,35.79"}).json()
    assert {f["properties"]["nom"] for f in zone["features"]} == {"Grand Socco", "Place de la Kasbah"}


def test_bbox_invalide_donne_422_en_francais(client):
    r = client.get("/api/stations", params={"bbox": "abc"})
    assert r.status_code == 422 and "bbox" in r.json()["detail"]
    assert client.get("/api/stations", params={"bbox": "-5.7,35.8,-5.9,35.7"}).status_code == 422


def test_stations_geojson(client):
    r = client.get("/api/stations")
    assert r.status_code == 200
    assert {f["properties"]["type"] for f in r.json()["features"]} == {"petit", "grand", "à préciser"}


def test_stations_proches_tri_et_distance(client):
    r = client.get("/api/stations/proches", params={"lat": 35.7843, "lon": -5.8131, "type": "taxi", "n": 2})
    assert r.status_code == 200
    res = r.json()
    assert len(res) == 2
    assert res[0]["distance_m"] <= res[1]["distance_m"]
    assert res[0]["nom"] == "Grand Socco (petits taxis)" and res[0]["type_station"] == "petit"
    bus = client.get("/api/stations/proches", params={"lat": 35.7843, "lon": -5.8131, "type": "bus"}).json()
    assert len(bus) == 3 and bus[0]["lignes"]  # n vaut 3 par défaut


def test_stations_proches_hors_zone_et_type_invalide(client):
    r = client.get("/api/stations/proches", params={"lat": 48.85, "lon": 2.35, "type": "taxi"})
    assert r.status_code == 422 and "hors de la zone Tanger-Médina" in r.json()["detail"]
    assert client.get("/api/stations/proches", params={"lat": 35.78, "lon": -5.81, "type": "metro"}).status_code == 422


def test_itineraire_a_pied_conforme_a_l_exemple_du_contrat(client):
    r = client.get("/api/itineraire", params={"dep": DEP, "arr": ARR, "mode": "pied"})
    assert r.status_code == 200
    corps = r.json()
    assert set(corps) == {"mode", "distance_m", "duree_min", "trace"}
    assert corps["mode"] == "pied" and isinstance(corps["distance_m"], int) and isinstance(corps["duree_min"], int)
    coords = corps["trace"]["coordinates"]
    assert corps["trace"]["type"] == "LineString"
    assert coords[0] == [-5.8131, 35.7843] and coords[-1] == [-5.8208, 35.7814]  # lon, lat
    # 5 km/h : minutes ~ distance / 83,33 m
    assert corps["duree_min"] == max(1, round(corps["distance_m"] / (5000 / 60)))


def test_itineraire_voiture_depend_du_creneau_a_pied_non(client):
    base = {"dep": DEP, "arr": ARR}
    soir = client.get("/api/itineraire", params={**base, "mode": "voiture", "creneau": "soir"}).json()
    weekend = client.get("/api/itineraire", params={**base, "mode": "voiture", "creneau": "weekend"}).json()
    assert soir["duree_min"] > weekend["duree_min"]
    pied_matin = client.get("/api/itineraire", params={**base, "mode": "pied", "creneau": "matin"}).json()
    pied_soir = client.get("/api/itineraire", params={**base, "mode": "pied", "creneau": "soir"}).json()
    assert pied_matin == pied_soir
    defaut = client.get("/api/itineraire", params={**base, "mode": "voiture"}).json()
    matin = client.get("/api/itineraire", params={**base, "mode": "voiture", "creneau": "matin"}).json()
    assert defaut == matin  # matin par défaut


@pytest.mark.parametrize(
    "dep,arr,param",
    [("48.85,2.35", ARR, "dep"), (DEP, "0,0", "arr"), ("pas,une,position", ARR, "dep"), (DEP, "35.78", "arr")],
)
def test_itineraire_position_invalide_ou_hors_zone(client, dep, arr, param):
    r = client.get("/api/itineraire", params={"dep": dep, "arr": arr, "mode": "pied"})
    assert r.status_code == 422
    assert param in r.json()["detail"]


def test_itineraire_lat_lon_inverses_sont_refuses(client):
    r = client.get("/api/itineraire", params={"dep": "-5.8131,35.7843", "arr": ARR, "mode": "pied"})
    assert r.status_code == 422  # latitude -5.8 / longitude 35.7 : hors zone


def test_ligne_tracé_et_arrets_ordonnes(client):
    r = client.get("/api/lignes/L14")
    assert r.status_code == 200
    corps = r.json()
    assert corps["trace"]["type"] == "MultiLineString"
    assert [a["ordre"] for a in corps["arrets"]] == [1, 2, 3, 4, 5]
    assert corps["arrets"][0]["nom"] == "Marshan"
    assert client.get("/api/lignes/L999").status_code == 404


# --------------------------------------------------------------------- trafic

def test_trafic_creneau_obligatoire(client):
    assert client.get("/api/trafic").status_code == 422
    assert client.get("/api/trafic", params={"creneau": "nuit"}).status_code == 422


def test_trafic_niveaux_depuis_charge_pct_par_defaut(client):
    r = client.get("/api/trafic", params={"creneau": "matin"})
    assert r.status_code == 200
    arcs = {f["properties"]["id"]: f["properties"] for f in r.json()["arcs"]["features"]}
    assert arcs[101]["niveau"] == "fluide"       # 25
    assert arcs[102]["niveau"] == "chargé"       # 48
    assert arcs[104]["niveau"] == "très chargé"  # 81
    assert {p["source"] for p in arcs.values()} == {"charge_theorique"}  # seuils de débit non configurés
    assert r.json()["creneau"] == "matin"


def test_trafic_utilise_le_debit_compte_si_les_seuils_sont_configures(tmp_path):
    from fastapi.testclient import TestClient
    from tests.conftest import SEUILS_DEBIT_DE_TEST, fabriquer_settings

    s = fabriquer_settings(tmp_path, **SEUILS_DEBIT_DE_TEST)
    with TestClient(create_app(s)) as c:
        arcs = {f["properties"]["id"]: f["properties"] for f in c.get("/api/trafic", params={"creneau": "matin"}).json()["arcs"]["features"]}
    assert arcs[101]["source"] == "comptage" and arcs[101]["debit_vh"] is not None
    assert arcs[105]["source"] == "charge_theorique"  # arc sans branche : charge théorique


def test_points_comptage_et_fiche(client):
    liste = client.get("/api/points-comptage").json()
    assert [p["id"] for p in liste] == ["P1", "P2"]
    assert set(liste[0]["debit_vh"]) == {"matin", "soir", "weekend"}
    toutes = client.get("/api/points-comptage/P1").json()
    assert [c["creneau"] for c in toutes["creneaux"]] == ["matin", "soir", "weekend"]
    un = client.get("/api/points-comptage/P1", params={"creneau": "soir"}).json()
    assert [c["creneau"] for c in un["creneaux"]] == ["soir"]
    branche = un["creneaux"][0]["branches"][0]
    assert set(branche["vehicules"]) == {"voiture", "moto", "bus", "camion"} and branche["debit_vh"] > 0
    assert client.get("/api/points-comptage/P99").status_code == 404


# --------------------------------------------------------------------- signalements

def _creer(client, **champs):
    donnees = {"type": "accident", "position": DEP, "commentaire": "Voiture en panne", **champs}
    return client.post("/api/signalements", data=donnees)


def test_signalement_cree_en_attente_et_visibilite(client, entete_gestionnaire):
    r = _creer(client)
    assert r.status_code == 201
    s = r.json()
    assert s["statut"] == "en_attente" and s["position"] == {"lat": 35.7843, "lon": -5.8131} and s["photo_url"] is None

    assert client.get("/api/signalements").json() == []  # anonyme : seulement les validés
    assert client.get("/api/signalements", params={"statut": "en_attente"}).json() == []
    avec_jeton = client.get("/api/signalements", headers=entete_gestionnaire).json()
    assert [x["id"] for x in avec_jeton] == [s["id"]]

    maj = client.patch(f"/api/signalements/{s['id']}", json={"statut": "valide"}, headers=entete_gestionnaire)
    assert maj.status_code == 200 and maj.json()["statut"] == "valide"
    assert [x["id"] for x in client.get("/api/signalements").json()] == [s["id"]]
    assert client.get("/api/signalements", params={"statut": "refuse"}, headers=entete_gestionnaire).json() == []


def test_patch_signalement_valeurs_et_404(client, entete_gestionnaire):
    s = _creer(client).json()
    assert client.patch(f"/api/signalements/{s['id']}", json={"statut": "en_attente"}, headers=entete_gestionnaire).status_code == 422
    assert client.patch("/api/signalements/999", json={"statut": "refuse"}, headers=entete_gestionnaire).status_code == 404


def test_signalement_hors_zone_ou_sans_champ_obligatoire(client):
    r = _creer(client, position="48.85,2.35")
    assert r.status_code == 422 and "hors de la zone" in r.json()["detail"]
    assert client.post("/api/signalements", data={"position": DEP}).status_code == 422  # type manquant


def test_photo_nom_aleatoire_type_et_taille_controles(client, settings, tmp_path):
    r = client.post("/api/signalements", data={"type": "travaux", "position": DEP},
                    files={"photo": ("../../evil.php.png", PNG, "image/png")})
    assert r.status_code == 201
    url = r.json()["photo_url"]
    assert url.startswith("/photos/") and url.endswith(".png") and "evil" not in url
    assert (tmp_path / "photos" / url.rsplit("/", 1)[1]).read_bytes() == PNG
    assert client.get(url).status_code == 200  # servi par la route statique

    # un faux type MIME ne trompe pas : le contenu décide
    faux = client.post("/api/signalements", data={"type": "t", "position": DEP},
                       files={"photo": ("a.png", b"<?php echo 1; ?>", "image/png")})
    assert faux.status_code == 415

    gros = client.post("/api/signalements", data={"type": "t", "position": DEP},
                       files={"photo": ("a.png", PNG + b"\x00" * settings.photo_max_octets, "image/png")})
    assert gros.status_code == 413


def test_photo_non_enregistree_si_position_invalide(client, tmp_path):
    client.post("/api/signalements", data={"type": "t", "position": "0,0"}, files={"photo": ("a.png", PNG, "image/png")})
    assert not list((tmp_path / "photos").glob("*"))


# --------------------------------------------------------------------- gestionnaire

PROTEGEES = [
    ("PATCH", "/api/signalements/1", {"json": {"statut": "valide"}}),
    ("GET", "/api/indicateurs", {}),
    ("POST", "/api/simulation", {"json": {"arcs_fermes": [106]}}),
    ("POST", "/api/comptages", {"json": {"branche": 1, "jour": "2026-03-10", "creneau": "matin", "tranche": 1,
                                         "sens": "entrant", "type": "voiture", "nombre": 5}}),
]


@pytest.mark.parametrize("methode,url,kw", PROTEGEES)
def test_routes_protegees_refusent_sans_jeton(client, methode, url, kw):
    assert client.request(methode, url, **kw).status_code == 401


def test_indicateurs(client, entete_gestionnaire):
    r = client.get("/api/indicateurs", headers=entete_gestionnaire)
    assert r.status_code == 200
    c = r.json()
    v, e, p = c["noeuds"], c["arcs"], c["composantes_connexes"]
    assert c["beta"] == round(e / v, 4)
    assert c["gamma"] == round(e / (3 * (v - 2)), 4)
    assert c["alpha"] == round((e - v + p) / (2 * v - 5), 4)


def test_simulation_fermer_l_arc_direct_devie_le_trajet(client, entete_gestionnaire):
    r = client.post("/api/simulation", json={"arcs_fermes": [106]}, headers=entete_gestionnaire)
    assert r.status_code == 200
    s = r.json()
    assert s["nb_trajets_analyses"] == 2 and len(s["trajets_devies"]) == 2  # P1 -> P2 et P2 -> P1
    assert [(t["origine"], t["destination"]) for t in s["trajets_devies"]] == [("P1", "P2"), ("P2", "P1")]
    for t in s["trajets_devies"]:
        assert t["detour_m"] > 0 and t["detour_m"] == t["distance_deviee_m"] - t["distance_normale_m"]
    assert s["detour_moyen_m"] == s["trajets_devies"][0]["detour_m"] and s["noeuds_isoles"] == []


def test_simulation_noeud_isole_trajet_impossible_et_arc_inconnu(client, entete_gestionnaire):
    s = client.post("/api/simulation", json={"arcs_fermes": [108]}, headers=entete_gestionnaire).json()
    assert s["noeuds_isoles"] == [7] and s["trajets_devies"] == []
    coupe = client.post("/api/simulation", json={"arcs_fermes": [101, 102, 106]}, headers=entete_gestionnaire).json()
    assert coupe["nb_trajets_impossibles"] == 2 and coupe["detour_moyen_m"] == 0 and coupe["noeuds_isoles"] == [2]
    assert client.post("/api/simulation", json={"arcs_fermes": [9999]}, headers=entete_gestionnaire).status_code == 404
    assert client.post("/api/simulation", json={"arcs_fermes": []}, headers=entete_gestionnaire).status_code == 422


def test_comptages_reserves_a_l_admin_et_pris_en_compte(client, entete_gestionnaire, entete_admin):
    corps = {"branche": 1, "jour": "2026-03-10", "creneau": "matin", "tranche": 1, "sens": "entrant",
             "type": "voiture", "nombre": 500}
    assert client.post("/api/comptages", json=corps, headers=entete_gestionnaire).status_code == 403
    avant = client.get("/api/points-comptage/P1", params={"creneau": "matin"}).json()["creneaux"][0]["branches"][0]
    r = client.post("/api/comptages", json=corps, headers=entete_admin)
    assert r.status_code == 201 and r.json()["id"] > 0 and r.json()["nombre"] == 500
    apres = client.get("/api/points-comptage/P1", params={"creneau": "matin"}).json()["creneaux"][0]["branches"][0]
    assert apres["debit_vh"] > avant["debit_vh"]
    assert apres["vehicules"]["voiture"] == avant["vehicules"]["voiture"] + 500


def test_debit_du_point_entrant_seulement_branche_et_arc_deux_sens(client, entete_admin):
    """La branche 1 (point P1, arc 101) a 3 tranches de 15 min = 45 min comptées au créneau du matin."""

    def etat():
        fiche = client.get("/api/points-comptage/P1", params={"creneau": "matin"}).json()["creneaux"][0]
        branche1 = next(b for b in fiche["branches"] if b["id"] == 1)
        point = next(p for p in client.get("/api/points-comptage").json() if p["id"] == "P1")
        arc101 = next(f for f in client.get("/api/trafic", params={"creneau": "matin"}).json()["arcs"]["features"]
                      if f["properties"]["id"] == 101)["properties"]
        assert point["debit_vh"]["matin"] == fiche["debit_vh"]  # liste et fiche donnent le même débit de point
        return branche1["debit_vh"], fiche["debit_vh"], arc101["debit_vh"]

    def comptage(sens):
        corps = {"branche": 1, "jour": "2026-03-10", "creneau": "matin", "tranche": 1, "sens": sens,
                 "type": "voiture", "nombre": 450}
        assert client.post("/api/comptages", json=corps, headers=entete_admin).status_code == 201

    branche0, point0, arc0 = etat()
    comptage("sortant")  # 450 véhicules / 45 min x 60 = +600 véh/h
    branche1, point1, arc1 = etat()
    assert branche1 == pytest.approx(branche0 + 600, abs=0.2)  # la branche garde les deux sens
    assert arc1 == pytest.approx(arc0 + 600, abs=0.2)           # l'arc aussi
    assert point1 == point0                                      # le point ignore le sens sortant

    comptage("entrant")
    branche2, point2, arc2 = etat()
    assert branche2 == pytest.approx(branche1 + 600, abs=0.2)
    assert point2 == pytest.approx(point0 + 600, abs=0.2)        # le sens entrant, lui, compte


def test_comptage_invalide(client, entete_admin):
    base = {"branche": 1, "jour": "2026-03-10", "creneau": "matin", "tranche": 1, "sens": "entrant", "type": "voiture", "nombre": 5}
    assert client.post("/api/comptages", json={**base, "tranche": 4}, headers=entete_admin).status_code == 422
    assert client.post("/api/comptages", json={**base, "nombre": -1}, headers=entete_admin).status_code == 422
    assert client.post("/api/comptages", json={**base, "branche": 999}, headers=entete_admin).status_code == 404


def test_photo_orpheline_supprimee_si_l_enregistrement_echoue(settings, tmp_path):
    """La photo est écrite avant l'insertion en base ; si celle-ci échoue (503), le fichier ne doit pas rester."""
    from fastapi.testclient import TestClient

    from app.erreurs import ServiceIndisponible
    from app.sources.fictive import SourceFictive

    class SourceEnPanne(SourceFictive):
        def creer_signalement(self, *args, **kwargs):
            raise ServiceIndisponible("Base indisponible (test).")

    with TestClient(create_app(settings, source=SourceEnPanne(settings))) as c:
        r = c.post("/api/signalements", data={"type": "travaux", "position": DEP}, files={"photo": ("a.png", PNG, "image/png")})
    assert r.status_code == 503
    dossier = tmp_path / "photos"
    assert not dossier.exists() or list(dossier.iterdir()) == []
