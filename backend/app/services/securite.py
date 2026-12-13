"""Hachage des mots de passe (argon2) et jetons JWT."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import Settings
from app.schemas.auth import Utilisateur
from app.schemas.commun import Role

_hasher = PasswordHasher()


class JetonInvalide(Exception):
    pass


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    return _hasher.hash(mot_de_passe)


def verifier_mot_de_passe(empreinte: str, mot_de_passe: str) -> bool:
    try:
        return _hasher.verify(empreinte, mot_de_passe)
    except (VerificationError, InvalidHashError):
        return False


def creer_jeton(utilisateur: Utilisateur, settings: Settings) -> tuple[str, int]:
    """Renvoie (jeton, durée de validité en secondes)."""
    maintenant = datetime.now(UTC)
    duree = timedelta(minutes=settings.jwt_duree_min)
    claims = {
        "sub": str(utilisateur.id),
        "email": utilisateur.email,
        "role": utilisateur.role.value,
        "iat": maintenant,
        "exp": maintenant + duree,
    }
    jeton = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithme)
    return jeton, int(duree.total_seconds())


def decoder_jeton(jeton: str, settings: Settings) -> Utilisateur:
    try:
        claims = jwt.decode(
            jeton,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithme],
            options={"require": ["exp", "sub", "role"]},
        )
        return Utilisateur(id=int(claims["sub"]), email=str(claims.get("email", "")), role=Role(claims["role"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise JetonInvalide() from None
