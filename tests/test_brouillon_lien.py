"""C-046 (15/12/2026) : un brouillon Gmail déposé se donne avec son lien cliquable ; le moteur le calcule et le note
dans l'échange. Fixtures fictives."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

_T = tempfile.TemporaryDirectory()
_D = Path(_T.name).resolve() / "ada"
init.appliquer(init.plan(test_init.REP, _D, __import__("datetime").date(2026, 12, 15)), _D)
os.environ["SOLO_DONNEES"] = str(_D)                     # le module lit l'instance à l'import (comme test_objectif)
import brouillon as b  # noqa: E402

COMPTE = "nina.ferrand@exemple.fr"


class Lien(unittest.TestCase):
    def test_une_cle_de_comptes_vaut_son_adresse(self):
        # C-068 B5 (17/12) : `--compte pro` était refusé, il fallait l'adresse
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            (r / "config").mkdir()
            (r / "config/comptes.yml").write_text(f"comptes:\n  pro: {{adresse: {COMPTE}}}\n  perso: autre@exemple.fr\n",
                                                  encoding="utf-8")
            self.assertEqual(b.adresse(r, "pro"), COMPTE)
            self.assertEqual(b.adresse(r, "perso"), "autre@exemple.fr")
            self.assertEqual(b.adresse(r, COMPTE), COMPTE)
            with self.assertRaisesRegex(b.Refus, "pro, perso"):                      # témoin : une clé inconnue
                b.adresse(r, "famille")
        self.assertIn("lien_gmail(adresse(racine, a.compte)", (ROOT / "socle/brouillon.py").read_text(encoding="utf-8"))

    def test_le_brouillon_s_ouvre_en_ecriture_par_son_message(self):
        self.assertEqual(b.lien_gmail(COMPTE, message="19a2b3c4d5"),
                         f"https://mail.google.com/mail/?authuser={COMPTE}#drafts?compose=19a2b3c4d5")

    def test_ou_par_son_fil(self):
        self.assertEqual(b.lien_gmail(COMPTE, fil="18ffee01"), f"https://mail.google.com/mail/?authuser={COMPTE}#all/18ffee01")

    def test_refus(self):
        for kw in ({"message": "a/b"}, {"message": "1", "fil": "2"}, {}, {"fil": "x#y"}):
            with self.assertRaises(b.Refus):
                b.lien_gmail(COMPTE, **kw)
        with self.assertRaises(b.Refus):
            b.lien_gmail("pas-une-adresse", message="19a2")
        with self.assertRaises(b.Refus):
            b.lien_gmail("a@b.fr#all/x", message="19a2")

    def test_la_cli_note_le_lien_dans_l_echange(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t).resolve()
            f = r / "70-organisations/atelier/echanges/2026-12-15-relance.md"
            f.parent.mkdir(parents=True)
            f.write_text("---\nobjet: Relance\nbrouillon_gmail: r-123\n---\nCorps.\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = b.main(["lien", "--compte", COMPTE, "--message", "19a2", "--fiche",
                               "70-organisations/atelier/echanges/2026-12-15-relance.md", "--racine", str(r), "--date", "2026-12-15"])
            self.assertEqual(code, 0)
            self.assertIn("#drafts?compose=19a2", out.getvalue())
            fm, corps = b._lire(f)
            self.assertEqual((fm["brouillon_lien"], fm["brouillon_gmail"], corps.strip()),
                             (f"https://mail.google.com/mail/?authuser={COMPTE}#drafts?compose=19a2", "r-123", "Corps."))
            dehors = Path(t).parent / "dehors.md"                         # témoin : hors de l'instance, refusé
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(b.main(["lien", "--compte", COMPTE, "--fil", "1", "--fiche", "../dehors.md",
                                         "--racine", str(r), "--date", "2026-12-15"]), 1)
            self.assertFalse(dehors.exists())


def tearDownModule():
    os.environ.pop("SOLO_DONNEES", None)
    _T.cleanup()


if __name__ == "__main__":
    unittest.main()
