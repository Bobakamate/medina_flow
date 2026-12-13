"""Interface des sources de données. Chaque route appelle une méthode de la source active.

- SourceFictive (mode fictif) : données en mémoire.
- SourceBaseDeDonnees : PostgreSQL/PostGIS/pgRouting, implémentée à partir de l'étape 2.

Par défaut, chaque méthode répond « non implémenté » (501) : une source n'a qu'à redéfinir ce qu'elle sait faire.
"""

from __future__ import annotations

from app.config import Settings
from app.erreurs import NonImplemente
from app.schemas.admin import IndicateursOut, SimulationOut
from app.schemas.auth import Utilisateur
from app.schemas.commun import Creneau, Mode, Statut
from app.schemas.signalements import SignalementOut
from app.schemas.transport import (
    ArretsOut,
    ItineraireOut,
    LieuOut,
    LigneOut,
    ProcheOut,
    StationsOut,
    TypeProche,
)
from app.schemas.trafic import ComptageIn, ComptageOut, FichePointOut, PointComptageOut, TraficOut
from app.services.geo import BBox, LatLon


class Source:
    def __init__(self, settings: Settings):
        self.settings = settings

    def ouvrir(self) -> None:
        """Appelé au démarrage de l'application (ex. ouvrir le pool de connexions)."""

    def fermer(self) -> None:
        """Appelé à l'arrêt de l'application."""

    # --- Usager ---
    def lieux(self, q: str) -> list[LieuOut]:
        raise NonImplemente()

    def arrets(self, bbox: BBox | None) -> ArretsOut:
        raise NonImplemente()

    def stations(self, bbox: BBox | None) -> StationsOut:
        raise NonImplemente()

    def proches(self, pos: LatLon, type_: TypeProche, n: int) -> list[ProcheOut]:
        raise NonImplemente()

    def itineraire(self, dep: LatLon, arr: LatLon, mode: Mode, creneau: Creneau) -> ItineraireOut:
        raise NonImplemente()

    def ligne(self, code: str) -> LigneOut:
        raise NonImplemente()

    def trafic(self, creneau: Creneau) -> TraficOut:
        raise NonImplemente()

    def points_comptage(self) -> list[PointComptageOut]:
        raise NonImplemente()

    def fiche_point_comptage(self, point_id: str, creneau: Creneau | None) -> FichePointOut:
        raise NonImplemente()

    def creer_signalement(
        self, type_: str, commentaire: str | None, photo_url: str | None, pos: LatLon
    ) -> SignalementOut:
        raise NonImplemente()

    def lister_signalements(self, statut: Statut | None, seulement_valides: bool) -> list[SignalementOut]:
        raise NonImplemente()

    # --- Authentification et gestion ---
    def authentifier(self, email: str, mot_de_passe: str) -> Utilisateur | None:
        raise NonImplemente()

    def maj_signalement(self, signalement_id: int, statut: Statut, par: Utilisateur) -> SignalementOut:
        raise NonImplemente()

    def indicateurs(self) -> IndicateursOut:
        raise NonImplemente()

    def simulation(self, arcs_fermes: list[int]) -> SimulationOut:
        raise NonImplemente()

    def creer_comptage(self, comptage: ComptageIn) -> ComptageOut:
        raise NonImplemente()
