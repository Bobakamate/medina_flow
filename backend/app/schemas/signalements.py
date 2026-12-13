"""Signalements."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.commun import Position, Statut


class SignalementOut(BaseModel):
    id: int
    type: str
    commentaire: str | None = None
    photo_url: str | None = Field(default=None, description="Chemin relatif (/photos/...) ou null")
    statut: Statut
    cree_le: datetime
    position: Position


class SignalementMajIn(BaseModel):
    statut: Literal["valide", "refuse"]
