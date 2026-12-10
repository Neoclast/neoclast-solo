"""`solo ranger` (25/11/2026) : déplacer ce que l'utilisateur a validé, rien d'autre ; tout s'annule."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 25)
T0 = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)


class Ranger(unittest.TestCase):
    def setUp(self):
        import yaml
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.d = d = base / "ada"
        init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
        self.b = base / "Bureau"
        self.cote = base / "À vérifier"
        for f, texte in (("recette.txt", "farine"), ("vieux.log", "log"), ("notes.txt", "notes"), ("copie.txt", "notes"),
                         ("faux-jumeau.txt", "nopes"), ("set.wav", "RIFF"), ("Cuisine/tarte.txt", "pommes"),
                         ("Cuisine/recette-bis.txt", "x"), ("Sons/live.wav", "RIFF"), ("Vrac/a.txt", "a")):
            (self.b / f).parent.mkdir(parents=True, exist_ok=True)
            (self.b / f).write_text(texte, encoding="utf-8")
        (base / "ailleurs.txt").write_text("hors racine", encoding="utf-8")
        f = d / "config/rangement.yml"
        f.write_text(yaml.safe_dump({**yaml.safe_load(f.read_text(encoding="utf-8")), "racines": [str(self.b)],
                                     "mise_de_cote": str(self.cote)}, allow_unicode=True), encoding="utf-8")
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)})
        self.env.start()
        import ranger
        import scan
        self.r, self.scan = ranger, scan
        scan.scanner(d, J)
        v = d / "v.json"
        v.write_text(json.dumps({"dossiers": {str(self.b): {"juges": 6, "alignes": 5, "sujet": "bureau", "ailleurs": [
            {"fichier": "recette.txt", "vers": str(self.b / "Cuisine"), "pourquoi": "une recette"}]}}}), encoding="utf-8")
        scan.juger(d, json.loads(v.read_text(encoding="utf-8")))

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def plan(self, *lignes):
        f = self.d / "lignes.json"
        f.write_text(json.dumps({"lignes": list(lignes)}), encoding="utf-8")
        return self.r.planifier(self.d, J, f)

    def arbre(self):
        return sorted(str(p.relative_to(self.b.parent)) for p in self.b.parent.rglob("*") if p.is_file() and self.d not in p.parents)

    def test_le_plan_reprend_le_scan_et_ne_bouge_rien(self):
        avant = self.arbre()
        lot = self.plan({"de": str(self.b / "vieux.log"), "cote": True, "pourquoi": "journal d'un essai fini"})
        self.assertEqual([(Path(l["de"]).name, l["cote"], l["etat"]) for l in lot["lignes"]],
                         [("recette.txt", False, "proposee"), ("vieux.log", True, "proposee")])
        self.assertEqual(self.arbre(), avant)
        self.assertFalse(self.cote.exists())
        self.assertIn("🗂 mise de côté", self.r.ecran(lot))

    def test_lignes_ecartees_au_plan_avec_leur_raison(self):
        B = self.b
        lot = self.plan({"de": str(B / "set.wav"), "cote": True, "pourquoi": "gros"},                       # protégé
                        {"de": str(B / "Sons"), "cote": True, "pourquoi": "vieux sons"},                     # dossier qui en contient
                        {"de": str(B.parent / "ailleurs.txt"), "cote": True, "pourquoi": "x"},               # hors racines
                        {"de": str(self.d / "config/rangement.yml"), "cote": True, "pourquoi": "x"},
                        {"de": str(B / "absent.txt"), "cote": True, "pourquoi": "x"},
                        {"de": str(B / "vieux.log"), "vers": str(B / "Nulle part"), "pourquoi": "x"},        # destination à créer : non
                        {"de": str(B / "Cuisine/recette-bis.txt"), "vers": str(B / "Cuisine"), "pourquoi": "x"},   # déjà là
                        {"de": str(B / "vieux.log"), "cote": True, "pourquoi": " "},
                        {"de": str(B / "faux-jumeau.txt"), "cote": True, "pourquoi": "doublon", "doublon_de": str(B / "notes.txt")},
                        {"de": str(B), "cote": True, "pourquoi": "tout"})
        self.assertEqual([Path(l["de"]).name for l in lot["lignes"]], ["recette.txt"])                       # seule la ligne du scan reste
        self.assertEqual(len(lot["refus"]), 10)
        self.assertIn("fichier protégé", " ".join(lot["refus"]))
        self.assertIn("pas un doublon", " ".join(lot["refus"]))

    def test_rien_ne_bouge_sans_validation_ni_apres_deux_heures(self):
        self.plan()
        avant = self.arbre()
        with self.assertRaises(self.r.Refus):
            self.r.executer(self.d, T0)                                                                     # aucun oui
        self.r.valider(self.d, "1", T0)
        with self.assertRaises(self.r.Refus):
            self.r.executer(self.d, T0 + timedelta(hours=2, minutes=1))
        self.assertEqual(self.arbre(), avant)
        faits, rates = self.r.executer(self.d, T0 + timedelta(minutes=5))
        self.assertEqual((len(faits), rates), (1, []))
        self.assertTrue((self.b / "Cuisine/recette.txt").is_file())
        self.assertFalse((self.b / "recette.txt").exists())

    def test_seules_les_lignes_validees_bougent_et_tout_s_annule(self):
        self.plan({"de": str(self.b / "vieux.log"), "cote": True, "pourquoi": "journal fini"},
                  {"de": str(self.b / "copie.txt"), "cote": True, "pourquoi": "doublon de notes.txt", "doublon_de": str(self.b / "notes.txt")},
                  {"de": str(self.b / "Vrac"), "cote": True, "pourquoi": "dossier vide de sens"})
        avant = self.arbre()
        self.r.valider(self.d, "1,3,4", T0)
        faits, rates = self.r.executer(self.d, T0)
        self.assertEqual((len(faits), rates), (3, []))
        self.assertTrue((self.b / "vieux.log").is_file())                                                   # la ligne 2 n'a pas été validée
        self.assertTrue((self.cote / J.isoformat() / "copie.txt").is_file())
        self.assertTrue((self.cote / J.isoformat() / "Vrac/a.txt").is_file())
        gestes = [json.loads(x) for x in (self.d / "journal/rangement/gestes.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([g["etat"] for g in gestes], ["debut", "fait"] * 3)
        n, rates = self.r.annuler(self.d, T0 + timedelta(minutes=1))
        self.assertEqual((n, rates), (3, []))
        self.assertEqual(self.arbre(), avant)                                                               # tout est revenu
        with self.assertRaises(self.r.Refus):
            self.r.annuler(self.d, T0 + timedelta(minutes=2))                                               # rien à annuler deux fois

    def test_a_l_execution_tout_est_reverifie(self):
        self.plan({"de": str(self.b / "copie.txt"), "cote": True, "pourquoi": "doublon", "doublon_de": str(self.b / "notes.txt")},
                  {"de": str(self.b / "vieux.log"), "cote": True, "pourquoi": "fini"})
        self.r.valider(self.d, "tout", T0)
        (self.b / "notes.txt").write_text("notes, relues et changées", encoding="utf-8")                    # le jumeau a changé depuis
        (self.b / "Cuisine/recette.txt").write_text("déjà une autre", encoding="utf-8")                     # la place est prise
        os.utime(self.b / "vieux.log", ns=(1, 1))                                                           # modifié depuis le plan
        faits, rates = self.r.executer(self.d, T0)
        self.assertEqual(faits, [])
        self.assertEqual(len(rates), 3)
        self.assertEqual((self.b / "Cuisine/recette.txt").read_text(encoding="utf-8"), "déjà une autre")    # rien d'écrasé
        self.assertTrue((self.b / "copie.txt").is_file())

    def test_laisser_garde_la_raison_et_ne_repropose_plus(self):
        self.plan()
        with self.assertRaises(self.r.Refus):
            self.r.laisser(self.d, "1", " ", J)
        self.r.laisser(self.d, "1", "je la veux sous la main cette semaine", J)
        self.assertEqual(self.plan()["lignes"], [])                                                         # plus proposée
        with self.assertRaises(self.r.Refus):
            self.r.valider(self.d, "7", T0)

    def test_done_clean_ordinateur_exige_la_carte_et_refuse_une_ligne_sans_issue(self):
        def done(nom="clean-ordinateur"):
            return subprocess.run([sys.executable, "scripts/ada.py", "done", nom, "--date", J.isoformat()],
                                  cwd=self.d, capture_output=True, text=True, env={**os.environ, "SOLO_DONNEES": str(self.d)})
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("ni carte ni lot du jour", r.stdout)                                                  # rien n'a été fait
        self.plan({"de": str(self.b / "vieux.log"), "cote": True, "pourquoi": "fini"})
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("la carte de l'ordinateur n'a pas été montrée", r.stdout)                             # témoin : périmètre sans mesure
        self.assertIn("proposée sans issue", r.stdout)
        carte = self.d / "journal/scan/carte.json"
        carte.parent.mkdir(parents=True, exist_ok=True)
        carte.write_text(json.dumps({"jour": "2026-11-01", "zones": []}), encoding="utf-8")
        self.assertIn("n'a pas été montrée", done().stdout)                                                 # une carte d'un autre jour ne compte pas
        carte.write_text(json.dumps({"jour": J.isoformat(), "zones": []}), encoding="utf-8")
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("n'a pas été montrée", r.stdout)
        self.assertIn("proposée sans issue", r.stdout)
        self.r.valider(self.d, "1", T0)
        self.r.laisser(self.d, "2", "encore utile", J)
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("validée mais pas exécutée", r.stdout)
        self.r.executer(self.d, T0)
        r = done()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("| CLEAN-ORDINATEUR |", (self.d / "journal/routine.md").read_text(encoding="utf-8"))
        self.assertEqual(done("clean-bureau").returncode, 0)                                                # l'alias, même contrat

    def test_un_jour_sans_lot_passe_en_reserve_quand_la_carte_a_ete_montree(self):
        carte = self.d / "journal/scan/carte.json"
        carte.parent.mkdir(parents=True, exist_ok=True)
        carte.write_text(json.dumps({"jour": J.isoformat(), "zones": []}), encoding="utf-8")
        blocages, reserves, chiffres = self.r.verifier(self.d, J)
        self.assertEqual((blocages, chiffres), ([], {"carte": "montrée"}))
        self.assertIn("aucun lot de rangement", reserves[0])

    def test_aucune_suppression_ni_conversion_dans_le_code(self):
        code = (ROOT / "socle/ranger.py").read_text(encoding="utf-8")
        for mot in ("ffmpeg", "afconvert", "send2trash", ".Trash", "subprocess"):
            self.assertNotIn(mot, code, mot)


if __name__ == "__main__":
    unittest.main()
