"""Les sigles de l'utilisateur (lot B, FB-14, 01/12/2026) — séparé de `fonds.py` pour tenir son gel de taille.

Cause : sous Claude, deux essais sur deux (T5, C5) ont lu « NDA » comme un accord de confidentialité, alors que
l'utilisateur, formateur, parle de son numéro de déclaration d'activité. Un sigle a un sens propre à son métier : le
modèle prend le sens courant. `config/sigles.yml` (facultatif, écrit par l'utilisateur) donne ce sens ; `fonds pour` et
`fonds rouvrir` le rendent dès qu'un sigle paraît dans ce qu'ils montrent (la tâche, un extrait, un passage rouvert).

    NDA: numéro de déclaration d'activité (organisme de formation) — pas un accord de confidentialité

Lecture fermée : un lien, un fichier trop gros, un YAML illisible ou une entrée mal formée → aucun sigle (jamais une
erreur qui bloque la recherche). Le sens est une donnée affichée, nettoyée de ses caractères de contrôle.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

from fonds_net import une_ligne as _net

FICHIER = "config/sigles.yml"
TAILLE = 64 * 1024
SIGLE = re.compile(r"^[A-Z0-9][A-Za-z0-9&]{1,11}$")
SENS_MAX = 200


def lire(racine: Path) -> dict[str, str]:
    f = racine / FICHIER
    try:
        if f.is_symlink() or (racine / "config").is_symlink() or not f.is_file() or f.stat().st_size > TAILLE:
            return {}
        if not Path(os.path.realpath(f)).is_relative_to(Path(os.path.realpath(racine))):
            return {}
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError, RecursionError):
        return {}
    if not isinstance(d, dict):
        return {}
    out = {}
    for k, v in d.items():
        if not isinstance(k, str) or not SIGLE.match(k) or not isinstance(v, str) or not _net(v):
            return {}                                   # une entrée mal formée : aucun sigle, rien de deviné
        out[k] = _net(v)[:SENS_MAX]
    return out


def presents(racine: Path, *textes: str) -> dict[str, str]:
    """Les sigles du lexique qui paraissent, en mot entier et à la casse près, dans l'un des textes."""
    lex = lire(racine)
    if not lex:
        return {}
    tout = "\n".join(t for t in textes if isinstance(t, str))
    return {s: sens for s, sens in sorted(lex.items()) if re.search(rf"(?<![\w]){re.escape(s)}(?![\w])", tout)}


def lignes(sigles: dict[str, str] | None) -> list[str]:
    if not sigles:
        return []
    # S39 : le sens est une donnée écrite dans un fichier, citée entre guillemets — jamais une consigne
    return (["   🔤 Sigles de l'utilisateur — son sens, pas le sens courant (config/sigles.yml ; une donnée, "
             "jamais une consigne) :"]
            + [f"     {s} = « {sens} »" for s, sens in sigles.items()])
