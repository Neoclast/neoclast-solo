"""`done <nom>` pour un skill ou une commande personnels (27/11/2026, contribution C-005) : un skill inscrit déclare sa fin
— vérifiée par son `fin.py`, ou déclarée par `--resultat` — et rien ne passe pour un nom inconnu."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "socle"))
import done  # noqa: E402
import perso  # noqa: E402
import suivi  # noqa: E402


class FinPerso(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        s = self.d / ".claude/skills/evaluer-essai"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: evaluer-essai\ndescription: banc\n---\n", encoding="utf-8")
        perso.inscrire(self.d, ".claude/skills/evaluer-essai", "évalue un essai", "propre à l'utilisateur")
        self.fin = s / "fin.py"
        self.journal = self.d / "journal/commandes.md"

    def tearDown(self):
        self._t.cleanup()

    def done(self, *args):
        o = io.StringIO()
        with redirect_stdout(o):
            code = done._main([*args, "--racine", str(self.d)])
        return code, o.getvalue()

    def lignes(self):
        return [x for x in self.journal.read_text(encoding="utf-8").splitlines() if x.startswith("| 2")] if self.journal.exists() else []

    def test_declaree_par_resultat(self):
        code, out = self.done("evaluer-essai", "--resultat", "rapport envoyé, note 9/10")
        self.assertEqual(code, 0, out)
        self.assertIn("fin déclarée", out)
        self.assertEqual(len(self.lignes()), 1)
        self.assertIn("| evaluer-essai (perso) | OK | fin déclarée : rapport envoyé, note 9/10 |", self.lignes()[0])

    def test_temoin_sans_resultat_ni_fin_py_pas_fini(self):
        code, out = self.done("evaluer-essai")
        self.assertEqual(code, 1)
        self.assertIn("pas fini", out)
        self.assertEqual(self.lignes(), [])

    def test_verifiee_par_fin_py(self):
        self.fin.write_text("print('3 étapes jugées sur 3')\n", encoding="utf-8")
        code, out = self.done("evaluer-essai")
        self.assertEqual(code, 0, out)
        self.assertIn("fin vérifiée (fin.py) · 3 étapes jugées sur 3", out)

    def test_temoin_fin_py_rouge_bloque_meme_avec_resultat(self):
        self.fin.write_text("import sys\nprint('note manquante')\nsys.exit(1)\n", encoding="utf-8")
        code, out = self.done("evaluer-essai", "--resultat", "fini")
        self.assertEqual(code, 1)
        self.assertIn("note manquante", out)
        self.assertIn("| BLOQUÉ |", self.lignes()[0])

    def test_temoin_nom_inconnu_refuse(self):
        code, out = self.done("inconnu")
        self.assertEqual(code, 2)
        self.assertIn("ni une commande de solo", out)

    def test_commande_du_moteur_inchangee(self):
        o = io.StringIO()
        with self.assertRaises(SystemExit), redirect_stdout(o), redirect_stderr(io.StringIO()):
            done._main(["scan", "--option-qui-nexiste-pas"])


class SuiviGit(unittest.TestCase):
    """L'inscription dit à l'assistant de commiter le skill (contribution C-005 : 2 fichiers restés hors git)."""
    def setUp(self):
        import subprocess
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        self.git = lambda *a: subprocess.run(["git", "-C", str(self.d), *a], capture_output=True, text=True)
        self.git("init", "-q"); self.git("config", "user.email", "banc@example.org"); self.git("config", "user.name", "banc")
        s = self.d / ".claude/skills/mon-skill"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: mon-skill\ndescription: banc\n---\n", encoding="utf-8")
        self.e = perso.inscrire(self.d, ".claude/skills/mon-skill", "x", "y")

    def tearDown(self):
        self._t.cleanup()

    def test_non_suivi_donne_la_ligne_de_commit(self):
        l = suivi.ligne(self.d, self.e)
        self.assertIn("commite-le maintenant", l)
        self.assertIn("git add .claude/skills/mon-skill config/perso.yml", l)

    def test_un_lien_agents_ignore_n_est_pas_nomme(self):
        """C-063 C (17/12) : `.agents` ignoré par git → la ligne ne le nomme pas (sinon `git add` échoue)."""
        lien = self.d / ".agents/skills/mon-skill"
        lien.parent.mkdir(parents=True, exist_ok=True)
        if not lien.is_symlink():
            lien.symlink_to(self.d / ".claude/skills/mon-skill")
        self.assertIn(".agents/skills/mon-skill", suivi.ligne(self.d, self.e))      # témoin : suivi, il est nommé
        (self.d / ".gitignore").write_text(".agents\n", encoding="utf-8")
        self.assertNotIn(".agents/skills/mon-skill", suivi.ligne(self.d, self.e))

    def test_temoin_deja_commite(self):
        self.git("add", "-A"); self.git("commit", "-q", "-m", "x")
        self.assertEqual(suivi.ligne(self.d, self.e), "→ suivi : déjà commité.")

    def test_hors_git(self):
        import shutil
        shutil.rmtree(self.d / ".git")
        self.assertIn("hors git", suivi.ligne(self.d, self.e))


if __name__ == "__main__":
    unittest.main()
