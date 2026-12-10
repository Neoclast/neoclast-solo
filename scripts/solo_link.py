#!/usr/bin/env python3
"""Entrée du socle local ; aucune donnée personnelle n'est embarquée dans socle/."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "socle"))
from install import main

if __name__ == "__main__":
    sys.exit(main())
