"""Où est `uv` (F2 du premier contact, 02/12/2026). L'installeur officiel le pose dans `~/.local/bin`, que le terminal
déjà ouvert (et la session de Claude Code lancée avant) ne voit pas encore : chercher aussi là, plutôt qu'échouer
sur « No such file or directory ». Absent partout : le refus dit le seul geste, `scripts/preparer.sh`."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

MOTEUR = Path(__file__).resolve().parents[1]


def chemin() -> str | None:
    """Le `uv` à lancer : le PATH d'abord, puis les dossiers de l'installeur officiel ; None s'il manque."""
    trouve = shutil.which("uv")
    if trouve:
        return trouve
    home = Path.home()
    for c in (Path(os.environ["XDG_BIN_HOME"]) / "uv" if os.environ.get("XDG_BIN_HOME") else None,
              home / ".local/bin/uv", home / ".cargo/bin/uv"):
        if c is not None and c.is_file() and os.access(c, os.X_OK):
            return str(c)
    return None


def refus() -> str:
    return (f"⛔ uv absent (l'outil qui fait tourner solo) : lance une fois, dans un terminal, "
            f"`bash {MOTEUR}/scripts/preparer.sh`, puis relance la commande")
