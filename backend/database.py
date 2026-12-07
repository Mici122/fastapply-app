import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "")
SQLITE_PATH = Path(__file__).resolve().parent / "candidatures.db"

DEFAULT_BIO = """MICIPSSA DJAROUN
Élève-ingénieur en dernière année à JUNIA ISEN — Big Data & IA
Mobilité : France entière | 07 81 69 14 54 | micipssa.djaroun@student.junia.com | Permis B
linkedin.com/in/Micipssa
Recherche : stage de fin d'études de 6 mois à partir de février 2027 (Data Engineering / Data Analysis / IA) — Mobile France entière
FORMATION :
- 2024 - 2027 : Diplôme d'ingénieur, spécialisation Big Data — JUNIA ISEN, Lille
  (Machine Learning, Data Engineering, bases de données NoSQL, conception de systèmes, gestion de projet)
- 2021 - 2024 : Classe préparatoire MPSI — Lycée Ozanam, Lille
  (Mathématiques avancées, physique, sciences de l'ingénieur, Python, SQL)

EXPÉRIENCES PROFESSIONNELLES :
1. 05/2026 - 08/2026 : Stagiaire Ingénieur Data & IA — AIRC Lab, Vietnam National University, Hanoï
   - Conception d'un système de recommandations personnalisées et de notifications intelligentes (LangChain, DeepSeek, architecture agentique), améliorant l'engagement utilisateur.
   - Développement full-stack d'un tableau de bord de suivi du risque de décrochage étudiant (React, TypeScript, Express, MongoDB Atlas, Auth0).
   - Modèles prédictifs de détection du risque de décrochage (AUC de 0,92) sur le dataset OULAD, 32 000 étudiants.

2. 07/2025 - 09/2025 : Mobilité internationale & analyse de données — Gorgonia Apartments, Vérunic, Croatie
   - Analyse des données de ventes et de fréquentation avec Excel et R, identifiant des tendances saisonnières.
   - Recommandations et optimisations pour la politique d'achats et le pricing dynamique.

PROJETS TECHNIQUES :
1. Score de fragilité — CHU de Lille
   - Outil prédictif basé sur 11 932 participants et 192 variables : modélisation des données et construction d'un score de fragilité atteignant une précision de 0,96, avec projection du risque de dépendance.
   - Collaboration étroite avec les équipes médicales du CHU de Lille (Python, scikit-learn, validation statistique).
2. Générateur de notices de montage sur mesure — Projet industriel Archimeuble (Client réel) :
   - Ingestion et structuration des données techniques internes et nomenclatures de fabrication (dimensions, pièces, quincaillerie) pour automatiser la création de notices en kit.
   - Conception d'un algorithme de séquençage logique d'assemblage et génération dynamique de notices PDF illustrées pas à pas.
   - Développement d'un outil logiciel sous Windows au sein d'une équipe agile de 6 élèves-ingénieurs ISEN.
3. BI prédictive pour la gestion de trésorerie bancaire
   - Analyse d'opportunité d'une solution de BI prédictive pour la gestion de trésorerie bancaire : prévision des flux de cash multi-devises et simulation de scénarios de taux et de change.
   - Évaluation des risques et contraintes (SWOT), exigences de qualité et de gouvernance des données, impacts organisationnels.

COMPÉTENCES TECHNIQUES :
- Langages : Python, R, SQL, NoSQL, HTML/CSS, Bash
- IA & Data : Machine Learning, LLM, LangChain, DeepSeek, TensorFlow, PyTorch, Pandas, NumPy, dbt
- Data Analyse & Outils : Power BI, Excel, Docker, Kubernetes, APIs, Git/GitHub Copilot
- Cloud : Microsoft Azure

LANGUES :
- Français : langue maternelle
- Anglais : C1 (professionnel)
- Allemand : B1 (DSD1)

ENGAGEMENTS & CENTRES D'INTÉRÊT :
- Théâtre : représentation au Théâtre du Nord (Lille) devant 100 spectateurs (aisance orale, gestion du stress).
- Entrepreneuriat : activité de e-commerce / revente (gestion d'approvisionnement, pricing, relation client).
- Sport : football en club (7 ans), natation à haut niveau (5 ans, discipline et régularité).
"""


