#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo editorial` — le calendrier de la semaine (spec migration/05-editorial.md, Q1-Q5 = A).

  ① solo editorial                  relevé sans LLM : chantiers qui débloquent des opportunités (etat.json : actions
                                    ouvertes dont dépend une action bloquée), contenus par statut (frontmatter),
                                    créneaux passés sans issue, preuves vécues de la semaine (git log des dépôts)
  ② la session propose              le calendrier : d'abord les chantiers qui débloquent, puis 1 à 3 publications
  ③ l'utilisateur répond une fois   calendrier ok ou corrigé · issue des créneaux passés · (1er tour) ce qui est sorti
  ④ solo editorial --issues f       la CLI écrit le calendrier (journal/editorial/<semaine>.md), le frontmatter des
                                    contenus (statut, créneau), déplace les publiés dans publies/
  ⑤ solo done editorial             refuse sans calendrier, avec un créneau sans contenu, un chantier qui débloque
                                    oublié, ou un créneau passé sans issue

Le vendredi (ou le week-end), la semaine visée est la suivante (Q3 A). Rien n'est publié : l'utilisateur publie.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

CONTENUS = Path("60-strategie/contenus")
BROUILLONS = CONTENUS / "brouillons"
PUBLIES = CONTENUS / "publies"
JOURNAL = Path("journal/editorial")
CONFIG = Path("config/editorial.yml")
STATUTS = ("brouillon", "planifie", "publie", "abandonne")
ISSUES = ("publie", "reporte", "abandonne")
AIDE_ISSUES = """Fichier YAML : la réponse unique de l'utilisateur (semaine visée : celle de l'écran).

semaine: 2026-S45
arriere:                             # 1er tour (Q5 A) : contenus sans frontmatter, un statut chacun
  - {contenu: post-00-annonce, canal: linkedin, statut: publie, publie_le: 2026-09-11, lien: "https://…", compte: marque}   # compte : facultatif
  - {contenu: post-01-les-deux-rives, canal: newsletter, statut: brouillon}   # canal : le seul de ses stratégies, sinon dit
issues:                              # une par créneau passé (contenu `planifie` dont le créneau est avant aujourd'hui)
  - {contenu: post-02-…, issue: publie, publie_le: 2026-11-05, lien: "https://…"}   # compte: <la voix>, si le réseau en a plusieurs
  - {contenu: post-03-…, issue: reporte, creneau: 2026-11-12}
  - {contenu: post-04-…, issue: abandonne, raison: "…"}
retraits:                            # un contenu planifié (créneau passé ou à venir) qui repasse en brouillon, sans créneau
  - {contenu: post-05-…, raison: "rien ne part avant le site"}
calendrier:                          # jours de la semaine visée
  - {jour: 2026-11-03, action: ACT-PROJET-SITE}          # chantier qui débloque (etat.json)
  - {jour: 2026-11-05, contenu: post-02-vous-passer-de-moi, preuve: "…"}   # 1 à 3 publications, un brouillon existant
reportes:                            # un chantier qui débloque, mais pas cette semaine
  - {action: ACT-…, raison: "…"}
sans_post: "…"                       # facultatif (décision du 31/10, Q1 A) : semaine sans post assumée, avec sa raison ;
                                     # accepté par done en réserve, la règle « 1 à 3 posts » reste la norme
"""


class Refus(Exception):
    pass


# ─────────────────────────────── semaine ───────────────────────────────

def semaine_visee(aujourd: date) -> tuple[str, date]:
    """(AAAA-Sww, lundi) : du vendredi au dimanche, la semaine qui vient (Q3 A)."""
    lundi = aujourd - timedelta(days=aujourd.weekday())
    if aujourd.weekday() >= 4:
        lundi += timedelta(days=7)
    a, s, _ = lundi.isocalendar()
    return f"{a}-S{s:02d}", lundi


def chemin_calendrier(racine: Path, sem: str) -> Path:
    return racine / JOURNAL / f"{sem}.md"


# ─────────────────────────────── relevé ───────────────────────────────

