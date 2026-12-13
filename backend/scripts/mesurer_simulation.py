"""Mesure le temps de réponse de POST /api/simulation (méthode Source.simulation, sans HTTP).

Trois usages :
  python scripts/mesurer_simulation.py --dev
      jeu de développement (base Docker de dev/, lue seulement) ;
  python scripts/mesurer_simulation.py --synthetique [--noeuds 4947 --arcs 7000 --points 12]
      grille aléatoire de la taille du vrai graphe, créée dans un schéma temporaire supprimé ensuite ;
  python scripts/mesurer_simulation.py --reelle
      la vraie base (DATABASE_URL), en LECTURE SEULE : la simulation ne fait que des SELECT.
Options communes : --database-url, --fermes K (nombre d'arcs fermés, tirés au hasard), --repetitions R.
Rien n'est modifié hors du schéma temporaire du mode --synthetique. Mot de passe de la base : via DATABASE_URL.
"""

import argparse
import os
import random
import secrets
import statistics
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import psycopg  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
from psycopg import sql  # noqa: E402
from psycopg.conninfo import make_conninfo  # noqa: E402

from app.config import Settings  # noqa: E402
from app.sources.base_de_donnees import SourceBaseDeDonnees  # noqa: E402


def url_base(argument: str | None) -> str:
    url = argument or os.environ.get("DATABASE_URL") or dotenv_values(RACINE / ".env").get("DATABASE_URL")
    if not url:
        sys.exit("Erreur : renseignez DATABASE_URL (environnement ou .env) ou --database-url.")
    return url


def creer_grille(conn, noeuds: int, arcs: int, points: int, graine: int) -> None:
    """Grille cols×lignes dont on retire des arcs au hasard jusqu'à `arcs`, en gardant un graphe connexe (arbre couvrant)."""
    hasard = random.Random(graine)
    cols = round(noeuds ** 0.5)
    lignes = -(-noeuds // cols)
    n = cols * lignes
    x0, y0, pas = -5.85, 35.74, 0.0004
    cle = lambda c, l: l * cols + c + 1  # noqa: E731
    candidats = [(cle(c, l), cle(c + 1, l)) for l in range(lignes) for c in range(cols - 1)]
    candidats += [(cle(c, l), cle(c, l + 1)) for l in range(lignes - 1) for c in range(cols)]
    hasard.shuffle(candidats)
    parent = list(range(n + 1))

    def racine(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    gardes, restes = [], []
    for a, b in candidats:  # Kruskal : d'abord un arbre couvrant, puis on complète
        ra, rb = racine(a), racine(b)
        if ra != rb:
            parent[ra] = rb
            gardes.append((a, b))
        else:
            restes.append((a, b))
    gardes += restes[: max(0, arcs - len(gardes))]
    pos = lambda i: (x0 + ((i - 1) % cols) * pas, y0 + ((i - 1) // cols) * pas)  # noqa: E731
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO noeud (id, degre, geom) VALUES (%s, 0, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
            [(i, *pos(i)) for i in range(1, n + 1)],
        )
        lignes_arc = []
        for k, (a, b) in enumerate(gardes, start=1):
            (xa, ya), (xb, yb) = pos(a), pos(b)
            sens_unique = hasard.random() < 0.15
            lignes_arc.append((k, a, b, xa, ya, xb, yb, sens_unique, hasard.uniform(0, 100)))
        cur.executemany(
            """INSERT INTO arc (id, source, target, long_m, sens, cout, cout_inverse, charge_pct, geom)
               SELECT %s, %s, %s, ST_Length(g::geography), NULL, ST_Length(g::geography),
                      CASE WHEN %s THEN -1 ELSE ST_Length(g::geography) END, %s, g
               FROM (SELECT ST_SetSRID(ST_MakeLine(ST_MakePoint(%s, %s), ST_MakePoint(%s, %s)), 4326) AS g) t""",
            [(k, a, b, su, ch, xa, ya, xb, yb) for k, a, b, xa, ya, xb, yb, su, ch in lignes_arc],
        )
        for i, nid in enumerate(hasard.sample(range(1, n + 1), points), start=1):
            x, y = pos(nid)
            cur.execute(
                "INSERT INTO point_comptage (id, nom, noeud_id, geom) VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
                (f"P{i}", f"Point {i}", nid, x, y),
            )
    print(f"Graphe synthétique : {n} nœuds, {len(gardes)} arcs, {points} points de comptage.")


def mesurer(conninfo: str, fermes: int, repetitions: int, graine: int) -> None:
    reglages = Settings(_env_file=None, mode_fictif=False, database_url=conninfo, jwt_secret="x" * 40, db_requete_timeout_s=600.0)
    source = SourceBaseDeDonnees(reglages)
    source.ouvrir()
    try:
        ids = [r[0] for r in source._lire("SELECT id FROM arc ORDER BY id")]
        nb_points = source._lire("SELECT count(*) FROM point_comptage")[0][0]
        print(f"Base : {len(ids)} arcs, {nb_points} points de comptage ; {fermes} arc(s) fermé(s) par essai.")
        hasard = random.Random(graine)
        durees, dernier = [], None
        for _ in range(repetitions):
            choisis = hasard.sample(ids, min(fermes, len(ids)))
            debut = time.perf_counter()
            dernier = source.simulation(choisis)
            durees.append(time.perf_counter() - debut)
        print(f"Dernier résultat : {len(dernier.trajets_devies)} trajet(s) dévié(s)")
        print(f"Durée sur {repetitions} essais : min {min(durees):.2f} s, médiane {statistics.median(durees):.2f} s, max {max(durees):.2f} s")
    finally:
        source.fermer()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dev", action="store_true")
    mode.add_argument("--synthetique", action="store_true")
    mode.add_argument("--reelle", action="store_true")
    p.add_argument("--database-url")
    p.add_argument("--noeuds", type=int, default=4947)
    p.add_argument("--arcs", type=int, default=7000)
    p.add_argument("--points", type=int, default=12)
    p.add_argument("--fermes", type=int, default=3)
    p.add_argument("--repetitions", type=int, default=5)
    p.add_argument("--graine", type=int, default=1)
    a = p.parse_args()
    url = url_base(a.database_url)
    if not a.synthetique:
        mesurer(url, a.fermes, a.repetitions, a.graine)
        return
    schema = "mesure_" + secrets.token_hex(4)
    ident = sql.Identifier(schema)
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(sql.SQL("CREATE SCHEMA {}").format(ident))
    try:
        with psycopg.connect(url, autocommit=True) as c:
            c.execute(sql.SQL("SET search_path TO {}, public").format(ident))
            c.execute((RACINE / "dev" / "schema.sql").read_text(encoding="utf-8"))
            creer_grille(c, a.noeuds, a.arcs, a.points, a.graine)
        mesurer(make_conninfo(url, options=f"-c search_path={schema},public"), a.fermes, a.repetitions, a.graine)
    finally:
        with psycopg.connect(url, autocommit=True) as c:
            c.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(ident))


if __name__ == "__main__":
    main()
