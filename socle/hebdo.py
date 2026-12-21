#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "google-api-python-client>=2", "pysocks>=1.7", "google-auth>=2"]
# ///
"""`solo hebdo` — fermer la semaine : priorités confirmées, passoire affichée, `/menage` des nouveaux expéditeurs,
week-end famille préparé (spec migration/05-hebdo.md).

  ① solo hebdo                    relevé sans LLM : bilan de la semaine (7 derniers jours), passoire et sa tendance,
                                  âge de l'ordre de passage, nouveaux expéditeurs, week-end à venir
  ①bis solo hebdo --menage        lit la boîte pro (8 derniers jours, lecture seule) par scripts/menage.py et garde le
                                  relevé dans journal/hebdo/menage-<semaine>.json ; le lot passe par menage_executer.py
  ② l'utilisateur répond une fois  ordre confirmé · lot ménage · week-end (les euros signés sont calculés, il corrige)
  ③ solo hebdo --issues f.yml     la CLI écrit `maj` de priorites.md, une issue par action de la passoire, la note
  ④ solo done hebdo               refuse tant que l'ordre, la passoire, le ménage ou le week-end restent ouverts

Format du fichier : `--aide-issues`. Aucun envoi, aucune écriture hors `etat.json`, la ligne `maj:` de
`00-boussole/priorites.md` et `journal/hebdo/`.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import connecteur_google  # noqa: E402
import cloture, tracking  # noqa: E401,E402  (cloture : C-066)

JOURNAL = Path("journal/hebdo")
ROUTINE = Path("journal/routine.md")
PRIORITES = Path("00-boussole/priorites.md")
VUES = Path("journal/veille-offres/vues.md")
PERSO = Path("journal/courrier/perso-a-faire.md")
EXPEDITEURS = Path("config/expediteurs.yml")
LOT_VALIDE = Path("journal/menage-lot-valide.json")
ISSUES = ("avancee", "reporter", "bloquer", "clore")
# C-083 B (le fondateur, 20/12/2026) : l'équilibre se mesure à l'exécution, « pas par une séance de psychanalyse » ; le
# ressenti se demande quand même, en une touche, avec la place d'en dire plus. Un « pas ok » ouvre une réorganisation.
RESSENTIS = ("ok", "moyen", "pas_ok")
JJMM = re.compile(r"\b(\d{1,2})/(\d{1,2})\b")
JOURS = ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")
ETAPES_SIGNEES = ("gagne", "acceptee", "reference")   # migration/schema/opportunite.yml, une par posture
MENAGE_Q = "newer_than:8d -in:sent -in:drafts -in:chats -in:trash -in:spam"
AIDE_ISSUES = """Fichier YAML : la réponse unique de l'utilisateur, puis une issue par action de la passoire (hors bloquées).

ordre: confirme                      # l'ordre tient. S'il le corrige (28/11) : le même bloc que `boussole --issues`, sans
                                     # `issue` — ordre: {cles: [projets, sortant]} (familles du matin), {ordre: [livre, atelier]}
                                     # (projets), {passages: [...]} ; c'est la même écriture que /focus-board, sur son « appliquer »
euros: "…"                          # facultatif : seulement pour CORRIGER le calcul (ses mots, mot pour mot)
menage: {vide: true}                 # relevé sans nouvel expéditeur ; sinon {lot: 3} une fois le lot validé et exécuté
weekend: "ok"                        # ou ce qu'il ajoute, mot pour mot
note: "…"                            # facultatif
ressenti: ok                         # facultatif, en une touche : ok · moyen · pas_ok (C-083 B)
ressenti_plus: "…"                   # facultatif : s'il veut en dire plus, ses mots
issues:
  - id: ACT-PROJET-DPO
    issue: reporter                  # date > aujourd'hui et raison
    date: 2026-11-13
    raison: "après l'offre de formations"
  - id: ACT-PROJET-FACTURES
    issue: avancee                   # preuve et prochaine revue (date)
    preuve: "factures d'octobre envoyées"
    date: 2026-11-07
  - id: ACT-EXEMPLE-RACCORDEMENT-PROJET
    issue: bloquer                   # action d'etat.json dont elle dépend, date de revue, raison
    action: ACT-PROJET-SITE
    date: 2026-11-07
    raison: "le site d'abord"
  - id: …
    issue: clore                     # preuve
    preuve: "…"