def debloquants(etat: dict) -> list[dict]:
    """Actions ouvertes dont dépend au moins une action bloquée : le contenu qui débloque (décision du 24/10)."""
    ouvertes = {a["id"]: a for a in etat["actions"] if a["status"] not in tracking.TERMINAL}
    par = {}
    for a in ouvertes.values():
        if a["status"] != "bloquee":
            continue
        for d in a.get("dependencies") or []:
            if d.get("action_id") in ouvertes and ouvertes[d["action_id"]]["status"] != "bloquee":
                par.setdefault(d["action_id"], []).append(a["id"])
    return [{"id": i, "titre": ouvertes[i]["title"], "revue": (ouvertes[i].get("review") or {}).get("date"),
             "debloque": sorted(par[i])} for i in sorted(par, key=lambda k: (-len(par[k]), k))]


def contenus(racine: Path) -> list[dict]:
    out = []
    for base in (BROUILLONS, PUBLIES):
        for p in sorted((racine / base).glob("*.md")):
            texte = p.read_text(encoding="utf-8")
            fm = fiches.lire(p)[0] if texte.startswith("---\n") else None
            titre = next((l.lstrip("# ").strip() for l in texte.splitlines() if l.startswith("# ")), p.stem)
            out.append({"contenu": p.stem, "chemin": str(p.relative_to(racine)), "titre": titre,
                        "statut": (fm or {}).get("statut"), "creneau": (fm or {}).get("creneau"), "frontmatter": fm is not None,
                        "projet": (fm or {}).get("projet"), "canal": (fm or {}).get("canal")})
    return out


def a_garder(chemin: Path) -> str:
    """Le texte que la garde lit : le corps sans l'en-tête (démo du 29/11 : la raison citait « --- type: contenu … »),
    et chaque titre comme une phrase à lui (un titre peut affirmer, il ne se colle pas à la phrase qui suit)."""
    texte = chemin.read_text(encoding="utf-8")
    corps = fiches.lire(chemin)[1] if texte.startswith("---\n") else texte
    return "\n".join(l.lstrip("#").strip().rstrip(".!?…") + "." if l.startswith("#") else l for l in corps.splitlines())


def garde(racine: Path, c: dict) -> str | None:
    """Lot 2 de la boussole (28/11/2026) : un post écrit pour un projet passe la garde de /pitch, comme un mail de
    Plume — une intention dite à la boussole ne s'y écrit pas comme une réalisation. Rend la raison, ou None.
    Fermée par défaut (sécurisation, décision D1 A du 29/11) : un post sans `projet:`, ou d'un projet inconnu, ne
    passe pas — il nomme un projet connu ou `moi`. Toute autre erreur se dit, elle ne fait pas tomber le relevé."""
    if c.get("statut") not in ("brouillon", "planifie", None):
        return None
    import promoter
    projet = str(c.get("projet") or "").strip()
    try:
        connus = promoter.sujets(racine)
        if projet not in connus:
            return (f"`projet: {projet}` inconnu" if projet else "`projet:` absent") + \
                f" — un post nomme le projet dont il parle, ou `moi` ({', '.join(connus)})"
        promoter.verifier_brouillon(racine, projet, a_garder(racine / c["chemin"]))
    except promoter.Refus as e:
        return str(e)
    except (OSError, ValueError) as e:
        return f"garde impossible : {e}"
    return None


def passes(cs: list[dict], aujourd: date) -> list[dict]:
    return [c for c in cs if c["statut"] == "planifie" and c["creneau"] and str(c["creneau"]) < aujourd.isoformat()]


def preuves(racine: Path, aujourd: date) -> list[dict]:
    """Épics livrés ou vérifiés des 7 derniers jours (git log en lecture seule) ; dépôt absent = dit, jamais zéro."""
    cfg = yaml.safe_load((racine / CONFIG).read_text(encoding="utf-8"))
    out = []
    for d in cfg.get("depots") or []:
        chemin = Path(d).expanduser()
        if not (chemin / ".git").exists():
            out.append({"depot": d, "absent": True, "commits": []})
            continue
        r = subprocess.run(["git", "-C", str(chemin), "log", f"--since={(aujourd - timedelta(days=7)).isoformat()}",
                            "--oneline", "-i", "-E", f"--grep={cfg['motif']}"], capture_output=True, text=True)
        out.append({"depot": d, "commits": r.stdout.splitlines()[:5]})
    return out


