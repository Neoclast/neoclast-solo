#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo aligner <objectif>` — tout ce qui sert un objectif (CV, plateformes, supports), vérifié contre l'ADN puis réaligné.

  ① solo aligner job                  la carte, calculée sans LLM : un état par élément, avec son pourquoi
                                      (ADN, discours ou source modifiés depuis la dernière revue, PDF plus ancien que
                                      sa source, CV en ligne plus ancien que le PDF) ; écrit `_vues/alignement-job.md`
  ② l'utilisateur tranche par ligne   valider · modifier "<consigne>" · rien "<raison>", puis choisit le mode
                                      (A carte blanche jusqu'au bout · B il clique chaque « Enregistrer »)
  ③ solo aligner job --issues f.yml   la CLI écrit les décisions, puis les preuves une fois exécutées
  ④ solo done aligner [objectif]      refuse tant qu'un élément est à revoir ou qu'une décision n'a pas sa preuve

Le registre `config/objectifs.yml` est écrit par l'utilisateur (ou la session sur son accord) ; l'état des revues vit
dans `suivi/alignement.json`, écrit par la CLI seule. Le jugement de texte (ce qui change, et pourquoi) appartient à la
session, qui lit la source avant d'écrire une ligne de la carte. Aucun envoi, aucune publication.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import tracking  # noqa: E402

REGISTRE = Path("config/objectifs.yml")
OUTILS = Path("config/outils-supports.yml")          # l'instance prime ; sinon la connaissance du moteur
ETAT = Path("suivi/alignement.json")
DECISIONS = ("valider", "modifier", "rien")
TYPES = ("cv", "plateforme", "support")
ICONES = {"aligne": "✅", "a_revoir": "⚠️", "jamais": "🆕", "a_executer": "🔨", "gele": "⏸", "introuvable": "⛔"}
A_TRAITER = ("a_revoir", "jamais", "a_executer", "introuvable")
AIDE_ISSUES = """Fichier d'issues (YAML), une entrée par élément tranché :
- id: cv-intervenant
  decision: modifier          # consigne obligatoire ; preuve à ajouter une fois exécuté (même fichier, rejoué)
  consigne: "angle formation d'abord dans l'accroche"
  preuve: "Docs remplacé, PDF 2 pages relu, commit abc1234"
- id: plateforme-x
  decision: valider           # la proposition de la carte, telle quelle ; preuve une fois exécuté
  preuve: "relu en ligne après enregistrement"
  cv_depose: {cv-intervenant: AAAA-MM-JJ}   # plateformes : date de dépôt de chaque CV (ids de sa liste `cv`)
- id: support-y
  decision: rien              # raison obligatoire ; l'élément compte comme revu aujourd'hui
  raison: "déjà juste, relu le JJ/MM"
Une seule ligne fautive et rien du lot n'est écrit."""


class Refus(ValueError):
    pass


# ─────────────────────────────── lecture ───────────────────────────────

def registre(racine: Path) -> dict:
    p = racine / REGISTRE
    if not p.is_file():
        raise Refus(f"{REGISTRE} absent : le module alignement n'est pas installé (modèle : templates/config/objectifs.yml)")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def objectif(racine: Path, nom: str) -> dict:
    objs = registre(racine).get("objectifs") or {}
    if nom not in objs:
        raise Refus(f"objectif inconnu : {nom} (connus : {', '.join(objs) or 'aucun'})")
    return objs[nom] or {}


def outils(racine: Path) -> dict:
    """Les natures de support et leurs outils : `config/outils-supports.yml` de l'instance, sinon celui du moteur."""
    for p in (racine / OUTILS, ROOT / "templates" / OUTILS):
        if p.is_file():
            return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("natures") or {}
    return {}


def conseil_outil(el: dict, natures: dict) -> str | None:
    """Une ligne 💡 pour un support : nature inconnue, outil inconnu, ou outil conseillé autre que le sien. Ne bloque rien."""
    if el.get("type") != "support" or not el.get("nature"):
        return None
    liste = natures.get(el["nature"])
    if liste is None:
        return f"nature « {el['nature']} » inconnue du catalogue des outils ({OUTILS})"
    ids = {o["id"]: o for o in liste}
    conseille = next((o for o in liste if o.get("conseille")), None)
    if el.get("outil") and el["outil"] not in ids:
        return f"outil « {el['outil']} » absent du catalogue pour « {el['nature']} »" + (
            f" ; conseillé : {conseille['nom']}" if conseille else "")
    if conseille and el.get("outil") != conseille["id"]:
        return f"outil conseillé pour « {el['nature']} » : {conseille['nom']} ({conseille.get('llm', '')})".replace(" ()", "")
    return None


def lire_etat(racine: Path) -> dict:
    p = racine / ETAT
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"version": 1, "objectifs": {}, "historique": []}


