"""La zone personnelle et son registre `config/perso.yml` (25/11/2026) : ce qui est à l'utilisateur est déclaré, survit
aux mises à jour du moteur, et ne masque jamais une commande, un skill ou un agent du moteur."""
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
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import perso  # noqa: E402
import test_init  # noqa: E402

JOUR = date(2026, 11, 25)


class Registre(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()

    def tearDown(self):
        self._t.cleanup()

    def skill(self, nom="recettes-boutique"):
        (self.d / f".claude/skills/{nom}").mkdir(parents=True)
        (self.d / f".claude/skills/{nom}/SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        return f".claude/skills/{nom}"

    def test_inscrire_un_skill(self):
        e = perso.inscrire(self.d, self.skill() + "/", "fiches recette de ma boutique", "propre à mon métier", JOUR)
        self.assertEqual(e, {"chemin": ".claude/skills/recettes-boutique", "type": "skill",
                             "quoi": "fiches recette de ma boutique", "pourquoi": "propre à mon métier", "depuis": "2026-11-25"})
        self.assertEqual(perso.chemins(self.d), {".claude/skills/recettes-boutique"})
        self.assertTrue((self.d / "config/perso.yml").read_text(encoding="utf-8").startswith("# Ce qui est à"))

    def test_reinscrire_met_a_jour_sans_doublon_et_garde_la_date(self):
        c = self.skill()
        perso.inscrire(self.d, c, "a", "b", JOUR)
        perso.inscrire(self.d, c, "a2", "b2", date(2027, 1, 1))
        self.assertEqual(len(perso.lire(self.d)), 1)
        self.assertEqual(perso.lire(self.d)[0]["quoi"], "a2")
        self.assertEqual(perso.lire(self.d)[0]["depuis"], "2026-11-25")

    def brouillon(self, rel="brouillons/mes-notes", skill=True):
        d = self.d / rel
        if skill:
            d.mkdir(parents=True)
            (d / "SKILL.md").write_text("---\nname: mes-notes\ndescription: d\n---\nx\n", encoding="utf-8")
            (d / "greffe.yml").write_text("canevas: atelier\n", encoding="utf-8")
        else:
            d.parent.mkdir(parents=True, exist_ok=True)
            d.write_text("---\ndescription: d\n---\nx\n", encoding="utf-8")
        return rel

    def test_poser_depuis_un_brouillon_puis_commiter(self):
        # C-063 E (v0.1.7, décision du fondateur) : une seule ligne `!` copie, inscrit et commite
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.d)], check=True)
        subprocess.run(["git", "-C", str(self.d), "commit", "-q", "--allow-empty", "-m", "0",
                        "-c", "user.name=t", "-c", "user.email=t@t"], capture_output=True)
        for k, v in (("user.name", "t"), ("user.email", "t@t")):
            subprocess.run(["git", "-C", str(self.d), "config", k, v], check=True)
        (self.d / "autre.md").write_text("pas à moi\n", encoding="utf-8")                # témoin : déjà indexé, il
        subprocess.run(["git", "-C", str(self.d), "add", "autre.md"], check=True)       # n'entre pas au commit
        src = self.brouillon()
        cible = perso.poser_depuis(self.d, ".claude/skills/mes-notes", src)
        self.assertEqual(sorted(x.name for x in cible.iterdir()), ["SKILL.md", "greffe.yml"])
        self.assertTrue((self.d / src / "SKILL.md").is_file())                          # le brouillon reste
        e = perso.inscrire(self.d, ".claude/skills/mes-notes", "q", "p", JOUR)
        import suivi
        self.assertEqual(suivi.commiter(self.d, e), "✅ commité (chemins nommés)")
        suivis = subprocess.run(["git", "-C", str(self.d), "show", "--name-only", "--format=", "HEAD"],
                                capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(suivis), [".claude/skills/mes-notes/SKILL.md", ".claude/skills/mes-notes/greffe.yml",
                                          "config/perso.yml"])
        self.assertIn("déjà commité", suivi.commiter(self.d, e))

    def test_poser_depuis_un_dossier_ferme_refuse_en_clair(self):
        # séance 10 (20/12) : le bac à sable refusait la copie, et l'utilisateur voyait une trace Python
        src = self.brouillon()
        ferme = self.d / ".claude/skills"
        ferme.mkdir(parents=True)
        ferme.chmod(0o555)
        try:
            with self.assertRaisesRegex(perso.Refus, "écriture refusée ici.*« ! »"):
                perso.poser_depuis(self.d, ".claude/skills/mes-notes", src)
        finally:
            ferme.chmod(0o755)
        self.assertFalse((ferme / "mes-notes").exists())
        self.assertTrue(perso.poser_depuis(self.d, ".claude/skills/mes-notes", src).is_dir())   # témoin : ouvert, il pose

    def test_poser_depuis_refuse_sans_rien_ecrire(self):
        src = self.brouillon()
        self.brouillon("famille/brouillon-x")
        lien = self.d / "brouillons/lien"
        lien.symlink_to(self.d / src)
        cmd = self.brouillon("brouillons/ma-routine.md", skill=False)
        (self.d / ".claude/skills/deja").mkdir(parents=True)
        cas = {"hors de .claude": ("famille/brouillon-x", ".claude/skills/a"), "brouillon absent": ("brouillons/lien", ".claude/skills/b"),
               "un skill se pose depuis un dossier": (cmd, ".claude/skills/c"), "existe déjà": (src, ".claude/skills/deja"),
               "hors de .claude/, ": ("../ailleurs", ".claude/skills/e"),
               "une commande ou un agent depuis un fichier": (src, ".claude/commands/f.md")}
        for attendu, (depuis, chemin) in cas.items():
            with self.subTest(attendu), self.assertRaisesRegex(perso.Refus, attendu):
                perso.poser_depuis(self.d, chemin, depuis)
        self.assertEqual(sorted(x.name for x in (self.d / ".claude/skills").iterdir()), ["deja"])
        self.assertTrue(perso.poser_depuis(self.d, ".claude/commands/ma-routine.md", cmd).is_file())   # témoin : une commande

    def test_une_inscription_refusee_retire_la_copie(self):
        from unittest import mock
        import contextlib
        import io
        import instance
        src = self.brouillon()
        pris = next(p.name for p in (perso.MOTEUR / ".claude/skills").iterdir() if (p / "SKILL.md").is_file())
        with mock.patch.object(instance, "racine", return_value=self.d), contextlib.redirect_stderr(io.StringIO()) as err:
            code = perso.main(["inscrire", f".claude/skills/{pris}", "--depuis", src, "--quoi", "q", "--pourquoi", "p"])
        self.assertEqual(code, 1)
        self.assertIn("déjà pris par le moteur", err.getvalue())
        self.assertFalse((self.d / f".claude/skills/{pris}").exists())
        self.assertTrue((self.d / src / "SKILL.md").is_file())

    def test_commande_et_agent(self):
        for c in (".claude/commands/ma-routine.md", ".claude/agents/mon-relecteur.md"):
            (self.d / c).parent.mkdir(parents=True, exist_ok=True)
            (self.d / c).write_text("x\n", encoding="utf-8")
            perso.inscrire(self.d, c, "q", "p", JOUR)
        self.assertEqual([e["type"] for e in perso.lire(self.d)], ["commande", "agent"])

    def test_retirer_garde_le_fichier(self):
        c = self.skill()
        perso.inscrire(self.d, c, "q", "p", JOUR)
        self.assertTrue(perso.retirer(self.d, c))
        self.assertEqual(perso.lire(self.d), [])
        self.assertTrue((self.d / c / "SKILL.md").is_file())
        self.assertFalse(perso.retirer(self.d, c))

    # Les refus : rien n'est écrit
    def refuse(self, chemin, motif, quoi="q", pourquoi="p"):
        with self.assertRaisesRegex(perso.Refus, motif):
            perso.inscrire(self.d, chemin, quoi, pourquoi, JOUR)
        self.assertFalse((self.d / "config/perso.yml").exists())

    def test_temoin_nom_pris_par_le_moteur_refuse(self):
        self.refuse(self.skill("modules"), "déjà pris par le moteur")          # un skill du moteur
        (self.d / ".claude/commands").mkdir(parents=True)
        (self.d / ".claude/commands/morning-routine.md").write_text("x", encoding="utf-8")
        self.refuse(".claude/commands/morning-routine.md", "déjà pris par le moteur")     # une commande du moteur
        self.refuse(self.skill("problem"), "déjà pris par le moteur")           # la commande du socle, nom d'un skill

    def test_temoin_lien_vers_le_moteur_refuse(self):
        (self.d / ".claude/skills").mkdir(parents=True)
        os.symlink(ROOT / ".claude/skills/scoring", self.d / ".claude/skills/mon-scoring")
        self.refuse(".claude/skills/mon-scoring", "est un lien")

    def test_temoin_hors_zone_refuse(self):
        for c in ("config/instance.yml", "scripts/x.py", ".claude/settings.json", "../ailleurs/SKILL.md",
                  ".claude/skills/Majuscule", ".claude/commands/a/b.md"):
            self.refuse(c, "zone personnelle")

    def test_absent_ou_incomplet_refuse(self):
        self.refuse(".claude/commands/fantome.md", "absent de l'instance")
        (self.d / ".claude/skills/sans-skill-md").mkdir(parents=True)
        self.refuse(".claude/skills/sans-skill-md", "SKILL.md absent")
        self.refuse(self.skill(), "--quoi", quoi=" ")

    def test_registre_illisible_refuse(self):
        (self.d / "config").mkdir()
        (self.d / "config/perso.yml").write_text("perso: [chemin: : :\n", encoding="utf-8")
        with self.assertRaisesRegex(perso.Refus, "illisible"):
            perso.lire(self.d)


