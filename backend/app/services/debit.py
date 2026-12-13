"""Débit d'une branche : somme des comptages du créneau / minutes comptées x 60 (véhicules par heure)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class LigneComptage:
    jour: date
    tranche: int
    sens: str
    type_vehicule: str
    nombre: int


def debit_vehicules_par_heure(lignes: Iterable[LigneComptage], duree_tranche_min: int) -> float | None:
    """Débit en véhicules/heure sur les lignes données (un seul créneau, une seule branche).

    Minutes comptées = nombre de couples (jour, tranche) distincts x durée d'une tranche.
    Les deux sens comptés sur une même tranche partagent les mêmes minutes.
    Renvoie None s'il n'y a aucun comptage.
    """
    lignes = list(lignes)
    if not lignes:
        return None
    minutes = len({(c.jour, c.tranche) for c in lignes}) * duree_tranche_min
    total = sum(c.nombre for c in lignes)
    return round(total / minutes * 60, 1)


def sommer_debits_branches(debits_entrants: Iterable[float | None]) -> float | None:
    """Débit d'un point à partir des débits entrants de ses branches (None = branche sans comptage, ignorée).

    Même résultat que debit_point_comptage, pour les débits déjà calculés par branche (arrondis à 0,1 comme là-bas).
    """
    valeurs = [round(d, 1) for d in debits_entrants if d is not None]
    return round(sum(valeurs), 1) if valeurs else None


def debit_point_comptage(lignes_par_branche: Iterable[Iterable[LigneComptage]], duree_tranche_min: int) -> float | None:
    """Débit d'un point de comptage : somme, sur ses branches, du débit du seul sens « entrant ».

    Un véhicule qui traverse le carrefour est compté « entrant » sur une branche et « sortant » sur une autre :
    additionner les deux sens le compterait deux fois. Le débit d'une branche (ou d'un arc) garde, lui, les deux sens.
    Renvoie None si aucune branche n'a de comptage entrant.
    """
    debits = [
        d
        for lignes in lignes_par_branche
        if (d := debit_vehicules_par_heure([c for c in lignes if c.sens == "entrant"], duree_tranche_min)) is not None
    ]
    return round(sum(debits), 1) if debits else None
