#!/usr/bin/env python3
"""Robot de collecte des offres pour Veille Pro.

Il lit des sources ouvertes (Adzuna, Arbeitnow, pages carrière d'entreprises),
garde les offres qui collent au profil (motion design et IA en priorité),
les note sur 100 et met à jour data/offres.json. Aucun appel à Claude.

Utilisation :
    python3 collecte/collecte.py            # collecte et écrit data/offres.json
    python3 collecte/collecte.py --essai    # collecte sans rien écrire (affiche le résumé)

Variables d'environnement facultatives :
    ADZUNA_APP_ID, ADZUNA_APP_KEY   clé gratuite Adzuna (sans elle, Adzuna est sauté)
    GITHUB_TOKEN, GITHUB_REPOSITORY pour lire les mots-clés envoyés par l'app et créer les alertes
"""

import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
FICHIER_OFFRES = os.path.join(RACINE, "data", "offres.json")
PARIS = ZoneInfo("Europe/Paris")
MAINTENANT = datetime.now(timezone.utc)
AGENT = "VeillePro/1.0 (veille personnelle d'offres d'emploi)"


# ---------------------------------------------------------------- outils texte

def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def normal(s):
    return sans_accents(s).lower()


def contient(texte, mot):
    """Vrai si `mot` apparaît comme mot entier (sans tenir compte des accents ni de la casse)."""
    m = re.escape(normal(mot).strip())
    return re.search(r"(?<![a-z0-9])" + m + r"(?![a-z0-9])", texte) is not None


def premier(texte, mots):
    for m in mots:
        if contient(texte, m):
            return m
    return None


def nettoyer_html(s):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def date_iso(valeur):
    """Convertit une date (texte ISO, secondes ou millisecondes) en datetime UTC, ou None."""
    if valeur in (None, ""):
        return None
    try:
        if isinstance(valeur, (int, float)):
            v = valeur / 1000 if valeur > 1e11 else valeur
            return datetime.fromtimestamp(v, timezone.utc)
        t = str(valeur).strip().replace("Z", "+00:00")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
            return datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
        d = datetime.fromisoformat(t[:32])
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


# ---------------------------------------------------------------- réseau

def lire_json(url, entetes=None, essais=2):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json", **(entetes or {})})
    derniere = None
    for i in range(essais):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404, 410):
                raise
            derniere = e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            derniere = e
        time.sleep(2 * (i + 1))
    raise derniere


# ---------------------------------------------------------------- sources
# Chaque source renvoie une liste d'offres « brutes » au même format :
# {titre, entreprise, lieu, teletravail, contrat, publiee(datetime|None), lien, texte, source, ref}

def source_adzuna(reg):
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        raise RuntimeError("Pas de clé Adzuna : source facultative, non utilisée.")
    offres = []
    for ville in reg["zone"]["villes_adzuna"]:
        for page in (1, 2):
            q = urllib.parse.urlencode({
                "app_id": app_id, "app_key": app_key, "results_per_page": 50,
                "what_or": reg["adzuna_mots"], "where": ville["where"], "distance": ville["distance"],
                "max_days_old": reg["jours_max_collecte"], "sort_by": "date", "content-type": "application/json",
            })
            data = lire_json(f"https://api.adzuna.com/v1/api/jobs/fr/search/{page}?{q}")
            res = data.get("results", [])
            for o in res:
                contrat = {"permanent": "CDI", "contract": "CDD"}.get(o.get("contract_type") or "", "")
                offres.append({
                    "titre": o.get("title", ""), "entreprise": (o.get("company") or {}).get("display_name", ""),
                    "lieu": (o.get("location") or {}).get("display_name", ville["where"]), "teletravail": None,
                    "contrat": contrat, "publiee": date_iso(o.get("created")), "lien": o.get("redirect_url", ""),
                    "texte": nettoyer_html(o.get("description", "")), "source": "Adzuna", "ref": str(o.get("id", "")),
                    "zone_sure": True,
                })
            if len(res) < 50:
                break
            time.sleep(1)
    return offres


