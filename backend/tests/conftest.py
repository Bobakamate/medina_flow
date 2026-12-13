from functools import cache

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services import securite


@pytest.fixture(scope="session", autouse=True)
def _hachage_argon2_une_seule_fois():
    """argon2 est volontairement lent : on ne hache chaque mot de passe de test qu'une fois par session.

    Seul le hachage est mis en cache ; la vérification (verifier_mot_de_passe) reste réelle,
    donc les tests de connexion exercent toujours argon2.
    """
    vrai = securite.hacher_mot_de_passe
    securite.hacher_mot_de_passe = cache(vrai)
    yield
    securite.hacher_mot_de_passe = vrai

# Seuils de débit POUR LES TESTS SEULEMENT (véhicules/heure). Ils ne reflètent aucune décision du groupe,
# qui n'a pas encore fixé les vrais seuils (SEUIL_DEBIT_*_VH est vide par défaut).
SEUIL_DEBIT_CHARGE_VH_DE_TEST = 100.0
SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST = 300.0
SEUILS_DEBIT_DE_TEST = {
    "seuil_debit_charge_vh": SEUIL_DEBIT_CHARGE_VH_DE_TEST,
    "seuil_debit_tres_charge_vh": SEUIL_DEBIT_TRES_CHARGE_VH_DE_TEST,
}

MDP_GESTIONNAIRE = "mdp-test-gestionnaire"
MDP_ADMIN = "mdp-test-admin"
# Jamais de lecture du vrai .env dans les tests : tout est passé explicitement.
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def fabriquer_settings(tmp_path, **autres) -> Settings:
    base = dict(
        mode_fictif=True,
        jwt_secret="x" * 40,
        demo_mdp_gestionnaire=MDP_GESTIONNAIRE,
        demo_mdp_admin=MDP_ADMIN,
        photos_dossier=str(tmp_path / "photos"),
    )
    base.update(autres)
    return Settings(_env_file=None, **base)


@pytest.fixture
def settings(tmp_path):
    return fabriquer_settings(tmp_path)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


def _jeton(client, email, mdp):
    r = client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": mdp})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def entete_gestionnaire(client):
    return _jeton(client, "gestionnaire@example.test", MDP_GESTIONNAIRE)


@pytest.fixture
def entete_admin(client):
    return _jeton(client, "admin@example.test", MDP_ADMIN)