class SurvitALaMiseAJour(unittest.TestCase):
    """Sur une vraie instance : un skill personnel inscrit sort intact (octet pour octet) d'un ajout de module."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self._t.cleanup()

    def test_skill_personnel_intact_apres_ajouter(self):
        s = self.d / ".claude/skills/mes-recettes"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: mes-recettes\n---\nà moi\n", encoding="utf-8")
        avant = (s / "SKILL.md").read_bytes()
        perso.inscrire(self.d, ".claude/skills/mes-recettes", "q", "p", JOUR)
        ops, _, _ = init.plan_ajout(self.d, ["jobs", "outils"])   # deux modules qui posent des skills du moteur
        self.assertFalse([o for o in ops if str(o[1]).startswith(".claude/skills/mes-recettes")])
        init.appliquer_ajout(ops, self.d)
        self.assertEqual((s / "SKILL.md").read_bytes(), avant)
        self.assertFalse((s / "SKILL.md").is_symlink())
        self.assertEqual(perso.chemins(self.d), {".claude/skills/mes-recettes"})

    def test_cli_de_l_instance(self):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        (self.d / ".claude/commands/ma-routine.md").write_text("x\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso", "inscrire", ".claude/commands/ma-routine.md",
                            "--quoi", "ma routine", "--pourquoi", "propre à moi"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertIn("✅ .claude/commands/ma-routine.md (commande", r.stdout)
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso", "inscrire", ".claude/commands/morning-routine.md",
                            "--quoi", "q", "--pourquoi", "p"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 1)                                    # TÉMOIN : un nom du moteur, refusé

    def test_le_gabarit_dit_ou_ranger_le_sien(self):
        t = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("perso inscrire", t)
        self.assertIn("python3 scripts/ada.py perso inscrire", t)


class ScanALaMiseAJour(unittest.TestCase):
    """T6 (25/11/2026) : la mise à jour compare le perso aux commandes, skills et déclencheurs du moteur et signale ce
    qui y ressemble — sans rien remplacer, muette s'il n'y a rien, et sans redire ce qui a été tranché."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self._t.cleanup()

    def skill(self, nom, quoi):
        s = self.d / f".claude/skills/{nom}"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text(f"---\nname: {nom}\ndescription: {quoi}\n---\nà moi\n", encoding="utf-8")
        perso.inscrire(self.d, f".claude/skills/{nom}", quoi, "propre à moi", JOUR)
        return s / "SKILL.md"

    def test_temoin_une_entree_proche_d_un_module_est_signalee(self):
        f = self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")
        avant = f.read_bytes()
        r = init.rapport_perso(self.d)
        self.assertIn(".claude/skills/relances-clients ressemble à /follow-up (module messages", r)
        self.assertIn("python3 scripts/ada.py perso garder .claude/skills/relances-clients skill:follow-up", r)
        self.assertIn("proposer le tien : /contribute", r)
        self.assertEqual(f.read_bytes(), avant)                              # rien n'est remplacé
        self.assertEqual(perso.chemins(self.d), {".claude/skills/relances-clients"})

    def test_un_module_pas_encore_active_dit_comment_l_activer(self):
        self.skill("communiques", "écrire un communiqué de presse pour les journalistes")   # 19/12 : le courrier est natif
        r = init.rapport_perso(self.d)
        self.assertIn("pas encore activé", r)
        self.assertIn("init . --ajouter media --plan", r)

    def test_temoin_negatif_une_entree_sans_rapport_est_muette(self):
        self.skill("recettes-boutique", "fiches recette de ma boutique de pâtisserie")
        self.skill("photos-produits", "retoucher les photos de mes produits")
        self.assertEqual(init.rapport_perso(self.d), "")
        self.assertEqual(perso.rapport(self.d, []), "")

    def test_temoin_negatif_un_seul_mot_commun_sans_rapport_n_est_plus_liste(self):
        """Friction de la V1 (10/12/2026) : un déclencheur d'un seul mot (« contenu », « bureau ») rapprochait deux
        commandes sans rapport. Entrées fictives."""
        self.skill("suivi-cave", "le contenu de ma cave à vin")
        self.skill("bureau-plantes", "arroser les plantes du bureau")
        self.assertEqual(init.rapport_perso(self.d), "")

    def test_temoin_positif_les_vrais_rapprochements_restent(self):
        self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")        # tout le nom du moteur
        self.skill("tri-gmail", "trier ma boîte de réception chaque matin")                # une expression
        self.skill("posts-atelier", "mes posts linkedin de l'atelier")                       # deux mots appuyés
        r = init.rapport_perso(self.d)
        self.assertIn(".claude/skills/relances-clients ressemble à /follow-up", r)
        self.assertIn(".claude/skills/tri-gmail ressemble à /inbox", r)
        self.assertIn(".claude/skills/posts-atelier ressemble à /editorial", r)

    def test_temoin_negatif_un_mot_du_nom_ne_suffit_plus(self):
        """« même nom » veut tout le nom du moteur dans celui de l'entrée : un mot partagé au hasard ne rapproche plus."""
        noms = {x["nom"] for x in perso.catalogue()}
        self.assertIn("clean-computer", noms)
        self.skill("computer-atelier", "la liste des machines de mon atelier de couture")
        self.assertNotIn("clean-computer", init.rapport_perso(self.d))

    def test_un_declencheur_qui_est_le_nom_de_la_commande_suffit_seul(self):
        """V1 (10/12/2026, mesuré sur une instance réelle) : le filtre « deux preuves » avait fait perdre un vrai
        rapprochement — un déclencheur d'un seul mot qui est le nom même de la commande. Entrée fictive."""
        self.skill("cap-trimestre", "mon objectif du trimestre")
        self.assertIn(".claude/skills/cap-trimestre ressemble à /okr", init.rapport_perso(self.d))   # 21/12 : par son ancien nom

    def test_temoin_negatif_des_mots_courants_ne_rapprochent_pas(self):
        """V1 (10/12/2026) : quatre mots courants du moteur (« abord », « fais », « manque », « passe ») suffisaient à
        rapprocher deux savoir-faire sans rapport. Seul un mot rare dans le moteur compte. Entrée fictive."""
        self.skill("carnet-jardin", "d'abord je fais ce qui manque au potager, puis je passe aux semis")
        self.assertNotIn("carnet-jardin", init.rapport_perso(self.d))

    def test_temoin_negatif_registre_vide_muet(self):
        self.assertEqual(init.rapport_perso(self.d), "")

    def test_temoin_negatif_une_entree_tranchee_ne_revient_pas(self):
        self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")
        self.assertTrue(perso.garder(self.d, ".claude/skills/relances-clients", "commande:relance"))
        self.assertTrue(perso.garder(self.d, ".claude/skills/relances-clients", "commande:relance"))   # idempotent
        self.assertEqual(perso.lire(self.d)[0]["garde"], ["commande:relance"])
        self.assertNotIn("/follow-up", init.rapport_perso(self.d))
        perso.inscrire(self.d, ".claude/skills/relances-clients", "relancer mes clients", "p", JOUR)
        self.assertEqual(perso.lire(self.d)[0]["garde"], ["commande:relance"])   # réinscrire garde le tranché

    def test_une_source_d_un_skill_n_est_plus_redite_comme_doublon(self):
        """solo v0.1.9 lot 2, critère 6 : la route « c'est une source de mon skill » est offerte, et notée elle tait le
        rapprochement. Un autre fichier reste dit (témoin). Entrées fictives."""
        self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")
        self.skill("suivi-relances", "relancer les devis et répondre aux mails de la boîte de réception")
        r = init.rapport_perso(self.d)
        self.assertIn("perso source .claude/skills/relances-clients <skill>", r)
        self.assertTrue(perso.source(self.d, ".claude/skills/relances-clients", "prospection"))
        r = init.rapport_perso(self.d)
        self.assertNotIn("relances-clients", r)
        self.assertIn("suivi-relances", r)
        self.assertFalse(perso.source(self.d, ".claude/skills/absent", "prospection"))

    def test_garder_par_fichier_tait_toutes_ses_ressemblances(self):
        """Friction de la V1 (10/12/2026) : gardé face à /follow-up, le même fichier était redit face à /inbox. Sans clé,
        le « garder » vaut pour tout le fichier ; un autre fichier n'est pas couvert. Entrées fictives."""
        self.skill("suivi-relances", "relancer les devis et répondre aux mails de la boîte de réception")
        self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")
        r = init.rapport_perso(self.d)
        self.assertIn(".claude/skills/suivi-relances ressemble à /follow-up", r)
        self.assertIn("et à /inbox", r)                                      # deux ressemblances pour ce fichier
        self.assertIn("python3 scripts/ada.py perso garder .claude/skills/suivi-relances` (face à tout le moteur", r)
        # la forme ciblée, seule : l'autre ressemblance revient (le cas vu sur l'instance)
        perso.garder(self.d, ".claude/skills/suivi-relances", "commande:relance")
        self.assertIn("suivi-relances ressemble à /inbox", init.rapport_perso(self.d))
        # par fichier : plus rien pour lui
        self.assertTrue(perso.garder(self.d, ".claude/skills/suivi-relances"))
        e = next(x for x in perso.lire(self.d) if x["chemin"] == ".claude/skills/suivi-relances")
        self.assertEqual(e["garde"], ["commande:relance", "tout"])          # l'ancien tranché reste
        r = init.rapport_perso(self.d)
        self.assertNotIn("suivi-relances", r)
        # TÉMOIN NÉGATIF : un autre fichier n'est pas couvert
        self.assertIn(".claude/skills/relances-clients ressemble à /follow-up", r)
        perso.inscrire(self.d, ".claude/skills/suivi-relances", "relancer les devis", "p", JOUR)
        self.assertNotIn("suivi-relances", init.rapport_perso(self.d))      # réinscrire garde le « tout »

    def test_cli_garder_sans_cle(self):
        self.skill("suivi-relances", "relancer les devis et répondre aux mails de la boîte de réception")
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso", "garder", ".claude/skills/suivi-relances"],
                           cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("face à tout le moteur", r.stdout)
        self.assertEqual(perso.lire(self.d)[0]["garde"], ["tout"])
        self.assertEqual(init.rapport_perso(self.d), "")

    def test_garder_refuse_une_cle_mal_formee_ou_une_entree_absente(self):
        self.skill("relances-clients", "relancer mes clients")
        with self.assertRaises(perso.Refus):
            perso.garder(self.d, ".claude/skills/relances-clients", "relance")
        self.assertFalse(perso.garder(self.d, ".claude/skills/inconnu", "commande:relance"))

    def test_une_commande_remplacee_n_est_jamais_proposee(self):
        self.assertFalse([x for x in perso.catalogue() if x["nom"] in ("postuler", "routine")])

    def test_registre_illisible_ne_bloque_pas_la_mise_a_jour(self):
        (self.d / "config/perso.yml").write_text("perso: [\n", encoding="utf-8")
        self.assertIn("le scan du perso n'a pas joué", init.rapport_perso(self.d))

    def test_cli_garder(self):
        self.skill("relances-clients", "relancer mes clients")
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso", "garder", ".claude/skills/relances-clients",
                            "commande:relance"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(perso.lire(self.d)[0]["garde"], ["commande:relance"])

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file(),
                         "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_maj_reglages_affiche_le_rapport(self):
        import contextlib
        import io
        self.skill("relances-clients", "relancer mes clients qui n'ont pas répondu")
        for extra in (["--plan"], []):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(init.main([str(self.d), "--maj-reglages", *extra]), 0)
            self.assertIn("ressemble à /follow-up", out.getvalue())


