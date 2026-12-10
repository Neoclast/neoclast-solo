"""`solo scan` (25/11/2026) : la photographie de l'ordinateur, dossier par dossier, comparée à la précédente."""
import json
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

J1, J2 = date(2026, 11, 25), date(2026, 11, 26)


class Decor:
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.d = d = base / "ada"
        init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
        self.bureau = base / "Bureau"
        for f, texte in (("facture-mars.pdf", "facture"), ("notes.txt", "notes"), ("copie de notes.txt", "notes"),
                         ("Sons/set.wav", "RIFF" * 50), ("Sons/maquette.mp3", "mp3"), (".DS_Store", "x"),
                         ("Projets/a/b/c/profond.txt", "p"), ("Projets/a/b/c/d/plus-profond.txt", "pp"),
                         ("appli/.git/HEAD", "ref"), ("appli/main.py", "code"), ("Jeu.app/Contents/x", "x")):
            (self.bureau / f).parent.mkdir(parents=True, exist_ok=True)
            (self.bureau / f).write_text(texte, encoding="utf-8")
        self.depot = self.bureau / "atelier"
        (self.depot / "src").mkdir(parents=True)
        (self.depot / "src/x.txt").write_text("x", encoding="utf-8")
        (d / "20-ventures/atelier").mkdir(parents=True, exist_ok=True)
        (d / "20-ventures/atelier/_fiche.md").write_text(f"---\ntype: venture\ndepot: {self.depot}\n---\n", encoding="utf-8")
        self.regler(racines=[str(self.bureau), str(base / "absente")])
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)})
        self.env.start()
        import scan
        self.scan = scan

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def regler(self, **cles):
        import yaml
        f = self.d / "config/rangement.yml"
        cfg = yaml.safe_load(f.read_text(encoding="utf-8"))
        f.write_text(yaml.safe_dump({**cfg, **cles}, allow_unicode=True), encoding="utf-8")


class Scan(Decor, unittest.TestCase):
    def test_la_config_est_posee_par_init_avec_les_originaux_proteges(self):
        cfg = self.scan.config(self.d)
        self.assertIn("wav", cfg["proteges"]["extensions"])
        self.assertTrue((self.d / "journal/scan").is_dir())

    def test_inventaire_par_dossier_unites_fermees_non_ouvertes(self):
        b = self.scan.scanner(self.d, J1)
        ds = {str(Path(k).relative_to(self.bureau)): v for k, v in b["dossiers"].items()}
        self.assertEqual(ds["."]["fichiers"], 3)                                   # .DS_Store ignoré
        self.assertEqual(ds["Sons"]["fichiers"], 2)
        self.assertEqual(ds["Sons"]["proteges"], 1)                                # le .wav est compté protégé
        self.assertEqual(ds["appli"], {"ferme": "dépôt git"})
        self.assertEqual(ds["Jeu.app"], {"ferme": "paquet d'application"})
        self.assertEqual(ds["atelier"], {"ferme": "projet atelier"})               # un projet de 20-ventures s'explique seul
        self.assertNotIn("atelier/src", ds)
        self.assertEqual(ds["Projets/a/b"]["fichiers"], 2)                         # profondeur 3 : le reste compté avec lui
        self.assertTrue(ds["Projets/a/b"]["tasse"])
        self.assertNotIn("Projets/a/b/c", ds)
        self.assertEqual(b["racines_absentes"], [str(Path(self.t.name).resolve() / "absente")])
        self.assertTrue(b["premiere_fois"])

    def test_doublons_exacts_par_contenu_jamais_par_nom(self):
        b = self.scan.scanner(self.d, J1)
        self.assertEqual(len(b["doublons"]), 1)
        self.assertEqual([Path(f).name for f in b["doublons"][0]["fichiers"]], ["copie de notes.txt", "notes.txt"])

    def test_le_second_scan_dit_ce_qui_est_apparu_disparu_et_a_bouge(self):
        self.scan.scanner(self.d, J1)
        (self.bureau / "Sons/maquette.mp3").unlink()
        (self.bureau / "Sons/set.wav").rename(self.bureau / "set.wav")
        (self.bureau / "Sons").rmdir()
        (self.bureau / "Nouveau").mkdir()
        (self.bureau / "Nouveau/a.txt").write_text("a", encoding="utf-8")
        b = self.scan.scanner(self.d, J2)
        self.assertFalse(b["premiere_fois"])
        self.assertEqual(b["precedent"], J1.isoformat())
        self.assertEqual(b["difference"]["apparus"], [str(self.bureau / "Nouveau")])
        self.assertEqual(b["difference"]["disparus"], [str(self.bureau / "Sons")])
        self.assertEqual(b["difference"]["bouge"], [{"dossier": str(self.bureau), "avant": 3, "apres": 4}])
        vue = (self.d / "_vues/scan.md").read_text(encoding="utf-8")
        self.assertIn("- disparu :", vue)
        self.assertIn(f"Comparé au scan du {J1.isoformat()}", vue)
        self.assertTrue((self.d / f"journal/scan/{J1.isoformat()}.json").is_file())   # le bilan d'avant reste

    def test_le_scan_ne_touche_a_rien_hors_de_l_instance(self):
        avant = sorted((str(p), p.stat().st_mtime_ns) for p in self.bureau.rglob("*"))
        self.scan.scanner(self.d, J1)
        self.assertEqual(sorted((str(p), p.stat().st_mtime_ns) for p in self.bureau.rglob("*")), avant)

    def test_refus_quand_aucune_racine_n_existe(self):
        self.regler(racines=[str(Path(self.t.name) / "absente")])
        self.assertEqual(self.scan.main(["--racine", str(self.d)]), 1)
        self.assertFalse(list((self.d / "journal/scan").glob("*.json")))

    def test_un_dossier_exclu_n_est_pas_sonde(self):
        self.regler(exclure=[str(self.bureau / "Sons")])
        b = self.scan.scanner(self.d, J1)
        self.assertNotIn(str(self.bureau / "Sons"), b["dossiers"])

    def test_la_cli_annonce_la_premiere_fois(self):
        r = subprocess.run([sys.executable, "scripts/ada.py", "scan", "--date", J1.isoformat()], cwd=self.d,
                           capture_output=True, text=True, env={**os.environ, "SOLO_DONNEES": str(self.d)})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PREMIERE_FOIS: oui", r.stdout)
        json.loads((self.d / f"journal/scan/{J1.isoformat()}.json").read_text(encoding="utf-8"))


