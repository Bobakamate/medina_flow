"""Crée un compte (gestionnaire ou admin) dans la table utilisateur. Pas de route d'API pour cela.

    .venv\\Scripts\\python scripts/creer_compte.py --email prenom.nom@exemple.ma --role gestionnaire

Le mot de passe est demandé au clavier, de façon masquée (deux saisies). Il n'existe AUCUNE option pour le donner en
argument ni par variable d'environnement : il n'apparaît donc ni dans l'historique du terminal, ni dans la liste des
processus, ni dans un fichier, ni dans un journal. Seule son empreinte argon2 est stockée.

Base visée : --database-url, sinon la variable d'environnement DATABASE_URL, sinon DATABASE_URL du fichier .env.
Un terminal interactif est obligatoire (sinon la saisie ne pourrait pas être masquée).
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from dotenv import dotenv_values  # noqa: E402

from app.services.comptes import CompteInvalide, creer_compte, normaliser_email, valider_mot_de_passe, valider_role  # noqa: E402


def _stdin_est_un_terminal() -> bool:
    """Vrai seulement si l'entrée est un vrai terminal. Sous Windows, isatty() répond vrai pour le périphérique NUL
    (entrée redirigée vers rien) : on interroge donc aussi la console elle-même."""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    if os.name == "nt":
        import ctypes

        noyau = ctypes.windll.kernel32
        mode = ctypes.c_uint32()
        return bool(noyau.GetConsoleMode(noyau.GetStdHandle(-10), ctypes.byref(mode)))  # -10 : entrée standard
    return True


def trouver_base(argument: str | None) -> str | None:
    return argument or os.environ.get("DATABASE_URL") or dotenv_values(RACINE / ".env").get("DATABASE_URL") or None


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description="Crée un compte gestionnaire ou admin (mot de passe saisi de façon masquée).")
    parseur.add_argument("--email", required=True)
    parseur.add_argument("--role", required=True, choices=["gestionnaire", "admin"])
    parseur.add_argument("--database-url", help="Sinon : DATABASE_URL (environnement ou .env)")
    args = parseur.parse_args(argv)

    if not _stdin_est_un_terminal():
        print("Erreur : un terminal interactif est nécessaire pour saisir le mot de passe de façon masquée.", file=sys.stderr)
        return 2
    base = trouver_base(args.database_url)
    if not base:
        print("Erreur : base inconnue. Renseignez DATABASE_URL (environnement ou .env) ou --database-url.", file=sys.stderr)
        return 2

    try:
        email = normaliser_email(args.email)
        role = valider_role(args.role)
        mot_de_passe = getpass.getpass("Mot de passe : ")
        valider_mot_de_passe(mot_de_passe, email)
        if getpass.getpass("Confirmer le mot de passe : ") != mot_de_passe:
            print("Erreur : les deux saisies sont différentes.", file=sys.stderr)
            return 1
        compte_id = creer_compte(base, email, role.value, mot_de_passe)
    except CompteInvalide as e:
        print(f"Erreur : {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nAnnulé.", file=sys.stderr)
        return 1
    except Exception as e:  # base injoignable, table absente... : on n'affiche que le type d'erreur, jamais de détail sensible
        print(f"Erreur : impossible de créer le compte ({type(e).__name__}). Vérifiez la base et la table utilisateur.", file=sys.stderr)
        return 1
    finally:
        mot_de_passe = None  # noqa: F841

    print(f"Compte créé : id {compte_id}, {email}, rôle {role.value}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
