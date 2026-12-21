"""Le retour de la session du 19/12 (C-081) : les alertes du matin qui sonnaient pour rien, la clé inconnue d'un
`update`, le lot de tri sous le quota, le lanceur qui pose le cache de uv. Fictif."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "scripts"))


class Matin(unittest.TestCase):
    def test_c_le_micro_ne_sonne_que_pour_une_prise_de_parole(self):
        import echeance
        self.assertTrue(echeance.a_preparer({"title": "Entretien avec l'école", "description": "10 min de présentation"}))
        self.assertTrue(echeance.a_preparer({"title": "Jury", "description": "venir avec le dossier"}))
        self.assertFalse(echeance.a_preparer({"title": "Brancher le serveur MCP", "description": "code à double facteur"}))
        self.assertFalse(echeance.a_preparer({"title": "Entretien", "description": ""}))   # témoin : sans consigne

    def test_c_les_textes_disent_ce_qui_est_vrai(self):
        brief = (ROOT / "socle/brief.py").read_text(encoding="utf-8")
        self.assertIn('not e.get("fait")', brief)                       # une échéance close se tait
        self.assertIn("echeance_m.a_preparer(a)", brief)
        self.assertIn("`fait: <date>`", (ROOT / ".claude/skills/inbox/SKILL.md").read_text(encoding="utf-8"))


class Suivi(unittest.TestCase):
    def test_b_une_cle_inconnue_est_refusee(self):
        import tracking
        etat = {"actions": [{"id": "ACT-1", "title": "t", "evidence": [], "marque": 1}]}
        self.assertEqual(tracking.cles_inconnues(etat, "actions", {"evidence_add": ["x"], "status": "prete"}), ["evidence_add"])
        self.assertEqual(tracking.cles_inconnues(etat, "actions", {"evidence": [], "marque": 2}), [])  # témoin : connues


class Tri(unittest.TestCase):
    def test_e_le_lot_tient_sous_le_quota_et_dit_quand_il_tourne_en_rond(self):
        import tri
        d = [tri.Decision(fil=str(i), regle="deja-classe") for i in range(4)] + [tri.Decision(fil="9", regle="R1")]
        self.assertIn("-has:userlabels", tri.rapport(d, False))
        avance = d[3:] + [tri.Decision(fil=str(i), regle="R1") for i in range(10, 13)]
        self.assertNotIn("-has:userlabels", tri.rapport(avance, False))                 # témoin : le lot avance
        self.assertIn("default=60", (ROOT / "scripts/tri.py").read_text(encoding="utf-8"))


class Commandes(unittest.TestCase):
    def test_a_aucune_commande_n_appelle_uv_a_la_main(self):
        for f in list((ROOT / ".claude/commands").glob("*.md")) + list((ROOT / ".claude/agents").glob("*.md")):
            if not f.exists():                                                 # un lien vers le socle commun, hors du produit assemblé
                continue
            for n, l in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                with self.subTest(f=f.name, ligne=n):
                    self.assertFalse("uv run" in l and "scripts/" in l and "solo.py" not in l, l)


if __name__ == "__main__":
    unittest.main()
