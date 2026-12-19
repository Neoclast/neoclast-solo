"""La note de version livrée avec le moteur, jouée par /update-assistant (v0.1.10). Fictif."""
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import notes_version as nv  # noqa: E402

NOTE = """# solo v9.9.9 — note de version
**D'abord, rien ne s'écrase.** 1. Commite tout ce qui est en cours, puis fais l'inventaire.
2. Montre l'AVANT → APRÈS et migre sur son oui ; son custom gardé part par `/contribute` (une fiche) ; le remplacé
   part en archive quand plus aucun fichier custom ne le lit.
   - **Concerne ton instance si** `config/relances.yml` existe : rien à migrer sinon.
"""


class Notes(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.m, self.r = Path(self.t.name) / "moteur", Path(self.t.name) / "instance"
        (self.m / "notes").mkdir(parents=True)
        self.r.mkdir()
        for v in ("v0.1.9-beta", "v0.1.10-beta", "v0.1.10-beta.1"):
            (self.m / "notes" / f"{v}.md").write_text(NOTE, encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_l_ordre_des_versions(self):
        self.assertEqual([v for v, _ in nv.notes(self.m)], ["v0.1.9-beta", "v0.1.10-beta", "v0.1.10-beta.1"])
        self.assertLess(nv.cle("v0.1.10-beta"), nv.cle("v0.1.10"))                    # la bêta avant la finale

    def test_sans_registre_la_derniere_seule_puis_ce_qui_n_est_pas_joue(self):
        self.assertEqual([v for v, _ in nv.a_jouer(self.r, self.m)], ["v0.1.10-beta.1"])  # pas l'historique
        self.assertFalse((self.r / nv.REGISTRE).exists())                              # lire n'écrit rien
        self.assertTrue(nv.marquer(self.r, "v0.1.10-beta.1", self.m))
        self.assertFalse(nv.marquer(self.r, "v0.1.10-beta.1", self.m))                 # pas en double
        self.assertEqual([v for v, _ in nv.a_jouer(self.r, self.m)], ["v0.1.9-beta", "v0.1.10-beta"])
        with self.assertRaises(ValueError):                                             # témoin : version inconnue
            nv.marquer(self.r, "v7.0.0", self.m)

    def test_une_instance_neuve_a_deja_joue_les_notes_de_son_moteur(self):
        import gabarit
        ecrits = {}
        with unittest.mock.patch.object(nv, "MOTEUR", self.m):
            gabarit.registres_neufs(lambda rel, txt: ecrits.__setitem__(rel, txt), {"CLAUDE.md": ["Règle"]})
            (self.r / "config").mkdir()
            (self.r / nv.REGISTRE).write_text(ecrits[nv.REGISTRE], encoding="utf-8")
            self.assertEqual(nv.a_jouer(self.r), [])                                    # rien à migrer au premier jour
            (self.m / "notes" / "v0.1.11-beta.md").write_text(NOTE, encoding="utf-8")
            self.assertEqual([v for v, _ in nv.a_jouer(self.r)], ["v0.1.11-beta"])       # la suivante arrive
        self.assertIn(gabarit.REGISTRE, ecrits)                                         # le registre des règles reste

    def test_la_garde_d_une_note_publique(self):
        self.assertEqual(nv.verifier(NOTE, livree=True), [])
        prive = NOTE + "   - Concerne ton instance si tes fiches C-074 le disent, comme le 17/12. Envoie-moi tout.\n"
        m = " ".join(nv.verifier(prive, livree=True))
        for mot in ("numéro de fiche", "tes fiches", "date propre", "envoie-moi"):
            self.assertIn(mot, m)
        self.assertTrue(nv.verifier(NOTE.replace("Concerne ton instance si", "Si"), livree=True))
        self.assertTrue(nv.verifier(NOTE + "   - Remplace ta couche par la page.\n", livree=True))  # ordre d'écraser
        self.assertEqual(nv.verifier(NOTE.replace("Concerne ton instance si", "Si")), [])          # message tendu : libre

    def test_chaque_note_livree_passe_la_garde(self):
        for v, p in nv.notes():
            with self.subTest(note=v):
                self.assertEqual(nv.verifier(p.read_text(encoding="utf-8"), livree=True), [])


if __name__ == "__main__":
    unittest.main()
