"""Le suivi rendu par le fonds (lot B, FB-8, 30/11/2026) — séparé de `fonds.py` pour tenir son gel de taille.

`suivi/` reste hors des collections (RESERVES de `fonds.py`) : seules ses entrées rattachées à un dossier autorisé
sortent, par leurs champs de texte, jamais le fichier entier. Rattachée = sa `fiche`, sinon chacun de ses
`local_refs`, est dans une collection autorisée ; une entrée sans rattachement, ou rattachée en partie hors du
périmètre, ne sort pas. Essai Codex du 30/11 : le dernier message d'un organisme n'existait que dans le suivi, lu en
direct faute de mieux. La lecture passe par la porte du fonds (`lire`, sans lien, fichier régulier, plafond).
"""
from __future__ import annotations

import json
import os
import unicodedata
from pathlib import Path
from typing import Callable

import frontmatter
from fonds_net import cache as _cache, net as _net

SUIVI = "suivi/etat.json"
TAILLE_SUIVI = 8 * 1024 * 1024
GENRES_SUIVI = ("actions", "liaisons", "decisions")
CHAMPS_SUIVI = ("title", "text", "status", "next_step", "why", "description", "note", "due")


def _rattachee(racine: Path, x: dict, cols: list[Path]) -> bool:
    fiche = x.get("fiche")
    lr = x.get("local_refs")
    if lr is not None and not isinstance(lr, list):
        return False
    # S43 : la fiche ET chaque référence locale doivent être autorisées — une fiche ouverte ne couvre pas le reste
    refs = ([fiche] if isinstance(fiche, str) and fiche.strip() else []) + (lr or [])
    if not refs:
        return False
    for r in refs:
        if not isinstance(r, str) or not r.strip() or _cache(r) or ".." in Path(r).parts or r.startswith(("/", "~")):
            return False
        try:
            c = (racine / r).resolve()
        except (OSError, RuntimeError):
            return False
        if not any(c.is_relative_to(a) for a in cols):
            return False
    return True


def _texte_suivi(x: dict) -> str:
    lignes = [f"## {_net(str(x.get('id')))}"]
    for k in CHAMPS_SUIVI:
        v = x.get(k)
        if isinstance(v, (str, int, float)) and str(v).strip():
            lignes.append(f"{k} : {_net(str(v))}")
    rv = x.get("review")
    if isinstance(rv, dict):
        quoi = " · ".join(_net(str(rv[k])) for k in ("date", "trigger") if isinstance(rv.get(k), (str, int)) and str(rv[k]).strip())
        if quoi:
            lignes.append(f"review : {quoi}")
    return "\n".join(lignes)


def entrees(racine: Path, cols: list[Path], ecarts: dict, lire: Callable) -> list[tuple[str, str, dict]]:
    """(ancre, texte, entrée) des entrées du suivi rattachées au périmètre. Lecture seule, sans suivre de lien."""
    f = racine / SUIVI
    if not cols or f.is_symlink() or not f.is_file() or os.path.realpath(f) != str(racine / SUIVI):
        return []
    brut = lire(f, racine, ecarts, TAILLE_SUIVI)
    if brut is None:
        return []
    try:
        d = json.loads(brut)
    except (ValueError, RecursionError):
        ecarts["illisibles"] += 1
        return []
    out, vues = [], set()
    for genre in GENRES_SUIVI:
        for x in (d.get(genre) if isinstance(d, dict) and isinstance(d.get(genre), list) else []):
            if not isinstance(x, dict) or not isinstance(x.get("id"), str) or not _rattachee(racine, x, cols):
                continue
            a = frontmatter.ancre(x["id"])          # S35 : la règle d'ancre du socle, pas une seconde
            if not a or a in vues:                  # deux entrées au même identifiant : aucune ne sort
                vues.add(a)
                out = [e for e in out if e[0] != a]
                continue
            vues.add(a)
            out.append((a, _texte_suivi(x), x))
    return out


def tombent(racine: Path, c: str, avant: list[str], lire: Callable) -> set[str]:
    """Les repères `suivi/etat.json#<ancre>` qui cessent de sortir quand le dossier `c` est retiré : les entrées
    visibles avant le retrait dont une référence est sous `c` (S45 : leurs affirmations partent avec lui)."""
    cols = []
    for x in avant:
        try:
            cols.append((racine / x).resolve())
        except (OSError, RuntimeError):
            continue
    from collections import defaultdict
    sous_c = lambda r: unicodedata.normalize("NFC", r).strip("/").startswith(c + "/")  # noqa: E731
    return {f"{SUIVI}#{a}" for a, _, x in entrees(racine, cols, defaultdict(int), lire)
            if any(isinstance(r, str) and sous_c(r) for r in [x.get("fiche"), *(x.get("local_refs") or [])])}
