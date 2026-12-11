"""Séance d'essai du 07/12/2026, jour 2 (débrief neutre dans le chantier canevas) : l'autre produit NeoClast proposé par
le moteur dès qu'un canevas parle d'un produit numérique (« qu'il n'ait pas besoin de te tirer les vers du nez »), une
fois par canevas, jamais un produit tu. Données fictives seulement."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import canevas  # noqa: E402
import init  # noqa: E402
import modules  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 7)
CAP = {"projets": [{"id": "produit-numerique", "nom": "Mon produit numérique", "contexte": "professionnel",
                    "description": "vendre mes ateliers en ligne"},
                   {"id": "marche", "nom": "Mes confitures au marché", "contexte": "professionnel",
                    "description": "le stand du samedi"}]}
OFFRE = {"projet": "produit-numerique", "nom": "Mes ateliers de cuisine",
         "cases": {"apporte": ["Des ateliers de cuisine pour débutants"], "pour_qui": ["Des parents pressés"]}}
MARCHE = {"projet": "marche", "nom": "Le stand du samedi",
          "cases": {"apporte": ["Des confitures de saison"], "fais": ["Je cuis le vendredi, je vends le samedi"]}}


class MethodDOffice(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], "cap": CAP}, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def poser(self, nom, dit) -> str:
        (Path(self.t.name) / "dit.yml").write_text(yaml.safe_dump(dit, allow_unicode=True), encoding="utf-8")
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = canevas.main(["poser", nom, "--dit", str(Path(self.t.name) / "dit.yml"), "--racine", str(self.d),
                                 "--date", J.isoformat()])
        self.assertEqual(code, 0, s.getvalue())
        return s.getvalue()

    def test_un_canevas_de_produit_numerique_fait_proposer_method_par_le_moteur(self):
        sortie = self.poser("ateliers", OFFRE)
        self.assertIn("💎 ce canevas parle d'un produit numérique : NeoClast Product Builder IA", sortie)
        self.assertIn("As-tu déjà NeoClast Product Builder IA ?", sortie)
        self.assertIn("modules taire method", sortie)

    def test_temoin_une_fois_par_canevas(self):
        self.poser("ateliers", OFFRE)
        self.assertNotIn("💎", self.poser("ateliers", {**OFFRE, "cases": {**OFFRE["cases"], "lien": ["Une lettre"]}}))

    def test_temoin_un_produit_tu_n_est_jamais_propose(self):
        modules.taire(self.d, "method", True)
        self.assertNotIn("💎", self.poser("ateliers", OFFRE))
        self.assertIn("method", modules.tus(self.d))                                  # le « tu » reste écrit

    def test_temoin_un_canevas_sans_produit_numerique_ne_propose_rien(self):
        self.assertNotIn("💎", self.poser("stand", MARCHE))

    def test_temoin_taire_garde_les_canevas_deja_proposes(self):
        self.poser("ateliers", OFFRE)
        modules.taire(self.d, "method", True)
        modules.taire(self.d, "method", False)
        self.assertNotIn("💎", self.poser("ateliers", OFFRE))                          # déjà proposé sur ce canevas

    def test_le_skill_canevas_dit_la_ligne_du_moteur(self):
        s = (ROOT / ".claude/skills/canevas/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("la ligne `💎` de `canevas poser`", s)


class LaReprise(unittest.TestCase):
    """R12 et R13 (ses mots : « on ne me montre même pas de taper le slash clear » ; « je ne veux plus voir […] cet échec
    de hook ») : le pas-à-pas en trois gestes, et l'ouverture de reprise avec son bloc de fin complet du premier coup."""

    def test_les_gabarits_portent_le_pas_a_pas_et_la_fin_complete(self):
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            t = (ROOT / g).read_text(encoding="utf-8")
            self.assertIn("le pas-à-pas en trois gestes", t, g)
            self.assertIn("bloc de fin complet du\n  premier coup", t, g)

    def test_le_contrat_commun_porte_le_pas_a_pas(self):
        c = ROOT / "socle_commun/_METHODOLOGY/socle/REPRISE.md"
        if not c.is_file():
            self.skipTest("socle commun absent de cette copie")
        t = c.read_text(encoding="utf-8")
        self.assertIn("**Le pas-à-pas, en trois gestes**", t)
        self.assertIn("**le bloc de fin complet du premier coup**", t)
        self.assertIn("✅ Tu peux clear", t)                                         # témoin : la dernière ligne reste


if __name__ == "__main__":
    unittest.main()
