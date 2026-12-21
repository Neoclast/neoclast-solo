#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "google-api-python-client>=2.100", "pysocks>=1.7", "google-auth-oauthlib>=1.2"]
# ///
"""`solo veille` — la veille des deux boîtes, un digest par projet (spec migration/05-veille.md, Q1-Q5 = A).

  ① solo veille                     script, sans LLM : fils de veille des deux boîtes depuis le dernier digest
                                    (7 jours la première fois), dédoublonnés par les ids des digests, classés
                                    expéditeur → thème → projet, alertes récurrentes repérées (alertes.yml),
                                    plafond 40 ; écrit journal/veille/passe-<jour>.json (texte extrait)
  ② kiosque                         lit la passe, écrit journal/veille/lignes-<jour>.yml (`--aide-lignes`)
  ②bis solo veille --lignes f       rend 90-veille/digests/<jour>.md : une section par projet d'etat.json
                                    (« rien cette semaine » si vide), 🚨 en tête, liste figée de la corbeille perso
  ③ l'utilisateur répond une fois   une issue par 🚨 · expéditeurs inconnus classés ou laissés · corbeille oui/non
  ④ solo veille --issues f          la CLI écrit : action (etat.json) ou rattachement ou bruit pour chaque 🚨,
                                    expéditeurs dans veille.yml, corbeille de la seule liste figée (`--aide-issues`)
  ⑤ solo done veille                refuse tant qu'un projet manque, qu'une 🚨, un inconnu ou la corbeille restent
                                    sans réponse

Lecture seule des boîtes, sauf la corbeille de ④ (messages.trash, récupérable 30 jours, journal d'annulation).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
import unicodedata
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

VEILLE = Path("config/veille.yml")
ALERTES = Path("config/alertes.yml")
DIGESTS = Path("90-veille/digests")
JOURNAL = Path("journal/veille")
CORBEILLE = Path("journal/courrier/veille-corbeille.jsonl")
QUOTIDIEN = "quotidien"
URL = re.compile(r"https?://\S+")
ANCIEN_PIED = re.compile(r"<!-- ids lus : (.*?)-->", re.S)
ISSUES = ("action", "suivie", "bruit")
AIDE_LIGNES = """Fichier YAML écrit par kiosque (une entrée par fil de la passe, aucune oubliée) :

fils:
  - id: 19a3c…                      # id du message, tel que dans la passe
    lignes:                          # 0 à 3 lignes ; aucune = rien d'utile pour l'utilisateur
      - "🆕 Resend — free tier élargi, API metrics"
      - "📅 Meetup no-code — 12/11, Paris · inscription jusqu'au 10/11"
    alerte: "ce que ça change pour l'utilisateur"  # OBLIGATOIRE pour un fil marqué alerte dans la passe ;
                                            # ailleurs, signale une alerte cachée dans une newsletter (→ 🚨)
    projet: mon-projet               # facultatif : projet proposé (affiché, écrit seulement sur GO de l'utilisateur)
    theme: musique                   # facultatif : thème proposé pour un expéditeur inconnu
desabonnement: ["news@exemple.com"]  # facultatif : vues plus de 3 fois sans une ligne utile
"""
AIDE_ISSUES = """Fichier YAML : la réponse unique de l'utilisateur.

alertes:                             # une issue par 🚨 du digest (clé affichée dans le digest)
  - cle: supabase-action-required-security-vulnerabilities-detected-in-your-projects
    issue: action                    # crée une action dans etat.json, reliée au projet
    projet: mon-projet
    date: 2026-11-04                 # revue
  - cle: …
    issue: suivie                    # déjà une action ouverte
    action: ACT-…
  - cle: …
    issue: bruit                     # plus jamais 🚨 en veille (config/veille.yml § alertes_bruit)
    raison: "…"
expediteurs:                         # un choix par expéditeur inconnu du digest
  - de: "*@substack.com"
    theme: business                  # écrit dans config/veille.yml, statut mesure
    projet: quotidien                # facultatif
  - de: x@exemple.com
    laisser: true                    # reste « à classer »
