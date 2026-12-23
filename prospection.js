// Prospection : candidatures spontanées, entreprise par entreprise.
// La liste des entreprises vient de data/prospects.json (public : noms d'entreprises seulement).
// Le suivi, les contacts (nom, e-mail, LinkedIn) et les entreprises ajoutées à la main restent sur le téléphone.

const PSTAGES = ["À étudier", "Prêt", "Contacté", "Relancé", "Réponse", "Rendez-vous", "Pas maintenant"];
const PROSP_KEY = "veille-pro:prospection";
const PROSP_OWN_KEY = "veille-pro:prospects-perso";
const WEEK_GOAL = 5;
const NIVEAU_ORDRE = { sur: 0, bon: 1, reve: 2 }; // la stratégie : commencer par les « sûres » pour roder le message
const DEFAULT_FAMILLES = {
  "studio-ia": "Studios et maisons de production avec une activité IA",
  agence: "Agences de pub et social media",
  sport: "Sport et événementiel",
  marque: "Marques avec un studio créatif interne",
  freelance: "Studios pour des missions freelance",
};
const DEFAULT_NIVEAUX = { reve: "Rêve", bon: "Bon match", sur: "Sûr" };

let prosp = { familles: DEFAULT_FAMILLES, niveaux: DEFAULT_NIVEAUX, entreprises: [] };
let suivi = readJSON(PROSP_KEY, {});
let perso = readJSON(PROSP_OWN_KEY, []);
let pFiltre = "todo";

const saveSuivi = () => writeJSON(PROSP_KEY, suivi);
const savePerso = () => writeJSON(PROSP_OWN_KEY, perso);
const todayISO = () => new Date().toISOString().slice(0, 10);
const daysSince = (iso) => (iso ? ageDays(iso) : 0);
const allProspects = () => [...(prosp.entreprises || []), ...perso];
const prospById = (id) => allProspects().find((e) => e.id === id);
const stateOf = (id) => suivi[id] || { etape: "À étudier" };

// Début de la semaine en cours (lundi), pour le compteur.
function weekStart() {
  const d = new Date(); d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return d;
}
const contactsThisWeek = () => Object.values(suivi).filter((s) => s.contacte && new Date(s.contacte + "T12:00:00") >= weekStart()).length;

// Ce qu'il faut faire aujourd'hui pour une entreprise : relance à 5 j, dernière relance à 12 j, recontact à 3 mois.
function dueAction(s) {
  if (s.etape === "Contacté" && daysSince(s.contacte) >= 5) return "Relance à faire";
  if (s.etape === "Relancé" && (s.relances || 1) < 2 && daysSince(s.contacte) >= 12) return "Dernière relance";
  if (s.etape === "Relancé" && (s.relances || 1) >= 2 && daysSince(s.relance) >= 7) return "Sans réponse : la ranger en « pas maintenant » ?";
  if (s.etape === "Pas maintenant" && daysSince(s.pause) >= 90) return "À recontacter";
  return "";
}

const FILTRES = {
  todo: { label: "À faire", test: (s) => !!dueAction(s) || s.etape === "Prêt" },
  etude: { label: "À étudier", test: (s) => s.etape === "À étudier" },
  cours: { label: "En cours", test: (s) => ["Contacté", "Relancé", "Réponse", "Rendez-vous"].includes(s.etape) },
  pause: { label: "Pas maintenant", test: (s) => s.etape === "Pas maintenant" },
  tout: { label: "Toutes", test: () => true },
};

