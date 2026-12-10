"""Les dossiers de personnes tierces du fonds (sécurisation du 30/11, S9 ; lot B, FB-9, 01/12/2026) — séparé de
`fonds.py` pour tenir son gel de taille.

Contacts, organisations, courrier, demandes : autorisables, mais seulement sur un second oui (`tiers: oui`) — leurs
passages partent chez le fournisseur du modèle. Ce oui est inscrit dans l'entrée du registre (`tiers: oui`,
`tiers_le`). Une entrée sans lui — autorisée avant le 30/11, ou dont un dossier de tiers est apparu depuis — reste
fermée : `fonds perimetre` la montre ❌ avec le geste qui la rouvre (le même `autoriser`, avec `tiers: oui`).
"""
from __future__ import annotations

import os
from pathlib import Path

from fonds_net import nom as _nom

TIERS = {"80-personnes", "70-organisations", "courrier", "demandes", "personnes", "contacts"}
A_CONFIRMER = ("contient des personnes tierces, sans second oui inscrit : fermé jusqu'au geste autoriser avec "
               "`tiers: oui`")


def est_tiers(res: Path, rel: str) -> bool:
    """Vrai si le dossier est, ou contient, un dossier de personnes tierces."""
    if any(_nom(p) in TIERS for p in Path(rel).parts):
        return True
    return any(_nom(n) in TIERS for _, dossiers, _ in os.walk(res, followlinks=False) for n in dossiers)


def oui_inscrit(e: dict) -> bool:
    return str(e.get("tiers") or "") == "oui"
