"""Lot 2 de la boussole, T5 (28/11/2026) : une formation suivie en école ou en centre. Un dossier de ressources
enrichi au fil des cours, un planning recopié des documents déposés, le travail de groupe ; le jour dit (pas la
veille), le matin montre la séance ou la tâche de « moi ». Aucune connexion à une plateforme."""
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

SLUG = "product-building"


class Ecole(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "finir ma formation",
                                  "modules": [], "priorites": ["projets", "formation"],
                                  "amorce": {"reponse": "Je reprends mes études.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / "vide.json").write_text("{}", encoding="utf-8")
        self.ok("socle/formation.py", "nouvelle", "Product building", "--niveau", "guide",
                "--objectif", "livrer le projet de groupe et le présenter", "--date", "2026-11-30")
        self.f = self.d / "formations" / SLUG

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

    def matin(self, jour):
        return self.ok("socle/brief.py", "--date", jour, "--heure", "09:00", "--fixtures", "vide.json")

    def ecole(self, *args, jour="2026-11-30"):
        return ("socle/formation_ecole.py", *args, "--date", jour)

    def remplir(self, planning=None, groupe=None):
        (self.f / "ressources/calendrier.pdf").write_bytes(b"%PDF-1.4 calendrier")
        (self.f / "ressources/consignes-projet.md").write_text("# Le projet de groupe\n", encoding="utf-8")
        (self.f / "planning.yml").write_text(yaml.safe_dump({"seances": planning if planning is not None else [
            {"date": "2026-12-02", "quoi": "Atelier prototypage", "type": "cours", "ressource": "calendrier.pdf"},
            {"date": "2026-12-05", "quoi": "Rendu de la maquette", "type": "rendu", "ressource": "consignes-projet.md"}]},
            allow_unicode=True), encoding="utf-8")
        (self.f / "groupe.yml").write_text(yaml.safe_dump(groupe or {"membres": ["moi", "binôme"], "taches": [
            {"qui": "moi", "quoi": "écrire le parcours utilisateur", "pour": "2026-12-03"},
            {"qui": "binôme", "quoi": "maquetter l'écran d'accueil", "pour": "2026-12-03"}]}, allow_unicode=True), encoding="utf-8")

    def test_le_planning_arrive_le_jour_dit_pas_la_veille(self):
        self.ok(*self.ecole("poser", SLUG))
        self.assertTrue((self.f / "ressources").is_dir())
        self.remplir()
        self.assertNotIn("Atelier prototypage", self.matin("2026-12-01"))          # la veille : rien
        mardi = self.matin("2026-12-02")
        self.assertIn("formation Product building aujourd'hui : « cours — Atelier prototypage »", mardi)   # entre « » : une donnée
        mercredi = self.matin("2026-12-03")
        self.assertIn("groupe — écrire le parcours utilisateur", mercredi)          # la tâche de « moi »
        self.assertNotIn("maquetter l'écran d'accueil", mercredi)                   # celle du binôme : pas au matin de Lou
        self.assertNotIn("Atelier prototypage", mercredi)
        b = self.ok(*self.ecole(SLUG, jour="2026-12-01"))
        self.assertIn("2026-12-02 cours — Atelier prototypage", b)
        self.assertIn("2 lisible(s)", b)

    def test_temoin_sans_cadre_ecole_rien_ne_change(self):
        self.assertIn("pas une formation en école", self.refus(*self.ecole(SLUG)))
        self.assertNotIn("aujourd'hui :", self.matin("2026-12-02"))

    def test_un_planning_faux_est_refuse_sans_faire_tomber_le_matin(self):
        self.ok(*self.ecole("poser", SLUG))
        self.remplir(planning=[{"date": "mardi", "quoi": "x", "type": "cours"},
                               {"date": "2026-12-02", "quoi": "y", "type": "fete"},
                               {"date": "2026-12-02", "quoi": "z", "type": "cours", "ressource": "../../../etc/hosts"}])
        r = self.refus(*self.ecole(SLUG))
        for raison in ("'mardi'", "'fete'", "absente de ressources/"):
            self.assertIn(raison, r)
        self.matin("2026-12-02")                                                      # le matin tient debout
        self.remplir(groupe={"membres": ["moi"], "taches": [{"qui": "inconnu", "quoi": "x", "pour": "2026-12-02"}]})
        self.assertIn("n'est pas un membre du groupe", self.refus(*self.ecole(SLUG)))

    def test_un_planning_illisible_se_dit_au_matin(self):
        """Sécurisation L9 : la faute se dit au matin (jamais un zéro muet) ; un groupe faux n'efface pas la séance."""
        self.ok(*self.ecole("poser", SLUG))
        self.remplir()
        self.assertNotIn("illisible", self.matin("2026-12-02"))                     # témoin : planning sain
        self.remplir(planning=[{"date": "2026-12-02", "quoi": "z", "type": "cours", "ressource": "a\0b"}])
        self.assertIn(f"{SLUG} : planning ou groupe illisible, `solo ecole {SLUG}`", self.matin("2026-12-02"))
        self.assertIn("absente de ressources/", self.refus(*self.ecole(SLUG)))      # le caractère nul : une faute, pas une trace
        self.remplir(groupe={"membres": ["moi"], "taches": [{"qui": "inconnu", "quoi": "x", "pour": "2026-12-02"}]})
        mardi = self.matin("2026-12-02")
        self.assertIn("illisible", mardi)
        self.remplir(groupe={"membres": ["moi"], "taches": [{"qui": "inconnu", "quoi": "x", "pour": "2026-12-02"}]}, planning=None)
        mardi = self.matin("2026-12-02")
        self.assertIn("« cours — Atelier prototypage » — ⚠️", mardi)                # le groupe faux n'efface pas la séance, il se dit

    def test_entrees_bornees_et_liens_qui_sortent(self):
        """L16 · L17 : un alias YAML ne se développe pas ; un lien symbolique qui sort de l'instance n'est ni une
        formation ni une ressource ; un autre cadre ne s'écrase pas."""
        self.ok(*self.ecole("poser", SLUG))
        self.remplir()
        bombe = "a: &a [x, x, x, x, x, x, x, x, x]\nb: &b [*a, *a, *a, *a, *a, *a, *a, *a, *a]\n"
        (self.f / "groupe.yml").write_text(bombe + "membres: [moi]\ntaches: [{qui: moi, quoi: *b, pour: 2026-12-02}]\n", encoding="utf-8")
        self.assertIn("`quoi` est un texte", self.refus(*self.ecole(SLUG)))
        dehors = Path(self.t.name) / "dehors"
        dehors.mkdir()
        (dehors / "cle.md").write_text("secret", encoding="utf-8")
        (self.f / "ressources/cours1.md").symlink_to(dehors / "cle.md")
        self.remplir()
        self.assertIn("2 lisible(s)", self.ok(*self.ecole(SLUG)))                   # le lien n'est pas compté
        (dehors / "README.md").write_text("---\nsujet: x\n---\n", encoding="utf-8")
        (self.d / "formations/piege").symlink_to(dehors)
        self.assertIn("hors instance", self.refus(*self.ecole("poser", "piege")))
        self.assertFalse((dehors / "planning.yml").exists())
        autre = self.d / "formations/autre"
        autre.mkdir()
        (autre / "README.md").write_text("---\nsujet: autre\ncadre: entreprise\n---\n", encoding="utf-8")
        self.assertIn("ne s'écrase pas", self.refus(*self.ecole("poser", "autre")))

    def test_un_format_non_lu_est_signale(self):
        self.ok(*self.ecole("poser", SLUG))
        self.remplir()
        (self.f / "ressources/cours-3.pptx").write_bytes(b"pptx")
        self.assertIn("1 autre(s) à convertir en pdf ou .md : cours-3.pptx", self.ok(*self.ecole(SLUG)))

    def test_le_cadre_ne_se_pose_qu_une_fois(self):
        self.ok(*self.ecole("poser", SLUG))
        self.assertIn("déjà une formation en école", self.refus(*self.ecole("poser", SLUG)))
        self.assertIn("aucune formation", self.refus(*self.ecole("poser", "inconnue")))


if __name__ == "__main__":
    unittest.main()