corbeille: oui                       # oui = la liste figée du digest va à la corbeille perso ; non = rien
garder: [19a3c…]                     # facultatif, avec « oui » : ids de la liste figée que l'utilisateur garde (règle du 13/10)
"""


class Refus(Exception):
    pass


# ─────────────────────────────── outils ───────────────────────────────

def slug(texte: str) -> str:
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\d+", "", t)
    return re.sub(r"[^a-z]+", "-", t).strip("-")[:80]


def adresse(de: str) -> str:
    m = re.search(r"<([^>]+)>", de or "")
    return (m.group(1) if m else (de or "")).strip().lower()


def couvre(motifs, adr: str) -> bool:
    if not isinstance(motifs, list):
        return False
    return any(isinstance(x, str) and "@" in x and fnmatch.fnmatch(adr, x.lower()) for x in motifs)


def entetes(m: dict) -> dict:
    return {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}


def corps(m: dict) -> str:
    import base64
    import html as h

    def parts(p):
        if p.get("parts"):
            for q in p["parts"]:
                yield from parts(q)
        else:
            yield p
    textes = {}
    for p in parts(m.get("payload", {})):
        if p.get("body", {}).get("data") and p.get("mimeType") in ("text/plain", "text/html"):
            textes.setdefault(p["mimeType"], base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace"))
    t = textes.get("text/plain")
    if not t and textes.get("text/html"):
        x = re.sub(r"(?s)<(style|script)\b.*?</\1>", " ", textes["text/html"])
        t = h.unescape(re.sub(r"<[^>]+>", " ", x))
    return re.sub(r"\s+", " ", URL.sub("[lien]", t or "")).strip()


def jour(m: dict) -> date:
    return datetime.fromtimestamp(int(m.get("internalDate", 0)) / 1000, tz=timezone.utc).astimezone().date()


def lire_cfg(racine: Path) -> tuple[dict, dict]:
    return (yaml.safe_load((racine / VEILLE).read_text(encoding="utf-8")),
            yaml.safe_load((racine / ALERTES).read_text(encoding="utf-8")))


def projets(racine: Path) -> list[str]:
    """Les projets d'etat.json, « quotidien » en dernier (il reçoit ce qui n'a pas de projet)."""
    ids = [p["id"] for p in tracking.read_json(racine / tracking.STATE)["projects"]]
    return [i for i in ids if i != QUOTIDIEN] + ([QUOTIDIEN] if QUOTIDIEN in ids else [])


# ─────────────────────────────── digests existants ───────────────────────────────

def digests(racine: Path) -> list[tuple[Path, dict | None, set[str]]]:
    out = []
    for p in sorted((racine / DIGESTS).glob("????-??-??.md")):
        texte = p.read_text(encoding="utf-8")
        if texte.startswith("---\n"):
            fm = fiches.lire(p)[0]
            lus = fm.get("lus") or {}
            out.append((p, fm, set(lus.get("pro") or []) | set(lus.get("perso") or [])))
        else:                                                    # format d'avant la migration (14/09) : pied HTML
            ids = set()
            for bloc in ANCIEN_PIED.findall(texte):
                ids |= set(re.findall(r"\b[0-9a-f]{16}\b", bloc))
            out.append((p, None, ids))
    return out


def debut_fenetre(racine: Path, aujourd: date, cfg: dict) -> date:
    """Depuis la fin du dernier digest (ou sa reprise, si le plafond a laissé des fils) ; sinon N jours (Q3 A)."""
    premiere = aujourd - timedelta(days=int(cfg["collecte"]["premiere_fenetre_jours"]))
    for _, fm, _ in reversed(digests(racine)):
        if fm and fm.get("type") == "veille" and str(fm.get("date")) < aujourd.isoformat():
            f = fm.get("reprise") or (fm.get("fenetre") or {}).get("fin")
            return date.fromisoformat(str(f)) if f else premiere
    return premiere


# ─────────────────────────────── classement ───────────────────────────────

def outil_alerte(adr: str, objet: str, alertes: dict, cfg: dict) -> dict | None:
    """Une alerte de veille : un outil d'alertes.yml (thème infra, critique ou incident), hors projets exclus
    (Qonto, comptes Google, codes : la ligne 🔐 du matin) — Q2 A."""
    exclus = set(cfg["alertes"]["exclure_projets"])
    for o in alertes.get("outils") or []:
        if o.get("theme") != "infra" or o.get("niveau") not in ("critique", "incident"):
            continue
        if isinstance(o.get("projets"), list) and set(o["projets"]) <= exclus:
            continue
        if not couvre(o.get("de"), adr):
            continue
        if o.get("objet") and not re.search(o["objet"], objet or ""):
            continue
        return o
    return None


def classer(adr: str, objet: str, source: dict, cfg: dict, alertes: dict) -> dict:
    exp = next((e for e in cfg.get("expediteurs") or [] if e.get("statut") == "mesure"
                and isinstance(e.get("de"), str) and fnmatch.fnmatch(adr, e["de"].lower())), None)
    outil = next((o for o in alertes.get("outils") or [] if couvre(o.get("de"), adr)), None)
    theme = (exp or {}).get("theme") or (outil or {}).get("theme")
    if not theme:
        t = [x for x in source.get("themes") or [] if x != "selon_expediteur"]
        theme = t[0] if len(t) == 1 else "a_classer"
    projet = (exp or {}).get("projet")
    if not projet and outil and isinstance(outil.get("projets"), list) and len(outil["projets"]) == 1:
        projet = outil["projets"][0]
    return {"theme": theme, "projet": projet or QUOTIDIEN, "connu": bool(exp or outil)}


def sources(cfg: dict) -> dict[str, list[dict]]:
    """Où lire, boîte par boîte. Pro : la veille entière ; sécurité = alertes seules ; réseau = expéditeurs connus."""
    pro = cfg["boites"]["pro"]["libelles"]
    return {"pro": [{"libelle": pro["veille"], "nom": "veille", "filtre": None},
                    {"libelle": pro["securite"], "nom": "securite", "filtre": "alerte"},
                    {"libelle": pro["reseau"], "nom": "reseau", "filtre": "connu"}],
            "perso": [{"libelle": l["libelle"], "nom": l["nom"], "themes": l.get("themes") or [], "filtre": None}
                      for l in cfg["boites"]["perso"]["libelles"]]}


def collecter(mails: dict, cfg: dict, alertes: dict, racine: Path, aujourd: date, compter) -> dict:
    """`mails` = {boite: [{"source": nom, "message": messages.get(full)}]} ; `compter(outil, motif)` = occurrences
    de cette alerte dans la boîte sur `recurrence_jours` (Q2 A : rappelée en veille seulement si elle revient)."""
    debut = debut_fenetre(racine, aujourd, cfg)
    deja = set().union(*[ids for _, _, ids in digests(racine)]) if digests(racine) else set()
    bruit = {b.get("cle") for b in cfg.get("alertes_bruit") or []}
    srcs = {(b, s["nom"]): s for b, l in sources(cfg).items() for s in l}
    vus, candidats, alertes_vues, deja_lus, ecartes = set(), [], {}, 0, 0
    for boite, liste in mails.items():
        for x in liste:
            m, src = x["message"], srcs.get((boite, x["source"]), {})
            mid = m["id"]
            if mid in vus:
                continue
            vus.add(mid)
            if jour(m) < debut:
                continue
            if mid in deja:
                deja_lus += 1
                continue
            h = entetes(m)
            adr, objet = adresse(h.get("from", "")), h.get("subject", "")
            c = classer(adr, objet, src, cfg, alertes)
            o = outil_alerte(adr, objet, alertes, cfg)
            if (src.get("filtre") == "alerte" and not o) or (src.get("filtre") == "connu" and not c["connu"]):
                ecartes += 1
                continue
            cand = {"id": mid, "boite": boite, "source": x["source"], "de": adr, "objet": objet,
                    "date": jour(m).isoformat(), **c, "texte": corps(m)[:int(cfg["collecte"]["texte_max"])]}
            if o:
                cle = f"{slug(o['outil'])}-{slug(objet)}"[:100]
                if cle in bruit:
                    cand["alerte_bruit"] = cle
                else:
                    if cle not in alertes_vues:
                        n = compter(o, objet)
                        alertes_vues[cle] = {"cle": cle, "outil": o["outil"], "objet": objet, "n": n,
                                             "projet": cand["projet"] if isinstance(o.get("projets"), list) else None,
                                             "ids": []}
                    alertes_vues[cle]["ids"].append(mid)
                    if alertes_vues[cle]["n"] >= int(cfg["alertes"]["seuil"]):
                        cand["alerte"] = cle
            candidats.append(cand)
    candidats.sort(key=lambda c: (c["date"], c["id"]))
    plafond = int(cfg["collecte"]["plafond"])
    prioritaires = [c for c in candidats if c.get("alerte")]
    autres = [c for c in candidats if not c.get("alerte")]
    pris = prioritaires + autres[:max(0, plafond - len(prioritaires))]
    reportes = [c for c in autres if c not in pris]
    pris.sort(key=lambda c: (c["date"], c["id"]))
    recurrentes = {k: v for k, v in alertes_vues.items() if v["n"] >= int(cfg["alertes"]["seuil"])}
    return {"date": aujourd.isoformat(), "fenetre": {"debut": debut.isoformat(), "fin": aujourd.isoformat()},
            "candidats": pris, "deja_lus": deja_lus, "ecartes": ecartes,
            "reportes": len(reportes), "reprise": reportes[0]["date"] if reportes else None,
            "alertes": list(recurrentes.values()),
            "alertes_isolees": [k for k in alertes_vues if k not in recurrentes],
            "inconnus": sorted({c["de"] for c in pris if not c["connu"]})}


# ─────────────────────────────── Gmail (lecture ; corbeille sur GO) ───────────────────────────────

class Boite:
    def __init__(self, adresse_: str):
        import jobs
        self._u = jobs.Gmail(adresse_)._u

    def messages(self, libelle: str, depuis: date) -> list[dict]:
        ids, page = [], None
        while True:
            r = self._u.messages().list(userId="me", labelIds=[libelle], q=f"after:{depuis:%Y/%m/%d}",
                                        pageToken=page, maxResults=100).execute(num_retries=instance.REPRISES)
            ids += [x["id"] for x in r.get("messages", [])]
            page = r.get("nextPageToken")
            if not page:
                break
        return [self._u.messages().get(userId="me", id=i, format="full").execute(num_retries=instance.REPRISES) for i in ids]

    def compter(self, outil: dict, objet: str, jours: int) -> int:
        de = [x for x in outil.get("de") or [] if isinstance(x, str) and "@" in x]
        if not de:
            return 1
        q = "(" + " OR ".join(f"from:{x.replace('*', '')}" for x in de) + f") newer_than:{jours}d"
        r = self._u.messages().list(userId="me", q=q, maxResults=100).execute(num_retries=instance.REPRISES)
        n = 0
        for x in r.get("messages", []):
            h = entetes(self._u.messages().get(userId="me", id=x["id"], format="metadata",
                                               metadataHeaders=["Subject"]).execute(num_retries=instance.REPRISES))
            n += slug(h.get("subject", "")) == slug(objet)
        return max(n, 1)

    def corbeille(self, mid: str) -> None:
        self._u.messages().trash(userId="me", id=mid).execute(num_retries=instance.REPRISES)


def lire_boites(cfg: dict, racine: Path, aujourd: date) -> tuple[dict, object]:
    debut = debut_fenetre(racine, aujourd, cfg)
    adr = {b: cfg["boites"][b]["adresse"] for b in ("pro", "perso")}
    boites = {b: Boite(a) for b, a in adr.items()}
    mails = {b: [{"source": s["nom"], "message": m} for s in l for m in boites[b].messages(s["libelle"], debut)]
             for b, l in sources(cfg).items()}
    jours = int(cfg["alertes"]["recurrence_jours"])
    return mails, lambda o, objet: boites["pro"].compter(o, objet, jours)


# ─────────────────────────────── ②bis le digest ───────────────────────────────

def chemin_passe(racine: Path, aujourd: date) -> Path:
    return racine / JOURNAL / f"passe-{aujourd.isoformat()}.json"


def chemin_digest(racine: Path, aujourd: date) -> Path:
    return racine / DIGESTS / f"{aujourd.isoformat()}.md"


def preparer_digest(racine: Path, passe: dict, lignes: dict, cfg: dict) -> tuple[dict, str]:
    cands = {c["id"]: c for c in passe["candidats"]}
    fils = {}
    for f in lignes.get("fils") or []:
        i = str(f.get("id") or "")
        if i not in cands:
            raise Refus(f"fil {i or '?'} : absent de la passe")
        if i in fils:
            raise Refus(f"fil {i} : deux entrées")
        l = f.get("lignes") or []
        if not isinstance(l, list) or len(l) > 3 or any(not isinstance(x, str) or not x.strip() for x in l):
            raise Refus(f"fil {i} : `lignes` = 0 à 3 textes")
        if cands[i].get("alerte") and not str(f.get("alerte") or "").strip():
            raise Refus(f"fil {i} : alerte récurrente sans « ce que ça change » (`alerte:`)")
        fils[i] = f
    manquants = [i for i in cands if i not in fils]
    if manquants:
        raise Refus(f"{len(manquants)} fil(s) de la passe sans entrée : " + ", ".join(manquants[:5]))
    themes = {t["id"]: t["titre"] for t in cfg["themes"]}
    alertes = []
    for a in passe["alertes"]:
        change = next(str(fils[i]["alerte"]).strip() for i in a["ids"] if i in fils and fils[i].get("alerte"))
        alertes.append({**{k: a[k] for k in ("cle", "outil", "objet", "n", "projet")}, "change": change,
                        "ids": a["ids"]})
    for i, f in fils.items():                                   # alerte cachée dans une newsletter (kiosque)
        if str(f.get("alerte") or "").strip() and not cands[i].get("alerte"):
            c = cands[i]
            alertes.append({"cle": f"fil-{i}", "outil": c["de"], "objet": c["objet"], "n": 1,
                            "projet": c["projet"] if c["projet"] != QUOTIDIEN else None,
                            "change": str(f["alerte"]).strip(), "ids": [i]})
    ordre = projets(racine)
    sections = {p: [] for p in ordre}
    for i, c in cands.items():
        f = fils[i]
        if c.get("alerte") or not f.get("lignes"):
            continue
        p = c["projet"] if c["projet"] in sections else QUOTIDIEN
        prop = f.get("projet") if f.get("projet") and f.get("projet") != c["projet"] else None
        for l in f["lignes"]:
            sections[p].append((c["theme"], f"- {l.strip()} ({date.fromisoformat(c['date']):%d/%m}, {c['boite']}, "
                                              f"{c['de']})" + (f" → projet proposé : {prop}" if prop else "")))
    inconnus = [{"de": d, "theme_propose": next((fils[c["id"]].get("theme") for c in passe["candidats"]
                                                 if c["de"] == d and fils[c["id"]].get("theme")), None)}
                for d in passe["inconnus"]]
    perso = [i for i, c in cands.items() if c["boite"] == "perso" and not c.get("alerte")]
    fm = {"type": "veille", "statut": "a_lire",
          "resume": f"Veille du {passe['date']} : {len(cands)} fils, {len(alertes)} alerte(s), une section par projet",
          "cree": passe["date"], "maj": passe["date"],
          "periode": f"{passe['fenetre']['debut']} → {passe['fenetre']['fin']}",
          "themes": sorted({c["theme"] for c in cands.values()}),
          "date": passe["date"], "fenetre": passe["fenetre"],
          "lus": {"pro": [i for i, c in cands.items() if c["boite"] == "pro"],
                  "perso": [i for i, c in cands.items() if c["boite"] == "perso"]},
          "reportes": passe["reportes"], "reprise": passe["reprise"], "projets": ordre,
          "alertes": alertes, "inconnus": inconnus, "corbeille_perso": perso,
          "desabonnement": list(lignes.get("desabonnement") or [])}
    j = date.fromisoformat(passe["date"])
    l = [f"# 📰 Veille du {j:%d/%m/%Y} — fenêtre du {date.fromisoformat(passe['fenetre']['debut']):%d/%m} "
         f"au {j:%d/%m} · pro {len(fm['lus']['pro'])} · perso {len(fm['lus']['perso'])}"
         + (f" · plafond atteint : {passe['reportes']} reporté(s), reprise au {passe['reprise']}" if passe["reportes"] else ""),
         ""]
    if alertes:
        l += ["## 🚨 Alertes", ""]
        for a in alertes:
            l.append(f"- 🚨 **{a['outil']}** — « {a['objet']} » · vue {a['n']} fois · projet : {a['projet'] or 'à trancher'}"
                     f" → {a['change']}  `{a['cle']}`")
        l.append("")
    for p in ordre:
        l += [f"## {p}", ""]
        if not sections[p]:
            l += ["rien cette semaine", ""]
            continue
        for t in themes:
            lignes_t = [x for th, x in sections[p] if th == t]
            if lignes_t:
                l += [f"### {themes[t]}", *lignes_t, ""]
    if inconnus:
        l += ["## ➕ Expéditeurs inconnus", ""]
        l += [f"- {x['de']} → thème proposé : {x['theme_propose'] or 'aucun'}" for x in inconnus] + [""]
    if fm["desabonnement"]:
        l += [f"## ✂️ Désabonnement proposé ({instance.prenom()} décide, rien n'est cliqué)", ""]
        l += [f"- {x}" for x in fm["desabonnement"]] + [""]
    l += [f"_Corbeille perso proposée : {len(perso)} fil(s) (liste figée dans l'en-tête, sur ton « oui » seulement)._", ""]
    return fm, "\n".join(l)


def ecrire_digest(racine: Path, aujourd: date, lignes: dict) -> Path:
    p = chemin_passe(racine, aujourd)
    if not p.is_file():
        raise Refus(f"{p.relative_to(racine)} absente : `{instance.commande()} veille` d'abord")
    d = chemin_digest(racine, aujourd)
    if d.is_file() and (fiches.lire(d)[0].get("issues") is not None):
        raise Refus(f"{d.relative_to(racine)} a déjà ses issues : rien n'est réécrit")
    cfg, _ = lire_cfg(racine)
    fm, corps_ = preparer_digest(racine, json.loads(p.read_text(encoding="utf-8")), lignes, cfg)
    d.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(d, "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + "---\n" + corps_)
    return d


# ─────────────────────────────── ④ les issues ───────────────────────────────

def _date_future(e: dict, aujourd: date) -> str:
    d = str(e.get("date") or "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or date.fromisoformat(d) <= aujourd:
        raise Refus(f"{e.get('cle')} : `date` de revue postérieure à aujourd'hui attendue (reçu {d or 'rien'})")
    return d


def nouvelle_action(a: dict, projet: str, revue: str, digest: str, depot: str | None, aujourd: date,
                    politique: str = "prepare_only") -> dict:
    return {"id": f"ACT-VEILLE-{slug(a['outil']).upper().replace('-', '')[:20]}-{aujourd:%Y%m%d}",
            "project_id": projet, "domain": "infra", "status": "prete", "owner": instance.prenom().lower(),
            "title": f"{a['outil']} : alerte récurrente à traiter dans le dépôt",
            "description": f"« {a['objet']} », vue {a['n']} fois. Ce que ça change : {a['change']}",
            "next_step": f"Traiter dans le dépôt {depot or 'du produit'} ; {instance.assistant()} pointe, le dépôt fait foi.",
            "stakeholders": instance.prenom(), "why": "alerte de veille récurrente (/digest)",
            "source": digest, "local_refs": [], "opened_on": f"{aujourd:%d/%m/%Y}",
            "review": {"date": revue, "trigger": None, "confidence": "veille"},
            "due": {"text": "dès que possible : alerte qui revient", "confidence": "veille"},
            "priority": 1, "execution_policy": politique,              # celle de l'état (tracking la contrôle)
            "dependencies": [], "evidence": [], "related_projects": []}


def ajouter_expediteurs(texte: str, entrees: list[dict], aujourd: date) -> str:
    """Insère avant le bloc « présumés » de veille.yml, sans aller-retour YAML (commentaires gardés)."""
    if not entrees:
        return texte
    lignes = texte.split("\n")
    i = next((k for k, l in enumerate(lignes) if l.startswith("  # ── présumés")), None)
    if i is None:
        raise Refus(f"{VEILLE} : repère « # ── présumés » introuvable")
    nouvelles = []
    for e in entrees:
        champs = {"de": e["de"], "theme": e["theme"], "boite": e["boite"], "statut": "mesure", "le": aujourd.isoformat()}
        if e.get("projet"):
            champs["projet"] = e["projet"]
        nouvelles.append("  - " + yaml.safe_dump(champs, allow_unicode=True, default_flow_style=True, width=1000).strip())
    return "\n".join(lignes[:i] + nouvelles + lignes[i:])


def ajouter_bruit(texte: str, bruits: list[dict]) -> str:
    if not bruits:
        return texte
    if not re.search(r"(?m)^alertes_bruit:", texte):
        raise Refus(f"{VEILLE} : clé `alertes_bruit:` introuvable")
    texte = re.sub(r"(?m)^alertes_bruit: \[\]\s*$", "alertes_bruit:", texte)
    return texte.rstrip("\n") + "\n" + "\n".join(
        "  - " + yaml.safe_dump(b, allow_unicode=True, default_flow_style=True, width=1000).strip() for b in bruits) + "\n"


def preparer_issues(racine: Path, fm: dict, donnees: dict, aujourd: date) -> tuple[dict, dict, str, list[str]]:
    """Tout contrôler avant d'écrire : (issues pour le digest, état candidat, veille.yml candidat, ids à jeter)."""
    etat = tracking.read_json(racine / tracking.STATE)
    candidat = deepcopy(etat)
    actions = {a["id"]: a for a in candidat["actions"]}
    depots = {p["id"]: p.get("repository") for p in etat["projects"]}
    digest = str(chemin_digest(racine, aujourd).relative_to(racine))
    alertes = {a["cle"]: a for a in fm.get("alertes") or []}
    ecrites, vues, bruits = [], set(), []
    for e in donnees.get("alertes") or []:
        cle, i = str(e.get("cle") or ""), e.get("issue")
        if cle not in alertes:
            raise Refus(f"{cle or '?'} : pas une alerte de ce digest")
        if cle in vues:
            raise Refus(f"{cle} : deux issues")
        if i not in ISSUES:
            raise Refus(f"{cle} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
        vues.add(cle)
        ligne = {"cle": cle, "issue": i}
        if i == "action":
            projet = str(e.get("projet") or alertes[cle].get("projet") or "")
            if projet not in depots:
                raise Refus(f"{cle} : `projet` = un projet d'etat.json ({', '.join(depots)})")
            a = nouvelle_action(alertes[cle], projet, _date_future(e, aujourd), digest, depots[projet], aujourd,
                                etat.get("execution_policy", "prepare_only"))
            if a["id"] in actions:
                raise Refus(f"{cle} : {a['id']} existe déjà")
            candidat["actions"].append(a)
            actions[a["id"]] = a
            ligne.update(projet=projet, action=a["id"])
        elif i == "suivie":
            ident = str(e.get("action") or "")
            if ident not in actions or actions[ident]["status"] in tracking.TERMINAL:
                raise Refus(f"{cle} : suivie exige `action:` = une action ouverte d'etat.json")
            ligne["action"] = ident
        else:
            raison = str(e.get("raison") or "").strip()
            if not raison:
                raise Refus(f"{cle} : bruit sans `raison`")
            ligne["raison"] = raison
            bruits.append({"cle": cle, "le": aujourd.isoformat(), "raison": raison})
        ecrites.append(ligne)
    manquantes = [k for k in alertes if k not in vues]
    if manquantes:
        raise Refus("🚨 sans issue : " + ", ".join(manquantes))
    inconnus = {x["de"] for x in fm.get("inconnus") or []}
    boite_de = {}
    p = chemin_passe(racine, aujourd)
    if p.is_file():
        boite_de = {c["de"]: c["boite"] for c in json.loads(p.read_text(encoding="utf-8"))["candidats"]}
    cfg, _ = lire_cfg(racine)
    themes = {t["id"] for t in cfg["themes"]}
    exp, classes, couverts = [], [], set()
    for e in donnees.get("expediteurs") or []:
        de = str(e.get("de") or "").strip().lower()
        cibles = {x for x in inconnus if fnmatch.fnmatch(x, de)}
        if not cibles:
            raise Refus(f"expéditeur {de or '?'} : ne couvre aucun inconnu du digest")
        couverts |= cibles
        if e.get("laisser") is True:
            classes.append({"de": de, "laisser": True})
            continue
        if e.get("theme") not in themes:
            raise Refus(f"expéditeur {de} : `theme` = {' · '.join(sorted(themes))}, ou `laisser: true`")
        if e.get("projet") and e["projet"] not in depots:
            raise Refus(f"expéditeur {de} : projet inconnu {e['projet']!r}")
        boites = {boite_de.get(x, "perso") for x in cibles}
        exp.append({"de": de, "theme": e["theme"], "boite": boites.pop() if len(boites) == 1 else "les_deux",
                    "projet": e.get("projet")})
        classes.append({"de": de, "theme": e["theme"], **({"projet": e["projet"]} if e.get("projet") else {})})
    reste = sorted(inconnus - couverts)
    if reste:
        raise Refus("expéditeur(s) inconnu(s) sans choix : " + ", ".join(reste))
    corb = str(donnees.get("corbeille") or "").strip().lower()
    if corb not in ("oui", "non"):
        raise Refus("`corbeille: oui` ou `corbeille: non` attendu")
    figee = list(fm.get("corbeille_perso") or [])
    garder = [str(x) for x in donnees.get("garder") or []]
    hors = [x for x in garder if x not in figee]
    if hors:
        raise Refus("garder : hors de la liste figée du digest : " + ", ".join(hors))
    texte = ajouter_bruit(ajouter_expediteurs((racine / VEILLE).read_text(encoding="utf-8"), exp, aujourd), bruits)
    try:
        yaml.safe_load(texte)
    except yaml.YAMLError as err:
        raise Refus(f"{VEILLE} candidat illisible : {err}")
    erreurs = [x for x in tracking.check(candidat, racine, views=False) if not x.startswith("Note non indexée :")]
    if erreurs:
        raise Refus("etat.json refusé : " + " · ".join(erreurs))
    issues = {"le": aujourd.isoformat(), "alertes": ecrites, "expediteurs": classes, "corbeille": corb, "garder": garder}
    return issues, candidat, texte, ([x for x in figee if x not in garder] if corb == "oui" else [])


def appliquer_issues(racine: Path, donnees: dict, aujourd: date, boite=None) -> tuple[Path, int]:
    d = chemin_digest(racine, aujourd)
    if not d.is_file():
        raise Refus(f"{d.relative_to(racine)} absent : `{instance.commande()} veille --lignes` d'abord")
    with tracking.writer(racine):
        fm, corps_ = fiches.lire(d)
        if fm.get("issues") is not None:
            raise Refus("issues déjà écrites pour ce digest")
        issues, candidat, veille_yml, a_jeter = preparer_issues(racine, fm, donnees, aujourd)
        fm["issues"] = issues
        fm["statut"], fm["maj"] = "lu", aujourd.isoformat()
        tracking.atomic_write(d, "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + "---\n" + corps_)
        tracking.atomic_write(racine / VEILLE, veille_yml)
        if candidat != tracking.read_json(racine / tracking.STATE):
            tracking.save(racine, candidat, aujourd)
    faits = 0
    if a_jeter:                                                  # après les écritures locales : un échec réseau
        cfg, _ = lire_cfg(racine)                                # se voit à `done veille`, rien n'est perdu
        boite = boite or Boite(cfg["boites"]["perso"]["adresse"])
        j = racine / CORBEILLE
        j.parent.mkdir(parents=True, exist_ok=True)
        with j.open("a", encoding="utf-8") as f:
            for mid in a_jeter:
                boite.corbeille(mid)
                f.write(json.dumps({"quand": datetime.now().astimezone().isoformat(timespec="seconds"),
                                    "digest": d.name, "id": mid, "geste": "corbeille",
                                    "annulation": "messages.untrash sous 30 jours"}) + "\n")
                faits += 1
    return d, faits


# ─────────────────────────────── ⑤ contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done veille` (spec §3 ⑤) : (blocages, réserves, chiffres). Fichiers seuls, aucun accès Gmail."""
    d = chemin_digest(racine, aujourd)
    if not d.is_file():
        return [f"DIGEST     {d.relative_to(racine)} absent : `{instance.commande()} veille` puis `--lignes`"], [], {}
    fm = fiches.lire(d)[0]
    blocages, reserves = [], []
    attendus = projets(racine)
    manquants = [p for p in attendus if p not in (fm.get("projets") or [])]
    if manquants:
        blocages.append("PROJETS    absents du digest : " + ", ".join(manquants))
    corps_ = d.read_text(encoding="utf-8")
    for p in attendus:
        if f"\n## {p}\n" not in corps_:
            blocages.append(f"PROJETS    section « {p} » absente du digest")
    iss = fm.get("issues")
    if iss is None:
        blocages.append(f"ISSUES     aucune réponse écrite : `{instance.commande()} veille --issues`")
        iss = {}
    traitees = {a["cle"] for a in iss.get("alertes") or []}
    for a in fm.get("alertes") or []:
        if a["cle"] not in traitees:
            blocages.append(f"ALERTE     {a['cle']} : sans issue")
    for a in iss.get("alertes") or []:
        if a.get("action"):
            act = {x["id"]: x for x in tracking.read_json(racine / tracking.STATE)["actions"]}.get(a["action"])
            if act is None:
                blocages.append(f"ALERTE     {a['cle']} : {a['action']} absente d'etat.json")
    choisis = [x["de"] for x in iss.get("expediteurs") or []]
    for x in fm.get("inconnus") or []:
        if not any(fnmatch.fnmatch(x["de"], c) for c in choisis):
            blocages.append(f"INCONNU    {x['de']} : ni classé ni laissé")
    jetes = 0
    if iss.get("corbeille") == "oui":
        j = racine / CORBEILLE
        faits = {json.loads(l)["id"] for l in (j.read_text(encoding="utf-8").splitlines() if j.is_file() else [])
                 if l.strip() and json.loads(l).get("digest") == d.name}
        absents = [i for i in fm.get("corbeille_perso") or [] if i not in faits and i not in (iss.get("garder") or [])]
        if absents:
            blocages.append(f"CORBEILLE  {len(absents)} fil(s) de la liste figée pas encore à la corbeille")
        jetes = len(faits)
    elif iss and iss.get("corbeille") != "non":
        blocages.append("CORBEILLE  sans réponse (oui · non)")
    if fm.get("reportes"):
        reserves.append(f"plafond atteint : {fm['reportes']} fil(s) reporté(s), reprise au {fm.get('reprise')}")
    lus = fm.get("lus") or {}
    chiffres = {"pro": len(lus.get("pro") or []), "perso": len(lus.get("perso") or []),
                "alertes": len(fm.get("alertes") or []), "inconnus": len(fm.get("inconnus") or []),
                "corbeille": jetes}
    return blocages, reserves, chiffres


# ─────────────────────────────── écran ───────────────────────────────

def ecran(r: dict, chemin: Path) -> str:
    c = r["candidats"]
    f = r["fenetre"]
    out = [f"📰 VEILLE — fenêtre du {date.fromisoformat(f['debut']):%d/%m} au {date.fromisoformat(f['fin']):%d/%m}",
           f"📥 À LIRE     {len(c)} fil(s) (pro {sum(x['boite'] == 'pro' for x in c)} · perso "
           f"{sum(x['boite'] == 'perso' for x in c)}) · déjà lus {r['deja_lus']} · écartés {r['ecartes']}"
           + (f" · plafond : {r['reportes']} reporté(s), reprise au {r['reprise']}" if r["reportes"] else "")]
    par_projet = {}
    for x in c:
        par_projet[x["projet"]] = par_projet.get(x["projet"], 0) + 1
    out.append("🗂️ PROJETS   " + " · ".join(f"{k} {v}" for k, v in sorted(par_projet.items())) if par_projet
               else "🗂️ PROJETS   aucun fil")
    out.append(f"🚨 ALERTES   {len(r['alertes'])} récurrente(s)" + "".join(
        f"\n   · {a['outil']} — « {a['objet'][:70]} » vue {a['n']} fois" for a in r["alertes"]))
    if r["alertes_isolees"]:
        out.append(f"   (isolées, laissées à /morning-routine : {len(r['alertes_isolees'])})")
    out.append(f"➕ INCONNUS  {len(r['inconnus'])}" + (" : " + ", ".join(r["inconnus"][:8]) if r["inconnus"] else ""))
    out.append(f"→ kiosque lit {chemin} et écrit journal/veille/lignes-{r['date']}.yml (`--aide-lignes`)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--lignes", type=Path, help="②bis : fichier de kiosque (`--aide-lignes`)")
    p.add_argument("--issues", type=Path, help="④ : réponse de l'utilisateur (`--aide-issues`)")
    p.add_argument("--fixtures", type=Path, help="mails hors ligne : {boite: [{source, message}], recurrence: {outil: n}}")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-lignes", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide_lignes or a.aide_issues:
        print(AIDE_LIGNES if a.aide_lignes else AIDE_ISSUES)
        return 0
    try:
        if a.lignes:
            d = ecrire_digest(racine, aujourd, yaml.safe_load(a.lignes.read_text(encoding="utf-8")) or {})
            print(f"✅ digest écrit : {d.relative_to(racine)} ; puis la réponse de {instance.prenom()} et `--issues`")
            return 0
        if a.issues:
            d, n = appliquer_issues(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
            print(f"✅ issues écrites dans {d.relative_to(racine)}" + (f" · {n} fil(s) perso à la corbeille" if n else "")
                  + f" ; puis `{instance.commande()} done veille`")
            return 0
    except (Refus, fiches.Refus, tracking.Invalid) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    if not a.fixtures and "<id:" in (racine / VEILLE).read_text(encoding="utf-8"):
        print(f"⛔ {VEILLE} : libellés sans identifiant Gmail : lancer `{instance.commande()} libelles`")
        return 1
    cfg, alertes = lire_cfg(racine)
    if a.fixtures:
        fx = json.loads(a.fixtures.read_text(encoding="utf-8"))
        rec = fx.pop("recurrence", {})
        mails, compter = fx, (lambda o, objet: int(rec.get(o["outil"], 1)))
    else:
        mails, compter = lire_boites(cfg, racine, aujourd)
    r = collecter(mails, cfg, alertes, racine, aujourd, compter)
    sortie = chemin_passe(racine, aujourd)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(sortie, json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in r.items() if k != "candidats"}, ensure_ascii=False, indent=1) if a.json
          else ecran(r, sortie.relative_to(racine)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
