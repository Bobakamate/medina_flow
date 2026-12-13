"""Itinéraire."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import SettingsDep, SourceDep
from app.schemas.commun import Creneau, Mode
from app.schemas.transport import ItineraireOut
from app.services.geo import lire_position_dans_zone

router = APIRouter(prefix="/api", tags=["Usager : lieux et transports"])


@router.get(
    "/itineraire",
    response_model=ItineraireOut,
    summary="Plus court chemin entre deux positions",
    responses={
        404: {"description": "Aucun chemin entre les deux positions"},
        422: {"description": "Position hors de Tanger-Médina ou paramètre invalide"},
    },
)
def itineraire(
    source: SourceDep,
    settings: SettingsDep,
    dep: Annotated[str, Query(description="Départ : lat,lon (ex. 35.7843,-5.8131)")],
    arr: Annotated[str, Query(description="Arrivée : lat,lon (ex. 35.7814,-5.8208)")],
    mode: Annotated[Mode, Query(description="pied ou voiture")],
    creneau: Annotated[Creneau, Query(description="Créneau de trafic ; ignoré à pied")] = Creneau.matin,
):
    depart = lire_position_dans_zone(dep, "dep", settings)
    arrivee = lire_position_dans_zone(arr, "arr", settings)
    return source.itineraire(depart, arrivee, mode, creneau)
