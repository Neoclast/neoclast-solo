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
    setUp, tearDown, ecrire, actions, statuts, valide, prouve = (to.Objectif.setUp, to.Objectif.tearDown, to.Objectif.ecrire,
                                                         to.Objectif.actions, to.Objectif.statuts, to.Objectif.valide, to.Objectif.prouve)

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

    def poser_autour(self):
        (self.d / "canevas").mkdir(exist_ok=True)
        (self.d / "canevas/atelier.yml").write_text("# à moi\ncases:\n  lien: [{texte: x, execute: 'okr:bibli'}, "
                                                    "{texte: y, execute: 'okr:bibli-2'}]\n", encoding="utf-8")
        (self.d / "notes.md").write_text(f"Voir objectifs/bibli/{o.PLAN}\n", encoding="utf-8")

    def test_renommer(self):
        # v0.1.7 lot 4 (C-051) : renommer l'identifiant d'un objectif, d'un geste, partout
        self.valide()
        self.prouve("J-copie")
        self.poser_autour()
        avant = self.statuts()
        self.assertIn('["objectif", "renommer"]', (ROOT / "scripts/solo.py").read_text(encoding="utf-8"))
        r = g.renommer(self.d, "bibli", "livres", J, False)
        self.assertEqual((r["canevas"], r["ailleurs"]), (["canevas/atelier.yml"], ["notes.md"]))
        self.assertIn("bibli", o.objectifs(self.d))                                 # sans --appliquer : rien
        for nouveau, attendu in (("bibli", "un autre nom"), ("Livres", "un autre nom")):
            with self.subTest(nouveau), self.assertRaisesRegex(Refus, attendu):
                g.renommer(self.d, "bibli", nouveau, J, True)
        g.renommer(self.d, "bibli", "livres", J, True)
        self.assertEqual(o.objectifs(self.d), ["livres"])
        self.assertEqual(self.statuts("livres"), avant)                             # mêmes jalons, mêmes états
        self.assertEqual(self.actions("bibli"), {})
        a = self.actions("livres")
        self.assertTrue(all(x["source"] == f"objectifs/livres/{o.PLAN}" for x in a.values()))
        self.assertTrue(all(d["action_id"].startswith("OBJ-livres-") for x in a.values() for d in x.get("dependencies", [])))
        self.assertTrue(any(e.get("reference", "").startswith("objectifs/livres/") for x in a.values()
                            for e in x.get("evidence", [])))
        ref = o.reference(o.journal(o.dossier(self.d, "livres")))
        self.assertEqual(ref["plan"]["slug"], "livres")
        self.assertIn("okr:livres'", (self.d / "canevas/atelier.yml").read_text(encoding="utf-8"))
        self.assertIn("okr:bibli-2'", (self.d / "canevas/atelier.yml").read_text(encoding="utf-8"))   # un autre nom : intact
        self.assertTrue((self.d / "canevas/atelier.yml").read_text(encoding="utf-8").startswith("# à moi"))
        self.assertEqual((self.d / "notes.md").read_text(encoding="utf-8"), f"Voir objectifs/bibli/{o.PLAN}\n")   # dit, pas réécrit
        self.sain()
        o.prouver(self.d, "livres", "J-bilan", J, observation="bilan fait")         # la vie continue sous le nouveau nom
        self.assertEqual(self.statuts("livres")["J-bilan"], "terminee")
        with self.assertRaisesRegex(Refus, "déjà pris"):
            (self.d / "objectifs/autre").mkdir()
            (self.d / "objectifs/autre" / o.PLAN).write_text("x: 1\n", encoding="utf-8")
            g.renommer(self.d, "livres", "autre", J, True)

    def test_renommer_refuse_une_archive_et_une_validation_commencee(self):
        self.valide()
        from unittest import mock
        with mock.patch.object(o.tracking, "archive_index", return_value={"OBJ-bibli-J-vieux": {}}), \
                self.assertRaisesRegex(Refus, "preuve figée"):
            g.renommer(self.d, "bibli", "livres", J, False)
        with mock.patch.object(o.tracking, "archive_index", return_value={"OBJ-bibliotheque-J-x": {}}):
            g.renommer(self.d, "bibli", "livres", J, False)                         # témoin : l'archive d'un autre
        d = o.dossier(self.d, "bibli")
        debut = next(x for x in o.journal(d) if x["quoi"] == "validation_commencee")
        o._journaliser(d, {**{k: v for k, v in debut.items() if k != "date"}, "version": 9}, J)
        with self.assertRaisesRegex(Refus, "validation est commencée"):
            g.renommer(self.d, "bibli", "livres", J, False)

    def test_renommer_qui_echoue_ne_laisse_rien_a_moitie(self):
        self.valide()
        self.poser_autour()
        d = self.d / "objectifs/bibli"
        textes = {f: f.read_text(encoding="utf-8") for f in (d / o.PLAN, d / o.JOURNAL, self.d / "canevas/atelier.yml")}
        ids = sorted(self.actions())
        from unittest import mock
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")), self.assertRaises(OSError):
            g.renommer(self.d, "bibli", "livres", J, True)
        self.assertEqual(o.objectifs(self.d), ["bibli"])
        self.assertFalse((self.d / "objectifs/livres").exists())
        self.assertFalse((d / "RENOMME.md").exists())
        self.assertEqual({f: f.read_text(encoding="utf-8") for f in textes}, textes)
        self.assertEqual(sorted(self.actions()), ids)
        self.sain()


if __name__ == "__main__":
    unittest.main()
