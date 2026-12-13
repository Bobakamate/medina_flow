"""Lecture des positions et des bbox, contrôle de la zone, distances.

Convention : l'API reçoit « lat,lon » ; GeoJSON et PostGIS utilisent [lon, lat].
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, NamedTuple

from fastapi import HTTPException

if TYPE_CHECKING:
    from app.config import Settings


class LatLon(NamedTuple):
    lat: float
    lon: float


class BBox(NamedTuple):
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    def contient(self, pos: LatLon) -> bool:
        return self.min_lon <= pos.lon <= self.max_lon and self.min_lat <= pos.lat <= self.max_lat


def parse_bbox_texte(texte: str) -> BBox:
    """« minLon,minLat,maxLon,maxLat » -> BBox. Lève ValueError (message en français)."""
    morceaux = [m.strip() for m in texte.split(",")]
    if len(morceaux) != 4:
        raise ValueError("attendu : minLon,minLat,maxLon,maxLat (4 nombres séparés par des virgules)")
    try:
        min_lon, min_lat, max_lon, max_lat = (float(m) for m in morceaux)
    except ValueError:
        raise ValueError("les quatre valeurs doivent être des nombres") from None
    valeurs = (min_lon, min_lat, max_lon, max_lat)
    if not all(math.isfinite(v) for v in valeurs):
        raise ValueError("les quatre valeurs doivent être des nombres finis")
    if not (-180 <= min_lon < max_lon <= 180 and -90 <= min_lat < max_lat <= 90):
        raise ValueError("il faut minLon < maxLon, minLat < maxLat, longitudes dans [-180, 180] et latitudes dans [-90, 90]")
    return BBox(min_lon, min_lat, max_lon, max_lat)


def lire_bbox(texte: str | None) -> BBox | None:
    if texte is None or not texte.strip():
        return None
    try:
        return parse_bbox_texte(texte)
    except ValueError as e:
        raise HTTPException(
            422, f"Paramètre « bbox » invalide ({e}). Exemple : -5.83,35.77,-5.79,35.80."
        ) from None


def lire_lat_lon(texte: str, nom: str) -> LatLon:
    """« lat,lon » -> LatLon. 422 en français si le format est mauvais."""
    exemple = f"Exemple : {nom}=35.7843,-5.8131."
    morceaux = [m.strip() for m in texte.split(",")]
    if len(morceaux) != 2:
        raise HTTPException(422, f"Paramètre « {nom} » invalide : attendu « lat,lon ». {exemple}")
    try:
        lat, lon = float(morceaux[0]), float(morceaux[1])
    except ValueError:
        raise HTTPException(422, f"Paramètre « {nom} » invalide : latitude et longitude doivent être des nombres. {exemple}") from None
    return verifier_coordonnees(LatLon(lat, lon), nom)


def verifier_coordonnees(pos: LatLon, nom: str) -> LatLon:
    if not (math.isfinite(pos.lat) and math.isfinite(pos.lon) and -90 <= pos.lat <= 90 and -180 <= pos.lon <= 180):
        raise HTTPException(
            422,
            f"Paramètre « {nom} » invalide : la latitude doit être entre -90 et 90 et la longitude entre -180 et 180 "
            "(ordre « lat,lon »).",
        )
    return pos


def verifier_dans_zone(pos: LatLon, settings: Settings, nom: str) -> LatLon:
    """422 si la position est hors de la zone Tanger-Médina."""
    verifier_coordonnees(pos, nom)
    if not settings.zone.contient(pos):
        raise HTTPException(
            422,
            f"La position « {nom} » ({pos.lat:.5f}, {pos.lon:.5f}) est hors de la zone Tanger-Médina : "
            "le service ne couvre que cette zone.",
        )
    return pos


def lire_position_dans_zone(texte: str, nom: str, settings: Settings) -> LatLon:
    return verifier_dans_zone(lire_lat_lon(texte, nom), settings, nom)


def distance_m(a: LatLon, b: LatLon) -> float:
    """Distance haversine en mètres (rayon terrestre moyen)."""
    r = 6_371_008.8
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dphi = p2 - p1
    dl = math.radians(b.lon - a.lon)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))