def source_arbeitnow(reg):
    offres = []
    for page in (1, 2, 3):
        data = lire_json(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
        for o in data.get("data", []):
            types = " ".join(o.get("job_types") or [])
            offres.append({
                "titre": o.get("title", ""), "entreprise": o.get("company_name", ""), "lieu": o.get("location", ""),
                "teletravail": bool(o.get("remote")), "contrat": types, "publiee": date_iso(o.get("created_at")),
                "lien": o.get("url", ""), "texte": nettoyer_html(o.get("description", "")) + " " + " ".join(o.get("tags") or []),
                "source": "Arbeitnow", "ref": o.get("slug", ""),
            })
        if not data.get("links", {}).get("next"):
            break
        time.sleep(1)
    return offres


MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
        "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}


def date_jobijoba(texte):
    """« Il y a 11 h », « Il y a 3 jours », « 21 décembre » → datetime UTC, ou None."""
    t = normal(texte).strip()
    m = re.search(r"il y a (\d+)\s*(min|h|heure|j|jour)", t)
    if m:
        n, u = int(m.group(1)), m.group(2)
        return MAINTENANT - (timedelta(minutes=n) if u == "min" else timedelta(hours=n) if u[0] == "h" else timedelta(days=n))
    if "aujourd" in t:
        return MAINTENANT
    if "hier" in t:
        return MAINTENANT - timedelta(days=1)
    m = re.search(r"(\d{1,2})\s+([a-z]+)", t)
    if m and m.group(2) in MOIS:
        d = datetime(MAINTENANT.year, MOIS[m.group(2)], int(m.group(1)), 12, tzinfo=timezone.utc)
        return d.replace(year=d.year - 1) if d > MAINTENANT + timedelta(days=1) else d
    return None


def source_jobijoba(reg):
    """Pages métier de Jobijoba (autorisées par son robots.txt, contrairement à sa recherche)."""
    offres, lues = [], 0
    for metier in reg["jobijoba_metiers"]:
        for region in reg["jobijoba_regions"]:
            url = f"https://www.jobijoba.com/fr/emploi/{urllib.parse.quote_plus(metier)}/{region}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html"})
                with urllib.request.urlopen(req, timeout=25) as r:
                    page = r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError:
                continue
            lues += 1
            for bloc in re.split(r'<div class="offer" data-id="ad_', page)[1:]:
                lien = re.search(r'href="(https://www\.jobijoba\.com/fr/annonce/[^"]+)"', bloc)
                titre = re.search(r'offer-header-title">\s*([^<]+)', bloc)
                if not (lien and titre):
                    continue
                feats = re.findall(r'icon-([a-z-]+)"></span>\s*</span>\s*<span>([^<]+)</span>', bloc)
                par_type = {}
                for icone, valeur in feats:
                    par_type.setdefault(icone, []).append(html.unescape(valeur).strip())
                marque = re.search(r'&quot;brand&quot;:&quot;(.*?)&quot;', bloc)
                entreprise = (par_type.get("apartment") or [""])[0] or (html.unescape(marque.group(1)) if marque and marque.group(1) != "none" else "")
                date = re.search(r'publication_date">\s*([^<]+)', bloc)
                desc = re.search(r'class="description">(.*?)</span>\s*</div>', bloc, re.S)
                offres.append({
                    "titre": html.unescape(titre.group(1)).strip(),
                    "entreprise": entreprise.replace("\\/", "/"),
                    "lieu": (par_type.get("map-marker") or [""])[0], "teletravail": None,
                    "contrat": " ".join(par_type.get("register", [])), "publiee": date_jobijoba(date.group(1)) if date else None,
                    "lien": lien.group(1), "texte": nettoyer_html(desc.group(1)) if desc else "",
                    "source": "Jobijoba", "ref": lien.group(1).rsplit("/", 1)[-1], "zone_sure": region != "",
                })
            time.sleep(1.5)
    if not lues:
        raise RuntimeError("Aucune page métier lisible.")
    return offres


# Pages carrière : la plupart des entreprises publient leurs offres via un outil de recrutement
# qui les met en accès libre. On essaie chaque outil jusqu'à trouver celui de l'entreprise.

def ats_lever(slug, nom):
    data = lire_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    if not isinstance(data, list):
        raise ValueError("réponse inattendue")
    return [{
        "titre": o.get("text", ""), "entreprise": nom, "lieu": (o.get("categories") or {}).get("location", ""),
        "teletravail": (o.get("workplaceType") == "remote") or None, "contrat": (o.get("categories") or {}).get("commitment", ""),
        "publiee": date_iso(o.get("createdAt")), "lien": o.get("hostedUrl", ""),
        "texte": (o.get("descriptionPlain") or "") + " " + " ".join(nettoyer_html(l.get("content", "")) for l in o.get("lists") or []),
        "ref": o.get("id", ""),
    } for o in data]