_POSTGRES_AVAILABLE: bool | None = None


def is_postgres() -> bool:
    global _POSTGRES_AVAILABLE
    if not DATABASE_URL.startswith("postgres"):
        return False
    if _POSTGRES_AVAILABLE is not None:
        return _POSTGRES_AVAILABLE
    try:
        import psycopg2
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=3)
        conn.close()
        _POSTGRES_AVAILABLE = True
    except Exception as exc:
        print(f"[Database] PostgreSQL non joignable ({exc}), bascule automatique sur SQLite.")
        _POSTGRES_AVAILABLE = False
    return _POSTGRES_AVAILABLE


def get_conn():
    if is_postgres():
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(str(SQLITE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _placeholder() -> str:
    return "%s" if is_postgres() else "?"


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    if is_postgres():
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                id SERIAL PRIMARY KEY,
                nom_complet TEXT,
                sous_titre TEXT,
                coordonnees TEXT,
                bio_complete TEXT
            );
            CREATE TABLE IF NOT EXISTS applications (
                id SERIAL PRIMARY KEY,
                date_creation TEXT,
                entreprise TEXT,
                poste TEXT,
                statut TEXT,
                notes TEXT,
                texte_offre TEXT,
                accroche_cv TEXT,
                objet_lettre TEXT,
                score_ats INTEGER DEFAULT 88,
                mots_cles_json TEXT DEFAULT '[]',
                vigilance_json TEXT DEFAULT '[]',
                message_approche TEXT DEFAULT '',
                cv_pdf BYTEA,
                lettre_pdf BYTEA
            );
            """
        )
    else:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom_complet TEXT,
                sous_titre TEXT,
                coordonnees TEXT,
                bio_complete TEXT
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_creation TEXT,
                entreprise TEXT,
                poste TEXT,
                statut TEXT,
                notes TEXT,
                texte_offre TEXT,
                accroche_cv TEXT,
                objet_lettre TEXT,
                score_ats INTEGER DEFAULT 88,
                mots_cles_json TEXT DEFAULT '[]',
                vigilance_json TEXT DEFAULT '[]',
                message_approche TEXT DEFAULT '',
                cv_pdf BLOB,
                lettre_pdf BLOB
            );
            """
        )

    # Migration douce pour les bases déjà créées
    for col_def in [
        "score_ats INTEGER DEFAULT 88",
        "mots_cles_json TEXT DEFAULT '[]'",
        "vigilance_json TEXT DEFAULT '[]'",
        "message_approche TEXT DEFAULT ''",
    ]:
        try:
            if is_postgres():
                cur.execute(f"ALTER TABLE applications ADD COLUMN IF NOT EXISTS {col_def}")
            else:
                cur.execute(f"ALTER TABLE applications ADD COLUMN {col_def}")
            conn.commit()
        except Exception:
            conn.rollback()

    cur.execute("SELECT COUNT(*) FROM profiles")
    count = cur.fetchone()[0]
    if count == 0:
        p = _placeholder()
        cur.execute(
            f"INSERT INTO profiles (nom_complet, sous_titre, coordonnees, bio_complete) VALUES ({p}, {p}, {p}, {p})",
            (
                "MICIPSSA DJAROUN",
                "Élève-Ingénieur Big Data & IA — JUNIA ISEN",
                "Lille, France | Mobilité : France entière | 07 81 69 14 54 | micipssa.djaroun@student.junia.com | Permis B",
                DEFAULT_BIO,
            ),
        )
    conn.commit()
    conn.close()


def fetch_profile() -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT nom_complet, sous_titre, coordonnees, bio_complete FROM profiles ORDER BY id ASC LIMIT 1")
    row = cur.fetchone()
    conn.close()
    return {
        "nom_complet": row[0],
        "sous_titre": row[1],
        "coordonnees": row[2],
        "bio_complete": row[3],
    }


