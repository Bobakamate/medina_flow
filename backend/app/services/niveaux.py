"""Niveau de trafic d'un arc, et allongement de la durée en voiture."""

from __future__ import annotations

from app.config import Settings
from app.schemas.commun import NiveauTrafic
from app.schemas.trafic import SourceNiveau


def niveau_depuis_charge(charge_pct: float, settings: Settings) -> NiveauTrafic:
    """< seuil_charge fluide ; de seuil_charge à seuil_tres_charge inclus : chargé ; au-dessus : très chargé."""
    if charge_pct < settings.seuil_charge_pct_charge:
        return NiveauTrafic.fluide
    if charge_pct <= settings.seuil_charge_pct_tres_charge:
        return NiveauTrafic.charge
    return NiveauTrafic.tres_charge


def seuils_debit_configures(settings: Settings) -> bool:
    return settings.seuil_debit_charge_vh is not None and settings.seuil_debit_tres_charge_vh is not None


def niveau_depuis_debit(debit_vh: float, settings: Settings) -> NiveauTrafic:
    if not seuils_debit_configures(settings):
        raise ValueError("Les seuils de débit ne sont pas configurés.")
    if debit_vh < settings.seuil_debit_charge_vh:
        return NiveauTrafic.fluide
    if debit_vh <= settings.seuil_debit_tres_charge_vh:
        return NiveauTrafic.charge
    return NiveauTrafic.tres_charge


def niveau_arc(charge_pct: float | None, debit_vh: float | None, settings: Settings) -> tuple[NiveauTrafic, SourceNiveau]:
    """Débit compté si on l'a et si les seuils sont configurés ; sinon charge théorique."""
    if debit_vh is not None and seuils_debit_configures(settings):
        return niveau_depuis_debit(debit_vh, settings), SourceNiveau.comptage
    if charge_pct is None:
        raise ValueError("Ni débit exploitable ni charge_pct pour cet arc.")
    return niveau_depuis_charge(charge_pct, settings), SourceNiveau.charge_theorique


def coefficient_duree(niveau: NiveauTrafic, settings: Settings) -> float:
    if niveau == NiveauTrafic.tres_charge:
        return settings.coef_duree_tres_charge
    if niveau == NiveauTrafic.charge:
        return settings.coef_duree_charge
    return 1.0
