"""Le canevas dans le premier jour (lot 1 du chantier canevas, points 1, 2, 3 et 7 — 04/12/2026).

Le premier skill ne s'écrit plus pendant l'installation : au premier lancement, l'accueil annonce « AVANT TON PREMIER
MATIN » tant que la priorité n° 1 n'a pas son savoir-faire, et le skill natif `canevas` porte la méthode (l'exemple
« Maîtriser mon assistant » aux lignes validées par l'utilisateur, la proposition de valeur en canevas, les trous, les
propositions marquées, l'objectif, le schéma, le skill fini à 90 %).
Témoins : une instance qui a déjà un skill à elle, ou sans projet dit, garde son premier matin à l'identique."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import brief_accueil  # noqa: E402
import formation  # noqa: E402
import init  # noqa: E402
import objectif  # noqa: E402
import perso  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 4)
CAP = {"projets": [{"id": "seances", "nom": "Mes séances", "contexte": "personnel", "description": "préparer mes séances"}]}
SKILL = (ROOT / ".claude/skills/canevas/SKILL.md").read_text(encoding="utf-8")
LIGNE = "🧭 AVANT TON PREMIER MATIN"


def canevas_valide(d):
    """Les étapes 1 et 2 du premier projet, jouées par leurs commandes."""
    import canevas
    import premier_projet
    canevas.page(d, J)
    premier_projet.compris(d, ["B", "A"])
    cases = {k: ["une ligne"] for k in canevas.CLES} | {"coute": ["2 heures par semaine, 0 €"],
             "fais": [{"texte": "Préparer", "execute": "skill:a-creer", "origine": "proposition"}]}
    canevas.poser(d, "mes-seances", {"projet": "seances", "nom": "Mes séances", "intro": "Bien préparer",
                                    "dimension": "reference", "cases": cases}, J)
    premier_projet.valider(d)


class Instance(unittest.TestCase):
    def creer(self, **rep):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], **rep}, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()


class Accueil(Instance):
    def test_sans_savoir_faire_le_canevas_passe_avant_le_matin(self):
        self.creer(cap=CAP)
        e = brief_accueil.accueil(self.d)
        self.assertIn(f"{LIGNE} (30 à 45 min) · étape 1 sur 3", e)   # séance 10 : mesuré ≈ 45 min
        self.assertIn("« Mes séances »", e)
        self.assertLess(e.index(LIGNE), e.index("Ce que je sais de toi"))
        self.assertNotIn("\n\n\n", e)                                       # trouvé en jouant le kit : ligne vide en double
        self.assertIn("👉 Mon conseil : commence par le pas ci-dessus (🧭)", e)   # le conseil ne contredit plus l'annonce
        self.assertNotIn("commence par 1.", e)

    def test_meme_pour_qui_cherche_un_poste_le_conseil_suit_le_canevas(self):
        self.creer(cap=CAP, modules=["jobs", "pipeline"], recherche="un CDI", comptes={"pro": "lou@exemple.fr"})
        e = brief_accueil.accueil(self.d)
        self.assertIn(LIGNE, e)
        self.assertNotIn("Un bon pitch sert à tout le reste", e)

    def test_temoin_un_skill_a_lui_garde_le_matin_a_l_identique(self):
        self.creer(cap=CAP)
        (self.d / ".claude/skills/seances").mkdir(parents=True)
        (self.d / ".claude/skills/seances/SKILL.md").write_text("---\nname: seances\ndescription: x\n---\n", encoding="utf-8")
        perso.inscrire(self.d, ".claude/skills/seances", "mes séances", "propre à mon activité", J)
        e = brief_accueil.accueil(self.d)
        self.assertNotIn(LIGNE, e)
        self.assertIn("👉 Mon conseil : commence par 1.", e)

    def test_un_premier_skill_sorti_sans_canevas_n_eteint_pas_le_projet(self):
        """22/12 (installation réelle) : le skill écrit d'abord, plus rien ne redemandait le canevas du projet."""
        self.creer(cap=CAP)
        (self.d / ".claude/skills/seances").mkdir(parents=True)
        (self.d / ".claude/skills/seances/SKILL.md").write_text("---\nname: seances\ndescription: x\n---\n", encoding="utf-8")
        perso.inscrire(self.d, ".claude/skills/seances", "mes séances", "propre à moi", date(2026, 12, 22))
        self.assertIn(LIGNE, brief_accueil.accueil(self.d))

    def test_temoin_sans_projet_dit_rien(self):
        self.creer(cap={})
        self.assertNotIn(LIGNE, brief_accueil.accueil(self.d))


