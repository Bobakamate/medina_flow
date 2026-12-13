"""Dépendances FastAPI : configuration, source de données, authentification."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings
from app.schemas.auth import Utilisateur
from app.schemas.commun import Role
from app.services.geo import BBox, lire_bbox
from app.services.securite import JetonInvalide, decoder_jeton
from app.sources.base import Source

_bearer = HTTPBearer(auto_error=False, description="Jeton obtenu par POST /api/auth/connexion")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_source(request: Request) -> Source:
    return request.app.state.source


SettingsDep = Annotated[Settings, Depends(get_settings)]
SourceDep = Annotated[Source, Depends(get_source)]


def _non_authentifie(message: str) -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def utilisateur_optionnel(
    settings: SettingsDep,
    identifiants: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
) -> Utilisateur | None:
    """Sans jeton : None. Jeton présent mais invalide ou expiré : 401."""
    if identifiants is None:
        return None
    try:
        return decoder_jeton(identifiants.credentials, settings)
    except JetonInvalide:
        raise _non_authentifie("Jeton invalide ou expiré : reconnectez-vous.") from None


def utilisateur_requis(utilisateur: Annotated[Utilisateur | None, Depends(utilisateur_optionnel)]) -> Utilisateur:
    if utilisateur is None:
        raise _non_authentifie("Authentification requise : envoyez le jeton reçu à la connexion.")
    return utilisateur


def exiger_role(*roles: Role):
    def verifier(utilisateur: Annotated[Utilisateur, Depends(utilisateur_requis)]) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(403, "Droits insuffisants pour cette action.")
        return utilisateur

    return verifier


UtilisateurOptionnel = Annotated[Utilisateur | None, Depends(utilisateur_optionnel)]
Gestion = Annotated[Utilisateur, Depends(exiger_role(Role.gestionnaire, Role.admin))]
Administrateur = Annotated[Utilisateur, Depends(exiger_role(Role.admin))]


def bbox_optionnelle(
    bbox: Annotated[
        str | None,
        Query(description="Zone visible : minLon,minLat,maxLon,maxLat (ex. -5.83,35.77,-5.79,35.80). Absent : tout le réseau."),
    ] = None,
) -> BBox | None:
    return lire_bbox(bbox)


BBoxDep = Annotated[BBox | None, Depends(bbox_optionnelle)]
