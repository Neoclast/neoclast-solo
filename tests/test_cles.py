"""Les clés d'API, un seul point de lecture (secrets 100 % locaux, 20/11/2026) : l'environnement, puis `.env.local`."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import cles  # noqa: E402


class Cles(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        self.env = self.d / ".env.local"
        os.environ.pop("XX_CLE", None)

    def tearDown(self):
        self.t.cleanup()

    def poser(self, texte, mode=0o600):
        self.env.write_text(texte, encoding="utf-8")
        self.env.chmod(mode)

    def test_absent_rend_none(self):
        self.assertIsNone(cles.cle("XX_CLE", self.d))

    def test_fichier_lu_sans_rien_interpreter(self):
        self.poser("# commentaire\nexport XX_CLE='abc$HOME'\nmauvais nom=1\nAUTRE=\"x\"\n")
        self.assertEqual(cles.cle("XX_CLE", self.d), "abc$HOME")                   # aucune expansion
        self.assertEqual(cles.lire_fichier(self.d), {"XX_CLE": "abc$HOME", "AUTRE": "x"})

    def test_l_environnement_passe_d_abord(self):
        self.poser("XX_CLE=du-fichier\n")
        with mock.patch.dict(os.environ, {"XX_CLE": "de-l-env"}):
            self.assertEqual(cles.cle("XX_CLE", self.d), "de-l-env")

    def test_temoin_lisible_par_d_autres(self):
        self.poser("XX_CLE=v\n", 0o644)
        with self.assertRaisesRegex(cles.CleRefusee, "chmod 600") as e:
            cles.cle("XX_CLE", self.d)
        self.assertNotIn("=v", str(e.exception))

    def test_temoin_depot_git_qui_ne_l_ignore_pas(self):
        (self.d / ".git").mkdir()
        self.poser("XX_CLE=v\n")
        with self.assertRaisesRegex(cles.CleRefusee, "gitignore"):
            cles.cle("XX_CLE", self.d)
        (self.d / ".gitignore").write_text(".env*\n", encoding="utf-8")
        self.assertEqual(cles.cle("XX_CLE", self.d), "v")

    def test_temoin_lien_hors_de_l_instance(self):
        dehors = tempfile.NamedTemporaryFile("w", delete=False)
        dehors.write("XX_CLE=v\n"); dehors.close()
        os.chmod(dehors.name, 0o600)
        self.env.symlink_to(dehors.name)
        with self.assertRaisesRegex(cles.CleRefusee, "hors de l'instance"):
            cles.cle("XX_CLE", self.d)
        os.unlink(dehors.name)

    def test_temoin_nom_invalide(self):
        with self.assertRaises(cles.CleRefusee):
            cles.cle("xx-cle", self.d)


if __name__ == "__main__":
    unittest.main()