def _chemin(racine: Path, rel: str) -> str:
    return rel.replace("<dossier>", instance.dossier(racine)) if "<dossier>" in rel else rel


def date_fichier(racine: Path, rel: str, aujourd: date) -> tuple[date | None, bool]:
    """(date de dernière modification, non commité ?) : git d'abord, l'heure du fichier pour un fichier hors git."""
    p = racine / rel
    if not p.exists():
        return None, False
    try:
        st = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=racine, capture_output=True, text=True,
                            check=True).stdout.strip()
        if st and not st.startswith("??"):
            return aujourd, True
        if not st:
            log = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=racine, capture_output=True,
                                 text=True, check=True).stdout.strip()
            if log:
                return date.fromisoformat(log), False
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return datetime.fromtimestamp(p.stat().st_mtime).date(), False


# ─────────────────────────────── la carte ───────────────────────────────

def _cli(racine: Path) -> str:
    return f"python3 scripts/{instance.lire(racine / 'config/instance.yml')['cli']}.py"


def _fr(d: date) -> str:
    return f"{d:%d/%m}"


def etat_element(racine: Path, obj: dict, el: dict, par_id: dict, revues: dict, aujourd: date) -> dict:
    out = {"id": el["id"], "type": el.get("type"), "libelle": el.get("libelle", el["id"]), "angle": el.get("angle", ""),
           "raisons": [], "revue": None, "decision": None}
    r = revues.get(el["id"]) or {}
    out["revue"], out["decision"] = r.get("revue"), r.get("decision")
    gele = el.get("gele") or {}
    if gele.get("jusqu_au") and date.fromisoformat(str(gele["jusqu_au"])) >= aujourd:
        out["etat"] = "gele"
        out["raisons"] = [f"gelé jusqu'au {_fr(date.fromisoformat(str(gele['jusqu_au'])))} · {gele.get('raison', '')}".rstrip(" ·")]
        return out
    for cle in ("source", "pdf"):
        if el.get(cle) and not (racine / _chemin(racine, el[cle])).exists():
            out["etat"], out["raisons"] = "introuvable", [f"{cle} introuvable : {_chemin(racine, el[cle])}"]
            return out
    if r.get("decision") in ("valider", "modifier") and not r.get("preuve"):
        out["etat"] = "a_executer"
        out["raisons"] = [f"{r['decision']} décidé le {_fr(date.fromisoformat(r['decide_le']))}, sans preuve"
                          + (f" · {r['consigne']}" if r.get("consigne") else "")]
        return out
    raisons = []
    if el.get("type") in ("cv", "support") and el.get("source") and el.get("pdf"):   # indépendant de la revue
        ds, _ = date_fichier(racine, _chemin(racine, el["source"]), aujourd)
        dp, _ = date_fichier(racine, _chemin(racine, el["pdf"]), aujourd)
        revu_apres = el["type"] == "support" and r.get("revue") and ds and ds <= date.fromisoformat(r["revue"])
        if ds and dp and ds > dp and not revu_apres:     # support : une source plus large que le PDF (un catalogue)
            raisons.append(f"PDF du {_fr(dp)} plus ancien que sa source du {_fr(ds)}")   # se tranche à la revue
    deposes = r.get("cv_depose") or {}
    for cid in el.get("cv") or []:
        cv = par_id.get(cid) or {}
        if not cv.get("pdf"):
            continue
        dp, _ = date_fichier(racine, _chemin(racine, cv["pdf"]), aujourd)
        dep = deposes.get(cid)
        if dp and (not dep or date.fromisoformat(dep) < dp):
            raisons.append(f"CV {cid} en ligne " + (f"du {_fr(date.fromisoformat(dep))}" if dep else "sans date de dépôt")
                           + f", PDF du {_fr(dp)}")
    if not r.get("revue"):
        out["etat"] = "jamais"
        out["raisons"] = ["jamais aligné"] + raisons
        return out
    revue = date.fromisoformat(r["revue"])
    suivis = [*(obj.get("adn") or []), el.get("discours") or obj.get("discours"), el.get("source")]
    for rel in dict.fromkeys(_chemin(racine, f) for f in suivis if f):
        d, brut = date_fichier(racine, rel, aujourd)
        if d and (brut or d > revue):
            raisons.append(f"{rel} " + ("modifié, non commité" if brut else f"modifié le {_fr(d)}"))
    out["etat"] = "a_revoir" if raisons else "aligne"
    out["raisons"] = raisons
    return out


