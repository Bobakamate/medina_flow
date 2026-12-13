"""Enregistrement des photos : taille et type limités, nom de fichier généré côté serveur."""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import Settings

# type MIME -> extension. Le type est déterminé par le contenu du fichier, pas par ce que déclare le client.
_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def detecter_type(debut: bytes) -> str | None:
    if debut.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if debut.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if debut[:4] == b"RIFF" and debut[8:12] == b"WEBP":
        return "image/webp"
    return None


_NOM_GENERE = re.compile(r"^[0-9a-f]{32}\.(jpg|png|webp)$")


def supprimer_photo(photo_url: str | None, settings: Settings) -> None:
    """Supprime une photo qu'on vient d'enregistrer (échec de la suite). Ne touche qu'aux noms générés par enregistrer_photo."""
    if not photo_url or not photo_url.startswith("/photos/"):
        return
    nom = photo_url.removeprefix("/photos/")
    if _NOM_GENERE.fullmatch(nom):
        (Path(settings.photos_dossier) / nom).unlink(missing_ok=True)


def enregistrer_photo(photo: UploadFile | None, settings: Settings) -> str | None:
    """Enregistre la photo et renvoie son URL relative (/photos/<nom>), ou None s'il n'y a pas de photo."""
    if photo is None:
        return None
    contenu = photo.file.read(settings.photo_max_octets + 1)
    if not contenu and not photo.filename:
        return None  # partie de formulaire vide : pas de photo
    if len(contenu) > settings.photo_max_octets:
        raise HTTPException(413, f"Photo trop volumineuse : {settings.photo_max_octets // 1_000_000} Mo maximum.")
    type_mime = detecter_type(contenu[:16])
    if type_mime is None or type_mime not in settings.photo_types_liste:
        acceptes = ", ".join(settings.photo_types_liste)
        raise HTTPException(415, f"Type de fichier non accepté pour la photo. Types acceptés : {acceptes}.")
    nom = secrets.token_hex(16) + _EXTENSIONS[type_mime]
    dossier = Path(settings.photos_dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / nom).write_bytes(contenu)
    return f"/photos/{nom}"
