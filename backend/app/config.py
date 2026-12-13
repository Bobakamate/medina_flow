"""Configuration, lue dans l'environnement ou dans le fichier .env.

Les valeurs marquées « hypothèse » ne sont pas tranchées par le groupe : elles sont
réglables ici et listées dans le README.
"""

from __future__ import annotations

import secrets

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.services.geo import BBox, parse_bbox_texte


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Mode ---
    # Faux par défaut. Vrai : données fictives en mémoire + comptes de démonstration.
    mode_fictif: bool = False

    # --- Sécurité ---
    jwt_secret: str | None = None  # obligatoire hors mode fictif (32 caractères minimum)
    jwt_algorithme: str = "HS256"
    jwt_duree_min: int = 60
    cors_origins: str = ""  # liste séparée par des virgules ; "*" pour tout autoriser (développement)

    # Comptes de démonstration : utilisés UNIQUEMENT si mode_fictif est vrai.
    demo_email_gestionnaire: str = "gestionnaire@example.test"
    demo_mdp_gestionnaire: str | None = None
    demo_email_admin: str = "admin@example.test"
    demo_mdp_admin: str | None = None

    # --- Base PostgreSQL ---
    database_url: str | None = None  # obligatoire hors mode fictif
    db_pool_max: int = 5
    db_timeout_s: float = 5.0  # attente maximale d'une connexion avant de répondre 503
    db_requete_timeout_s: float = 30.0  # durée maximale d'une requête SQL (0 : illimitée) ; au-delà, 503

    # --- Zone couverte : minLon,minLat,maxLon,maxLat (provisoire et large, à remplacer par l'étendue du graphe) ---
    zone_bbox: str = "-5.95,35.70,-5.70,35.85"

    # --- Photos ---
    photos_dossier: str = "photos"
    photo_max_octets: int = 5_000_000
    photo_types: str = "image/jpeg,image/png,image/webp"

    # --- Hypothèses provisoires ---
    duree_tranche_min: int = 15  # durée d'une tranche de comptage
    seuil_charge_pct_charge: float = 40.0  # charge_pct < 40 : fluide ; 40 à 70 : chargé ; > 70 : très chargé
    seuil_charge_pct_tres_charge: float = 70.0
    # Seuils sur le débit compté (véhicules/heure) : à demander au groupe, donc VIDES par défaut (aucune valeur inventée).
    # Tant qu'ils sont vides, le niveau d'un arc se déduit de charge_pct. Une valeur vide dans .env vaut « non défini ».
    seuil_debit_charge_vh: float | None = None
    seuil_debit_tres_charge_vh: float | None = None
    coef_duree_charge: float = 1.25  # allongement de la durée en voiture sur un arc chargé
    coef_duree_tres_charge: float = 1.5
    vitesse_pied_kmh: float = 5.0
    vitesse_voiture_kmh: float = 20.0

    # --- Divers ---
    nb_max_lieux: int = 20

    @field_validator("seuil_debit_charge_vh", "seuil_debit_tres_charge_vh", mode="before")
    @classmethod
    def _vide_vaut_non_defini(cls, valeur):
        return None if isinstance(valeur, str) and not valeur.strip() else valeur

    @model_validator(mode="after")
    def _verifier(self) -> Settings:
        if self.mode_fictif:
            if not self.jwt_secret:
                self.jwt_secret = secrets.token_urlsafe(32)  # éphémère : les jetons ne survivent pas à un redémarrage
        elif not self.jwt_secret or len(self.jwt_secret) < 32:
            raise ValueError(
                "JWT_SECRET est obligatoire hors mode fictif (32 caractères minimum) : "
                "renseignez-le dans le fichier .env (voir .env.example)."
            )
        if not self.mode_fictif and not self.database_url:
            raise ValueError(
                "DATABASE_URL est obligatoire hors mode fictif : renseignez-la dans le fichier .env (voir .env.example)."
            )
        try:
            parse_bbox_texte(self.zone_bbox)
        except ValueError as e:
            raise ValueError(f"ZONE_BBOX invalide : {e}") from None
        if self.seuil_charge_pct_charge >= self.seuil_charge_pct_tres_charge:
            raise ValueError("SEUIL_CHARGE_PCT_CHARGE doit être inférieur à SEUIL_CHARGE_PCT_TRES_CHARGE.")
        debit = (self.seuil_debit_charge_vh, self.seuil_debit_tres_charge_vh)
        if (debit[0] is None) != (debit[1] is None):
            raise ValueError("Les deux seuils de débit doivent être renseignés ensemble, ou aucun.")
        if debit[0] is not None and debit[0] >= debit[1]:
            raise ValueError("SEUIL_DEBIT_CHARGE_VH doit être inférieur à SEUIL_DEBIT_TRES_CHARGE_VH.")
        if self.vitesse_pied_kmh <= 0 or self.vitesse_voiture_kmh <= 0 or self.duree_tranche_min <= 0:
            raise ValueError("Les vitesses et la durée d'une tranche doivent être positives.")
        return self

    @property
    def zone(self) -> BBox:
        return parse_bbox_texte(self.zone_bbox)

    @property
    def cors_liste(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def photo_types_liste(self) -> list[str]:
        return [t.strip().lower() for t in self.photo_types.split(",") if t.strip()]
