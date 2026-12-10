"""Séance d'essai du 06/12/2026 (lot 1 + lot 2, GO du fondateur) : le passage vers l'autre produit (clés `remplace` et
`canevas`, refus lisible d'un dossier interdit, la première brique dite), et les règles écrites qu'il a demandées.
Données fictives seulement."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import canevas  # noqa: E402
import passage  # noqa: E402
import remarque  # noqa: E402
import brief_accueil  # noqa: E402
import test_produits_complementaires as tpc  # noqa: E402
J = tpc.J

import contextlib  # noqa: E402
import io  # noqa: E402
import yaml  # noqa: E402

LIRE = lambda f: (ROOT / f).read_text(encoding="utf-8")  # noqa: E731


class PassageSeance7(tpc.Instance):
    poser, preparer = tpc.Passage.poser, tpc.Passage.preparer         # sans hériter de ses tests

    def poser_aussi(self, ident: str, d: dict):
        f = self.base / f"{ident}.yml"
        f.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(canevas.main(["poser", ident, "--dit", str(f), "--racine", str(self.d), "--date", J.isoformat()]), 0)

    def test_une_idee_neuve_dit_ce_qu_elle_remplace(self):
        code, sortie = self.preparer(nom="Club", idee="Une application pour un club",
                                     remplace=["les inscriptions sur papier", "les relances par SMS"])
        self.assertEqual(code, 0, sortie)
        cdc = (self.base / "Projects/appli/CDC.md").read_text(encoding="utf-8")
        self.assertIn("## C. Ce que ça remplace (comment il s'y prend aujourd'hui)\n- les inscriptions sur papier\n"
                      "- les relances par SMS", cdc)
        dit = passage.lire_dit(Path(self.dit(nom="Club", idee="x", remplace="le papier")))
        self.assertNotIn("C. ce que ça remplace", passage.trous(self.d, dit, J))
        temoin = passage.lire_dit(Path(self.dit(nom="Club", idee="x")))
        self.assertIn("C. ce que ça remplace", passage.trous(self.d, temoin, J))          # témoin : sans la clé, un trou

    def test_un_canevas_precis_sans_melange(self):
        self.poser()                                                             # le canevas « seances » du projet
        autre = {"projet": "seances", "nom": "Le cas du club", "cases": {"pour_qui": ["Les parents du club"],
                                                                         "fais": ["Tout au cahier"]}}
        self.poser_aussi("cas-club", autre)
        code, sortie = self.preparer(nom="Club", idee="Une application pour un club", canevas="cas-club")
        self.assertEqual(code, 0, sortie)
        cdc = (self.base / "Projects/appli/CDC.md").read_text(encoding="utf-8")
        self.assertIn("- Les parents du club", cdc)
        self.assertNotIn("Mes joueurs de 11 à 13 ans", cdc)                     # l'autre canevas du projet n'y entre pas
        code, sortie = self.cli(passage, "preparer", "--vers", str(self.base / "autre"), "--plan",
                                "--dit", self.dit(nom="Club", idee="x", canevas="inconnu"), "--date", J.isoformat())
        self.assertEqual(code, 2)
        self.assertIn("n'est pas posé", sortie)
        # témoin : par le projet seul, les deux canevas du projet se mélangent (ce que la clé évite)
        dit = passage.lire_dit(Path(self.dit(nom="Club", idee="x", projet="seances")))
        t = passage.texte(self.d, dit, J)
        self.assertIn("Mes joueurs de 11 à 13 ans", t)
        self.assertIn("Les parents du club", t)

    def test_un_dossier_interdit_se_refuse_en_clair_sans_trace(self):
        interdit = self.base / "verrou"
        interdit.mkdir()
        os.chmod(interdit, 0o500)
        try:
            code, sortie = self.cli(passage, "preparer", "--vers", str(interdit / "appli"),
                                    "--dit", self.dit(nom="Club", idee="x"), "--date", J.isoformat())
        finally:
            os.chmod(interdit, 0o700)
        self.assertEqual(code, 2, sortie)
        self.assertIn("je ne peux pas écrire dans", sortie)
        self.assertIn("~/NeoClast/<nom-court>", sortie)
        self.assertNotIn("Traceback", sortie)

    def test_la_premiere_brique_est_dite(self):
        code, sortie = self.preparer(nom="Club", idee="Une application pour un club")
        self.assertEqual(code, 0, sortie)
        self.assertIn("🧱 première brique posée", sortie)
        self.assertIn("rien à déplacer", sortie)


class Remarques(tpc.Instance):
    def test_une_remarque_se_garde_mot_pour_mot_et_se_propose(self):
        f = self.base / "r.txt"
        f.write_text("Au premier « salut », il faudrait m'accueillir.\nEt m'expliquer le skill.", encoding="utf-8")
        code, s = self.cli(remarque, "ajouter", "--dit", str(f), "--date", J.isoformat())
        self.assertEqual(code, 0, s)
        self.assertIn("reviens à ce que vous faisiez", s)
        y = self.base / "r.yml"
        y.write_text('dit: "La page plutôt que le terminal."\npendant: une évaluation\n', encoding="utf-8")
        self.assertEqual(self.cli(remarque, "ajouter", "--dit", str(y), "--date", J.isoformat())[0], 0)
        r = remarque.lister(self.d)
        self.assertEqual([x["n"] for x in r], [1, 2])
        self.assertEqual(r[0]["dit"], "Au premier « salut », il faudrait m'accueillir.\nEt m'expliquer le skill.")
        self.assertEqual((r[1]["dit"], r[1]["pendant"]), ("La page plutôt que le terminal.", "une évaluation"))
        self.assertIn("/contribute", self.cli(remarque)[1])
        self.assertEqual(self.cli(remarque, "proposee", "1")[0], 0)
        self.assertEqual([x["n"] for x in remarque.lister(self.d) if not x["proposee"]], [2])

    def test_le_matin_rappelle_une_remarque_qui_attend(self):
        self.assertEqual(remarque.ligne_du_matin(self.d), "")                       # témoin : rien n'attend, aucune ligne
        remarque.ajouter(self.d, "La page plutôt que le terminal.", J)
        self.assertIn("📮 REMARQUES   1 gardée(s)", remarque.ligne_du_matin(self.d))
        import json, subprocess
        (self.d / "fx.json").write_text(json.dumps({"agenda": {}, "gmail": {}, "erreurs": {}}), encoding="utf-8")
        e = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "SOLO_ACCUEIL")} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, str(ROOT / "socle/brief.py"), "--date", J.isoformat(), "--fixtures", "fx.json"],
                           cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout[-400:] + r.stderr[-600:])
        self.assertIn("📮 REMARQUES", r.stdout)                                      # sur l'écran du matin
        remarque.proposee(self.d, 1)
        self.assertEqual(remarque.ligne_du_matin(self.d), "")

    def test_temoins_vide_ou_inconnue_refusees_sans_rien_ecrire(self):
        f = self.base / "vide.txt"
        f.write_text("   \n", encoding="utf-8")
        self.assertEqual(self.cli(remarque, "ajouter", "--dit", str(f))[0], 2)
        self.assertFalse((self.d / remarque.FICHIER).exists())
        self.assertEqual(self.cli(remarque, "proposee", "7")[0], 2)


class EcranDuMatin(unittest.TestCase):
    DICTEE = ("Bah, actuellement, c'est, on va dire, c'est personnel pour de futurs projets professionnels. En fait, là, "
              "mon objectif, c'est mon atelier. Mais ensuite, les projets que j'ai en tête, voilà, j'attends d'être prêt.")

    def test_la_dictee_brute_tient_sur_une_ligne_avec_ses_mots(self):
        c = brief_accueil._court(self.DICTEE)
        self.assertEqual(c, "Bah, actuellement, c'est, on va dire, c'est personnel pour de futurs projets professionnels. […]")
        self.assertLessEqual(len(c), brief_accueil.COURT + 6)
        sans_point = "mot " * 60
        self.assertTrue(brief_accueil._court(sans_point).endswith("mot […]"))
        self.assertEqual(brief_accueil._court("Signer trois commerces avant mars."), "Signer trois commerces avant mars.")  # témoin


class Regles(unittest.TestCase):
    def test_installer_question_17_information_14_dans_son_cadre_5_dans_la_description(self):
        s = LIRE(".claude/commands/installer.md")
        for repere in ("**L'espace de sa priorité n° 1 s'ouvre d'office, sans question**", "`issue: appliquer`, sans `refuser` d'abord",
                       "jamais en question", "rien n'est définitif", "le fournisseur du modèle",
                       "**Posée dans le cadre de sa priorité n° 1, sa réponse gardée sans la discuter**",
                       "**Y compris ce qu'il a dit plus\n     tôt**"):
            self.assertIn(repere, s, repere)
        self.assertNotIn("en une question dans ses mots\n   (« Ton assistant peut-il relire", s)   # l'ancienne question 17

    def test_la_reco_pese_les_blocages_d_abord(self):
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            self.assertIn("**Ta 💡 Reco pèse d'abord ce qui peut bloquer**", LIRE(g), g)
            self.assertIn("Une reco ne se retourne que sur un fait nouveau", LIRE(g), g)

    def test_une_remarque_a_sa_place_et_le_moteur_ne_se_touche_pas(self):
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            for repere in ("remarque ajouter", "Tu ne modifies jamais le moteur toi-même",
                           "tu ne\n  demandes jamais où elle doit aller"):
                self.assertIn(repere, LIRE(g), (g, repere))
        self.assertIn('["remarque"]', LIRE("scripts/solo.py"))

    def test_method_des_qu_on_parle_de_construire(self):
        self.assertIn("**Même posée comme une question sur toi**", LIRE(".claude/skills/modules/SKILL.md"))
        self.assertIn("**Un produit numérique à construire**", LIRE(".claude/skills/canevas/SKILL.md"))
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            self.assertIn("es-tu capable de me coder", LIRE(g), g)

    def test_la_premiere_brique_et_le_dossier_dans_le_skill(self):
        s = LIRE(".claude/skills/modules/SKILL.md")
        for repere in ("**La première brique, dite**", "tu n'auras", "`~/NeoClast/<nom-court>`",
                       "**jamais une commande à lui faire taper**", "ton dossier NeoClast → <nom>", "`remplace`",
                       "`canevas`", "`cd ~/NeoClast/<nom-court>`", "📋 À COLLER dans le Terminal :"):
            self.assertIn(repere, s, repere)
        self.assertNotIn("(`~/Projects/<nom-court>`)", s)                         # l'ancien défaut est parti
        self.assertNotIn("Documents → <nom>", s)                                  # 06/12 (B) : plus dans les Documents
        self.assertEqual(passage.DOSSIER_PROJETS, "~/NeoClast")


class DossierProjets(unittest.TestCase):
    """Décision B du 06/12/2026 (« jamais de friction pour les utilisateurs de mac ou de PC, d'utilisateur de chat gpt
    ou de claude ») : un dossier dédié, jamais synchronisé, écrit par les deux bacs à sable, hors du rangement."""

    def setUp(self):
        import tempfile
        self.t = tempfile.TemporaryDirectory()
        self.maison = Path(self.t.name).resolve() / "maison"
        self.maison.mkdir()
        self.avant = os.environ.get("HOME")
        os.environ["HOME"] = str(self.maison)

    def tearDown(self):
        os.environ["HOME"] = self.avant
        self.t.cleanup()

    def test_cree_pour_une_instance_du_dossier_personnel_seulement(self):
        import instance
        self.assertIn("~/NeoClast sera créé", instance.dossier_projets(self.maison / "10-anne", plan=True))
        self.assertFalse((self.maison / "NeoClast").exists())                             # le plan n'écrit rien
        self.assertIn("📁 ~/NeoClast créé : le dossier de tes futurs projets", instance.dossier_projets(self.maison / "10-anne"))
        self.assertTrue((self.maison / "NeoClast").is_dir())
        self.assertEqual(instance.dossier_projets(self.maison / "10-anne"), "")           # déjà là : rien à dire
        (self.maison / "NeoClast").rmdir()
        self.assertEqual(instance.dossier_projets(Path(self.t.name) / "banc"), "")        # témoin : hors du dossier perso
        self.assertFalse((self.maison / "NeoClast").exists())

    def test_ecrit_par_les_bacs_a_sable_jamais_range_ni_verrouille(self):
        import init
        import scan
        sys.path.insert(0, str(ROOT / "scripts/hooks"))
        import verrou_fichiers
        self.assertEqual(init.zones_ecriture()[-1], "~/NeoClast")
        self.assertNotIn("~/NeoClast", init.zones_rangement())                           # témoin : pas une zone rangée
        self.assertNotIn("~/NeoClast", scan.DEFAUT["racines"])                            # ni sondé par scan
        self.assertNotIn(self.maison / "NeoClast", verrou_fichiers.zones(ROOT / "templates/config/rangement.yml"))
        import json
        gabarit = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))
        self.assertIn("~/NeoClast", gabarit["sandbox"]["filesystem"]["allowWrite"])       # une instance neuve l'a d'emblée

    def test_le_refus_propose_le_dossier_neoclast(self):
        import inspect
        self.assertIn("{DOSSIER_PROJETS}/<nom-court>", inspect.getsource(passage.preparer))
        self.assertEqual(passage.DOSSIER_PROJETS, "~/NeoClast")


if __name__ == "__main__":
    unittest.main()
