"""Ce que la mise à jour touche dans les fichiers de l'utilisateur (solo v0.1.8, lot 3) : le bloc 🧩 de
`init --maj-reglages --plan`, lu avant toute écriture — une ligne à lui qui partirait est citée ; un lien du moteur
ou un fichier neuf n'est pas « à lui » ; rien n'est écrit."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import maj_custom  # noqa: E402
import test_init  # noqa: E402


class Touche(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        (self.d / "CLAUDE.md").write_text("# Mes consignes\nMa règle à moi.\nUne autre.\n", encoding="utf-8")
        (self.d / "config").mkdir()
        (self.d / "config/vieux.yml").write_text("a: 1\n", encoding="utf-8")
        (self.d / "moteur.md").write_text("x\n", encoding="utf-8")
        (self.d / "lien.md").symlink_to(self.d / "moteur.md")

    def tearDown(self):
        self.t.cleanup()

    def test_une_ligne_a_lui_qui_partirait_est_citee(self):
        texte = maj_custom.touche(self.d, [("remplacer", "CLAUDE.md", "# Mes consignes\nUne autre.\nNeuve.\n")])
        self.assertIn("⚠️ CLAUDE.md : 1 ligne(s) de ta version partiraient — « Ma règle à moi. »", texte)
        self.assertIn("rien ne se pose sans son oui", texte)

    def test_temoin_rien_de_sien_ne_part(self):
        texte = maj_custom.touche(self.d, [("remplacer", "CLAUDE.md", "# Mes consignes\nMa règle à moi.\nUne autre.\nNeuve.\n")])
        self.assertIn("✅ CLAUDE.md : réécrit, rien de ta version ne part (1 ligne(s) ajoutée(s))", texte)
        self.assertNotIn("⚠️", texte)

    def test_un_fichier_retire_et_un_fichier_existant_reecrit(self):
        texte = maj_custom.touche(self.d, [("retirer", "config/vieux.yml"), ("fichier", "CLAUDE.md", "tout autre\n")])
        self.assertIn("⚠️ config/vieux.yml : retiré (1 ligne(s))", texte)
        self.assertIn("⚠️ CLAUDE.md : 3 ligne(s) de ta version partiraient", texte)

    def test_un_lien_du_moteur_ou_un_fichier_neuf_n_est_pas_a_lui(self):
        ops = [("retirer", "lien.md"), ("lien", "x", "y"), ("fichier", "neuf.md", "n\n"), ("dossier", "d")]
        self.assertEqual(maj_custom.touche(self.d, ops), f"{maj_custom.ENTETE} : aucun de tes fichiers n'est réécrit ni retiré.\n")

    def test_au_dela_de_trois_le_reste_se_compte(self):
        (self.d / "CLAUDE.md").write_text("".join(f"ligne {i}\n" for i in range(6)), encoding="utf-8")
        texte = maj_custom.touche(self.d, [("remplacer", "CLAUDE.md", "autre\n")])
        self.assertIn("(et 3 autre(s))", texte)
        self.assertNotIn("ligne 3", texte)


class DansLePlan(unittest.TestCase):
    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle").is_dir(), "socle_commun/ absent : source non assemblée")
    def test_le_plan_porte_le_bloc_et_n_ecrit_rien(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": []}, d, date(2026, 12, 17)), d)
            photo = {p: p.read_bytes() for p in d.rglob("*") if p.is_file() and not p.is_symlink()}
            s = io.StringIO()
            with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
                code = init.main([str(d), "--maj-reglages", "--plan"])
            self.assertEqual(code, 0)
            self.assertIn(maj_custom.ENTETE, s.getvalue())
            self.assertEqual({p: p.read_bytes() for p in d.rglob("*") if p.is_file() and not p.is_symlink()}, photo)
            cmd = (ROOT / ".claude/commands/update-assistant.md").read_text(encoding="utf-8")
            self.assertIn("le bloc **🧩 TON CUSTOM FACE À\n   CETTE MISE À JOUR**", cmd)
            self.assertIn("sans son oui sur cette ligne", cmd)


if __name__ == "__main__":
    unittest.main()
