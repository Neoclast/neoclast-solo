"""Un test qui lit le socle commun ne tourne que dans le produit assemblé (`_sortie/solo`, où `socle_commun/` est posé) :
lancé depuis GLOBAL, il est ignoré et le dit, comme les 43 qui le faisaient déjà (PRIORITY, 13/12/2026 : la suite
lancée depuis GLOBAL redevient lisible ; la preuve entière reste la suite du produit assemblé)."""
import unittest
from pathlib import Path

SOCLE = Path(__file__).resolve().parents[1] / "socle_commun"
requis = unittest.skipUnless(SOCLE.is_dir(), "socle commun absent : lancer la suite dans le produit assemblé (_sortie/solo)")