def ats_greenhouse(slug, nom):
    data = lire_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    return [{
        "titre": o.get("title", ""), "entreprise": nom, "lieu": (o.get("location") or {}).get("name", ""),
        "teletravail": None, "contrat": "", "publiee": date_iso(o.get("first_published") or o.get("updated_at")),
        "lien": o.get("absolute_url", ""), "texte": nettoyer_html(o.get("content", "")), "ref": str(o.get("id", "")),
    } for o in data.get("jobs", [])]


def ats_ashby(slug, nom):
    data = lire_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return [{
        "titre": o.get("title", ""), "entreprise": nom,
        "lieu": ", ".join([o.get("location") or ""] + [s.get("location", "") for s in o.get("secondaryLocations") or []]),
        "teletravail": bool(o.get("isRemote")) or None, "contrat": o.get("employmentType", ""),
        "publiee": date_iso(o.get("publishedAt")), "lien": o.get("jobUrl", ""),
        "texte": o.get("descriptionPlain") or nettoyer_html(o.get("descriptionHtml", "")), "ref": o.get("id", ""),
    } for o in data.get("jobs", []) if o.get("isListed", True)]


def ats_recruitee(slug, nom):
    data = lire_json(f"https://{slug}.recruitee.com/api/offers/")
    return [{
        "titre": o.get("title", ""), "entreprise": nom, "lieu": o.get("location") or o.get("city") or "",
        "teletravail": bool(o.get("remote")) or None, "contrat": o.get("employment_type_code", ""),
        "publiee": date_iso(o.get("published_at") or o.get("created_at")), "lien": o.get("careers_url", ""),
        "texte": nettoyer_html((o.get("description") or "") + " " + (o.get("requirements") or "")), "ref": str(o.get("id", "")),
    } for o in data.get("offers", [])]


def ats_smartrecruiters(slug, nom):
    data = lire_json(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100")
    if not data.get("content"):
        raise ValueError("aucune offre")
    return [{
        "titre": o.get("name", ""), "entreprise": nom,
        "lieu": ", ".join(filter(None, [(o.get("location") or {}).get("city"), (o.get("location") or {}).get("region")])),
        "teletravail": bool((o.get("location") or {}).get("remote")) or None,
        "contrat": ((o.get("typeOfEmployment") or {}).get("label") or ""), "publiee": date_iso(o.get("releasedDate")),
        "lien": f"https://jobs.smartrecruiters.com/{slug}/{o.get('id', '')}", "texte": "", "ref": str(o.get("id", "")),
    } for o in data.get("content", [])]


def ats_workable(slug, nom):
    data = lire_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}")
    return [{
        "titre": o.get("title", ""), "entreprise": nom, "lieu": ", ".join(filter(None, [o.get("city"), o.get("country")])),
        "teletravail": bool(o.get("telecommuting")) or None, "contrat": o.get("employment_type", ""),
        "publiee": date_iso(o.get("published_on") or o.get("created_at")), "lien": o.get("url", ""), "texte": "",
        "ref": o.get("shortcode", ""),
    } for o in data.get("jobs", [])]


ATS = {
    "lever": ats_lever, "greenhouse": ats_greenhouse, "ashby": ats_ashby,
    "recruitee": ats_recruitee, "smartrecruiters": ats_smartrecruiters, "workable": ats_workable,
}


def source_entreprises(reg, rapport):
    offres, trouvees, introuvables = [], [], []
    for e in reg.get("entreprises", []):
        outils = [e["ats"]] if e.get("ats") in ATS else list(ATS)
        for outil in outils:
            try:
                lot = ATS[outil](e["slug"], e["nom"])
            except Exception:
                continue
            if not lot:
                continue  # Certains outils répondent même pour une entreprise inconnue : on exige au moins une offre.
            for o in lot:
                o["source"] = "Page carrière"
                o["ref"] = f"{outil}-{e['slug']}-{o['ref']}"
            offres += lot
            trouvees.append(f"{e['nom']} ({outil})")
            break
        else:
            introuvables.append(e["nom"])
    rapport["entreprises_trouvees"] = trouvees
    rapport["entreprises_introuvables"] = introuvables
    return offres


# ---------------------------------------------------------------- tri et note

def dans_la_zone(o, reg):
    lieu = normal(o.get("lieu", "")) + " " + normal(o.get("titre", ""))
    tele = o.get("teletravail") or any(contient(lieu, m) for m in reg["zone"]["mots_teletravail"])
    if tele and ("france" in lieu or "europe" in lieu or "emea" in lieu or "anywhere" in lieu or not lieu.strip() or o.get("teletravail")):
        return "teletravail"
    if o.get("zone_sure"):
        return "zone"
    if any(contient(lieu, m) for m in reg["zone"]["mots_ok"]) or re.search(r"\b(75|78|91|92|93|94)\d{3}\b", lieu):
        return "zone"
    return None


