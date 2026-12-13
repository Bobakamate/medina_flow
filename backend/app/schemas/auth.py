"""Connexion et identité."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.commun import Role


@dataclass(frozen=True)
class Utilisateur:
    id: int
    email: str
    role: Role


class ConnexionIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    mot_de_passe: str = Field(min_length=1, max_length=256)


class JetonOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Durée de validité en secondes")
    role: Role
