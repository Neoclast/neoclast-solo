#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "google-api-python-client>=2", "pysocks>=1.7", "google-auth>=2"]
# ///
"""`solo soir` — fermer la journée : journal écrit, statuts à jour (spec migration/05-soir.md).

  ① solo soir                     relecture sans LLM : les 3 priorités du matin et ce qui les a touchées (commits,
                                  journal), les revues dues, les commandes du jour, ce qui attend un envoi, les textes
                                  à capitaliser, l'agenda de demain
  ② l'utilisateur dit trois choses  ce qui a avancé · ce qui a bloqué · demain, d'abord
  ③ solo soir --issues f.yml      la CLI écrit une issue par priorité et par revue due, et `journal/soir/AAAA-MM-JJ.md`
  ④ solo done soir                refuse s'il reste une priorité ou une revue due sans issue

La ligne « demain, d'abord » devient la première candidate du `/morning-routine` suivant (`brief.candidates`, rang 0).
Format du fichier : `--aide-issues`. Aucun envoi, aucune écriture hors `etat.json` et `journal/soir/`.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402
import progres  # noqa: E402

JOURNAL = Path("journal/soir")
ROUTINE = Path("journal/routine.md")
BRIEF = Path("_vues/brief-du-jour.md")
ISSUES = ("avancee", "reporter", "bloquer", "clore")
AIDE_ISSUES = """Fichier YAML : les trois lignes de l'utilisateur (mot pour mot), puis une issue par priorité du matin et par revue due.

avance: "ce qui a avancé aujourd'hui"
bloque: "ce qui a bloqué, et pourquoi"
demain: "demain, d'abord : …"          # première candidate du /morning-routine suivant
issues:
  - id: ACT-OFFRE-ATELIERS           # une action d'etat.json, ou une priorité du matin (file#103, SORTANT…)
    issue: reporter                    # date > aujourd'hui et raison
    date: 2026-11-03
    raison: "journée prise par un rendez-vous"
  - id: ACT-PROJET-SITE
    issue: avancee                     # preuve ; une revue due exige aussi `date` (la prochaine revue)
    preuve: "maquette V1 relue avec Sam"
    date: 2026-11-04
  - id: ACT-PROJET-TRANSFERT
    issue: bloquer                     # action d'etat.json dont elle dépend, date de revue, raison
    action: ACT-PROJET-SITE
    date: 2026-11-06
    raison: "le site d'abord"
  - id: file#103
    issue: clore                       # preuve
    preuve: "LegalPlace : rien à payer, réponse classée"
  - id: …
    issue: reporter
    assume: true                       # deuxième report d'affilée sans fait nouveau : seulement si l'utilisateur l'a dit
"""


class Refus(Exception):
    pass


def lire_etat(racine: Path) -> dict:
    return json.loads((racine / tracking.STATE).read_text(encoding="utf-8"))


def lire_journal(racine: Path, jour: date) -> dict | None:
    p = racine / JOURNAL / f"{jour.isoformat()}.md"
    return fiches.lire(p)[0] if p.is_file() else None


def priorites(racine: Path, aujourd: date) -> tuple[list[dict], str | None]:
    """Les priorités choisies au `/morning-routine` d'aujourd'hui : [{id, titre}], ou une réserve."""
    p = racine / BRIEF
    if not p.is_file():
        return [], "aucun brief : pas de /morning-routine aujourd'hui"
    fm = fiches.lire(p)[0]
    if str(fm.get("date")) != aujourd.isoformat():
        return [], f"brief du {fm.get('date')} : pas de /morning-routine aujourd'hui"
    titres = {c["id"]: c["titre"] for c in fm.get("candidates") or []}
    return [{"id": i, "titre": titres.get(i, i)} for i in fm.get("priorites") or []], None


def revues_dues(etat: dict, aujourd: date) -> list[dict]:
    return [a for a in etat["actions"] if a["status"] not in tracking.TERMINAL and a["status"] != "bloquee"
            and (a.get("review") or {}).get("date") and date.fromisoformat(a["review"]["date"]) <= aujourd]


def touches(racine: Path, ident: str, aujourd: date) -> list[str]:
    """Ce qui a touché une priorité aujourd'hui : commits qui la citent, lignes du journal du jour."""
    out = []
    try:
        log = subprocess.run(["git", "-C", str(racine), "log", f"--since={aujourd.isoformat()} 00:00", "--fixed-strings",
                              f"--grep={ident}", "--format=%h %s"], capture_output=True, text=True, check=True).stdout
        out += [f"commit {l[:90]}" for l in log.splitlines()]
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    r = racine / ROUTINE
    if r.is_file():
        out += [f"journal {l.strip()[:90]}" for l in r.read_text(encoding="utf-8").splitlines()
                if aujourd.isoformat() in l and ident in l and not l.startswith("| MATIN")]   # le matin les cite, il ne les avance pas
    return out


