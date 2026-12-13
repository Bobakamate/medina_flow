"""Espace gestionnaire : indicateurs, simulation, saisie des comptages. Toutes les routes exigent un jeton."""

from __future__ import annotations

from fastapi import APIRouter

from app.deps import Administrateur, Gestion, SourceDep
from app.schemas.admin import IndicateursOut, SimulationIn, SimulationOut
from app.schemas.trafic import ComptageIn, ComptageOut

router = APIRouter(prefix="/api", tags=["Gestionnaire 🔒"])

_AUTH = {401: {"description": "Jeton absent ou invalide"}, 403: {"description": "Droits insuffisants"}}


@router.get("/indicateurs", response_model=IndicateursOut, summary="Indicateurs du graphe 🔒", responses=_AUTH)
def indicateurs(source: SourceDep, _: Gestion):
    return source.indicateurs()


@router.post(
    "/simulation",
    response_model=SimulationOut,
    summary="Simuler la fermeture d'arcs 🔒",
    responses={**_AUTH, 404: {"description": "Arc introuvable"}},
)
def simulation(corps: SimulationIn, source: SourceDep, _: Gestion):
    return source.simulation(corps.arcs_fermes)


@router.post(
    "/comptages",
    response_model=ComptageOut,
    status_code=201,
    summary="Enregistrer un comptage 🔒 (administrateur)",
    responses={**_AUTH, 404: {"description": "Branche introuvable"}},
)
def creer_comptage(corps: ComptageIn, source: SourceDep, _: Administrateur):
    return source.creer_comptage(corps)
