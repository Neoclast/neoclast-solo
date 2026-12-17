"""L'inventaire des compétences, le plancher CDI à une seule source et le registre des écarts (lot D du plan v2,
16/12/2026 — C-057 d4 et d11, C-058). Témoins : une ligne non validée ne tient jamais, une grille sans bloc de seuils
garde le plancher de config/jobs.yml (F9), une règle de l'utilisateur n'est plus dans le skill commun."""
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

J = date(2026, 12, 16)


class Inventaire(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": []}, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()
        import criteres
        import inventaire
        self.inv, self.crit = inventaire, criteres

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def test_proposer_valider_et_face(self):
        inv = self.inv
        with self.assertRaises(inv.Refus):                                  # témoin : un niveau sans preuve
            inv.proposer(self.d, "Construire et livrer", "Python", "pratiqué")
        inv.proposer(self.d, "Construire et livrer", "Python", "pratiqué", "trois outils internes")
        inv.proposer(self.d, "Construire et livrer", "Java", "pas mon métier", regle="exigé au cœur = PASSE")
        self.assertEqual([r["verdict"] for r in inv.face(self.d, ["Python", "Java", "Rust"])], ["À DISCUTER"] * 3)
        inv.valider(self.d, "Python", J)
        inv.valider(self.d, "java", J)
        r = inv.face(self.d, ["Python 3", "Java", "Rust"])
        self.assertEqual([x["verdict"] for x in r], ["tient", "PASSE", "À DISCUTER"])
        self.assertIn("exigé au cœur = PASSE", r[1]["pourquoi"])
        with self.assertRaises(inv.Refus):                                  # une ligne validée ne se réécrit pas
            inv.proposer(self.d, "Construire et livrer", "Python", "maîtrisé", "x")
        self.assertEqual(inv.hors_sujet(self.d), ["Java"])
        self.assertIn("## Diriger", inv.fichier(self.d).read_text(encoding="utf-8"))   # les familles du gabarit restent

    def test_le_plancher_cdi_a_une_seule_source(self):
        base = {"cdi_salaire_min": 50000, "titres_hors_sujet": ["masseur"]}
        self.crit.poser(self.d, J)
        f = self.d / self.crit.CRITERES
        self.assertEqual(self.crit.regles(self.d, base)["cdi_salaire_min"], None)   # le gabarit dit null : la grille fait foi
        f.write_text(f.read_text(encoding="utf-8").replace("cdi_salaire_min: null", "cdi_salaire_min: 45000"), encoding="utf-8")
        self.assertEqual(self.crit.regles(self.d, base)["cdi_salaire_min"], 45000)
        f.write_text("# ma grille d'avant, sans bloc\n", encoding="utf-8")
        self.assertEqual(self.crit.regles(self.d, base)["cdi_salaire_min"], 50000)  # témoin F9 : config/jobs.yml lue
        self.inv.proposer(self.d, "Construire et livrer", "Java", "pas mon métier")
        self.assertEqual(self.crit.regles(self.d, base)["titres_hors_sujet"], ["masseur"])   # non validée : rien
        self.inv.valider(self.d, "Java", J)
        self.assertEqual(self.crit.regles(self.d, base)["titres_hors_sujet"], ["masseur", "Java"])
        self.assertIn("criteres.regles(racine,", (ROOT / "socle/jobs.py").read_text(encoding="utf-8"))

    def test_deux_sources_dites_au_demarrage(self):
        # C-069 G (17/12) : la grille fait foi, mais une ligne restée dans config/jobs.yml laisse deux sources.
        import liens
        self.crit.poser(self.d, J)
        f = self.d / self.crit.CRITERES
        f.write_text(f.read_text(encoding="utf-8").replace("cdi_salaire_min: null", "cdi_salaire_min: 55000"), encoding="utf-8")
        jobs = self.d / "config/jobs.yml"
        jobs.parent.mkdir(parents=True, exist_ok=True)
        texte = jobs.read_text(encoding="utf-8") if jobs.is_file() else "passe_mecanique:\n  cdi_salaire_min: null\n"
        jobs.write_text(texte.replace("cdi_salaire_min: null", "cdi_salaire_min: 50000"), encoding="utf-8")
        dit = liens.demarrage(self.d)
        self.assertIn("🧹 DEUX SOURCES", dit)
        self.assertIn("(elle dit 50000, la grille dit 55000)", dit)
        jobs.write_text(jobs.read_text(encoding="utf-8").replace("cdi_salaire_min: 50000", "cdi_salaire_min: null"), encoding="utf-8")
        self.assertNotIn("DEUX SOURCES", liens.demarrage(self.d))           # témoin : la ligne retirée (null), silence

    def test_l_ecart_de_la_vitrine_et_le_skill_commun(self):
        f = self.inv.ecart(self.d, "Expert en IA", "CV de vitrine", "je garde cette formule", J)
        self.assertIn("| Expert en IA | CV de vitrine | je garde cette formule | 16/12/2026 |", f.read_text(encoding="utf-8"))
        scoring = (ROOT / ".claude/skills/scoring/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("assistant LLM déjà en\nproduction exigé = PASSE", scoring)           # GO Echo du fondateur, 16/12
        self.assertIn("inventaire face", scoring)


if __name__ == "__main__":
    unittest.main()
