"""Signalements."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Path, Query, UploadFile

from app.deps import Gestion, SettingsDep, SourceDep, UtilisateurOptionnel
from app.schemas.commun import Statut
from app.schemas.signalements import SignalementMajIn, SignalementOut
from app.services.geo import lire_position_dans_zone
from app.services.photos import enregistrer_photo, supprimer_photo

router = APIRouter(prefix="/api", tags=["Signalements"])


@router.post(
    "/signalements",
    response_model=SignalementOut,
    status_code=201,
    summary="Créer un signalement (multipart/form-data)",
    responses={
        413: {"description": "Photo trop volumineuse"},
        415: {"description": "Type de photo non accepté"},
        422: {"description": "Position hors de Tanger-Médina ou champ invalide"},
    },
)
def creer_signalement(
    source: SourceDep,
    settings: SettingsDep,
    type_: Annotated[str, Form(alias="type", min_length=1, max_length=50, description="Type de signalement")],
    position: Annotated[str, Form(description="lat,lon (ex. 35.7843,-5.8131)")],
    commentaire: Annotated[str | None, Form(max_length=1000)] = None,
    photo: Annotated[UploadFile | None, File(description="JPEG, PNG ou WebP, taille limitée (optionnelle)")] = None,
):
    pos = lire_position_dans_zone(position, "position", settings)
    photo_url = enregistrer_photo(photo, settings)
    try:
        return source.creer_signalement(type_.strip(), (commentaire or "").strip() or None, photo_url, pos)
    except BaseException:
        supprimer_photo(photo_url, settings)  # pas de photo orpheline si l'enregistrement échoue
        raise


@router.get(
    "/signalements",
    response_model=list[SignalementOut],
    summary="Lister les signalements (sans jeton : seulement les validés)",
)
def lister_signalements(
    source: SourceDep,
    utilisateur: UtilisateurOptionnel,
    statut: Annotated[Statut | None, Query(description="en_attente, valide ou refuse")] = None,
):
    return source.lister_signalements(statut, seulement_valides=utilisateur is None)


@router.patch(
    "/signalements/{id}",
    response_model=SignalementOut,
    summary="Valider ou refuser un signalement 🔒",
    responses={401: {"description": "Jeton absent ou invalide"}, 404: {"description": "Signalement introuvable"}},
)
def maj_signalement(
    source: SourceDep, utilisateur: Gestion, corps: SignalementMajIn, id: Annotated[int, Path(ge=1, le=2_147_483_647)]
):
    return source.maj_signalement(id, Statut(corps.statut), utilisateur)
