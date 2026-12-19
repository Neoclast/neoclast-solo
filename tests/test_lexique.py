"""Le lexique des noms propres (C-069 F) et les options globales après l'action (C-061 friction 2). Fictif."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import lexique  # noqa: E402
import tracking  # noqa: E402


class Lexique(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        lexique.ajouter(self.d, "Clastique", vu="classe tic")

    def tearDown(self):
        self.t.cleanup()

    def test_une_forme_vue_et_un_nom_proche_se_proposent(self):
        self.assertEqual(lexique.propositions(self.d, "j'ai montré classe tic hier"), [("classe tic", "Clastique")])
        self.assertEqual(lexique.propositions(self.d, "la démo de Clastiqe"), [("Clastiqe", "Clastique")])
        self.assertEqual(lexique.propositions(self.d, "la démo de Clastique, puis Paris"), [])      # témoin : juste
        self.assertIn("veux-tu dire « Clastique »", lexique.ligne(self.d, "Clastiqe"))
        self.assertEqual(lexique.ligne(self.d, "rien à voir"), "")

    def test_sans_lexique_rien_ne_se_propose(self):
        self.assertEqual(lexique.propositions(Path(self.t.name) / "absent", "Clastiqe"), [])

    def test_ajouter_ne_double_pas_une_forme(self):
        lexique.ajouter(self.d, "Clastique", vu="classe tic")
        self.assertEqual(lexique.lire(self.d), {"Clastique": ["classe tic"]})


class Commande(unittest.TestCase):
    def test_verifier_passe_par_le_lanceur(self):
        import os, subprocess
        with tempfile.TemporaryDirectory() as d:
            lexique.ajouter(Path(d), "Clastique")
            e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": d}
            r = subprocess.run([sys.executable, str(ROOT / "socle/lexique.py"), "verifier", "--texte", "Clastiqe"],
                               capture_output=True, text=True, env=e)
            self.assertIn("veux-tu dire « Clastique »", r.stdout)


class Globales(unittest.TestCase):
    def test_une_option_globale_apres_l_action_passe_devant(self):
        self.assertEqual(tracking.globales_devant(["status", "--date", "2026-12-01"]), ["--date", "2026-12-01", "status"])
        self.assertEqual(tracking.globales_devant(["show", "ACT-1", "--root=x", "--history"]),
                         ["--root=x", "show", "ACT-1", "--history"])
        self.assertEqual(tracking.globales_devant(["update", "ACT-1", "--file", "f"]), ["update", "ACT-1", "--file", "f"])


if __name__ == "__main__":
    unittest.main()
