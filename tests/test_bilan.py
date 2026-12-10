"""Le bilan de fin de commande (25/11/2026) : « tout s'est bien passé ? OUI · NON », un NON dit pourquoi."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import bilan  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

Q = datetime(2026, 11, 25, 18, 30)


class Bilan(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, date(2026, 11, 8)), self.d)
        self.env = {**{k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}, "SOLO_DONNEES": str(self.d)}

    def tearDown(self):
        self.t.cleanup()

    def cli(self, *args):
        return subprocess.run([sys.executable, "scripts/ada.py", *args], cwd=self.d, capture_output=True, text=True, env=self.env)

    def test_oui_et_non_sont_gardes_une_ligne_chacun(self):
        self.assertEqual(self.cli("bilan", "scan", "oui").returncode, 0)
        r = self.cli("bilan", "clean-bureau", "non", "--raison", "trop-long", "--mots", "une heure pour | trois fichiers")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("/problem", r.stdout)                                          # un NON ouvre /problem
        lignes = bilan.lire(self.d)
        self.assertEqual([(x["commande"], x["bilan"], x["raison"]) for x in lignes],
                         [("scan", "OUI", ""), ("clean-bureau", "NON", "trop long")])
        self.assertEqual(lignes[1]["mots"], "une heure pour / trois fichiers")       # la barre ne casse pas le tableau
        self.assertIn("clean-bureau : 0 oui · 1 non", self.cli("bilan", "--resume").stdout)

    def test_un_non_sans_raison_est_refuse_rien_n_est_ecrit(self):
        for args in (("soir", "non"), ("soir", "non", "--raison", "autre"), ("soir", "peut-etre")):
            self.assertNotEqual(self.cli("bilan", *args).returncode, 0, args)
        self.assertFalse((self.d / "journal/bilans.md").exists())
        with self.assertRaises(ValueError):
            bilan.noter(self.d, "a|b", "oui", None, None, Q)

    def test_done_pose_la_question_a_code_0_seulement(self):
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            r = self.cli("done", "objectif")                                         # rien en cours : fini
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("🗳️ BILAN", r.stdout)
            self.assertIn("scripts/ada.py bilan objectif oui", r.stdout)
            r = self.cli("done", "scan")                                             # témoin : pas fini, pas de question
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn("BILAN", r.stdout)

    def test_la_regle_est_dans_les_deux_gabarits(self):
        for f in ("CLAUDE.md", "AGENTS.md"):
            t = (ROOT / "templates" / f).read_text(encoding="utf-8")
            self.assertIn("Tout s'est bien passé ? OUI · NON", t, f)
            self.assertIn("son silence ne bloque rien", t, f)


if __name__ == "__main__":
    unittest.main()
