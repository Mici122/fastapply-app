import os
import requests
import pandas as pd
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(
    page_title="FastApply — CV & Suivi IA",
    layout="wide",
    page_icon="☁️",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    .metric-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px 20px;
        text-align: left;
    }
    .metric-valeur {
        font-size: 26px;
        font-weight: 700;
        color: #0f172a;
        margin-top: 4px;
    }
    .metric-label {
        font-size: 13px;
        color: #64748b;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .result-card {
        background-color: #f0fdf4;
        border: 1px solid #bbf7d0;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 16px;
    }
</style>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("⚙️ Configuration Cloud")
    api_key_override = st.text_input(
        "Clé API Gemini (optionnelle)",
        type="password",
        help="Si vide, utilise la clé du serveur ou bascule automatiquement sur le mode Démo pour tester sans clé.",
    )
    try:
        r_health = requests.get(f"{BACKEND_URL}/health", timeout=2)
        if r_health.ok:
            st.success(f"Backend API connecté ({BACKEND_URL})")
        else:
            st.error("Backend API en erreur")
    except Exception:
        st.error(f"Backend API injoignable sur {BACKEND_URL}")

st.title("☁️ FastApply — Générateur CV/LM & Suivi")

tab_gen, tab_suivi, tab_profil, tab_cloud = st.tabs(
    [
        "🚀 Nouvelle candidature",
        "📊 Suivi & Pipeline",
        "👤 Profil Candidat",
        "☁️ Ressources Cloud (Cours 1–5)",
    ]
)

