#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo presse` — l'état des textes de presse (communiqués, dossiers), décision de l'utilisateur du 03/11/2026.

  ① solo presse                     relevé sans LLM : les textes `type: presse` de 60-strategie/presse/ (et les annexes
                                    de venture `strategie: medias`), par statut, avec leur cible et leur date de diffusion
  ② vibe écrit ou relit             une version par cible, en brouillon, puis `a_relire` pour l'utilisateur
  ③ l'utilisateur tranche           valide (avec la date de diffusion) · retouche · abandonne ; il diffuse lui-même
  ④ solo done presse                refuse un texte sans cible ou sans statut, un texte validé sans date, une date de
                                    diffusion passée sans `diffuse`

Rien n'est envoyé : l'utilisateur diffuse. La CLI constate (statut, date) ce qu'il a dit.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

PRESSE = Path("60-strategie/presse")
ANNEXES = "20-ventures/*/annexes/*.md"
STATUTS = ("brouillon", "a_relire", "valide", "diffuse", "abandonne")
ISSUES = ("valide", "retouche", "abandonne", "diffuse")
JOURNAL = Path("journal/presse")
AIDE_ISSUES = """Fichier YAML : la réponse de l'utilisateur, un texte de presse par ligne (chemin relatif au dépôt).

issues:
  - {texte: 60-strategie/presse/communiques/2026-11-16-neoclast-brain-agent-v2.md, issue: valide, diffusion: 2026-11-16}
  - {texte: 60-strategie/presse/communiques/…, issue: retouche, raison: "…"}        # → brouillon, vibe reprend
  - {texte: 60-strategie/presse/communiques/…, issue: abandonne, raison: "…"}
  - {texte: 60-strategie/presse/communiques/…, issue: diffuse, diffusion: 2026-11-16, diffuse_a: [jeanne-dupont]}
Une annexe de venture (20-ventures/*/annexes/*.md, `strategie: medias`) accepte les mêmes issues.
"""


class Refus(Exception):
    pass


def appliquer(racine: Path, rep: dict, aujourd: date) -> list[str]:
    """Écrit les frontmatters (statut, diffusion, diffuse_a, raison) ; un refus n'écrit rien."""
    faits, ecritures = [], []
    for it in rep.get("issues") or []:
        chemin = racine / str(it.get("texte") or "")
        if not chemin.is_file():
            raise Refus(f"texte introuvable : {it.get('texte')}")
        issue = it.get("issue")
        if issue not in ISSUES:
            raise Refus(f"{it.get('texte')} : issue {issue!r} hors {ISSUES}")
        fm, corps = fiches.lire(chemin)
        if issue in ("valide", "diffuse"):
            d = _date(it.get("diffusion"))
            if not d:
                raise Refus(f"{it.get('texte')} : {issue} exige une date de diffusion AAAA-MM-JJ donnée par {instance.prenom()}")
            fm["diffusion"] = d.isoformat()
        if issue == "diffuse":
            if not it.get("diffuse_a"):
                raise Refus(f"{it.get('texte')} : diffuse exige `diffuse_a` (qui l'a reçu, donné par {instance.prenom()})")
            fm["diffuse_a"] = list(it["diffuse_a"]) if isinstance(it["diffuse_a"], (list, tuple)) else [it["diffuse_a"]]
        if issue in ("retouche", "abandonne"):
            if not it.get("raison"):
                raise Refus(f"{it.get('texte')} : {issue} exige une raison (les mots de {instance.prenom()})")
            fm["raison"] = it["raison"]
        fm["statut"] = {"valide": "valide", "diffuse": "diffuse", "retouche": "brouillon", "abandonne": "abandonne"}[issue]
        fm["maj"] = aujourd.isoformat()
        ecritures.append((chemin, fm, corps))
        faits.append(f"{it['texte']} → {fm['statut']}")
    for chemin, fm, corps in ecritures:
        fiches.ecrire(chemin, fm, corps)
    j = racine / JOURNAL
    j.mkdir(parents=True, exist_ok=True)
    (j / f"{aujourd.isoformat()}.md").write_text("# Issues presse du " + aujourd.isoformat() + "\n" + "".join(f"- {f}\n" for f in faits), encoding="utf-8")
    return faits


