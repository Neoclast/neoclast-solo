"""« À ma façon » : la surcouche d'une pièce native (21/12/2026) — le natif reste, un fichier de l'utilisateur dit ce
qui change chez lui, et la session l'apprend au démarrage."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import facon  # noqa: E402

JOUR = date(2026, 12, 21)


class Facon(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.moteur, self.d = base / "moteur", base / "ada"
        (self.moteur / ".claude/skills/scoring").mkdir(parents=True)
        self.natif = self.moteur / ".claude/skills/scoring/SKILL.md"
        self.natif.write_text("---\nname: scoring\n---\nla grille\n", encoding="utf-8")
        (self.d / ".claude/skills").mkdir(parents=True)
        (self.d / ".claude/skills/scoring").symlink_to(self.moteur / ".claude/skills/scoring")
        (self.d / ".claude/skills/mes-devis").mkdir()                      # une pièce à lui : un vrai dossier
        (self.d / ".claude/skills/mes-devis/SKILL.md").write_text("x\n", encoding="utf-8")
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text("assistant: Ada\ncli: ada\nprotagoniste:\n  prenom: Lou\n", encoding="utf-8")
        import os
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.addCleanup(os.environ.pop, "SOLO_DONNEES", None)

    def test_poser_cree_le_fichier_chez_lui_sans_toucher_le_natif(self):
        avant = self.natif.read_text(encoding="utf-8")
        self.assertEqual(facon.poser(self.d, "scoring", JOUR), "00-boussole/a-ma-facon/scoring.md")
        texte = (self.d / "00-boussole/a-ma-facon/scoring.md").read_text(encoding="utf-8")
        for repere in ("piece: skill:scoring", "depuis: 2026-12-21", "base: ", "## Ce qui change chez moi"):
            self.assertIn(repere, texte)
        self.assertNotIn("la grille", texte)                               # jamais une copie du natif
        self.assertEqual(self.natif.read_text(encoding="utf-8"), avant)
        self.assertTrue((self.d / ".claude/skills/scoring").is_symlink())  # le lien n'a pas bougé
        with self.assertRaises(facon.Refus):                               # une seconde fois : c'est le fichier qui se modifie
            facon.poser(self.d, "scoring", JOUR)

    def test_seule_une_piece_native_posee_ici_se_personnalise(self):
        for nom in ("mes-devis", "inconnu", "../x"):                       # témoins : à lui · absente · nom refusé
            with self.assertRaises(facon.Refus, msg=nom):
                facon.poser(self.d, nom, JOUR)
        self.assertFalse((self.d / "00-boussole/a-ma-facon").exists())

    def test_le_natif_qui_change_se_dit_et_vu_l_eteint(self):
        self.assertEqual(facon.demarrage(self.d), "")                      # témoin : aucune façon, rien n'est dit
        facon.poser(self.d, "scoring", JOUR)
        self.assertEqual([x["etat"] for x in facon.lire(self.d)], ["ok"])
        debut = facon.demarrage(self.d)
        self.assertIn("scoring (00-boussole/a-ma-facon/scoring.md)", debut)
        self.assertNotIn("⚠️", debut)
        self.natif.write_text("---\nname: scoring\n---\nla grille, améliorée\n", encoding="utf-8")   # une mise à jour
        self.assertEqual([x["etat"] for x in facon.lire(self.d)], ["change"])
        self.assertIn("le natif a changé depuis ta façon", facon.demarrage(self.d))
        self.assertIn("python3 scripts/ada.py facon vu scoring", facon.demarrage(self.d))
        self.assertTrue(facon.vu(self.d, "scoring"))
        self.assertEqual([x["etat"] for x in facon.lire(self.d)], ["ok"])
        self.assertFalse(facon.vu(self.d, "inconnu"))

    def test_une_piece_native_retiree_laisse_la_facon_et_le_dit(self):
        facon.poser(self.d, "scoring", JOUR)
        (self.d / ".claude/skills/scoring").unlink()
        self.assertEqual([x["etat"] for x in facon.lire(self.d)], ["orpheline"])
        self.assertTrue((self.d / "00-boussole/a-ma-facon/scoring.md").is_file())     # son fichier reste
        self.assertIn("n'est plus posée ici", facon.demarrage(self.d))

    def test_le_demarrage_se_lit_sans_pyyaml(self):
        """Essai réel du 21/12 : le début de séance tourne d'abord avec le Python de la machine, sans PyYAML ; une
        dépendance ici faisait taire la ligne sans rien dire."""
        import subprocess
        facon.poser(self.d, "scoring", JOUR)
        code = ("import sys; sys.modules['yaml'] = None; sys.path.insert(0, sys.argv[1]); import facon; "
                "from pathlib import Path; print(facon.demarrage(Path(sys.argv[2])))")
        r = subprocess.run([sys.executable, "-c", code, str(ROOT / "socle"), str(self.d)], capture_output=True, text=True)
        self.assertIn("🎨 À ta façon", r.stdout, r.stderr[-300:])

    def test_la_regle_est_dans_les_deux_gabarits(self):
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            t = (ROOT / g).read_text(encoding="utf-8")
            for repere in ("facon poser <nom>", "00-boussole/a-ma-facon/<nom>.md", "jamais une copie", "facon vu <nom>",
                           "jamais un réglage", "les scripts lisent ses réglages"):
                self.assertIn(repere, t, f"{g} : {repere}")


if __name__ == "__main__":
    unittest.main()
