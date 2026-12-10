#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`done create-opportunities` — la fin vérifiée d'une séance de candidatures ouvertes (prompt v2 § Phase 5 :
« 3 candidatures ouvertes rédigées, chacune avec fiche organisation, échange daté et action de relance dans etat.json ;
les 3 messages passent le lint-brouillon ; elle refuse de se terminer sans une relance datée par candidature »).

Une candidature de la séance = un échange `type_echange: candidature` sans `opportunite:` (candidature ouverte),
`cree` = le jour de la séance, sous `70-organisations/<slug>/echanges/`. Pour chacune :
  FICHE      la fiche de l'organisation existe (`_fiche.md`) ;
  LINT       le brouillon passe le lint-brouillon (aucun critère bloquant) ; un mail porte son `brouillon_gmail` ;
  RELANCE    une action ouverte d'etat.json porte `fiche:` = l'échange, avec une `review.date` (ACT-CO au brouillon,
             réutilisée en relance J+7 par /envoye).
Moins de `par_jour` candidatures un jour ouvré = réserve (un objectif, pas un blocage) ; zéro = blocage.
Fichiers seuls, aucun accès Gmail.

Le rythme est un réglage de l'instance (10/12/2026, consolidation : « 3 candidatures par jour » et la liste des
organismes étaient écrits dans la commande) : `config/relances.yml` § `candidatures_ouvertes`. Sans la clé (une instance
d'avant), les valeurs d'avant : rien ne change.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import tracking  # noqa: E402

OBJECTIF = 3
DEFAUT = {"par_jour": OBJECTIF, "par_semaine": 15, "organismes_par_seance": 10, "zone": "Est parisien",
          "segments": ["incubateur", "reseau", "ecole", "coworking", "collectivite", "entreprise", "entreprise_cse",
                       "organisme_formation"]}


def reglage(racine: Path) -> dict:
    """`candidatures_ouvertes` de `config/relances.yml`, complété par les valeurs d'avant le 10/12 (DEFAUT)."""
    import yaml
    try:
        d = yaml.safe_load((racine / "config/relances.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        d = {}
    r = d.get("candidatures_ouvertes") if isinstance(d, dict) else None
    return DEFAUT | (r if isinstance(r, dict) else {})


def candidatures_du_jour(racine: Path, aujourd: date) -> list[tuple[str, dict]]:
    j = aujourd.isoformat()
    return [(rel, fm) for rel, fm in fiches.fiches(racine)
            if fm.get("type") == "echange" and fm.get("type_echange") == "candidature" and not fm.get("opportunite")
            and str(fm.get("cree") or "") == j and rel.startswith("70-organisations/")]


def verifier(racine: Path, aujourd: date, linter=None) -> tuple[list[str], list[str], dict]:
    if linter is None:
        import lint
        cfg = lint.charger(racine)
        linter = lambda p: lint.verifier(racine, p, cfg, aujourd)                       # noqa: E731
    etat = tracking.read_json(racine / tracking.STATE)
    relances = {a["fiche"]: a for a in etat["actions"]
                if a.get("fiche") and a["status"] not in tracking.TERMINAL and (a.get("review") or {}).get("date")}
    cands = candidatures_du_jour(racine, aujourd)
    objectif = int(reglage(racine).get("par_jour") or OBJECTIF)
    blocages, reserves = [], []
    lintes = 0
    for rel, fm in cands:
        org = Path(rel).parent.parent
        if not (racine / org / "_fiche.md").is_file():
            blocages.append(f"FICHE      {rel} : {org}/_fiche.md absente")
        if fm.get("statut") == "brouillon":
            if str(fm.get("canal", "")).startswith("email_") and not fm.get("brouillon_gmail"):
                blocages.append(f"GMAIL      {rel} : mail sans `brouillon_gmail` (brouillon dans la boîte pro)")
            r = linter(racine / rel)
            if r.get("echecs"):
                blocages.append(f"LINT       {rel} : " + ", ".join(e["critere"] for e in r["echecs"]))
            elif r.get("lint") == "ok":
                lintes += 1
        if rel not in relances:
            blocages.append(f"RELANCE    {rel} : aucune action ouverte datée (`fiche:` = cet échange)")
    if not cands:
        blocages.append(f"SEANCE     aucune candidature ouverte créée le {aujourd.isoformat()}")
    elif len(cands) < objectif and aujourd.weekday() < 5:
        reserves.append(f"{len(cands)} candidature(s) sur {objectif} visées ce jour ouvré")
    return blocages, reserves, {"candidatures": len(cands), "lintees": lintes,
                                "relances": sum(rel in relances for rel, _ in cands)}
