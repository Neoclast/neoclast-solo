"""Les liens d'un assistant vers son moteur se réalignent seuls au démarrage (07/12/2026, demande du fondateur).

Le cas réel : le moteur renomme une commande ; le lien de l'assistant vers l'ancien nom pointe dans le vide, la porte du
matin est cassée et rien ne le dit (ni le démarrage, ni `doctor`). Désormais le démarrage retire le lien mort, pose le
lien d'aujourd'hui et le dit en une ligne ; ce qui demande un jugement (règles, réglages) est seulement signalé, et
`/update-assistant` le traite. Témoins : un fichier de l'utilisateur, un lien mort vers ailleurs que le moteur et un
réglage manquant ne sont jamais touchés ; une erreur rend le démarrage muet."""
import os
import subprocess
import sys
import time
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "scripts"))
import init  # noqa: E402
import liens  # noqa: E402

REP = {"assistant": "Iris", "protagoniste": {"prenom": "Nina"}, "cli": "iris", "raison": "M'aider à lancer mon atelier.",
       "modules": [], "priorites": ["projets"]}
COMMANDES = ".claude/commands"


class Liens(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "iris"
        init.appliquer(init.plan(REP, self.d, date(2026, 12, 7)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def renommer_dans_le_moteur(self, actuelle="weekly-routine", ancienne="bilan-semaine"):
        """L'instance d'avant : son lien porte l'ancien nom, que le moteur n'a plus ; le nom d'aujourd'hui lui manque."""
        (self.d / COMMANDES / f"{actuelle}.md").unlink()
        os.symlink(os.path.relpath(ROOT / COMMANDES / f"{ancienne}.md", self.d / COMMANDES), self.d / COMMANDES / f"{ancienne}.md")
        self.assertFalse((self.d / COMMANDES / f"{ancienne}.md").exists())            # il pointe dans le vide

    def demarrer(self, **env) -> str:
        e = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "SOLO_ACCUEIL")}
        r = subprocess.run([sys.executable, str(ROOT / "socle/premier_contact.py")], cwd=self.d, capture_output=True, text=True,
                           env=e | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name, "SOLO_FABRIQUE_MIN": "0", **env})
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return r.stdout

    def test_un_lien_deja_juste_vers_le_moteur_n_est_pas_dit_autre_contenu(self):
        """C-080 C : un module qui arrive par la mise à jour retrouve son agent déjà lié au moteur : rien à dire."""
        a = self.d / ".claude/agents/vitra.md"
        a.parent.mkdir(parents=True, exist_ok=True)
        if not os.path.lexists(a):
            os.symlink(ROOT / ".claude/agents/vitra.md", a)
        _, _, gardes = init.plan_ajout(self.d, ["catalogue"], prerequis=False)
        self.assertNotIn(".claude/agents/vitra.md", gardes)
        a.unlink()
        a.write_text("mon agent à moi\n", encoding="utf-8")                             # témoin : un vrai autre contenu
        self.assertIn(".claude/agents/vitra.md", init.plan_ajout(self.d, ["catalogue"], prerequis=False)[2])

    @requis
    def test_une_instance_neuve_est_alignee_et_le_demarrage_n_en_dit_rien(self):
        self.assertEqual(liens.morts(self.d), [])
        self.assertEqual(liens.realigner(self.d), ([], [], 0))
        self.assertEqual(liens.demarrage(self.d), "")
        self.assertNotIn("🔄", self.demarrer(SOLO_ACCUEIL="non"))

    @requis
    def test_une_commande_renommee_se_realigne_seule_et_se_dit_en_une_ligne(self):
        self.renommer_dans_le_moteur()
        self.assertEqual(liens.morts(self.d), [f"{COMMANDES}/bilan-semaine.md"])
        sortie = self.demarrer(SOLO_ACCUEIL="non")                                     # l'accueil coupé, l'alignement reste
        self.assertIn("🔄 MOTEUR MIS À JOUR", sortie)
        self.assertIn("retiré du moteur : /bilan-semaine", sortie)
        self.assertIn("nouveau : /weekly-routine", sortie)
        self.assertNotIn("MISE À JOUR EN ATTENTE", sortie)
        self.assertFalse(os.path.lexists(self.d / COMMANDES / "bilan-semaine.md"))
        self.assertTrue((self.d / COMMANDES / "weekly-routine.md").exists())
        self.assertNotIn("🔄", self.demarrer(SOLO_ACCUEIL="non"))                       # une fois : le démarrage suivant se tait

    @requis
    def test_une_commande_nouvelle_du_moteur_arrive_sans_geste(self):
        (self.d / COMMANDES / "update-assistant.md").unlink()                          # l'instance d'avant ne l'avait pas
        self.assertEqual(liens.realigner(self.d), ([], [f"{COMMANDES}/update-assistant.md"], 0))
        self.assertTrue((self.d / COMMANDES / "update-assistant.md").exists())

    @requis
    def test_sous_les_deux_outils_le_pointeur_codex_d_une_commande_neuve_arrive_aussi(self):
        d = Path(self.t.name).resolve() / "duo"
        init.appliquer(init.plan({**REP, "cli": "duo", "outil": "les-deux"}, d, date(2026, 12, 7)), d)
        (d / COMMANDES / "update-assistant.md").unlink()
        pointeur = d / ".agents/skills/update-assistant/SKILL.md"
        pointeur.unlink()
        retires, poses, reste = liens.realigner(d)
        self.assertEqual((retires, reste), ([], 0))
        self.assertIn(f"{COMMANDES}/update-assistant.md", poses)
        self.assertIn(".agents/skills/update-assistant/SKILL.md", poses)
        self.assertTrue(pointeur.is_file())
        self.assertIn("$update-assistant (Codex)", liens.message(retires, poses, reste))
        pointeur.write_text("le mien\n", encoding="utf-8")                              # témoin : un fichier à lui reste
        self.assertEqual(liens.realigner(d)[:2], ([], []))
        self.assertEqual(pointeur.read_text(encoding="utf-8"), "le mien\n")

    @requis
    def test_temoins_rien_de_l_utilisateur_n_est_touche(self):
        a_moi = self.d / COMMANDES / "a-moi.md"
        a_moi.write_text("ma commande\n", encoding="utf-8")
        ailleurs = self.d / COMMANDES / "vers-ailleurs.md"
        os.symlink("/nulle/part/x.md", ailleurs)                                       # lien mort, mais pas vers le moteur
        (self.d / COMMANDES / "weekly-routine.md").unlink()
        (self.d / COMMANDES / "weekly-routine.md").write_text("la mienne, sous le même nom\n", encoding="utf-8")
        self.assertEqual(liens.morts(self.d), [])
        self.assertEqual(liens.realigner(self.d)[:2], ([], []))
        self.assertEqual(a_moi.read_text(encoding="utf-8"), "ma commande\n")
        self.assertTrue(ailleurs.is_symlink())
        self.assertEqual((self.d / COMMANDES / "weekly-routine.md").read_text(encoding="utf-8"), "la mienne, sous le même nom\n")

    @requis
    def test_ce_qui_demande_un_jugement_est_signale_jamais_pose(self):
        (self.d / ".claude/neoclast-profil").unlink()                                  # un réglage du socle manque
        self.renommer_dans_le_moteur()
        sortie = self.demarrer(SOLO_ACCUEIL="non")
        self.assertIn("🔄 MOTEUR MIS À JOUR", sortie)
        self.assertIn("🔄 MISE À JOUR EN ATTENTE — 1 réglage(s)", sortie)
        self.assertIn("`/update-assistant`", sortie)
        self.assertFalse((self.d / ".claude/neoclast-profil").exists())                # signalé, pas posé
        self.assertIn("MISE À JOUR EN ATTENTE", self.demarrer(SOLO_ACCUEIL="non"))     # redit tant que ce n'est pas fait

    @requis
    def test_pendant_que_la_fabrique_travaille_la_mise_a_jour_attend(self):
        # C-068 B2 (17/12) : /update-assistant proposé pendant que l'autre session « moulinait pour Solo »
        if liens.fabrique_en_cours(ROOT, 10 ** 9) is None:
            self.skipTest("moteur publié : pas de trace d'assemblage à côté de lui")
        (self.d / ".claude/neoclast-profil").unlink()
        sortie = self.demarrer(SOLO_ACCUEIL="non", SOLO_FABRIQUE_MIN="100000")     # la trace de l'assemblage est récente
        self.assertIn("⏳ LA FABRIQUE TRAVAILLE SUR LE MOTEUR", sortie)
        self.assertNotIn("MISE À JOUR EN ATTENTE", sortie)
        self.assertIn("MISE À JOUR EN ATTENTE", self.demarrer(SOLO_ACCUEIL="non"))   # témoin : fenêtre close, elle revient

    def test_la_trace_de_la_fabrique(self):
        with tempfile.TemporaryDirectory() as t:
            m = Path(t) / "solo"
            self.assertIsNone(liens.fabrique_en_cours(m, 120))                       # un moteur publié : aucune trace
            (Path(t) / ".fabrique-solo").write_text(str(int(time.time()) - 600), encoding="utf-8")
            self.assertEqual(liens.fabrique_en_cours(m, 120), 10)
            self.assertIsNone(liens.fabrique_en_cours(m, 5))                         # trop ancienne : la mise à jour passe

    def test_temoin_une_erreur_rend_le_demarrage_muet(self):
        self.renommer_dans_le_moteur()
        with mock.patch.object(liens, "realigner", side_effect=RuntimeError("cassé")):
            self.assertEqual(liens.demarrage(self.d), "")
        (self.d / "config/instance.yml").unlink()                                      # plus une instance : le plan refuse
        self.assertEqual(liens.demarrage(self.d), "")

    @requis
    def test_l_apercu_n_ecrit_rien(self):
        self.renommer_dans_le_moteur()
        retires, poses, reste = liens.realigner(self.d, ecrire=False)
        self.assertEqual((retires, reste), ([f"{COMMANDES}/bilan-semaine.md"], 0))
        self.assertTrue(os.path.lexists(self.d / COMMANDES / "bilan-semaine.md"))
        self.assertFalse(os.path.lexists(self.d / COMMANDES / "weekly-routine.md"))

    @requis
    def test_une_session_ouverte_par_un_clear_realigne_aussi(self):
        """09/12 : quatre sessions de suite ouvertes par /clear ; le crochet « startup » ne jouait pas, trois commandes
        neuves du moteur n'étaient jamais posées. `check`, qui ouvre chaque session, réaligne ; un crochet le fait aussi."""
        import json
        import re
        (self.d / COMMANDES / "update-assistant.md").unlink()
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        r = subprocess.run([sys.executable, str(self.d / "scripts/iris.py"), "check"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertIn("🔄 MOTEUR MIS À JOUR", r.stdout)
        self.assertIn("nouveau : /update-assistant", r.stdout)
        self.assertIn("OK · révision", r.stdout)                                       # check reste check
        self.assertTrue((self.d / COMMANDES / "update-assistant.md").exists())
        r = subprocess.run([sys.executable, str(self.d / "scripts/iris.py"), "check"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertNotIn("🔄", r.stdout)                                               # témoin : aligné, check se tait
        debut = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))["hooks"]["SessionStart"]
        apres = [x for x in debut if x.get("matcher") and all(re.fullmatch(x["matcher"], s) for s in ("clear", "resume", "compact"))]
        self.assertEqual(len(apres), 1)
        self.assertIn("alignement demarrage", apres[0]["hooks"][0]["command"])
        accueil = next(x for x in debut if "premier-contact" in x["hooks"][0]["command"])
        self.assertEqual(accueil["matcher"], "startup")                                # témoin : l'accueil ne se rejoue pas

    @requis
    def test_alignement_demarrage_realigne_sans_l_accueil(self):
        (self.d / COMMANDES / "update-assistant.md").unlink()
        e = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "SOLO_ACCUEIL")}
        r = subprocess.run([sys.executable, str(ROOT / "socle/liens.py"), "demarrage"], cwd=self.d, capture_output=True, text=True,
                           env=e | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name})
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertIn("nouveau : /update-assistant", r.stdout)
        self.assertNotIn("PREMIER CONTACT", r.stdout)                                  # une instance neuve : l'accueil reste au démarrage
        self.assertTrue((self.d / COMMANDES / "update-assistant.md").exists())

    @requis
    def test_une_instance_d_avant_recoit_le_crochet_par_la_mise_a_jour(self):
        import json
        f = self.d / ".claude/settings.json"
        s = json.loads(f.read_text(encoding="utf-8"))
        s["hooks"]["SessionStart"] = [x for x in s["hooks"]["SessionStart"] if "alignement demarrage" not in x["hooks"][0]["command"]]
        f.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertEqual(liens.realigner(self.d)[2], 1)                                # signalé : « MISE À JOUR EN ATTENTE »
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertIn("alignement demarrage", next(op[2] for op in ops if op[1] == ".claude/settings.json"))

    @requis
    def test_doctor_voit_un_lien_dans_le_vide(self):
        import doctor
        self.assertFalse([x for x in doctor.diagnostic_alignement(self.d, ROOT) if "dans le vide" in x[1]])
        self.renommer_dans_le_moteur()
        lignes = [x[1] for x in doctor.diagnostic_alignement(self.d, ROOT) if "dans le vide" in x[1]]
        self.assertEqual(len(lignes), 1, lignes)
        self.assertIn("bilan-semaine.md", lignes[0])

    def test_la_commande_update_assistant_porte_la_procedure(self):
        t = (ROOT / COMMANDES / "update-assistant.md").read_text(encoding="utf-8")
        for repere in ("init . --maj-reglages --plan", "déjà couverte à sa façon", "**nouvelle**", "**en conflit**",
                       "Montrer avant de poser", "config/regles-posees.yml", "rien n'est renommé sans son oui",
                       "jamais tranché à sa place", "scripts/<cli>.py doctor", "Une nouvelle session"):
            self.assertIn(repere, t, repere)
        self.assertIn("update-assistant", init.charger_modules()["modules"]["core"]["commandes"])


if __name__ == "__main__":
    unittest.main()
