"""P1 et P3 du premier contact (02/12/2026, séance « essai »).

- P3 : la grille de tri et la fiche d'offre n'étaient créées par rien ; `solo criteres` les pose au premier besoin, à
  partir des réponses d'installation mot pour mot, et ne touche jamais une grille qui existe.
- P1 : `done promoter` était refusé (« ni une commande de solo ») ; la fin de /promoter est maintenant vérifiée."""
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import criteres  # noqa: E402


class Criteres(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "00-boussole").mkdir()
        (self.d / "00-boussole/reponses-installation.yml").write_text(
            'recherche: "un CDI de designer, des missions peut-être"\noffre: "maquettes Figma, TJM 600 €"\n', encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_pose_la_grille_et_la_fiche_avec_ses_mots(self):
        poses = criteres.poser(self.d, date(2026, 12, 2))
        self.assertEqual(sorted(poses), ["00-boussole/criteres.md", "00-boussole/fiche-offre.md"])
        g = (self.d / "00-boussole/criteres.md").read_text(encoding="utf-8")
        self.assertIn("« un CDI de designer, des missions peut-être »", g)
        self.assertIn("maquettes Figma, TJM 600 €", g)
        self.assertIn("02/12/2026", g)
        self.assertNotIn("{", g)
        self.assertIn("La fiche d'offre", (self.d / "00-boussole/fiche-offre.md").read_text(encoding="utf-8"))

    def test_temoin_une_grille_existante_n_est_jamais_touchee(self):
        (self.d / "00-boussole/criteres.md").write_text("ma grille\n", encoding="utf-8")
        self.assertEqual(criteres.poser(self.d), ["00-boussole/fiche-offre.md"])
        self.assertEqual((self.d / "00-boussole/criteres.md").read_text(encoding="utf-8"), "ma grille\n")
        self.assertEqual(criteres.poser(self.d), [])


class FinDePromoter(unittest.TestCase):
    def test_done_promoter_connu_et_verifie(self):
        import os
        import init
        import test_init
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan(test_init.REP, d, date(2026, 12, 2)), d)
            env = {**os.environ, "SOLO_DONNEES": str(d)}
            r = subprocess.run([sys.executable, str(ROOT / "scripts/done.py"), "promoter", "--racine", str(d),
                                "--journal", str(d / "j.md")], capture_output=True, text=True, cwd=d, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-800:])
            self.assertNotIn("ni une commande de solo", r.stdout)
            self.assertIn("| promoter | OK |", (d / "j.md").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
