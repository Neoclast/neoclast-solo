"""/formation (18/11/2026) : une formation se crée avec un objectif, se suit par séances notées, ne se déclare acquise
qu'avec une séance et un exercice au résultat réel ; née d'une offre, elle l'inscrit dans l'opportunité."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 18)


class Formation(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_module_pour_tous(self):
        self.assertTrue((self.d / ".claude/commands/formation.md").exists())
        self.assertTrue((self.d / "formations").is_dir())

    def test_creer_puis_suivre(self):
        d = formation.nouvelle(self.d, "Python pour l'automatisation", "guide", "écrire seul un script qui trie mes factures", J,
                               echeance="2026-12-15", projet="atelier")
        self.assertEqual(d.name, "python-pour-l-automatisation")
        for f in ("README.md", "seances.md", "fiches/01-notions.md", "exercices/01-exercice.md"):
            self.assertTrue((d / f).is_file(), f)
        readme = (d / "README.md").read_text(encoding="utf-8")
        self.assertIn("projet **atelier**", readme)
        self.assertIn("Pratique guidée", readme)
        self.assertEqual(formation.etat(self.d, J)[0]["statut"], "en_cours")
        self.assertEqual(formation.seance(self.d, d.name, 40, "les listes et les boucles", J, "les fichiers"), 1)
        x = formation.etat(self.d, date(2026, 11, 30))[0]
        self.assertTrue(x["due"])                                        # 12 jours sans séance : /routine-matin la propose
        self.assertIn("séance due", formation.resume(formation.etat(self.d, date(2026, 11, 30))))
        self.assertFalse(formation.etat(self.d, date(2026, 11, 20))[0]["due"])

    def test_temoins_creation_refusee(self):
        with self.assertRaises(formation.Refus):
            formation.nouvelle(self.d, "RAG", "expert", "x", J)                  # niveau inconnu
        with self.assertRaises(formation.Refus):
            formation.nouvelle(self.d, "RAG", "guide", "", J)                    # sans objectif
        with self.assertRaises(formation.Refus):
            formation.nouvelle(self.d, "RAG", "guide", "x", J, offre="70-organisations/rien.md")
        with self.assertRaises(formation.Refus):
            formation.nouvelle(self.d, "RAG", "guide", "x", J, echeance="2026-11-01")
        self.assertFalse(list((self.d / "formations").iterdir()))
        formation.nouvelle(self.d, "RAG", "guide", "x", J)
        with self.assertRaises(formation.Refus):                                 # on reprend, on ne recrée pas
            formation.nouvelle(self.d, "RAG", "autonome", "y", J)

    def test_acquise_exige_seance_et_exercice(self):
        d = formation.nouvelle(self.d, "RAG", "autonome", "construire un petit RAG sur mes fiches", J)
        with self.assertRaises(formation.Refus):                                 # rien de fait
            formation.acquise(self.d, "rag", "j'ai compris", J)
        formation.seance(self.d, "rag", 70, "découpage, embeddings, recherche", J, type_="exercice")
        with self.assertRaises(formation.Refus):                                 # séance, mais exercice vide
            formation.acquise(self.d, "rag", "j'ai compris", J)
        ex = d / "exercices/01-exercice.md"
        ex.write_text(ex.read_text(encoding="utf-8").replace(formation.RESULTAT_VIDE, "RAG sur 12 fiches, 4/5 réponses justes"), encoding="utf-8")
        formation.acquise(self.d, "rag", "labo-rag : 4/5 réponses justes, témoin sans RAG 1/5", J)
        self.assertEqual(formation.etat(self.d, J)[0]["statut"], "acquise")
        self.assertEqual(formation.verifier(self.d, J)[0], [])
        with self.assertRaises(formation.Refus):                                 # plus de séance sur une formation acquise
            formation.seance(self.d, "rag", 80, "x", J)

    def test_nee_d_une_offre_l_inscrit(self):
        o = self.d / "70-organisations/exemple/20261118_cdi_product-builder.md"
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_text("---\ntype: opportunite\n---\nL'offre.\n", encoding="utf-8")
        rel = str(o.relative_to(self.d))
        d = formation.nouvelle(self.d, "RAG", "guide", "tenir le test technique", J, offre=rel)
        formation.seance(self.d, d.name, 60, "x", J, type_="exercice")
        ex = d / "exercices/01-exercice.md"
        ex.write_text(ex.read_text(encoding="utf-8").replace(formation.RESULTAT_VIDE, "fait"), encoding="utf-8")
        ecrits = formation.acquise(self.d, d.name, "mini-test fait en 1 h 30", J)
        self.assertIn(rel, ecrits)
        self.assertIn("🧪 testé le 18/11/2026", o.read_text(encoding="utf-8"))

    def test_done_refuse_une_acquise_trafiquee(self):
        d = formation.nouvelle(self.d, "TVA", "decouverte", "expliquer l'autoliquidation", J)
        t = (d / "README.md").read_text(encoding="utf-8").replace("statut: en_cours", "statut: acquise")
        (d / "README.md").write_text(t, encoding="utf-8")                        # témoin : acquise à la main, sans preuve
        self.assertTrue(any(b.startswith("PREUVE") for b in formation.verifier(self.d, J)[0]))


    def test_done_en_ligne_de_commande(self):
        import subprocess
        for cmd in ("formation", "experts"):
            r = subprocess.run([sys.executable, str(ROOT / "scripts/done.py"), cmd, "--racine", str(self.d),
                                "--journal", str(self.d / "journal/commandes.md"), "--date", "2026-11-18"],
                               capture_output=True, text=True, env=dict(os.environ, SOLO_DONNEES=str(self.d)))
            self.assertEqual(r.returncode, 0, cmd + " : " + r.stdout + r.stderr)
            self.assertIn(f"✅ {cmd} fini", r.stdout)

if __name__ == "__main__":
    unittest.main()