class Verdicts(Decor, unittest.TestCase):
    """T2 : l'assistant juge, le script calcule et garde ; rien ne reste en plan."""

    def setUp(self):
        super().setUp()
        (self.bureau / "Factures").mkdir()
        for i in range(20):
            (self.bureau / f"Factures/facture-{i:02}.pdf").write_text(f"f{i}", encoding="utf-8")
        (self.bureau / "Factures/recette-crepes.txt").write_text("farine", encoding="utf-8")
        (self.bureau / "Cuisine").mkdir()
        (self.bureau / "Cuisine/tarte.txt").write_text("pommes", encoding="utf-8")
        self.regler(racines=[str(self.bureau)], echantillon=5)
        self.scan.scanner(self.d, J1)
        self.F, self.C, self.S = (str(self.bureau / x) for x in ("Factures", "Cuisine", "Sons"))

    def rendre(self, dossiers):
        f = self.d / "verdicts.json"
        f.write_text(json.dumps({"dossiers": dossiers}), encoding="utf-8")
        return self.scan.main(["--racine", str(self.d), "--date", J1.isoformat(), "--verdicts", str(f)])

    def bilan(self):
        return json.loads((self.d / f"journal/scan/{J1.isoformat()}.json").read_text(encoding="utf-8"))

    def test_pourcentage_aligne_sur_juges_et_estime_si_tout_n_est_pas_lu(self):
        ailleurs = [{"fichier": "recette-crepes.txt", "vers": self.C, "pourquoi": "une recette, pas une facture"}]
        self.assertEqual(self.rendre({self.F: {"juges": 21, "alignes": 20, "sujet": "factures", "ailleurs": ailleurs},
                                      self.C: {"juges": 1, "alignes": 1, "sujet": "recettes"}}), 0)
        v = self.bilan()["dossiers"][self.F]["verdict"]
        self.assertEqual((v["pourcent"], v["estime"]), (95, False))
        self.assertEqual(self.rendre({self.F: {"juges": 5, "alignes": 4, "sujet": "factures"}}), 0)
        v = self.bilan()["dossiers"][self.F]["verdict"]
        self.assertEqual((v["pourcent"], v["estime"]), (80, True))
        vue = (self.d / "_vues/scan.md").read_text(encoding="utf-8")
        self.assertIn("80 % (estimé)", vue)

    def test_la_vue_dit_ou_un_fichier_serait_mieux(self):
        ailleurs = [{"fichier": "recette-crepes.txt", "vers": self.C, "pourquoi": "une recette, pas une facture"}]
        self.rendre({self.F: {"juges": 21, "alignes": 20, "sujet": "factures", "ailleurs": ailleurs}})
        self.assertIn("Mieux placés ailleurs : 1 fichier(s)", (self.d / "_vues/scan.md").read_text(encoding="utf-8"))

    def test_verdicts_refuses_rien_n_est_ecrit(self):
        avant = self.bilan()
        ok = {"juges": 21, "alignes": 20, "sujet": "factures"}
        cas = [{self.F: {**ok, "juges": 3, "alignes": 3}},                                  # moins que l'échantillon
               {self.F: {**ok, "juges": 40}},                                               # plus que le dossier
               {self.F: {**ok, "alignes": 22}},
               {self.F: {**ok, "sujet": " "}},
               {self.F: {**ok, "ailleurs": [{"fichier": "absent.txt", "vers": self.C, "pourquoi": "x"}]}},
               {self.F: {**ok, "ailleurs": [{"fichier": "recette-crepes.txt", "vers": str(self.bureau / "Nulle part"), "pourquoi": "x"}]}},
               {self.F: {**ok, "ailleurs": [{"fichier": "recette-crepes.txt", "vers": self.C}]}},
               {self.F: {**ok, "alignes": 21, "ailleurs": [{"fichier": "recette-crepes.txt", "vers": self.C, "pourquoi": "x"}]}},
               {self.S: {"juges": 2, "alignes": 1, "sujet": "sons",                         # un fichier protégé ne se propose pas
                         "ailleurs": [{"fichier": "set.wav", "vers": self.C, "pourquoi": "x"}]}},
               {str(self.bureau / "appli"): {"juges": 1, "alignes": 1, "sujet": "code"}},    # unité fermée
               {self.C: {"juges": 1, "alignes": 1, "sujet": "recettes"}, self.F: {**ok, "juges": 0, "alignes": 0}}]   # un seul refus bloque tout
        for dossiers in cas:
            self.assertEqual(self.rendre(dossiers), 1, dossiers)
            self.assertEqual(self.bilan(), avant, dossiers)

    def test_un_verdict_tient_tant_que_le_dossier_ne_bouge_pas(self):
        self.rendre({self.C: {"juges": 1, "alignes": 1, "sujet": "recettes"}})
        self.assertIn("verdict", self.scan.scanner(self.d, J2)["dossiers"][self.C])
        (self.bureau / "Cuisine/devis.pdf").write_text("devis", encoding="utf-8")
        self.assertNotIn("verdict", self.scan.scanner(self.d, date(2026, 11, 27))["dossiers"][self.C])

    def test_la_raison_dite_n_est_plus_demandee_et_le_report_revient_a_sa_date(self):
        q = lambda jour: self.scan.questions(self.bilan(), self.scan.memoire(self.d), jour)
        self.assertIn(self.F, q(J1))
        self.assertNotIn(str(self.bureau), q(J1))                                     # une racine ne se questionne pas
        self.scan.raison(self.d, self.F, "mes factures de l'année, pour la comptable", J1)
        self.assertNotIn(self.F, q(J1))
        self.assertIn(str(self.bureau / "Projets/a/b"), q(J1))
        self.scan.raison(self.d, str(self.bureau / "Projets"), "mes essais en cours", J1)
        self.assertNotIn(str(self.bureau / "Projets/a/b"), q(J1))                    # la raison du parent vaut pour l'enfant
        self.scan.reporter(self.d, self.C, "2026-12-10", "à voir après le déménagement", J1)
        self.assertNotIn(self.C, q(date(2026, 12, 9)))
        self.assertIn(self.C, q(date(2026, 12, 10)))                                  # elle revient, à sa date
        self.assertEqual(len((self.d / "suivi/rangement/dossiers.yml").read_text(encoding="utf-8").splitlines()), 4)   # un en-tête, puis une ligne par dossier

    def test_refus_de_report_sans_date_future_ou_sans_raison(self):
        for au, pourquoi in ((J1.isoformat(), "x"), ("demain", "x"), ("2026-12-10", " ")):
            with self.assertRaises(self.scan.Refus):
                self.scan.reporter(self.d, self.C, au, pourquoi, J1)
        with self.assertRaises(self.scan.Refus):
            self.scan.raison(self.d, self.C, "  ", J1)
        self.assertFalse((self.d / "suivi/rangement/dossiers.yml").exists())

    def test_une_passe_trop_longue_s_arrete_proprement_et_tout_revient_a_sa_date(self):
        self.rendre({self.C: {"juges": 1, "alignes": 1, "sujet": "recettes"}})
        self.scan.raison(self.d, self.C, "mes recettes", J1)
        self.scan.raison(self.d, self.F, "mes factures", J1)                        # expliqué, pas encore jugé
        self.assertTrue(self.scan.reste(self.d, J1))
        self.assertEqual(self.scan.main(["--racine", str(self.d), "--date", J1.isoformat(), "--reporter-reste", J1.isoformat(),
                                         "--pourquoi", "x"]), 1)                    # témoin : pas de report sans date future
        self.assertEqual(self.scan.main(["--racine", str(self.d), "--date", J1.isoformat(), "--reporter-reste", "2026-12-02",
                                         "--pourquoi", "passe trop longue, la suite mercredi"]), 0)
        self.assertEqual(self.scan.reste(self.d, J1), [])
        self.assertNotIn("reporte_au", self.scan.memoire(self.d)[self.C])            # ce qui est réglé le reste
        self.assertEqual(self.scan.memoire(self.d)[self.F]["raison"], "mes factures")  # la raison dite n'est pas écrasée
        self.scan.scanner(self.d, date(2026, 12, 2))
        self.assertIn(f"dossier sans verdict : {self.scan.court(self.F)}", self.scan.reste(self.d, date(2026, 12, 2)))

    def test_done_scan_refuse_tant_qu_il_reste_un_dossier_ou_une_question(self):
        def done():
            return subprocess.run([sys.executable, "scripts/ada.py", "done", "scan", "--date", J1.isoformat()], cwd=self.d,
                                  capture_output=True, text=True, env={**os.environ, "SOLO_DONNEES": str(self.d)})
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("dossier sans verdict", r.stdout)
        b = self.bilan()
        self.rendre({d: {"juges": l["fichiers"], "alignes": l["fichiers"], "sujet": "x"}
                     for d, l in b["dossiers"].items() if "ferme" not in l and l["fichiers"]})
        r = done()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)                        # jugés, mais pas expliqués
        self.assertIn("raison d'être ni dite ni reportée", r.stdout)
        for d in self.scan.questions(self.bilan(), {}, J1):
            self.scan.raison(self.d, d, "dit par l'utilisateur", J1)
        r = done()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("| SCAN |", (self.d / "journal/routine.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class Veille(Decor, unittest.TestCase):
    """T6 : le matin ne parle de l'ordinateur que quand ça presse ; la semaine dit le dernier scan et ce qui revient."""

    def test_muet_quand_rien_ne_presse_parlant_au_dela_des_seuils(self):
        e = self.scan.veille(self.d, J1)
        self.assertEqual((e["actif"], e["dernier"], e["alertes"]), (True, None, []))
        self.assertEqual(e["bureau"], 8)                                              # fichiers et dossiers visibles de la racine
        self.regler(seuils={"disque_libre_go": 10 ** 9, "bureau_elements": 5})
        e = self.scan.veille(self.d, J1)
        self.assertEqual(len(e["alertes"]), 2)
        self.assertIn("8 éléments (seuil 5)", e["alertes"][1])

    def test_la_semaine_compte_ce_qui_revient(self):
        self.scan.scanner(self.d, J1)
        e = self.scan.veille(self.d, date(2026, 12, 2))
        self.assertEqual((e["dernier"], e["jours"]), (J1.isoformat(), 7))
        self.assertGreater(e["a_revenir"], 0)
        self.scan.reporter_reste(self.d, "2026-12-10", "plus tard", J1)
        self.assertEqual(self.scan.veille(self.d, date(2026, 12, 2))["a_revenir"], 0)
        self.assertGreater(self.scan.veille(self.d, date(2026, 12, 10))["a_revenir"], 0)   # à l'échéance, tout revient

    def test_sans_config_le_module_est_dit_inactif(self):
        (self.d / "config/rangement.yml").unlink()
        self.assertEqual(self.scan.veille(self.d, J1), {"actif": False, "alertes": []})
