"""Génère dev/donnees_fictives.sql à partir du jeu de données fictives de app/sources/donnees_fictives.py.

    .venv\\Scripts\\python scripts/generer_dev_sql.py

Une seule source de vérité : le mode fictif et la base de développement contiennent les mêmes données.
Les longueurs des arcs sont calculées par PostGIS (geography), pas en Python.
"""

import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.sources import donnees_fictives as d  # noqa: E402


def q(valeur) -> str:
    """Littéral SQL (les données viennent de constantes du dépôt, jamais d'un utilisateur)."""
    if valeur is None:
        return "NULL"
    if isinstance(valeur, bool):
        return "true" if valeur else "false"
    if isinstance(valeur, (int, float)):
        return repr(valeur)
    return "'" + str(valeur).replace("'", "''") + "'"


def point(lon, lat) -> str:
    return f"ST_SetSRID(ST_MakePoint({lon}, {lat}), 4326)"


def ligne_wkt(coords) -> str:
    return "LINESTRING(" + ", ".join(f"{lon} {lat}" for lon, lat in coords) + ")"


def inserer(table: str, colonnes: str, lignes: list[str]) -> str:
    return f"INSERT INTO {table} ({colonnes}) VALUES\n  " + ",\n  ".join(lignes) + ";\n"


def main() -> None:
    sql = [
        "-- ============================================================================",
        "-- DONNÉES FICTIVES — fichier généré par scripts/generer_dev_sql.py, ne pas éditer à la main.",
        "-- Rien ici ne vient de la vraie base. À charger après dev/schema.sql.",
        "-- ============================================================================",
        "",
    ]

    degres = Counter(n for s, t in d.ARCS.values() for n in (s, t))
    max_degre = max(degres.values())
    sql.append(inserer("noeud", "id, degre, centralite_pct, geom", [
        f"({i}, {degres[i]}, {round(degres[i] / max_degre * 100, 1)}, {point(lon, lat)})" for i, (lon, lat) in d.NOEUDS.items()
    ]))

    # long_m, cout et cout_inverse sont recalculés par PostGIS juste après l'insertion (double sens).
    sql.append(inserer("arc", "id, source, target, long_m, sens, cout, cout_inverse, charge_pct, geom", [
        f"({a}, {s}, {t}, 0, 'double', 0, 0, {d.CHARGE_PCT[a]}, "
        f"ST_GeomFromText('{ligne_wkt([d.NOEUDS[s], d.NOEUDS[t]])}', 4326))"
        for a, (s, t) in d.ARCS.items()
    ]))
    sql.append("UPDATE arc SET long_m = ST_Length(geom::geography), cout = ST_Length(geom::geography), "
               "cout_inverse = ST_Length(geom::geography);\n")

    sql.append(inserer("arret_bus", "id, nom, geom", [f"({i}, {q(n)}, {point(lon, lat)})" for i, n, lat, lon in d.ARRETS]))

    arrets = {i: (lon, lat) for i, _, lat, lon in d.ARRETS}
    codes = list(d.LIGNES)
    lignes_bus, liens = [], []
    for ligne_id, code in enumerate(codes, start=1):
        nom, depart, arrivee, ids = d.LIGNES[code]
        trace = "MULTILINESTRING((" + ", ".join(f"{arrets[i][0]} {arrets[i][1]}" for i in ids) + "))"
        lignes_bus.append(f"({ligne_id}, {q(code)}, {q(nom)}, {q(depart)}, {q(arrivee)}, ST_GeomFromText('{trace}', 4326))")
        liens += [f"({ligne_id}, {arret_id})" for arret_id in ids]
    sql.append(inserer("ligne_bus", "id, code, nom, depart, arrivee, geom", lignes_bus))
    sql.append(inserer("ligne_arret", "ligne_id, arret_id", liens))

    sql.append(inserer("station_taxi", "id, nom, type, geom", [
        f"({i}, {q(n)}, {q(t)}, {point(lon, lat)})" for i, n, t, lat, lon in d.STATIONS
    ]))
    sql.append(inserer("lieu", "id, nom, categorie, geom", [
        f"({i}, {q(n)}, {q(c)}, {point(lon, lat)})" for i, n, c, lat, lon in d.LIEUX
    ]))

    sql.append(inserer("point_comptage", "id, nom, noeud_id, type_carrefour, feux, cause_observee, photo, geom", [
        f"({q(pid)}, {q(nom)}, {noeud}, {q(tc)}, {q(feux)}, {q(cause)}, {q(photo)}, {point(*d.NOEUDS[noeud])})"
        for pid, (nom, noeud, tc, feux, cause, photo) in d.POINTS_COMPTAGE.items()
    ]))
    sql.append(inserer("branche", "id, point_id, code, rue, direction, arc_id", [
        f"({i}, {q(p)}, {q(c)}, {q(r)}, {q(di)}, {a})" for i, p, c, r, di, a in d.BRANCHES
    ]))
    sql.append(inserer("comptage", "branche_id, jour, creneau, tranche, sens, type_vehicule, nombre", [
        f"({b}, {q(str(j))}, {q(c)}, {t}, {q(s)}, {q(tv)}, {n})" for b, j, c, t, s, tv, n in d.comptages_fictifs()
    ]))
    # Pas d'utilisateur ni de signalement : les comptes de démonstration n'existent qu'en mode fictif.

    sortie = RACINE / "dev" / "donnees_fictives.sql"
    sortie.write_text("\n".join(sql), encoding="utf-8")
    print(f"écrit : {sortie}")


if __name__ == "__main__":
    main()
