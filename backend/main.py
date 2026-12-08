import os
import tempfile
from pathlib import Path
from typing import List, Optional

import typst
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from database import (
    delete_application_row,
    fetch_application_pdf,
    fetch_applications,
    fetch_profile,
    init_db,
    insert_application,
    save_profile,
    update_application_row,
)
from storage_cloud import CloudStorageManager

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
cloud_storage = CloudStorageManager()

app = FastAPI(
    title="FastApply — Cloud CV & Application Tracker API",
    description="API FastApply de génération de CV/LM sur-mesure et suivi de candidatures",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


init_db()


# --- Schémas Pydantic (identiques à core.py pour une qualité maximale du CV) ---
class CVAdaptation(BaseModel):
    titre_cv: str = Field(description="Titre de poste précis adapté à l'offre")
    accroche: str = Field(
        description="3 phrases denses liant profil, compétences, valeur ajoutée et recherche de stage de fin d'études de 6 mois à partir de février 2027"
    )
    comp_langages: str
    comp_ia: str
    comp_data_eng: str
    comp_outils: str
    puces_airc: List[str] = Field(description="3 puces d'impact détaillées sur le stage AIRC Lab")
    puces_gorgonia: List[str] = Field(description="2 puces concises sur Gorgonia Apartments")
    puces_chu: List[str] = Field(description="2 puces sur le score de fragilité (11 932 patients, 192 variables, précision 0,96)")
    puces_archimeuble: List[str] = Field(description="2 puces sur le projet industriel Archimeuble (équipe de 6)")
    puces_banque: List[str] = Field(description="1 à 2 puces sur la BI prédictive trésorerie bancaire")


class LettreMotivation(BaseModel):
    entreprise: str
    service: str
    objet: str
    introduction: str
    valeur_ajoutee: str
    projection_entreprise: str
    politesse: str


class CandidaturePack(BaseModel):
    cv: CVAdaptation
    lettre: LettreMotivation
    score_ats: int = Field(
        description="Score réaliste d'adéquation ATS entre le profil et l'offre (entre 55 et 98)"
    )
    mots_cles_couverts: List[str] = Field(
        description="5 à 8 mots-clés techniques ou métiers de l'offre couverts par le profil et injectés dans le CV"
    )
    points_vigilance: List[str] = Field(
        description="1 à 3 compétences ou sujets de l'offre à approfondir pour l'entretien (honnêteté)"
    )
    message_approche: str = Field(
        description="Message court (4 à 5 phrases sobres) à copier-coller pour contacter le recruteur sur LinkedIn ou par e-mail"
    )


class GenerateRequest(BaseModel):
    texte_offre: str
    nom_entreprise: str = ""
    api_key_override: Optional[str] = None


class ProfileSchema(BaseModel):
    nom_complet: str
    sous_titre: str
    coordonnees: str
    bio_complete: str


class ApplicationUpdateSchema(BaseModel):
    entreprise: str
    poste: str
    statut: str
    notes: str


def escape_typst(text: str) -> str:
    """Échappe les caractères spéciaux Typst courants dans du texte libre."""
    return text.replace("@", "\\@").replace("#", "\\#").replace("$", "\\$")


def formater_liste(puces: List[str]) -> str:
    return "\n".join([f"- {escape_typst(' '.join(p.split()))}" for p in puces])


def build_demo_pack(texte_offre: str, nom_entreprise: str) -> CandidaturePack:
    """Mode démo sans clé API pour garantir que les tests CI/CD fonctionnent toujours."""
    ent = nom_entreprise.strip() or "Entreprise Partenaire"
    premiere_ligne = texte_offre.strip().splitlines()[0][:60] if texte_offre.strip() else "Ingénieur Data & Cloud"

    # Analyse lexicale de l'offre pour extraire de vrais mots-clés techniques même sans IA
    offre_low = texte_offre.lower()
    catalogue_profil = [
        ("python", "Python"),
        ("sql", "SQL"),
        ("azure", "Microsoft Azure"),
        ("docker", "Docker"),
        ("kubernetes", "Kubernetes"),
        ("fastapi", "FastAPI"),
        ("machine learning", "Machine Learning"),
        ("ia", "IA Générative / LLM"),
        ("llm", "LLM & Agents"),
        ("langchain", "LangChain"),
        ("pytorch", "PyTorch"),
        ("scikit", "scikit-learn"),
        ("data", "Data Engineering"),
        ("cloud", "Architecture Cloud"),
        ("terraform", "Terraform (IaC)"),
        ("ci/cd", "CI/CD"),
        ("git", "Git"),
        ("power bi", "Power BI"),
        ("dbt", "dbt"),
        ("react", "React / TypeScript"),
        ("nosql", "NoSQL / MongoDB"),
        ("postgres", "PostgreSQL"),
    ]
    couverts = [label for token, label in catalogue_profil if token in offre_low]
    if len(couverts) < 4:
        for fallback_kw in ["Python", "SQL", "Docker", "Machine Learning", "Architecture Cloud"]:
            if fallback_kw not in couverts:
                couverts.append(fallback_kw)
            if len(couverts) >= 6:
                break
    couverts = couverts[:8]

    # Points à préparer en entretien selon ce que mentionne l'offre
    vigilance_catalogue = [
        ("aws", "Transposer l'expérience Microsoft Azure vers l'écosystème AWS"),
        ("gcp", "Transposer l'expérience Microsoft Azure vers Google Cloud Platform"),
        ("spark", "Détailler le passage à l'échelle distribué (PySpark / Databricks)"),
        ("kafka", "Préparer un cas d'architecture streaming temps réel (Kafka / Queues)"),
        ("airflow", "Illustrer l'orchestration de pipelines de données en production"),
    ]
    vigilance = [msg for token, msg in vigilance_catalogue if token in offre_low][:2]
    if not vigilance:
        vigilance = [
            f"Préciser le contexte métier et les volumétries propres à {ent}",
            "Préparer une démonstration chiffrée des projets AIRC Lab (AUC 0,92) et CHU de Lille (0,96)",
        ]

    score_ats = min(95, 76 + len(couverts) * 2)

    message_approche = (
        f"Bonjour,\n\n"
        f"Élève-ingénieur en dernière année Big Data & IA à JUNIA ISEN, je viens de vous adresser ma candidature "
        f"pour l'offre « {premiere_ligne} » au sein de {ent}.\n"
        f"Fort d'une expérience en déploiement de modèles prédictifs et d'architectures Cloud ({', '.join(couverts[:4])}) "
        f"à l'AIRC Lab et avec le CHU de Lille, je serais ravi d'échanger quelques minutes avec vous sur vos enjeux techniques.\n\n"
        f"Bien cordialement,\nMicipssa Djaroun"
    )

    return CandidaturePack(
        score_ats=score_ats,
        mots_cles_couverts=couverts,
        points_vigilance=vigilance,
        message_approche=message_approche,
        cv=CVAdaptation(
            titre_cv=f"Ingénieur Data, IA & Cloud — {premiere_ligne}",
            accroche=(
                "Élève-ingénieur en dernière année à JUNIA ISEN spécialisé en Big Data, IA et architectures Cloud. "
                "Fort d'expériences en modélisation prédictive (AUC de 0,92 sur 32 000 étudiants, précision de 0,96 sur 11 932 patients au CHU de Lille) "
                "et en déploiement full-stack conteneurisé, je recherche un stage de fin d'études de 6 mois à partir de février 2027."
            ),
            comp_langages="Python, SQL, R, NoSQL, TypeScript, Bash",
            comp_ia="Machine Learning, LLM, LangChain, DeepSeek, PyTorch, TensorFlow, scikit-learn, Pandas, NumPy",
            comp_data_eng="dbt, Microsoft Azure, Docker, Kubernetes, MongoDB Atlas, PostgreSQL, APIs REST",
            comp_outils="Power BI, Git, GitHub Copilot, Excel, Gestion de projet Agile",
            puces_airc=[
                "Conception d'un système de recommandations personnalisées et de notifications intelligentes (LangChain, DeepSeek, architecture agentique), améliorant l'engagement utilisateur.",
                "Développement full-stack d'un tableau de bord de suivi du risque de décrochage étudiant (React, TypeScript, Express, MongoDB Atlas, Auth0).",
                "Modèles prédictifs de détection du risque de décrochage (AUC de 0,92) sur le dataset OULAD, 32 000 étudiants.",
            ],
            puces_gorgonia=[
                "Analyse des données de ventes et de fréquentation avec Excel et R, identifiant des tendances saisonnières.",
                "Recommandations et optimisations pour la politique d'achats et le pricing dynamique.",
            ],
            puces_chu=[
                "Outil prédictif basé sur 11 932 participants et 192 variables : modélisation des données et construction d'un score de fragilité atteignant une précision de 0,96, avec projection du risque de dépendance.",
                "Collaboration étroite avec les équipes médicales du CHU de Lille (Python, scikit-learn, validation statistique).",
            ],
            puces_archimeuble=[
                "Ingestion et structuration des données techniques internes et nomenclatures de fabrication pour automatiser la création de notices en kit.",
                "Conception d'un algorithme de séquençage logique d'assemblage et génération dynamique de notices PDF illustrées au sein d'une équipe agile de 6 élèves-ingénieurs ISEN.",
            ],
            puces_banque=[
                "Analyse d'opportunité d'une solution de BI prédictive pour la gestion de trésorerie bancaire : prévision des flux de cash multi-devises, simulation de scénarios de taux et gouvernance des données.",
            ],
        ),
        lettre=LettreMotivation(
            entreprise=ent,
            service="Direction Technique / Recrutement Data & IA",
            objet=f"Candidature — {premiere_ligne}",
            introduction=(
                f"Actuellement en dernière année de cycle ingénieur Big Data & IA à JUNIA ISEN, "
                f"je vous adresse ma candidature pour rejoindre {ent} dans le cadre de votre offre « {premiere_ligne} »."
            ),
            valeur_ajoutee=(
                "Au cours de mon expérience à l'AIRC Lab et de mes projets avec le CHU de Lille, j'ai développé et déployé "
                "des pipelines de données robustes, des architectures agentiques (LangChain, DeepSeek) et des modèles prédictifs à haute précision (AUC 0,92 sur 32 000 étudiants, précision 0,96 sur 11 932 patients)."
            ),
            projection_entreprise=(
                f"Intégrer les équipes de {ent} représente pour moi l'opportunité idéale de mettre mes compétences "
                "en Data Engineering, Machine Learning et Cloud au service de vos projets à fort impact dès février 2027."
            ),
            politesse="Dans l'attente de pouvoir échanger avec vous lors d'un entretien, je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
        ),
    )


def compile_pdf_bytes(typst_source: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmpdir:
        typ_path = Path(tmpdir) / "doc.typ"
        pdf_path = Path(tmpdir) / "doc.pdf"
        typ_path.write_text(typst_source, encoding="utf-8")
        typst.compile(str(typ_path), output=str(pdf_path))
        return pdf_path.read_bytes()


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "cloud-cv-backend"}


@app.get("/profile", response_model=ProfileSchema)
def get_profile():
    return fetch_profile()


@app.put("/profile", response_model=ProfileSchema)
def update_profile(data: ProfileSchema):
    save_profile(data.nom_complet, data.sous_titre, data.coordonnees, data.bio_complete)
    return data


@app.post("/generate")
def generate_application(req: GenerateRequest):
    if len(req.texte_offre.strip()) < 20:
        raise HTTPException(status_code=400, detail="Le descriptif de l'offre est trop court (min. 20 caractères).")

    profile = fetch_profile()
    # Utilise prioritairement le fichier profil.txt complet de 0CV s'il est présent sur la machine
    root_profil_path = BASE_DIR.parent.parent / "profil.txt"
    if root_profil_path.exists():
        profil_complet = root_profil_path.read_text(encoding="utf-8")
    else:
        profil_complet = profile["bio_complete"]

    api_key = (req.api_key_override or os.getenv("GEMINI_API_KEY") or "").strip()

    mode_utilise = "gemini"
    if api_key:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        prompt = f"""
PROFIL DU CANDIDAT (Ne rien inventer, respecter scrupuleusement les chiffres) :
{profil_complet}

OFFRE VISÉE :
{f"Entreprise : {req.nom_entreprise}" if req.nom_entreprise.strip() else ""}
{req.texte_offre}

Adapte le CV et rédige la lettre de motivation pour maximiser l'adéquation technique sans inventer d'expérience.
Conserve toutes les métriques réelles (11 932 participants, 192 variables, précision 0,96, AUC 0,92, OULAD 32 000 étudiants, équipe de 6 pour Archimeuble).
Calcule également :
- `score_ats` (entier entre 55 et 98) évaluant l'adéquation entre l'offre et le profil réel,
- `mots_cles_couverts` : les 5 à 8 compétences/mots-clés clés de l'offre présents dans le profil et mis en avant dans le CV,
- `points_vigilance` : 1 à 3 points techniques ou métiers de l'offre à préparer pour l'entretien,
- `message_approche` : un message court (4-5 phrases sobres et professionnelles) prêt à copier-coller pour contacter le recruteur sur LinkedIn ou par e-mail.
"""
        pack = None
        last_error = None
        models_to_try = [
            os.getenv("GEMINI_MODEL", "gemini-3-flash-preview"),
            "gemini-flash-latest",
            "gemini-2.5-flash-lite",
            "gemini-3.1-flash-lite",
        ]
        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=CandidaturePack,
                        temperature=0.2,
                    ),
                )
                pack = CandidaturePack.model_validate_json(response.text)
                break
            except Exception as exc:
                last_error = exc
                continue
        if pack is None:
            print(f"[Gemini Fallback] Erreur API sur tous les modèles ({last_error})")
            mode_utilise = "demo_fallback"
            pack = build_demo_pack(req.texte_offre, req.nom_entreprise)
    else:
        mode_utilise = "demo"
        pack = build_demo_pack(req.texte_offre, req.nom_entreprise)

    if req.nom_entreprise.strip():
        pack.lettre.entreprise = req.nom_entreprise.strip()

    # Compilation des PDF via Typst (avec le même template exact que 0CV/core.py)
    tmpl_cv = (BASE_DIR / "templates" / "cv.typ").read_text(encoding="utf-8")
    tmpl_lettre = (BASE_DIR / "templates" / "lettre.typ").read_text(encoding="utf-8")

    cv = pack.cv
    source_cv = (
        tmpl_cv.replace("{{TITRE_CV}}", escape_typst(cv.titre_cv.strip()))
        .replace("{{ACCROCHE}}", escape_typst(" ".join(cv.accroche.split())))
        .replace("{{COMP_LANGAGES}}", escape_typst(" ".join(cv.comp_langages.split())))
        .replace("{{COMP_IA}}", escape_typst(" ".join(cv.comp_ia.split())))
        .replace("{{COMP_DATA_ENG}}", escape_typst(" ".join(cv.comp_data_eng.split())))
        .replace("{{COMP_OUTILS}}", escape_typst(" ".join(cv.comp_outils.split())))
        .replace("{{EXP_AIRC}}", formater_liste(cv.puces_airc))
        .replace("{{EXP_GORGONIA}}", formater_liste(cv.puces_gorgonia))
        .replace("{{PROJET_CHU}}", formater_liste(cv.puces_chu))
        .replace("{{PROJET_ARCHIMEUBLE}}", formater_liste(cv.puces_archimeuble))
        .replace("{{PROJET_BANQUE}}", formater_liste(cv.puces_banque))
    )

    lettre = pack.lettre
    source_lettre = (
        tmpl_lettre.replace("{{ENTREPRISE}}", escape_typst(lettre.entreprise))
        .replace("{{SERVICE}}", escape_typst(lettre.service))
        .replace("{{OBJET}}", escape_typst(lettre.objet))
        .replace("{{INTRO}}", escape_typst(lettre.introduction))
        .replace("{{VALEUR}}", escape_typst(lettre.valeur_ajoutee))
        .replace("{{PROJECTION}}", escape_typst(lettre.projection_entreprise))
        .replace("{{POLITESSE}}", escape_typst(lettre.politesse))
    )

    cv_bytes = compile_pdf_bytes(source_cv)
    lettre_bytes = compile_pdf_bytes(source_lettre)

    app_id = insert_application(
        entreprise=lettre.entreprise,
        poste=cv.titre_cv,
        texte_offre=req.texte_offre,
        accroche_cv=cv.accroche,
        objet_lettre=lettre.objet,
        cv_pdf=cv_bytes,
        lettre_pdf=lettre_bytes,
        score_ats=pack.score_ats,
        mots_cles=pack.mots_cles_couverts,
        points_vigilance=pack.points_vigilance,
        message_approche=pack.message_approche,
    )

    # --- COURS 2 (Storage on the Cloud) : Intégration Azure Storage Account ---
    # 1. Azure Blobs : stockage objet des PDF générés (CV & Lettre)
    blob_cv_uri = cloud_storage.upload_pdf_blob(
        app_id=app_id,
        doc_type="cv",
        pdf_bytes=cv_bytes,
        metadata={"entreprise": lettre.entreprise, "doc_type": "cv"},
    )
    blob_lm_uri = cloud_storage.upload_pdf_blob(
        app_id=app_id,
        doc_type="lettre",
        pdf_bytes=lettre_bytes,
        metadata={"entreprise": lettre.entreprise, "doc_type": "lettre"},
    )

    # 2. Azure Queues : publication d'un message d'événement asynchrone (< 64 KB)
    queue_msg_id = cloud_storage.enqueue_pdf_event(
        {
            "application_id": app_id,
            "entreprise": lettre.entreprise,
            "poste": cv.titre_cv,
            "blob_cv_uri": blob_cv_uri,
            "blob_lettre_uri": blob_lm_uri,
        }
    )

    # 3. Azure Tables : enregistrement d'une entité NoSQL (PartitionKey + RowKey)
    cloud_storage.insert_audit_entity(
        entreprise=lettre.entreprise,
        poste=cv.titre_cv,
        app_id=app_id,
        mode_ia=mode_utilise,
        blob_cv_uri=blob_cv_uri,
        blob_lm_uri=blob_lm_uri,
    )

    # 4. Synchronisation locale avec le dossier 0CV (outputs/, offres/, candidatures.csv) pour l'extension Chrome
    import csv
    import re
    from datetime import datetime

    root_0cv = BASE_DIR.parent.parent
    dossier_local_str = f"outputs/candidature_{app_id}"
    try:
        if (root_0cv / "outputs").exists():
            raw_slug = req.nom_entreprise.strip() or lettre.entreprise.strip() or f"candidature_{app_id}"
            nom_dossier = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_slug.lower()).strip("_") or f"candidature_{app_id}"
            out_dir = root_0cv / "outputs" / nom_dossier
            if (out_dir / "CV.pdf").exists():
                nom_dossier = f"{nom_dossier}_{datetime.now():%Y%m%d_%H%M%S}"
                out_dir = root_0cv / "outputs" / nom_dossier
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "cv.typ").write_text(source_cv, encoding="utf-8")
            (out_dir / "lettre.typ").write_text(source_lettre, encoding="utf-8")
            (out_dir / "CV.pdf").write_bytes(cv_bytes)
            (out_dir / "Lettre_Motivation.pdf").write_bytes(lettre_bytes)
            dossier_local_str = str(out_dir)

            offres_dir = root_0cv / "offres"
            offres_dir.mkdir(exist_ok=True)
            (offres_dir / f"offre_{datetime.now():%Y%m%d_%H%M%S}_{nom_dossier}.txt").write_text(
                req.texte_offre, encoding="utf-8"
            )

            csv_path = root_0cv / "candidatures.csv"
            file_exists = csv_path.exists()
            with open(csv_path, mode="a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["Date", "Entreprise", "Poste", "Statut", "Dossier", "Notes"])
                writer.writerow([
                    datetime.now().strftime("%Y-%m-%d"),
                    lettre.entreprise,
                    cv.titre_cv,
                    "Générée",
                    f"outputs/{nom_dossier}",
                    "",
                ])
    except Exception as sync_err:
        print(f"[Sync 0CV] Info: {sync_err}")

    return {
        "id": app_id,
        "success": True,
        "status": "success",
        "mode": mode_utilise,
        "entreprise": lettre.entreprise,
        "poste": cv.titre_cv,
        "titre_cv": cv.titre_cv,
        "dossier": dossier_local_str,
        "cv_pdf": "CV.pdf",
        "lettre_pdf": "Lettre_Motivation.pdf",
        "accroche_cv": cv.accroche,
        "objet_lettre": lettre.objet,
        "score_ats": pack.score_ats,
        "mots_cles_couverts": pack.mots_cles_couverts,
        "points_vigilance": pack.points_vigilance,
        "message_approche": pack.message_approche,
        "blob_cv_uri": blob_cv_uri,
        "blob_lettre_uri": blob_lm_uri,
        "queue_message_id": queue_msg_id,
    }


class ExtensionGenerateRequest(BaseModel):
    texte: Optional[str] = None
    texte_offre: Optional[str] = None
    nom_entreprise: str = ""


@app.post("/generer")
def generate_from_chrome_extension(req: ExtensionGenerateRequest):
    """Endpoint de compatibilité directe avec l'extension Chrome (extension-candidature)."""
    texte_final = (req.texte or req.texte_offre or "").strip()
    return generate_application(
        GenerateRequest(texte_offre=texte_final, nom_entreprise=req.nom_entreprise)
    )


@app.get("/cloud-storage/telemetry")
def get_cloud_storage_telemetry():
    """Expose l'état des ressources Azure Storage (Blobs, Queues, Tables) du Cours 2."""
    return {
        "status": cloud_storage.get_status(),
        "table_entities": cloud_storage.list_audit_entities(limit=20),
        "queue_messages": cloud_storage.list_queue_messages(limit=20),
    }


@app.get("/applications")
def list_applications():
    return fetch_applications()


@app.put("/applications/{app_id}")
def update_application(app_id: int, data: ApplicationUpdateSchema):
    ok = update_application_row(app_id, data.entreprise, data.poste, data.statut, data.notes)
    if not ok:
        raise HTTPException(status_code=404, detail="Candidature introuvable")
    return {"status": "updated"}


@app.delete("/applications/{app_id}")
def delete_application(app_id: int):
    ok = delete_application_row(app_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Candidature introuvable")
    return {"status": "deleted"}


@app.get("/applications/{app_id}/pdf/{doc_type}")
def download_pdf(app_id: int, doc_type: str, inline: bool = False):
    record = fetch_application_pdf(app_id)
    if not record:
        raise HTTPException(status_code=404, detail="Candidature introuvable")

    safe_ent = "".join(c if c.isalnum() else "_" for c in record["entreprise"])
    # inline=1 : affichage dans un <iframe> du frontend ; sinon téléchargement
    disposition = "inline" if inline else "attachment"
    if doc_type == "cv" and record["cv_pdf"]:
        return Response(
            content=record["cv_pdf"],
            media_type="application/pdf",
            headers={"Content-Disposition": f'{disposition}; filename="CV_{safe_ent}.pdf"'},
        )
    if doc_type == "lettre" and record["lettre_pdf"]:
        return Response(
            content=record["lettre_pdf"],
            media_type="application/pdf",
            headers={"Content-Disposition": f'{disposition}; filename="Lettre_{safe_ent}.pdf"'},
        )
    raise HTTPException(status_code=404, detail="PDF non disponible")


# Permet d'utiliser le frontend « Dossier. » directement sur http://localhost:8000 (sans Nginx/Docker)
# tout en restant 100 % compatible avec le reverse-proxy Nginx (/api/*) sur http://localhost:8080
@app.middleware("http")
async def strip_api_prefix_middleware(request: Request, call_next):
    path = request.scope.get("path", "")
    if path.startswith("/api/"):
        request.scope["path"] = path[4:] or "/"
    return await call_next(request)


FRONTEND_WEB_DIR = (
    BASE_DIR / "static_site"
    if (BASE_DIR / "static_site").exists()
    else BASE_DIR.parent / "frontend-web" / "site"
)
if FRONTEND_WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_WEB_DIR), html=True), name="frontend-web")

