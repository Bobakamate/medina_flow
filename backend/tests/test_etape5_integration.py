"""Étape 5 contre une vraie base : signalements, connexion, comptages, indicateurs, simulation, création de compte.

Ignorés sans TEST_DATABASE_URL. Graphe : tests/graphe_test.py, complété par des points de comptage :
P1 sur A (nœud 1), P2 sur C (3), P3 sur E (5), P4 sur l'île F (6), P5 SANS noeud_id, posé tout près de E
(il doit être rattaché au nœud le plus proche, donc E).
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.erreurs import Conflit, NonTrouve, ServiceIndisponible
from app.main import create_app
from app.schemas.auth import Utilisateur
from app.schemas.commun import Role
from app.services import comptes
from app.services.securite import creer_jeton, verifier_mot_de_passe
from app.sources.base_de_donnees import SourceBaseDeDonnees
from tests.conftest import MDP_ADMIN, MDP_GESTIONNAIRE, PNG
from tests.graphe_test import A, B, C, D, E, GRAPHE, MILIEU_105
from tests.outils_base import schema_temporaire

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL non défini : tests d'intégration ignorés")

RACINE = Path(__file__).resolve().parent.parent
DEP = "35.7843,-5.8131"


def _pt(noeud):
    return f"ST_SetSRID(ST_MakePoint({noeud[0]}, {noeud[1]}), 4326)"


POINTS = f"""
INSERT INTO point_comptage (id, nom, noeud_id, geom) VALUES
  ('P2', 'Test C',     3,    {_pt(C)}),
  ('P3', 'Test E',     5,    {_pt(E)}),
  ('P4', 'Île',        6,    ST_SetSRID(ST_MakePoint(-5.76, 35.72), 4326)),
  ('P5', 'Près de E',  NULL, ST_SetSRID(ST_MakePoint({E[0] + 0.0002}, {E[1] + 0.0003}), 4326));
