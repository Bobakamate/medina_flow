"""Connexion, jetons, comptes de démonstration et démarrage de l'application."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from tests.conftest import MDP_ADMIN, MDP_GESTIONNAIRE, fabriquer_settings


def connexion(client, email="gestionnaire@example.test", mdp=MDP_GESTIONNAIRE):
    return client.post("/api/auth/connexion", json={"email": email, "mot_de_passe": mdp})


def test_connexion_ok_et_forme_de_la_reponse(client):
    r = connexion(client)
    assert r.status_code == 200
    corps = r.json()
    assert corps["token_type"] == "bearer" and corps["role"] == "gestionnaire" and corps["expires_in"] == 3600
    assert connexion(client, "ADMIN@example.test", MDP_ADMIN).json()["role"] == "admin"  # e-mail insensible à la casse


@pytest.mark.parametrize("email,mdp", [("gestionnaire@example.test", "faux"), ("inconnu@example.test", "x"), ("", "x")])
def test_connexion_refusee(client, email, mdp):
    r = connexion(client, email, mdp)
    assert r.status_code in (401, 422)
    if r.status_code == 401:
        assert r.json()["detail"] == "E-mail ou mot de passe incorrect."  # même message dans les deux cas


def _jeton_forge(settings, **modif):
    claims = {"sub": "1", "role": "admin", "exp": datetime.now(UTC) + timedelta(minutes=5)}
    claims.update(modif)
    return jwt.encode(claims, modif.pop("cle", None) or settings.jwt_secret, algorithm="HS256")


def test_jeton_expire_mauvaise_signature_ou_role_inconnu(client, settings):
    cas = {
        "expiré": _jeton_forge(settings, exp=datetime.now(UTC) - timedelta(minutes=1)),
        "autre secret": jwt.encode({"sub": "1", "role": "admin", "exp": datetime.now(UTC) + timedelta(minutes=5)}, "y" * 40, algorithm="HS256"),
        "rôle inconnu": _jeton_forge(settings, role="root"),
        "sans exp": jwt.encode({"sub": "1", "role": "admin"}, settings.jwt_secret, algorithm="HS256"),
        "n'importe quoi": "abc.def.ghi",
    }
    for nom, jeton in cas.items():
        r = client.get("/api/indicateurs", headers={"Authorization": f"Bearer {jeton}"})
        assert r.status_code == 401, nom


def test_jeton_invalide_sur_route_a_authentification_optionnelle(client):
    r = client.get("/api/signalements", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401  # un jeton présent mais mauvais n'est pas ignoré en silence


def test_mot_de_passe_jamais_en_clair(settings):
    from app.sources.fictive import SourceFictive

    source = SourceFictive(settings)
    for _, empreinte in source._comptes.values():
        assert empreinte.startswith("$argon2") and MDP_GESTIONNAIRE not in empreinte and MDP_ADMIN not in empreinte


def test_sans_mot_de_passe_de_demo_les_comptes_n_existent_pas(tmp_path):
    s = fabriquer_settings(tmp_path, demo_mdp_gestionnaire=None, demo_mdp_admin=None)
    with TestClient(create_app(s)) as c:
        assert connexion(c, mdp="").status_code in (401, 422)
        assert connexion(c, mdp="nimporte").status_code == 401


# --------------------------------------------------------------------- démarrage

def test_refus_de_demarrer_hors_mode_fictif_sans_secret_jwt():
    base = "postgresql://rxt:x@127.0.0.1:1/rxt"
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, mode_fictif=False, database_url=base)
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, mode_fictif=False, database_url=base, jwt_secret="trop-court")


def test_refus_de_demarrer_hors_mode_fictif_sans_database_url():
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(_env_file=None, mode_fictif=False, jwt_secret="s" * 40)


def test_mode_fictif_est_faux_par_defaut():
    s = Settings(_env_file=None, jwt_secret="s" * 40, database_url="postgresql://rxt:x@127.0.0.1:1/rxt")
    assert s.mode_fictif is False


def test_mode_fictif_sans_secret_en_genere_un_ephemere():
    s = Settings(_env_file=None, mode_fictif=True)
    assert s.jwt_secret and len(s.jwt_secret) >= 32


def test_comptes_de_demo_inoperants_hors_mode_fictif(tmp_path):
    s = Settings(
        _env_file=None, mode_fictif=False, jwt_secret="s" * 40, photos_dossier=str(tmp_path / "p"),
        database_url="postgresql://rxt:x@127.0.0.1:1/rxt", db_timeout_s=1,  # base injoignable
        demo_mdp_gestionnaire=MDP_GESTIONNAIRE, demo_mdp_admin=MDP_ADMIN,
    )
    with TestClient(create_app(s)) as c:
        r = connexion(c)
        # Hors mode fictif, la connexion lit la table utilisateur : les comptes de démo n'existent pas, jamais de jeton.
        assert r.status_code == 503 and "access_token" not in r.text
        # (avec une base joignable, ces identifiants donnent 401 : voir tests/test_etape5_integration.py)


SEUILS_ENV = ("SEUIL_DEBIT_CHARGE_VH", "SEUIL_DEBIT_TRES_CHARGE_VH")


def _sans_seuils_dans_l_environnement(monkeypatch):
    for nom in SEUILS_ENV:
        monkeypatch.delenv(nom, raising=False)


def test_valeur_vide_dans_le_fichier_env_vaut_non_defini(tmp_path, monkeypatch):
    _sans_seuils_dans_l_environnement(monkeypatch)
    fichier = tmp_path / ".env"
    fichier.write_text("MODE_FICTIF=true\nSEUIL_DEBIT_CHARGE_VH=\nSEUIL_DEBIT_TRES_CHARGE_VH=\n", encoding="utf-8")
    s = Settings(_env_file=fichier)
    assert (s.seuil_debit_charge_vh, s.seuil_debit_tres_charge_vh) == (None, None)


def test_seuils_renseignes_dans_le_fichier_env_sont_lus(tmp_path, monkeypatch):
    _sans_seuils_dans_l_environnement(monkeypatch)
    fichier = tmp_path / ".env"
    fichier.write_text("MODE_FICTIF=true\nSEUIL_DEBIT_CHARGE_VH=150\nSEUIL_DEBIT_TRES_CHARGE_VH=450.5\n", encoding="utf-8")
    s = Settings(_env_file=fichier)
    assert (s.seuil_debit_charge_vh, s.seuil_debit_tres_charge_vh) == (150.0, 450.5)


def test_un_seul_seuil_de_debit_est_refuse(tmp_path, monkeypatch):
    _sans_seuils_dans_l_environnement(monkeypatch)
    fichier = tmp_path / ".env"
    fichier.write_text("MODE_FICTIF=true\nSEUIL_DEBIT_CHARGE_VH=150\nSEUIL_DEBIT_TRES_CHARGE_VH=\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="ensemble"):
        Settings(_env_file=fichier)


def test_le_fichier_env_example_reste_valide_et_sans_seuils_de_debit(monkeypatch):
    """Copier .env.example en .env doit donner une configuration valide, sans aucun seuil de débit inventé."""
    from pathlib import Path

    for nom in ("MODE_FICTIF", "JWT_SECRET", "DATABASE_URL", *SEUILS_ENV):
        monkeypatch.delenv(nom, raising=False)
    s = Settings(_env_file=Path(__file__).resolve().parent.parent / ".env.example")
    assert s.mode_fictif is True
    assert (s.seuil_debit_charge_vh, s.seuil_debit_tres_charge_vh) == (None, None)


@pytest.mark.parametrize("valeur", ["pas,une,bbox", "-5.7,35.8,-5.9,35.7"])
def test_zone_bbox_invalide_refusee(valeur):
    with pytest.raises(ValidationError, match="ZONE_BBOX"):
        Settings(_env_file=None, mode_fictif=True, zone_bbox=valeur)


def test_cors_configurable(tmp_path):
    s = fabriquer_settings(tmp_path, cors_origins="http://localhost:3000")
    with TestClient(create_app(s)) as c:
        ok = c.get("/api/stations", headers={"Origin": "http://localhost:3000"})
        autre = c.get("/api/stations", headers={"Origin": "http://evil.example"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in autre.headers