def textes(racine: Path) -> list[dict]:
    """Chaque texte de presse : chemin, statut, cible, venture, version, diffusion, auteur."""
    out = []
    chemins = sorted((racine / PRESSE).glob("*/*.md")) + sorted(racine.glob(ANNEXES))
    for p in chemins:
        if p.name.lower() in ("readme.md",) or p.name.startswith("_"):
            continue
        try:
            fm, _ = fiches.lire(p)
        except Exception:
            continue
        if not fm:
            continue
        if fm.get("type") == "presse" or (fm.get("type") == "annexe" and fm.get("strategie") == "medias"):
            out.append({
                "chemin": str(p.relative_to(racine)),
                "statut": fm.get("statut"),
                "cible": fm.get("cible"),
                "venture": fm.get("venture"),
                "version": fm.get("version"),
                "diffusion": (lambda d: d.isoformat() if d else None)(_date(fm.get("diffusion"))),
                "auteur": fm.get("auteur"),
                "type": fm.get("type"),
            })
    return out


def _date(s) -> date | None:
    """ISO d'abord ; sinon un JJ/MM/AAAA dans un texte (« lundi 16/11/2026 (décision…) »)."""
    try:
        return date.fromisoformat(str(s)[:10])
    except Exception:
        pass
    import re
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(s or ""))
    return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    blocages, reserves = [], []
    ts = textes(racine)
    for t in ts:
        if t["type"] != "presse":
            continue   # une annexe de venture (V0/V1) garde son propre statut ; seules les fiches `presse` sont tenues
        if not t["statut"] or t["statut"] not in STATUTS:
            blocages.append(f"STATUT     {t['chemin']} : statut {t['statut']!r} hors {STATUTS}")
        if not t["cible"]:
            blocages.append(f"CIBLE      {t['chemin']} : aucune cible (média, rubrique, lectorat, angle)")
        if t["statut"] == "valide" and not _date(t["diffusion"]):
            blocages.append(f"DIFFUSION  {t['chemin']} : validé sans date de diffusion")
        d = _date(t["diffusion"])
        if d and d < aujourd and t["statut"] in ("valide", "a_relire", "brouillon"):
            blocages.append(f"PASSE      {t['chemin']} : diffusion du {d} passée sans issue (diffuse · abandonne)")
    for t in ts:
        d = _date(t["diffusion"])
        if d and 0 <= (d - aujourd).days <= 3 and t["statut"] not in ("diffuse", "abandonne"):
            reserves.append(f"{t['chemin']} : diffusion dans {(d - aujourd).days} j, statut {t['statut']}")
    par = {}
    for t in ts:
        par[t["statut"] or "sans"] = par.get(t["statut"] or "sans", 0) + 1
    chiffres = {"textes": len(ts), **{f"statut_{k}": v for k, v in sorted(par.items())}}
    return blocages, reserves, chiffres


def ecran(ts: list[dict], aujourd: date) -> str:
    out = [f"📰 PRESSE — {aujourd:%d/%m/%Y} · {len(ts)} texte(s)"]
    vus = list(STATUTS) + sorted({t["statut"] for t in ts if t["statut"] and t["statut"] not in STATUTS}) + ["sans"]
    for s in vus:
        grp = [t for t in ts if (t["statut"] or "sans") == s]
        if grp:
            out.append(f"{s:<10} {len(grp)}")
            for t in grp:
                out.append(f"   · {t['chemin']} · cible : {t['cible'] or '∅'} · diffusion : {t['diffusion'] or '∅'}"
                           + (f" · v{t['version']}" if t["version"] else "") + (f" · {t['auteur']}" if t["auteur"] else ""))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--issues", type=Path, help="③ : la réponse de l'utilisateur (`--aide-issues`)")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    if a.issues:
        import yaml
        try:
            faits = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
        except Refus as e:
            print(f"REFUS · {e} ; rien n'est écrit")
            return 2
        print("✅ presse écrit : " + " · ".join(faits) + f" ; puis `{instance.commande()} done presse`")
        return 0
    ts = textes(racine)
    if a.json:
        print(json.dumps({"date": str(aujourd), "textes": ts}, ensure_ascii=False, indent=2))
    else:
        print(ecran(ts, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
