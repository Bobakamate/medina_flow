"""Hors mode fictif, sans base joignable : 503 en français. Ne demande aucune vraie base."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

INJOIGNABLE = "postgresql://rxt:x@127.0.0.1:1/rxt"  # personne n'écoute sur le port 1


def _app(tmp_path):
    s = Settings(
        _env_file=None, mode_fictif=False, jwt_secret="s" * 40, database_url=INJOIGNABLE,
        db_timeout_s=1, photos_dossier=str(tmp_path / "p"),
    )
    return create_app(s)


def test_503_en_francais_quand_la_base_est_injoignable(tmp_path):
    with TestClient(_app(tmp_path)) as c:
        for url, params in (("/api/lieux", {"q": "a"}), ("/api/arrets", {}), ("/api/stations", {}),
                            ("/api/stations/proches", {"lat": 35.78, "lon": -5.81, "type": "bus"})):
            r = c.get(url, params=params)
            assert r.status_code == 503, url
            assert r.json() == {"detail": "Base de données indisponible : réessayez dans un instant."}


def test_l_application_demarre_meme_si_la_base_tarde(tmp_path):
    with TestClient(_app(tmp_path)) as c:
        assert c.get("/docs").status_code == 200
