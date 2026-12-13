# Medina Flow · application mobile (Flutter)

Application de l'usager et du gestionnaire pour le réseau de transport de Tanger-Médina.
**État : première version de démonstration, sans serveur.** Les données sont embarquées dans l'application.

## Lancer

```powershell
flutter pub get
flutter run              # sur un téléphone ou un émulateur Android
flutter run -d chrome    # dans le navigateur
flutter test             # 3 tests sur l'itinéraire et les stations
```

## Ce qui marche

| Écran | Fichier | État |
|---|---|---|
| 1 Carte | `lib/ecrans/carte.dart` | Position GPS, 256 arrêts, 16 stations, recherche |
| 2 Destination et modes | `lib/ecrans/destination.dart` | À pied, petit taxi, arrêt de bus le plus proche |
| 3 Itinéraire | `lib/ecrans/itineraire.dart` | Plus court chemin calculé sur le vrai graphe |
| 4 Stations proches | `lib/ecrans/stations.dart` | Triées par distance, filtre taxi / bus |
| 5 Trafic | `lib/ecrans/trafic.dart` | Charge théorique ; identique pour les 3 créneaux |
| 6 Signalement | `lib/ecrans/signalement.dart` | Formulaire ; rien n'est envoyé |
| 7 Connexion | `lib/ecrans/connexion.dart` | Accepte n'importe quel e-mail et mot de passe |
| 8 Tableau de bord | `lib/ecrans/tableau_de_bord.dart` | Indices du graphe, carrefours classés |
| 9 Fiche carrefour | `lib/ecrans/fiche_carrefour.dart` | Charge théorique par branche |
| 10 Simulation | `lib/ecrans/simulation.dart` | Écran d'attente : le calcul est côté serveur |

## Organisation du code

- `lib/services/api.dart` : la classe `Api` a une méthode par adresse du backend. `ApiFictive` répond avec les fichiers de `assets/donnees`.
- `lib/services/graphe.dart` : le graphe et le calcul du plus court chemin (Dijkstra). Ne servira plus quand le serveur calculera l'itinéraire.
- `lib/services/position.dart` : la position GPS. Sans GPS, ou hors de Tanger-Médina, l'application se place au Grand Socco.
- `lib/modeles.dart` : les objets (lieu, station, itinéraire, point de comptage).
- `lib/widgets/` : la carte de base et les petits éléments réutilisés.

## Brancher le backend

1. Ajouter le paquet `http`.
2. Écrire une classe `ApiHttp implements Api` dans `lib/services/` : chaque méthode appelle l'adresse indiquée dans son commentaire et lit le JSON (formats dans `../backend/exemples`).
3. Dans `lib/services/api.dart`, remplacer `final Api api = ApiFictive();` par `final Api api = ApiHttp('http://<adresse>:8000');`.

Les écrans ne changent pas.

## Données embarquées

Générées à partir des fichiers SIG du projet (`Donnees_QGIS`, hors de ce dépôt) par le script `donnees_application.py` :
graphe complet (4 947 nœuds, 6 988 arcs), arrêts, stations, lieux nommés d'OpenStreetMap, points de comptage.

## Limites connues

- Le trafic est une charge théorique, pas une mesure : les comptages ne sont pas encore saisis.
- En taxi : 20 km/h partout (hypothèse), sans tenir compte du trafic.
- Bus : l'application donne l'arrêt le plus proche, sans vérifier que ses lignes vont à la destination.
- Le fond de carte OpenStreetMap demande une connexion internet.
- Projet testé dans Chrome. Pas encore compilé pour Android sur ce poste (SDK Android non détecté par Flutter).
