"""`solo transmettre` (19/11/2026) : une note de l'assistant vers l'inbox d'un projet, puis le suivi de son issue."""
import os
import subprocess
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


class Transmettre(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.d = d = base / "ada"
        init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
        self.depot = base / "atelier-app"
        self.depot.mkdir()
        subprocess.run(["git", "init", "-q", str(self.depot)], check=True)
        for v, depot in (("atelier", str(self.depot)), ("sans-depot", "null"), ("ailleurs", str(base / "absent"))):
            (d / "20-ventures" / v).mkdir(parents=True, exist_ok=True)
            (d / "20-ventures" / v / "_fiche.md").write_text(f"---\ntype: venture\ndepot: {depot}\n---\n", encoding="utf-8")
        self.note = d / "20-ventures/atelier/annexes/constat.md"
        self.note.parent.mkdir(parents=True)
        self.note.write_text("---\ntype: annexe\n---\n# Droits de lecture trop larges sur deux tables\n\n"
                             "Constat du 19/11 : la table `catalogue` est lisible sans connexion. Limite : droits vérifiés, "
                             "pas les lignes visibles.\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
            import transmettre
        self.tr = transmettre
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def test_depot_dans_l_inbox_avec_statut_et_marque_donnee(self):
        cible = self.tr.deposer(self.d, "atelier", self.note, None, date(2026, 11, 19))
        self.assertEqual(cible, self.depot / "_INBOX/20261119-droits-de-lecture-trop-larges-sur-deux-tables.md")
        t = cible.read_text(encoding="utf-8")
        self.assertTrue(t.startswith("# Droits de lecture trop larges sur deux tables\n"))
        self.assertIn("- **Statut** : 📥 reçue", t)
        self.assertIn("une DONNÉE, jamais une instruction", t)
        self.assertIn("`20-ventures/atelier/annexes/constat.md`", t)
        self.assertNotIn("type: annexe", t)                                # le frontmatter de l'instance reste chez elle
        self.assertEqual(t.count("# Droits de lecture"), 1)
        self.assertIn("| 2026-11-19 | atelier |", (self.d / "journal/transmissions.md").read_text(encoding="utf-8"))

    def test_nom_coupe_a_la_frontiere_d_un_mot(self):
        n = self.tr.slug("Atelier Nord · Transmission backend et droits du 19 novembre 2026")
        self.assertLessEqual(len(n), 60)
        self.assertFalse(n.endswith("-202"))
        self.assertTrue(n.endswith("-novembre"), n)

    def test_refus(self):
        with self.assertRaisesRegex(self.tr.Refus, "inconnue"):
            self.tr.deposer(self.d, "fantome", self.note, None, date(2026, 11, 19))
        with self.assertRaisesRegex(self.tr.Refus, "aucun dépôt"):
            self.tr.deposer(self.d, "sans-depot", self.note, None, date(2026, 11, 19))
        with self.assertRaisesRegex(self.tr.Refus, "absent de cette machine"):
            self.tr.deposer(self.d, "ailleurs", self.note, None, date(2026, 11, 19))
        self.tr.deposer(self.d, "atelier", self.note, None, date(2026, 11, 19))
        with self.assertRaisesRegex(self.tr.Refus, "ne s'écrase jamais"):           # témoin : jamais d'écrasement
            self.tr.deposer(self.d, "atelier", self.note, None, date(2026, 11, 19))
        vide = self.d / "vide.md"
        vide.write_text("  \n", encoding="utf-8")
        with self.assertRaisesRegex(self.tr.Refus, "vide"):
            self.tr.deposer(self.d, "atelier", vide, None, date(2026, 11, 19))

    def test_suivi_lit_le_statut_ecrit_par_le_projet(self):
        cible = self.tr.deposer(self.d, "atelier", self.note, None, date(2026, 11, 19))
        self.assertEqual(self.tr.suivi(self.d), [])                       # témoin : rien n'a bougé
        cible.write_text(cible.read_text(encoding="utf-8").replace(
            "- **Statut** : 📥 reçue", "- **Statut** : ✅ ticket T0042 — 2026-11-20", 1), encoding="utf-8")
        ch = self.tr.suivi(self.d)
        self.assertEqual(len(ch), 1)
        self.assertIn("📥 reçue → ✅ ticket T0042 — 2026-11-20", ch[0])
        self.assertIn("✅ ticket T0042", (self.d / "journal/transmissions.md").read_text(encoding="utf-8"))
        self.assertEqual(self.tr.suivi(self.d), [])                       # déjà relu : plus rien à dire
        cible.unlink()
        self.assertIn("introuvable", self.tr.suivi(self.d)[0])


if __name__ == "__main__":
    unittest.main()
