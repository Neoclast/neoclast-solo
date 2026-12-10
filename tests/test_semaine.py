"""La semaine de démo du lot « boussole » (28/11/2026), jouée depuis une installation NEUVE, une seule personne.

Lundi, une école attend sa proposition pour jeudi. Mercredi matin est réservé à son livre. Vendredi, elle a un oral.
Son Promoter ne contient que sa réponse d'amorce. Le projet qu'elle nomme à l'installation doit être reconnu par la
boussole, par Promoter et par Plume (le brouillon), sans fiche préparée à la main et sans redemander sa description.
Chaque jour, on lit les mots que l'assistant affiche."""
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

DESCRIPTION = "je veux former des équipes pédagogiques à la reliure, pour qu'elles la transmettent à leurs élèves"
REPONSES = {"assistant": "Ada", "protagoniste": {"prenom": "Lou", "nom": "Martin"}, "cli": "ada",
            "raison": "écrire mon livre et transmettre mon métier", "modules": [],
            "amorce": {"reponse": "Je suis relieuse : j'anime un atelier et j'écris un livre sur les gestes du métier.", "public": "ami"},
            "cap": {"projets": [{"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": DESCRIPTION},
                                {"id": "livre", "nom": "Mon livre", "contexte": "artistique"}]}}


class Semaine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        cls.d = Path(cls.t.name).resolve() / "ada"
        init.appliquer(init.plan(REPONSES, cls.d, date(2026, 11, 29)), cls.d)       # installée le dimanche
        (cls.d / "vide.json").write_text("{}", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, f"{args}\n{r.stdout[-900:]}{r.stderr[-900:]}")
        return r.stdout

    def ecrire(self, nom, donnees):
        (self.d / nom).write_text(donnees if isinstance(donnees, str) else yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        return nom

    def matin(self, jour, heure="09:00"):
        return self.ok("socle/brief.py", "--date", jour, "--heure", heure, "--fixtures", "vide.json")

    def action(self, jour, **champs):
        e = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))
        base = {"kind": "action", "status": "prete", "owner": "Lou", "source": f"dit le {jour}", "domain": "projet", "priority": 50,
                "execution_policy": e["execution_policy"], "review": {"trigger": "prochaine_routine"}}
        (self.d / "action.json").write_text(json.dumps({**base, **champs}, ensure_ascii=False), encoding="utf-8")
        self.ok("socle/tracking.py", "--date", jour, "add", "--file", "action.json")

    def test_la_semaine(self):
        # ── à l'installation : le premier matin montre ses projets, sans autre réglage ──
        dimanche = self.matin("2026-11-29")
        self.assertIn("1 · PROJET-atelier · Mon atelier — premier geste à dire", dimanche)
        self.assertIn("1 · PROJET-livre · Mon livre — premier geste à dire", dimanche)
        for mot in ("/inbox", "sortant", "prospection", "boîte"):
            self.assertNotIn(mot, dimanche)
        carte = self.ok("socle/boussole.py", "--quand", "2026-11-29T18:00")
        self.assertIn("1. Mon atelier — son rang habituel", carte)

        # ── lundi : elle dit une fois ce qui compte cette semaine ──
        self.ok("socle/boussole.py", "--quand", "2026-11-30T08:30", "--issues", self.ecrire("dit.yml", {
            "issue": "appliquer", "passages": [{"projet": "livre", "portee": "jour", "date": "2026-12-02", "moment": "matin",
                                                "pourquoi": "mercredi matin c'est mon livre"}]}))
        self.action("2026-11-30", id="ACT-ATELIER-PROPOSITION", title="Proposition pour l'école", project_id="atelier",
                    next_step="écrire la proposition", due={"text": "jeudi", "date": "2026-12-03"})
        self.action("2026-11-30", id="ACT-ATELIER-ORAL", title="Oral de vendredi", project_id="atelier", next_step="répéter l'oral",
                    description="Cinq minutes, sans notes, devant trois personnes : pourquoi cet atelier.",
                    due={"text": "vendredi", "date": "2026-12-04"})
        lundi = self.matin("2026-11-30")
        self.assertIn("1 · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance jeudi 3/12 (J-3)", lundi)
        self.assertNotIn("🧭 CAP", lundi)
        # ce que Solo sait déjà (sans fiche, sans redemander) ; ce qu'il demande (une question) ; ce qu'elle a en main
        ecole = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "organisme-formation", "--type", "proposition",
                                   "--occasion", "L'école attend ma proposition pour jeudi.", "--date", "2026-11-30"))
        self.assertEqual(ecole["intentions"][0]["texte"], DESCRIPTION)
        self.assertIn("Je suis relieuse", ecole["deja_dit"][0]["texte"])
        self.assertEqual([q["cle"] for q in ecole["questions"]], ["apprenants-sauront"])
        self.assertFalse((self.d / "20-ventures").exists())
        self.ok("socle/promoter.py", "--date", "2026-11-30", "--issues", self.ecrire("rep.yml", {
            "sujet": "atelier", "public": "organisme-formation", "questions": [
                {"cle": "apprenants-sauront", "question": "…", "reponse": "Relier seuls un carnet, du pliage à la couture."},
                {"cle": "format-propose", "question": "…", "plus_tard": "2026-12-04", "occasion": "ACT-ATELIER-ORAL"},
                {"cle": "deja-transmis", "question": "…", "passe": True}]}))
        refuse = self.jouer("socle/brouillon.py", "ecrire", "--a", "la responsable pédagogique", "--objet", "Proposition d'atelier",
                            "--corps", self.ecrire("c.txt", "Bonjour,\n\nJ'ai formé des équipes pédagogiques à la reliure.\n"),
                            "--projet", "atelier", "--public", "organisme-formation", "--date", "2026-11-30")
        self.assertEqual(refuse.returncode, 1)                                   # son envie n'est pas une réalisation
        self.ok("socle/brouillon.py", "ecrire", "--a", "la responsable pédagogique", "--objet", "Proposition d'atelier",
                "--corps", self.ecrire("c.txt", "Bonjour,\n\nJe propose de former votre équipe pédagogique à la reliure : à la fin, "
                                                "chacun saura relier seul un carnet, du pliage à la couture.\n"),
                "--projet", "atelier", "--public", "organisme-formation", "--action-id", "ACT-ATELIER-PROPOSITION", "--date", "2026-11-30")

        # ── mardi : rien à redire ; le brouillon attend, il est rappelé ; l'oral n'est qu'une échéance ──
        mardi = self.matin("2026-12-01")
        self.assertIn("✍️ BROUILLONS  1 à envoyer : « Proposition d'atelier » pour la responsable pédagogique (écrit hier)", mardi)
        self.assertIn("Oral de vendredi — échéance vendredi 4/12 (J-3)", mardi)
        suite = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "organisme-formation", "--type", "proposition", "--date", "2026-12-01"))
        self.assertEqual(suite["questions"], [])                                 # la réponse de lundi suffit ; « plus tard » se tait
        self.assertIn("Relier seuls un carnet", " ".join(x["texte"] for x in suite["deja_dit"]))

        # ── mercredi matin : le livre en tête ; la proposition reste visible ; l'après-midi, l'ordre habituel ──
        mercredi = self.matin("2026-12-02")
        self.assertIn("🧭 CAP         Mon livre — matinée réservée (dit le 30/11) : « mercredi matin c'est mon livre »", mercredi)
        self.assertIn("cap · PROJET-livre · Mon livre — premier geste à dire", mercredi)
        self.assertIn("échéance · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance demain", mercredi)
        self.assertEqual(json.loads(self.ok("socle/promoter.py", "pour", "livre", "ami", "--date", "2026-12-02"))["sujet"], "livre")
        self.assertNotIn("🧭 CAP", self.matin("2026-12-02", "15:00"))

        # ── jeudi : elle confirme l'envoi, le rappel disparaît ; puis des nouvelles à une amie, même projet ──
        self.assertIn("Proposition pour l'école — échéance aujourd'hui", self.matin("2026-12-03"))
        fichier = next((self.d / "journal/brouillons").glob("*.md")).relative_to(self.d)
        self.ok("socle/brouillon.py", "envoye", str(fichier), "--date", "2026-12-03")
        jeudi = self.matin("2026-12-03")
        self.assertNotIn("Proposition", jeudi)
        self.assertNotIn("BROUILLONS", jeudi)
        ami = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "ami", "--type", "nouvelles", "--date", "2026-12-03"))
        self.assertEqual(ami["a_qui"]["nom"], "Ami, proche")
        self.assertEqual([q["cle"] for q in ami["questions"]], ["en-mots-simples"])   # une autre question que pour l'école

        # ── vendredi : l'oral, sa consigne, et la question reportée — elle seule, parce que l'oral attend encore ──
        self.assertIn("🎤 À PRÉPARER  Oral de vendredi (demain) : « Cinq minutes, sans notes, devant trois personnes : "
                      "pourquoi cet atelier. » → s'y préparer avec /promoter atelier", self.matin("2026-12-03"))
        self.assertNotIn("À PRÉPARER", self.matin("2026-12-02"))                  # pas avant la veille
        vendredi = self.matin("2026-12-04")
        self.assertIn("échéance · ACT-ATELIER-ORAL · Oral de vendredi — échéance aujourd'hui", vendredi)
        self.assertIn("🎤 À PRÉPARER  Oral de vendredi (aujourd'hui) : « Cinq minutes, sans notes, devant trois personnes", vendredi)
        self.assertIn("(version courte, à dire à voix haute)", vendredi)
        consigne = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))["actions"][-1]["description"]
        oral = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "organisme-formation", "--type", "oral",
                                  "--occasion", consigne, "--date", "2026-12-04"))
        self.assertEqual(oral["occasion"]["texte"], "Cinq minutes, sans notes, devant trois personnes : pourquoi cet atelier.")
        self.assertEqual(oral["questions"], [])            # « format-propose » ne vaut que pour une proposition : elle ne sert pas l'oral
        proposition = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "organisme-formation", "--type", "proposition", "--date", "2026-12-04"))
        self.assertEqual([q["cle"] for q in proposition["questions"]], ["format-propose"])   # là où elle sert, elle revient ce jour-là
        self.assertEqual(self.ok("scripts/ada.py", "check").count("⛔"), 0)


class Installation(unittest.TestCase):
    def test_temoins(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            with self.assertRaisesRegex(init.Refus, "contexte attendu"):
                init.plan({**REPONSES, "cap": {"projets": [{"id": "livre", "nom": "Mon livre"}]}}, d, date(2026, 11, 29))
            with self.assertRaisesRegex(init.Refus, "cap : cap\\[1\\] : projet 'roman' inconnu"):
                init.plan({**REPONSES, "cap": {"projets": REPONSES["cap"]["projets"],
                                               "passages": [{"projet": "roman", "portee": "durable", "pourquoi": "x"}]}}, d, date(2026, 11, 29))
            sans = {k: v for k, v in REPONSES.items() if k != "cap"}                 # « je passe » : aucun cap, rien ne casse
            init.appliquer(init.plan(sans, d, date(2026, 11, 29)), d)
            self.assertFalse((d / "00-boussole/cap.md").exists())
            self.assertTrue((d / "00-boussole/priorites.md").is_file())


if __name__ == "__main__":
    unittest.main()
