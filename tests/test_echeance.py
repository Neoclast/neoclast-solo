"""Lot 2 de la boussole, T4 (28/11/2026) : une action datée en une phrase. « L'école attend ma proposition pour
jeudi » devient une action du suivi ; elle remonte au matin par sa date ; faite, elle ne revient plus."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402

ATELIER = {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": "je veux former des équipes"}
PROPOSITION = {"projet": "atelier", "quoi": "Envoyer ma proposition à l'école", "pour": "2026-12-03", "dit": "jeudi"}


class Echeance(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / "vide.json").write_text("{}", encoding="utf-8")
        self.ok("socle/boussole.py", "--issues", self.yml("cap.yml", {"issue": "appliquer", "projets": [ATELIER]}), "--quand", "2026-11-30T09:00")

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def refus(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 1, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def yml(self, nom, donnees):
        (self.d / nom).write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        return nom

    def poser(self, dit=PROPOSITION, jour="2026-11-30"):
        return self.jouer("socle/echeance.py", "poser", "--dit", self.yml("dit.yml", dit), "--date", jour)

    def matin(self, jour):
        return self.ok("socle/brief.py", "--date", jour, "--heure", "09:00", "--fixtures", "vide.json")

    def actions(self):
        return json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))["actions"]

    def test_la_phrase_devient_une_echeance_qui_remonte_puis_disparait(self):
        self.assertNotIn("Envoyer ma proposition", self.matin("2026-11-30"))       # témoin : rien avant de l'avoir dite
        r = self.poser()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        a = self.actions()[0]
        self.assertEqual((a["project_id"], a["due"], a["status"]), ("atelier", {"text": "jeudi", "date": "2026-12-03"}, "prete"))
        lundi = self.matin("2026-11-30")
        self.assertIn("Envoyer ma proposition", lundi)
        self.assertIn("J-3", lundi)
        self.assertIn("échéance demain", self.matin("2026-12-02"))
        self.assertIn(a["id"], self.ok("socle/echeance.py", "--date", "2026-12-01"))
        self.ok("socle/echeance.py", "fait", a["id"], "--dit", self.yml("preuve.yml", {"preuve": "envoyée par mail ce matin"}), "--date", "2026-12-02")
        self.assertEqual(self.actions()[0]["status"], "terminee")
        self.assertNotIn("Envoyer ma proposition", self.matin("2026-12-02"))
        self.assertIn("Aucune échéance", self.ok("socle/echeance.py", "--date", "2026-12-02"))

    def test_une_consigne_s_affiche_la_veille(self):
        self.assertEqual(self.poser({"projet": "atelier", "quoi": "Oral devant le jury", "pour": "2026-12-04", "dit": "vendredi",
                                     "consigne": "dix minutes, puis cinq de questions"}).returncode, 0)
        self.assertIn("dix minutes, puis cinq de questions", self.matin("2026-12-03"))

    def test_refus_sans_rien_ecrire(self):
        avant = (self.d / "suivi/etat.json").read_bytes()
        cas = ((dict(PROPOSITION, projet="inconnu"), "nomme-le d'abord"), (dict(PROPOSITION, pour="jeudi"), "AAAA-MM-JJ"),
               (dict(PROPOSITION, pour="2026-11-29"), "est passé"), (dict(PROPOSITION, quoi=""), "`quoi` manque"),
               (dict(PROPOSITION, quoi="deux\nlignes"), "une ligne"))
        for dit, raison in cas:
            r = self.poser(dit)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(raison, r.stdout)
        self.assertEqual((self.d / "suivi/etat.json").read_bytes(), avant)
        self.assertEqual(self.poser().returncode, 0)
        self.assertIn("déjà posée", self.poser().stdout)                           # la même, deux fois : refusée
        self.assertEqual(len(self.actions()), 1)

    def test_fait_ne_ferme_que_ce_que_echeance_a_pose(self):
        """Sécurisation du lot 2 (L8) : un jalon d'objectif ou une action d'un autre module garde sa propre preuve."""
        self.assertEqual(self.poser().returncode, 0)
        etat = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))
        autre = dict(etat["actions"][0], id="OBJ-ATELIER-J2", title="Jalon 2", status="en_attente", source="objectif atelier (/objectif)")
        etat["actions"].append(autre)
        (self.d / "suivi/etat.json").write_text(json.dumps(etat, ensure_ascii=False, indent=2), encoding="utf-8")
        avant = (self.d / "suivi/etat.json").read_bytes()
        preuve = self.yml("preuve.yml", {"preuve": "c'est fait, promis"})
        r = self.refus("socle/echeance.py", "fait", "OBJ-ATELIER-J2", "--dit", preuve, "--date", "2026-12-01")
        self.assertIn("n'est pas une échéance", r)
        self.assertEqual((self.d / "suivi/etat.json").read_bytes(), avant)                     # rien d'écrit
        self.ok("socle/echeance.py", "fait", etat["actions"][0]["id"], "--dit", preuve, "--date", "2026-12-01")   # témoin
        faite = self.actions()[0]
        self.assertEqual(faite["status"], "terminee")
        self.assertRegex(faite["evidence"][-1]["verified_at"], r"[+-]\d\d:\d\d$")              # avec son fuseau

    def test_entrees_bornees(self):
        """L17 · L19 : consigne sur une ligne, pas de liste ni d'alias, doublon reconnu malgré la ponctuation."""
        cas = ((dict(PROPOSITION, consigne="ligne1\n## INJECT"), "une ligne"), (dict(PROPOSITION, quoi=["a", "b"]), "un texte d'une ligne"),
               (dict(PROPOSITION, quoi="x" * 301), "300 caractères"))
        for dit, raison in cas:
            self.assertIn(raison, self.poser(dit).stdout)
        self.assertEqual(self.poser().returncode, 0)
        self.assertIn("déjà posée", self.poser(dict(PROPOSITION, quoi="envoyer ma proposition à l'école.")).stdout)

    def test_le_geste_est_dit_aux_deux_harnais(self):
        def bloc(f):
            t = (ROOT / "templates" / f).read_text(encoding="utf-8")
            return t[t.index("- **Une échéance dite en une phrase**"):].split("\n- **", 1)[0]
        self.assertEqual(bloc("CLAUDE.md"), bloc("AGENTS.md"))
        self.assertIn("echeance poser --dit", bloc("CLAUDE.md"))
        self.assertIn("(`projet`, `quoi`, `pour`, `dit`, `consigne`)", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))   # rendu à l’installation


if __name__ == "__main__":
    unittest.main()
