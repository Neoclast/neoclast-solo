"""L'historique de la boussole, hors du cap (retour d'une instance, C-066 C, 17/12/2026) : il faisait la moitié de
`00-boussole/cap.md`. Chaque changement laisse sa ligne datée dans `00-boussole/historique/<AAAA-MM>.yml`, le fichier
de son mois : le cap ne porte plus que les projets et les passages. Un cap d'avant garde son `historique` jusqu'à la
première écriture, qui le range dans les fichiers de ses mois — ligne pour ligne, rien ne se perd."""
from __future__ import annotations

from pathlib import Path

import yaml

DOSSIER = Path("00-boussole/historique")


def _mois(entree: dict) -> str:
    d = str(entree.get("date") or "")
    return d[:7] if len(d) >= 7 and d[4] == "-" else "sans-date"


def _lire_fichier(p: Path) -> list[dict]:
    if not p.is_file():
        return []
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or []
    return [x for x in d if isinstance(x, dict)] if isinstance(d, list) else []


def lire(racine: Path, ancien: list[dict] | None = None) -> list[dict]:
    """Tout l'historique, dans l'ordre : celui d'un cap d'avant (`ancien`), puis les fichiers des mois."""
    out = list(ancien or [])
    d = racine / DOSSIER
    for f in sorted(d.glob("*.yml")) if d.is_dir() else []:
        out += [x for x in _lire_fichier(f) if x not in out]
    return out


def rendre(entrees: list[dict]) -> str:
    return ("# L'historique de la boussole, un mois par fichier (écrit par `boussole --issues`). Ne pas éditer.\n"
            + yaml.safe_dump(entrees, allow_unicode=True, sort_keys=False, width=1000))


def ecritures(racine: Path, ancien: list[dict], neuves: list[dict]) -> dict[Path, str]:
    """{fichier du mois: texte} : les lignes d'un cap d'avant (rangées une fois) et les neuves, ajoutées à leur mois."""
    par_mois: dict[str, list[dict]] = {}
    for e in list(ancien or []) + list(neuves):
        par_mois.setdefault(_mois(e), []).append(e)
    out = {}
    for mois, lignes in par_mois.items():
        rel = DOSSIER / f"{mois}.yml"
        deja = _lire_fichier(racine / rel)
        out[rel] = rendre(deja + [x for x in lignes if x not in deja or x in neuves])
    return out
