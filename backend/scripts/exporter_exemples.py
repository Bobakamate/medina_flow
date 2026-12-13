"""Génère exemples/*.json : la vraie réponse de chaque route, en mode fictif.

    .venv\\Scripts\\python scripts/exporter_exemples.py

Les fichiers viennent de l'application elle-même (ils ne peuvent donc pas s'écarter des schémas).
Écrase les fichiers existants. Ne lit pas le .env.
"""

import json
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

SEUIL_DEBIT_CHARGE_VH_ILLUSTRATION_SEULEMENT = 100
SEUIL_DEBIT_TRES_CHARGE_VH_ILLUSTRATION_SEULEMENT = 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
DEP, ARR = "35.7843,-5.8131", "35.7814,-5.8208"

# (nom du fichier, description de la requête)
INDEX: list[tuple[str, str]] = []


def main() -> None:
    sortie = RACINE / "exemples"
    sortie.mkdir(exist_ok=True)
    for ancien in sortie.glob("*.json"):
        ancien.unlink()

    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings(
            _env_file=None,
            mode_fictif=True,
            photos_dossier=str(Path(tmp) / "photos"),
            demo_mdp_gestionnaire="exemple-gestionnaire",
            demo_mdp_admin="exemple-admin",
            # Seuils de débit D'ILLUSTRATION SEULEMENT (la vraie règle reste à décider par le groupe) :
            # ils servent à montrer une valeur « source: comptage » dans /api/trafic.
            seuil_debit_charge_vh=SEUIL_DEBIT_CHARGE_VH_ILLUSTRATION_SEULEMENT,
            seuil_debit_tres_charge_vh=SEUIL_DEBIT_TRES_CHARGE_VH_ILLUSTRATION_SEULEMENT,
        )
        client = TestClient(create_app(settings))

        def enregistrer(nom: str, description: str, reponse) -> None:
            assert reponse.status_code in (200, 201), (nom, reponse.status_code, reponse.text)
            (sortie / f"{nom}.json").write_text(
                json.dumps(reponse.json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            INDEX.append((nom, description))

        gest = client.post("/api/auth/connexion", json={"email": "gestionnaire@example.test", "mot_de_passe": "exemple-gestionnaire"})
        enregistrer("POST_auth_connexion", 'POST /api/auth/connexion  corps JSON {"email":"gestionnaire@example.test","mot_de_passe":"..."}', gest)
        # Le jeton d'exemple est réel mais éphémère (secret aléatoire de ce lancement) : inutilisable ailleurs.
        h_gest = {"Authorization": f"Bearer {gest.json()['access_token']}"}
        admin = client.post("/api/auth/connexion", json={"email": "admin@example.test", "mot_de_passe": "exemple-admin"})
        h_admin = {"Authorization": f"Bearer {admin.json()['access_token']}"}

        enregistrer("GET_lieux", "GET /api/lieux?q=socco", client.get("/api/lieux", params={"q": "socco"}))
        enregistrer("GET_arrets", "GET /api/arrets?bbox=-5.83,35.77,-5.79,35.80", client.get("/api/arrets", params={"bbox": "-5.83,35.77,-5.79,35.80"}))
        enregistrer("GET_stations", "GET /api/stations", client.get("/api/stations"))
        enregistrer("GET_stations_proches", "GET /api/stations/proches?lat=35.7843&lon=-5.8131&type=taxi&n=3",
                    client.get("/api/stations/proches", params={"lat": 35.7843, "lon": -5.8131, "type": "taxi", "n": 3}))
        enregistrer("GET_itineraire", f"GET /api/itineraire?dep={DEP}&arr={ARR}&mode=pied",
                    client.get("/api/itineraire", params={"dep": DEP, "arr": ARR, "mode": "pied"}))
        enregistrer("GET_lignes_code", "GET /api/lignes/L14", client.get("/api/lignes/L14"))
        enregistrer("GET_trafic", "GET /api/trafic?creneau=matin", client.get("/api/trafic", params={"creneau": "matin"}))
        enregistrer("GET_points-comptage", "GET /api/points-comptage", client.get("/api/points-comptage"))
        enregistrer("GET_points-comptage_id", "GET /api/points-comptage/P1?creneau=matin",
                    client.get("/api/points-comptage/P1", params={"creneau": "matin"}))

        creation = client.post(
            "/api/signalements",
            data={"type": "accident", "position": DEP, "commentaire": "Voiture en panne sur la chaussée"},
            files={"photo": ("photo.png", PNG, "image/png")},
        )
        enregistrer("POST_signalements", "POST /api/signalements  multipart/form-data : type, position, commentaire, photo (fichier)", creation)
        ident = creation.json()["id"]
        enregistrer("PATCH_signalements_id", 'PATCH /api/signalements/1  en-tête Authorization: Bearer <jeton>  corps {"statut":"valide"}',
                    client.patch(f"/api/signalements/{ident}", json={"statut": "valide"}, headers=h_gest))
        enregistrer("GET_signalements", "GET /api/signalements?statut=valide", client.get("/api/signalements", params={"statut": "valide"}))

        enregistrer("GET_indicateurs", "GET /api/indicateurs  (jeton)", client.get("/api/indicateurs", headers=h_gest))
        enregistrer("POST_simulation", 'POST /api/simulation  (jeton)  corps {"arcs_fermes":[106]}',
                    client.post("/api/simulation", json={"arcs_fermes": [106]}, headers=h_gest))
        enregistrer("POST_comptages", "POST /api/comptages  (jeton administrateur)  corps JSON",
                    client.post("/api/comptages", headers=h_admin, json={
                        "branche": 1, "jour": "2026-03-10", "creneau": "matin", "tranche": 1,
                        "sens": "entrant", "type": "voiture", "nombre": 12}))

    lignes = [
        "# Exemples de réponses",
        "",
        "Un fichier JSON par route, généré par `scripts/exporter_exemples.py` à partir de la **vraie** réponse de l'API en mode fictif.",
        "Toutes les données sont **inventées**. Les noms de fichiers sont `MÉTHODE_chemin.json` (`{code}` et `{id}` deviennent `code` et `id`).",
        "",
        "| Fichier | Requête |",
        "|---|---|",
    ]
    lignes += [f"| `{nom}.json` | `{desc}` |" for nom, desc in INDEX]
    lignes += [
        "",
        "Remarques :",
        "- `GET_trafic` : les seuils de débit (100 et 200 véh/h) ne sont qu'une **illustration** pour montrer `source: \"comptage\"` ; la vraie règle reste à décider par le groupe.",
        "- `POST_auth_connexion` : le jeton est éphémère (secret aléatoire de la génération) et ne fonctionne nulle part.",
        "- `POST_signalements` : `photo_url` est un chemin relatif ; le frontend le préfixe par l'adresse de l'API.",
        "",
    ]
    (sortie / "INDEX.md").write_text("\n".join(lignes), encoding="utf-8")
    print(f"{len(INDEX)} exemples écrits dans {sortie}")


if __name__ == "__main__":
    main()
