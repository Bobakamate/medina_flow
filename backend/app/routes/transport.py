"""Lieux, arrêts, stations, stations proches, lignes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import BBoxDep, SettingsDep, SourceDep
from app.schemas.transport import ArretsOut, LieuOut, LigneOut, ProcheOut, StationsOut, TypeProche
from app.services.geo import LatLon, verifier_dans_zone

router = APIRouter(prefix="/api", tags=["Usager : lieux et transports"])


@router.get("/lieux", response_model=list[LieuOut], summary="Rechercher un lieu par son nom")
def lieux(
    source: SourceDep,
    q: Annotated[str, Query(min_length=1, max_length=100, description="Texte tapé (sans tenir compte des accents ni de la casse)")],
):
    return source.lieux(q.strip())


@router.get("/arrets", response_model=ArretsOut, summary="Arrêts de bus avec leurs lignes (GeoJSON)")
def arrets(source: SourceDep, bbox: BBoxDep):
    return source.arrets(bbox)


@router.get("/stations", response_model=StationsOut, summary="Stations de taxi (GeoJSON)")
def stations(source: SourceDep, bbox: BBoxDep):
    return source.stations(bbox)


@router.get(
    "/stations/proches",
    response_model=list[ProcheOut],
    summary="Les n stations de taxi ou arrêts de bus les plus proches, avec la distance",
    responses={422: {"description": "Position hors de Tanger-Médina ou paramètre invalide"}},
)
def stations_proches(
    source: SourceDep,
    settings: SettingsDep,
    lat: Annotated[float, Query(description="Latitude")],
    lon: Annotated[float, Query(description="Longitude")],
    type_: Annotated[TypeProche, Query(alias="type", description="taxi ou bus")],
    n: Annotated[int, Query(ge=1, le=20, description="Nombre de résultats")] = 3,
):
    pos = verifier_dans_zone(LatLon(lat, lon), settings, "lat,lon")
    return source.proches(pos, type_, n)


@router.get(
    "/lignes/{code}",
    response_model=LigneOut,
    summary="Tracé et arrêts d'une ligne de bus",
    responses={404: {"description": "Ligne introuvable"}},
)
def ligne(source: SourceDep, code: str):
    return source.ligne(code)
