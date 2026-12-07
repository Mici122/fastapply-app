# FastApply. — Application Repository (Web + API FastAPI + Serverless)

> **Projet Cloud Computing — JUNIA ISEN**  
> **Enseignant :** Maximilien Walbecq  
> **Dépôt :** Application Repository (1/2) — Voir le dépôt Infrastructure pour Terraform et le rapport (`docs/delivery-report.md`).

## Présentation
**FastApply.** est une application Cloud-Native 3-Tiers conteneurisée permettant de générer sur-mesure un CV A4 et une lettre de motivation au format PDF (via **Gemini** + **Typst**), avec calcul de score ATS et archivage sur **Azure Storage** (Blobs, Queues, Tables).

## Lancement rapide en local
### Avec Docker Compose (Architecture 3-Tiers + PostgreSQL + Azurite)
```powershell
docker compose up --build
```
- Interface Web : `http://localhost:8080`
- API FastAPI & Swagger : `http://localhost:8000/docs`
- Health Check : `http://localhost:8000/health`

### Sans Docker (Python)
```powershell
cd backend
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

## Tests automatisés (CI)
```powershell
cd backend
pytest -v
```
Le pipeline GitHub Actions (`.github/workflows/ci-app.yml`) exécute automatiquement `pytest -v` puis `docker build` sur chaque `push` et `pull_request` vers `main`.