"""


class Refus(Exception):
    pass


def semaine(jour: date) -> str:
    a, s, _ = jour.isocalendar()
    return f"{a}-S{s:02d}"


def fenetre(aujourd: date) -> list[date]:
    return [aujourd - timedelta(days=k) for k in range(6, -1, -1)]


def jours_weekend(aujourd: date) -> list[date]:
    """Du jeudi au dimanche : le samedi et le dimanche qui viennent (le jour même s'il en fait partie)."""
    wd = aujourd.weekday()                                       # lundi 0 … dimanche 6
    if wd == 6:
        return [aujourd]
    if wd == 5:
        return [aujourd, aujourd + timedelta(days=1)]
    samedi = aujourd + timedelta(days=5 - wd)
    return [samedi, samedi + timedelta(days=1)]


def lire_etat(racine: Path) -> dict:
    return tracking.read_json(racine / tracking.STATE)


def lire_note(racine: Path, sem: str) -> dict | None:
    p = racine / JOURNAL / f"{sem}.md"
    return fiches.lire(p)[0] if p.is_file() else None


# ─────────────────────────────── relevé ───────────────────────────────

def bilan(racine: Path, aujourd: date, tout: list) -> dict:
    jours = fenetre(aujourd)
    iso = {d.isoformat() for d in jours}
    envoyes = Counter(str(fm.get("type_echange") or "autre") for _, fm in tout
                      if fm.get("type") == "echange" and str(fm.get("envoye_le") or "")[:10] in iso)
    fr = {d.strftime("%d/%m/%Y") for d in jours}
    offres: dict[str, dict] = {}
    p = racine / VUES
    for ligne in (p.read_text(encoding="utf-8").splitlines() if p.is_file() else []):
        c = [x.strip() for x in ligne.split("|")]
        if len(c) > 7 and c[1] in fr:
            canal = re.sub(r"\s*\(.*\)$", "", c[2]) or "?"
            o = offres.setdefault(canal, {"lues": 0, "go": 0})
            o["lues"] += 1
            o["go"] += c[6] == "GO"
    r = racine / ROUTINE
    commandes = Counter(l.split("|")[1].strip() for l in (r.read_text(encoding="utf-8").splitlines() if r.is_file() else [])
                        if l.startswith("|") and len(l.split("|")) > 3 and l.split("|")[2].strip()[:10] in iso)
    return {"envoyes": dict(envoyes), "offres": offres, "commandes": dict(commandes)}


def tendance(racine: Path, sem: str) -> list[dict]:
    """Les 4 semaines d'avant : passoire relevée à l'ouverture de chaque /weekly-routine."""
    out = []
    for p in sorted((racine / JOURNAL).glob("*-S*.md")):
        if p.stem < sem:
            fm = fiches.lire(p)[0]
            out.append({"semaine": p.stem, "passoire": (fm.get("passoire") or {}).get("total")})
    return out[-4:]


def ordre(racine: Path, aujourd: date) -> dict:
    fm = fiches.lire(racine / PRIORITES)[0]
    maj = date.fromisoformat(str(fm.get("maj")))
    return {"maj": maj.isoformat(), "age": (aujourd - maj).days}


def menage(racine: Path, sem: str) -> dict:
    p = racine / JOURNAL / f"menage-{sem}.json"
    if not (racine / EXPEDITEURS).is_file():          # instance sans module courrier : pas de ménage des expéditeurs
        return {"releve": None, "prochain_lot": 1, "sans_courrier": True}
    dec = (yaml.safe_load((racine / EXPEDITEURS).read_text(encoding="utf-8")) or {}).get("decisions") or {}
    lots = [d.get("lot") for d in dec.values() if isinstance(d, dict) and isinstance(d.get("lot"), int)]
    prochain = max(lots, default=0) + 1
    if not p.is_file():
        return {"releve": None, "prochain_lot": prochain}
    r = json.loads(p.read_text(encoding="utf-8"))
    nouveaux = [e for e in r.get("expediteurs") or [] if not e.get("exclu")]
    return {"releve": str(p.relative_to(racine)), "messages": r.get("messages"), "nouveaux": len(nouveaux),
            "liste": [{"adresse": e["adresse"], "n": e["n"], "proposition": e.get("proposition")} for e in nouveaux[:20]],
            "prochain_lot": prochain}


def _jjmm(texte: str, aujourd: date) -> list[date]:
    out = []
    for j, m in JJMM.findall(texte):
        try:
            d = date(aujourd.year, int(m), int(j))
        except ValueError:
            continue
        out.append(d if d >= aujourd - timedelta(days=180) else date(aujourd.year + 1, int(m), int(j)))
    return out


def perso_dates(racine: Path, aujourd: date) -> list[dict]:
    """Lignes à faire datées dans les 7 jours (`perso-a-faire.md`, gitignoré) et notes de `famille/`."""
    horizon = {aujourd + timedelta(days=k) for k in range(8)}
    out = []
    p = racine / PERSO
    for ligne in (p.read_text(encoding="utf-8").splitlines() if p.is_file() else []):
        if ligne.startswith("- [ ]"):
            ds = [d for d in _jjmm(ligne, aujourd) if d in horizon]
            if ds:
                out.append({"quand": min(ds).isoformat(), "titre": ligne[6:].strip()[:100], "source": str(PERSO)})
    for f in sorted((racine / "famille").glob("*.md")):
        for ligne in f.read_text(encoding="utf-8").splitlines():
            ds = [d for d in _jjmm(ligne, aujourd) if d in horizon]
            if ds and ligne.lstrip().startswith(("-", "|", "*")):
                out.append({"quand": min(ds).isoformat(), "titre": ligne.strip(" -*|")[:100], "source": f"famille/{f.name}"})
    return sorted(out, key=lambda x: x["quand"])


def agenda_weekend(racine: Path, jours: list[date]) -> dict:
    """Agenda perso : principal + « Famille » (agenda partagé, trouvé par son nom). Repli dit, jamais zéro."""
    try:
        import brief
        from googleapiclient.discovery import build
        comptes = yaml.safe_load((racine / "config/comptes.yml").read_text(encoding="utf-8"))["comptes"]
        adresse = comptes["perso"]["adresse"]
        jeton = Path.home() / ".google_workspace_mcp/credentials" / f"{adresse}.json"
        if not jeton.exists():
            return {"repli": connecteur_google.sans_jeton(racine, adresse)}
        g = brief.Google(adresse, jeton)
        if not g.agenda_permis():
            return {"repli": "autorisation agenda absente"}
        tz = datetime.now().astimezone().tzinfo
        debut, fin = datetime.combine(jours[0], time(0), tz), datetime.combine(jours[-1] + timedelta(days=1), time(0), tz)
        cal = build("calendar", "v3", credentials=g.creds, cache_discovery=False).calendarList().list().execute(num_retries=instance.REPRISES)
        famille = [c["id"] for c in cal.get("items", []) if (c.get("summary") or "").strip().lower() == "famille"]
        out = {"principal": [brief._evt(e) for e in g.evenements("primary", debut, fin)]}
        out["famille"] = [brief._evt(e) for e in g.evenements(famille[0], debut, fin)] if famille else None
        return out
    except Exception as e:                                          # lecture Google indisponible : repli dit
        return {"repli": f"agenda non lu ({type(e).__name__})"}


def euros(tout: list) -> dict:
    """Les euros signés, calculés depuis les fiches (décision du 31/10 : « c'est toi qui devrais le voir directement ») :
    opportunités gagnées, acceptées ou en référence dont la mission n'est pas terminée. `remuneration` est du texte
    libre : il est montré, jamais additionné à l'aveugle."""
    signees = [{"fiche": r, "etape": fm.get("etape"), "remuneration": str(fm.get("remuneration") or "non renseignée")}
               for r, fm in tout if fm.get("type") == "opportunite" and fm.get("etape") in ETAPES_SIGNEES
               and fm.get("mission") != "terminee"]
    texte = ("0 € : aucune opportunité gagnée, acceptée ou en référence" if not signees else
             f"{len(signees)} signée(s) : " + " · ".join(f"{Path(s['fiche']).parent.name} ({s['remuneration']})" for s in signees))
    return {"signees": signees, "texte": texte}


def releve(racine: Path, aujourd: date, avec_agenda: bool = True) -> dict:
    etat, tout = lire_etat(racine), list(fiches.fiches(racine))
    sem, jours = semaine(aujourd), jours_weekend(aujourd)
    pas = tracking.passoire(etat, aujourd)
    titres = {a["id"]: a for a in etat["actions"]}
    return {
        "date": aujourd.isoformat(), "semaine": sem, "deja": lire_note(racine, sem) is not None,
        "bilan": bilan(racine, aujourd, tout),
        "euros": euros(tout),
        "a_capitaliser": fiches.controler(racine).get("échange envoyé sans capitalisation", []),
        "passoire": {"a_trancher": [{"id": i, "titre": titres[i]["title"], "decided_on": titres[i].get("decided_on")}
                                    for i in pas["a_trancher"]],
                     "bloquees": [{"id": i, "par": tracking.unresolved(titres[i], etat)} for i in pas["bloquees"]],
                     "total": len(pas["a_trancher"]) + len(pas["bloquees"])},
        "tendance": tendance(racine, sem),
        "ordre": ordre(racine, aujourd),
        "menage": menage(racine, sem),
        "ordinateur": ordinateur(racine, aujourd),
        "cloture": cloture.rappel(racine, aujourd),        # C-066 : le mois d'avant à clore, au premier /weekly-routine du mois
        "weekend": {"jours": [d.isoformat() for d in jours],
                    "agenda": agenda_weekend(racine, jours) if avec_agenda else {"repli": "agenda non lu (--sans-agenda)"},
                    "dates": perso_dates(racine, aujourd)},
    }


def ordinateur(racine: Path, aujourd: date) -> dict:
    """Le rangement (25/11/2026) : le dernier scan et ce qui revient cette semaine. Rien n'est sondé ici ; le scan de
    la semaine est lancé par la commande (`scan`), juste avant cet écran."""
    try:
        import scan
        return scan.veille(racine, aujourd)
    except Exception as e:                                # la semaine ne tombe jamais pour le rangement
        return {"actif": False, "alertes": [], "repli": type(e).__name__}


def lancer_menage(racine: Path, aujourd: date) -> Path:
    """Lecture seule de la boîte pro, 8 derniers jours ; relevé gardé pour `done hebdo`."""
    sortie = racine / JOURNAL / f"menage-{semaine(aujourd)}.json"
    import lanceur_uv                                               # uv hors du PATH (F2, 02/12)
    r = subprocess.run([lanceur_uv.chemin() or "uv", "run", "-q", "--python", "3.12", str(racine / "scripts/menage.py"), "--q", MENAGE_Q,
                        "--max", "2000", "--json"], capture_output=True, text=True)
    if r.returncode != 0:
        raise Refus(f"menage.py a échoué : {r.stderr.strip()[-300:]}")
    json.loads(r.stdout)                                            # un relevé illisible ne s'écrit pas
    sortie.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(sortie, r.stdout)
    return sortie


# ─────────────────────────────── écriture ───────────────────────────────

def _texte(e: dict, cle: str) -> str:
    v = str(e.get(cle) or "").strip()
    if not v:
        raise Refus(f"{e.get('id')} : {e.get('issue')} sans `{cle}`")
    return v


def _date_future(e: dict, aujourd: date) -> str:
    d = str(e.get("date") or "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or date.fromisoformat(d) <= aujourd:
        raise Refus(f"{e.get('id')} : {e.get('issue')} exige une date postérieure à aujourd'hui (reçu {d or 'rien'})")
    return d


def preparer(racine: Path, donnees: dict, aujourd: date) -> tuple[dict, dict]:
    """Tout contrôler avant d'écrire : (frontmatter de la note, état candidat). Le moindre refus = rien n'est écrit."""
    corrige = ordre_corrige(racine, donnees, aujourd)        # contrôlé ici : un refus de la boussole n'écrit rien
    if donnees.get("ordre") != "confirme" and corrige is None:
        raise Refus("`ordre: confirme` attendu, ou la correction de l'ordre (`hebdo --aide-issues`) : elle passe par "
                    f"l'écriture du focus, avec le GO de {instance.prenom()}")
    if not str(donnees.get("weekend") or "").strip():
        raise Refus(f"`weekend` manque (« ok » ou ce que {instance.prenom()} ajoute)")
    m = donnees.get("menage") or {}
    if not (m.get("vide") is True or isinstance(m.get("lot"), int)):
        raise Refus("`menage: {vide: true}` ou `menage: {lot: N}` attendu")
    etat = lire_etat(racine)
    candidat = deepcopy(etat)
    actions = {a["id"]: a for a in candidat["actions"]}
    a_trancher = tracking.passoire(etat, aujourd)["a_trancher"]
    j, vues, ecrites = aujourd.isoformat(), set(), []
    for e in donnees.get("issues") or []:
        ident, i = str(e.get("id") or ""), e.get("issue")
        if i not in ISSUES:
            raise Refus(f"{ident or '?'} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
        if ident in vues:
            raise Refus(f"{ident} : deux issues pour la même action")
        a = actions.get(ident)
        if a is None or a["status"] in tracking.TERMINAL:
            raise Refus(f"{ident} : pas une action ouverte d'etat.json")
        vues.add(ident)
        ligne = {"id": ident, "issue": i}
        if i == "avancee":
            ligne.update(preuve=_texte(e, "preuve"), date=_date_future(e, aujourd))
            a["review"] = {k: v for k, v in a.get("review", {}).items() if k != "trigger"} | {"date": ligne["date"]}
        elif i == "reporter":
            ligne.update(date=_date_future(e, aujourd), raison=_texte(e, "raison"))
            a["review"] = {k: v for k, v in a.get("review", {}).items() if k != "trigger"} | {"date": ligne["date"]}
        elif i == "bloquer":
            dep = str(e.get("action") or "")
            if dep not in actions or dep == ident:
                raise Refus(f"{ident} : bloquer exige `action:` = une autre action d'etat.json")
            ligne.update(action=dep, date=_date_future(e, aujourd), raison=_texte(e, "raison"))
            a["status"] = "bloquee"
            if dep not in [d.get("action_id") for d in a.get("dependencies", [])]:
                a["dependencies"] = a.get("dependencies", []) + [{"action_id": dep, "requirement": "terminee"}]
            a["review"] = {k: v for k, v in a.get("review", {}).items() if k != "trigger"} | {"date": ligne["date"]}
        else:   # clore
            ligne["preuve"] = _texte(e, "preuve")
            a["status"] = "terminee"
            ref = a.get("source") if a.get("source") and (racine / str(a["source"])).is_file() else str(tracking.STATE)
            a["evidence"] = a.get("evidence", []) + [{"kind": "hebdo", "reference": ref, "verified_at": j,
                                                      "verified_by": instance.prenom().lower()}]
            a["next_step"] = f"Close à l'hebdo du {j} : {ligne['preuve']}"
        ecrites.append(ligne)
    manquantes = [i for i in a_trancher if i not in vues]
    if manquantes:
        raise Refus("passoire sans issue : " + ", ".join(manquantes))
    erreurs = [x for x in tracking.check(candidat, racine, views=False) if not x.startswith("Note non indexée :")]
    if erreurs:
        raise Refus("etat.json refusé : " + " · ".join(erreurs))
    pas = tracking.passoire(etat, aujourd)
    calcul = euros(list(fiches.fiches(racine)))
    fm = {"type": "hebdo", "semaine": semaine(aujourd), "date": j, "ordre": "corrige" if corrige else "confirme",
          **({"ordre_change": corrige["lignes"]} if corrige else {}),
          "euros": calcul["texte"], "weekend": str(donnees["weekend"]).strip(),
          "menage": {"vide": True} if m.get("vide") is True else {"lot": m["lot"]},
          "passoire": {"total": len(pas["a_trancher"]) + len(pas["bloquees"]), "a_trancher": len(pas["a_trancher"]),
                       "bloquees": len(pas["bloquees"])},
          "issues": ecrites}
    if str(donnees.get("euros") or "").strip():
        fm["euros_corrige"] = str(donnees["euros"]).strip()          # la correction de l'utilisateur, à côté du calcul
    if str(donnees.get("note") or "").strip():
        fm["note"] = str(donnees["note"]).strip()
    r = donnees.get("ressenti")
    if r is not None and r not in RESSENTIS:
        raise Refus(f"`ressenti` : {' · '.join(RESSENTIS)} (ou rien ; ses mots vont dans `ressenti_plus`)")
    if str(donnees.get("ressenti_plus") or "").strip() and r is None:
        raise Refus("`ressenti_plus` sans `ressenti` : d'abord la touche (ok · moyen · pas_ok), puis ses mots")
    fm |= {"ressenti": r} if r else {}
    fm |= {"ressenti_plus": " ".join(str(donnees["ressenti_plus"]).split())} if str(donnees.get("ressenti_plus") or "").strip() else {}
    return fm, candidat


def _corps(fm: dict) -> str:
    p = fm["passoire"]
    l = [f"# Semaine {fm['semaine']} (hebdo du {fm['date']})", "",
         "- 🧭 Ordre de passage : " + ("corrigé — " + " ; ".join(fm.get("ordre_change") or []) if fm.get("ordre") == "corrige" else "confirmé"),
         f"- 💶 Euros signés (calcul) : {fm['euros']}" + (f" — corrigé par {instance.prenom()} : {fm['euros_corrige']}"
                                                          if fm.get("euros_corrige") else ""), f"- 🏡 Week-end : {fm['weekend']}",
         "- 🧹 Ménage : " + ("aucun nouvel expéditeur" if fm["menage"].get("vide") else f"lot {fm['menage']['lot']}"),
         f"- 🪣 Passoire à l'ouverture : {p['total']} ({p['a_trancher']} à trancher · {p['bloquees']} bloquées)"]
    if fm.get("note"):
        l.append(f"- 📝 {fm['note']}")
    l.append(f"- ⚖️ Équilibre : {equilibre(fm)}")
    l += ["", "## Issues", ""]
    for i in fm["issues"]:
        detail = " · ".join(f"{k} {v}" for k, v in i.items() if k not in ("id", "issue") and v not in (None, False, ""))
        l.append(f"- {i['id']} : {i['issue']}" + (f" ({detail})" if detail else ""))
    return "\n".join(l) + "\n"


def equilibre(fm: dict) -> str:
    """C-083 B : l'exécution d'abord (rien en suspens : chaque action de la passoire tranchée, ce qui reste bloqué),
    puis le ressenti s'il l'a donné."""
    p, tranchees = fm["passoire"], len(fm["issues"])
    faits = (f"{tranchees} action(s) en suspens tranchée(s)" if tranchees else "rien en suspens") \
        + (f" · {p['bloquees']} bloquée(s), avec ce qui les débloque" if p["bloquees"] else "")
    r = fm.get("ressenti")
    return faits + (f" · ressenti : {r.replace('_', ' ')}" if r else " · ressenti non demandé") \
        + (f" — « {fm['ressenti_plus']} »" if fm.get("ressenti_plus") else "")


def ordre_corrige(racine: Path, donnees: dict, aujourd: date) -> dict | None:
    """L'ordre corrigé depuis l'hebdo (28/11/2026, décision de l'utilisateur) : le plan de `boussole.preparer`, la même
    écriture que /focus-board — même fichier, même ligne d'historique. None quand l'ordre est seulement confirmé."""
    o = donnees.get("ordre")
    if not isinstance(o, dict):
        return None
    import boussole
    try:
        return boussole.preparer(racine, {**o, "issue": "appliquer"}, datetime.combine(aujourd, datetime.now(ZoneInfo("Europe/Paris")).time()), par="hebdo")
    except boussole.Refus as e:
        raise Refus(f"ordre : {e}")


def confirmer_ordre(racine: Path, aujourd: date, texte: str | None = None) -> str:
    """Ne réécrit que la ligne `maj:` du frontmatter (jamais un aller-retour YAML : commentaires et flux gardés)."""
    p = racine / PRIORITES
    texte = texte if texte is not None else p.read_text(encoding="utf-8")
    fin = texte.find("\n---", 3)
    nouveau, n = re.subn(r"(?m)^maj: .*$", f"maj: {aujourd.isoformat()}", texte[:fin], count=1)
    if n != 1:
        raise Refus(f"{PRIORITES} : ligne `maj:` introuvable dans le frontmatter")
    return nouveau + texte[fin:]


def _avec_projets(candidat: dict, corrige: dict) -> dict:
    """Les projets que le focus vient d'ajouter au suivi restent dans l'état que l'hebdo enregistre ensuite."""
    if corrige.get("etat") is None:
        return candidat
    connus = {p["id"] for p in candidat["projects"]}
    candidat = deepcopy(candidat)
    candidat["projects"] += [p for p in corrige["etat"]["projects"] if p["id"] not in connus]
    return candidat


def appliquer(racine: Path, donnees: dict, aujourd: date) -> Path:
    chemin = racine / JOURNAL / f"{semaine(aujourd)}.md"
    with tracking.writer(racine):
        fm, candidat = preparer(racine, donnees, aujourd)
        corrige = ordre_corrige(racine, donnees, aujourd)
        priorites = confirmer_ordre(racine, aujourd, (corrige or {"ecritures": {}})["ecritures"].get(PRIORITES))
        if corrige:                                       # la boussole écrit le cap (et le suivi d'un projet nouveau)
            import boussole
            boussole.poser(racine, corrige, datetime.combine(aujourd, time(12)))
            candidat = _avec_projets(candidat, corrige)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(chemin, "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000)
                              + "---\n" + _corps(fm))
        tracking.atomic_write(racine / PRIORITES, priorites)
        if candidat != lire_etat(racine):
            tracking.save(racine, candidat, aujourd)
    return chemin


# ─────────────────────────────── contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done hebdo` (spec §3 ④) : (blocages, réserves, chiffres). Fichiers seuls, aucun accès Gmail."""
    sem = semaine(aujourd)
    fm = lire_note(racine, sem)
    blocages, reserves = [], []
    if fm is None:
        return [f"NOTE       {JOURNAL}/{sem}.md absente : `{instance.commande()} hebdo --issues`"], [], {}
    o = ordre(racine, aujourd)
    if o["age"] > 7:
        blocages.append(f"ORDRE      {PRIORITES} confirmé le {o['maj']} (il y a {o['age']} j) : à confirmer")
    if not str(fm.get("weekend") or "").strip():
        blocages.append("NOTE       `weekend` vide")
    pas = tracking.passoire(lire_etat(racine), aujourd)
    for ident in pas["a_trancher"]:
        blocages.append(f"PASSOIRE   {ident} : sans décision depuis plus de 7 jours, sans issue")
    if pas["bloquees"]:
        reserves.append(f"{len(pas['bloquees'])} action(s) bloquée(s) dans la passoire : {', '.join(pas['bloquees'])}")
    m, men = fm.get("menage") or {}, menage(racine, sem)
    if men.get("sans_courrier"):
        pass
    elif men["releve"] is None:
        blocages.append(f"MENAGE     aucun relevé de la semaine : `{instance.commande()} hebdo --menage`")
    elif m.get("vide"):
        if men["nouveaux"]:
            blocages.append(f"MENAGE     la note dit « vide », le relevé compte {men['nouveaux']} nouvel(s) expéditeur(s)")
    else:
        lot = m.get("lot")
        lv = racine / LOT_VALIDE
        valide = json.loads(lv.read_text(encoding="utf-8")) if lv.is_file() else {}
        releve_mtime = (racine / men["releve"]).stat().st_mtime
        if valide.get("lot") != lot or lv.stat().st_mtime < releve_mtime:
            blocages.append(f"MENAGE     lot {lot} : pas validé après le relevé de la semaine ({LOT_VALIDE})")
        dec = (yaml.safe_load((racine / EXPEDITEURS).read_text(encoding="utf-8")) or {}).get("decisions") or {}
        if not any(isinstance(d, dict) and d.get("lot") == lot for d in dec.values()):
            blocages.append(f"MENAGE     lot {lot} absent des décisions de {EXPEDITEURS}")
    compte = {k: sum(i.get("issue") == k for i in fm.get("issues") or []) for k in ISSUES}
    compte["passoire_ouverture"] = (fm.get("passoire") or {}).get("total")
    return blocages, reserves, compte


def ecran(r: dict) -> str:
    b, p = r["bilan"], r["passoire"]
    out = [f"🗓️ HEBDO — semaine {r['semaine']} ({date.fromisoformat(r['date']):%d/%m/%Y})"
           + ("  (note déjà écrite)" if r["deja"] else "")]
    out.append("📤 ENVOYÉS    " + (" · ".join(f"{k} {v}" for k, v in sorted(b["envoyes"].items())) or "aucun échange envoyé"))
    out.append("👁️ OFFRES     " + (" · ".join(f"{k} {v['lues']} lues/{v['go']} GO" for k, v in sorted(b["offres"].items()))
                                  or "aucune offre lue"))
    out.append("🧾 COMMANDES  " + (" · ".join(f"{k} {v}" for k, v in sorted(b["commandes"].items())) or "aucune"))
    out.append(f"🧬 À CAPITALISER {len(r['a_capitaliser'])}")
    out.append(f"💶 SIGNÉ      {r['euros']['texte']}")
    tend = " → ".join(f"{t['passoire']}" for t in r["tendance"] if t["passoire"] is not None)
    out.append(f"🪣 PASSOIRE   {p['total']} ({len(p['a_trancher'])} à trancher · {len(p['bloquees'])} bloquées)"
               + (f" · tendance {tend} → {p['total']}" if tend else " · première mesure"))
    for x in p["a_trancher"]:
        out.append(f"   · {x['id']} — {x['titre'][:60]} (décidée le {x['decided_on'] or 'jamais'})")
    for x in p["bloquees"]:
        out.append(f"   ⛓ {x['id']} ← {', '.join(x['par']) or 'blocage sans dépendance'}")
    o = r["ordre"]
    out.append(f"🧭 ORDRE      confirmé le {date.fromisoformat(o['maj']):%d/%m} (il y a {o['age']} j)")
    m = r["menage"]
    out.append("🧹 MÉNAGE     " + ("sans objet (aucune boîte branchée)" if m.get("sans_courrier") else
                                  f"pas encore relevé : `{instance.commande()} hebdo --menage`" if m["releve"] is None
                                  else f"{m['nouveaux']} nouvel(s) expéditeur(s) sur {m['messages']} messages"
                                       + (f" · prochain lot n° {m['prochain_lot']}" if m["nouveaux"] else "")))
    for e in m.get("liste") or []:
        out.append(f"   · {e['adresse']} ({e['n']}) → {e['proposition']}")
    o_ = r.get("ordinateur") or {}
    if o_.get("actif"):
        frais = o_["jours"] is not None and o_["jours"] < 7
        out.append("🖥️ ORDINATEUR " + (f"scan du {date.fromisoformat(o_['dernier']):%d/%m}" if o_["dernier"] else "jamais scanné")
                   + ("" if frais else f" — à relancer : `{instance.commande()} scan`")
                   + (f" · {o_['a_revenir']} dossier(s) à revoir → /clean-computer scan" if o_["a_revenir"] else "")
                   + ("".join(f" · ⚠️ {a}" for a in o_["alertes"])))
    if r.get("cloture"):
        out.append(f"📦 MOIS       {r['cloture']}")
    w = r["weekend"]
    ag = w["agenda"]
    out.append("🏡 WEEK-END   " + " · ".join(f"{JOURS[date.fromisoformat(d).weekday()]} {date.fromisoformat(d):%d/%m}"
                                                for d in w["jours"]))
    if "repli" in ag:
        out.append(f"   agenda : {ag['repli']}")
    else:
        for quoi in ("principal", "famille"):
            evts = ag.get(quoi)
            out.append(f"   {quoi} : " + ("agenda « Famille » introuvable (repli)" if evts is None
                                          else " · ".join(f"{e['debut'][5:16]} {e['titre']}" for e in evts) or "rien"))
    for x in w["dates"]:
        out.append(f"   {x['quand'][5:]} {x['titre']}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="③ : fichier YAML (`--aide-issues`)")
    p.add_argument("--menage", action="store_true", help="①bis : relevé des nouveaux expéditeurs (lecture seule)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--sans-agenda", action="store_true", help="ne pas lire Google (tests, hors ligne)")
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
        print(f"✅ hebdo écrit : {chemin.relative_to(racine)} ; puis `{instance.commande()} done hebdo`"
              + ("\n⚖️ ressenti « pas ok » : propose une nouvelle organisation (l'ordre de passage, la charge, ce qui "
                 "peut s'automatiser), sur son oui — l'exécution dit où ça coince" if fiches.lire(chemin)[0].get("ressenti") == "pas_ok"
                 else ""))
        return 0
    if a.menage:
        try:
            print(f"✅ relevé : {lancer_menage(racine, aujourd).relative_to(racine)}")
        except (Refus, ValueError) as e:
            print(f"⛔ {e}")
            return 1
    r = releve(racine, aujourd, not a.sans_agenda)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str) if a.json else ecran(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
