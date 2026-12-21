"""Les retours de la séance d'essai du 05/12/2026 (métier B, recherche d'emploi) écrits dans les textes du moteur."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
lire = lambda p: (ROOT / p).read_text(encoding="utf-8")


class Seance5(unittest.TestCase):
    def test_radar_pose_sa_grille_avant_de_trier(self):
        t = lire(".claude/agents/radar.md")
        self.assertIn("Grille absente", t)
        self.assertIn("python3 scripts/solo.py criteres", t)
        self.assertIn("jamais un tri sans grille", t)

    def test_le_soir_enregistre_d_office_et_parle_du_travail(self):
        t = lire(".claude/commands/evening-routine.md")
        self.assertIn("enregistrer --tout`, sans rien demander", t)
        self.assertIn("jamais un nombre\n   de fichiers", t)
        self.assertNotIn("je les enregistre ?", t)

    def test_l_installation_ne_demande_plus_git_init(self):
        self.assertNotIn("git init`", lire(".claude/commands/installer.md"))
        self.assertIn("première sauvegarde est faite par `solo init`", lire(".claude/commands/installer.md"))


if __name__ == "__main__":
    unittest.main()
