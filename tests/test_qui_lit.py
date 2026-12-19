"""Qui lit quoi dans le custom d'une instance (C-074 B) et la couche déclarée de la page des canevas (C-074 A)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import maj_custom  # noqa: E402
import perso  # noqa: E402
import canevas_couche  # noqa: E402


class QuiLit(unittest.TestCase):
    """Le cas réel, fictif ici : une couche de page, seule à lire un fichier de données."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "config").mkdir()
        (self.d / "canevas").mkdir()
        (self.d / "canevas/couche.js").write_text("fetch('canevas/donnees-plus.json')\n", encoding="utf-8")
        (self.d / "canevas/donnees-plus.json").write_text("{}\n", encoding="utf-8")
        (self.d / "canevas/autre.md").write_text("rien\n", encoding="utf-8")
        perso.ecrire(self.d, [{"chemin": c, "quoi": "q", "pourquoi": "p"}
                              for c in ("canevas/couche.js", "canevas/donnees-plus.json", "canevas/autre.md")])

    def tearDown(self):
        self.t.cleanup()

    def test_le_bloc_dit_qui_cite_quoi(self):
        bloc = maj_custom.touche(self.d, [])
        self.assertIn("🔗 canevas/donnees-plus.json ← cité par canevas/couche.js", bloc)
        self.assertNotIn("canevas/autre.md ←", bloc)                                     # témoin : cité par personne

    def test_retirer_le_seul_lecteur_est_refuse(self):
        with self.assertRaisesRegex(perso.Refus, "seul à lire canevas/donnees-plus.json"):
            perso.retirer(self.d, "canevas/couche.js")
        self.assertEqual(len(perso.lire(self.d)), 3)                                     # rien d'écrit
        self.assertTrue(perso.retirer(self.d, "canevas/autre.md"))                       # témoin : il ne lit rien

    def test_un_lecteur_archive_laisse_un_orphelin_et_le_bloc_le_dit(self):
        (self.d / "canevas/_archive").mkdir()
        (self.d / "canevas/couche.js").rename(self.d / "canevas/_archive/couche.js")
        perso.ecrire(self.d, [e for e in perso.lire(self.d) if e["chemin"] != "canevas/couche.js"])
        self.assertIn("⚠️ canevas/donnees-plus.json : son seul lecteur est archivé", maj_custom.touche(self.d, []))


    def test_un_point_d_entree_n_est_jamais_orphelin(self):
        """C-080 D : un skill ou une commande se lance par son nom ; son lecteur archivé ne le rend pas orphelin."""
        (self.d / ".claude/commands").mkdir(parents=True)
        (self.d / ".claude/commands/bilan.md").write_text("mon bilan\n", encoding="utf-8")
        (self.d / "canevas/couche.js").write_text("voir .claude/commands/bilan.md\n", encoding="utf-8")
        perso.ecrire(self.d, perso.lire(self.d) + [{"chemin": ".claude/commands/bilan.md", "quoi": "q", "pourquoi": "p"}])
        self.assertTrue(perso.retirer(self.d, "canevas/couche.js"))                      # n'en est pas le seul lecteur utile
        (self.d / "canevas/_archive").mkdir()
        (self.d / "canevas/couche.js").rename(self.d / "canevas/_archive/couche.js")
        bloc = maj_custom.touche(self.d, [])
        self.assertNotIn("bilan.md : son seul lecteur", bloc)
        self.assertFalse(maj_custom.entree("canevas/donnees-plus.json"))                  # témoin : une donnée l'est

class Couche(unittest.TestCase):
    PAGE = '<html><body><section id="liaisons"></section><div id="instance-apres-liaisons"></div></body></html>'

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "canevas").mkdir()

    def tearDown(self):
        self.t.cleanup()

    def test_sans_couche_la_page_ne_change_pas(self):
        self.assertEqual(canevas_couche.joindre(self.d, self.PAGE, False, ValueError), (self.PAGE, []))

    def test_une_couche_jointe_avec_l_empreinte_de_son_script(self):
        (self.d / canevas_couche.COUCHE).write_text('<div id="mon-schema"></div><script>x()</script>', encoding="utf-8")
        page, empreintes = canevas_couche.joindre(self.d, self.PAGE, False, ValueError)
        self.assertIn('<div id="mon-schema"></div><script>x()</script>\n</body>', page)
        self.assertEqual(len(empreintes), 1)
        self.assertEqual(canevas_couche.joindre(self.d, self.PAGE, True, ValueError), (self.PAGE, []))   # jamais en partage

    def test_un_id_repris_ou_un_script_qui_charge_sont_refuses(self):
        for texte, attendu in (('<section id="liaisons"></section>', "liaisons"), ('<script src="x.js"></script>', "src=")):
            (self.d / canevas_couche.COUCHE).write_text(texte, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, attendu):
                canevas_couche.joindre(self.d, self.PAGE, False, ValueError)


if __name__ == "__main__":
    unittest.main()
