"""Point d'entrée : fabrique de l'application FastAPI.

Lancer :  uvicorn app.main:create_app --factory --reload     (voir README.md)
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings
from app.erreurs import ErreurMetier
from app.routes import admin, auth, itineraire, signalements, trafic, transport
from app.sources.base import Source
from app.sources.base_de_donnees import SourceBaseDeDonnees
from app.sources.fictive import SourceFictive


def create_app(settings: Settings | None = None, source: Source | None = None) -> FastAPI:
    # Settings() lève une erreur claire si JWT_SECRET manque hors mode fictif : l'application refuse alors de démarrer.
    settings = settings or Settings()
    if source is None:
        source = SourceFictive(settings) if settings.mode_fictif else SourceBaseDeDonnees(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        source.ouvrir()
        try:
            yield
        finally:
            source.fermer()

    app = FastAPI(
        lifespan=lifespan,
        title="Réseau de transport de Tanger-Médina",
        version="0.1.0",
        description=(
            "API REST de l'application mobile (usager et gestionnaire). "
            + ("**MODE FICTIF : toutes les données sont inventées.** " if settings.mode_fictif else "")
            + "Les routes marquées 🔒 demandent un jeton (bouton « Authorize »)."
        ),
    )
    app.state.settings = settings
    app.state.source = source

    if settings.cors_liste:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_liste,
            allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    @app.exception_handler(ErreurMetier)
    async def _erreur_metier(_: Request, exc: ErreurMetier):
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

    for module in (transport, itineraire, trafic, signalements, auth, admin):
        app.include_router(module.router)

    # Photos des signalements : noms aléatoires générés par le serveur (ce n'est pas une route d'API JSON).
    dossier = Path(settings.photos_dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    app.mount("/photos", StaticFiles(directory=dossier), name="photos")

    return app
