"""Types communs : énumérations, position, GeoJSON."""

from __future__ import annotations

from enum import StrEnum
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field


class Creneau(StrEnum):
    matin = "matin"
    soir = "soir"
    weekend = "weekend"


class Mode(StrEnum):
    pied = "pied"
    voiture = "voiture"


class NiveauTrafic(StrEnum):
    fluide = "fluide"
    charge = "chargé"
    tres_charge = "très chargé"


class Statut(StrEnum):
    en_attente = "en_attente"
    valide = "valide"
    refuse = "refuse"


class Role(StrEnum):
    gestionnaire = "gestionnaire"
    admin = "admin"


class Sens(StrEnum):
    entrant = "entrant"
    sortant = "sortant"


class Position(BaseModel):
    """Position hors GeoJSON : latitude puis longitude, nommées."""

    lat: float = Field(description="Latitude (degrés)")
    lon: float = Field(description="Longitude (degrés)")


# --- GeoJSON (coordonnées [longitude, latitude]) ---

class Point(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float] = Field(description="[longitude, latitude]")

    @classmethod
    def de(cls, lat: float, lon: float) -> Point:
        return cls(coordinates=(lon, lat))


class LineString(BaseModel):
    type: Literal["LineString"] = "LineString"
    coordinates: list[tuple[float, float]] = Field(description="[[longitude, latitude], ...]")


class MultiLineString(BaseModel):
    type: Literal["MultiLineString"] = "MultiLineString"
    coordinates: list[list[tuple[float, float]]]


G = TypeVar("G")
P = TypeVar("P")
F = TypeVar("F")


class Feature(BaseModel, Generic[G, P]):
    type: Literal["Feature"] = "Feature"
    geometry: G
    properties: P


class FeatureCollection(BaseModel, Generic[F]):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[F]
