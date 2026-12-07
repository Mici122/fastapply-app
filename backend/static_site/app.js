/* =========================================================================
   Dossier — logique du frontend (JavaScript natif, sans dépendance)
   Toutes les requêtes passent par /api, redirigé par Nginx vers FastAPI.
   ========================================================================= */
"use strict";

const API = "/api";

const STATUTS = ["Générée", "Envoyée", "Relance à faire", "Entretien", "Refusée", "Offre reçue"];
const STATUT_KEY = {
  "Générée": "draft",
  "Envoyée": "sent",
  "Relance à faire": "followup",
  "Entretien": "interview",
  "Refusée": "rejected",
  "Offre reçue": "offer",
};

const state = {
  apps: [],
  current: null,     // dernière candidature générée (onglet Rédiger)
  doc: "cv",         // document affiché dans l'aperçu
  layout: "table",   // tableau ou pipeline
  search: "",
  statusFilter: "",
  profileLoaded: false,
};

/* ------------------------------------------------------------------ Utilitaires */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const num = (n) => String(n).padStart(3, "0");

const statusKey = (s) => STATUT_KEY[s] || "draft";

const pdfUrl = (id, doc, inline = false) => `${API}/applications/${id}/pdf/${doc}${inline ? "?inline=1" : ""}`;

function fmtDate(value, long = false) {
  if (!value) return "—";
  const d = new Date(String(value).replace(" ", "T"));
  if (Number.isNaN(d.getTime())) return esc(value);
  return d.toLocaleDateString("fr-FR", long
    ? { day: "numeric", month: "long", year: "numeric" }
    : { day: "2-digit", month: "short" });
}

function plural(n, one, many) {
  return `${n.toLocaleString("fr-FR")} ${n > 1 ? many : one}`;
}

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  if (!res.ok) {
    let message = `Erreur ${res.status}`;
    try {
      const body = await res.json();
      if (body.detail) message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* réponse non JSON */ }
    throw new Error(message);
  }
  return (res.headers.get("content-type") || "").includes("json") ? res.json() : res;
}

