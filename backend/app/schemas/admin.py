"""Indicateurs du graphe et simulation de fermeture."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.commun import LineString


class IndicateursOut(BaseModel):
    noeuds: int = Field(description="v")
    arcs: int = Field(description="e")
    composantes_connexes: int = Field(description="p")
    beta: float = Field(description="e / v")
    gamma: float = Field(description="e / (3(v-2))")
    alpha: float = Field(description="(e-v+p) / (2v-5)")


class SimulationIn(BaseModel):
    arcs_fermes: list[Annotated[int, Field(ge=1, le=2_147_483_647)]] = Field(
        min_length=1, max_length=500, description="Identifiants des arcs fermés (dans les deux sens)"
    )


class TrajetDevieOut(BaseModel):
    origine: str = Field(description="Point de comptage de départ (P1, ...)")
    destination: str
    distance_normale_m: int
    distance_deviee_m: int
    detour_m: int
    trace: LineString = Field(description="Nouveau trajet après fermeture")


class SimulationOut(BaseModel):
    arcs_fermes: list[int]
    nb_trajets_analyses: int
    trajets_devies: list[TrajetDevieOut]
    nb_trajets_impossibles: int = Field(description="Trajets sans aucun chemin après fermeture")
    detour_moyen_m: float = Field(description="Moyenne des détours des trajets déviés ; 0 s'il n'y en a pas")
    noeuds_isoles: list[int] = Field(description="Nœuds hors de la plus grande composante connexe après fermeture")
