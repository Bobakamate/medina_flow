"""Indicateurs du graphe. e = arcs, v = nœuds, p = composantes connexes."""

from __future__ import annotations

from app.schemas.admin import IndicateursOut


def calculer_indicateurs(v: int, e: int, p: int) -> IndicateursOut:
    """β = e/v ; γ = e / (3(v-2)) ; α = (e-v+p) / (2v-5)."""
    if v < 3:
        raise ValueError("Il faut au moins 3 nœuds pour calculer γ et α.")
    return IndicateursOut(
        noeuds=v,
        arcs=e,
        composantes_connexes=p,
        beta=round(e / v, 4),
        gamma=round(e / (3 * (v - 2)), 4),
        alpha=round((e - v + p) / (2 * v - 5), 4),
    )
