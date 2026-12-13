"""Jeu de données FICTIVES pour le mode fictif. Rien ici ne vient de la vraie base.

Positions approximatives autour de la Médina, uniquement pour dessiner quelque chose de plausible.
Les coordonnées sont stockées en (lon, lat), comme dans PostGIS/GeoJSON.
"""

from __future__ import annotations

from datetime import date

# --- Graphe : 7 nœuds, 8 arcs ---
NOEUDS: dict[int, tuple[float, float]] = {
    1: (-5.8150, 35.7870),
    2: (-5.8130, 35.7870),
    3: (-5.8110, 35.7870),
    4: (-5.8150, 35.7850),
    5: (-5.8130, 35.7850),
    6: (-5.8110, 35.7850),
    7: (-5.8130, 35.7830),
}
ARCS: dict[int, tuple[int, int]] = {  # id -> (source, target)
    101: (1, 2),
    102: (2, 3),
    103: (4, 5),
    104: (5, 6),
    105: (1, 4),
    106: (2, 5),
    107: (3, 6),
    108: (5, 7),
}
CHARGE_PCT: dict[int, float] = {101: 25, 102: 48, 103: 62, 104: 81, 105: 30, 106: 74, 107: 35, 108: 55}
FACTEUR_CHARGE_CRENEAU = {"matin": 1.0, "soir": 1.15, "weekend": 0.7}

# --- Lieux : (id, nom, categorie, lat, lon) ---
LIEUX = [
    (1, "Grand Socco", "place", 35.7862, -5.8136),
    (2, "Petit Socco", "place", 35.7870, -5.8120),
    (3, "Kasbah", "monument", 35.7885, -5.8115),
    (4, "Port de Tanger-Ville", "port", 35.7880, -5.8010),
    (5, "Gare de Tanger-Ville", "gare", 35.7745, -5.7960),
    (6, "Hôpital Mohammed V", "santé", 35.7790, -5.8070),
    (7, "Marché Marshan", "marché", 35.7905, -5.8210),
]

# --- Arrêts de bus : (id, nom, lat, lon) ; les lignes sont déduites de LIGNES ---
ARRETS = [
    (1, "Grand Socco", 35.7862, -5.8136),
    (2, "Place de la Kasbah", 35.7885, -5.8115),
    (3, "Port", 35.7880, -5.8010),
    (4, "Gare Tanger-Ville", 35.7745, -5.7960),
    (5, "Marshan", 35.7905, -5.8210),
    (6, "Arrêt provisoire", 35.7950, -5.8000),  # volontairement sans ligne : teste le cas « lignes: [] »
]

# --- Stations de taxi : (id, nom, type, lat, lon) ---
STATIONS = [
    (1, "Grand Socco (petits taxis)", "petit", 35.7860, -5.8140),
    (2, "Port (grands taxis)", "grand", 35.7878, -5.8015),
    (3, "Gare (grands taxis)", "grand", 35.7748, -5.7965),
    (4, "Marshan", "à préciser", 35.7902, -5.8205),
]

# --- Lignes de bus : code -> (nom, départ, arrivée, [id d'arrêts dans l'ordre]) ---
LIGNES: dict[str, tuple[str, str, str, list[int]]] = {
    "L14": ("Marshan – Gare", "Marshan", "Gare Tanger-Ville", [5, 2, 1, 3, 4]),
    "L18": ("Grand Socco – Gare", "Grand Socco", "Gare Tanger-Ville", [1, 4]),
    "L21": ("Kasbah – Port", "Place de la Kasbah", "Port", [2, 3]),
}

# --- Points de comptage : id -> (nom, nœud, type_carrefour, feux, cause_observee, photo) ---
POINTS_COMPTAGE = {
    "P1": ("Carrefour Grand Socco", 2, "croisement", True, "Stationnement en double file", None),
    "P2": ("Carrefour Marshan", 5, "giratoire", False, "Marché et traversées de piétons", None),
}

# --- Branches : (id, point_id, code, rue, direction, arc_id) ---
BRANCHES = [
    (1, "P1", "B1", "Rue fictive A", "ouest", 101),
    (2, "P1", "B2", "Rue fictive B", "est", 102),
    (3, "P1", "B3", "Rue fictive C", "sud", 106),
    (4, "P2", "B1", "Rue fictive D", "ouest", 103),
    (5, "P2", "B2", "Rue fictive E", "est", 104),
    (6, "P2", "B3", "Rue fictive C", "nord", 106),
    (7, "P2", "B4", "Rue fictive F", "sud", 108),
]

TYPES_VEHICULES = ["voiture", "moto", "bus", "camion"]
JOUR_PAR_CRENEAU = {"matin": date(2026, 3, 10), "soir": date(2026, 3, 10), "weekend": date(2026, 3, 14)}
FACTEUR_COMPTAGE_CRENEAU = {"matin": 1.0, "soir": 1.3, "weekend": 0.6}
POIDS_TYPE = {"voiture": 10, "moto": 4, "bus": 1, "camion": 2}


def comptages_fictifs():
    """Génère (branche_id, jour, creneau, tranche, sens, type, nombre), de façon déterministe."""
    for branche_id, *_ in BRANCHES:
        for creneau, jour in JOUR_PAR_CRENEAU.items():
            for tranche in (1, 2, 3):
                for sens in ("entrant", "sortant"):
                    for type_v in TYPES_VEHICULES:
                        base = POIDS_TYPE[type_v] + (branche_id * 3 + tranche * 2 + (sens == "sortant")) % 5
                        yield branche_id, jour, creneau, tranche, sens, type_v, round(base * FACTEUR_COMPTAGE_CRENEAU[creneau])
