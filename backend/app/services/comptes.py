"""Création d'un compte dans la table utilisateur (utilisé par scripts/creer_compte.py).

Le mot de passe n'est jamais écrit nulle part : il est haché (argon2) en mémoire, seule l'empreinte est stockée.
"""

from __future__ import annotations

import re

import psycopg

from app.schemas.commun import Role
from app.services.securite import hacher_mot_de_passe

LONGUEUR_MIN_MOT_DE_PASSE = 10
LONGUEUR_MAX_MOT_DE_PASSE = 256  # même borne que le corps de POST /api/auth/connexion

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CompteInvalide(ValueError):
    """Donnée refusée (message en français, sans jamais citer le mot de passe)."""


def normaliser_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not _EMAIL.fullmatch(email):
        raise CompteInvalide("E-mail invalide : attendu « nom@domaine.ext ».")
    return email


def valider_role(role: str) -> Role:
    try:
        return Role(role)
    except ValueError:
        raise CompteInvalide("Rôle invalide : « gestionnaire » ou « admin ».") from None


def valider_mot_de_passe(mot_de_passe: str, email: str) -> None:
    if len(mot_de_passe) < LONGUEUR_MIN_MOT_DE_PASSE:
        raise CompteInvalide(f"Mot de passe trop court : {LONGUEUR_MIN_MOT_DE_PASSE} caractères au minimum.")
    if len(mot_de_passe) > LONGUEUR_MAX_MOT_DE_PASSE:
        raise CompteInvalide(f"Mot de passe trop long : {LONGUEUR_MAX_MOT_DE_PASSE} caractères au maximum.")
    if mot_de_passe.strip().lower() == email.strip().lower():
        raise CompteInvalide("Le mot de passe ne doit pas être identique à l'e-mail.")


def creer_compte(conninfo: str, email: str, role: str, mot_de_passe: str) -> int:
    """Crée le compte et renvoie son id. Lève CompteInvalide (donnée refusée ou e-mail déjà utilisé)."""
    email = normaliser_email(email)
    role_valide = valider_role(role)
    valider_mot_de_passe(mot_de_passe, email)
    empreinte = hacher_mot_de_passe(mot_de_passe)
    with psycopg.connect(conninfo, autocommit=True) as conn:
        # La connexion compare les e-mails sans tenir compte de la casse : on refuse aussi les variantes de casse.
        if conn.execute("SELECT 1 FROM utilisateur WHERE lower(email) = %s", (email,)).fetchone():
            raise CompteInvalide("Un compte existe déjà avec cet e-mail.")
        try:
            ligne = conn.execute(
                "INSERT INTO utilisateur (email, mot_de_passe_hash, role) VALUES (%s, %s, %s) RETURNING id",
                (email, empreinte, role_valide.value),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise CompteInvalide("Un compte existe déjà avec cet e-mail.") from None
    return ligne[0]
