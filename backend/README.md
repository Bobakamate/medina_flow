# Backend : réseau de transport de Tanger-Médina

API REST (FastAPI, JSON) de l'application mobile. Mini-projet FST Tanger.

**État : étape 5 sur 5 (code terminé).** Les 16 routes du contrat répondent en mode fictif (`MODE_FICTIF=true`) **et** sur PostgreSQL (testé sur la base de développement de `dev/`, pas encore sur la vraie base). Voir le **Bilan** en fin de fichier.

> **Attention, le mode fictif n'est pas une copie de la vraie logique.** En mode fictif, l'itinéraire est une ligne brisée sans graphe, et `charge_pct` varie artificiellement selon le créneau (`/api/trafic`) : **cette variation est volontaire, elle sert au frontend** pour tester l'affichage. Avec la vraie base, `charge_pct` n'a pas de notion de créneau : le créneau ne change le niveau d'un arc qu'à travers les comptages, et seulement si les seuils de débit sont renseignés (voir « Trafic et points de comptage »).

## Lancer

Python 3.11 ou plus.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env            # puis adapter ; .env n'est jamais commité
.venv\Scripts\python -m uvicorn app.main:create_app --factory --reload
```

- Page de test des routes : <http://127.0.0.1:8000/docs> (bouton **Authorize** pour coller un jeton).
- Depuis un téléphone : lancer avec `--host 0.0.0.0` (même réseau wifi que l'ordinateur) et ouvrir le port 8000 dans le pare-feu.
- Tests : `.venv\Scripts\python -m pytest` (les tests ne lisent jamais le `.env`).
- Régénérer `exemples/` : `.venv\Scripts\python scripts/exporter_exemples.py`.

### Base de développement (Docker)

```powershell
docker compose up -d            # PostgreSQL 16 + PostGIS 3.5 + pgRouting 3.8.0, données fictives chargées
# dans .env : MODE_FICTIF=false, JWT_SECRET=<32 caractères ou plus>, DATABASE_URL=... (voir .env.example)
docker compose down             # efface tout ; le prochain « up » repart d'une base neuve
```

- L'image est `pgrouting/pgrouting:16-3.5-3.8.0` (format de tag : `<postgres>-<postgis>-<pgrouting>`), jamais `latest`. pgRouting reste en 3.x : la forme `pgr_dijkstra(..., directed := true)` du guide n'a pas été vérifiée en 4.0.
- Port **55432** (et non 5432, souvent déjà occupé), exposé sur `127.0.0.1` uniquement. Mot de passe de développement réglable par `DB_DEV_PASSWORD`.
- **Tests d'intégration** (ignorés si la variable manque) : `$env:TEST_DATABASE_URL = "postgresql://rxt:rxt_dev_seulement@127.0.0.1:55432/rxt"` puis `pytest`. Ils créent un schéma temporaire `test_xxxx`, n'y touchent que lui, et le suppriment ensuite : ils ne modifient jamais les tables existantes.

### Dossier `dev/` : schéma et données fictives, à ne pas confondre avec la vraie base

| Fichier | Rôle |
|---|---|
| `dev/schema.sql` | Les 12 tables de CLAUDE.md. **Les types SQL et les contraintes sont mes choix** : à comparer avec la base du responsable base. |
| `dev/donnees_fictives.sql` | Petit jeu de données **inventées**, généré par `scripts/generer_dev_sql.py` à partir du même jeu que le mode fictif (ne pas l'éditer à la main). |

Le schéma de CLAUDE.md n'a pas été modifié. `unaccent` est créé dans la base de développement : s'il manque sur la vraie base, la recherche de lieux fonctionne mais tient compte des accents (avertissement dans les journaux).

### Mode fictif, comptes de démonstration, secret

| | |
|---|---|
| `MODE_FICTIF` | `false` par défaut. `true` : données inventées en mémoire (remises à zéro à chaque démarrage). |
| `JWT_SECRET` | **Obligatoire hors mode fictif** (32 caractères minimum) : sinon l'application refuse de démarrer. En mode fictif, un secret éphémère est généré s'il manque. |
| Comptes de démo | `DEMO_EMAIL_*` / `DEMO_MDP_*` du `.env`. **Ne fonctionnent qu'en mode fictif.** Sans mot de passe renseigné, le compte n'existe pas. |

Avec le `.env.example` : `gestionnaire@example.test` / `demo-gestionnaire-2026` et `admin@example.test` / `demo-admin-2026`.

## Pour le frontend

Les exemples de réponses (une par route) sont dans [exemples/](exemples/) ; [exemples/INDEX.md](exemples/INDEX.md) donne la requête de chacun.

### Conventions
- **Positions en entrée** : `lat,lon` (ex. `dep=35.7843,-5.8131`). **Dans le GeoJSON** : `[lon, lat]`. Hors GeoJSON (lieux, signalements...), les positions sont des objets `{"lat": ..., "lon": ...}`.
- **bbox** : `minLon,minLat,maxLon,maxLat`. Facultative : absente, toute la zone est renvoyée.
- **Créneaux** : `matin`, `soir`, `weekend`. **Niveaux de trafic** : `fluide`, `chargé`, `très chargé`.
- **Erreurs** : `{"detail": "message en français"}`. `401` jeton absent ou invalide, `403` droits insuffisants, `404` introuvable, `422` paramètre invalide ou position hors de Tanger-Médina, `413`/`415` photo trop grosse ou d'un type refusé, `503` base de données injoignable, `501` route pas encore faite hors mode fictif.
- **Distances et durées** de l'itinéraire : `distance_m` et `duree_min` sont des **entiers** (durée arrondie, 1 minute minimum), comme dans l'exemple du contrat.
- **Photos** : `photo_url` est un chemin relatif (`/photos/<nom>.jpg`) ou `null` ; le préfixer par l'adresse de l'API.
- **Trafic** : chaque arc indique sa `source` (`charge_theorique` ou `comptage`) ; l'écran doit dire « d'après les comptages » (guide, p. 6).

### Authentification
`POST /api/auth/connexion` avec le corps JSON `{"email": "...", "mot_de_passe": "..."}` renvoie `{"access_token": "...", "token_type": "bearer", "expires_in": 3600, "role": "gestionnaire"}`.
Envoyer ensuite l'en-tête `Authorization: Bearer <access_token>` sur les routes 🔒.

- `PATCH /api/signalements/{id}`, `GET /api/indicateurs`, `POST /api/simulation` : gestionnaire ou admin.
- `POST /api/comptages` : **admin seulement** (403 pour un gestionnaire).
- `GET /api/signalements` : jeton facultatif. Sans jeton, seuls les signalements `valide` sont renvoyés. **Un jeton présent mais expiré donne 401** (il n'est pas ignoré en silence) : le frontend doit alors se reconnecter ou ne pas l'envoyer.

### Créer un signalement : `multipart/form-data`
`POST /api/signalements`, **pas du JSON** :

| Champ | Obligatoire | Détail |
|---|---|---|
| `type` | oui | texte, 50 caractères au plus |
| `position` | oui | `lat,lon`, dans la zone Tanger-Médina (sinon 422) |
| `commentaire` | non | 1000 caractères au plus |
| `photo` | non | fichier JPEG, PNG ou WebP, 5 Mo au plus |

Réponse `201` : le signalement avec `"statut": "en_attente"`. Le type de la photo est vérifié sur son **contenu**, et son nom est généré par le serveur (aléatoire).

Exemple Flutter (package `http`) : `http.MultipartRequest('POST', uri)..fields['type'] = ...; request.files.add(await http.MultipartFile.fromPath('photo', chemin));`

### Paramètres des routes
| Route | Paramètres |
|---|---|
| `GET /api/lieux` | `q` (obligatoire) |
| `GET /api/arrets`, `/api/stations` | `bbox` |
| `GET /api/stations/proches` | `lat`, `lon`, `type` (`taxi` ou `bus`), `n` (3 par défaut, 20 au plus) |
| `GET /api/itineraire` | `dep`, `arr`, `mode` (`pied`/`voiture`), `creneau` (facultatif, `matin` par défaut, ignoré à pied) |
| `GET /api/trafic` | `creneau` (**obligatoire**) |
| `GET /api/points-comptage/{id}` | `creneau` (facultatif : absent = tous les créneaux) |
| `GET /api/signalements` | `statut` |

## Itinéraire et lignes (vraie base)

**`GET /api/itineraire`** : nœud le plus proche du départ et de l'arrivée, puis `pgr_dijkstra`, puis somme des `long_m`.

| | Voiture | À pied |
|---|---|---|
| Coûts | `cost = cout`, `reverse_cost = cout_inverse` | `cost = reverse_cost = long_m` |
| Graphe | orienté (`directed := true`) : les sens uniques sont respectés | non orienté (`directed := false`) : les sens sont ignorés |
| Vitesse | 20 km/h, durée allongée sur les arcs chargés | 5 km/h |

- **Tracé** : la géométrie de chaque arc parcouru de `target` vers `source` est retournée (`ST_Reverse`) ; le nœud commun entre deux arcs n'est pas répété. Le tracé **va de nœud en nœud** : il commence au nœud le plus proche du départ et finit à celui de l'arrivée, **pas à la position exacte** de l'usager. **Le frontend dessine le raccord** entre la position de l'usager (départ et arrivée) et les extrémités du tracé ; `distance_m` et `duree_min` **ne comptent pas** ce raccord, seulement les arcs.
- **Durée en voiture** : chaque arc est allongé selon son niveau (chargé × 1,25, très chargé × 1,5). Le niveau vient du débit compté sur le créneau demandé **si** les seuils de débit sont configurés et que l'arc porte une branche comptée (plus grand débit des branches de l'arc, les deux sens) ; sinon de `charge_pct`, qui **ne dépend pas du créneau**. Tant que les seuils de débit manquent, `creneau` n'a donc aucun effet. Un arc sans `charge_pct` ni débit n'est pas allongé.
- **404** : « Aucun itinéraire en voiture (ou à pied) entre ces deux positions. » quand pgRouting ne trouve aucun chemin (île du graphe, sens unique sans retour).
- **Même nœud** pour le départ et l'arrivée : `distance_m = 0`, `duree_min = 1`, et un tracé de deux points identiques (un tracé GeoJSON en demande deux).
- **Pas de distance maximale** entre la position de l'usager et le nœud le plus proche : seule la zone `ZONE_BBOX` est contrôlée. Si le nœud le plus proche est sur une île du graphe, la réponse est 404 même si un autre nœud proche serait relié.
- **Performance** : tous les arcs sont envoyés à `pgr_dijkstra` à chaque requête (environ 7 000 arcs). À mesurer sur la vraie base ; on pourra restreindre à une zone autour des deux points.

**`GET /api/lignes/{code}`** : tracé (`MultiLineString`, tel que stocké) et arrêts de la ligne.

- `ligne_arret` n'a pas de colonne d'ordre. Les arrêts sont **ordonnés par leur position le long du tracé** (`ST_LineLocatePoint`) **si le tracé se fusionne en une seule ligne** (`ST_LineMerge`), et `ordre` vaut alors 1, 2, 3...
- **Sinon** (tracé en plusieurs morceaux disjoints, ou absent) : les arrêts sont renvoyés **sans ordre garanti** (triés par `id` pour que la réponse soit stable) et `ordre` vaut `null` pour tous.
- Limites de la méthode : le sens du tracé est supposé aller du départ à l'arrivée (non vérifié), et une ligne en boucle ou qui repasse près d'un même arrêt peut placer cet arrêt au mauvais rang.

## Trafic et points de comptage (vraie base)

**Seuils de débit : vides par défaut.** `SEUIL_DEBIT_CHARGE_VH` et `SEUIL_DEBIT_TRES_CHARGE_VH` sont dans `.env.example`, **sans valeur** : le groupe ne les a pas fixés et aucune valeur n'est inventée. Une valeur vide dans `.env` vaut « non défini ». À renseigner ensemble (débit < premier seuil : fluide ; jusqu'au second seuil inclus : chargé ; au-dessus : très chargé), ou pas du tout.

**`GET /api/trafic?creneau=...`** : un arc par entrée (GeoJSON `LineString`, 6 décimales).
- **Seuils vides** (cas actuel) : le niveau vient de `charge_pct` pour **tous** les arcs (< 40 fluide, 40 à 70 chargé, > 70 très chargé), `source = "charge_theorique"`. `charge_pct` ne dépend pas du créneau : **les trois créneaux donnent alors exactement le même niveau**.
- **Seuils renseignés** : un arc qui porte une branche comptée sur le créneau prend le niveau de son débit (`source = "comptage"`) ; les autres arcs gardent la charge théorique.
- `debit_vh` est renvoyé pour tout arc compté, **même quand les seuils sont vides** (information, sans effet sur le niveau).
- Un arc **sans `charge_pct` et sans débit exploitable est omis** de la réponse (son niveau serait inventé).
- Débit d'un arc = le plus grand des débits de ses branches, les deux sens comptés.
- Toute la table `arc` est renvoyée à chaque appel (environ 7 000 arcs) : réponse volumineuse, à mesurer sur la vraie base.

**Débit d'une branche** : somme des comptages du créneau / minutes comptées × 60, avec minutes comptées = nombre de couples (jour, tranche) distincts × durée d'une tranche (`DUREE_TRANCHE_MIN`, 15). Deux sens comptés.
**Débit d'un point** : somme des débits de ses branches, **sens `entrant` seulement** ; les minutes comptées sont alors celles des comptages entrants (une tranche où seul le sens sortant a été compté n'ajoute pas de minutes). `null` si aucune branche n'a de comptage entrant.

**`GET /api/points-comptage`** : tous les points, triés naturellement (P1, P2, P10), avec le débit du point par créneau (`null` sans comptage).
**`GET /api/points-comptage/{id}?creneau=...`** : débit par branche (deux sens), nombre de véhicules par type, cause observée, feux, photo. Sans `creneau`, les trois créneaux.
- Un texte manquant (`rue`, `direction`, `nom`) est renvoyé comme chaîne vide.
- `photo_url` = `/photos/<valeur de la colonne photo>`. Ce dossier est celui des photos de signalements : **les photos des carrefours doivent y être copiées**, sinon le lien est mort. À décider avec le groupe (non résolu).

## Signalements, connexion, indicateurs, simulation, comptages (vraie base)

- **Signalements** : le statut initial est `en_attente`. `PATCH` enregistre `valide_par` (compte connecté) pour `valide` comme pour `refuse`. Si l'enregistrement en base échoue, la photo déjà écrite est supprimée. Seul le **nom** du fichier est stocké dans la colonne `photo` ; l'URL `/photos/<nom>` est reconstruite.
- **Connexion** : le courriel est comparé sans tenir compte de la casse ; un mot de passe est toujours vérifié avec argon2, même pour un courriel inconnu (réponse et durée comparables). **Les hachages de la table `utilisateur` doivent être de l'argon2** : un hachage bcrypt venu d'ailleurs ne sera pas reconnu (créer les comptes avec le script ci-dessous).
- **Indicateurs** : e = arcs, v = nœuds, p = composantes connexes (non orientées, `pgr_connectedComponents`) ; β = e/v, γ = e/(3(v-2)), α = (e-v+p)/(2v-5).
- **Comptages** : réservé à l'admin ; la branche doit exister (404 sinon).
- **Simulation** (`POST /api/simulation`, corps `{"arcs_fermes": [id, ...]}`, 1 à 500 arcs, 404 si un arc n'existe pas) :
  - trajets **en voiture** (sens uniques respectés), **paires ordonnées** entre points de comptage (un point sans `noeud_id` prend le nœud le plus proche) ; une paire est « déviée » si sa longueur change, « impossible » si elle n'a plus de chemin ;
  - arcs fermés : coût -1 dans les deux sens ; comparaison avec la situation normale ;
  - **nœuds isolés** = nœuds hors de la plus grande composante connexe après fermeture. **Cela inclut les nœuds déjà isolés avant la fermeture** (îlot) : hypothèse à confirmer ;
  - tout se passe dans une transaction (même photographie de la base) ; les ids d'arcs ne sont jamais collés dans le SQL (passés par `set_config`, requêtes paramétrées).
- **Délai maximal d'une requête SQL** : `DB_REQUETE_TIMEOUT_S` (30 s). Dépassement, base arrêtée ou pool saturé : **503** avec un message en français, jamais une trace d'erreur.
- **Photos des carrefours** : l'URL est `/photos/<fichier>` ; **les fichiers doivent être copiés dans le dossier `photos/`** (réglage `PHOTOS_DOSSIER`), le même que celui des signalements.

### Créer un compte (script, pas de route)

Il n'existe volontairement **aucune route** de création de compte. Après avoir configuré `DATABASE_URL` (environnement ou `.env`) :

```
python scripts/creer_compte.py --email gestionnaire@exemple.ma --role gestionnaire
python scripts/creer_compte.py --email admin@exemple.ma --role admin
```

Le mot de passe est demandé deux fois, **sans écho**, puis stocké haché (argon2) dans `utilisateur`.
- Il n'existe **aucune option ni variable d'environnement** pour donner le mot de passe, et il n'est jamais écrit dans un fichier ni dans un journal. Le script refuse de tourner sans terminal interactif (code 2), donc pas dans un script automatique ni avec une entrée redirigée.
- Longueur : 10 à 256 caractères. Un courriel déjà utilisé (casse ignorée) est refusé.
- Les erreurs de base n'affichent que le type de l'erreur, pas l'adresse ni le mot de passe.
- `--database-url` met l'adresse de la base (donc son mot de passe) dans la ligne de commande, visible dans l'historique du terminal : **préférer `DATABASE_URL`**.

### Temps de réponse de la simulation

Mesuré avec `scripts/mesurer_simulation.py` (méthode `Source.simulation`, sans HTTP), base Docker de développement, PC de développement, `statement_timeout` à 600 s pour ne pas fausser la mesure :

| Cas | Arcs fermés | Durée (min / médiane / max) |
|---|---|---|
| Jeu de développement (8 arcs, 2 points) | 2 | 0,03 / 0,04 / 0,08 s |
| Graphe synthétique 4 970 nœuds, 7 000 arcs, 12 points | 3 | 0,15 / 0,22 / 0,27 s |
| Même graphe, 30 points (870 trajets ordonnés) | 300 | 1,9 / 2,2 / 2,7 s |

Le graphe synthétique est une grille aléatoire de la taille annoncée du vrai graphe (15 % de sens uniques) : **ce n'est pas une mesure sur le vrai réseau.** Pour la refaire sur le vrai graphe, **en lecture seule** (la simulation ne fait que des `SELECT`) :

```
python scripts/mesurer_simulation.py --reelle --fermes 5 --repetitions 10     # DATABASE_URL pointe vers la vraie base
python scripts/mesurer_simulation.py --synthetique --points 30 --fermes 300   # grille jetable, schéma temporaire supprimé ensuite
```

Le coût croît avec le **nombre de paires de points de comptage** (n·(n-1) trajets) et avec le nombre d'arcs fermés qui forcent des déviations.

## Structure

```
app/routes/      un module par domaine (les 16 routes)
app/schemas/     modèles Pydantic (le contrat)
app/services/    formules : débit, niveaux, indicateurs, géo, sécurité, photos
app/sources/     fictive.py (mode fictif) ; base_de_donnees.py (PostgreSQL, rempli étape par étape) ; base.py (interface)
tests/           pytest (les tests d'intégration demandent TEST_DATABASE_URL)
exemples/        une réponse JSON par route
dev/             schéma et données fictives de la base de développement
scripts/         exporter_exemples.py, generer_dev_sql.py, creer_compte.py, mesurer_simulation.py
docker-compose.yml   base de développement
```

Chaque route délègue à une « source ». Les étapes suivantes remplissent la source PostgreSQL route par route ; les routes et les schémas ne changent pas.

## Hypothèses provisoires (non tranchées par le groupe)

Toutes réglables dans `.env`.

| Sujet | Valeur actuelle | Variable |
|---|---|---|
| Durée d'une tranche de comptage | 15 minutes | `DUREE_TRANCHE_MIN` |
| Seuils sur `charge_pct` (échelle **à vérifier** : 0 à 100 supposée) | < 40 fluide, 40-70 chargé, > 70 très chargé | `SEUIL_CHARGE_PCT_*` |
| Seuils sur le débit compté | **vides** (à fixer par le groupe) : tant qu'ils sont vides, le trafic et la durée en voiture se déduisent de `charge_pct` | `SEUIL_DEBIT_*_VH` |
| Allongement de la durée en voiture | chargé × 1,25 ; très chargé × 1,5 | `COEF_DUREE_*` |
| Vitesses | 5 km/h à pied, 20 km/h en voiture | `VITESSE_*_KMH` |
| Format de bbox | `minLon,minLat,maxLon,maxLat` | |
| Valeurs de `type` de `stations/proches` | `taxi`, `bus` | |
| Paires de la simulation | paires ordonnées entre points de comptage, en voiture | |
| Nœuds isolés | hors de la plus grande composante après fermeture (îlots préexistants inclus) | |
| Durée des mots de passe | 10 à 256 caractères (script de création de compte) | |
| Durée de vie du jeton | 60 minutes | `JWT_DUREE_MIN` |
| Zone Tanger-Médina (422 hors zone) | bbox provisoire et large `-5.95,35.70,-5.70,35.85` ; à remplacer par l'étendue réelle du graphe quand les fichiers sources seront disponibles | `ZONE_BBOX` |
| Échelle de `charge_pct` | 0 à 100 supposée ; **non vérifiée** (en attente des fichiers sources) | |

Décisions prises (validées) :
- Débit d'une **branche** ou d'un **arc** = les deux sens comptés. Débit d'un **point** de comptage = somme des débits des branches **sens `entrant` seulement** (un véhicule qui traverse le carrefour est « entrant » sur une branche et « sortant » sur une autre : les deux sens le compteraient deux fois).
- Un arc qui porte deux branches reçoit le plus grand des deux débits.
- `type` d'un signalement et `type` de véhicule d'un comptage : texte libre pour l'instant, le groupe fixera les listes.
- Sur `PATCH /api/signalements/{id}`, tout changement de statut est accepté (pas de règle de transition).
- Un jeton expiré sur `GET /api/signalements` donne `401`.
- Une route statique `/photos/...` sert les photos (ce n'est pas une des 16 routes).

Choix de l'étape 2, à confirmer :
- `stations/proches` choisit les candidats par l'index spatial (`<->`, en degrés) puis les classe par la vraie distance en mètres (`geography`) : en degrés, l'ordre peut se tromper de quelques rangs à cette latitude.
- Une catégorie de lieu absente (`NULL`) est renvoyée comme chaîne vide.
- Les valeurs de `arc.sens` n'étant pas connues, la base de développement utilise `'double'` : à remplacer par les vraies valeurs.

## Manques connus (à ne pas combler sans décision)

- **Aucune route d'administration** pour gérer les stations, les arrêts et les comptes (le guide prévoit pourtant que l'administrateur les met à jour). Il n'y a que `POST /api/comptages`.
- **`ligne_arret` n'a pas de colonne d'ordre.** Contournement en place (voir « Itinéraire et lignes ») : ordre calculé le long du tracé s'il se fusionne en une seule ligne, sinon `ordre = null`. Une colonne d'ordre dans la base serait plus fiable.
- **Limitation de débit (rate limiting)** non prévue sur `POST /api/auth/connexion` ni sur les signalements anonymes.

## Bilan (fin de l'étape 5)

### Fait
- Les **16 routes** du contrat, en mode fictif et sur PostgreSQL, avec les adresses et champs du contrat inchangés ; `/docs` à jour ; un JSON d'exemple par route dans `exemples/`.
- Sécurité : jeton JWT, argon2, secrets dans `.env`, requêtes SQL paramétrées, photos contrôlées (type par le contenu, taille, nom aléatoire), CORS réglable, délai maximal des requêtes, 503 propre si la base est indisponible.
- Script de création de compte, script de mesure de la simulation, base de développement Docker (`pgrouting/pgrouting:16-3.5-3.8.0`) avec données fictives séparées dans `dev/`.
- Tests : `pytest` sans base (mode fictif, sécurité, formules) ; avec `TEST_DATABASE_URL`, tests d'intégration dans un schéma temporaire (itinéraire avec sens unique, tracé continu, 404 sans chemin, trafic, débits, signalements, simulation avec résultats calculés à la main).
- Aucun dépôt Git créé.

### À vérifier avec la vraie base (rien de tout cela n'a pu être testé sans elle)
1. **Schéma réel** : noms et types de colonnes, valeurs de `arc.sens` (la base de dev utilise `'double'`), échelle de `charge_pct` (0 à 100 supposée), présence de `unaccent`, type de `point_comptage.id` (texte `P1`…), `arc.id`/`noeud.id` entiers.
2. **Zone** : remplacer `ZONE_BBOX` (provisoire, large) par l'étendue réelle du graphe.
3. **Graphe** : cohérence `cout`/`cout_inverse` (-1 pour le sens interdit), nœuds sans arc, composantes multiples ; temps de l'itinéraire, de `GET /api/trafic` (≈ 7 000 arcs par réponse) et de la simulation (voir plus haut), puis ajuster index et `DB_REQUETE_TIMEOUT_S`.
4. **Hachages** des comptes existants : argon2 uniquement.
5. **Photos des carrefours** : copier les fichiers dans `photos/`.
6. **Ordre des arrêts d'une ligne** (pas de colonne d'ordre) : vérifier sur les vraies lignes que le tracé se fusionne en une seule ligne.

### Hypothèses encore provisoires
Voir le tableau « Hypothèses provisoires ». En particulier : **seuils de débit vides** (le trafic suit `charge_pct` tant qu'ils le sont), seuils de `charge_pct`, durée d'une tranche (15 min), coefficients de durée en voiture, vitesses, paires de la simulation, définition des nœuds isolés, types libres pour les signalements et les véhicules, tout changement de statut accepté.

### Points à faire confirmer par le frontend
1. Les **formats de réponse** (champs, GeoJSON `[lon, lat]`, `lat,lon` en entrée) à partir de `exemples/`.
2. `POST /api/signalements` en **multipart** (pas du JSON) et `photo_url` relatif à préfixer.
3. Le **tracé d'itinéraire va de nœud à nœud** : le frontend dessine le raccord depuis la position de l'usager ; `distance_m` et `duree_min` ne le comptent pas.
4. En mode fictif, `charge_pct` varie selon le créneau ; **avec la vraie base, les trois créneaux donnent le même niveau** tant que les seuils de débit sont vides.
5. Un **jeton expiré donne 401** même sur `GET /api/signalements` (à gérer : se reconnecter ou ne pas envoyer le jeton).
6. Les arcs sans `charge_pct` ni débit sont **absents** de `/api/trafic`.
7. L'écran de simulation : un trajet « dévié » a un détour en mètres ; les trajets impossibles sont comptés à part ; les nœuds isolés peuvent inclure des îlots préexistants.
8. Pas de route d'administration (stations, arrêts, comptes) : manque connu du contrat.
