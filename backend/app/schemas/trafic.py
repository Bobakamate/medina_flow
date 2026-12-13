"""Trafic, points de comptage, comptages."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.commun import (
    Creneau,
    Feature,
    FeatureCollection,
    LineString,
    NiveauTrafic,
    Position,
    Sens,
)


class SourceNiveau(StrEnum):
    charge_theorique = "charge_theorique"
    comptage = "comptage"


class ArcTraficProps(BaseModel):
    id: int
    niveau: NiveauTrafic
    source: SourceNiveau = Field(description="« comptage » : niveau tiré du débit compté ; « charge_theorique » : tiré de charge_pct")
    charge_pct: float | None = None
    debit_vh: float | None = Field(default=None, description="Véhicules par heure, si l'arc correspond à une branche comptée")


class TraficOut(BaseModel):
    creneau: Creneau
    arcs: FeatureCollection[Feature[LineString, ArcTraficProps]]


class DebitsParCreneau(BaseModel):
    matin: float | None = None
    soir: float | None = None
    weekend: float | None = None


class PointComptageOut(BaseModel):
    id: str = Field(description="P1, P2, ...")
    nom: str
    position: Position
    type_carrefour: str | None = None
    debit_vh: DebitsParCreneau = Field(
        description="Véhicules par heure : somme des débits entrants des branches (sens « entrant » seulement) ; null si aucun comptage"
    )


class BrancheOut(BaseModel):
    id: int
    code: str = Field(description="B1, B2, ...")
    rue: str
    direction: str
    arc_id: int | None = None
    debit_vh: float | None = Field(description="Véhicules par heure, les deux sens ; null si aucun comptage sur ce créneau")
    vehicules: dict[str, int] = Field(description="Nombre de véhicules comptés par type, sur le créneau")


class FicheCreneauOut(BaseModel):
    creneau: Creneau
    debit_vh: float | None = Field(description="Débit du point : sens « entrant » seulement. Les branches ci-dessous gardent les deux sens.")
    branches: list[BrancheOut]


class FichePointOut(BaseModel):
    id: str
    nom: str
    position: Position
    type_carrefour: str | None = None
    feux: bool | None = None
    cause_observee: str | None = None
    photo_url: str | None = Field(default=None, description="Chemin relatif (/photos/...) ou null")
    creneaux: list[FicheCreneauOut] = Field(description="Un seul élément si le paramètre creneau est donné, sinon tous")


class ComptageIn(BaseModel):
    branche: int = Field(ge=1, le=2_147_483_647, description="Identifiant (id) de la branche")
    jour: date
    creneau: Creneau
    tranche: int = Field(ge=1, le=3)
    sens: Sens
    type: str = Field(min_length=1, max_length=50, description="Type de véhicule")
    nombre: int = Field(ge=0, le=100_000)


class ComptageOut(ComptageIn):
    id: int
