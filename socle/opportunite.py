#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo opportunite` — la fin vérifiée d'une opportunité (spec migration/05-opportunite.md, Q1-Q5 = A, 30/10/2026).

Contrat : **une fiche, une réponse, une prochaine action datée.**
  solo opportunite verifier <fiche>             ce que `done opportunite` refuserait (code 1 s'il manque quelque chose)
  solo opportunite differer <fiche> --raison "…"
                                                Q4 A : écrit « réponse différée : <raison> » (date du jour) dans le corps,
                                                par la CLI des fiches ; la raison est celle de l'utilisateur, jamais inventée
  solo opportunite fermee <fiche> --raison "…"  C-084 B : l'offre ne prend plus de candidatures ; l'étape se clôt
                                                (perdu · refusee · refuse selon la posture), l'organisme reste au vivier

Une **offre** (source plateforme, linkedin ou email) exige en plus son annonce archivée et son tableau Adéquation ; une
opportunité **client** (source inbound ou reseau, Q1 A) n'exige ni l'une ni l'autre, sa réponse est une `proposition`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402

SOURCES_CLIENT = {"inbound", "reseau"}
REPONSES = {"candidature", "proposition", "reponse", "linkedin", "relance-1", "relance-2"}
DIFFEREE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) réponse différée : (\S.*)$", re.M)
FERMEE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) offre fermée : (\S.*)$", re.M)
CLOT = {"entrepreneur": "perdu", "salarie": "refusee", "intermediaire": "refuse"}


def _stem(lien) -> str:
    return str(lien or "").strip('"').strip("[]")


def est_offre(fm: dict) -> bool:
    return fm.get("source") not in SOURCES_CLIENT


def verifier(racine: Path, rel: str, aujourd: date) -> list[str]:
    """Les manques de l'opportunité `rel` (vide = finie). Lecture seule."""
    p = racine / rel
    if not p.is_file():
        return [f"FICHE      {rel} introuvable"]
    fm, corps = fiches.lire(p)
    if fm.get("type") != "opportunite":
        return [f"FICHE      {rel} n'est pas une opportunité ({fm.get('type')})"]
    b = []
    if fm.get("statut") == "ouverte":
        if not fm.get("echeance") or not fm.get("prochaine_action"):
            b.append("ACTION     opportunité ouverte sans `echeance` ou sans `prochaine_action`")
        etat = json.loads((racine / "suivi/etat.json").read_text(encoding="utf-8"))
        if not any(a.get("fiche") == rel and a.get("status") not in fiches.TERMINAL for a in etat.get("actions", [])):
            b.append("ACTION     aucune action vivante d'etat.json avec `fiche:` = cette opportunité")
    if FERMEE.search(corps):                                    # fermée avant tout dossier : plus rien n'est attendu
        return b
    if est_offre(fm):
        if not (p.parent / "annexes" / p.stem / "annonce.md").is_file():
            b.append(f"ANNONCE    offre sans annexes/{p.stem}/annonce.md (annonce archivée mot pour mot)")
        if not re.search(r"^## Adéquation", corps, re.M):
            b.append("ADÉQUATION offre sans tableau « ## Adéquation » dans le corps")
    nom = p.stem
    reponses = []
    for e in sorted((p.parent / "echanges").glob("*.md")) if (p.parent / "echanges").is_dir() else []:
        try:
            efm, _ = fiches.lire(e)
        except fiches.Refus:
            continue
        if _stem(efm.get("opportunite")) == nom and efm.get("type_echange") in REPONSES:
            reponses.append((e, efm))
    if not reponses and not DIFFEREE.search(corps):
        b.append("RÉPONSE    ni échange candidature / proposition / reponse relié, ni « réponse différée : <raison> »")
    lint = None
    for e, efm in reponses:
        if efm.get("statut") == "brouillon" and str(efm.get("canal", "")).startswith("email_"):
            if lint is None:
                import lint as lint_mod
                lint = (lint_mod, lint_mod.charger(racine))
            r = lint[0].verifier(racine, e, lint[1], aujourd)
            if r["echecs"]:
                b.append(f"LINT       {e.relative_to(racine)} : " + ", ".join(r["lint"]))
    return b


def fermer(racine: Path, rel: str, raison: str, aujourd: date) -> str:
    """C-084 B : une offre qui ne prend plus de candidatures se clôt, sans échange ni dossier."""
    raison = " ".join(raison.split())
    if not raison:
        raise fiches.Refus("offre fermée sans raison : ce que dit la page (« candidatures closes »), mot pour mot")
    fm, corps = fiches.lire(racine / rel)
    if fm.get("type") != "opportunite":
        raise fiches.Refus(f"{rel} n'est pas une opportunité")
    ligne = f"- {aujourd.isoformat()} offre fermée : {raison}"
    ajout = ligne if "## Réponse" in corps else "## Réponse\n\n" + ligne
    fiches.modifier(racine, rel, {"etape": CLOT[fm.get("posture", "salarie")]}, aujourd.isoformat(), ajout=ajout)
    return ligne


def differer(racine: Path, rel: str, raison: str, aujourd: date) -> str:
    raison = " ".join(raison.split())
    if not raison:
        raise fiches.Refus(f"réponse différée sans raison : c'est la raison de {instance.prenom()}, mot pour mot")
    fm, corps = fiches.lire(racine / rel)
    if fm.get("type") != "opportunite":
        raise fiches.Refus(f"{rel} n'est pas une opportunité")
    ligne = f"- {aujourd.isoformat()} réponse différée : {raison}"
    ajout = ligne if "## Réponse" in corps else "## Réponse\n\n" + ligne
    fiches.modifier(racine, rel, {}, aujourd.isoformat(), ajout=ajout)
    return ligne


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", choices=["verifier", "differer", "fermee"])
    p.add_argument("fiche")
    p.add_argument("--raison", default="")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.action in ("differer", "fermee"):
            print("✓ " + (differer if a.action == "differer" else fermer)(racine, a.fiche, a.raison, aujourd)
                  + ("\n→ l'action liée se ferme (`done`), l'organisme reste au vivier" if a.action == "fermee" else ""))
            return 0
        b = verifier(racine, a.fiche, aujourd)
    except fiches.Refus as e:
        print(f"⛔ {e}")
        return 1
    print("✅ opportunité complète : fiche, réponse, prochaine action datée" if not b else "⛔ opportunité incomplète")
    for x in b:
        print(x)
    return 0 if not b else 1


if __name__ == "__main__":
    sys.exit(main())