# ==========================================
# ONGLET 1 : GÉNÉRATION
# ==========================================
with tab_gen:
    col_gauche, col_droite = st.columns([5, 4], gap="large")

    with col_gauche:
        st.subheader("Offre cible")
        nom_custom = st.text_input(
            "Entreprise / Référence", placeholder="Ex: Decathlon, OVHcloud, Capgemini..."
        )
        texte_offre = st.text_area(
            "Descriptif du poste",
            height=300,
            placeholder="Collez le texte complet de l'offre d'emploi ou de stage ici...",
        )
        lancer = st.button(
            "⚡ Adapter le profil et compiler les PDF",
            type="primary",
            use_container_width=True,
        )

    with col_droite:
        st.subheader("Aperçu & Téléchargements")
        if lancer:
            if len(texte_offre.strip()) < 20:
                st.error("Veuillez saisir un descriptif d'offre d'au moins 20 caractères.")
            else:
                with st.spinner("Adaptation IA & compilation Typst sur le Backend..."):
                    try:
                        resp = requests.post(
                            f"{BACKEND_URL}/generate",
                            json={
                                "texte_offre": texte_offre,
                                "nom_entreprise": nom_custom,
                                "api_key_override": api_key_override or None,
                            },
                            timeout=60,
                        )
                        if not resp.ok:
                            st.error(f"Erreur API : {resp.text}")
                        else:
                            st.session_state["last_generated"] = resp.json()
                    except Exception as e:
                        st.error(f"Erreur de connexion au backend : {e}")

        last_gen = st.session_state.get("last_generated")
        if last_gen:
            app_id = last_gen["id"]
            badge_mode = (
                "✨ Généré avec Gemini IA"
                if last_gen.get("mode") == "gemini"
                else "🧪 Mode Démo (sans clé API)"
            )
            st.markdown(
                f"""
                <div class="result-card">
                    <strong style="color: #166534; font-size: 16px;">✓ Candidature #{app_id} générée ({badge_mode})</strong>
                    <p style="margin: 6px 0 0 0; color: #15803d; font-size: 14px;">
                        <strong>Entreprise :</strong> {last_gen['entreprise']}<br>
                        <strong>Poste :</strong> {last_gen['poste']}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.expander("Détails générés", expanded=True):
                st.markdown(f"**Accroche CV :**\n> {last_gen['accroche_cv']}")
                st.markdown(f"**Objet lettre :**\n> {last_gen['objet_lettre']}")

            c_dl1, c_dl2 = st.columns(2)
            with c_dl1:
                cv_resp = requests.get(f"{BACKEND_URL}/applications/{app_id}/pdf/cv", timeout=10)
                if cv_resp.ok:
                    st.download_button(
                        label="📄 Télécharger CV (PDF)",
                        data=cv_resp.content,
                        file_name=f"CV_{last_gen['entreprise'].replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
            with c_dl2:
                lm_resp = requests.get(f"{BACKEND_URL}/applications/{app_id}/pdf/lettre", timeout=10)
                if lm_resp.ok:
                    st.download_button(
                        label="✉️ Télécharger Lettre (PDF)",
                        data=lm_resp.content,
                        file_name=f"Lettre_{last_gen['entreprise'].replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        use_container_width=True,
                    )
        else:
            st.info("Renseignez une offre à gauche et lancez la génération pour obtenir vos PDF.")

# ==========================================
# ONGLET 2 : SUIVI & PIPELINE
# ==========================================
with tab_suivi:
    try:
        apps_resp = requests.get(f"{BACKEND_URL}/applications", timeout=10)
        apps_data = apps_resp.json() if apps_resp.ok else []
    except Exception:
        apps_data = []

    if not apps_data:
        st.info("Aucune candidature enregistrée dans la base de données pour le moment.")
    else:
        df = pd.DataFrame(apps_data)

        tot = len(df)
        env = len(df[df["statut"] == "Envoyée"])
        ent = len(df[df["statut"] == "Entretien"])
        ref = len(df[df["statut"] == "Refusée"])

        m1, m2, m3, m4 = st.columns(4)
        m1.markdown(
            f'<div class="metric-card"><div class="metric-label">Total créées</div><div class="metric-valeur">{tot}</div></div>',
            unsafe_allow_html=True,
        )
        m2.markdown(
            f'<div class="metric-card"><div class="metric-label">Envoyées</div><div class="metric-valeur" style="color: #2563eb;">{env}</div></div>',
            unsafe_allow_html=True,
        )
        m3.markdown(
            f'<div class="metric-card"><div class="metric-label">Entretiens</div><div class="metric-valeur" style="color: #16a34a;">{ent}</div></div>',
            unsafe_allow_html=True,
        )
        m4.markdown(
            f'<div class="metric-card"><div class="metric-label">Refusées</div><div class="metric-valeur" style="color: #dc2626;">{ref}</div></div>',
            unsafe_allow_html=True,
        )

        st.write("")
        col_titre, col_save = st.columns([4, 1])
        with col_titre:
            st.subheader("Historique des candidatures (Base de données)")

        df_edite = st.data_editor(
            df[["id", "date", "entreprise", "poste", "statut", "notes"]],
            column_config={
                "id": st.column_config.NumberColumn("ID", disabled=True, width="small"),
                "date": st.column_config.TextColumn("Date", disabled=True, width="small"),
                "entreprise": st.column_config.TextColumn("Entreprise", width="medium"),
                "poste": st.column_config.TextColumn("Poste ciblé", width="large"),
                "statut": st.column_config.SelectboxColumn(
                    "Statut",
                    options=["Générée", "Envoyée", "Relance à faire", "Entretien", "Refusée", "Offre reçue"],
                    required=True,
                    width="medium",
                ),
                "notes": st.column_config.TextColumn("Commentaires / Contacts", width="large"),
            },
            use_container_width=True,
            hide_index=True,
        )

        with col_save:
            if st.button("💾 Enregistrer les statuts", type="primary", use_container_width=True):
                for _, row in df_edite.iterrows():
                    requests.put(
                        f"{BACKEND_URL}/applications/{int(row['id'])}",
                        json={
                            "entreprise": str(row["entreprise"]),
                            "poste": str(row["poste"]),
                            "statut": str(row["statut"]),
                            "notes": str(row["notes"]),
                        },
                        timeout=5,
                    )
                st.success("Base de données mise à jour !")
                st.rerun()

        st.divider()
        st.subheader("📥 Re-télécharger ou supprimer une candidature")
        c_sel, c_b1, c_b2, c_b3 = st.columns([3, 2, 2, 1])
        with c_sel:
            options_map = {f"#{r['id']} — {r['entreprise']} ({r['poste']})": r for r in apps_data}
            selected_label = st.selectbox("Sélectionner une candidature", list(options_map.keys()))
            selected_app = options_map[selected_label]
        with c_b1:
            st.write("")
            cv_dl = requests.get(f"{BACKEND_URL}/applications/{selected_app['id']}/pdf/cv", timeout=10)
            if cv_dl.ok:
                st.download_button(
                    "📄 Télécharger CV",
                    data=cv_dl.content,
                    file_name=f"CV_{selected_app['entreprise'].replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    key=f"dl_cv_{selected_app['id']}",
                    use_container_width=True,
                )
        with c_b2:
            st.write("")
            lm_dl = requests.get(f"{BACKEND_URL}/applications/{selected_app['id']}/pdf/lettre", timeout=10)
            if lm_dl.ok:
                st.download_button(
                    "✉️ Télécharger Lettre",
                    data=lm_dl.content,
                    file_name=f"Lettre_{selected_app['entreprise'].replace(' ', '_')}.pdf",
                    mime="application/pdf",
                    key=f"dl_lm_{selected_app['id']}",
                    use_container_width=True,
                )
        with c_b3:
            st.write("")
            if st.button("🗑️ Supprimer", use_container_width=True):
                requests.delete(f"{BACKEND_URL}/applications/{selected_app['id']}", timeout=5)
                st.rerun()

# ==========================================
# ONGLET 3 : PROFIL CANDIDAT
# ==========================================
with tab_profil:
    st.subheader("Profil utilisé pour la génération de CV & Lettres")
    try:
        prof_resp = requests.get(f"{BACKEND_URL}/profile", timeout=5)
        prof = prof_resp.json() if prof_resp.ok else None
    except Exception:
        prof = None

    if prof:
        with st.form("profile_form"):
            nom = st.text_input("Nom complet", value=prof["nom_complet"])
            sous_titre = st.text_input("Titre / Formation actuelle", value=prof["sous_titre"])
            coordonnees = st.text_input("Coordonnées (en-tête PDF)", value=prof["coordonnees"])
            bio = st.text_area("Parcours détaillé (Expériences, Projets, Compétences)", value=prof["bio_complete"], height=320)
            if st.form_submit_button("💾 Sauvegarder le profil dans la base de données", type="primary"):
                r_up = requests.put(
                    f"{BACKEND_URL}/profile",
                    json={
                        "nom_complet": nom,
                        "sous_titre": sous_titre,
                        "coordonnees": coordonnees,
                        "bio_complete": bio,
                    },
                    timeout=5,
                )
                if r_up.ok:
                    st.success("Profil mis à jour avec succès !")
                else:
                    st.error("Erreur lors de la sauvegarde du profil.")
    else:
        st.warning("Impossible de charger le profil depuis le backend.")

# ==========================================
# ONGLET 4 : TÉLÉMÉTRIE & RESSOURCES CLOUD (COURS 1 À 5)
# ==========================================
with tab_cloud:
    st.subheader("☁️ État en direct des services Cloud (Cours 1 à 5 — JUNIA)")
    try:
        tel_resp = requests.get(f"{BACKEND_URL}/cloud-storage/telemetry", timeout=5)
        telemetry = tel_resp.json() if tel_resp.ok else None
    except Exception:
        telemetry = None

    if telemetry:
        st_info = telemetry.get("status", {})
        c1, c2, c3 = st.columns(3)
        c1.info(f"**Mode Stockage (12-Factor IV) :**\n`{st_info.get('storage_mode')}`")
        c2.success(f"**Réplication (Cours 2) :**\n`{st_info.get('replication')}`")
        c3.warning(f"**Lifecycle Policy (Cours 2) :**\n`{st_info.get('lifecycle_policy')}`")

        col_t, col_q = st.columns(2)
        with col_t:
            st.markdown("#### 🗂️ Azure Tables (`candidaturesaudit` — NoSQL PartitionKey / RowKey)")
            entities = telemetry.get("table_entities", [])
            if entities:
                st.dataframe(pd.DataFrame(entities), use_container_width=True, hide_index=True)
            else:
                st.caption("Générez une candidature pour voir les entités PartitionKey/RowKey apparaître.")

        with col_q:
            st.markdown("#### 📨 Azure Queues (`pdf-generation-events` — Messages Async < 64 KB)")
            q_msgs = telemetry.get("queue_messages", [])
            if q_msgs:
                st.json(q_msgs[:5])
            else:
                st.caption("Aucun message en attente dans la file d'événements.")
    else:
        st.warning("Télémétrie Cloud indisponible (vérifiez que le backend est lancé).")

