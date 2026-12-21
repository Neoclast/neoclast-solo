"""Le premier jour (séance d'essai du 04/12/2026) : le matin part de la priorité n° 1, l'assistant propose de
lui-même, et « Les bases de ton assistant » est une formation native, déjà écrite, en questions à choix."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import brief_accueil  # noqa: E402
import formation  # noqa: E402
import formation_banque as banque  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 4)
CAP = {"projets": [{"id": "atelier", "nom": "Mon atelier", "contexte": "personnel", "description": "préparer mes séances"},
                   {"id": "site", "nom": "Mon site", "contexte": "professionnel", "description": "le lancer"}]}
PITCH = {"public": "ami"}


class PremierMatin(unittest.TestCase):
    def test_la_priorite_1_passe_avant_le_pitch(self):
        g = brief_accueil.gestes({"modules": [], "cap": CAP}, PITCH)
        self.assertIn("Mon atelier", g[0])
        self.assertIn("priorité n° 1", g[0])
        self.assertIn("Plus tard", next(x for x in g if "pitch" in x))
        self.assertFalse(any("/focus-board" in x for x in g))            # il vient de dire ce qui compte : on ne le redemande pas

    def test_temoin_qui_cherche_un_poste_garde_le_pitch_en_tete(self):
        g = brief_accueil.gestes({"modules": ["jobs", "pipeline"], "recherche": "un CDI", "cap": CAP}, PITCH)
        self.assertIn("pitch court", g[0])
        self.assertNotIn("Plus tard", g[0])

    def test_temoin_sans_projet_rien_ne_change(self):
        g = brief_accueil.gestes({"modules": []}, PITCH)
        self.assertIn("pitch court", g[0])
        self.assertTrue(any("/focus-board" in x for x in g))


class Conseil(unittest.TestCase):
    """Trouvé en jouant le kit (04/12) : le conseil vantait le pitch alors que le geste 1 était la priorité n° 1."""

    def ecran(self, skill_a_lui=True, **rep):
        t = tempfile.TemporaryDirectory()
        d = Path(t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, **rep}, d, J), d)
        if skill_a_lui:                      # le matin qui suit le canevas (lot 1, 04/12) : son premier skill existe
            import perso
            (d / ".claude/skills/seances").mkdir(parents=True)
            (d / ".claude/skills/seances/SKILL.md").write_text("---\nname: seances\ndescription: x\n---\n", encoding="utf-8")
            perso.inscrire(d, ".claude/skills/seances", "mes séances", "propre à mon activité", J)
        from unittest import mock
        with t, mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
            return brief_accueil.accueil(d)

    def test_le_conseil_suit_le_geste_1(self):
        e = self.ecran(modules=[], priorites=[], cap=CAP, amorce={"reponse": "J'encadre des séances.", "public": "ami"})
        self.assertIn("1. Avancer sur « Mon atelier »", e)
        self.assertIn("C'est ta priorité", e)
        self.assertNotIn("Un bon pitch sert à tout le reste", e)
        self.assertIn("Plus tard, quand un projet en aura besoin : ton pitch court", e)   # le pitch existe bien

    def test_temoin_sans_projet_le_conseil_du_pitch_reste(self):
        e = self.ecran(modules=[], priorites=[], cap={}, amorce={"reponse": "J'encadre des séances.", "public": "ami"})
        self.assertIn("Un bon pitch sert à tout le reste", e)


class Bases(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_la_formation_native_arrive_ecrite_et_valide(self):
        self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)
        d = self.d / "formations/les-bases-de-ton-assistant"
        qs = banque.banque(d)                                         # refuse une banque invalide
        c = banque.cours(d, qs)                                       # refuse un cours invalide, ou une notion sans cours
        self.assertEqual(len(qs), 18)
        self.assertTrue(all(q["type"] == "qcm" for q in qs))          # questions fermées
        self.assertEqual(list(c), ["le focus", "la commande", "le skill", "le module", "l'agent", "le sub-agent", "le hook",
                                   "natif ou à toi", "le fichier .md"])           # 21/12 : la liste unique des neuf notions
        for notion in c:
            self.assertEqual(sum(q["notion"] == notion for q in qs), 2, notion)
        texte = (d / "cours.yml").read_text(encoding="utf-8") + (d / "questions.yml").read_text(encoding="utf-8")
        self.assertNotIn("le point de reprise", {q["notion"] for q in qs} | set(c))   # sorti des bases : appris le jour où il sert
        reprise = ROOT / "templates/formation/reprise"
        self.assertEqual([q["id"] for q in banque.banque(reprise)], ["b11", "b12"])          # ses deux questions, gardées
        self.assertIn("NEXT_SESSION.md", (reprise / "cours.yml").read_text(encoding="utf-8"))
        self.assertNotIn("global", texte.lower())                     # jamais l'atelier : « natif » et « à toi »
        self.assertEqual(len(banque.tirage(d, banque.loi(self.d), J, n=18, mode="qcm", graine=1)), 18)

    def test_les_bases_d_une_instance_d_avant_sont_completees_sans_rien_reecrire(self):
        """21/12 : une instance porte le cours à six notions. `formation bases` lui ajoute les quatre qui manquent, au
        bout de ses deux fichiers ; ce qu'elle porte (ses lignes, « le point de reprise ») reste mot pour mot."""
        import subprocess
        d = formation.nouvelle(self.d, formation.BASES["sujet"], "decouverte", "x", J, modele="bases")
        avant = {}
        for f in ("cours.yml", "questions.yml"):
            vieux = subprocess.run(["git", "show", f"0973a493:produits/solo/templates/formation/bases/{f}"],
                                   capture_output=True, text=True, cwd=ROOT)
            if vieux.returncode:
                self.skipTest("hors du dépôt de l'atelier : l'ancien cours ne se lit pas")
            avant[f] = vieux.stdout + "# une ligne à elle\n"
            (d / f).write_text(avant[f], encoding="utf-8")
        self.assertEqual(len(banque.cours(d, banque.banque(d))), 6)
        self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)
        qs = banque.banque(d)
        c = banque.cours(d, qs)
        self.assertEqual(set(c) - {"le point de reprise"}, {"le focus", "la commande", "le skill", "le module", "l'agent",
                                                           "le sub-agent", "le hook", "natif ou à toi", "le fichier .md"})
        self.assertIn("le point de reprise", c)                                   # le sien : jamais retiré
        self.assertEqual(len(qs), 20)
        for f in ("cours.yml", "questions.yml"):
            self.assertTrue((d / f).read_text(encoding="utf-8").startswith(avant[f]), f)       # rien de réécrit
        deux = {f: (d / f).read_text(encoding="utf-8") for f in avant}
        self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)
        self.assertEqual({f: (d / f).read_text(encoding="utf-8") for f in avant}, deux)       # témoin : rien deux fois

    def test_une_notion_a_la_fois(self):
        d = formation.nouvelle(self.d, formation.BASES["sujet"], "decouverte", "x", J, modele="bases")
        qs = banque.tirage(d, banque.loi(self.d), J, mode="qcm", notion="le skill", graine=1)
        self.assertEqual([q["notion"] for q in qs], ["le skill", "le skill"])
        with self.assertRaises(formation.Refus):                      # une notion inconnue ne tire rien
            banque.tirage(d, banque.loi(self.d), J, mode="qcm", notion="le martien")
        self.assertEqual(formation.main(["jouer", d.name, "--notion", "le martien", "--racine", str(self.d)]), 1)

    def test_le_rythme_choisi_regle_la_seance_due(self):
        from datetime import timedelta
        d = formation.nouvelle(self.d, formation.BASES["sujet"], "decouverte", "x", J, modele="bases")
        due = lambda jours: formation.etat(self.d, J + timedelta(days=jours))[0]["due"]   # noqa: E731
        self.assertFalse(due(2))                                      # témoin : sans rythme choisi, 7 jours
        self.assertTrue(due(7))
        formation.cadence(self.d, d.name, "chaque-jour", J)
        self.assertFalse(due(0))
        self.assertTrue(due(1))
        formation.cadence(self.d, d.name, "tous-les-2-jours", J)
        self.assertFalse(due(1))
        self.assertTrue(due(2))
        formation.cadence(self.d, d.name, "deux-par-jour", J)
        self.assertTrue(due(0))
        formation.cadence(self.d, d.name, "a-la-demande", J)
        self.assertFalse(due(30))                                     # jamais proposée : il la demande
        with self.assertRaises(formation.Refus):
            formation.cadence(self.d, d.name, "chaque-heure", J)

    def test_deux_fois_refuse(self):
        formation.nouvelle(self.d, formation.BASES["sujet"], "decouverte", "x", J, modele="bases")
        with self.assertRaises(formation.Refus):
            formation.nouvelle(self.d, formation.BASES["sujet"], "decouverte", "x", J, modele="bases")

    def test_temoin_sans_modele_la_banque_nait_vide(self):
        d = formation.nouvelle(self.d, "Autre sujet", "decouverte", "x", J)
        with self.assertRaises(formation.Refus):
            banque.banque(d)

    def test_modele_inconnu_refuse(self):
        with self.assertRaisesRegex(formation.Refus, "modèle"):
            formation.nouvelle(self.d, "Sujet", "decouverte", "x", J, modele="martien")


class Regles(unittest.TestCase):
    def test_les_deux_gabarits_portent_les_regles_du_premier_jour(self):
        for f in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            t = (ROOT / f).read_text(encoding="utf-8")
            for titre in ("Parler la langue de {prenom}", "Proposer, pas attendre", "Apprendre son assistant, d'office",
                          "La première page", "Le point de reprise s'explique"):
                self.assertIn(f"- **{titre}**", t, f"{f} : {titre}")
            self.assertIn("jamais de l'atelier", t.replace("\n  ", " "))

    def test_les_commandes_portent_le_premier_jour(self):
        self.assertIn("Le premier matin part de sa priorité n° 1", (ROOT / ".claude/commands/morning-routine.md").read_text(encoding="utf-8"))
        i = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")
        self.assertIn("trois phrases pour la suite", i)
        self.assertIn("formation bases` (l'auto-formation, d'office", i)
        f = (ROOT / ".claude/commands/training.md").read_text(encoding="utf-8")
        self.assertIn("formation bases", f)
        self.assertIn("questions fermées", f)


if __name__ == "__main__":
    unittest.main()
