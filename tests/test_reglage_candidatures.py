"""Le rythme des candidatures ouvertes est un réglage de l'instance (10/12/2026, consolidation, question 5) :
`config/relances.yml` § `candidatures_ouvertes`. Une instance d'avant, sans la clé, garde les valeurs d'avant."""
import json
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
_INST = tempfile.TemporaryDirectory()                                       # `fiches` lit l'instance dès l'import
(Path(_INST.name) / "config").mkdir()
(Path(_INST.name) / "config/instance.yml").write_text("assistant: Ada\ncli: ada\nprotagoniste:\n  prenom: Lou\n", encoding="utf-8")
with mock.patch.dict(os.environ, {"SOLO_DONNEES": _INST.name}):          # le temps de l'import seulement
    import prospection  # noqa: E402

JOUR = date(2026, 12, 10)                                                   # un jeudi


class Reglage(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "suivi").mkdir()
        (self.d / "suivi/etat.json").write_text(json.dumps({"actions": [], "liaisons": []}), encoding="utf-8")
        for i in range(2):                                                  # deux candidatures ouvertes ce jour
            e = self.d / f"70-organisations/org-{i}/echanges/20261210_candidature.md"
            e.parent.mkdir(parents=True)
            (e.parent.parent / "_fiche.md").write_text("---\ntype: organisation\nnom: Org\n---\n", encoding="utf-8")
            e.write_text(f"---\ntype: echange\ntype_echange: candidature\ncree: {JOUR.isoformat()}\nstatut: envoye\n---\nx\n",
                         encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def reserves(self):
        return prospection.verifier(self.d, JOUR, linter=lambda p: {"lint": "ok"})[1]

    def test_sans_reglage_rien_ne_change(self):
        self.assertEqual(prospection.reglage(self.d), prospection.DEFAUT)
        self.assertEqual(prospection.DEFAUT["par_jour"], 3)
        self.assertEqual(self.reserves(), ["2 candidature(s) sur 3 visées ce jour ouvré"])   # témoin : la réserve d'avant

    def test_son_rythme_est_suivi(self):
        (self.d / "config").mkdir()
        (self.d / "config/relances.yml").write_text("delais: {offre: 10}\ncandidatures_ouvertes:\n  par_jour: 2\n",
                                                    encoding="utf-8")
        self.assertEqual(self.reserves(), [])
        r = prospection.reglage(self.d)
        self.assertEqual((r["par_jour"], r["par_semaine"]), (2, 15))       # une clé absente garde sa valeur par défaut

    def test_le_gabarit_porte_les_memes_chiffres(self):
        g = yaml.safe_load((ROOT / "templates/config/relances.yml").read_text(encoding="utf-8"))["candidatures_ouvertes"]
        for cle in ("par_jour", "par_semaine", "organismes_par_seance", "segments"):
            with self.subTest(cle=cle):
                self.assertEqual(g[cle], prospection.DEFAUT[cle])
        self.assertEqual(g["zone"], "")                                     # un inconnu n'hérite d'aucune zone

    def test_la_page_cite_le_champ_que_l_ajout_exige(self):
        """21/12, quatre essais réels : l'action de relance était refusée au premier `add`, la page ne citant pas `due`
        (exigé par `tracking`). La page le cite, avec sa forme."""
        t = (ROOT / ".claude/skills/prospecting/organismes.md").read_text(encoding="utf-8")
        bloc = t.split("**une action par candidature**", 1)[1].split("③", 1)[0]
        self.assertIn('`due` = `{"text":', bloc)
        self.assertIn("`due` attendu", (ROOT / "socle/tracking.py").read_text(encoding="utf-8"))   # l'exigence existe

    def test_la_commande_lit_le_reglage(self):
        t = (ROOT / ".claude/skills/prospecting/organismes.md").read_text(encoding="utf-8")
        self.assertIn("§ `candidatures_ouvertes`", t)
        self.assertNotIn("Est parisien", t)
        self.assertNotIn("3 candidatures ouvertes par jour", t)


if __name__ == "__main__":
    unittest.main()
