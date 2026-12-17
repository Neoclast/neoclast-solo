"""La maison des canevas, hors de la boussole (C-056, C-041 point 2 — lot des canevas reliés, tranche 1, 15/12/2026).

L'utilisateur fondateur, le 15/12 : « tous les Canvas ne vont pas correspondre forcément aux priorités de la
Boussole. » La boussole range ce qui se dispute son temps ; elle pointe, elle ne range pas (R8). Les canevas vivent donc
dans `canevas/`, à la racine de l'instance.

Le déménagement se fait sans geste : tant que l'ancien dossier `00-boussole/canevas/` existe, il est encore lu (le
nouveau l'emporte sur un même nom), et le premier geste qui écrit un canevas déménage tout (`demenager`). Un nom présent
aux deux endroits n'est jamais écrasé : l'ancien reste, et c'est dit.
"""
from __future__ import annotations

import shutil
from pathlib import Path

MAISON = Path("canevas")
ANCIENNE = Path("00-boussole/canevas")


class HorsInstance(ValueError):
    pass


def _sure(racine: Path, rel: Path) -> Path:
    d = racine / rel
    if d.exists() and not d.resolve().is_relative_to(racine.resolve()):
        raise HorsInstance(f"{rel}/ sort de l'instance (lien symbolique) : rien n'est écrit")
    return d


def fichiers(racine: Path) -> dict[str, Path]:
    """{nom court: fichier} des canevas posés, l'ancien dossier compris tant qu'il existe ; le nouveau l'emporte."""
    out: dict[str, Path] = {}
    for rel in (ANCIENNE, MAISON):
        d = racine / rel
        if d.is_dir():
            out |= {f.stem: f for f in sorted(d.glob("*.yml")) if not f.stem.startswith("_")}   # _segments, _prive : pas des canevas
    return dict(sorted(out.items()))


def chemin(racine: Path, nom_court: str) -> Path:
    """Où un canevas s'écrit : toujours dans la maison."""
    return _sure(racine, MAISON) / f"{nom_court}.yml"


def demenager(racine: Path) -> list[str]:
    """Déplace les canevas de l'ancien dossier vers la maison ; rend ce qui reste en double (jamais écrasé)."""
    vieux = _sure(racine, ANCIENNE)
    if not vieux.is_dir():
        return []
    neuf = _sure(racine, MAISON)
    neuf.mkdir(parents=True, exist_ok=True)
    doubles = []
    for f in sorted(vieux.glob("*.yml")):
        if (neuf / f.name).exists():
            doubles.append(f"{ANCIENNE}/{f.name}")
        else:
            shutil.move(str(f), str(neuf / f.name))
    if not any(vieux.iterdir()):
        vieux.rmdir()
    return doubles
