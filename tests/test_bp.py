"""/business-plan (18/11/2026) : le dossier en onze parties, où chaque chiffre dit sa source (📎 preuve, 🧮 calcul, * déclaré)."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import bp  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 18)


class BusinessPlan(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_ouvrir_le_plan_en_onze_parties(self):
        d = bp.nouveau(self.d, "Atelier", J)
        x = bp.verifier_dossier(self.d, "atelier")
        self.assertEqual(x["parties_manquantes"], [])
        self.assertEqual(x["sans_source"], [])                     # le gabarit lui-même passe
        self.assertEqual(len(x["vides"]), 11)
        self.assertEqual(bp.verifier(self.d, J)[0], [])
        with self.assertRaises(bp.Refus):
            bp.nouveau(self.d, "Atelier", J)                       # on reprend, on ne recrée pas
        self.assertTrue((self.d / ".claude/commands/business-plan.md").exists())
        self.assertTrue(d.is_dir())

    def test_chiffre_sans_source_refuse(self):
        d = bp.nouveau(self.d, "Atelier", J)
        f = d / "dossier.md"
        t = f.read_text(encoding="utf-8").replace("## IX. Prévisions sur 3 ans\n",
            "## IX. Prévisions sur 3 ans\nChiffre d'affaires année 1 : 15 000 €\nPoint mort en octobre 2026, 45 clients 🧮\n")
        f.write_text(t, encoding="utf-8")
        x = bp.verifier_dossier(self.d, "atelier")
        self.assertEqual([l for _, l in x["sans_source"]], ["Chiffre d'affaires année 1 : 15 000 €"])
        self.assertNotIn("IX.", x["vides"])
        self.assertTrue(any(b.startswith("SOURCE") for b in bp.verifier(self.d, J)[0]))
        f.write_text(t.replace("15 000 €", "15 000 € *"), encoding="utf-8")     # déclaré, assumé
        self.assertEqual(bp.verifier(self.d, J)[0], [])

    def test_temoin_plan_ampute(self):
        d = bp.nouveau(self.d, "Atelier", J)
        f = d / "dossier.md"
        f.write_text(f.read_text(encoding="utf-8").replace("## X. Engagements du candidat", "## Engagements"), encoding="utf-8")
        self.assertTrue(any(b.startswith("PLAN") for b in bp.verifier(self.d, J)[0]))

    def test_dates_et_annees_ne_sont_pas_des_chiffres(self):
        self.assertEqual(bp.sans_source("Création le 01/04/2025\nHorizon 2027, version 2.1\nSur 3 ans"), [])

    def test_done_en_ligne_de_commande(self):
        bp.nouveau(self.d, "Atelier", J)
        r = subprocess.run([sys.executable, str(ROOT / "scripts/done.py"), "business-plan", "--racine", str(self.d),
                            "--journal", str(self.d / "journal/commandes.md"), "--date", "2026-11-18"],
                           capture_output=True, text=True, env=dict(os.environ, SOLO_DONNEES=str(self.d)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