def save_profile(nom_complet: str, sous_titre: str, coordonnees: str, bio_complete: str):
    conn = get_conn()
    cur = conn.cursor()
    p = _placeholder()
    cur.execute(
        f"UPDATE profiles SET nom_complet={p}, sous_titre={p}, coordonnees={p}, bio_complete={p}",
        (nom_complet, sous_titre, coordonnees, bio_complete),
    )
    conn.commit()
    conn.close()


def insert_application(
    entreprise: str,
    poste: str,
    texte_offre: str,
    accroche_cv: str,
    objet_lettre: str,
    cv_pdf: bytes,
    lettre_pdf: bytes,
    score_ats: int = 88,
    mots_cles: list[str] | None = None,
    points_vigilance: list[str] | None = None,
    message_approche: str = "",
) -> int:
    conn = get_conn()
    cur = conn.cursor()
    p = _placeholder()
    date_str = datetime.now().strftime("%Y-%m-%d")
    mots_cles_str = json.dumps(mots_cles or [], ensure_ascii=False)
    vigilance_str = json.dumps(points_vigilance or [], ensure_ascii=False)
    params = (
        date_str,
        entreprise,
        poste,
        "Générée",
        "",
        texte_offre,
        accroche_cv,
        objet_lettre,
        score_ats,
        mots_cles_str,
        vigilance_str,
        message_approche,
        cv_pdf,
        lettre_pdf,
    )
    if is_postgres():
        cur.execute(
            f"""
            INSERT INTO applications (
                date_creation, entreprise, poste, statut, notes, texte_offre,
                accroche_cv, objet_lettre, score_ats, mots_cles_json, vigilance_json,
                message_approche, cv_pdf, lettre_pdf
            )
            VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
            RETURNING id
            """,
            params,
        )
        app_id = cur.fetchone()[0]
    else:
        cur.execute(
            f"""
            INSERT INTO applications (
                date_creation, entreprise, poste, statut, notes, texte_offre,
                accroche_cv, objet_lettre, score_ats, mots_cles_json, vigilance_json,
                message_approche, cv_pdf, lettre_pdf
            )
            VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
            """,
            params,
        )
        app_id = cur.lastrowid
    conn.commit()
    conn.close()
    return app_id


def _parse_json_list(val) -> list[str]:
    if not val:
        return []
    try:
        parsed = json.loads(val)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def fetch_applications() -> list[dict]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, date_creation, entreprise, poste, statut, notes, accroche_cv, objet_lettre,
               score_ats, mots_cles_json, vigilance_json, message_approche
        FROM applications ORDER BY id DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": r[0],
            "date": r[1],
            "entreprise": r[2],
            "poste": r[3],
            "statut": r[4],
            "notes": r[5] or "",
            "accroche_cv": r[6] or "",
            "objet_lettre": r[7] or "",
            "score_ats": r[8] if r[8] is not None else 88,
            "mots_cles_couverts": _parse_json_list(r[9]),
            "points_vigilance": _parse_json_list(r[10]),
            "message_approche": r[11] or "",
        }
        for r in rows
    ]


def update_application_row(app_id: int, entreprise: str, poste: str, statut: str, notes: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    p = _placeholder()
    cur.execute(
        f"UPDATE applications SET entreprise={p}, poste={p}, statut={p}, notes={p} WHERE id={p}",
        (entreprise, poste, statut, notes, app_id),
    )
    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def delete_application_row(app_id: int) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    p = _placeholder()
    cur.execute(f"DELETE FROM applications WHERE id={p}", (app_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def fetch_application_pdf(app_id: int) -> dict | None:
    conn = get_conn()
    cur = conn.cursor()
    p = _placeholder()
    cur.execute(f"SELECT entreprise, cv_pdf, lettre_pdf FROM applications WHERE id={p}", (app_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "entreprise": row[0],
        "cv_pdf": bytes(row[1]) if row[1] is not None else None,
        "lettre_pdf": bytes(row[2]) if row[2] is not None else None,
    }
