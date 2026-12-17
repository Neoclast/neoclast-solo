"""Retirer un objectif, rouvrir un jalon abandonné à tort (lot E, 17/12/2026 — C-051 point 3). Après chaque geste, le
suivi reste sain (`tracking.check`) et `objectif` se relit ; rien ne s'écrit sans `--appliquer`."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "socle"))
import objectif as o  # noqa: E402
import objectif_gestes as g  # noqa: E402
from objectif_plan import Refus  # noqa: E402
import test_objectif as to  # noqa: E402

J = to.J


class Gestes(unittest.TestCase):
    """L'instance de banc de test_objectif (ses outils, pas ses tests : ils ne tournent pas deux fois)."""
    setUp, tearDown, ecrire, actions, statuts, valide = (to.Objectif.setUp, to.Objectif.tearDown, to.Objectif.ecrire,
                                                         to.Objectif.actions, to.Objectif.statuts, to.Objectif.valide)

    def sain(self):
        self.assertEqual([e for e in o.tracking.check(o._etat(self.d), self.d) if not e.startswith("Note non indexée")], [])

    def test_retirer(self):
        self.valide()
        (self.d / "canevas").mkdir(exist_ok=True)
        (self.d / "canevas/atelier.yml").write_text("cases:\n  lien: [{texte: x, execute: 'okr:bibli'}]\n", encoding="utf-8")
        with self.assertRaises(Refus):
            g.retirer(self.d, "bibli", "", J, True)                                 # une raison, toujours
        r = g.retirer(self.d, "bibli", "créé par erreur", J, False)
        self.assertEqual(r["canevas"], ["canevas/atelier.yml"])
        self.assertIn("bibli", o.objectifs(self.d))                                 # sans --appliquer : rien
        g.retirer(self.d, "bibli", "créé par erreur", J, True)
        self.assertNotIn("bibli", o.objectifs(self.d))
        self.assertTrue((self.d / "_archive/objectifs/bibli-2026-11-21/RETIRE.md").is_file())
        self.assertEqual(set(self.statuts().values()), {"abandonnee"})
        self.sain()

    def test_retirer_qui_echoue_ne_laisse_rien_a_moitie(self):
        self.valide()
        from unittest import mock
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")), self.assertRaises(OSError):
            g.retirer(self.d, "bibli", "créé par erreur", J, True)
        self.assertIn("bibli", o.objectifs(self.d))
        self.assertFalse((self.d / "objectifs/bibli/RETIRE.md").exists())
        self.assertNotIn("abandonnee", self.statuts().values())

    def test_rouvrir(self):
        self.valide()
        preuve = {"kind": "decision", "reference": "objectifs/bibli/journal.jsonl", "verified_at": o.maintenant(),
                  "verified_by": "utilisateur"}                                  # abandonné à tort (le cas des préfixes)
        o._ecrire(self.d, J, lambda e: [a.update(status="abandonnee", evidence=[*a.get("evidence", []), preuve])
                                        for a in e["actions"] if a["id"] == "OBJ-bibli-J-copie"])
        self.assertEqual(self.statuts()["J-copie"], "abandonnee")
        g.rouvrir(self.d, "bibli", "J-copie", J, False)
        self.assertEqual(self.statuts()["J-copie"], "abandonnee")                   # sans --appliquer : rien
        r = g.rouvrir(self.d, "bibli", "J-copie", J, True)
        self.assertEqual(r["statut"], "prete")
        self.assertEqual(self.statuts()["J-copie"], "prete")
        self.assertEqual(o.journal(o.dossier(self.d, "bibli"))[-1]["quoi"], "rouvert")
        self.sain()
        for jid, attendu in (("J-copie", "seul un jalon abandonné"), ("J-inconnu", "n'est pas un jalon")):
            with self.assertRaisesRegex(Refus, attendu):
                g.rouvrir(self.d, "bibli", jid, J, True)


if __name__ == "__main__":
    unittest.main()
