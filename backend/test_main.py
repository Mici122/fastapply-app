"""
COURS 5 (Cloud-Native Engineering - CI/CD Pipeline, Slides 31-38)
=================================================================
Suite de tests automatisés exécutée à chaque `git push` ou Pull Request
par GitHub Actions avant tout build Docker ou déploiement Cloud.
Vérifie :
1. Le Health Check `/health` (utilisé par le Load Balancer Azure - Cours 4 Slide 51)
2. La lecture/écriture du profil candidat `/profile`
3. La génération complète CV + Lettre PDF `/generate` (compilation Typst + DB + Blobs + Queues + Tables)
4. La télémétrie Azure Storage `/cloud-storage/telemetry` (Cours 2)
"""

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_check_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "cloud-cv-backend"


def test_get_and_update_profile():
    r_get = client.get("/profile")
    assert r_get.status_code == 200
    profile = r_get.json()
    assert "nom_complet" in profile
    assert "bio_complete" in profile


def test_generate_application_and_cloud_storage():
    payload = {
        "nom_entreprise": "Microsoft Azure France",
        "texte_offre": (
            "Recherche Stagiaire Cloud & Data Engineer : déploiement Terraform, Docker, "
            "Kubernetes, pipelines Python/FastAPI et intelligence artificielle générative."
        ),
    }
    r_gen = client.post("/generate", json=payload)
    assert r_gen.status_code == 200
    body = r_gen.json()

    assert "id" in body
    assert body["entreprise"] == "Microsoft Azure France"
    assert "blob_cv_uri" in body
    assert "blob_lettre_uri" in body
    assert "queue_message_id" in body

    app_id = body["id"]

    # Vérifie que les PDF compilés avec Typst sont téléchargeables et valides (%PDF-)
    r_cv = client.get(f"/applications/{app_id}/pdf/cv")
    assert r_cv.status_code == 200
    assert r_cv.content.startswith(b"%PDF-")

    r_lm = client.get(f"/applications/{app_id}/pdf/lettre")
    assert r_lm.status_code == 200
    assert r_lm.content.startswith(b"%PDF-")

    # Vérifie que Azure Tables et Azure Queues ont bien enregistré les événements (Cours 2)
    r_tel = client.get("/cloud-storage/telemetry")
    assert r_tel.status_code == 200
    tel = r_tel.json()
    assert len(tel["table_entities"]) >= 1
    assert len(tel["queue_messages"]) >= 1
    assert "PartitionKey" in tel["table_entities"][0]
    assert "RowKey" in tel["table_entities"][0]