class GrandirLePerso(unittest.TestCase):
    """T7 (25/11/2026) : /contribute relié dans les instances, son CONTRIBUTE.md posé ; un skill personnel se crée par
    le skill creator natif et s'inscrit au registre — il reste PERSONNEL : rien ne part sans demande ni accord."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self._t.cleanup()

    def test_instance_neuve_a_contribute_et_son_contribute_md(self):
        lien = self.d / ".claude/commands/contribute.md"
        self.assertTrue(lien.is_symlink())
        self.assertEqual(lien.resolve(), (ROOT / ".claude/commands/contribute.md").resolve())
        c = (self.d / "CONTRIBUTE.md").read_text(encoding="utf-8")
        for section in ("## Savoir local", "## Contribution utile", "## Toujours privé", "## Déjà connu", "## Exemple"):
            self.assertIn(section, c)                                       # les sections que /contribute lit
        self.assertIn("python3 scripts/ada.py perso inscrire", c)          # le savoir local va au registre
        self.assertIn("rien\nne part, jamais automatiquement", c)
        self.assertNotIn("{cli}", c)

    def test_le_moteur_porte_le_lien_vers_le_socle(self):
        lien = ROOT / ".claude/commands/contribute.md"
        self.assertTrue(lien.is_symlink())
        self.assertEqual(os.readlink(lien), "../../socle_commun/_METHODOLOGY/commands/contribute.md")

    def test_contribute_est_un_nom_reserve(self):
        s = self.d / ".claude/skills/contribute"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: contribute\n---\n", encoding="utf-8")
        with self.assertRaises(perso.Refus):
            perso.inscrire(self.d, ".claude/skills/contribute", "q", "p", JOUR)

    def test_temoin_negatif_rien_n_est_ecrit_dans_un_dossier_lie_au_moteur(self):
        moteur = Path(self._t.name).resolve() / "moteur-skills"
        moteur.mkdir()
        sk = self.d / ".claude/skills"
        for x in sk.iterdir():
            x.unlink() if x.is_symlink() else None
        sk.rmdir()
        sk.symlink_to(moteur)                                              # une instance ancienne : dossier entier lié
        (moteur / "mon-skill").mkdir()
        (moteur / "mon-skill/SKILL.md").write_text("---\nname: mon-skill\n---\n", encoding="utf-8")
        with self.assertRaises(perso.Refus) as r:
            perso.inscrire(self.d, ".claude/skills/mon-skill", "q", "p", JOUR)
        self.assertIn("irait dans le moteur", str(r.exception))
        self.assertEqual(perso.lire(self.d), [])

    def test_le_skill_modules_mene_au_skill_creator_natif_puis_au_registre(self):
        s = (ROOT / ".claude/skills/modules/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("skill creator natif", s)
        self.assertIn("`skill-creator`", s)
        self.assertIn("`$skill-creator`", s)
        self.assertIn("perso inscrire .claude/skills/<nom>", s)
        self.assertIn("**personnel** : rien ne part", s)
        self.assertIn("seulement sur son oui", s)

    def test_les_gabarits_disent_que_le_perso_reste_personnel(self):
        for f, cmd in (("CLAUDE.md", "`/contribute`"), ("AGENTS.md", "`$contribute`")):
            t = (ROOT / "templates" / f).read_text(encoding="utf-8")
            self.assertIn("C'est **personnel** : rien ne part", t)
            self.assertIn(cmd + " seulement sur son oui", t)

    def test_temoin_le_registre_n_envoie_rien(self):
        """Inscrire, garder, retirer, le scan : aucun accès réseau ni appel d'une commande d'envoi dans perso.py."""
        src = (ROOT / "socle/perso.py").read_text(encoding="utf-8")
        for interdit in ("import subprocess", "urllib", "import requests", "http.client", "socket", '"gh"', "gh issue"):
            self.assertNotIn(interdit, src)

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file(),
                         "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_la_mise_a_jour_pose_contribute_et_garde_le_contribute_md_de_l_instance(self):
        (self.d / ".claude/commands/contribute.md").unlink()
        (self.d / "CONTRIBUTE.md").unlink()
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertIn(".claude/commands/contribute.md", [o[1] for o in ops])
        self.assertIn("CONTRIBUTE.md", [o[1] for o in ops])
        init.appliquer_ajout(ops, self.d)
        self.assertIn("# Commande : /contribute", (self.d / ".claude/commands/contribute.md").read_text(encoding="utf-8"))
        (self.d / "CONTRIBUTE.md").write_text("le mien\n", encoding="utf-8")
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertNotIn("CONTRIBUTE.md", [o[1] for o in ops])             # TÉMOIN : celui de l'instance reste
        self.assertEqual((self.d / "CONTRIBUTE.md").read_text(encoding="utf-8"), "le mien\n")


class Detacher(unittest.TestCase):
    """Friction de la V1 (10/12/2026) : garder pour soi une commande du moteur demandait de faire du lien un vrai fichier —
    refusé par le verrou des fichiers (« est dans le moteur ») — puis de l'inscrire. `perso detacher` le fait en un
    geste, joué par le moteur. Instance et textes fictifs."""
    HOOK = ROOT / "scripts/hooks/verrou_fichiers.py"
    QP = ["--quoi", "mes relances du jeudi", "--pourquoi", "je la garde telle quelle"]

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)
        self.lien = self.d / ".claude/commands/okr.md"
        self.du_moteur = ROOT / ".claude/commands/okr.md"
        self.assertTrue(self.lien.is_symlink())

    def tearDown(self):
        self._t.cleanup()

    def env(self):
        return {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}

    def hook(self, commande=None, ecrire=None):
        """Le verrou tel que le harnais l'appelle : Bash, ou l'outil d'écriture (`--ecriture`)."""
        if ecrire:
            entree, mode = {"tool_name": "Write", "tool_input": {"file_path": ecrire, "content": "x"}}, ["--ecriture"]
        else:
            entree, mode = {"tool_name": "Bash", "tool_input": {"command": commande}}, []
        return subprocess.run([sys.executable, str(self.HOOK), *mode], input=json.dumps({**entree, "cwd": str(self.d)}),
                              capture_output=True, text=True, cwd=self.d,
                              env={"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin"})

    def test_le_lien_devient_un_vrai_fichier_inscrit_et_le_moteur_reste_intact(self):
        avant = self.du_moteur.read_bytes()
        e = perso.detacher(self.d, "okr", "mes relances du jeudi", "je la garde telle quelle", JOUR)
        self.assertEqual(e, {"chemin": ".claude/commands/okr.md", "type": "commande", "quoi": "mes relances du jeudi",
                             "pourquoi": "je la garde telle quelle", "depuis": "2026-11-25"})
        self.assertFalse(self.lien.is_symlink())
        self.assertTrue(self.lien.is_file())
        self.assertEqual(self.lien.read_bytes(), avant)                       # le même texte, devenu le sien
        self.assertEqual(self.du_moteur.read_bytes(), avant)                  # rien n'est passé par le lien
        self.assertFalse(self.du_moteur.is_symlink())
        self.assertEqual(perso.chemins(self.d), {".claude/commands/okr.md"})
        self.assertFalse([p for p in self.lien.parent.iterdir() if p.name.startswith(".okr")])   # pas de reste
        # personne ne le reprend : ni doctor (pas une dérive), ni la mise à jour (aucun geste sur ce chemin)
        import importlib.util
        spec = importlib.util.spec_from_file_location("doctor_detacher", ROOT / "scripts/doctor.py")
        doctor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(doctor)
        self.assertFalse([l for _, l in doctor.diagnostic_alignement(self.d) if "okr" in l])
        # le moteur retire ensuite la commande : rien ne pend, le fichier reste à lui
        import liens
        vide = Path(self._t.name) / "moteur-sans-relance"
        (vide / ".claude/commands").mkdir(parents=True)
        self.assertEqual(liens.morts(self.d, vide), [])
        self.assertTrue(self.lien.is_file())

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file(),
                         "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_la_mise_a_jour_ne_le_relie_pas(self):
        perso.detacher(self.d, "okr", "q", "p", JOUR)
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertFalse([o for o in ops if o[1] == ".claude/commands/okr.md"])

    def test_un_nom_ou_un_chemin(self):
        perso.detacher(self.d, ".claude/commands/okr.md", "q", "p", JOUR)
        self.assertEqual(perso.chemins(self.d), {".claude/commands/okr.md"})

    def refuse(self, commande, motif, quoi="q", pourquoi="p"):
        with self.assertRaisesRegex(perso.Refus, motif):
            perso.detacher(self.d, commande, quoi, pourquoi, JOUR)
        self.assertFalse((self.d / "config/perso.yml").exists())              # rien n'est écrit
        self.assertTrue(self.lien.is_symlink())

    def test_temoins_negatifs_ce_qui_n_est_pas_un_lien_vers_le_moteur_est_refuse(self):
        (self.d / ".claude/commands/ma-routine.md").write_text("à moi\n", encoding="utf-8")
        self.refuse("ma-routine", "déjà un vrai fichier")                    # un vrai fichier de l'instance
        self.refuse("fantome", "absent de l'instance")
        ailleurs = Path(self._t.name) / "ailleurs.md"
        ailleurs.write_text("x\n", encoding="utf-8")
        os.symlink(ailleurs, self.d / ".claude/commands/autre.md")
        self.refuse("autre", "pas vers le moteur")                           # un lien, mais hors du moteur
        os.symlink(ROOT / ".claude/commands/disparue.md", self.d / ".claude/commands/disparue.md")
        self.refuse("disparue", "pointe dans le vide")                       # le moteur ne porte plus ce texte
        self.refuse(".claude/skills/follow-up", "seule une commande")   # 21/12 : un skill natif ne se détache pas
        self.refuse("okr", "--quoi", quoi=" ")
        self.refuse("../okr", "zone personnelle")

    def test_cli_puis_verrou_temoin_negatif(self):
        # TÉMOIN NÉGATIF : le geste de la recette, joué par la session, reste refusé — et le refus dit la voie
        recette = ("cp -L .claude/commands/okr.md .claude/commands/okr.md.nouveau && "
                   "mv -f .claude/commands/okr.md.nouveau .claude/commands/okr.md")
        r = self.hook(recette)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("est dans le moteur", r.stderr)
        self.assertIn("python3 scripts/ada.py perso detacher okr", r.stderr)
        self.assertEqual(self.hook(ecrire=str(self.lien)).returncode, 2)     # l'outil d'écriture aussi
        # le geste du moteur passe le verrou, et la session le joue elle-même
        cmd = ["python3", "scripts/ada.py", "perso", "detacher", "okr", *self.QP]
        self.assertEqual(self.hook(" ".join(f'"{m}"' if " " in m else m for m in cmd)).returncode, 0)
        r = subprocess.run([sys.executable, *cmd[1:]], cwd=self.d, capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("détaché du moteur", r.stdout)
        self.assertIn("→ suivi", r.stdout)
        self.assertFalse(self.lien.is_symlink())
        # sa copie s'écrit désormais comme tout fichier à lui…
        self.assertEqual(self.hook(ecrire=str(self.lien)).returncode, 0)
        # … TÉMOIN NÉGATIF : une autre commande du moteur, hors de ce geste, reste refusée
        autre = self.d / ".claude/commands/opportunity.md"
        self.assertTrue(autre.is_symlink())
        self.assertEqual(self.hook(ecrire=str(autre)).returncode, 2)
        # 21/12 : un skill natif (dossier lié au moteur) reste gardé de la même façon
        self.assertEqual(self.hook(ecrire=str(self.d / ".claude/skills/sent/SKILL.md")).returncode, 2)
        r = self.hook("cp -L .claude/commands/opportunity.md .claude/commands/opportunity.md.nouveau && "
                      "mv -f .claude/commands/opportunity.md.nouveau .claude/commands/opportunity.md")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("est dans le moteur", r.stderr)
        # et le CLI refuse un nom qui n'est pas un lien vers le moteur, avec un message clair
        r = subprocess.run([sys.executable, "scripts/ada.py", "perso", "detacher", "okr", *self.QP], cwd=self.d,
                           capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 1)
        self.assertIn("déjà un vrai fichier", r.stderr)


if __name__ == "__main__":
    unittest.main()


LIB = ROOT / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh"


@unittest.skipUnless(LIB.is_file(), "moteur assemblé avec le socle commun requis (pointeurs Codex)")
class MiroirCodex(unittest.TestCase):
    """Le perso a son miroir Codex : posé à l'inscription et par la mise à jour, retiré avec l'entrée, jamais par-dessus
    un fichier de l'utilisateur."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "outil": "codex", "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"},
               "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self._t.cleanup()

    def ecrire(self, chemin, texte):
        p = self.d / chemin
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte, encoding="utf-8")

    def test_skill_commande_agent_ont_leur_miroir(self):
        self.ecrire(".claude/skills/mes-recettes/SKILL.md", "---\nname: mes-recettes\ndescription: d\n---\nx\n")
        self.ecrire(".claude/commands/ma-routine.md", "---\ndescription: ma routine du jeudi\n---\nfais ceci\n")
        self.ecrire(".claude/agents/mon-relecteur.md", "---\nname: mon-relecteur\ndescription: relit\n---\nrelis\n")
        for c in (".claude/skills/mes-recettes", ".claude/commands/ma-routine.md", ".claude/agents/mon-relecteur.md"):
            self.assertEqual(perso.miroir_poser(self.d, perso.inscrire(self.d, c, "q", "p", JOUR)), [])
        lien = self.d / ".agents/skills/mes-recettes"
        self.assertTrue(lien.is_symlink())
        self.assertEqual(lien.resolve(), (self.d / ".claude/skills/mes-recettes").resolve())
        self.assertFalse(os.path.isabs(os.readlink(lien)))                   # relatif : l'instance peut déménager
        cmd = (self.d / ".agents/skills/ma-routine/SKILL.md").read_text(encoding="utf-8")
        self.assertIn(".claude/commands/ma-routine.md", cmd)
        self.assertIn("GÉNÉRÉ par solo init", cmd)
        self.assertIn("GÉNÉRÉ par solo init", (self.d / ".codex/agents/mon-relecteur.toml").read_text(encoding="utf-8"))
        # le retrait n'enlève que le nôtre
        for e in perso.lire(self.d):
            perso.miroir_retirer(self.d, e)
        self.assertFalse(os.path.lexists(lien))
        self.assertFalse((self.d / ".agents/skills/ma-routine").exists())
        self.assertFalse((self.d / ".codex/agents/mon-relecteur.toml").exists())
        self.assertTrue((self.d / ".claude/skills/mes-recettes/SKILL.md").is_file())   # la source reste

    def test_le_lien_cree_est_dit(self):
        # C-068 B8 (17/12) : le lien Codex se créait en silence, l'utilisateur le découvrait au commit.
        self.ecrire(".claude/skills/mes-notes/SKILL.md", "---\nname: mes-notes\ndescription: d\n---\nx\n")
        poses: list = []
        perso.miroir_poser(self.d, perso.inscrire(self.d, ".claude/skills/mes-notes", "q", "p", JOUR), poses=poses)
        self.assertEqual(poses, [".agents/skills/mes-notes"])
        poses.clear()
        perso.miroir_poser(self.d, perso.lire(self.d)[-1], poses=poses)
        self.assertEqual(poses, [])                                          # témoin : déjà là, rien de dit
        self.assertIn('print(f"🔗 lien Codex créé : {p_} (rien à faire à la main)")',
                      (ROOT / "socle/perso.py").read_text(encoding="utf-8"))

    def test_un_raccourci_refuse_par_le_bac_a_sable_se_dit_et_se_repare_en_un_geste(self):
        # 22/12 (répétition sous Codex) : `.agents/` protégé, le lien n'était pas posé, et la session disait « vérifié ».
        import contextlib
        import io
        from unittest import mock
        self.ecrire(".claude/skills/traduire/SKILL.md", "---\nname: traduire\ndescription: d\n---\nx\n")
        e = perso.inscrire(self.d, ".claude/skills/traduire", "q", "p", JOUR)
        refuses: list = []
        with mock.patch.object(perso.os, "symlink", side_effect=PermissionError("Operation not permitted")):
            self.assertEqual(perso.miroir_poser(self.d, e, refuses=refuses), [])
            self.assertEqual(refuses, [".agents/skills/traduire"])
            with self.assertRaises(PermissionError):                      # témoin : sans liste, l'erreur n'est pas avalée
                perso.miroir_poser(self.d, e)
            sortie = io.StringIO()
            with contextlib.redirect_stdout(sortie), mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
                self.assertEqual(perso.dire_miroir(self.d, e), 1)
        self.assertIn("PAS ENCORE VISIBLE SOUS CODEX", sortie.getvalue())
        self.assertIn("perso miroir", sortie.getvalue())
        self.assertNotIn("lien Codex créé", sortie.getvalue())
        self.assertFalse(os.path.lexists(self.d / ".agents/skills/traduire"))
        sortie = io.StringIO()                                            # le geste unique, hors du bac à sable
        with contextlib.redirect_stdout(sortie), mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            self.assertEqual(perso.main(["miroir"]), 0)
        self.assertTrue((self.d / ".agents/skills/traduire").is_symlink())
        self.assertIn("visible sous Codex", sortie.getvalue())

    def test_temoin_fichier_de_l_utilisateur_jamais_ecrase(self):
        self.ecrire(".claude/commands/ma-routine.md", "---\ndescription: d\n---\nx\n")
        self.ecrire(".agents/skills/ma-routine/SKILL.md", "écrit à la main\n")
        e = perso.inscrire(self.d, ".claude/commands/ma-routine.md", "q", "p", JOUR)
        self.assertEqual(perso.miroir_poser(self.d, e), [".agents/skills/ma-routine/SKILL.md"])
        self.assertEqual((self.d / ".agents/skills/ma-routine/SKILL.md").read_text(encoding="utf-8"), "écrit à la main\n")
        perso.miroir_retirer(self.d, e)
        self.assertTrue((self.d / ".agents/skills/ma-routine/SKILL.md").is_file())     # pas à nous : jamais retiré

    def test_la_mise_a_jour_pose_le_miroir_manquant(self):
        self.ecrire(".claude/skills/mes-recettes/SKILL.md", "---\nname: mes-recettes\n---\nx\n")
        perso.inscrire(self.d, ".claude/skills/mes-recettes", "q", "p", JOUR)       # inscrit sans miroir (cas d'avant T4)
        inst = {"outil": "codex", "modules": "pipeline"}
        ops = init._maj_codex(self.d, inst, [])
        self.assertIn(".agents/skills/mes-recettes", [o[1] for o in ops if o[0] == "lien"])

    def test_temoin_sans_codex_aucun_miroir(self):
        t = tempfile.TemporaryDirectory()
        d = Path(t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"},
                                  "priorites": ["projets"]}, d, date(2026, 11, 8)), d)
        (d / ".claude/skills/mes-recettes").mkdir(parents=True)
        (d / ".claude/skills/mes-recettes/SKILL.md").write_text("x\n", encoding="utf-8")
        perso.miroir_poser(d, perso.inscrire(d, ".claude/skills/mes-recettes", "q", "p", JOUR))
        self.assertFalse(os.path.lexists(d / ".agents/skills/mes-recettes"))
        t.cleanup()

    def test_une_commande_detachee_garde_un_pointeur_codex_stable(self):
        """`perso detacher` sous Codex : la skill-pointeur du moteur devient celle du perso, et la mise à jour ne la
        rebascule pas (les deux visent le même chemin) ; un moteur qui retire ensuite la commande ne l'emporte pas."""
        import codex
        ptr = self.d / ".agents/skills/okr/SKILL.md"
        self.assertTrue(ptr.is_file())                                       # posée par le moteur
        e = perso.detacher(self.d, "okr", "q", "p", JOUR)
        self.assertEqual(perso.miroir_poser(self.d, e), [])
        attendu = codex.ops_perso(ROOT, self.d, [e])[0]
        self.assertEqual(attendu[1], ".agents/skills/okr/SKILL.md")
        self.assertEqual(ptr.read_text(encoding="utf-8"), attendu[2])
        # sa copie s'écarte du moteur (il en réécrit la description) : la mise à jour suit SA copie, sans va-et-vient
        f = self.d / ".claude/commands/okr.md"
        f.write_text(f.read_text(encoding="utf-8").replace("description: \"", "description: \"À MOI — ", 1), encoding="utf-8")
        inst = {"outil": "codex", "modules": "pipeline"}
        for _ in range(3):
            init.appliquer_ajout(init._maj_codex(self.d, inst, []), self.d)
            self.assertIn("À MOI — ", ptr.read_text(encoding="utf-8"))
        self.assertFalse([o for o in init._maj_codex(self.d, inst, []) if o[1] == ".agents/skills/okr/SKILL.md"])
        vide = Path(self._t.name) / "moteur-sans-relance"
        (vide / ".claude/commands").mkdir(parents=True)
        self.assertNotIn(".agents/skills/okr/SKILL.md", codex.orphelins(vide, self.d, (), perso.lire(self.d)))