def carte(racine: Path, nom: str, aujourd: date) -> list[dict]:
    obj = objectif(racine, nom)
    els = obj.get("elements") or []
    par_id = {e["id"]: e for e in els}
    revues = lire_etat(racine).get("objectifs", {}).get(nom, {})
    natures = outils(racine)
    lignes = [etat_element(racine, obj, e, par_id, revues, aujourd) for e in els]
    for l, e in zip(lignes, els):
        l["conseil"] = conseil_outil(e, natures)
    return lignes


# ─────────────────────────────── issues ───────────────────────────────

def preparer(racine: Path, nom: str, issues: list[dict], aujourd: date) -> dict:
    obj = objectif(racine, nom)
    par_id = {e["id"]: e for e in obj.get("elements") or []}
    etat = lire_etat(racine)
    revues = etat.setdefault("objectifs", {}).setdefault(nom, {})
    j = aujourd.isoformat()
    if not isinstance(issues, list) or not issues:
        raise Refus("fichier d'issues vide ou mal formé (`--aide-issues`)")
    for i in issues:
        eid, dec = i.get("id"), i.get("decision")
        el = par_id.get(eid)
        if not el:
            raise Refus(f"{eid} : élément inconnu de l'objectif {nom}")
        if dec not in DECISIONS:
            raise Refus(f"{eid} : décision « {dec} » inconnue ({' · '.join(DECISIONS)})")
        gele = el.get("gele") or {}
        if gele.get("jusqu_au") and date.fromisoformat(str(gele["jusqu_au"])) >= aujourd:
            raise Refus(f"{eid} : gelé jusqu'au {gele['jusqu_au']} ({gele.get('raison', '')}) ; dégeler dans {REGISTRE}")
        if dec == "modifier" and not str(i.get("consigne", "")).strip():
            raise Refus(f"{eid} : modifier sans consigne")
        if dec == "rien" and not str(i.get("raison", "")).strip():
            raise Refus(f"{eid} : rien sans raison")
        dep = i.get("cv_depose") or {}
        for cid, d in dep.items():
            if cid not in (el.get("cv") or []):
                raise Refus(f"{eid} : CV {cid} absent de sa liste `cv`")
            if date.fromisoformat(str(d)) > aujourd:
                raise Refus(f"{eid} : dépôt du CV {cid} daté dans le futur ({d})")
        r = dict(revues.get(eid) or {})
        r.update({"decision": dec, "decide_le": j})
        for cle in ("consigne", "raison", "preuve"):
            if str(i.get(cle, "")).strip():
                r[cle] = str(i[cle]).strip()
            else:
                r.pop(cle, None)
        if dep:
            r["cv_depose"] = {**(r.get("cv_depose") or {}), **{k: str(v) for k, v in dep.items()}}
        if dec == "rien" or r.get("preuve"):
            r["revue"] = j
        revues[eid] = r
        etat.setdefault("historique", []).append({"date": j, "objectif": nom, "id": eid, "decision": dec,
                                                  **{k: r[k] for k in ("consigne", "raison", "preuve") if k in r}})
    return etat


def appliquer(racine: Path, nom: str, issues: list[dict], aujourd: date) -> int:
    etat = preparer(racine, nom, issues, aujourd)       # refuse avant toute écriture
    p = racine / ETAT
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(p)
    return len(issues)


# ─────────────────────────────── vue et contrôle de fin ───────────────────────────────