def releve(racine: Path, aujourd: date, avec_git: bool = True) -> dict:
    sem, lundi = semaine_visee(aujourd)
    cs = contenus(racine)
    canaux = fiches.canaux_declares(racine)
    return {"date": aujourd.isoformat(), "canaux": sorted(canaux) if canaux is not None else None,
            "pas_actives": [f"{rel} (statut : {fm.get('statut') or 'aucun'})" for rel, fm in fiches.fiches(racine)
                            if fm.get("type") == "strategie" and fm.get("statut") not in ("active", "obsolete")
                            and fm.get("canaux")],
            "hors_canaux": [c["contenu"] for c in cs if canaux is not None and c["statut"] in fiches.A_VENIR and c["canal"]
                            and c["canal"] not in canaux], "semaine": sem, "lundi": lundi.isoformat(),
            "deja": chemin_calendrier(racine, sem).is_file(),
            "debloquants": debloquants(tracking.read_json(racine / tracking.STATE)),
            "contenus": cs, "sans_frontmatter": [c["contenu"] for c in cs if not c["frontmatter"]],
            "passes": passes(cs, aujourd),
            "garde": [{"contenu": c["contenu"], "raison": g} for c in cs if (g := garde(racine, c))],
            "preuves": preuves(racine, aujourd) if avec_git else []}


# ─────────────────────────────── écriture ───────────────────────────────

