"""Le soir d'une instance sans boîte pro (séance d'essai du 05/12/2026 : une recherche d'emploi n'a que le compte
perso ; l'écran du soir disait « agenda non lu (KeyError) »)."""
import importlib
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402


class SansBoitePro(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, date(2026, 11, 8)), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d), "HOME": self.t.name})
        self.env.start()
        self.soir = importlib.import_module("soir")

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def comptes(self, texte):
        (self.d / "config/comptes.yml").write_text(texte, encoding="utf-8")

    def test_un_seul_compte_perso_ne_plante_pas(self):
        self.comptes("version: 1\ncomptes:\n  perso:\n    adresse: personne@exemple.invalid\n    type: gmail\n")
        self.assertEqual(self.soir.agenda_demain(self.d, date(2026, 12, 5), None), {"repli": "agenda non lu"})

    def test_temoin_aucun_compte_le_repli_reste_dit(self):
        self.comptes("version: 1\ncomptes: {}\n")
        self.assertEqual(self.soir.agenda_demain(self.d, date(2026, 12, 5), None), {"repli": "agenda non lu"})


if __name__ == "__main__":
    unittest.main()
