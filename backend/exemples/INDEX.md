# Exemples de réponses

Un fichier JSON par route, généré par `scripts/exporter_exemples.py` à partir de la **vraie** réponse de l'API en mode fictif.
Toutes les données sont **inventées**. Les noms de fichiers sont `MÉTHODE_chemin.json` (`{code}` et `{id}` deviennent `code` et `id`).

| Fichier | Requête |
|---|---|
| `POST_auth_connexion.json` | `POST /api/auth/connexion  corps JSON {"email":"gestionnaire@example.test","mot_de_passe":"..."}` |
| `GET_lieux.json` | `GET /api/lieux?q=socco` |
| `GET_arrets.json` | `GET /api/arrets?bbox=-5.83,35.77,-5.79,35.80` |
| `GET_stations.json` | `GET /api/stations` |
| `GET_stations_proches.json` | `GET /api/stations/proches?lat=35.7843&lon=-5.8131&type=taxi&n=3` |
| `GET_itineraire.json` | `GET /api/itineraire?dep=35.7843,-5.8131&arr=35.7814,-5.8208&mode=pied` |
| `GET_lignes_code.json` | `GET /api/lignes/L14` |
| `GET_trafic.json` | `GET /api/trafic?creneau=matin` |
| `GET_points-comptage.json` | `GET /api/points-comptage` |
| `GET_points-comptage_id.json` | `GET /api/points-comptage/P1?creneau=matin` |
| `POST_signalements.json` | `POST /api/signalements  multipart/form-data : type, position, commentaire, photo (fichier)` |
| `PATCH_signalements_id.json` | `PATCH /api/signalements/1  en-tête Authorization: Bearer <jeton>  corps {"statut":"valide"}` |
| `GET_signalements.json` | `GET /api/signalements?statut=valide` |
| `GET_indicateurs.json` | `GET /api/indicateurs  (jeton)` |
| `POST_simulation.json` | `POST /api/simulation  (jeton)  corps {"arcs_fermes":[106]}` |
| `POST_comptages.json` | `POST /api/comptages  (jeton administrateur)  corps JSON` |

Remarques :
- `GET_trafic` : les seuils de débit (100 et 200 véh/h) ne sont qu'une **illustration** pour montrer `source: "comptage"` ; la vraie règle reste à décider par le groupe.
- `POST_auth_connexion` : le jeton est éphémère (secret aléatoire de la génération) et ne fonctionne nulle part.
- `POST_signalements` : `photo_url` est un chemin relatif ; le frontend le préfixe par l'adresse de l'API.