def _date(v, quoi: str) -> str:
    d = str(v or "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        raise Refus(f"{quoi} : date AAAA-MM-JJ attendue (reçu {d or 'rien'})")
    return d


def _cree(racine: Path, rel: str, aujourd: date) -> str:
    r = subprocess.run(["git", "-C", str(racine), "log", "--diff-filter=A", "--follow", "--format=%as", "--", rel],
                       capture_output=True, text=True)
    jours = r.stdout.split()
    return jours[-1] if jours else aujourd.isoformat()


def _compte(e: dict, nom: str) -> str | None:
    """La voix sur le réseau (C-034, 09/12 : le profil du fondateur et la page de sa marque, deux exports distincts)."""
    c = e.get("compte")
    if c is None:
        return None
    if not isinstance(c, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", c):
        raise Refus(f"{nom} : compte, un nom court en minuscules et tirets (la page d'une marque, ton profil)")
    return c


def _canal(e: dict, nom: str, canaux: set[str] | None) -> str:
    """Le canal d'un contenu rangé à l'arrière : dit par l'utilisateur, ou le seul que nomment ses stratégies."""
    c = e.get("canal")
    if c is None and canaux is not None and len(canaux) == 1:
        return next(iter(canaux))
    if not isinstance(c, str) or not c.strip():
        raise Refus(f"arriere : {nom} : `canal` attendu (le réseau ou le support : linkedin, newsletter, blog-<site>…"
                    + (f" ; ses stratégies nomment {', '.join(sorted(canaux))}" if canaux else "") + ")")
    return c.strip()


def preparer(racine: Path, donnees: dict, aujourd: date) -> tuple[dict, dict[str, tuple[str, dict, str]]]:
    """Tout contrôler avant d'écrire : (calendrier, {contenu: (chemin cible, frontmatter, corps)})."""
    sem, lundi = semaine_visee(aujourd)
    if str(donnees.get("semaine") or "") != sem:
        raise Refus(f"`semaine: {sem}` attendu (semaine visée aujourd'hui)")
    jours = {(lundi + timedelta(days=k)).isoformat() for k in range(7)}
    etat = tracking.read_json(racine / tracking.STATE)
    ouvertes = {a["id"] for a in etat["actions"] if a["status"] not in tracking.TERMINAL}
    cs = {c["contenu"]: c for c in contenus(racine)}
    canaux = fiches.canaux_declares(racine)
    ecr: dict[str, tuple[str, dict, str]] = {}
    j = aujourd.isoformat()

    def fm_de(nom: str) -> tuple[dict, str]:
        if nom in ecr:
            return dict(ecr[nom][1]), ecr[nom][2]
        c = cs[nom]
        texte = (racine / c["chemin"]).read_text(encoding="utf-8")
        if c["frontmatter"]:
            return fiches.lire(racine / c["chemin"])
        return ({"type": "contenu", "statut": None, "resume": c["titre"][:160], "cree": _cree(racine, c["chemin"], aujourd),
                 "maj": j}, texte)                     # le canal : donné à l'arrière, jamais deviné (C-034)

    def poser(nom: str, champs: dict) -> None:
        fm, corps = fm_de(nom)
        fm.update({k: v for k, v in champs.items() if v is not None})
        fm["maj"] = j
        cible = str(PUBLIES / f"{nom}.md") if fm["statut"] == "publie" else cs[nom]["chemin"]
        ecr[nom] = (cible, fm, corps)

    for e in donnees.get("arriere") or []:
        nom = str(e.get("contenu") or "")
        if nom not in cs or cs[nom]["frontmatter"]:
            raise Refus(f"arriere : {nom or '?'} n'est pas un contenu sans frontmatter")
        st = e.get("statut")
        if st not in ("brouillon", "publie", "abandonne"):
            raise Refus(f"arriere : {nom} : statut brouillon · publie · abandonne")
        champs = {"statut": st, "canal": _canal(e, nom, canaux)}
        if st == "publie":
            champs.update(publie_le=_date(e.get("publie_le"), nom), lien=e.get("lien"), compte=_compte(e, nom))
        if st == "abandonne":
            champs["raison"] = str(e.get("raison") or "").strip() or None
            if not champs["raison"]:
                raise Refus(f"arriere : {nom} : abandonne sans `raison`")
        poser(nom, champs)
    reste = [n for n, c in cs.items() if not c["frontmatter"] and n not in ecr]
    if reste:
        raise Refus("contenus sans frontmatter ni statut (arriere) : " + ", ".join(reste))

    a_trancher = {c["contenu"] for c in passes(list(cs.values()), aujourd)}
    vues, retraits = set(), []
    for e in donnees.get("retraits") or []:
        nom, r = str(e.get("contenu") or ""), str(e.get("raison") or "").strip()
        if nom not in cs or cs[nom]["statut"] != "planifie" or nom in ecr:
            raise Refus(f"retraits : {nom or '?'} n'est pas un contenu planifié")
        if not r:
            raise Refus(f"retraits : {nom} sans `raison`")
        poser(nom, {"statut": "brouillon"})
        ecr[nom][1].pop("creneau", None)
        vues.add(nom)
        retraits.append({"contenu": nom, "raison": r})
    for e in donnees.get("issues") or []:
        nom, i = str(e.get("contenu") or ""), e.get("issue")
        if nom not in a_trancher or nom in vues:
            raise Refus(f"issues : {nom or '?'} n'est pas un créneau passé")
        if i not in ISSUES:
            raise Refus(f"issues : {nom} : issue {' · '.join(ISSUES)}")
        vues.add(nom)
        if i == "publie":
            poser(nom, {"statut": "publie", "publie_le": _date(e.get("publie_le"), nom), "lien": e.get("lien"),
                        "compte": _compte(e, nom)})
        elif i == "reporte":
            d = _date(e.get("creneau"), nom)
            if d <= j:
                raise Refus(f"issues : {nom} : reporte exige un créneau futur")
            if (g := garde(racine, cs[nom])):              # un post refusé ne revient pas par le report
                raise Refus(f"issues : {nom} — {g}")
            poser(nom, {"statut": "planifie", "creneau": d})
        else:
            r = str(e.get("raison") or "").strip()
            if not r:
                raise Refus(f"issues : {nom} : abandonne sans `raison`")
            poser(nom, {"statut": "abandonne", "raison": r})
    manquantes = sorted(a_trancher - vues)
    if manquantes:
        raise Refus("créneau passé sans issue : " + ", ".join(manquantes))

    cal, pubs, couverts = [], 0, set()
    for e in donnees.get("calendrier") or []:
        jour = _date(e.get("jour"), "calendrier")
        if jour not in jours:
            raise Refus(f"calendrier : {jour} hors de la semaine {sem}")
        if e.get("action"):
            if e["action"] not in ouvertes:
                raise Refus(f"calendrier : {e['action']} n'est pas une action ouverte d'etat.json")
            couverts.add(e["action"])
            cal.append({"jour": jour, "action": e["action"]})
        elif e.get("contenu"):
            nom = str(e["contenu"])
            if nom in {x["contenu"] for x in retraits}:
                raise Refus(f"calendrier : {nom} est retiré dans la même réponse")
            st = (ecr[nom][1]["statut"] if nom in ecr else (cs.get(nom) or {}).get("statut"))
            if nom not in cs or st not in ("brouillon", "planifie"):
                raise Refus(f"calendrier : {nom} n'est pas un brouillon existant (jamais « un post à trouver »)")
            if (g := garde(racine, cs[nom])):
                raise Refus(f"calendrier : {nom} — {g}")
            poser(nom, {"statut": "planifie", "creneau": jour, "preuve": e.get("preuve")})
            pubs += 1
            cal.append({"jour": jour, "contenu": nom, **({"preuve": e["preuve"]} if e.get("preuve") else {})})
        else:
            raise Refus("calendrier : chaque ligne nomme `action:` ou `contenu:`")
    sans_post = str(donnees.get("sans_post") or "").strip()
    if sans_post and pubs:
        raise Refus("calendrier : `sans_post` et des publications à la fois")
    if not sans_post and not 1 <= pubs <= 3:
        raise Refus(f"calendrier : 1 à 3 publications attendues ({pubs}), ou `sans_post: <raison>`")
    if pubs > 3:
        raise Refus(f"calendrier : 3 publications au plus ({pubs})")
    reportes = []
    for e in donnees.get("reportes") or []:
        r = str(e.get("raison") or "").strip()
        if not e.get("action") or not r:
            raise Refus("reportes : `action` et `raison` attendus")
        couverts.add(e["action"])
        reportes.append({"action": e["action"], "raison": r})
    oublies = [d["id"] for d in debloquants(etat) if d["id"] not in couverts]
    if oublies:
        raise Refus("chantier qui débloque absent du calendrier (ni jour ni report) : " + ", ".join(oublies))
    socle, types = fiches.charger_schema(racine)
    for nom, (_, fm, corps) in ecr.items():
        err = fiches.erreurs(fm, socle, types, corps)
        if canaux is not None and fm.get("statut") in fiches.A_VENIR and fm.get("canal") and fm["canal"] not in canaux:
            pa = fiches.pas_actives(racine, fm["canal"])
            err.append(f"canal {fm['canal']!r} : aucune stratégie active ne le nomme ({', '.join(sorted(canaux))}) ; "
                       + (f"elle est nommée par {' · '.join(pa)}" if pa else "ajoute-le à ses `canaux:` d'abord, sur son oui"))
        if err:
            raise Refus(f"{nom} : " + " · ".join(err))
    calendrier = {"type": "editorial", "semaine": sem, "date": j, "calendrier": sorted(cal, key=lambda x: x["jour"]),
                  "reportes": reportes, "issues": [dict(x) for x in donnees.get("issues") or []]}
    if retraits:
        calendrier["retraits"] = retraits
    if sans_post:
        calendrier["sans_post"] = sans_post
    return calendrier, ecr


def _corps(c: dict, titres: dict) -> str:
    l = [f"# Calendrier éditorial — semaine {c['semaine']} (écrit le {c['date']})", "", "| Jour | Quoi | Débloque / preuve |",
         "|---|---|---|"]
    for e in c["calendrier"]:
        jour = date.fromisoformat(e["jour"])
        quoi = f"🔓 {e['action']}" if e.get("action") else f"📝 {e['contenu']}"
        l.append(f"| {('lun', 'mar', 'mer', 'jeu', 'ven', 'sam', 'dim')[jour.weekday()]} {jour:%d/%m} | {quoi} | "
                 f"{titres.get(e.get('action') or e.get('contenu'), '') or e.get('preuve', '')} |")
    if c.get("sans_post"):
        l += ["", f"Sans post cette semaine : {c['sans_post']}"]
    if c["reportes"]:
        l += ["", "Reportés : " + " · ".join(f"{r['action']} ({r['raison']})" for r in c["reportes"])]
    return "\n".join(l) + "\n"


def appliquer(racine: Path, donnees: dict, aujourd: date) -> Path:
    with tracking.writer(racine):
        cal, ecr = preparer(racine, donnees, aujourd)
        cs = {c["contenu"]: c for c in contenus(racine)}
        for nom, (cible, fm, corps) in ecr.items():
            fiches.ecrire(racine / cible, fm, corps)
            if cible != cs[nom]["chemin"]:
                (racine / cs[nom]["chemin"]).unlink()            # publié : déplacé dans publies/
        deb = {d["id"]: f"débloque {', '.join(d['debloque'])}" for d in debloquants(tracking.read_json(racine / tracking.STATE))}
        p = chemin_calendrier(racine, cal["semaine"])
        p.parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(p, "---\n" + yaml.safe_dump(cal, allow_unicode=True, sort_keys=False, width=1000) + "---\n"
                              + _corps(cal, deb))
    return p


# ─────────────────────────────── lecture par /morning-routine, contrôle de fin ───────────────────────────────

def du_jour(racine: Path, aujourd: date) -> list[dict]:
    """Les lignes du calendrier pour aujourd'hui (lues par /morning-routine) ; aucun calendrier = liste vide."""
    a, s, _ = aujourd.isocalendar()
    p = chemin_calendrier(racine, f"{a}-S{s:02d}")
    if not p.is_file():
        return []
    return [e for e in fiches.lire(p)[0].get("calendrier") or [] if str(e.get("jour")) == aujourd.isoformat()]


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    sem, _ = semaine_visee(aujourd)
    p = chemin_calendrier(racine, sem)
    if not p.is_file():
        return ([f"CALENDRIER {JOURNAL}/{sem}.md absent : `{instance.commande()} editorial --issues`"]
                + [f"PASSE      {c['contenu']} : créneau du {c['creneau']} passé sans issue"
                   for c in passes(contenus(racine), aujourd)]), [], {}
    cal = fiches.lire(p)[0]
    blocages, reserves = [], []
    cs = {c["contenu"]: c for c in contenus(racine)}
    etat = tracking.read_json(racine / tracking.STATE)
    ouvertes = {a["id"] for a in etat["actions"] if a["status"] not in tracking.TERMINAL}
    pubs = 0
    for e in cal.get("calendrier") or []:
        if e.get("contenu"):
            pubs += 1
            c = cs.get(e["contenu"])
            if c is None or c["statut"] not in ("planifie", "publie"):
                blocages.append(f"CRENEAU    {e['jour']} : {e['contenu']} n'est ni planifié ni publié")
            elif c["statut"] == "planifie" and (g := garde(racine, c)):   # réécrit après planification : rejouée
                blocages.append(f"GARDE      {e['contenu']} : {g}")
        elif e.get("action") and e["action"] not in ouvertes and e["action"] not in {a["id"] for a in etat["actions"]}:
            blocages.append(f"CRENEAU    {e['jour']} : {e['action']} absente d'etat.json")
    if cal.get("sans_post") and not pubs:
        reserves.append(f"semaine sans post : {cal['sans_post']}")
    elif not 1 <= pubs <= 3:
        blocages.append(f"CALENDRIER {pubs} publication(s) : 1 à 3 attendues")
    couverts = {e.get("action") for e in cal.get("calendrier") or []} | {r["action"] for r in cal.get("reportes") or []}
    for d in debloquants(etat):
        if d["id"] not in couverts:
            blocages.append(f"DEBLOQUE   {d['id']} (débloque {', '.join(d['debloque'])}) : ni au calendrier ni reporté")
    for c in passes(list(cs.values()), aujourd):
        blocages.append(f"PASSE      {c['contenu']} : créneau du {c['creneau']} passé sans issue")
    sans = [c["contenu"] for c in cs.values() if c["chemin"].startswith(str(BROUILLONS)) and not c["frontmatter"]]
    if sans:
        blocages.append("STATUT     contenus sans frontmatter : " + ", ".join(sans))
    if cal.get("reportes"):
        reserves.append(f"{len(cal['reportes'])} chantier(s) reporté(s) : " + ", ".join(r["action"] for r in cal["reportes"]))
    chiffres = {"semaine": sem, "publications": pubs,
                "chantiers": sum(1 for e in cal.get("calendrier") or [] if e.get("action")),
                "publies": sum(c["statut"] == "publie" for c in cs.values())}
    return blocages, reserves, chiffres


def ecran(r: dict) -> str:
    out = [f"🗓️ ÉDITORIAL — semaine {r['semaine']} (lundi {date.fromisoformat(r['lundi']):%d/%m})"
           + ("  (calendrier déjà écrit)" if r["deja"] else "")]
    out.append(f"🔓 DÉBLOQUE   {len(r['debloquants'])} chantier(s)")
    for d in r["debloquants"]:
        out.append(f"   · {d['id']} — {d['titre'][:50]} → débloque {len(d['debloque'])} ({', '.join(d['debloque'])}) · revue {d['revue']}")
    par = {}
    for c in r["contenus"]:
        par.setdefault(c["statut"] or "sans statut", []).append(c["contenu"])
    out.append("📝 CONTENUS   " + " · ".join(f"{k} {len(v)}" for k, v in sorted(par.items())))
    for k, v in sorted(par.items()):
        out.append(f"   {k} : {', '.join(v)}")
    out.append("📣 CANAUX     " + (", ".join(r["canaux"]) if r.get("canaux") is not None
                                 else "aucune stratégie active ne nomme les siens (`canaux:`) : tout nom court passe"
                                 + (f" — ⚠️ des canaux attendent dans une stratégie pas active : {' · '.join(r['pas_actives'])} "
                                    "(`statut: active` pour qu'ils comptent)" if r.get("pas_actives") else "")))
    if r.get("hors_canaux"):
        out.append(f"   hors de sa stratégie : {', '.join(r['hors_canaux'])}")
    out.append(f"⏰ PASSÉS     {len(r['passes'])}" + (" : " + ", ".join(f"{c['contenu']} ({c['creneau']})" for c in r["passes"])
                                                       if r["passes"] else ""))
    if r.get("garde"):
        out.append(f"🛡️ GARDE      {len(r['garde'])} post(s) à reprendre avant d'être planifiés")
        out += [f"   · {g['contenu']} : {g['raison'][:160]}" for g in r["garde"]]
    vus = [p for p in r["preuves"] if p.get("commits")]
    out.append(f"🧾 PREUVES    {sum(len(p['commits']) for p in vus)} commit(s) livré/vérifié sur 7 jours"
               + "".join(f"\n   · {p['depot']} : {c}" for p in vus for c in p["commits"][:2])
               + ("".join(f"\n   (absent : {p['depot']})" for p in r["preuves"] if p.get("absent"))))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="④ : réponse de l'utilisateur (`--aide-issues`)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--sans-git", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    if a.issues:
        try:
            chemin = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
        except (Refus, fiches.Refus, tracking.Invalid) as e:
            print(f"⛔ rien n'est écrit : {e}")
            return 1
        print(f"✅ calendrier écrit : {chemin.relative_to(racine)} ; puis `{instance.commande()} done editorial`")
        return 0
    r = releve(racine, aujourd, not a.sans_git)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else ecran(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
