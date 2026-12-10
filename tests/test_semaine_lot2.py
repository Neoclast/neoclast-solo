"""La semaine de démo du lot 2 de la boussole (28/11/2026), jouée depuis une installation NEUVE, une seule personne.

Sam a repris ses études (une formation en école, peu de temps) et monte une appli avec son groupe. Le critère de
réussite : « quand un texte que j'ai écrit ou dit me ressemble, je le dis en un mot, et mes prochains messages, posts
et oraux parlent comme moi, sans que je réexplique mon projet ni mon style. »
Chaque jour, on lit les mots que l'assistant affiche ; ce qui relève du jugement (un brouillon qui parle comme Sam)
se lit au banc et en démo."""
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

APPLI = "je veux livrer avec mon groupe une appli qui aide les étudiants pressés à réviser"
REPONSES = {"assistant": "Ada", "protagoniste": {"prenom": "Sam"}, "cli": "ada", "raison": "finir ma formation sans y passer mes nuits",
            "modules": [], "priorites": ["projets", "formation"],
            "amorce": {"reponse": "J'ai repris mes études pour devenir product builder, en gardant mon travail.", "public": "ami"},
            "cap": {"projets": [{"id": "appli", "nom": "L'appli du groupe", "contexte": "professionnel", "description": APPLI}]}}
SA_PHRASE = "Je n'ai pas le temps de tout faire, alors je fais d'abord ce qui sert le groupe."
SA_REPONSE_ORALE = "En gros, on part d'un vrai étudiant, on regarde où il perd du temps, et on enlève ça. C'est tout."


