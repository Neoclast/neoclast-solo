"""`done promoter` (P1 du premier contact, 02/12/2026) : la règle « aucune commande ne finit à moitié » visait /promoter,
que `done` ne connaissait pas ; l'assistant passait outre sans le dire. Hors de promoter.py, gelé à sa taille.

Fini : la carte des pitchs se lit. Réserve : un format « à relire » (une preuve a changé depuis sa validation)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import promoter  # noqa: E402
import tracking  # noqa: E402,F401  (done lit tracking.paris_today par ce module)

Refus = promoter.Refus


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    try:
        c = promoter.carte(racine)
    except Exception as e:                               # un pitch illisible bloque la fin : on le dit, jamais une trace
        return [f"PITCHS     carte illisible ({type(e).__name__} : {e})"], [], {}
    cases = [(s, p, f, e) for s, ps in c["cases"].items() for p, fs in ps.items() for f, e in fs.items()]
    relire = sorted({f"{s} × {p}" for s, p, _, e in cases if e == "a_relire"})
    return [], [f"à relire : {x}" for x in relire], {"formats validés": sum(e == "valide" for *_, e in cases)}