"""


@pytest.fixture(scope="module")
def conninfo():
    with schema_temporaire(URL, GRAPHE, POINTS) as c:
        yield c


@pytest.fixture(scope="module")
def L(conninfo):
    with psycopg.connect(conninfo) as c:
        return dict(c.execute("SELECT id, long_m FROM arc").fetchall())


def _settings(conninfo, tmp_path, **autres):
    base = dict(_env_file=None, mode_fictif=False, jwt_secret="x" * 40, database_url=conninfo, photos_dossier=str(tmp_path / "photos"))
    base.update(autres)
    return Settings(**base)


@pytest.fixture(scope="module")
def comptes_crees(conninfo):
    """Un gestionnaire et un admin, créés comme le fera le script (empreinte argon2 en base)."""
    return {
        "gestionnaire": ("gest.test@exemple.ma", MDP_GESTIONNAIRE, comptes.creer_compte(conninfo, "Gest.Test@exemple.ma", "gestionnaire", MDP_GESTIONNAIRE)),
        "admin": ("admin.test@exemple.ma", MDP_ADMIN, comptes.creer_compte(conninfo, "admin.test@exemple.ma", "admin", MDP_ADMIN)),
    }


@pytest.fixture
def client(conninfo, comptes_crees, tmp_path):
    with TestClient(create_app(_settings(conninfo, tmp_path))) as c:
        yield c


def _entete(client, comptes_crees, role):
    email, mdp, _ = comptes_crees[role]
    r = client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": mdp})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def gest(client, comptes_crees):
    return _entete(client, comptes_crees, "gestionnaire")


@pytest.fixture
def admin(client, comptes_crees):
    return _entete(client, comptes_crees, "admin")


def _sql(conninfo, requete, params=()):
    with psycopg.connect(conninfo, autocommit=True) as c:
        return c.execute(requete, params).fetchall()


# --------------------------------------------------------------------- connexion

def test_connexion_reelle(client, comptes_crees):
    email, mdp, _ = comptes_crees["gestionnaire"]
    r = client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": mdp})
    assert r.status_code == 200
    assert r.json()["role"] == "gestionnaire" and r.json()["token_type"] == "bearer" and r.json()["expires_in"] == 3600
    # e-mail insensible à la casse, y compris quand le compte a été créé avec des majuscules
    assert client.post("/api/auth/connexion", json={"email": email.upper(), "mot_de_passe": mdp}).status_code == 200


def test_connexion_refusee_meme_message_compte_inconnu_ou_mauvais_mot_de_passe(client, comptes_crees):
    email, mdp, _ = comptes_crees["gestionnaire"]
    mauvais = client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": "pas-le-bon-mot-de-passe"})
    inconnu = client.post("/api/auth/connexion", json={"email": "personne@exemple.ma", "mot_de_passe": mdp})
    assert mauvais.status_code == inconnu.status_code == 401
    assert mauvais.json() == inconnu.json() == {"detail": "E-mail ou mot de passe incorrect."}


def test_comptes_de_demo_refuses_avec_une_vraie_base(conninfo, comptes_crees, tmp_path):
    s = _settings(conninfo, tmp_path, demo_mdp_gestionnaire="demo-gestionnaire-2026", demo_mdp_admin="demo-admin-2026")
    with TestClient(create_app(s)) as c:
        for email, mdp in (("gestionnaire@example.test", "demo-gestionnaire-2026"), ("admin@example.test", "demo-admin-2026")):
            r = c.post("/api/auth/connexion", json={"email": email, "mot_de_passe": mdp})
            assert r.status_code == 401 and "access_token" not in r.text


def test_les_mots_de_passe_sont_haches_en_base(conninfo, comptes_crees):
    for email, mdp, _ in comptes_crees.values():
        (empreinte,) = _sql(conninfo, "SELECT mot_de_passe_hash FROM utilisateur WHERE email = %s", (email,))[0]
        assert empreinte.startswith("$argon2") and mdp not in empreinte and verifier_mot_de_passe(empreinte, mdp)


# --------------------------------------------------------------------- signalements

def _creer(client, **champs):
    return client.post("/api/signalements", data={"type": "accident", "position": DEP, "commentaire": "Voiture en panne", **champs})


def test_signalement_cycle_complet(client, conninfo, gest, comptes_crees):
    cree = _creer(client, type="chaussée dégradée").json()
    assert cree["statut"] == "en_attente" and cree["type"] == "chaussée dégradée" and cree["photo_url"] is None
    assert cree["position"] == {"lat": 35.7843, "lon": -5.8131} and cree["cree_le"].endswith(("Z", "+00:00"))

    ids = lambda r: {s["id"] for s in r.json()}  # noqa: E731
    assert cree["id"] not in ids(client.get("/api/signalements"))                                   # anonyme : seulement les validés
    assert cree["id"] not in ids(client.get("/api/signalements", params={"statut": "en_attente"}))
    assert cree["id"] in ids(client.get("/api/signalements", headers=gest))
    assert cree["id"] in ids(client.get("/api/signalements", params={"statut": "en_attente"}, headers=gest))
    assert cree["id"] not in ids(client.get("/api/signalements", params={"statut": "valide"}, headers=gest))

    maj = client.patch(f"/api/signalements/{cree['id']}", json={"statut": "valide"}, headers=gest)
    assert maj.status_code == 200 and maj.json()["statut"] == "valide"
    (valide_par,) = _sql(conninfo, "SELECT valide_par FROM signalement WHERE id = %s", (cree["id"],))[0]
    assert valide_par == comptes_crees["gestionnaire"][2]  # l'auteur de la décision est enregistré
    assert cree["id"] in ids(client.get("/api/signalements"))  # désormais visible de l'anonyme

    refus = client.patch(f"/api/signalements/{cree['id']}", json={"statut": "refuse"}, headers=gest)
    assert refus.json()["statut"] == "refuse"
    assert cree["id"] not in ids(client.get("/api/signalements"))


def test_signalement_geometrie_et_photo_stockees_proprement(client, conninfo, tmp_path):
    r = client.post("/api/signalements", data={"type": "travaux", "position": DEP},
                    files={"photo": ("../../evil.png", PNG, "image/png")})
    assert r.status_code == 201
    url = r.json()["photo_url"]
    nom = url.removeprefix("/photos/")
    assert url.startswith("/photos/") and "evil" not in url and (tmp_path / "photos" / nom).read_bytes() == PNG
    stocke = _sql(conninfo, "SELECT photo, ST_X(geom), ST_Y(geom), ST_SRID(geom), statut FROM signalement WHERE id = %s", (r.json()["id"],))[0]
    assert stocke == (nom, -5.8131, 35.7843, 4326, "en_attente")  # la base ne garde que le nom de fichier, géométrie en (lon, lat)


def test_signalement_hors_zone_et_injection(client, conninfo):
    assert _creer(client, position="48.85,2.35").status_code == 422
    texte = "x'); DROP TABLE signalement; --"
    r = _creer(client, type=texte[:50], commentaire=texte)
    assert r.status_code == 201 and r.json()["commentaire"] == texte  # stocké tel quel, jamais exécuté
    assert _sql(conninfo, "SELECT count(*) FROM signalement")[0][0] >= 1


def test_patch_signalement_droits_et_erreurs(client, gest, conninfo):
    s = _creer(client).json()
    assert client.patch(f"/api/signalements/{s['id']}", json={"statut": "valide"}).status_code == 401
    assert client.patch("/api/signalements/999999", json={"statut": "valide"}, headers=gest).status_code == 404
    assert client.patch("/api/signalements/0", json={"statut": "valide"}, headers=gest).status_code == 422
    assert client.patch("/api/signalements/99999999999", json={"statut": "valide"}, headers=gest).status_code == 422
    assert client.patch(f"/api/signalements/{s['id']}", json={"statut": "en_attente"}, headers=gest).status_code == 422


def test_patch_avec_un_compte_supprime_donne_401(client, conninfo, settings=None):
    fantome = Utilisateur(id=987654, email="fantome@exemple.ma", role=Role.gestionnaire)
    s = _creer(client).json()
    jeton, _ = creer_jeton(fantome, client.app.state.settings)
    r = client.patch(f"/api/signalements/{s['id']}", json={"statut": "valide"}, headers={"Authorization": f"Bearer {jeton}"})
    assert r.status_code == 401 and r.json() == {"detail": "Compte introuvable : reconnectez-vous."}
    assert _sql(conninfo, "SELECT statut FROM signalement WHERE id = %s", (s["id"],))[0][0] == "en_attente"  # rien n'a changé


# --------------------------------------------------------------------- comptages

COMPTAGE = {"branche": 1, "jour": "2026-03-11", "creneau": "soir", "tranche": 2, "sens": "sortant", "type": "camion", "nombre": 7}


def test_comptage_reserve_a_l_admin_et_enregistre(client, conninfo, gest, admin):
    assert client.post("/api/comptages", json=COMPTAGE).status_code == 401
    assert client.post("/api/comptages", json=COMPTAGE, headers=gest).status_code == 403
    r = client.post("/api/comptages", json=COMPTAGE, headers=admin)
    assert r.status_code == 201 and r.json() == {**COMPTAGE, "id": r.json()["id"]}
    ligne = _sql(conninfo, "SELECT branche_id, jour::text, creneau, tranche, sens, type_vehicule, nombre FROM comptage WHERE id = %s", (r.json()["id"],))[0]
    assert ligne == (1, "2026-03-11", "soir", 2, "sortant", "camion", 7)  # « type » est enregistré dans type_vehicule


def test_comptage_pris_en_compte_dans_le_debit(client, admin):
    avant = client.get("/api/points-comptage/P1", params={"creneau": "weekend"}).json()["creneaux"][0]
    assert avant["debit_vh"] is None
    corps = {**COMPTAGE, "creneau": "weekend", "tranche": 1, "sens": "entrant", "nombre": 30}
    assert client.post("/api/comptages", json=corps, headers=admin).status_code == 201
    apres = client.get("/api/points-comptage/P1", params={"creneau": "weekend"}).json()["creneaux"][0]
    assert apres["debit_vh"] == 120.0 and apres["branches"][0]["vehicules"] == {"camion": 30}  # 30 véhicules / 15 min x 60


def test_comptage_invalide_ou_branche_inconnue(client, admin):
    assert client.post("/api/comptages", json={**COMPTAGE, "branche": 999999}, headers=admin).status_code == 404
    for mauvais in ({"branche": 0}, {"branche": 99999999999}, {"tranche": 4}, {"nombre": -1}, {"sens": "autre"}, {"creneau": "nuit"}):
        assert client.post("/api/comptages", json={**COMPTAGE, **mauvais}, headers=admin).status_code == 422, mauvais


# --------------------------------------------------------------------- indicateurs

def test_indicateurs_du_graphe_de_test(client, gest, comptes_crees):
    r = client.get("/api/indicateurs", headers=gest)
    assert r.status_code == 200
    # 8 nœuds, 8 arcs ; composantes (non orienté) : {A,B,C,D,E,H} et {F,G}  ->  p = 2
    assert r.json() == {"noeuds": 8, "arcs": 8, "composantes_connexes": 2,
                        "beta": 1.0, "gamma": round(8 / (3 * 6), 4), "alpha": round((8 - 8 + 2) / (2 * 8 - 5), 4)}
    assert client.get("/api/indicateurs").status_code == 401


def test_indicateurs_un_noeud_sans_arc_est_une_composante(tmp_path):
    ajout = "INSERT INTO noeud (id, geom) VALUES (9, ST_SetSRID(ST_MakePoint(-5.70, 35.70), 4326));"
    with schema_temporaire(URL, GRAPHE, ajout) as conninfo:
        s = SourceBaseDeDonnees(_settings(conninfo, tmp_path))
        s.ouvrir()
        try:
            i = s.indicateurs()
        finally:
            s.fermer()
    assert (i.noeuds, i.arcs, i.composantes_connexes) == (9, 8, 3)  # le nœud 9, sans arc, compte pour une composante
    assert i.alpha == round((8 - 9 + 3) / (2 * 9 - 5), 4)


def test_indicateurs_graphe_trop_petit_donne_409(tmp_path):
    petit = "INSERT INTO noeud (id, geom) VALUES (1, ST_SetSRID(ST_MakePoint(-5.9, 35.8), 4326)), (2, ST_SetSRID(ST_MakePoint(-5.8, 35.8), 4326));"
    with schema_temporaire(URL, petit) as conninfo:
        s = SourceBaseDeDonnees(_settings(conninfo, tmp_path))
        s.ouvrir()
        try:
            with pytest.raises(Conflit, match="trop petit"):
                s.indicateurs()
        finally:
            s.fermer()


# --------------------------------------------------------------------- simulation

@pytest.fixture
def source(conninfo, tmp_path):
    s = SourceBaseDeDonnees(_settings(conninfo, tmp_path))
    s.ouvrir()
    yield s
    s.fermer()


def _trajets(sim):
    return {(t.origine, t.destination): t for t in sim.trajets_devies}


def test_simulation_fermer_104_devie_ou_coupe_les_trajets_vers_E(source, L):
    sim = source.simulation([104])
    # 5 points, 20 trajets ordonnés, moins P3<->P5 (même nœud E) = 18 ; P4 est sur une île : 8 trajets sans chemin normal.
    assert sim.nb_trajets_analyses == 10
    # E n'a plus qu'une entrée (105, de D vers E) : on peut y aller (déviation) mais plus en repartir (sens unique).
    assert set(_trajets(sim)) == {("P1", "P3"), ("P1", "P5"), ("P2", "P3"), ("P2", "P5")}
    assert sim.nb_trajets_impossibles == 4  # P3 et P5 -> P1 et P2
    d1 = round(L[103] + L[105]) - round(L[101] + L[104])                         # A -> E : par D au lieu de par B
    d2 = round(L[102] + L[101] + L[103] + L[105]) - round(L[102] + L[104])       # C -> E
    t13, t23 = _trajets(sim)[("P1", "P3")], _trajets(sim)[("P2", "P3")]
    assert (t13.distance_normale_m, t13.distance_deviee_m, t13.detour_m) == (round(L[101] + L[104]), round(L[103] + L[105]), d1)
    assert t23.detour_m == d2 and d1 > 0 and d2 > d1
    assert sim.detour_moyen_m == round((2 * d1 + 2 * d2) / 4, 1)
    assert sim.arcs_fermes == [104]


def test_simulation_trace_du_trajet_devie_continu_et_oriente(source):
    sim = source.simulation([104])
    assert [tuple(p) for p in _trajets(sim)[("P1", "P3")].trace.coordinates] == [A, D, MILIEU_105, E]
    assert [tuple(p) for p in _trajets(sim)[("P2", "P3")].trace.coordinates] == [C, B, A, D, MILIEU_105, E]


def test_simulation_noeuds_isoles_hors_de_la_plus_grande_composante(source):
    # Après fermeture de 104 : {A,B,C,D,E,H} (6 nœuds) reste la plus grande ; l'île {F,G} était déjà isolée avant.
    assert source.simulation([104]).noeuds_isoles == [6, 7]
    assert source.simulation([104, 105]).noeuds_isoles == [5, 6, 7]  # E n'a plus aucun arc
    assert source.simulation([107]).noeuds_isoles == [6, 7, 8]       # H n'était relié que par 107


def test_simulation_fermer_104_et_105_coupe_tous_les_trajets_vers_et_depuis_E(source):
    sim = source.simulation([105, 104])
    assert (sim.trajets_devies, sim.nb_trajets_impossibles, sim.nb_trajets_analyses) == ([], 8, 10)
    assert sim.detour_moyen_m == 0.0


def test_simulation_sans_effet_sur_les_trajets(source):
    for arcs in ([107], [106]):
        sim = source.simulation(arcs)
        assert (sim.trajets_devies, sim.nb_trajets_impossibles, sim.detour_moyen_m) == ([], 0, 0.0)
        assert sim.nb_trajets_analyses == 10


def test_simulation_doublons_et_arc_inconnu(source):
    assert source.simulation([104, 104, 104]).arcs_fermes == [104]
    with pytest.raises(NonTrouve, match="9999") as e:
        source.simulation([101, 9999])
    assert "101" not in e.value.message


def test_simulation_moins_de_deux_points(tmp_path):
    with schema_temporaire(URL, GRAPHE) as conninfo:  # GRAPHE ne contient que P1
        s = SourceBaseDeDonnees(_settings(conninfo, tmp_path))
        s.ouvrir()
        try:
            sim = s.simulation([104])
        finally:
            s.fermer()
    assert (sim.nb_trajets_analyses, sim.trajets_devies, sim.nb_trajets_impossibles) == (0, [], 0)
    assert sim.noeuds_isoles == [6, 7]


def test_simulation_http(client, gest, conninfo):
    assert client.post("/api/simulation", json={"arcs_fermes": [104]}).status_code == 401
    r = client.post("/api/simulation", json={"arcs_fermes": [104]}, headers=gest)
    assert r.status_code == 200 and r.json()["nb_trajets_analyses"] == 10
    assert set(r.json()) == {"arcs_fermes", "nb_trajets_analyses", "trajets_devies", "nb_trajets_impossibles", "detour_moyen_m", "noeuds_isoles"}
    assert client.post("/api/simulation", json={"arcs_fermes": [9999]}, headers=gest).status_code == 404
    for mauvais in ([], [0], [-1], [2**31], ["1); DROP TABLE arc; --"], ["abc"], None):
        assert client.post("/api/simulation", json={"arcs_fermes": mauvais}, headers=gest).status_code == 422, mauvais
    assert _sql(conninfo, "SELECT count(*) FROM arc")[0][0] == 8  # la table existe toujours


def test_requete_trop_longue_est_interrompue_en_503(conninfo, tmp_path):
    s = SourceBaseDeDonnees(_settings(conninfo, tmp_path, db_requete_timeout_s=0.3))
    s.ouvrir()
    try:
        with pytest.raises(ServiceIndisponible, match="trop de temps"):
            s._lire("SELECT pg_sleep(3)")
        assert s._lire("SELECT 1") == [(1,)]  # la connexion reste utilisable après l'annulation
    finally:
        s.fermer()


# --------------------------------------------------------------------- création de compte (scripts/creer_compte.py)

def _charger_script():
    spec = importlib.util.spec_from_file_location("creer_compte_script", RACINE / "scripts" / "creer_compte.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MOT_DE_PASSE_SECRET = "Un-secret-tres-particulier-42"


def _lancer_script(monkeypatch, conninfo, saisies, *arguments, tty=True):
    script = _charger_script()
    monkeypatch.setattr(script, "_stdin_est_un_terminal", lambda: tty)  # sous pytest, stdin n'est pas un terminal
    file = iter(saisies)
    monkeypatch.setattr(script.getpass, "getpass", lambda invite="": next(file))
    return script.main(["--database-url", conninfo, *arguments])


def test_script_cree_un_compte_sans_jamais_afficher_le_mot_de_passe(monkeypatch, capsys, caplog, conninfo):
    caplog.set_level("DEBUG")
    code = _lancer_script(monkeypatch, conninfo, [MOT_DE_PASSE_SECRET, MOT_DE_PASSE_SECRET],
                          "--email", "Nouveau.Gestionnaire@Exemple.MA", "--role", "gestionnaire")
    sortie = capsys.readouterr()
    assert code == 0
    assert "nouveau.gestionnaire@exemple.ma" in sortie.out and "gestionnaire" in sortie.out
    ligne = _sql(conninfo, "SELECT id, email, mot_de_passe_hash, role FROM utilisateur WHERE email = 'nouveau.gestionnaire@exemple.ma'")[0]
    assert ligne[3] == "gestionnaire" and ligne[2].startswith("$argon2") and verifier_mot_de_passe(ligne[2], MOT_DE_PASSE_SECRET)
    for texte in (sortie.out, sortie.err, caplog.text):  # ni mot de passe ni empreinte dans la sortie ou les journaux
        assert MOT_DE_PASSE_SECRET not in texte and ligne[2] not in texte and "$argon2" not in texte
    # et le compte peut se connecter
    with TestClient(create_app(Settings(_env_file=None, mode_fictif=False, jwt_secret="x" * 40, database_url=conninfo))) as c:
        r = c.post("/api/auth/connexion", json={"email": "nouveau.gestionnaire@exemple.ma", "mot_de_passe": MOT_DE_PASSE_SECRET})
        assert r.status_code == 200 and r.json()["role"] == "gestionnaire"


def test_script_refus_sans_rien_creer(monkeypatch, capsys, conninfo):
    def total():
        return _sql(conninfo, "SELECT count(*) FROM utilisateur")[0][0]

    avant = total()
    cas = {
        "deux saisies différentes": ([MOT_DE_PASSE_SECRET, MOT_DE_PASSE_SECRET + "x"], ["--email", "a.b@exemple.ma", "--role", "admin"], 1),
        "mot de passe trop court": (["court", "court"], ["--email", "c.d@exemple.ma", "--role", "admin"], 1),
        "e-mail invalide": ([MOT_DE_PASSE_SECRET, MOT_DE_PASSE_SECRET], ["--email", "pas-un-email", "--role", "admin"], 1),
        "e-mail déjà pris (casse différente)": ([MOT_DE_PASSE_SECRET, MOT_DE_PASSE_SECRET], ["--email", "ADMIN.TEST@exemple.ma", "--role", "admin"], 1),
    }
    for nom, (saisies, arguments, attendu) in cas.items():
        assert _lancer_script(monkeypatch, conninfo, saisies, *arguments) == attendu, nom
        assert MOT_DE_PASSE_SECRET not in capsys.readouterr().err, nom
    assert total() == avant


def test_script_refuse_sans_terminal_et_sans_option_de_mot_de_passe(monkeypatch, capsys, conninfo):
    assert _lancer_script(monkeypatch, conninfo, [], "--email", "z@exemple.ma", "--role", "admin", tty=False) == 2
    assert "terminal interactif" in capsys.readouterr().err
    script = _charger_script()
    for option in ("--password", "--mot-de-passe", "--mdp"):  # aucune option pour passer le mot de passe en argument
        with pytest.raises(SystemExit) as sortie:
            script.main(["--database-url", conninfo, "--email", "z@exemple.ma", "--role", "admin", option, "x"])
        assert sortie.value.code == 2
    with pytest.raises(SystemExit):
        script.main(["--database-url", conninfo, "--email", "z@exemple.ma", "--role", "superuser"])  # rôle hors liste


def test_script_en_vrai_processus_sans_terminal(conninfo):
    """Lancé pour de vrai avec une entrée redirigée (pas de terminal) : refus net, rien d'écrit."""
    r = subprocess.run(
        [sys.executable, str(RACINE / "scripts" / "creer_compte.py"), "--database-url", conninfo, "--email", "proc@exemple.ma", "--role", "admin"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 2 and "terminal interactif" in r.stderr
    assert _sql(conninfo, "SELECT count(*) FROM utilisateur WHERE email = 'proc@exemple.ma'")[0][0] == 0


def test_script_base_injoignable_ne_montre_aucun_detail(monkeypatch, capsys):
    code = _lancer_script(monkeypatch, "postgresql://rxt:secretdb@127.0.0.1:1/rxt", [MOT_DE_PASSE_SECRET, MOT_DE_PASSE_SECRET],
                          "--email", "q@exemple.ma", "--role", "admin")
    erreur = capsys.readouterr().err
    assert code == 1 and "impossible de créer le compte" in erreur
    assert "secretdb" not in erreur and MOT_DE_PASSE_SECRET not in erreur


@pytest.mark.parametrize("email,role,mdp,message", [
    ("pas-un-email", "admin", "mot-de-passe-long-ok", "E-mail invalide"),
    ("a@b.cd", "superuser", "mot-de-passe-long-ok", "Rôle invalide"),
    ("a@b.cd", "admin", "court", "trop court"),
    ("a@b.cd", "admin", "x" * 257, "trop long"),
    ("long.long@exemple.ma", "admin", "long.long@exemple.ma", "identique"),
])
def test_creer_compte_valide_ses_entrees(conninfo, email, role, mdp, message):
    with pytest.raises(comptes.CompteInvalide, match=message):
        comptes.creer_compte(conninfo, email, role, mdp)
