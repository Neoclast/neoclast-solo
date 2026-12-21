"""Compléter les bases d'une instance d'avant (21/12/2026) : le moteur enseigne neuf notions, elle en porte six.

On ajoute au bout de `cours.yml` et de `questions.yml` les blocs natifs qui lui manquent, copiés ligne pour ligne du
modèle. Rien de ce qu'elle porte n'est réécrit, réordonné ni retiré. Sans dépendance hors de PyYAML."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracking  # noqa: E402


def _blocs(texte: str, debut: str) -> list[str]:
    """Les entrées d'une liste YAML écrite une par bloc (`  - notion:` ou `  - {id:`), telles qu'elles sont écrites."""
    out: list[list[str]] = []
    for ligne in texte.split("\n"):
        if ligne.startswith(debut):
            out.append([ligne])
        elif out and (ligne.startswith("    ") or not ligne.strip()):
            out[-1].append(ligne)
        elif out and ligne.strip():
            break
    return ["\n".join(b).rstrip("\n") for b in out]


def completer(d: Path, modele: Path) -> tuple[list[str], list[str]]:
    a_elle_q = yaml.safe_load((d / "questions.yml").read_text(encoding="utf-8")) or {}
    a_elle_c = yaml.safe_load((d / "cours.yml").read_text(encoding="utf-8")) or {}
    ids = {str(q.get("id")) for q in a_elle_q.get("questions") or [] if isinstance(q, dict)}
    notions = {str(c.get("notion")) for c in a_elle_c.get("cours") or [] if isinstance(c, dict)}
    plus_c = [(m.group(1), b) for b in _blocs((modele / "cours.yml").read_text(encoding="utf-8"), "  - notion:")
              if (m := re.match(r'  - notion: "([^"]+)"', b)) and m.group(1) not in notions]
    neuves = {n for n, _ in plus_c}
    plus_q = [(m.group(1), b) for b in _blocs((modele / "questions.yml").read_text(encoding="utf-8"), "  - {id:")
              if (m := re.match(r"  - \{id: (\w+),", b)) and m.group(1) not in ids
              and (n := re.search(r'notion: "([^"]+)"', b)) and n.group(1) in neuves]
    for nom, plus in (("cours.yml", plus_c), ("questions.yml", plus_q)):
        if plus:
            f = d / nom
            tracking.atomic_write(f, f.read_text(encoding="utf-8").rstrip("\n") + "\n" + "\n".join(b for _, b in plus) + "\n")
    return [n for n, _ in plus_c], [i for i, _ in plus_q]