class Pose(Instance):
    @requis
    def test_le_skill_natif_est_pose_pour_les_deux_outils(self):
        self.creer(cap=CAP, outil="les-deux")
        self.assertEqual((self.d / ".claude/skills/canevas").resolve(), (ROOT / ".claude/skills/canevas").resolve())
        self.assertTrue((self.d / ".agents/skills/canevas/SKILL.md").is_file())

    @requis
    def test_une_instance_d_avant_le_recoit_par_la_mise_a_jour_des_reglages(self):
        self.creer(cap=CAP)
        (self.d / ".claude/skills/canevas").unlink()                       # une instance installée avant le 04/12
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertIn((".claude/skills/canevas", (ROOT / ".claude/skills/canevas").resolve()),
                      [(o[1], Path(o[2]).resolve()) for o in ops if o[0] == "lien"])

    def test_les_commandes_que_le_skill_fait_jouer_marchent(self):
        self.creer(cap=CAP)
        self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(formation.main(["maitrise", "les-bases-de-ton-assistant", "--racine", str(self.d)]), 0)
        self.assertEqual(sum(l.startswith("| ") for l in out.getvalue().splitlines()[2:]), 9)   # les 9 notions, lisibles
        self.assertNotIn("acquise", out.getvalue().replace("à revoir", ""))   # le premier jour : 0 sur 9
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(objectif.main(["nouveau", "seances-reussies", "--projet", "seances", "--objectif",
                                            "mes joueurs progressent et le club le voit", "--racine", str(self.d)]), 0)
        self.assertTrue((self.d / "objectifs/seances-reussies/objectif.yml").is_file())


class Sequence(Instance):
    """Le parcours du skill joué de bout en bout : après lui, le matin reste un premier matin (accueil, sans la ligne
    🧭), le contrôle de début de session passe, et l'objectif neuf ne se pousse pas en tête du matin."""

    def test_apres_le_canevas_le_premier_matin_reste_propre(self):
        import subprocess
        self.creer(cap=CAP)
        sortir = contextlib.redirect_stdout(io.StringIO())
        with sortir:
            self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)
            (self.d / ".claude/skills/seances").mkdir(parents=True)
            (self.d / ".claude/skills/seances/SKILL.md").write_text("---\nname: seances\ndescription: x\n---\n", encoding="utf-8")
            refuse = ["inscrire", ".claude/skills/seances", "--quoi", "mes séances", "--pourquoi", "x"]
            self.assertEqual(perso.main(refuse), 1)                         # 23/12 : pas de premier skill avant son projet
            canevas_valide(self.d)
            self.assertEqual(perso.main(refuse + ["--canevas", "mes-seances"]), 0)
            self.assertEqual(formation.main(["jouer", "les-bases-de-ton-assistant", "--notion", "le skill", "--mode", "qcm",
                                             "--terminal", "--racine", str(self.d), "--date", J.isoformat()]), 0)
            self.assertEqual(formation.main(["cadence", "les-bases-de-ton-assistant", "--cadence", "chaque-jour",
                                             "--racine", str(self.d), "--date", J.isoformat()]), 0)
            self.assertEqual(objectif.main(["nouveau", "seances-reussies", "--projet", "seances", "--objectif",
                                            "qu'ils osent le 1 contre 1, et que le \"directeur\" le voie",
                                            "--racine", str(self.d)]), 0)
        self.assertTrue(brief_accueil.premier_matin(self.d))
        e = brief_accueil.accueil(self.d)
        self.assertIn("☀️ BONJOUR", e)
        self.assertNotIn(LIGNE, e)
        r = subprocess.run([sys.executable, str(self.d / "scripts/ada.py"), "check"], capture_output=True, text=True,
                           cwd=self.d, env={**os.environ, "SOLO_DONNEES": str(self.d)})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = io.StringIO()
        with contextlib.redirect_stdout(res):
            objectif.main(["--resume", "--racine", str(self.d)])
        self.assertNotIn("interrompue", res.getvalue())


