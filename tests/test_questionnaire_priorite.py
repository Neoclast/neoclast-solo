"""Lot D du premier contact (02/12/2026, séance « essai ») : le questionnaire part de la priorité n° 1.

- F7 : plusieurs publics à l'amorce se gardent tous ; le premier ouvre le pitch.
- F8 : parler de son travail sur les réseaux pros (`marketing`) n'exige plus de vendre une offre (`catalogue`).
- G1 : une même adresse donnée pour deux boîtes est refusée (une seule boîte suffit)."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402


def creer(**rep):
    t = tempfile.TemporaryDirectory()
    d = Path(t.name).resolve() / "ada"
    ops = init.plan({**test_init.REP, **rep}, d, date(2026, 12, 2))
    init.appliquer(ops, d)
    return t, d, ops


class Priorite(unittest.TestCase):
    def test_plusieurs_publics_le_premier_ouvre_le_pitch(self):
        t, d, _ = creer(amorce={"reponse": "Je dessine des interfaces.", "public": ["recruteur-rh", "pro-tech"]})
        with t:
            r = (d / "60-strategie/discours/reponses.md").read_text(encoding="utf-8")
            self.assertIn("public : recruteur-rh\naussi : pro-tech\n", r)
            import os
            from unittest import mock
            with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
                import promoter
                self.assertEqual(promoter.amorce(d)["public"], "recruteur-rh")

    def test_temoin_un_seul_public_inchange(self):
        t, d, _ = creer(amorce={"reponse": "Je dessine des interfaces.", "public": "recruteur-rh"})
        with t:
            r = (d / "60-strategie/discours/reponses.md").read_text(encoding="utf-8")
            self.assertIn("public : recruteur-rh\n\n", r)
            self.assertNotIn("aussi :", r)

    def test_un_public_inconnu_refuse(self):
        with self.assertRaises(init.Refus):
            init.plan({**test_init.REP, "amorce": {"reponse": "x", "public": ["recruteur-rh", "martien"]}},
                      Path(tempfile.mkdtemp()) / "ada", date(2026, 12, 2))

    def test_reseaux_pros_sans_catalogue(self):
        t, d, _ = creer(modules=["marketing"], priorites=[])
        with t:
            mods = (d / "config/instance.yml").read_text(encoding="utf-8")
            self.assertIn("marketing", mods)
            self.assertNotIn("catalogue", mods)

    def test_meme_adresse_pour_deux_boites_refusee(self):
        with self.assertRaisesRegex(init.Refus, "une seule boîte suffit"):
            init.plan({**test_init.REP, "modules": ["email"], "priorites": [], "comptes": {"pro": "lou@exemple.fr", "perso": "Lou@exemple.fr "}},
                      Path(tempfile.mkdtemp()) / "ada", date(2026, 12, 2))

    def test_temoin_deux_adresses_differentes(self):
        init.plan({**test_init.REP, "modules": ["email"], "priorites": [], "comptes": {"pro": "lou@exemple.fr", "perso": "lou.m@exemple.fr"}},
                  Path(tempfile.mkdtemp()) / "ada", date(2026, 12, 2))


if __name__ == "__main__":
    unittest.main()
