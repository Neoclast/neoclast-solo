"""Le projet d'un e-mail (18/11/2026) : déclaré par la venture (`courrier:`), jamais deviné."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import projets  # noqa: E402


class ProjetDuCourrier(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.r = Path(self.t.name)
        for slug, courrier in (("atelier", 'courrier: "atelier-lou.fr, atelier"'), ("boutique", "courrier: shop.example, BOUTIQUE"),
                               ("sans", "")):
            d = self.r / "20-ventures" / slug
            d.mkdir(parents=True)
            (d / "_fiche.md").write_text(f"---\ntype: venture\nnom: {slug}\n{courrier}\n---\n", encoding="utf-8")
        self.regles = projets.regles_projets(self.r)

    def tearDown(self):
        self.t.cleanup()

    def test_regles_lues(self):
        self.assertEqual([x[0] for x in self.regles], ["atelier", "boutique"])     # « sans » n'a rien déclaré

    def test_domaine_sous_domaine_et_mot(self):
        self.assertEqual(projets.projet_de("Camille <camille@atelier-lou.fr>", "Bonjour", self.regles), "atelier")
        self.assertEqual(projets.projet_de("noreply@mail.shop.example", "Commande", self.regles), "boutique")
        self.assertEqual(projets.projet_de("x@exemple.fr", "Point sur la Boutique demain", self.regles), "boutique")

    def test_temoins_jamais_devine(self):
        self.assertEqual(projets.projet_de("x@exemple.fr", "Bonjour", self.regles), "")
        self.assertEqual(projets.projet_de("x@notatelier-lou.fr", "Salut", self.regles), "")      # pas un sous-domaine
        self.assertEqual(projets.projet_de("x@exemple.fr", "les ateliers du soir", self.regles), "")  # mot entier seulement


if __name__ == "__main__":
    unittest.main()