def commandes_du_jour(racine: Path, aujourd: date) -> list[str]:
    r = racine / ROUTINE
    if not r.is_file():
        return []
    return [l.split("|")[1].strip() for l in r.read_text(encoding="utf-8").splitlines()
            if l.startswith("|") and aujourd.isoformat() in l and len(l.split("|")) > 2]


def agenda_demain(racine: Path, aujourd: date, src: dict | None) -> dict:
    if src is None:                     # agenda seul (pas les 24 h de Gmail que lit le brief) : demain 00 h → après-demain 12 h
        src = {"agenda": {}}
        try:
            import brief
            from datetime import datetime, time
            comptes = yaml.safe_load((racine / "config/comptes.yml").read_text(encoding="utf-8"))["comptes"]
            tz = datetime.now().astimezone().tzinfo
            debut = datetime.combine(aujourd + timedelta(days=1), time(0), tz)
            fin = datetime.combine(aujourd + timedelta(days=2), time(12), tz)
            for compte, quoi in (("pro", "pro"), ("perso", "famille")):
                if not (comptes.get(compte) or {}).get("adresse"):   # 05/12 : une instance sans boîte pro (recherche d'emploi)
                    continue
                adresse = comptes[compte]["adresse"]
                jeton = Path.home() / ".google_workspace_mcp/credentials" / f"{adresse}.json"
                if jeton.exists():
                    g = brief.Google(adresse, jeton)
                    if g.agenda_permis():
                        src["agenda"][quoi] = [brief._evt(e) for e in g.evenements("primary", debut, fin)]
        except Exception as e:                                    # lecture Google indisponible : repli dit, jamais zéro
            return {"repli": f"agenda non lu ({type(e).__name__})"}
    ag = src.get("agenda") or {}
    evts = [e for quoi in ("pro", "famille") for e in (ag.get(quoi) or [])]
    if not any(ag.get(q) is not None for q in ("pro", "famille")):
        return {"repli": "agenda non lu"}
    return {"evenements": sorted(evts, key=lambda e: e.get("debut", ""))[:3]}


def releve(racine: Path, aujourd: date, src: dict | None = None) -> dict:
    etat = lire_etat(racine)
    prio, reserve = priorites(racine, aujourd)
    ctl = fiches.controler(racine)
    return {
        "date": aujourd.isoformat(), "reserve": reserve,
        "priorites": [{**p, "touches": touches(racine, p["id"], aujourd)} for p in prio],
        "revues_dues": [{"id": a["id"], "titre": a["title"], "revue": a["review"]["date"]} for a in revues_dues(etat, aujourd)],
        "commandes": commandes_du_jour(racine, aujourd),
        "a_envoyer": [l["id"] for l in etat["liaisons"] if l["status"] == "en_cours"]
                     + [r for r, fm in fiches.fiches(racine) if fm.get("type") == "echange" and fm.get("statut") == "brouillon"],
        "a_capitaliser": ctl.get("échange envoyé sans capitalisation", []),
        "demain": agenda_demain(racine, aujourd, src),
        "deja": lire_journal(racine, aujourd) is not None,
        "essais": progres.echus(racine, aujourd),             # lot 2 (19/12) : une question par essai échu
    }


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


def reports_precedents(racine: Path, ident: str, aujourd: date) -> bool:
    """Le soir précédent (jusqu'à 4 jours en arrière) a-t-il déjà reporté cette ligne ?"""
    for k in range(1, 5):
        fm = lire_journal(racine, aujourd - timedelta(days=k))
        if fm is not None:
            return any(i.get("id") == ident and i.get("issue") == "reporter" for i in fm.get("issues") or [])
    return False