let toastTimer;
function toast(message, kind = "info") {
  const el = $("#toast");
  el.textContent = message;
  el.dataset.kind = kind;
  el.classList.add("is-visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("is-visible"), kind === "error" ? 6000 : 3500);
}

/* ------------------------------------------------------------------ Routage */
const ROUTES = ["rediger", "suivi", "profil", "infra"];

function route() {
  const wanted = location.hash.replace(/^#\/?/, "");
  const view = ROUTES.includes(wanted) ? wanted : "rediger";

  $$(".view").forEach((el) => { el.hidden = el.dataset.view !== view; });
  $$(".nav a").forEach((a) => a.classList.toggle("is-active", a.dataset.route === view));
  closeDrawer();

  if (view === "suivi") loadApps();
  if (view === "profil") loadProfile();
  if (view === "infra") loadInfra();
  window.scrollTo({ top: 0 });
}

/* ------------------------------------------------------------------ État de l'API */
async function checkHealth() {
  const el = $("#status");
  const label = $(".status__label", el);
  try {
    await api("/health");
    el.dataset.state = "ok";
    label.textContent = "API en ligne";
  } catch {
    el.dataset.state = "down";
    label.textContent = "API injoignable";
  }
}

/* ------------------------------------------------------------------ Rédiger */
const STEP_DELAYS = [0, 1400, 4200]; // la dernière étape attend la réponse du serveur
let stepTimers = [];

function setStep(index, cls) {
  $$("#steps li").forEach((li, i) => {
    li.classList.remove("is-active", "is-done", "is-failed");
    if (i < index) li.classList.add("is-done");
    if (i === index) li.classList.add(cls);
  });
}

function startSteps() {
  const steps = $("#steps");
  steps.hidden = false;
  stepTimers.forEach(clearTimeout);
  stepTimers = STEP_DELAYS.map((delay, i) => setTimeout(() => setStep(i, "is-active"), delay));
}

function finishSteps() {
  stepTimers.forEach(clearTimeout);
  setStep(3, "is-active");
  setTimeout(() => setStep(4, "is-done"), 500);
}

function failSteps() {
  stepTimers.forEach(clearTimeout);
  const active = $$("#steps li").findIndex((li) => li.classList.contains("is-active"));
  setStep(Math.max(active, 0), "is-failed");
}

function buildAtsHtml(app) {
  const score = Number(app.score_ats) || 88;
  const kws = Array.isArray(app.mots_cles_couverts) && app.mots_cles_couverts.length
    ? app.mots_cles_couverts
    : ["Python", "SQL", "Docker", "Machine Learning", "Architecture Cloud"];
  const vig = Array.isArray(app.points_vigilance) && app.points_vigilance.length
    ? app.points_vigilance
    : [`Préciser le contexte métier et les volumétries propres à ${app.entreprise || "l'entreprise"}`];
  const pitch = (app.message_approche || "").trim() || (
    `Bonjour,\n\nÉlève-ingénieur en dernière année Big Data & IA à JUNIA ISEN, je viens de vous adresser ma candidature ` +
    `pour le poste « ${app.poste} » au sein de ${app.entreprise}.\n` +
    `Fort d'une expérience en déploiement de modèles prédictifs et d'architectures Cloud (${kws.slice(0, 3).join(", ")}), ` +
    `je serais ravi d'échanger quelques minutes avec vous.\n\nBien cordialement,\nMicipssa Djaroun`
  );

  return `
    <div class="ats-head">
      <div>
        <p class="eyebrow" style="margin-bottom:4px">Analyse d'adéquation ATS</p>
        <h3 class="mini-title" style="margin:0">${esc(app.entreprise)} — N° ${num(app.id)}</h3>
      </div>
      <div class="ats-score">${score}<small>%</small></div>
    </div>
    <div class="ats-bar"><div class="ats-bar__fill" style="width:${Math.min(100, Math.max(10, score))}%"></div></div>

    <h4 class="mini-title">Mots-clés de l'offre intégrés</h4>
    <ul class="kw-list">${kws.map((k) => `<li class="kw-chip">${esc(k)}</li>`).join("")}</ul>

    <h4 class="mini-title">Points à préparer pour l'entretien</h4>
    <ul class="vigilance-list">${vig.map((v) => `<li>${esc(v)}</li>`).join("")}</ul>

    <div class="pitch-box">
      <div class="pitch-box__head">
        <span class="mini-title" style="margin:0">Message d'approche (LinkedIn / E-mail)</span>
        <button type="button" class="btn btn--text" data-copy-pitch>Copier le message</button>
      </div>
      <p class="pitch-box__text">${esc(pitch)}</p>
    </div>`;
}

function bindCopyPitch(container) {
  const btn = $("[data-copy-pitch]", container);
  const textEl = $(".pitch-box__text", container);
  if (!btn || !textEl) return;
  btn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(textEl.textContent);
      toast("Message d'approche copié dans le presse-papiers.");
    } catch {
      toast("Impossible de copier automatiquement.", "error");
    }
  };
}

function renderPreview() {
  const app = state.current;
  const sheet = $("#preview-sheet");
  const dl = $("#preview-download");
  const atsPanel = $("#ats-panel");
  if (!app) return;

  sheet.innerHTML = `<iframe title="Aperçu — ${state.doc === "cv" ? "CV" : "lettre de motivation"}"
    src="${pdfUrl(app.id, state.doc, true)}#toolbar=0&navpanes=0&view=FitH"></iframe>`;

  const mode = app.mode
    ? (app.mode === "gemini" ? "Gemini" : "mode démo")
    : (app.statut || "Archivé");
  $("#preview-meta").textContent = `N° ${num(app.id)} · ${app.entreprise} · ${mode}`;
  dl.hidden = false;
  dl.href = pdfUrl(app.id, state.doc);
  dl.setAttribute("download", "");

  if (atsPanel) {
    atsPanel.hidden = false;
    atsPanel.innerHTML = buildAtsHtml(app);
    bindCopyPitch(atsPanel);
  }
}