def tableau(lignes: list[dict]) -> list[str]:
    out = ["| # | Élément | État | Pourquoi (calculé) | Revue |", "|---|---|---|---|---|"]
    for k, l in enumerate(lignes, 1):
        angle = f" · {l['angle']}" if l.get("angle") else ""
        revue = _fr(date.fromisoformat(l["revue"])) if l.get("revue") else "—"
        out.append(f"| {k} | {l['libelle']}{angle} | {ICONES[l['etat']]} | {' ; '.join(l['raisons']) or '—'} | {revue} |")
    conseils = [(k, l) for k, l in enumerate(lignes, 1) if l.get("conseil")]
    if conseils:
        out += ["", "💡 Outils (conseil, ne bloque rien) :"] + [f"- {k} · {l['libelle']} : {l['conseil']}" for k, l in conseils]
    return out


def compte(lignes: list[dict]) -> dict:
    return {e: sum(1 for l in lignes if l["etat"] == e) for e in ICONES}


def ecran(nom: str, lignes: list[dict], aujourd: date) -> str:
    c = compte(lignes)
    tete = [f"🧭 ALIGNER — {nom} · {aujourd:%d/%m/%Y}",
            f"📋 {len(lignes)} éléments · " + " · ".join(f"{ICONES[e]} {n}" for e, n in c.items() if n), ""]
    return "\n".join(tete + tableau(lignes))


def ecrire_vue(racine: Path, nom: str, lignes: list[dict], aujourd: date) -> Path:
    p = racine / f"_vues/alignement-{nom}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    corps = [f"# 🧭 Alignement — {nom}", "",
             f"> **VUE GÉNÉRÉE, ne pas éditer.** Registre : `{REGISTRE}` · revues : `{ETAT}` · "
             f"outil : `{_cli(racine)} aligner {nom}` · calculée le {aujourd:%d/%m/%Y}.", "", *tableau(lignes), ""]
    p.write_text("\n".join(corps), encoding="utf-8")
    return p


def verifier(racine: Path, aujourd: date, objectif: str | None = None) -> tuple[list[str], list[str], dict]:
    """`done aligner [objectif]` : (blocages, réserves, chiffres) sur un objectif, ou sur tous ceux qui ont des éléments.
    Chaque objectif se ferme à son rythme : en ouvrir un nouveau ne rouvre pas celui qui est fini."""
    blocages, reserves = [], []
    total = {"elements": 0, "alignes": 0, "geles": 0, "tranches_du_jour": 0}
    j = aujourd.isoformat()
    objs = registre(racine).get("objectifs") or {}
    if objectif is not None and objectif not in objs:
        raise Refus(f"objectif inconnu : {objectif} (connus : {', '.join(objs) or 'aucun'})")
    for nom, obj in objs.items():
        if objectif is not None and nom != objectif:
            continue
        if not (obj or {}).get("elements"):
            continue
        for l in carte(racine, nom, aujourd):
            total["elements"] += 1
            if l["etat"] == "aligne":
                total["alignes"] += 1
            elif l["etat"] == "gele":
                total["geles"] += 1
                reserves.append(f"{nom} · {l['id']} {l['raisons'][0]}")
            else:
                blocages.append(f"{l['etat'].upper():<11} {nom} · {l['id']} · {' ; '.join(l['raisons'])}")
        revues = lire_etat(racine).get("objectifs", {}).get(nom, {})
        total["tranches_du_jour"] += sum(1 for r in revues.values() if r.get("decide_le") == j)
    return blocages, reserves, total


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("objectif", nargs="?", help="job · clients · offre … (clés de config/objectifs.yml)")
    p.add_argument("--issues", type=Path, help="③ : fichier d'issues (YAML, `--aide-issues`)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if not a.objectif:
            objs = registre(racine).get("objectifs") or {}
            for nom, obj in objs.items():
                print(f"- {nom} · {(obj or {}).get('libelle', '')} · {len((obj or {}).get('elements') or [])} éléments")
            return 0
        if a.issues:
            n = appliquer(racine, a.objectif, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or [], aujourd)
            print(f"✅ {n} issue(s) écrite(s) dans {ETAT} ; relancer `{instance.commande()} aligner {a.objectif}` "
                  f"puis `{instance.commande()} done aligner`")
            return 0
        lignes = carte(racine, a.objectif, aujourd)
    except Refus as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    ecrire_vue(racine, a.objectif, lignes, aujourd)
    print(json.dumps(lignes, ensure_ascii=False, indent=1) if a.json else ecran(a.objectif, lignes, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
