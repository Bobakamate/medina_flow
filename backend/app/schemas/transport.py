"""Lieux, arrêts, stations, itinéraire, lignes."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.commun import (
    Feature,
    FeatureCollection,
    LineString,
    Mode,
    MultiLineString,
    Point,
    Position,
)


class LieuOut(BaseModel):
    id: int
    nom: str
    categorie: str
    position: Position


class ArretProps(BaseModel):
    id: int
    nom: str
    lignes: list[str] = Field(description="Codes des lignes de bus qui desservent l'arrêt, ex. ['L14', 'L18']")


class StationProps(BaseModel):
    id: int
    nom: str
    type: str = Field(description="petit, grand ou à préciser")


ArretsOut = FeatureCollection[Feature[Point, ArretProps]]
StationsOut = FeatureCollection[Feature[Point, StationProps]]


class TypeProche(StrEnum):
    taxi = "taxi"
    bus = "bus"


class ProcheOut(BaseModel):
    id: int
    nom: str
    type: TypeProche
    distance_m: int
    position: Position
    lignes: list[str] = Field(default_factory=list, description="Arrêts de bus seulement")
    type_station: str | None = Field(default=None, description="Stations de taxi seulement : petit, grand, à préciser")


class ItineraireOut(BaseModel):
    mode: Mode
    distance_m: int = Field(description="Mètres, arrondi à l'entier")
    duree_min: int = Field(description="Minutes, arrondi à l'entier (1 au minimum)")
    trace: LineString


class ArretLigneOut(BaseModel):
    id: int
    nom: str
    position: Position
    ordre: int | None = Field(
        default=None,
        description="Rang le long du tracé (1, 2, ...). Null si l'ordre n'a pas pu être déterminé (ligne_arret n'a pas de colonne d'ordre).",
    )


class LigneOut(BaseModel):
    code: str
    nom: str
    depart: str
    arrivee: str
    trace: MultiLineString
    arrets: list[ArretLigneOut]