def evaluer(o, reg, mots_profil):
    """Renvoie (note, famille, mots trouvés) ou None si l'offre est à écarter."""
    titre = normal(o["titre"])
    texte = normal(o.get("texte", "")) + " " + titre
    if premier(titre, reg["exclure_titre"]) or premier(normal(o.get("contrat", "")), ["stage", "internship", "alternance", "apprentissage", "intern"]):
        return None
    if any(contient(normal(o.get("entreprise", "")), m) for m in reg["exclure_entreprise"]):
        return None
    zone = dans_la_zone(o, reg)
    if not zone:
        return None

    mots = []
    c1 = premier(titre, reg["cercle1"])
    c2 = premier(titre, reg["cercle2"] + mots_profil)
    c3 = premier(titre, reg["cercle3"])
    if c1:
        note, base = 55, c1
    elif c2:
        note, base = 40, c2
    elif c3 and premier(texte, reg["cercle3_exige"]):
        note, base = 20, c3
    else:
        return None
    mots.append(base[:1].upper() + base[1:])

    outils = [t for t in reg["outils"] if contient(texte, t)]
    note += min(20, 4 * len(outils))
    mots += outils
    ia = premier(texte, reg["mots_ia"])
    if ia:
        note += 10
        mots.append("IA générative")
    note += 10
    mots.append("Télétravail" if zone == "teletravail" else "Ta zone")
    if o.get("source") == "Page carrière":
        note += 5
    if premier(titre, reg.get("titre_trop_senior", [])):
        note -= 10

    if c1 and (ia or premier(titre, ["ai", "ia", "génératif", "generatif"])):
        famille = "motion-ia"
    elif c1:
        famille = "motion"
    elif c2:
        famille = "brand-video"
    else:
        famille = "social"
    vus, uniques = set(), []
    for m in mots:
        if m.lower() not in vus:
            vus.add(m.lower())
            uniques.append(m)
    return min(100, note), famille, uniques


def contrat_lisible(o):
    t = normal(o.get("contrat", "") + " " + o["titre"] + " " + o.get("texte", "")[:600])
    if re.search(r"\b(freelance|independant|mission|contractor|portage)\b", t):
        return "Freelance"
    if re.search(r"\bcdd\b|temporary|fixed[- ]term", t):
        return "CDD"
    if re.search(r"\bcdi\b|permanent|full[- ]?time|temps plein", t):
        return "CDI"
    return ""


def cle_doublon(titre, entreprise):
    t = re.sub(r"\(.*?\)|\b[hf]\s*/\s*[hf]\b|\bf\s*/\s*h\b|\bh\s*/\s*f\b|[^a-z0-9 ]", " ", normal(titre))
    return re.sub(r"\s+", " ", t).strip() + "|" + re.sub(r"[^a-z0-9]", "", normal(entreprise))


def ident(o):
    base = f"{o['source']}-{o.get('ref') or o.get('lien')}"
    prefixe = re.sub(r"[^a-z]", "", normal(o["source"]))[:12] or "offre"
    return f"{prefixe}-{hashlib.sha1(base.encode()).hexdigest()[:16]}"


# ---------------------------------------------------------------- GitHub

