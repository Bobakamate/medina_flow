"""Assemblage d'un itinéraire : tracé continu et durée."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

Coord = tuple[float, float]


def assembler_trace(segments: Iterable[Sequence[Sequence[float]]]) -> list[Coord]:
    """Met bout à bout les géométries des arcs parcourus (déjà orientées dans le sens du trajet).

    Deux arcs consécutifs partagent leur nœud : on ne le répète pas, pour avoir un tracé continu sans doublon.
    Si deux extrémités ne coïncident pas exactement (données imparfaites), on garde les deux points.
    """
    trace: list[Coord] = []
    for segment in segments:
        points = [(float(p[0]), float(p[1])) for p in segment]
        if trace and points and trace[-1] == points[0]:
            points = points[1:]
        trace.extend(points)
    return trace


def duree_minutes(troncons: Iterable[tuple[float, float]], vitesse_kmh: float) -> float:
    """Durée en minutes de tronçons (longueur_m, coefficient d'allongement) parcourus à la vitesse donnée."""
    metres_par_minute = vitesse_kmh * 1000 / 60
    return sum(longueur * coef for longueur, coef in troncons) / metres_par_minute
