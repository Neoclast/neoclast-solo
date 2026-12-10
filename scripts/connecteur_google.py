#!/usr/bin/env python3
"""Entrée du lanceur du connecteur Google (lien dans `scripts/` de l'instance) : tout vit dans socle/connecteur_google.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "socle"))
import connecteur_google  # noqa: E402

if __name__ == "__main__":
    sys.exit(connecteur_google.main(argv0=sys.argv[0]))
