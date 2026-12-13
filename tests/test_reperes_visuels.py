"""Les repères visuels de l'assistant (30/11/2026, contribution d'une instance, décision du mainteneur) : 💬 le but
expliqué · 💎 un produit NeoClast · 🔥 une idée captée · ✨📚 une idée intégrée · 📚 une ressource archivée. Une
instance existante les reçoit par `--maj-reglages` ; 💎 n'a plus d'autre sens dans le produit."""
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import gabarit  # noqa: E402
import init  # noqa: E402

TITRE = "Les repères visuels"


class ReperesVisuels(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire",
                                  "modules": [], "priorites": ["projets"], "outil": "les-deux",
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def bloc(self, doc):
        return next((b for s, t, b in gabarit.blocs((self.d / doc).read_text(encoding="utf-8")) if t == TITRE), None)

    @requis
    def test_une_instance_neuve_porte_les_cinq_reperes(self):
        for doc in gabarit.DOCS:
            b = self.bloc(doc)
            self.assertIsNotNone(b, doc)
            for r in ("`💬`", "`💎`", "`🔥`", "`✨📚`", "`📚`", "jamais en décoration", "que Lou fasse confiance"):
                self.assertIn(r, b, doc)

    @requis
    def test_une_instance_d_avant_les_recoit_dans_ses_regles(self):
        (self.d / gabarit.REGISTRE).unlink()
        for doc in gabarit.DOCS:
            f = self.d / doc
            f.write_text(f.read_text(encoding="utf-8").replace(self.bloc(doc) + "\n", ""), encoding="utf-8")
            self.assertIsNone(self.bloc(doc), doc)                                         # témoin : absent
        ops, _ = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        for doc in gabarit.DOCS:
            texte = (self.d / doc).read_text(encoding="utf-8")
            self.assertIn(TITRE, texte.split("## Règles permanentes", 1)[1], doc)

    @requis
    def test_le_diamant_ne_dit_plus_que_neoclast(self):
        for p in ROOT.rglob("*.md"):
            if any(x in p.parts for x in (".venv", "node_modules", "tests")):
                continue
            for ligne in p.read_text(encoding="utf-8").splitlines():
                if "💎" in ligne:
                    self.assertTrue("`💎`" in ligne or "NeoClast" in ligne, f"{p.relative_to(ROOT)} : {ligne.strip()}")


if __name__ == "__main__":
    unittest.main()
