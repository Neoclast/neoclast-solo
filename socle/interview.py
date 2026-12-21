#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo interview` — l'interview de l'utilisateur qui nourrit son ADN (spec migration/05-interview.md, Q1-Q5 = A).

  ① solo interview                  relevé sans LLM : questions candidates, classées — propositions en attente de GO
                                    (inbox, convictions non reportées), chiffres dits dans les textes envoyés mais absents
                                    de faits.md, fichiers de l'ADN non relus depuis 60 jours, lots de la Phase 6
  ② la session pose 5 questions     une à la fois (~10 min), réponses gardées mot pour mot ; « je passe » est une réponse
  ③ la session propose              AVANT → APRÈS pour chaque réponse utile (snippets : longue ET courte)
  ④ l'utilisateur tranche une fois  appliquer · refuser · plus_tard (avec date)
  ⑤ solo interview --issues f       la CLI écrit <dossier du protagoniste>/entretiens/<jour>.md et applique les seules propositions
                                    « appliquer », chacune contrôlée avant la moindre écriture (`--aide-issues`)
  ⑥ solo done interview             refuse une réponse ou une proposition sans issue, une proposition appliquée absente
                                    de sa cible, une version longue sans sa courte, un « plus tard » sans date

Rien ne s'écrit dans l'ADN sans « appliquer » (décision de l'utilisateur). Les réponses sont gardées verbatim, jamais reformulées.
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

def P(racine: Path, sous: str) -> Path:
    """Un chemin du dossier du protagoniste (`config/instance.yml` § protagoniste.dossier), relatif à la racine."""
    return Path(instance.dossier(racine)) / sous


ENTRETIENS, INBOX, CONVICTIONS = "entretiens", "matiere/inbox.md", "matiere/convictions"
MANIFESTE, SNIPPETS = "manifeste/manifeste.md", "manifeste/snippets.md"
CONFIG = Path("config/interview.yml")
EN_ATTENTE = re.compile(r"(?i)en attente du GO|proposé, en attente")
ISSUES = ("appliquer", "refuser", "plus_tard")
AIDE_ISSUES = """Fichier YAML : la séance (réponses mot pour mot) et la réponse unique de l'utilisateur sur les propositions.

questions:
  - cle: inbox-2026-10-28               # clé de l'écran (ou libre pour une relance)
    question: "…"
    autres_cles: [conviction-…]         # facultatif : candidates couvertes par la même réponse (ne reviennent plus)
    reponse: "…"                        # mot pour mot ; ou `passe: true` (la question revient dans 30 jours)
    propositions:                       # 0 à n ; chacune une issue
      - cible: 10-<prénom>/manifeste/manifeste.md
        avant: "texte exact, présent une seule fois"   # remplacé par `apres`
        apres: "…"
        issue: appliquer                # appliquer · refuser · plus_tard (+ date: AAAA-MM-JJ)
      - cible: 10-<prénom>/manifeste/snippets.md
        section: "## Accroche"          # snippets : une proposition « longue » exige sa « courte », même section, même issue
        version: longue
        ajout_apres: "ligne exacte"     # au lieu de `avant` : insère `apres` après cette ligne
        apres: "…"
        issue: appliquer
lot: ventures                           # facultatif : le lot de la Phase 6 servi par cette séance (config/interview.yml)
"""


class Refus(Exception):
    pass


# ─────────────────────────────── séances passées ───────────────────────────────

def fichiers_du_jour(racine: Path, aujourd: date) -> list[Path]:
    """Plusieurs séances par jour depuis le 02/11/2026 (décision de l'utilisateur) : `<jour>.md`, puis `<jour>-2.md`, `<jour>-3.md`…"""
    j = aujourd.isoformat()
    d = racine / P(racine, ENTRETIENS)
    return sorted((p for p in d.glob(f"{j}*.md") if re.fullmatch(rf"{j}(-\d+)?\.md", p.name)),
                  key=lambda p: int(p.stem[11:] or 1)) if d.is_dir() else []


def seances(racine: Path) -> list[dict]:
    return [fiches.lire(p)[0] for p in sorted((racine / P(racine, ENTRETIENS)).glob("????-??-??*.md"))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}(-\d+)?\.md", p.name)]


def deja_posees(racine: Path, aujourd: date) -> set[str]:
    """Clés à ne pas reposer : répondues ; passées depuis moins de 30 jours ; reportées jusqu'à une date future."""
    out = set()
    for s in seances(racine):
        jour = date.fromisoformat(str(s["date"]))
        for q in s.get("questions") or []:
            out |= set(q.get("autres_cles") or [])           # une réponse qui couvre plusieurs candidates (31/10)
            if q.get("passe"):
                if (aujourd - jour).days < 30:
                    out.add(q["cle"])
            elif any(p.get("issue") == "plus_tard" and str(p.get("date")) > aujourd.isoformat()
                     for p in q.get("propositions") or []):
                out.add(q["cle"])
            elif not any(p.get("issue") == "plus_tard" for p in q.get("propositions") or []):
                out.add(q["cle"])
    return out


def lots_faits(racine: Path) -> set[str]:
    return {str(s["lot"]) for s in seances(racine) if s.get("lot")}


# ─────────────────────────────── ① les questions candidates ───────────────────────────────

def _git_date(racine: Path, rel: str) -> date | None:
    r = subprocess.run(["git", "-C", str(racine), "log", "-1", "--format=%as", "--", rel], capture_output=True, text=True)
    return date.fromisoformat(r.stdout.strip()) if r.stdout.strip() else None


def attentes_go(racine: Path) -> list[dict]:
    out = []
    p = racine / P(racine, INBOX)
    for l in (p.read_text(encoding="utf-8").splitlines() if p.is_file() else []):
        if l.startswith("- ") and EN_ATTENTE.search(l):
            m = re.search(r"(\d{2})/(\d{2})/(\d{4})", l)
            cle = f"inbox-{m[3]}-{m[2]}-{m[1]}" if m else f"inbox-{abs(hash(l)) % 10**6}"
            titre = re.sub(r"\*\*|`", "", l[2:]).split(" : ")[0][:110]
            out.append({"cle": cle, "rang": 1, "source": str(P(racine, INBOX)),
                        "question": f"Proposition en attente de ton GO — {titre} : on l'applique, on la corrige, ou non ?"})
    manifeste = (racine / P(racine, MANIFESTE)).read_text(encoding="utf-8") if (racine / P(racine, MANIFESTE)).is_file() else ""
    for c in sorted((racine / P(racine, CONVICTIONS)).glob("????-??-??-*.md")):        # jamais le README du dossier
        if c.stem not in manifeste:
            out.append({"cle": f"conviction-{c.stem}", "rang": 1, "source": str(c.relative_to(racine)),
                        "question": f"La conviction « {c.stem[11:].replace('-', ' ')} » n'est pas reportée au manifeste : "
                                    "elle y a sa place, ou elle reste de la matière ?"})
    return out


def chiffres_manquants(racine: Path, aujourd: date, linter=None) -> list[dict]:
    """Chiffres de textes envoyés que le lint refuserait aujourd'hui (absents de faits.md et du catalogue)."""
    if linter is None:
        import lint
        cfg = lint.charger(racine)
        linter = lambda p: lint.verifier(racine, p, cfg, aujourd)                        # noqa: E731
    vus: dict[str, str] = {}
    for rel, fm in fiches.fiches(racine):
        if fm.get("type") != "echange" or fm.get("statut") != "envoye":
            continue
        try:
            r = linter(racine / rel)
        except Exception:                                    # un échange illisible ne bloque pas le relevé
            continue
        for e in r.get("echecs") or []:
            if e.get("critere") == "CHIFFRE_NON_VALIDE":
                m = re.search(r"« (.+?) »", e.get("raison", ""))
                if m:
                    vus.setdefault(m[1], rel)
    return [{"cle": f"chiffre-{re.sub(r'[^0-9a-z]+', '-', k.lower()).strip('-')}", "rang": 2, "source": rel,
             "question": f"Tu as écrit « {k} » ({rel}) : c'est un fait à valider dans faits.md (avec sa source), ou on ne "
                         "l'écrit plus ?"} for k, rel in vus.items()]


def anciens(racine: Path, aujourd: date, cfg: dict) -> list[dict]:
    out = []
    for motif in cfg.get("relire") or []:
        for p in sorted(racine.glob(motif)):
            rel = str(p.relative_to(racine))
            d = _git_date(racine, rel)
            if d and (aujourd - d).days > int(cfg.get("relire_jours", 60)):
                out.append({"cle": f"relire-{rel}", "rang": 3, "source": rel,
                            "question": f"{rel} n'a pas bougé depuis le {d:%d/%m} : qu'est-ce qui n'y est plus vrai, "
                                        "ou qui manque ?"})
    return out


def lots(racine: Path, cfg: dict) -> list[dict]:
    faits = lots_faits(racine)
    out = []
    for lot in cfg.get("phase6") or []:
        if lot["id"] in faits:
            continue
        for i, q in enumerate(lot["questions"], 1):
            out.append({"cle": f"lot-{lot['id']}-{i}", "rang": 4, "source": f"Phase 6 · {lot['titre']}", "lot": lot["id"],
                        "question": q})
    return out


def _trous_pitchs(racine: Path) -> list[dict]:
    """Rang 0 (21/11/2026) : les questions des personas que les pitchs existants attendent (`solo promoter`), en tête."""
    try:
        import promoter
    except ImportError:                                      # moteur sans le module discours : rien à poser
        return []
    return promoter.trous_interview(racine)


def releve(racine: Path, aujourd: date, linter=None, avec_lint: bool = True) -> dict:
    cfg = yaml.safe_load((racine / CONFIG).read_text(encoding="utf-8"))
    exclues = deja_posees(racine, aujourd)
    cands = (_trous_pitchs(racine) + attentes_go(racine) + (chiffres_manquants(racine, aujourd, linter) if avec_lint else [])
             + anciens(racine, aujourd, cfg) + lots(racine, cfg))
    cands = [c for c in cands if c["cle"] not in exclues]
    return {"date": aujourd.isoformat(), "deja": bool(fichiers_du_jour(racine, aujourd)),
            "candidates": sorted(cands, key=lambda c: c["rang"]), "par_rang": {r: sum(c["rang"] == r for c in cands)
                                                                               for r in (0, 1, 2, 3, 4)}}


# ─────────────────────────────── ⑤ écriture ───────────────────────────────

def _texte(v) -> str:
    return str(v or "").strip()


def preparer(racine: Path, donnees: dict, aujourd: date) -> tuple[dict, dict[str, str]]:
    """Tout contrôler avant d'écrire : (frontmatter de la séance, {cible: nouveau texte})."""
    qs = donnees.get("questions") or []
    if not qs:
        raise Refus("aucune question dans la séance")
    cibles: dict[str, str] = {}
    cfg = yaml.safe_load((racine / CONFIG).read_text(encoding="utf-8"))
    if donnees.get("lot") and donnees["lot"] not in {l["id"] for l in cfg.get("phase6") or []}:
        raise Refus(f"lot inconnu : {donnees['lot']!r}")
    j = aujourd.isoformat()
    for q in qs:
        cle = _texte(q.get("cle"))
        if not cle or not _texte(q.get("question")):
            raise Refus("chaque question porte `cle` et `question`")
        if q.get("passe") is True:
            if q.get("propositions"):
                raise Refus(f"{cle} : « je passe » et des propositions à la fois")
            continue
        if not _texte(q.get("reponse")):
            raise Refus(f"{cle} : sans `reponse` (mot pour mot) ni `passe: true`")
        paires: dict[tuple[str, str], dict[str, str]] = {}
        for p in q.get("propositions") or []:
            cible, issue = _texte(p.get("cible")), p.get("issue")
            if issue not in ISSUES:
                raise Refus(f"{cle} : proposition sur {cible or '?'} sans issue ({' · '.join(ISSUES)})")
            if not cible.startswith(f"{instance.dossier(racine)}/") and not cible.startswith(("20-ventures/", "40-catalogue/", "50-cibles/",
                                                                              "00-boussole/", "famille/", "60-strategie/discours/")):
                raise Refus(f"{cle} : cible hors de l'ADN et des fiches ({cible})")
            if not (racine / cible).is_file():
                raise Refus(f"{cle} : {cible} introuvable")
            if cible in ("00-boussole/cap.md", "00-boussole/priorites.md"):   # C-068 A5 (17/12) : une seule porte d'écriture
                raise Refus(f"{cle} : {cible} s'écrit par /focus-board (contrôle et historique) — l'interview prépare : "
                            "garde sa réponse, puis propose `boussole --issues` avec ses mots, AVANT → APRÈS")
            if not _texte(p.get("apres")):
                raise Refus(f"{cle} : proposition sur {cible} sans `apres`")
            if issue == "plus_tard":
                d = _texte(p.get("date"))
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or d <= j:
                    raise Refus(f"{cle} : plus_tard exige une date future")
            if cible == str(P(racine, SNIPPETS)):
                v, sec = p.get("version"), _texte(p.get("section"))
                if v not in ("longue", "courte") or not sec:
                    raise Refus(f"{cle} : snippets exige `section` et `version: longue|courte` (sync long ⇄ court)")
                paires.setdefault((sec, issue), {})[v] = cible
            if issue != "appliquer":
                continue
            texte = cibles.get(cible, (racine / cible).read_text(encoding="utf-8"))
            avant, ancre, apres = p.get("avant"), p.get("ajout_apres"), str(p["apres"])
            if avant:
                if texte.count(avant) != 1:
                    raise Refus(f"{cle} : `avant` présent {texte.count(avant)} fois dans {cible} (une seule attendue)")
                texte = texte.replace(avant, apres, 1)
            elif ancre:
                lignes = texte.split("\n")
                idx = [i for i, l in enumerate(lignes) if l == ancre]
                if len(idx) != 1:
                    raise Refus(f"{cle} : `ajout_apres` trouvé {len(idx)} fois dans {cible} (une seule attendue)")
                texte = "\n".join(lignes[:idx[0] + 1] + apres.split("\n") + lignes[idx[0] + 1:])
            else:
                raise Refus(f"{cle} : proposition appliquée sans `avant` ni `ajout_apres`")
            cibles[cible] = texte
        for (sec, issue), vs in paires.items():
            if set(vs) != {"longue", "courte"}:
                raise Refus(f"{cle} : snippets « {sec} » ({issue}) : la version {'courte' if 'longue' in vs else 'longue'} "
                            "manque (sync long ⇄ court)")
    fm = {"type": "entretien", "date": j, "questions": [
        {k: v for k, v in q.items() if k in ("cle", "autres_cles", "question", "reponse", "passe")}
        | {"propositions": [{k: v for k, v in p.items() if k in ("cible", "section", "version", "issue", "date", "apres")}
                            for p in q.get("propositions") or []]} for q in qs]}
    if donnees.get("lot"):
        fm["lot"] = donnees["lot"]
    return fm, cibles


def _corps(fm: dict) -> str:
    l = [f"# Interview du {date.fromisoformat(fm['date']):%d/%m/%Y}" + (f" — lot {fm['lot']}" if fm.get("lot") else ""), ""]
    for i, q in enumerate(fm["questions"], 1):
        l += [f"## {i}. {q['question']}", ""]
        l += ["> (je passe)" if q.get("passe") else "> " + str(q["reponse"]).replace("\n", "\n> "), ""]
        for p in q.get("propositions") or []:
            l.append(f"- {p['issue']}{' (' + str(p['date']) + ')' if p.get('date') else ''} → {p['cible']}"
                     + (f" · {p['section']} ({p['version']})" if p.get("section") else ""))
        l.append("")
    return "\n".join(l)


def appliquer(racine: Path, donnees: dict, aujourd: date) -> Path:
    n = len(fichiers_du_jour(racine, aujourd))
    chemin = racine / P(racine, ENTRETIENS) / (f"{aujourd.isoformat()}.md" if not n else f"{aujourd.isoformat()}-{n + 1}.md")
    with tracking.writer(racine):
        fm, cibles = preparer(racine, donnees, aujourd)
        for cible, texte in cibles.items():
            tracking.atomic_write(racine / cible, texte)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(chemin, "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000)
                              + "---\n" + _corps(fm))
    return chemin


# ─────────────────────────────── ⑥ contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """La dernière séance du jour : les précédentes ont passé leur propre contrôle, et un texte qu'elles ont appliqué
    peut avoir été réécrit depuis avec le GO de l'utilisateur."""
    fichiers = fichiers_du_jour(racine, aujourd)
    if not fichiers:
        return [f"SEANCE     {P(racine, ENTRETIENS)}/{aujourd.isoformat()}.md absente : `{instance.commande()} interview --issues`"], [], {}
    blocages, reserves = [], []
    c = {"questions": 0, "passees": 0, "appliquees": 0, "refusees": 0, "plus_tard": 0}
    _verifier_seance(racine, fiches.lire(fichiers[-1])[0], blocages, c)
    if c["questions"] < 5:
        reserves.append(f"{fichiers[-1].name} : {c['questions']} question(s) sur 5")
    return blocages, reserves, c


def _verifier_seance(racine: Path, fm: dict, blocages: list[str], c: dict) -> None:
    for q in fm.get("questions") or []:
        c["questions"] += 1
        if q.get("passe"):
            c["passees"] += 1
            continue
        if not _texte(q.get("reponse")):
            blocages.append(f"REPONSE    {q.get('cle')} : sans réponse ni « je passe »")
        paires: dict[tuple[str, str], set] = {}
        for pr in q.get("propositions") or []:
            i = pr.get("issue")
            if i not in ISSUES:
                blocages.append(f"ISSUE      {q.get('cle')} : proposition sur {pr.get('cible')} sans issue")
                continue
            c[{"appliquer": "appliquees", "refuser": "refusees", "plus_tard": "plus_tard"}[i]] += 1
            if i == "plus_tard" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(pr.get("date") or "")):
                blocages.append(f"PLUS_TARD  {q.get('cle')} : sans date")
            if i == "appliquer":
                cible = racine / str(pr.get("cible"))
                if not cible.is_file() or str(pr.get("apres")) not in cible.read_text(encoding="utf-8"):
                    blocages.append(f"APPLIQUE   {q.get('cle')} : le texte appliqué est absent de {pr.get('cible')}")
            if pr.get("cible") == str(P(racine, SNIPPETS)):
                paires.setdefault((str(pr.get("section")), str(i)), set()).add(pr.get("version"))
        for (sec, i), vs in paires.items():
            if vs != {"longue", "courte"}:
                blocages.append(f"LONG_COURT {q.get('cle')} : snippets « {sec} » sans ses deux versions")


def ecran(r: dict) -> str:
    out = [f"🎙️ INTERVIEW — {date.fromisoformat(r['date']):%d/%m/%Y}" + ("  (séance déjà écrite)" if r["deja"] else ""),
           "   candidates : " + " · ".join(f"{n} {lib}" for n, lib in zip(r["par_rang"].values(),
                                                                     ("questions des pitchs", "en attente de GO", "chiffres à valider",
                                                                      "fichiers à relire", "questions de la Phase 6")))]
    for c in r["candidates"][:10]:
        out.append(f"   [{c['rang']}] {c['cle']} — {c['question'][:140]}")
    out.append(f"→ la session en pose 5, une à la fois ; puis `{instance.commande()} interview --issues` (`--aide-issues`)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="⑤ : la séance et les issues (`--aide-issues`)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--sans-lint", action="store_true", help="ne pas relinter les textes envoyés (plus rapide)")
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
        print(f"✅ séance écrite : {chemin.relative_to(racine)} ; puis `{instance.commande()} done interview`")
        return 0
    r = releve(racine, aujourd, avec_lint=not a.sans_lint)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else ecran(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
