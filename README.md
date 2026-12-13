# Medina Flow

Application mobile pour le réseau de transport de l'arrondissement de Tanger-Médina.
Mini-projet « Réseau de transport / SIG-Web mobile », FST Tanger, cycle d'ingénieur Géoinformation.

- **L'usager** trouve son trajet, la station de taxi ou l'arrêt de bus le plus proche, regarde le trafic et signale un problème.
- **Le gestionnaire** voit où le réseau se charge et consulte les carrefours comptés.

## Contenu du dépôt

| Dossier | Contenu | Technologie |
|---|---|---|
| [`frontend/`](frontend/) | L'application mobile | Flutter |
| [`backend/`](backend/) | L'API REST | FastAPI, PostgreSQL + PostGIS + pgRouting |
| [`docs/`](docs/) | Guide de conception, maquette des 10 écrans | PDF, PNG |

## État

| Partie | État |
|---|---|
| Backend | Les 16 routes répondent, en mode fictif et sur la base de développement. Pas encore testé sur la vraie base. |
| Frontend | 10 écrans, sans serveur : les données sont embarquées dans l'application. |
| Branchement | Pas encore fait : le frontend n'appelle pas le backend. |

## Lancer

Frontend (détail dans [`frontend/README.md`](frontend/README.md)) :

```powershell
cd frontend
flutter pub get
flutter run
```

Backend (détail dans [`backend/README.md`](backend/README.md)) :

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:create_app --factory --reload
```

## Le contrat entre les deux

La liste des adresses de l'API est dans le guide ([`docs/Guide_conception_application.pdf`](docs/Guide_conception_application.pdf), page 5).
Un exemple de réponse par adresse est dans [`backend/exemples/`](backend/exemples/).
Côté application, chaque adresse correspond à une méthode de [`frontend/lib/services/api.dart`](frontend/lib/services/api.dart).

## Données

Le graphe, les arrêts, les stations et les lieux viennent d'OpenStreetMap (© les contributeurs d'OpenStreetMap, licence ODbL).
Le trafic affiché est une charge théorique calculée sur le graphe : ce n'est pas une mesure.