function initCompose() {
  const form = $("#form-generate");
  const textarea = form.elements.offre;
  const btn = $("#btn-generate");

  textarea.addEventListener("input", () => {
    const n = textarea.value.trim().length;
    $("#offre-count").textContent = plural(n, "caractère", "caractères");
  });

  form.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const offre = textarea.value.trim();
    const entreprise = form.elements.entreprise.value.trim();
    if (offre.length < 20) {
      toast("L'offre doit contenir au moins 20 caractères.", "error");
      textarea.focus();
      return;
    }

    btn.disabled = true;
    btn.textContent = "Composition en cours…";
    startSteps();

    try {
      const result = await api("/generate", {
        method: "POST",
        body: JSON.stringify({
          texte_offre: offre,
          nom_entreprise: entreprise,
          api_key_override: localStorage.getItem("gemini_key") || null,
        }),
      });
      finishSteps();
      state.current = result;
      renderPreview();
      toast(result.mode === "gemini"
        ? `Dossier N° ${num(result.id)} composé.`
        : `Dossier N° ${num(result.id)} composé en mode démo (sans IA).`);
      loadApps(true);
    } catch (err) {
      failSteps();
      toast(`Échec de la génération : ${err.message}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Composer le dossier";
    }
  });

  $$(".preview .seg__btn").forEach((b) => b.addEventListener("click", () => {
    state.doc = b.dataset.doc;
    $$(".preview .seg__btn").forEach((x) => x.classList.toggle("is-active", x === b));
    renderPreview();
  }));
}

/* ------------------------------------------------------------------ Suivi */
async function loadApps(silent = false) {
  try {
    state.apps = await api("/applications");
  } catch {
    if (!silent) toast("Impossible de charger le registre.", "error");
  }
  const maxId = state.apps.reduce((m, a) => Math.max(m, a.id), 0);
  $("#next-number").textContent = num(maxId + 1);
  $("#nav-count").textContent = state.apps.length || "";
  if (!state.current && state.apps.length > 0) {
    state.current = state.apps[0];
    renderPreview();
  }
  renderFigures();
  renderLedger();
  renderBoard();
}

function filteredApps() {
  const q = state.search.toLowerCase();
  return state.apps.filter((a) => {
    if (state.statusFilter && a.statut !== state.statusFilter) return false;
    if (!q) return true;
    return [a.entreprise, a.poste, a.notes].some((v) => String(v || "").toLowerCase().includes(q));
  });
}

function renderFigures() {
  const total = state.apps.length;
  const count = (s) => state.apps.filter((a) => a.statut === s).length;
  const sent = state.apps.filter((a) => a.statut !== "Générée").length;
  const answers = count("Entretien") + count("Refusée") + count("Offre reçue");
  const rate = sent ? Math.round((answers / sent) * 100) : null;

  $("#figures").innerHTML = `
    <div><dt>Dossiers</dt><dd>${total}</dd></div>
    <div><dt>Envoyées</dt><dd>${sent}</dd></div>
    <div><dt>Entretiens</dt><dd>${count("Entretien") + count("Offre reçue")}</dd></div>
    <div><dt>Taux de réponse</dt><dd>${rate === null ? "—" : `${rate}<small>%</small>`}</dd></div>`;
}

function statusSelect(app) {
  const options = STATUTS.map((s) => `<option${s === app.statut ? " selected" : ""}>${esc(s)}</option>`).join("");
  return `<span class="tag" data-s="${statusKey(app.statut)}"><select data-action="status" aria-label="Statut">${options}</select></span>`;
}

function emptyState() {
  if (!state.apps.length) {
    return `<div class="empty">
      <p class="empty__title">Le registre est vide.</p>
      <p class="empty__text">Chaque dossier composé dans <a class="link" href="#/rediger">Rédiger</a> apparaîtra ici.</p>
    </div>`;
  }
  return `<div class="empty">
    <p class="empty__title">Aucun résultat.</p>
    <p class="empty__text">Aucune candidature ne correspond à ce filtre.</p>
  </div>`;
}

function renderLedger() {
  const list = filteredApps();
  const el = $("#ledger");
  if (!list.length) { el.innerHTML = emptyState(); return; }

  el.innerHTML = `
    <table class="table ledger">
      <thead><tr><th>N°</th><th>Date</th><th>Entreprise</th><th>Poste</th><th>Adéquation</th><th>Statut</th><th style="text-align:right">Documents</th></tr></thead>
      <tbody>${list.map((a) => `
        <tr data-id="${a.id}">
          <td class="c-num">${num(a.id)}</td>
          <td class="c-date">${fmtDate(a.date)}</td>
          <td class="c-ent">${esc(a.entreprise)}</td>
          <td class="c-poste" title="${esc(a.poste)}">${esc(a.poste)}</td>
          <td class="c-ats">${Number(a.score_ats) || 88} %</td>
          <td class="c-statut">${statusSelect(a)}</td>
          <td class="c-docs">
            <a class="doc-link" href="${pdfUrl(a.id, "cv")}" download>CV</a>
            <a class="doc-link" href="${pdfUrl(a.id, "lettre")}" download>Lettre</a>
          </td>
        </tr>`).join("")}
      </tbody>
    </table>`;
}

function renderBoard() {
  const list = filteredApps();
  $("#board").innerHTML = STATUTS.map((s) => {
    const items = list.filter((a) => a.statut === s);
    return `
      <div class="board__col" data-statut="${esc(s)}">
        <div class="board__head">
          <span class="tag" data-s="${statusKey(s)}">${esc(s)}</span>
          <span class="board__count">${items.length}</span>
        </div>
        ${items.map((a) => `
          <button type="button" class="card" draggable="true" data-id="${a.id}">
            <div class="card__ent">${esc(a.entreprise)}</div>
            <div class="card__poste">${esc(a.poste)}</div>
            <div class="card__meta">N° ${num(a.id)} · ${Number(a.score_ats) || 88}% ATS · ${fmtDate(a.date)}</div>
          </button>`).join("")}
      </div>`;
  }).join("");
}

async function updateApp(id, patch, message = "Modification enregistrée.") {
  const app = state.apps.find((a) => a.id === id);
  if (!app) return;
  const body = { entreprise: app.entreprise, poste: app.poste, statut: app.statut, notes: app.notes || "", ...patch };
  try {
    await api(`/applications/${id}`, { method: "PUT", body: JSON.stringify(body) });
    Object.assign(app, patch);
    renderFigures();
    renderLedger();
    renderBoard();
    toast(message);
  } catch (err) {
    toast(`Échec : ${err.message}`, "error");
    renderLedger();
  }
}

async function deleteApp(id) {
  try {
    await api(`/applications/${id}`, { method: "DELETE" });
    state.apps = state.apps.filter((a) => a.id !== id);
    if (state.current && state.current.id === id) state.current = null;
    closeDrawer();
    renderFigures();
    renderLedger();
    renderBoard();
    $("#nav-count").textContent = state.apps.length || "";
    toast(`Dossier N° ${num(id)} supprimé.`);
  } catch (err) {
    toast(`Échec : ${err.message}`, "error");
  }
}

function initTracking() {
  $("#filter-status").insertAdjacentHTML("beforeend", STATUTS.map((s) => `<option>${esc(s)}</option>`).join(""));

  $("#search").addEventListener("input", (e) => {
    state.search = e.target.value.trim();
    renderLedger();
    renderBoard();
  });
  $("#filter-status").addEventListener("change", (e) => {
    state.statusFilter = e.target.value;
    renderLedger();
    renderBoard();
  });

  $$("[data-layout]").forEach((b) => b.addEventListener("click", () => {
    state.layout = b.dataset.layout;
    $$("[data-layout]").forEach((x) => x.classList.toggle("is-active", x === b));
    $("#ledger").hidden = state.layout !== "table";
    $("#board").hidden = state.layout !== "board";
  }));

  // Tableau : clic sur une ligne -> fiche ; changement de statut en ligne
  const ledger = $("#ledger");
  ledger.addEventListener("change", (e) => {
    if (e.target.dataset.action !== "status") return;
    const id = Number(e.target.closest("tr").dataset.id);
    updateApp(id, { statut: e.target.value }, `Statut : ${e.target.value}.`);
  });
  ledger.addEventListener("click", (e) => {
    if (e.target.closest("select, a")) return;
    const row = e.target.closest("tr[data-id]");
    if (row) openDrawer(Number(row.dataset.id));
  });

  // Pipeline : glisser-déposer entre les colonnes
  const board = $("#board");
  board.addEventListener("dragstart", (e) => {
    const card = e.target.closest(".card");
    if (!card) return;
    e.dataTransfer.setData("text/plain", card.dataset.id);
    e.dataTransfer.effectAllowed = "move";
    card.classList.add("is-dragging");
  });
  board.addEventListener("dragend", (e) => e.target.closest(".card")?.classList.remove("is-dragging"));
  board.addEventListener("dragover", (e) => {
    const col = e.target.closest(".board__col");
    if (!col) return;
    e.preventDefault();
    $$(".board__col", board).forEach((c) => c.classList.toggle("is-over", c === col));
  });
  board.addEventListener("dragleave", (e) => {
    if (!board.contains(e.relatedTarget)) $$(".board__col", board).forEach((c) => c.classList.remove("is-over"));
  });
  board.addEventListener("drop", (e) => {
    const col = e.target.closest(".board__col");
    $$(".board__col", board).forEach((c) => c.classList.remove("is-over"));
    if (!col) return;
    e.preventDefault();
    const id = Number(e.dataTransfer.getData("text/plain"));
    const app = state.apps.find((a) => a.id === id);
    if (app && app.statut !== col.dataset.statut) {
      updateApp(id, { statut: col.dataset.statut }, `${app.entreprise} → ${col.dataset.statut}.`);
    }
  });
  board.addEventListener("click", (e) => {
    const card = e.target.closest(".card");
    if (card) openDrawer(Number(card.dataset.id));
  });
}

/* ------------------------------------------------------------------ Fiche (tiroir) */
function openDrawer(id) {
  const app = state.apps.find((a) => a.id === id);
  if (!app) return;
  const drawer = $("#drawer");
  const options = STATUTS.map((s) => `<option${s === app.statut ? " selected" : ""}>${esc(s)}</option>`).join("");

  drawer.innerHTML = `
    <div class="drawer__backdrop" data-close></div>
    <aside class="drawer__panel" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
      <div class="drawer__head">
        <p class="eyebrow">N° ${num(app.id)} · ${fmtDate(app.date, true)}</p>
        <button type="button" class="btn btn--text" data-close>Fermer <kbd>Échap</kbd></button>
      </div>
      <h2 class="drawer__title" id="drawer-title">${esc(app.entreprise)}</h2>
      <p class="drawer__poste">${esc(app.poste)}</p>

      <label class="field">
        <span class="field__label">Statut</span>
        <select id="d-statut">${options}</select>
      </label>
      <label class="field">
        <span class="field__label">Notes</span>
        <textarea id="d-notes" rows="5" placeholder="Contact, date de relance, retour d'entretien…">${esc(app.notes)}</textarea>
      </label>

      ${app.accroche_cv ? `
      <section class="drawer__section">
        <h3 class="mini-title">Accroche du CV</h3>
        <blockquote class="quote">${esc(app.accroche_cv)}</blockquote>
      </section>` : ""}

      ${app.objet_lettre ? `
      <section class="drawer__section">
        <h3 class="mini-title">Objet de la lettre</h3>
        <p>${esc(app.objet_lettre)}</p>
      </section>` : ""}

      <section class="drawer__section" id="drawer-ats">
        ${buildAtsHtml(app)}
      </section>

      <section class="drawer__section">
        <h3 class="mini-title">Documents</h3>
        <div class="drawer__docs">
          <a class="btn" href="${pdfUrl(app.id, "cv", true)}" target="_blank" rel="noopener">Ouvrir le CV</a>
          <a class="btn" href="${pdfUrl(app.id, "lettre", true)}" target="_blank" rel="noopener">Ouvrir la lettre</a>
        </div>
      </section>

      <div class="drawer__foot">
        <button type="button" class="btn btn--danger" data-action="delete">Supprimer</button>
        <button type="button" class="btn btn--primary" data-action="save">Enregistrer</button>
      </div>
    </aside>`;

  drawer.hidden = false;
  requestAnimationFrame(() => drawer.classList.add("is-open"));
  bindCopyPitch(drawer);

  drawer.onclick = (e) => {
    if (e.target.closest("[data-close]")) return closeDrawer();
    const action = e.target.closest("[data-action]")?.dataset.action;
    if (action === "save") {
      updateApp(app.id, { statut: $("#d-statut").value, notes: $("#d-notes").value }, "Fiche enregistrée.")
        .then(closeDrawer);
    }
    if (action === "delete") {
      const btn = e.target.closest("[data-action]");
      if (btn.classList.contains("is-armed")) return deleteApp(app.id);
      btn.classList.add("is-armed");
      btn.textContent = "Confirmer la suppression";
      setTimeout(() => {
        btn.classList.remove("is-armed");
        btn.textContent = "Supprimer";
      }, 3500);
    }
  };
  $("#d-notes").focus();
}

function closeDrawer() {
  const drawer = $("#drawer");
  if (drawer.hidden) return;
  drawer.classList.remove("is-open");
  setTimeout(() => { drawer.hidden = true; drawer.innerHTML = ""; }, 220);
}

/* ------------------------------------------------------------------ Profil */
async function loadProfile() {
  const form = $("#form-profile");
  if (!state.profileLoaded) {
    try {
      const p = await api("/profile");
      ["nom_complet", "sous_titre", "coordonnees", "bio_complete"].forEach((k) => { form.elements[k].value = p[k] || ""; });
      state.profileLoaded = true;
      updateBioCount();
    } catch {
      toast("Impossible de charger le profil.", "error");
    }
  }
  updateKeyState();
}

function updateBioCount() {
  const text = $("#form-profile").elements.bio_complete.value.trim();
  const words = text ? text.split(/\s+/).length : 0;
  $("#bio-count").textContent = plural(words, "mot", "mots");
}

function updateKeyState() {
  $("#key-state").textContent = localStorage.getItem("gemini_key") ? "enregistrée dans ce navigateur" : "aucune";
}

function initProfile() {
  const form = $("#form-profile");
  form.elements.bio_complete.addEventListener("input", updateBioCount);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    try {
      await api("/profile", { method: "PUT", body: JSON.stringify(data) });
      toast("Profil enregistré.");
    } catch (err) {
      toast(`Échec : ${err.message}`, "error");
    }
  });

  const keyForm = $("#form-key");
  keyForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const key = keyForm.elements.key.value.trim();
    if (!key) return toast("Saisissez une clé avant d'enregistrer.", "error");
    localStorage.setItem("gemini_key", key);
    keyForm.reset();
    updateKeyState();
    toast("Clé enregistrée dans ce navigateur.");
  });
  $("#key-clear").addEventListener("click", () => {
    localStorage.removeItem("gemini_key");
    updateKeyState();
    toast("Clé effacée.");
  });
}

/* ------------------------------------------------------------------ Infrastructure */
const STORAGE_MODE = {
  azure_storage_account: "Azure Storage",
  local_emulated: "Émulation locale",
};

async function loadInfra() {
  let t;
  try {
    t = await api("/cloud-storage/telemetry");
  } catch {
    $("#facts").innerHTML = "";
    $("#table-entities").innerHTML = `<p class="notice">Télémétrie indisponible : le backend ne répond pas.</p>`;
    $("#queue-messages").innerHTML = "";
    return;
  }

  const s = t.status || {};
  $("#facts").innerHTML = `
    <div><dt>Stockage</dt><dd>${esc(STORAGE_MODE[s.storage_mode] || s.storage_mode)}</dd></div>
    <div><dt>Réplication</dt><dd>${esc(s.replication)}</dd></div>
    <div><dt>Conteneur Blob</dt><dd class="mono">${esc(s.blob_container)}</dd></div>
    <div><dt>File</dt><dd class="mono">${esc(s.queue_name)}</dd></div>
    <div><dt>Table</dt><dd class="mono">${esc(s.table_name)}</dd></div>`;

  const entities = t.table_entities || [];
  $("#table-entities").innerHTML = entities.length ? `
    <table class="table table--compact">
      <thead><tr><th>PartitionKey</th><th>RowKey</th><th>Poste</th><th>Mode</th><th>Créée</th></tr></thead>
      <tbody>${entities.map((e) => `
        <tr>
          <td class="mono">${esc(e.PartitionKey)}</td>
          <td class="mono">${esc(e.RowKey)}</td>
          <td>${esc(e.Poste)}</td>
          <td class="mono">${esc(e.GenerationMode)}</td>
          <td class="mono">${fmtDate(e.CreatedAt)}</td>
        </tr>`).join("")}
      </tbody>
    </table>` : `<p class="notice">Aucune entité. Composez un dossier pour en créer une.</p>`;

  const messages = t.queue_messages || [];
  $("#queue-messages").innerHTML = messages.length ? `
    <ul class="queue">${messages.slice(0, 12).map((m) => `
      <li>
        <span class="mono">${esc(String(m.message_id || "").slice(0, 8))}</span>
        <span class="mono">${esc(m.event_type)}</span>
        <span>${esc(m.payload?.entreprise)} — N° ${num(m.payload?.application_id ?? 0)}</span>
        <span class="mono">${fmtDate(m.timestamp)}</span>
      </li>`).join("")}
    </ul>` : `<p class="notice">File vide.</p>`;
}

/* ------------------------------------------------------------------ Démarrage */
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeDrawer();
});

window.addEventListener("hashchange", route);

initCompose();
initTracking();
initProfile();
checkHealth();
setInterval(checkHealth, 20000);
loadApps(true);
route();

