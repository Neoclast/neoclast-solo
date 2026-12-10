"""L'entrée du registre du fonds : ce qui la ferme, ce que le geste `autoriser` y inscrit — séparé de `fonds.py` pour
tenir son gel de taille.

- Tiers (S9, FB-9) : un dossier de personnes tierces ne s'ouvre que sur un second oui inscrit (`fonds_tiers.py`).
- Identité (S18, FB-3, 01/12/2026) : l'autorisation retient l'identité du dossier (`identite`, périphérique:inode).
  Un dossier privé renommé sous un nom autorisé n'est plus le dossier autorisé : l'entrée se ferme jusqu'au geste
  `autoriser`, qui le reconfirme tel qu'il est. Une copie de l'instance (clone, sauvegarde restaurée, autre machine)
  change aussi l'identité : même geste, une fois par dossier. Une entrée écrite avant FB-3 n'a pas d'identité : elle
  reste ouverte (option la plus réversible) et `fonds perimetre` la signale.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import fonds_tiers

CHANGEE = ("n'est plus le dossier autorisé (renommé ou remplacé depuis) : fermé jusqu'au geste autoriser, qui le "
           "reconfirme tel qu'il est")
SANS_IDENTITE = "identité non inscrite (autorisé avant le 01/12) : autoriser à nouveau pour la verrouiller"


def identite(res: Path) -> str:
    st = res.stat()
    return f"{st.st_dev}:{st.st_ino}"


def fermee(e: dict, rel: str, res: Path) -> str | None:
    """La raison pour laquelle l'entrée ne s'ouvre pas, ou None."""
    if not fonds_tiers.oui_inscrit(e) and fonds_tiers.est_tiers(res, rel):
        return fonds_tiers.A_CONFIRMER
    if "identite" in e and (not isinstance(e["identite"], str) or e["identite"] != identite(res)):
        return CHANGEE                  # S50 : une identité mal formée ferme ; seule une clé ABSENTE reste ouverte (D4)
    return None


def note(e: dict) -> str:
    return "" if isinstance(e.get("identite"), str) else SANS_IDENTITE


def nouvelle(chemin: str, res: Path, tiers: bool, jour: date) -> dict:
    return {"chemin": chemin, "depuis": jour.isoformat(), **({"tiers": "oui"} if tiers else {}), "identite": identite(res)}


def reconfirmer(e: dict, res: Path, tiers: bool, jour: date) -> list[str]:
    """Ce que le geste `autoriser` sur une entrée déjà là y inscrit (rien → « déjà autorisé »)."""
    faits = []
    if tiers and not fonds_tiers.oui_inscrit(e):
        e.update(tiers="oui", tiers_le=jour.isoformat())
        faits.append("second oui des tiers inscrit")
    if e.get("identite") != (ide := identite(res)):
        faits.append("identité du dossier inscrite" if "identite" not in e else
                     "le dossier a changé depuis l'autorisation : reconfirmé tel qu'il est")
        e.update(identite=ide, identite_le=jour.isoformat())
    return faits
