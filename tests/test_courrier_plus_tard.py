"""F3 du premier contact (02/12/2026) : le courrier se branche plus tard, guidé, sur une phrase de l'utilisateur.

- `init` n'exige plus rien du courrier : il dit la phrase, sans clés ni « utilisateurs tests ».
- Les consignes de l'instance (Claude et Codex) portent la même phrase et la création de la clé Google (pas 0).
- L'accueil du premier matin dit la même phrase : une seule constante, `connecteur_google.PHRASE`.
"""
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

MOTEUR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MOTEUR / "socle"))
import connecteur_google  # noqa: E402


class CourrierPlusTard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        (cls.tmp / "r.yml").write_text(textwrap.dedent("""\
            assistant: Ada
            cli: ada
            protagoniste: {prenom: Lou, nom: Test}
            raison: "m'aider"
            outil: claude
            modules: [pipeline, email]
            comptes: {pro: lou@exemple.fr}
            """), encoding="utf-8")
        cls.inst = cls.tmp / "inst"
        cls.init = subprocess.run([sys.executable, str(MOTEUR / "scripts/solo.py"), "init", str(cls.inst),
                                   "--reponses", str(cls.tmp / "r.yml")], capture_output=True, text=True)
        assert cls.init.returncode == 0, cls.init.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_init_n_exige_rien(self):
        sortie = self.init.stdout
        self.assertIn(f"« {connecteur_google.PHRASE} »", sortie)
        self.assertIn("rien à brancher aujourd'hui", sortie)
        for lourd in ("utilisateurs tests", "GOOGLE_OAUTH", "chmod 600"):
            self.assertNotIn(lourd, sortie)

    def test_consignes_claude_et_codex(self):
        import courrier_branchement as init               # Codex : le texte seul (l'atelier n'a pas le socle commun)
        for doc, texte in (("CLAUDE.md", (self.inst / "CLAUDE.md").read_text(encoding="utf-8")),
                           ("codex", init.branchement_courrier("ada", "Lou", "codex"))):
            self.assertIn(f"Quand Lou dit « {connecteur_google.PHRASE} »", texte, doc)
            self.assertIn("**Créer la clé Google**", texte, doc)
            self.assertIn("Application de bureau", texte, doc)
            self.assertIn("gmail.googleapis.com", texte, doc)
            self.assertLess(texte.index("**Créer la clé Google**"), texte.index("1. **Clés Google**"), doc)

    def test_accueil_meme_phrase(self):
        texte = (MOTEUR / "socle/brief_accueil.py").read_text(encoding="utf-8")
        self.assertIn("connecteur_google.PHRASE", texte)
        self.assertNotIn("« branche ma boîte »", texte)          # jamais recopiée : la constante seule


if __name__ == "__main__":
    unittest.main()


class ConnecteurAuBranchement(unittest.TestCase):
    """F6 (02/12, séance « essai ») : sans clés, aucun connecteur Gmail inscrit (il échouait au premier `claude`,
    « Connection closed ») ; les clés posées, `--maj-reglages` l'inscrit."""

    def test_sans_cles_rien_puis_maj_avec_cles(self):
        import os
        import tempfile
        from datetime import date
        from unittest import mock
        import init
        import test_init
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            with mock.patch.dict(os.environ, {"GOOGLE_OAUTH_CLIENT_ID": "", "GOOGLE_OAUTH_CLIENT_SECRET": ""}):
                init.appliquer(init.plan(test_init.REP, d, date(2026, 12, 2)), d)
            self.assertFalse((d / ".mcp.json").exists())
            (d / ".env.local").write_text("GOOGLE_OAUTH_CLIENT_ID=id-fictif\nGOOGLE_OAUTH_CLIENT_SECRET=secret-fictif\n",
                                          encoding="utf-8")
            self.assertEqual([o for o in init._maj_connecteur(d, [])][0][1], ".mcp.json")
