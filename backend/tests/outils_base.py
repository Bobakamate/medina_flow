"""Schéma temporaire pour les tests d'intégration : jamais de modification des tables existantes."""

import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

DEV = Path(__file__).resolve().parent.parent / "dev"


@contextmanager
def schema_temporaire(url: str, *scripts_sql: str) -> Iterator[str]:
    """Crée un schéma test_xxxx, y exécute dev/schema.sql puis les scripts donnés, rend un conninfo limité à ce schéma
    (search_path), et supprime le schéma à la sortie, même en cas d'erreur."""
    schema = "test_" + secrets.token_hex(4)
    ident = sql.Identifier(schema)
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(sql.SQL("CREATE SCHEMA {}").format(ident))
    try:
        with psycopg.connect(url, autocommit=True) as c:
            c.execute(sql.SQL("SET search_path TO {}, public").format(ident))
            c.execute((DEV / "schema.sql").read_text(encoding="utf-8"))
            for script in scripts_sql:
                c.execute(script)
        yield make_conninfo(url, options=f"-c search_path={schema},public")
    finally:
        with psycopg.connect(url, autocommit=True) as c:
            c.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(ident))
