"""Le skill qui progresse avec des faits réels (solo v0.1.9 lot 2, note du 18/12/2026 § 6, critères 1 à 6)."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import progres  # noqa: E402
import canevas_skills  # noqa: E402
from unittest import mock  # noqa: E402


def soir_de(d: Path):
    """`soir` lit l'instance dès son import : il se charge sous SOLO_DONNEES, comme test_soir_agenda."""
    import importlib
    with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
        import soir
        return importlib.reload(soir)

J = date(2026, 12, 19)
SKILL = """---
name: seances
description: préparer une séance
---
# Mes séances

## Comment

Trois temps.

## L'améliorer

À une remarque, l'avant → après.

## Jamais

Rien sans son oui.
"""


class Progres(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text("version: 1\nassistant: Ada\nprotagoniste:\n  prenom: Lou\n  nom: Martin\n"
                                                    "  dossier: 10-lou\ncli: ada\noutil: claude\nmodules: core\n", encoding="utf-8")
        (self.d / ".claude/skills/seances").mkdir(parents=True)
        (self.d / ".claude/skills/seances/SKILL.md").write_text(SKILL, encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def essai(self, le="2026-12-18"):
        progres.proposer(self.d, "seances", "l'exercice du miroir", "guide du club", jour=J)
        return progres.essayer(self.d, "seances", 1, "les enfants tiennent 10 minutes", le, jour=J)

    def test_1_un_essai_sans_critere_est_refuse_et_dit_ce_qui_manque(self):
        progres.proposer(self.d, "seances", "l'exercice du miroir", "guide du club", jour=J)
        with self.assertRaisesRegex(progres.Refus, "critère"):
            progres.essayer(self.d, "seances", 1, "  ", "2026-12-20")
        self.assertEqual(progres.lire(self.d, "seances")[0]["niveau"], "propose")       # rien d'écrit
        self.assertEqual(self.essai()["niveau"], "essaye")                               # témoin : avec, il passe

    def test_2_appliquer_seulement_un_valide_et_rien_sans_oui(self):
        self.essai()
        with self.assertRaisesRegex(progres.Refus, "seul un ✅"):
            progres.appliquer(self.d, "seances", 1, "un exercice court ouvre la séance")
        progres.resultat(self.d, "seances", 1, "tenu 12 minutes", "valide", jour=J)
        f = self.d / ".claude/skills/seances/SKILL.md"
        avant, apres, ecrit = progres.appliquer(self.d, "seances", 1, "un exercice court ouvre la séance", jour=J)
        self.assertFalse(ecrit)
        self.assertEqual(f.read_text(encoding="utf-8"), SKILL)                           # rien sans --oui
        self.assertIn("L'améliorer", avant)
        self.assertIn("progrès n°1", apres)
        progres.appliquer(self.d, "seances", 1, "un exercice court ouvre la séance", oui=True, jour=J)
        t = f.read_text(encoding="utf-8")
        self.assertIn("- un exercice court ouvre la séance (validé le 19/12/2026, progrès n°1)\n\n## Jamais", t)
        for fait in ("tenu 12 minutes", "10 minutes", "guide du club"):                 # le skill ne porte pas les faits
            self.assertNotIn(fait, t)
        with self.assertRaisesRegex(progres.Refus, "déjà dans le skill"):               # deux fois : une seule ligne
            progres.appliquer(self.d, "seances", 1, "un exercice court ouvre la séance", oui=True, jour=J)
        self.assertEqual(f.read_text(encoding="utf-8"), t)

    def test_2c_la_section_en_gras_se_trouve_aussi(self):
        f = self.d / ".claude/skills/seances/SKILL.md"
        f.write_text(SKILL.replace("## L'améliorer", "**Pour l’améliorer**"), encoding="utf-8")
        self.essai()
        progres.resultat(self.d, "seances", 1, "tenu", "valide", jour=J)
        progres.appliquer(self.d, "seances", 1, "une règle", oui=True, jour=J)
        self.assertIn("l'avant → après.\n- une règle (validé le 19/12/2026, progrès n°1)\n\n## Jamais", f.read_text(encoding="utf-8"))

    def test_2b_un_skill_venu_de_solo_ne_s_ecrit_jamais_a_travers_son_lien(self):
        moteur = self.d / "moteur/seances"
        moteur.mkdir(parents=True)
        (moteur / "SKILL.md").write_text(SKILL, encoding="utf-8")
        avant = hashlib.sha256((moteur / "SKILL.md").read_bytes()).hexdigest()
        lien = self.d / ".claude/skills/seances"
        (lien / "SKILL.md").unlink()
        lien.rmdir()
        lien.symlink_to(moteur)
        self.essai()
        progres.resultat(self.d, "seances", 1, "tenu", "valide", jour=J)
        with self.assertRaisesRegex(progres.Refus, "/contribute"):
            progres.appliquer(self.d, "seances", 1, "une règle", oui=True)
        self.assertEqual(hashlib.sha256((moteur / "SKILL.md").read_bytes()).hexdigest(), avant)

    def test_3_un_laisse_n_est_plus_propose(self):
        self.essai()
        progres.resultat(self.d, "seances", 1, "5 minutes", "laisse", raison="trop long pour eux", jour=J)
        with self.assertRaisesRegex(progres.Refus, "plus reproposée"):
            progres.proposer(self.d, "seances", "L'exercice  du miroir", "Guide du club")
        self.assertEqual(progres.proposer(self.d, "seances", "l'exercice du miroir", "un autre coach")["n"], 2)   # témoin

    def test_4_le_soir_une_question_par_essai_echu_et_plus_rien_apres(self):
        self.essai(le="2026-12-20")
        self.assertEqual(progres.echus(self.d, J), [])                                   # pas encore l'occasion
        self.assertEqual(len(progres.echus(self.d, date(2026, 12, 20))), 1)
        soir = soir_de(self.d)
        ecran = soir.ecran({**self.releve(), "essais": progres.echus(self.d, date(2026, 12, 20))})
        self.assertEqual(ecran.count("🧪 ESSAI"), 1)
        with self.assertRaisesRegex(progres.Refus, "prochaine occasion"):
            progres.resultat(self.d, "seances", 1, "", "pas-encore", jour=date(2026, 12, 20))
        progres.resultat(self.d, "seances", 1, "", "pas-encore", le="2026-12-27", jour=date(2026, 12, 20))
        self.assertEqual(progres.echus(self.d, date(2026, 12, 21)), [])                 # la réponse éteint la question
        self.assertEqual(len(progres.echus(self.d, date(2026, 12, 27))), 1)            # elle revient à la date dite
        progres.resultat(self.d, "seances", 1, "tenu", "valide", jour=date(2026, 12, 27))
        self.assertEqual(progres.echus(self.d, date(2027, 1, 10)), [])
        self.assertNotIn("🧪", soir.ecran(self.releve()))

    def releve(self):
        return {"date": "2026-12-20", "deja": False, "reserve": None, "priorites": [], "revues_dues": [], "commandes": [],
                "a_envoyer": [], "a_capitaliser": [], "demain": {"evenements": []}}

    def test_5_mes_skills_montre_le_progres_la_page_a_partager_non(self):
        self.essai()
        progres.resultat(self.d, "seances", 1, "tenu", "valide", jour=J)
        progres.proposer(self.d, "seances", "une autre idée", "une séance", jour=J)
        tous = [{"id": "c1", "nom": "Mes séances", "skill": "seances", "exemple": False, "projet_nom": "",
                 "branche": "pro", "cases": {}}]
        f = canevas_skills.page(self.d, self.d / "moteur", tous, {}, {})["moi"][0]
        self.assertEqual(f["progres"]["compte"], "1 ✅ · 1 📚")
        self.assertIn("l'exercice du miroir", f["progres"]["dernier"])
        f = canevas_skills.page(self.d, self.d / "moteur", tous, {}, {}, partage=True)["moi"][0]
        self.assertIsNone(f["progres"])

    def test_la_commande_passe_par_le_lanceur_et_refuse_un_skill_inconnu(self):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, str(ROOT / "scripts/solo.py"), "skill", "progres", "seances", "proposer",
                            "--idee", "un rituel d'ouverture", "--source", "un autre coach"], capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("📚 n°1", r.stdout)
        r = subprocess.run([sys.executable, str(ROOT / "scripts/solo.py"), "skill", "progres", "inconnu", "proposer",
                            "--idee", "x", "--source", "y"], capture_output=True, text=True, env=e)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.d / "journal/skills/inconnu.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
