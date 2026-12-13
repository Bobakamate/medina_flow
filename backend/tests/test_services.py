"""Formules métier, isolément."""

from datetime import date

import pytest

from app.schemas.commun import NiveauTrafic
from app.services.debit import LigneComptage, debit_point_comptage, debit_vehicules_par_heure, sommer_debits_branches
from app.services.geo import LatLon, distance_m, parse_bbox_texte
from app.services.indicateurs import calculer_indicateurs
from app.services.niveaux import coefficient_duree, niveau_arc, niveau_depuis_charge
from app.services.photos import detecter_type
from tests.conftest import SEUILS_DEBIT_DE_TEST, fabriquer_settings


def test_debit_somme_sur_minutes_comptees_fois_60():
    j = date(2026, 3, 10)
    lignes = [LigneComptage(j, t, s, "voiture", 10) for t in (1, 2, 3) for s in ("entrant", "sortant")]
    # 60 véhicules sur 3 tranches x 15 min = 45 min  ->  60 / 45 x 60 = 80 véh/h
    assert debit_vehicules_par_heure(lignes, 15) == 80.0
    assert debit_vehicules_par_heure([], 15) is None


def test_debit_du_point_ne_compte_que_le_sens_entrant():
    j = date(2026, 3, 10)

    def branche(entrant, sortant):
        return [LigneComptage(j, 1, "entrant", "voiture", entrant), LigneComptage(j, 1, "sortant", "voiture", sortant)]

    b1, b2 = branche(10, 40), branche(20, 5)
    # Une tranche de 15 min : 4 tranches par heure.
    assert debit_vehicules_par_heure(b1, 15) == 200.0  # branche : les deux sens (50 véhicules)
    assert debit_vehicules_par_heure(b2, 15) == 100.0
    assert debit_point_comptage([b1, b2], 15) == 120.0  # point : entrants seulement, (10 + 20) x 4
    assert debit_point_comptage([[LigneComptage(j, 1, "sortant", "voiture", 9)]], 15) is None


def test_somme_des_debits_entrants_des_branches():
    assert sommer_debits_branches([180.04, 90.0, None]) == 270.0  # chaque branche arrondie à 0,1, les branches sans comptage ignorées
    assert sommer_debits_branches([None, None]) is None and sommer_debits_branches([]) is None
    assert sommer_debits_branches([0.0]) == 0.0  # un comptage à zéro n'est pas « aucun comptage »


def test_debit_deux_jours_comptent_deux_fois_les_minutes():
    lignes = [LigneComptage(date(2026, 3, d), 1, "entrant", "voiture", 15) for d in (10, 11)]
    assert debit_vehicules_par_heure(lignes, 15) == 60.0  # 30 véhicules / 30 min x 60


def test_niveaux_depuis_charge_pct(tmp_path):
    s = fabriquer_settings(tmp_path)
    attendu = {0: "fluide", 39.9: "fluide", 40: "chargé", 70: "chargé", 70.1: "très chargé", 100: "très chargé"}
    for charge, niveau in attendu.items():
        assert niveau_depuis_charge(charge, s).value == niveau


def test_niveau_arc_prefere_le_debit_seulement_si_seuils_configures(tmp_path):
    sans = fabriquer_settings(tmp_path)
    assert niveau_arc(10, 999, sans)[1].value == "charge_theorique"
    avec = fabriquer_settings(tmp_path, **SEUILS_DEBIT_DE_TEST)
    assert niveau_arc(10, 999, avec) == (NiveauTrafic.tres_charge, niveau_arc(10, 999, avec)[1])
    assert niveau_arc(10, 999, avec)[1].value == "comptage"
    assert niveau_arc(10, None, avec)[1].value == "charge_theorique"


def test_coefficients_de_duree(tmp_path):
    s = fabriquer_settings(tmp_path)
    assert [coefficient_duree(n, s) for n in NiveauTrafic] == [1.0, 1.25, 1.5]


def test_indicateurs_valeurs_connues():
    # v=5, e=6, p=1 : beta=1.2 ; gamma=6/9 ; alpha=(6-5+1)/5=0.4
    r = calculer_indicateurs(v=5, e=6, p=1)
    assert (r.beta, r.gamma, r.alpha) == (1.2, 0.6667, 0.4)
    with pytest.raises(ValueError):
        calculer_indicateurs(v=2, e=1, p=1)


def test_distance_haversine_un_degre_de_latitude():
    assert distance_m(LatLon(35.0, -5.8), LatLon(36.0, -5.8)) == pytest.approx(111_195, abs=50)


def test_parse_bbox():
    assert tuple(parse_bbox_texte("-5.9, 35.7, -5.7, 35.8")) == (-5.9, 35.7, -5.7, 35.8)
    for mauvais in ("1,2,3", "a,b,c,d", "5,35,4,36", "nan,0,1,1"):
        with pytest.raises(ValueError):
            parse_bbox_texte(mauvais)


def test_detecter_type_par_le_contenu():
    assert detecter_type(b"\xff\xd8\xff\xe0") == "image/jpeg"
    assert detecter_type(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert detecter_type(b"RIFF\x00\x00\x00\x00WEBP") == "image/webp"
    assert detecter_type(b"GIF89a") is None
