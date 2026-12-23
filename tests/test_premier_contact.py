"""Le tout premier mot (06/12/2026) : sur une instance neuve, le démarrage de session donne la consigne d'accueil
(qui je suis, comment on travaille, le premier skill expliqué) ; un rappel court ensuite ; muet dès qu'il a appris.
Données fictives seulement."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402
import premier_contact  # noqa: E402

REP = {"assistant": "Iris", "protagoniste": {"prenom": "Nina", "nom": "Ferrand"}, "cli": "iris",
       "raison": "M'aider à lancer mon atelier sereinement.", "modules": ["formation"], "travail": "salarie",
       "cap": {"projets": [{"id": "formation", "nom": "Atelier de céramique", "contexte": "professionnel"}]}}


class PremierContact(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "iris"
        init.appliquer(init.plan(REP, self.d, date(2026, 12, 6)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def lancer(self, **env):
        return self.lancer_avec(**env)

    def lancer_avec(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "SOLO_ACCUEIL")}
        e |= {"SOLO_DONNEES": str(self.d), "HOME": self.t.name, **env}
        r = subprocess.run([sys.executable, str(ROOT / "socle/premier_contact.py"), *args], cwd=self.d,
                           capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return r.stdout

    def test_le_premier_salut_recoit_le_message_de_solo(self):
        s = self.lancer()
        self.assertIn("🌱 PREMIER CONTACT", s)
        self.assertIn("Si son premier message est une commande (/morning-routine", s)   # la routine directe : inchangée
        m = s.split(premier_contact.DEBUT + "\n")[1].split("\n" + premier_contact.FIN)[0]
        self.assertTrue(m.startswith("Salut Nina ! C'est la première fois qu'on se parle : je suis Iris"), m)
        self.assertIn("ton projet en tête : Atelier de céramique", m)
        self.assertIn("« M'aider à lancer mon atelier sereinement. »", m)            # ses mots, tels quels
        self.assertIn("Avant ta première routine, on met en place ton premier projet, maintenant", m)
        self.assertIn("Mon but : te conduire, pas à pas, vers la liberté que tu recherches", m)   # C-083 A
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("**L'assistant qui te conduit, pas à pas, vers la liberté que tu recherches.**", readme)
        self.assertIn("Solo est l'assistant qui va\n> le conduire progressivement vers la liberté qu'il recherche", readme)
        for a, b in zip(("① La page de ton assistant", "② Ton projet « Atelier de céramique »", "③ Le premier skill"),
                        ("② Ton projet « Atelier de céramique »", "③ Le premier skill", "un skill, c'est")):
            self.assertLess(m.index(a), m.index(b))                                  # 23/12 : les trois pas, dans l'ordre
        self.assertIn("🔒 PREMIER PROJET — étape 1 sur 3", s)
        self.assertIn("Compte 30 à 45 minutes", m)                          # séance 10 : mesuré ≈ 45 min
        self.assertNotIn("une dizaine de minutes", m.split("premier skill")[1])   # témoin
        self.assertIn("un skill, c'est une fiche de savoir-faire", m)
        self.assertNotIn("canevas", m)                                               # jamais la mécanique à l'écran
        self.assertIn("1️⃣ 🔴 ⚡ on lance le premier pas : la page de ton assistant", s)   # 23/12 : un seul cap, celui du verrou
        self.assertNotIn("de bout en bout : /morning", s)
        self.assertIn("SHERPA-FORMAT.md", s)                                         # la fin complète : la garde ne la refuse pas
        self.assertTrue((self.d / premier_contact.REPERE).is_file())

    def test_l_apercu_n_ecrit_rien(self):
        s = self.lancer_avec("--message")
        self.assertTrue(s.startswith("Salut Nina !"), s)
        self.assertFalse((self.d / premier_contact.REPERE).exists())

    def test_ensuite_un_rappel_court_jamais_l_accueil_deux_fois(self):
        self.lancer()
        s = self.lancer()
        self.assertIn("PREMIER CONTACT (rappel)", s)
        self.assertIn("ne le refais pas", s)
        self.assertNotIn(premier_contact.DEBUT, s)

    def test_muet_des_la_premiere_action(self):
        p = self.d / "suivi/etat.json"
        etat = json.loads(p.read_text(encoding="utf-8"))
        etat["actions"] = {"a1": {"titre": "x"}}
        p.write_text(json.dumps(etat), encoding="utf-8")
        self.assertEqual(self.lancer(), "")

    def test_muet_des_qu_un_skill_a_lui_existe_meme_sans_action(self):
        # le premier skill construit, aucune action ni échéance encore : l'accueil ne revient pas à chaque démarrage
        import perso
        self.lancer()                                                                # l'accueil a été fait
        (self.d / ".claude/skills/atelier").mkdir(parents=True)
        (self.d / ".claude/skills/atelier/SKILL.md").write_text("---\nname: atelier\ndescription: x\n---\n", encoding="utf-8")
        perso.inscrire(self.d, ".claude/skills/atelier", "mon atelier", "propre à mon activité", date(2026, 12, 6))
        self.assertEqual(self.lancer(), "")

    def test_muet_sur_demande_et_sans_reponses(self):
        self.assertEqual(self.lancer(SOLO_ACCUEIL="non"), "")
        (self.d / "00-boussole/reponses-installation.yml").unlink()
        self.assertEqual(self.lancer(), "")

    def test_sans_projet_le_premier_matin_au_lieu_du_skill(self):
        rep = premier_contact  # noqa: F841
        f = self.d / "00-boussole/reponses-installation.yml"
        import yaml
        r = yaml.safe_load(f.read_text(encoding="utf-8"))
        r.pop("cap", None)
        f.write_text(yaml.safe_dump(r, allow_unicode=True), encoding="utf-8")
        s = self.lancer()
        self.assertIn("ce que j'ai compris de toi", s)
        self.assertNotIn("premier skill", s)

    def test_le_gabarit_branche_le_demarrage(self):
        g = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))
        cmds = [h["command"] for e in g["hooks"]["SessionStart"] for h in e["hooks"]]
        self.assertTrue(any("premier-contact" in c and "|| true" in c for c in cmds))
        self.assertIn("Le tout premier mot accueille", (ROOT / "templates/CLAUDE.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