class Methode(unittest.TestCase):
    def test_les_trois_etapes_dans_l_ordre_et_le_lien_donne(self):
        reperes = ["**Étape 1 · Comprendre la matrice", "canevas page --ouvrir` (sous l'outil de pages", "premier-projet quiz",
                   "**Étape 2 · Son projet, une première vue déjà remplie", "execute: skill:a-creer", "premier-projet valider",
                   "**Étape 3 · Le skill, écrit ensemble, greffé"]
        self.assertEqual([SKILL.index(x) for x in reperes], sorted(SKILL.index(x) for x in reperes))
        self.assertIn("recopies dans ta réponse l'adresse", SKILL)

    def test_l_exemple_porte_les_lignes_validees(self):
        for ligne in ("Un assistant qui fait avancer mes projets, pas à pas, à ma façon", "savoir m'en servir seul, sans mode d'emploi",
                      "Moi : mes projets pro et perso", "mon abonnement IA",
                      "Là où je lui écris et où je lui parle : l'app Claude, sur mon ordinateur",
                      "Il organise, il analyse, il prépare. Je décide.", "créer mon premier skill, puis les suivants",
                      "Fixer mes projets et mes priorités dans mon focus", "valider ou corriger, tout en améliorant mon assistant",
                      "Ma boîte à outils : focus, commands, skills, modules, agents, puis sub-agents et hooks",
                      "ce qu'il sait de moi : mes fiches, rangées",
                      "que je mets à sa disposition", "mon agenda…", "Le modèle qui le fait tourner", "NeoClast, qui fait",
                      "Une première séance de 45 minutes", "Mes objectifs tenus, rien laissé en suspens",
                      "je sais toujours où j'en suis, et pourquoi"):
            self.assertIn(ligne, SKILL, ligne)
        for case in ("Value proposition", "Customer segments", "Channels", "Customer relationships", "Key activities",
                     "Key resources", "Key partners", "Cost structure", "Revenue streams"):
            self.assertIn(case, SKILL, case)
        for vieux in ("Au fil de l'usage", "celui que je choisirai après", "mon point de reprise", "Moi d'abord",
                      "notre rendez-vous de chaque jour", "L'outil où je lui parle",
                      "Dix minutes par jour", "mon abonnement à l'outil", "Moi, solopreneur",
                      "notions de base", "des heures rendues", "rien ne part sans moi ·", "mon cap,",
                      "deux agents en", "mots pour m'en servir", "mes fichiers :",
                      "si je les lui ouvre", "dire oui, non, ou corriger", "il recherche, il analyse",
                      "app Claude de bureau", "boussole, skills, commandes"):     # séance 10 : remplacées (témoin)
            self.assertNotIn(vieux, SKILL, vieux)

    def test_les_trous_les_propositions_l_objectif_et_les_90_pour_cent(self):
        for repere in ("annoncer par son nom", "Business Model Canvas", "Le canevas est-il clair", "Aller à l'essentiel", "À creuser plus tard", "se nomme court", "un trait entre deux cases", "la\n  structure", "proposer du nouveau", "3️⃣ plus tard", "trous visibles", "L'organisation autour de lui", "proposer d'abord",
                       "Une proposition non acceptée n'est jamais écrite comme sienne", "sans objet ici",
                       "c'est toi qui crées, ou c'est moi ?", "À quoi verras-tu que ça réussit, pour chacun ?",
                       "objectif nouveau", "en schéma", "sept éléments", "ce qui n'a pas encore été essayé",
                       "perso inscrire", "L'améliorer", "tu viens de créer ton premier skill", "Une seule chose d'abord",
                       "dans son cadre", "trois choix au plus", "tiennent lieu d'explication de la notion",
                       "Le mot ne s'explique pas une seconde fois", "outil d'écriture de fichiers",
                       "seulement si l'outil d'écriture est refusé", "« à préciser »", "daté dans « L'améliorer »"):
            self.assertIn(repere, SKILL, repere)

    def test_le_matin_et_l_installation_y_renvoient(self):
        matin = " ".join((ROOT / ".claude/commands/morning-routine.md").read_text(encoding="utf-8").split())
        self.assertIn("Avant le premier matin", matin)
        self.assertIn("skill `canevas`", matin)
        installer = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")
        self.assertIn("seulement l'esquisse", installer)
        self.assertIn("skill natif `canevas`", installer)
        self.assertNotIn("Sur son oui, dans l'instance fraîchement créée", installer)   # plus de skill écrit à l'installation


if __name__ == "__main__":
    unittest.main()