def github(methode, chemin, donnees=None):
    jeton, depot = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (jeton and depot):
        return None
    req = urllib.request.Request(
        f"https://api.github.com/repos/{depot}/{chemin}", method=methode,
        data=json.dumps(donnees).encode() if donnees is not None else None,
        headers={"Authorization": f"Bearer {jeton}", "Accept": "application/vnd.github+json", "User-Agent": AGENT},
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        corps = r.read()
        return json.loads(corps) if corps else {}


def lire_profils_app(essai):
    """Mots-clés envoyés depuis l'app (issues « Profil veille »). Renvoie (mots, issues à fermer)."""
    try:
        issues = github("GET", "issues?state=open&per_page=50") or []
    except Exception as e:
        print("Lecture des issues impossible :", e)
        return [], []
    mots, a_fermer = [], []
    for i in issues:
        if i.get("pull_request") or not (i.get("title") or "").lower().startswith("profil veille"):
            continue
        for ligne in (i.get("body") or "").splitlines():
            ligne = ligne.strip()
            if ligne.startswith("- ") and len(ligne) < 80:
                mots.append(ligne[2:].strip())
        a_fermer.append(i["number"])
    return mots, a_fermer


PIED = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"


def fermer_profils(numeros):
    for n in numeros:
        try:
            github("POST", f"issues/{n}/comments", {"body": "Mots-clés pris en compte par le robot de collecte. Ils restent actifs aux prochains passages." + PIED})
            github("PATCH", f"issues/{n}", {"state": "closed"})
        except Exception as e:
            print(f"Issue {n} non fermée :", e)


def jours(o):
    d = date_iso(o.get("publiee") or o.get("reperee"))
    return (MAINTENANT - d).days if d else 99


def envoyer_alertes(nouvelles, reg):
    a = reg["alerte"]
    envoyees = []
    for o in sorted(nouvelles, key=lambda o: -o["match"]):
        if o["match"] < a["note_min"] or not o.get("publiee") or jours(o) > a["jours_max"]:
            continue
        if len(envoyees) >= a.get("max_par_passage", 5):
            break
        corps = "\n".join([
            f"{a['mention']} nouvelle offre à saisir",
            "",
            f"**{o['titre']}** · {o['entreprise']}",
            f"- Contrat : {o.get('contrat') or 'non précisé'}",
            f"- Lieu : {o['lieu']}" + (" (télétravail)" if o.get("teletravail") else ""),
            f"- Publiée le : {o.get('publiee') or 'date inconnue'} · repérée par le robot",
            f"- Note : {o['match']} % · {', '.join(o['motsTrouves'])}",
            f"- Source : {o['source']}",
            "",
            o["lien"],
        ]) + PIED
        try:
            if github("POST", "issues", {"title": f"🔴 {o['match']} % · {o['titre']} · {o['entreprise']}"[:250], "body": corps}) is not None:
                envoyees.append(o["titre"])
        except Exception as e:
            print("Alerte non envoyée :", e)
    # Fermer les alertes de plus de 7 jours.
    try:
        for i in github("GET", "issues?state=open&per_page=100") or []:
            if (i.get("title") or "").startswith("🔴") and (MAINTENANT - date_iso(i["created_at"])).days > 7:
                github("PATCH", f"issues/{i['number']}", {"state": "closed"})
    except Exception as e:
        print("Nettoyage des alertes impossible :", e)
    return envoyees


# ---------------------------------------------------------------- programme

def main():
    essai = "--essai" in sys.argv
    reg = json.load(open(os.path.join(ICI, "reglages.json"), encoding="utf-8"))
    try:
        actuel = json.load(open(FICHIER_OFFRES, encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        actuel = {"offres": []}

    mots_issues, issues_profil = lire_profils_app(essai)
    mots_profil = list(dict.fromkeys((actuel.get("motsClesProfil") or []) + mots_issues))

    rapport, sources, brutes = {}, [], []
    for nom, fonction in [
        ("Pages carrière", lambda r: source_entreprises(r, rapport)),
        ("Adzuna", source_adzuna),
        ("Jobijoba", source_jobijoba),
        ("Arbeitnow", source_arbeitnow),
    ]:
        try:
            lot = fonction(reg)
            for o in lot:
                o.setdefault("source", nom)
            brutes += lot
            sources.append({"nom": nom, "statut": "ok", "lues": len(lot)})
        except Exception as e:
            raison = str(e) if isinstance(e, RuntimeError) else f"Erreur de lecture ({type(e).__name__})."
            sources.append({"nom": nom, "statut": "bloque", "raison": raison})
            print(f"{nom} :", e)

    limite = MAINTENANT - timedelta(days=reg["jours_max_collecte"])
    existantes = {o["id"]: o for o in actuel.get("offres", []) if not o["id"].startswith("exemple-")}
    doublons = {cle_doublon(o.get("titre", ""), o.get("entreprise", "")) for o in existantes.values()}
    heure = MAINTENANT.astimezone(PARIS).isoformat(timespec="minutes")
    nouvelles, par_source = [], {}
    for o in sorted(brutes, key=lambda x: (x["source"] != "Page carrière", -(x["publiee"] or MAINTENANT).timestamp())):
        if not o.get("titre") or not o.get("lien", "").startswith("http"):
            continue
        if o["publiee"] and o["publiee"] < limite:
            continue
        r = evaluer(o, reg, mots_profil)
        if not r:
            continue
        i, cle = ident(o), cle_doublon(o["titre"], o["entreprise"])
        if i in existantes or cle in doublons:
            continue
        doublons.add(cle)
        note, famille, mots = r
        fiche = {
            "id": i, "titre": o["titre"].strip(), "entreprise": o["entreprise"].strip() or "Entreprise non précisée",
            "contrat": contrat_lisible(o), "lieu": (o.get("lieu") or "").strip() or ("Télétravail" if o.get("teletravail") else ""),
            "teletravail": bool(o.get("teletravail")) or "Télétravail" in mots, "match": note, "lien": o["lien"],
            "source": o["source"], "reperee": heure, "famille": famille, "motsTrouves": mots,
        }
        if o["publiee"]:
            fiche["publiee"] = o["publiee"].astimezone(PARIS).date().isoformat()
        nouvelles.append(fiche)
        nom_source = "Pages carrière" if o["source"] == "Page carrière" else o["source"]
        par_source[nom_source] = par_source.get(nom_source, 0) + 1

    for s in sources:
        s["offres"] = par_source.get(s["nom"], 0)
        if s["nom"] == "Pages carrière" and s["statut"] == "ok":
            s["entreprises"] = rapport.get("entreprises_trouvees", [])
    if rapport.get("entreprises_introuvables"):
        sources.append({"nom": "Pages carrière non trouvées", "statut": "bloque",
                        "raison": "Aucune offre lisible pour le moment : " + ", ".join(rapport["entreprises_introuvables"])})

    garder = MAINTENANT - timedelta(days=reg["garder_jours"])
    offres = [o for o in existantes.values() if (date_iso(o.get("publiee") or o.get("reperee")) or MAINTENANT) >= garder]
    offres = sorted(offres + nouvelles, key=lambda o: (-o.get("match", 0)))

    compte = {}
    intitules = {normal(m) for m in reg["cercle1"] + reg["cercle2"] + reg["cercle3"] + mots_profil}
    for o in offres:
        for m in o.get("motsTrouves") or o.get("attendus") or []:
            if m not in ("Ta zone", "Télétravail") and normal(m) not in intitules:
                compte[m] = compte.get(m, 0) + 1
    tendances = [{"nom": k, "pct": round(100 * v / max(1, len(offres)))}
                 for k, v in sorted(compte.items(), key=lambda kv: -kv[1])[:6]]

    top = next((o for o in sorted(nouvelles, key=lambda o: -o["match"])), None)
    conseil = (f"Nouvelle offre à saisir : « {top['titre']} » chez {top['entreprise']} ({top['match']} %). Postule aujourd'hui, tant qu'elle est fraîche."
               if top else actuel.get("conseil") or "Rien de neuf pour l'instant : profite-en pour avancer une candidature spontanée.")

    resultat = dict(actuel)
    resultat.update({
        "miseAJour": MAINTENANT.astimezone(PARIS).date().isoformat(), "exemple": False, "offres": offres,
        "tendances": tendances or actuel.get("tendances", []), "conseil": conseil, "derniereVeille": heure,
        "sources": sources, "motsClesProfil": mots_profil,
    })

    print(f"Lues : {len(brutes)} · nouvelles retenues : {len(nouvelles)} · total dans l'app : {len(offres)}")
    for s in sources:
        print(" -", s["nom"], s["statut"], s.get("lues", ""), s.get("offres", ""), s.get("raison", ""))
    for o in nouvelles[:15]:
        print(f"   {o['match']:3d} % {o['titre']} · {o['entreprise']} · {o['lieu']} · {o.get('publiee', '?')} · {o['source']}")
    if essai:
        print("Entreprises trouvées :", ", ".join(rapport.get("entreprises_trouvees", [])))
        print("Offres au titre proche du profil, avant les filtres de zone et de date :")
        vus = 0
        for o in brutes:
            t = normal(o.get("titre", ""))
            if premier(t, reg["cercle1"] + reg["cercle2"]) and vus < 40:
                vus += 1
                d = o["publiee"].date().isoformat() if o.get("publiee") else "?"
                print(f"   {o['titre']} · {o['entreprise']} · {o.get('lieu')} · {d} · zone={dans_la_zone(o, reg)} · {o['source']}")
        print("Mode essai : rien n'est écrit.")
        return

    with open(FICHIER_OFFRES, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)
        f.write("\n")
    alertes = envoyer_alertes(nouvelles, reg)
    fermer_profils(issues_profil)
    print(f"Alertes envoyées : {len(alertes)}")


if __name__ == "__main__":
    main()
