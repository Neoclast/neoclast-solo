"""T6 (28/11/2026) : les skills personnels du registre. La boussole et le matin RÉUTILISENT `config/perso.yml` : un skill
déjà déclaré se propose quand on reprend le projet, sans questionnaire de classement, ni à l'installation ni après."""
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

QUOI = "relire un chapitre du manuscrit : coquilles, répétitions, rythme"


class ALui(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire mon livre",
                                  "modules": [], "priorites": ["projets"]}, self.d, date(2026, 11, 30)), self.d)
        (self.d / "vide.json").write_text("{}", encoding="utf-8")
        (self.d / "suivi/premier-projet.json").write_text('{"tu": "2026-12-23"}\n', encoding="utf-8")   # le premier projet est passé : la règle des outils suivants

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def dire(self, donnees, code=0):
        (self.d / "dit.yml").write_text(yaml.safe_dump({**donnees, "issue": "appliquer"}, allow_unicode=True), encoding="utf-8")
        r = self.jouer("socle/boussole.py", "--issues", "dit.yml", "--quand", "2026-11-30T09:00")
        self.assertEqual(r.returncode, code, r.stdout + r.stderr[-600:])
        return r.stdout

    def skill(self):
        d = self.d / ".claude/skills/revision-manuscrit"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: revision-manuscrit\ndescription: relire un chapitre\n---\nRelire.\n", encoding="utf-8")
        self.ok("socle/perso.py", "inscrire", ".claude/skills/revision-manuscrit", "--quoi", QUOI,
                "--pourquoi", "ma façon de relire, propre à mon livre")

    def projets(self):
        self.dire({"projets": [{"id": "livre", "nom": "Mon livre", "contexte": "artistique"},
                               {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel"}],
                   "passages": [{"projet": "livre", "portee": "jour", "date": "2026-12-02", "moment": "matin",
                                 "pourquoi": "mercredi matin c'est mon livre"}]})

    def matin(self, jour="2026-12-02"):
        return self.ok("socle/brief.py", "--date", jour, "--heure", "09:00", "--fixtures", "vide.json")

    def test_le_skill_declare_est_propose_puis_d_office_apres_son_oui(self):
        self.projets()
        self.assertNotIn("🧩", self.matin())                                    # témoin : sans skill déclaré, aucune ligne
        self.skill()
        avant = self.matin()                                                   # déclaré, pas encore rattaché : proposé
        self.assertIn(f"🧩 À TOI       à proposer s'il sert l'action : revision-manuscrit — {QUOI}", avant)
        self.dire({"projets": [{"id": "livre", "skills": ["revision-manuscrit"]}]})       # son « oui »
        mercredi = self.matin()                                                # il reprend son chapitre : proposé d'office
        self.assertIn(f"🧩 À TOI       pour « Mon livre — premier geste à dire » : revision-manuscrit — {QUOI}", mercredi)
        self.assertNotIn("à proposer s'il sert l'action", mercredi)
        self.dire({"passages": [{"projet": "atelier", "portee": "jour", "date": "2026-12-03", "pourquoi": "jeudi, l'atelier"}]})
        self.assertNotIn("revision-manuscrit", self.matin("2026-12-03"))        # jeudi, l'atelier en tête : pas de ligne du livre
        f = json.loads(self.ok("socle/boussole.py", "favoris", "--quand", "2026-12-02T09:00"))
        self.assertEqual(f["projets"][0]["id"], "livre")
        self.assertEqual(f["projets"][0]["a_lui"], [{"nom": "revision-manuscrit", "type": "skill", "quoi": QUOI}])
        self.assertEqual(f["a_proposer"], [])
        self.assertIn("ce qui le sert : revision-manuscrit", self.ok("socle/boussole.py", "--detail", "--quand", "2026-12-02T09:00"))

    def test_sans_cap_pas_de_ligne_a_proposer(self):
        self.skill()                                                            # une instance qui n'use pas de la boussole
        self.assertNotIn("🧩", self.matin())

    def test_un_skill_inconnu_du_registre_ne_se_rattache_pas(self):
        self.projets()
        self.assertIn("absent de sa zone personnelle", self.dire({"projets": [{"id": "livre", "skills": ["fantome"]}]}, code=1))

    def test_l_installation_ne_demande_rien_sur_les_outils(self):
        texte = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8").lower()
        for mot in ("tes skills", "classe tes outils", "quels outils utilises"):
            self.assertNotIn(mot, texte)
        self.assertFalse((self.d / "config/perso.yml").exists())                # rien n'est créé tant qu'il n'a rien à lui

    def test_la_ligne_des_gabarits_identique_sous_les_deux_harnais(self):
        def ligne(nom):
            t = (ROOT / "templates" / nom).read_text(encoding="utf-8")
            return t[t.index("- **La boussole d'abord**"):t.index("- **Ce qui est à {prenom}**")]
        self.assertEqual(ligne("CLAUDE.md"), ligne("AGENTS.md"))
        self.assertIn("boussole favoris", ligne("CLAUDE.md"))
        self.assertIn("Jamais de questionnaire sur ses outils", ligne("CLAUDE.md"))


if __name__ == "__main__":
    unittest.main()
