"""Connexion."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.deps import SettingsDep, SourceDep
from app.schemas.auth import ConnexionIn, JetonOut
from app.services.securite import creer_jeton

router = APIRouter(prefix="/api", tags=["Connexion"])


@router.post(
    "/auth/connexion",
    response_model=JetonOut,
    summary="Se connecter (e-mail et mot de passe) et recevoir un jeton",
    responses={401: {"description": "E-mail ou mot de passe incorrect"}},
)
def connexion(corps: ConnexionIn, source: SourceDep, settings: SettingsDep):
    utilisateur = source.authentifier(corps.email, corps.mot_de_passe)
    if utilisateur is None:
        raise HTTPException(401, "E-mail ou mot de passe incorrect.", headers={"WWW-Authenticate": "Bearer"})
    jeton, expire = creer_jeton(utilisateur, settings)
    return JetonOut(access_token=jeton, expires_in=expire, role=utilisateur.role)
