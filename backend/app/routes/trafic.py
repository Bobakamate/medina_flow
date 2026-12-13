"""Trafic et points de comptage."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import SourceDep
from app.schemas.commun import Creneau
from app.schemas.trafic import FichePointOut, PointComptageOut, TraficOut

router = APIRouter(prefix="/api", tags=["Trafic et comptages"])


@router.get("/trafic", response_model=TraficOut, summary="Niveau de trafic de chaque arc : fluide, chargé, très chargé")
def trafic(source: SourceDep, creneau: Annotated[Creneau, Query(description="matin, soir ou weekend")]):
    return source.trafic(creneau)


@router.get("/points-comptage", response_model=list[PointComptageOut], summary="Points comptés, avec leur débit par créneau")
def points_comptage(source: SourceDep):
    return source.points_comptage()


@router.get(
    "/points-comptage/{id}",
    response_model=FichePointOut,
    summary="Fiche d'un carrefour : débit par branche, types de véhicules, cause observée, photo",
    responses={404: {"description": "Point de comptage introuvable"}},
)
def fiche_point_comptage(
    source: SourceDep,
    id: str,
    creneau: Annotated[Creneau | None, Query(description="Absent : tous les créneaux")] = None,
):
    return source.fiche_point_comptage(id, creneau)