def preparer(racine: Path, donnees: dict, aujourd: date, avec_brief: bool = True) -> tuple[dict, dict]:
    """Tout contrôler avant d'écrire : (frontmatter du journal, état candidat). Le moindre refus = rien n'est écrit."""
    for cle in ("avance", "bloque", "demain"):
        if not str(donnees.get(cle) or "").strip():
            raise Refus(f"la ligne `{cle}` de {instance.prenom()} manque (trois lignes, mot pour mot)")
    candidat = deepcopy(lire_etat(racine))
    actions = {a["id"]: a for a in candidat["actions"]}
    prio = [p["id"] for p in priorites(racine, aujourd)[0]] if avec_brief else []
    j, vues, ecrites = aujourd.isoformat(), set(), []
    for e in donnees.get("issues") or []:
        ident, i = str(e.get("id") or ""), e.get("issue")
        if i not in ISSUES:
            raise Refus(f"{ident or '?'} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
        if ident in vues:
            raise Refus(f"{ident} : deux issues pour la même ligne")
        vues.add(ident)
        a = actions.get(ident)
        if a is None and ident not in prio:
            raise Refus(f"{ident} : ni action d'etat.json, ni priorité du matin")
        due = a is not None and (a.get("review") or {}).get("date") and date.fromisoformat(a["review"]["date"]) <= aujourd
        ligne = {"id": ident, "issue": i}
        if i == "avancee":
            ligne["preuve"] = _texte(e, "preuve")
            if due:
                ligne["date"] = _date_future(e, aujourd)
                a["review"] = {**a["review"], "date": ligne["date"]}
        elif i == "reporter":
            ligne["date"], ligne["raison"] = _date_future(e, aujourd), _texte(e, "raison")
            if reports_precedents(racine, ident, aujourd) and not e.get("assume"):
                raise Refus(f"{ident} : deuxième report d'affilée sans fait nouveau — avancer, bloquer, clore, "
                            f"ou `assume: true` si {instance.prenom()} l'a dit")
            ligne["assume"] = bool(e.get("assume"))
            if a is not None:
                a["review"] = {**a.get("review", {}), "date": ligne["date"]}
        elif i == "bloquer":
            dep = str(e.get("action") or "")
            if a is None or dep not in actions or dep == ident:
                raise Refus(f"{ident} : bloquer exige une action d'etat.json et `action:` = une autre action d'etat.json")
            ligne.update(action=dep, date=_date_future(e, aujourd), raison=_texte(e, "raison"))
            a["status"] = "bloquee"
            if dep not in [d.get("action_id") for d in a.get("dependencies", [])]:
                a["dependencies"] = a.get("dependencies", []) + [{"action_id": dep, "requirement": "terminee"}]
            a["review"] = {**a.get("review", {}), "date": ligne["date"]}
        else:   # clore
            ligne["preuve"] = _texte(e, "preuve")
            if a is not None:
                a["status"] = "terminee"
                # journal/ est gitignoré : la preuve pointe la source de l'action (versionnée), le texte va au next_step
                ref = a.get("source") if a.get("source") and (racine / str(a["source"])).is_file() else str(tracking.STATE)
                a["evidence"] = a.get("evidence", []) + [{"kind": "soir", "reference": ref,
                                                          "verified_at": j, "verified_by": instance.prenom().lower()}]
                a["next_step"] = f"Close au soir du {j} : {ligne['preuve']}"
        ecrites.append(ligne)
    manquantes = [p for p in prio if p not in vues] + [a["id"] for a in revues_dues(candidat, aujourd) if a["id"] not in vues]
    if manquantes:
        raise Refus("sans issue : " + ", ".join(dict.fromkeys(manquantes)))
    fm = {"type": "soir", "date": j, "avance": str(donnees["avance"]).strip(), "bloque": str(donnees["bloque"]).strip(),
          "demain": str(donnees["demain"]).strip(), "issues": ecrites}
    return fm, candidat


def _corps(fm: dict) -> str:
    l = [f"# Soir du {fm['date']}", "", f"- ✅ Avancé : {fm['avance']}", f"- ⛔ Bloqué : {fm['bloque']}",
         f"- ▶ Demain, d'abord : {fm['demain']}", "", "## Issues", ""]
    for i in fm["issues"]:
        detail = " · ".join(f"{k} {v}" for k, v in i.items() if k not in ("id", "issue") and v not in (None, False, ""))
        l.append(f"- {i['id']} : {i['issue']}" + (f" ({detail})" if detail else ""))
    return "\n".join(l) + "\n"


def appliquer(racine: Path, donnees: dict, aujourd: date, avec_brief: bool = True) -> Path:
    chemin = racine / JOURNAL / f"{aujourd.isoformat()}.md"
    with tracking.writer(racine):
        fm, candidat = preparer(racine, donnees, aujourd, avec_brief)
        avant = chemin.read_text(encoding="utf-8") if chemin.is_file() else None
        chemin.parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(chemin, "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000)
                              + "---\n" + _corps(fm))
        try:
            if candidat != lire_etat(racine):
                tracking.save(racine, candidat, aujourd)  # la preuve « clore » pointe le journal : il existe déjà
        except tracking.Invalid:
            if avant is None:
                chemin.unlink()
            else:
                tracking.atomic_write(chemin, avant)
            raise
    return chemin


# ─────────────────────────────── contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done soir` (spec Q3 A) : (blocages, réserves, chiffres)."""
    fm = lire_journal(racine, aujourd)
    blocages, reserves = [], []
    if fm is None:
        return [f"JOURNAL    {JOURNAL}/{aujourd.isoformat()}.md absent : `{instance.commande()} soir --issues`"], [], {}
    for cle in ("avance", "bloque", "demain"):
        if not str(fm.get(cle) or "").strip():
            blocages.append(f"JOURNAL    ligne `{cle}` vide")
    faites = {i.get("id") for i in fm.get("issues") or []}
    prio, reserve = priorites(racine, aujourd)
    if reserve:
        reserves.append(reserve)
    for p in prio:
        if p["id"] not in faites:
            blocages.append(f"PRIORITE   {p['id']} : priorité du matin sans issue")
    etat = lire_etat(racine)
    for a in revues_dues(etat, aujourd):
        blocages.append(f"REVUE      {a['id']} : revue due le {a['review']['date']}, sans nouvelle date ni issue")
    for i in fm.get("issues") or []:
        if i.get("issue") == "avancee" and not i.get("preuve"):
            blocages.append(f"PREUVE     {i['id']} : « avancée » sans preuve")
    compte = {k: sum(i.get("issue") == k for i in fm.get("issues") or []) for k in ISSUES}
    return blocages, reserves, compte


def ecran(r: dict) -> str:
    out = [f"🌙 SOIR — {date.fromisoformat(r['date']):%d/%m/%Y}" + ("  (journal déjà écrit aujourd'hui)" if r["deja"] else "")]
    if r["reserve"]:
        out.append(f"🎯 PRIORITÉS  {r['reserve']}")
    for p in r["priorites"]:
        out.append(f"🎯 {p['id']} — {p['titre'][:60]} : " + (f"{len(p['touches'])} trace(s) · {p['touches'][0]}" if p["touches"]
                                                            else "aucune trace aujourd'hui"))
    out.append(f"⏰ REVUES DUES {len(r['revues_dues'])}" + (" : " + ", ".join(x["id"] for x in r["revues_dues"]) if r["revues_dues"] else ""))
    out.append(f"🧾 COMMANDES  {', '.join(dict.fromkeys(r['commandes'])) or 'aucune'}")
    out.append(f"✉️ À ENVOYER  {len(r['a_envoyer'])}" + (" : " + ", ".join(r["a_envoyer"][:4]) if r["a_envoyer"] else ""))
    out.append(f"🧬 À CAPITALISER {len(r['a_capitaliser'])}")
    out += [f"🧪 ESSAI       {e['skill']} n°{e['n']} — « {e['idee']} » a-t-il tenu ton critère ({e['critere']}) ? "
            f"✅ / ❌ / pas encore" for e in r.get("essais") or []]
    d = r["demain"]
    out.append("📅 DEMAIN     " + (d["repli"] if "repli" in d else " · ".join(f"{e['debut'][11:16] or 'jour'} {e['titre']}"
                                                                             for e in d["evenements"]) or "rien à l'agenda"))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="③ : fichier YAML (`--aide-issues`)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--sans-agenda", action="store_true", help="ne pas lire Google (tests, hors ligne)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    if a.issues:
        try:
            chemin = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
        except (Refus, fiches.Refus, tracking.Invalid) as e:
            print(f"⛔ rien n'est écrit : {e}")
            return 1
        print(f"✅ soir écrit : {chemin.relative_to(racine)} ; puis `{instance.commande()} done soir`")
        return 0
    r = releve(racine, aujourd, {"agenda": {}} if a.sans_agenda else None)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str) if a.json else ecran(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