async function loadProspects() {
  try {
    const res = await fetch("data/prospects.json", { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    const d = await res.json();
    prosp = {
      familles: { ...DEFAULT_FAMILLES, ...(d.familles || {}) },
      niveaux: { ...DEFAULT_NIVEAUX, ...(d.niveaux || {}) },
      entreprises: Array.isArray(d.entreprises) ? d.entreprises.filter((e) => e && e.id && e.nom) : [],
    };
  } catch (e) { /* hors ligne : on garde la liste déjà chargée */ }
  renderProspection();
}

function renderProspection() {
  const n = contactsThisWeek();
  $("#pWeek").innerHTML = `<div class="week-h"><b>${n} / ${WEEK_GOAL}</b><span>contacts cette semaine</span></div>
    <div class="week-dots">${Array.from({ length: WEEK_GOAL }, (_, k) => `<i class="${k < n ? "on" : ""}"></i>`).join("")}</div>`;

  const due = allProspects().filter((e) => dueAction(stateOf(e.id))).length;
  const tab = $('.tab[data-v="v-prosp"]');
  if (tab) tab.dataset.badge = due ? String(due) : "";

  $("#pFiltres").innerHTML = Object.entries(FILTRES).map(([k, f]) => {
    const c = allProspects().filter((e) => f.test(stateOf(e.id))).length;
    return `<button class="chip" data-f="${k}" aria-pressed="${k === pFiltre}">${f.label}${k === "tout" ? "" : ` <span class="n">${c}</span>`}</button>`;
  }).join("");
  $$("#pFiltres .chip").forEach((c) => (c.onclick = () => { pFiltre = c.dataset.f; renderProspection(); }));

  const list = allProspects()
    .filter((e) => FILTRES[pFiltre].test(stateOf(e.id)))
    .sort((a, b) => (!!dueAction(stateOf(b.id)) - !!dueAction(stateOf(a.id)))
      || (NIVEAU_ORDRE[a.niveau] ?? 1) - (NIVEAU_ORDRE[b.niveau] ?? 1)
      || a.nom.localeCompare(b.nom, "fr"));

  const empty = {
    todo: "Rien d'urgent. Passe une entreprise de « À étudier » à « Prêt » quand ta preuve sur mesure est faite.",
    etude: "Toutes les entreprises ont été étudiées.",
    cours: "Aucun contact en cours pour l'instant.",
    pause: "Aucune entreprise mise de côté.",
    tout: "La liste des entreprises n'est pas encore chargée.",
  };
  $("#pList").innerHTML = list.length ? list.map((e) => {
    const s = stateOf(e.id);
    const due = dueAction(s);
    return `<button class="offer prosp" data-id="${esc(e.id)}">
      <span class="o-txt"><p class="o-title">${esc(e.nom)}</p>
        <span class="o-sub">${esc(prosp.familles[e.famille] || e.famille || "")}</span>
        <span class="meta"><span class="niv ${esc(e.niveau || "")}">${esc(prosp.niveaux[e.niveau] || "")}</span>
          ${due ? `<span class="applied ready">${esc(due)}</span>` : `<span class="age">${esc(s.etape)}</span>`}</span></span>
    </button>`;
  }).join("") : `<p class="empty">${empty[pFiltre]}</p>`;
  $$("#pList .prosp").forEach((b) => (b.onclick = () => openProspect(b.dataset.id)));
}

// Modèles de messages de la stratégie, complétés avec ce que l'app connaît déjà.
function templates(e, s) {
  const prenom = (s.contactNom || "").trim().split(/\s+/)[0] || "[Prénom]";
  const reel = profile.showreel || "[lien du showreel]";
  const nom = (profile.nom || "").trim() || "Robin Widmer";
  const marque = e.nom.split("(")[0].trim();
  return {
    objet: `Motion et IA pour ${marque}`,
    mail: `Bonjour ${prenom},

J'ai vu [leur actualité précise : lancement, campagne, nouveau client]. J'ai imaginé ce que ça pourrait donner en animation : [lien vers la preuve de 10 secondes].

Je suis motion designer et je produis avec l'IA générative. J'ai été cadreur en broadcast sport pendant quatre ans, puis créatif social chez Ogilvy Paris. Concrètement, je peux vous aider à [un bénéfice lié à eux : produire plus de déclinaisons, tester des idées avant tournage, animer vos contenus sociaux].

Mon showreel : ${reel}. Auriez-vous 15 minutes la semaine prochaine pour en parler, en CDI, CDD ou en freelance selon vos besoins ?

${nom}`,
    linkedin: `Bonjour ${prenom}, j'ai fait une petite animation autour de [leur projet] : [lien]. Motion designer et IA, ex-Ogilvy et broadcast sport. Ravi d'échanger si vous renforcez l'équipe.`,
  };
}

function openProspect(id) {
  const e = prospById(id);
  if (!e) return;
  const s = { ...stateOf(id) };
  const tpl = templates(e, s); // l'objet affiché ; le texte copié est recalculé au clic
  const lien = safeUrl(e.lien);
  const due = dueAction(s);

  // Bouton principal selon l'étape.
  const next = {
    "À étudier": ["Prêt", "Ma preuve est prête"],
    "Prêt": ["Contacté", "C'est envoyé"],
    "Contacté": ["Relancé", "J'ai relancé"],
    "Relancé": (s.relances || 1) < 2 ? ["Relancé", "J'ai fait la dernière relance"] : ["Pas maintenant", "Ranger en « pas maintenant »"],
    "Réponse": ["Rendez-vous", "Rendez-vous calé"],
    "Pas maintenant": ["À étudier", "Reprendre"],
  }[s.etape];

  $("#sheet").innerHTML = `<div class="grip"></div>
    <span class="age"><span class="niv ${esc(e.niveau || "")}">${esc(prosp.niveaux[e.niveau] || "")}</span> · ${esc(s.etape)}</span>
    <h3>${esc(e.nom)}</h3><span class="o-sub">${esc(prosp.familles[e.famille] || e.famille || "")}</span>
    ${due ? `<div class="why due"><p><b>${esc(due)}</b>${s.contacte ? ` · contactée le ${esc(new Date(s.contacte + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long" }))}` : ""}</p></div>` : ""}
    ${e.signal ? `<div class="sec"><h4>Signal repéré</h4><p>${esc(e.signal)}</p></div>` : ""}
    ${e.aVerifier ? `<div class="sec"><h4>À vérifier</h4><p>${esc(e.aVerifier)}</p></div>` : ""}
    ${lien ? `<a class="link" href="${esc(lien)}" target="_blank" rel="noopener">En savoir plus</a>` : ""}

    <div class="sec"><h4>La bonne personne</h4>
      <p class="hint">Gardé uniquement sur ce téléphone.</p>
      <div class="pform">
        <input id="ctNom" placeholder="Prénom Nom, rôle" value="${esc(s.contactNom || "")}" autocomplete="off">
        <input id="ctMail" type="email" inputmode="email" placeholder="E-mail" value="${esc(s.contactMail || "")}" autocomplete="off">
        <input id="ctLinkedin" type="url" inputmode="url" placeholder="Profil LinkedIn" value="${esc(s.contactLinkedin || "")}" autocomplete="off">
        <textarea id="ctNote" rows="2" placeholder="Notes : leurs clients, leur style, leur actualité">${esc(s.note || "")}</textarea>
      </div>
    </div>

    <div class="sec"><h4>Messages prêts à copier</h4>
      <div class="tpl"><b>E-mail</b><p class="hint">Objet : ${esc(tpl.objet)}</p>
        <div class="tpl-row"><button class="btn small" data-copy="mail">Copier l'e-mail</button>
        <button class="btn small apply" id="ctSend">Écrire l'e-mail</button></div></div>
      <div class="tpl"><b>LinkedIn</b><p class="hint">300 caractères maximum.</p>
        <div class="tpl-row"><button class="btn small" data-copy="linkedin">Copier le message</button>
        <button class="btn small apply" id="ctLi">Ouvrir LinkedIn</button></div></div>
      <p class="hint">Remplace les passages entre crochets avant d'envoyer.${profile.showreel ? "" : " Ajoute le lien de ton showreel dans ton profil pour qu'il soit rempli tout seul."}</p>
    </div>

    <div class="actions">
      <button class="btn" id="close">Fermer</button>
      ${next ? `<button class="btn primary" id="pNext">${esc(next[1])}</button>` : ""}
    </div>
    ${["Contacté", "Relancé"].includes(s.etape) ? '<button class="undo" id="pAnswer">Ils ont répondu</button>' : ""}
    ${s.etape !== "Pas maintenant" ? '<button class="undo" id="pPause">Pas maintenant</button>' : ""}
    ${suivi[id] ? '<button class="undo" id="pReset">Remettre à « À étudier »</button>' : ""}
    ${e.perso ? '<button class="undo" id="pDel">Supprimer cette entreprise</button>' : ""}`;

  $("#sheet").scrollTop = 0;
  $("#sheet").style.transform = "";
  $("#sheetBg").hidden = false;
  document.body.classList.add("locked");

  // Les champs du contact sont enregistrés à chaque frappe.
  const fields = { ctNom: "contactNom", ctMail: "contactMail", ctLinkedin: "contactLinkedin", ctNote: "note" };
  for (const [elId, key] of Object.entries(fields)) {
    $("#" + elId).oninput = (ev) => { suivi[id] = { ...stateOf(id), [key]: ev.target.value }; saveSuivi(); };
  }
  // Écrire : ouvre l'appli mail avec le modèle rempli (prénom et showreel lus au moment du clic).
  $("#ctSend").onclick = () => {
    const cur = stateOf(id);
    const mail = (cur.contactMail || "").trim();
    if (!isEmail(mail)) { $("#ctMail").focus(); return; }
    const t = templates(e, cur);
    location.href = `mailto:${encodeURIComponent(mail).replace("%40", "@")}?subject=${encodeURIComponent(t.objet)}&body=${encodeURIComponent(t.mail)}`;
  };
  $("#ctLi").onclick = () => {
    const url = safeUrl(stateOf(id).contactLinkedin);
    if (!url) { $("#ctLinkedin").focus(); return; }
    Object.assign(document.createElement("a"), { href: url, target: "_blank", rel: "noopener" }).click();
  };

  const move = (etape) => {
    const cur = stateOf(id);
    const t = todayISO();
    const upd = { ...cur, etape };
    if (etape === "Contacté") { upd.contacte = t; upd.relances = 0; }
    if (etape === "Relancé") { upd.relance = t; upd.relances = (cur.etape === "Relancé" ? (cur.relances || 1) : 0) + 1; }
    if (etape === "Pas maintenant") upd.pause = t;
    if (etape === "À étudier") { delete upd.contacte; delete upd.relance; delete upd.relances; delete upd.pause; }
    suivi[id] = upd;
    saveSuivi(); closeSheet(); renderProspection();
  };
  $("#close").onclick = closeSheet;
  if ($("#pNext")) $("#pNext").onclick = () => move(next[0]);
  if ($("#pAnswer")) $("#pAnswer").onclick = () => move("Réponse");
  if ($("#pPause")) $("#pPause").onclick = () => move("Pas maintenant");
  if ($("#pReset")) $("#pReset").onclick = () => move("À étudier");
  if ($("#pDel")) $("#pDel").onclick = () => {
    perso = perso.filter((x) => x.id !== id); delete suivi[id];
    savePerso(); saveSuivi(); closeSheet(); renderProspection();
  };
  $$("#sheet [data-copy]").forEach((b) => (b.onclick = async () => {
    const t = templates(e, stateOf(id));
    const txt = b.dataset.copy === "mail" ? `Objet : ${t.objet}\n\n${t.mail}` : t.linkedin;
    try { await navigator.clipboard.writeText(txt); b.textContent = "Copié"; } catch (err) { b.textContent = "Copie impossible"; }
    setTimeout(() => (b.textContent = b.dataset.copy === "mail" ? "Copier l'e-mail" : "Copier le message"), 1800);
  }));
}

// Ajouter une entreprise repérée soi-même (gardée sur le téléphone).
function openAddProspect() {
  $("#sheet").innerHTML = `<div class="grip"></div>
    <h3>Ajouter une entreprise</h3>
    <div class="pform">
      <input id="npNom" placeholder="Nom de l'entreprise" autocomplete="off">
      <select id="npFam">${Object.entries(prosp.familles).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select>
      <select id="npNiv">${Object.entries(prosp.niveaux).map(([k, v]) => `<option value="${esc(k)}" ${k === "bon" ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
      <input id="npSig" placeholder="Signal repéré (nouveau client, division IA…)" autocomplete="off">
      <input id="npLien" type="url" inputmode="url" placeholder="Site ou article (facultatif)" autocomplete="off">
    </div>
    <div class="actions"><button class="btn" id="close">Annuler</button><button class="btn primary" id="npOk">Ajouter</button></div>`;
  $("#sheet").scrollTop = 0;
  $("#sheetBg").hidden = false;
  document.body.classList.add("locked");
  $("#close").onclick = closeSheet;
  $("#npOk").onclick = () => {
    const nom = $("#npNom").value.trim();
    if (!nom) { $("#npNom").focus(); return; }
    const e = { id: "perso-" + Date.now().toString(36), nom, famille: $("#npFam").value, niveau: $("#npNiv").value,
      signal: $("#npSig").value.trim(), lien: safeUrl($("#npLien").value), perso: true };
    perso.push(e); savePerso();
    pFiltre = "etude";
    closeSheet(); renderProspection();
  };
  setTimeout(() => $("#npNom").focus(), 50);
}

function wireProspection() {
  $("#pAdd").onclick = openAddProspect;
  loadProspects();
}
wireProspection();