class SemaineLot2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        cls.d = Path(cls.t.name).resolve() / "ada"
        init.appliquer(init.plan(REPONSES, cls.d, date(2026, 11, 29)), cls.d)       # installée le dimanche
        (cls.d / "vide.json").write_text("{}", encoding="utf-8")
        cls.lois = {f: (cls.d / f"10-sam/plume/{f}").read_bytes() for f in ("ton-de-voix.md", "expression-orale.md")}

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

    def matin(self, jour):
        return self.ok("socle/brief.py", "--date", jour, "--heure", "09:00", "--fixtures", "vide.json")

    def garder(self, texte, mode, origine, sujet, jour):
        return self.ok("socle/style.py", "garder", "--texte", self.ecrire("t.md", texte), "--mode", mode, "--origine", origine,
                       "--sujet", sujet, "--date", jour)

    def test_la_semaine(self):
        # ── dimanche : sa formation, posée comme une école ; ses documents ; le planning recopié date par date ──
        self.ok("socle/formation.py", "nouvelle", "Product building", "--niveau", "guide",
                "--objectif", "livrer l'appli du groupe et la présenter au jury", "--date", "2026-11-29")
        self.ok("socle/formation_ecole.py", "poser", "product-building", "--date", "2026-11-29")
        f = self.d / "formations/product-building"
        (f / "ressources/calendrier-promo.pdf").write_bytes(b"%PDF-1.4")
        self.ecrire("formations/product-building/planning.yml", {"seances": [
            {"date": "2026-12-01", "quoi": "Atelier tests utilisateurs", "type": "cours", "ressource": "calendrier-promo.pdf"},
            {"date": "2026-12-04", "quoi": "Rendu de la maquette", "type": "rendu", "ressource": "calendrier-promo.pdf"}]})
        self.ecrire("formations/product-building/groupe.yml", {"membres": ["moi", "binôme"], "taches": [
            {"qui": "moi", "quoi": "écrire trois parcours d'étudiants", "pour": "2026-12-02"},
            {"qui": "binôme", "quoi": "maquetter l'accueil", "pour": "2026-12-02"}]})

        # ── lundi : une phrase suffit pour l'échéance ; une phrase à lui, gardée d'un mot ──
        self.ok("socle/echeance.py", "poser", "--dit", self.ecrire("dit.yml", {
            "projet": "appli", "quoi": "Envoyer la note d'intention au jury", "pour": "2026-12-03", "dit": "jeudi"}), "--date", "2026-11-30")
        self.ok("socle/echeance.py", "poser", "--dit", self.ecrire("dit.yml", {
            "projet": "appli", "quoi": "Soutenance de la maquette", "pour": "2026-12-04", "dit": "vendredi",
            "consigne": "Trois minutes : le problème, la maquette, ce qu'on a appris."}), "--date", "2026-11-30")
        lundi = self.matin("2026-11-30")
        self.assertIn("Envoyer la note d'intention au jury — échéance jeudi 3/12 (J-3)", lundi)
        self.assertNotIn("Atelier tests utilisateurs", lundi)
        self.assertIn("✅ gardé mot pour mot", self.garder(SA_PHRASE, "ecrit", "boussole", "ce qui sert le groupe", "2026-11-30"))

        # ── mardi : le cours du planning, le jour dit ; rien d'autre à dire ──
        mardi = self.matin("2026-12-01")
        self.assertIn("formation Product building aujourd'hui : « cours — Atelier tests utilisateurs »", mardi)
        self.assertNotIn("parcours d'étudiants", mardi)                           # la tâche de groupe est pour demain

        # ── mercredi : sa part du travail de groupe, pas celle du binôme ; un post refusé, puis le bon ──
        mercredi = self.matin("2026-12-02")
        self.assertIn("groupe — écrire trois parcours d'étudiants", mercredi)
        self.assertNotIn("maquetter l'accueil", mercredi)
        self.assertNotIn("Atelier tests utilisateurs", mercredi)
        self.assertIn("échéance demain", mercredi)
        os.environ["SOLO_DONNEES"] = str(self.d)
        try:
            import editorial
            brouillons = self.d / editorial.BROUILLONS
            brouillons.mkdir(parents=True, exist_ok=True)
            fm = "---\ntype: contenu\nstatut: brouillon\ncanal: linkedin\nprojet: appli\nresume: x\ncree: '2026-12-02'\nmaj: '2026-12-02'\n---\n"
            (brouillons / "post-appli.md").write_text(fm + "# L'appli\n\nCette année, j'ai livré une appli qui aide les étudiants pressés.\n", encoding="utf-8")
            self.assertIn("post-appli", {g["contenu"] for g in editorial.releve(self.d, date(2026, 12, 2), avec_git=False)["garde"]})
            (brouillons / "post-appli.md").write_text(fm + "# L'appli\n\nJe veux livrer avec mon groupe une appli pour réviser plus vite. "
                                                      "Je fais d'abord ce qui sert le groupe.\n", encoding="utf-8")
            self.assertEqual(editorial.releve(self.d, date(2026, 12, 2), avec_git=False)["garde"], [])
        finally:
            os.environ.pop("SOLO_DONNEES", None)

        # ── jeudi : la note part, l'échéance disparaît ; la consigne de demain s'affiche ; une réponse dite, gardée ──
        note = next(a for a in json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))["actions"]
                    if a["title"] == "Envoyer la note d'intention au jury")
        self.ok("socle/echeance.py", "fait", note["id"], "--dit", self.ecrire("p.yml", {"preuve": "envoyée au jury"}), "--date", "2026-12-03")
        jeudi = self.matin("2026-12-03")
        self.assertNotIn("note d'intention", jeudi)
        self.assertIn("Trois minutes : le problème, la maquette, ce qu'on a appris.", jeudi)
        self.garder(SA_REPONSE_ORALE, "oral", "promoter", "comment on travaille", "2026-12-03")
        oral = json.loads(self.ok("socle/promoter.py", "pour", "appli", "organisme-formation", "--type", "oral", "--date", "2026-12-03"))
        self.assertEqual(oral["intentions"][0]["texte"], APPLI)                   # son projet, sans le réexpliquer

        # ── vendredi : le rendu du planning et la soutenance ; ses deux textes gardés, ses lois intactes ──
        vendredi = self.matin("2026-12-04")
        self.assertIn("formation Product building aujourd'hui : « rendu — Rendu de la maquette »", vendredi)
        self.assertIn("Soutenance de la maquette — échéance aujourd'hui", vendredi)
        gardes = self.ok("socle/style.py", "--date", "2026-12-04")
        self.assertIn("2026-11-30-boussole-ecrit-ce-qui-sert-le-groupe.md · ecrit · boussole", gardes)
        self.assertIn("2026-12-03-promoter-oral-comment-on-travaille.md · oral · promoter", gardes)
        for nom, octets in self.lois.items():                                     # rien n'a changé sans son accord
            self.assertEqual((self.d / f"10-sam/plume/{nom}").read_bytes(), octets)
        self.assertEqual(self.ok("scripts/ada.py", "check").count("⛔"), 0)


if __name__ == "__main__":
    unittest.main()
