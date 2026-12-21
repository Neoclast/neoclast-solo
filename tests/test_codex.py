"""L'instance sous Codex (18/11/2026, chantier « site ↔ produits », lot 1) : `outil: codex | les-deux` à /installer.

Ce que ce banc prouve : les fichiers que Codex lit sont posés (et seulement quand on les demande), chaque pointeur mène
à un fichier qui existe dans l'instance, les gardes du socle sont déclarées dans l'ordre et exécutables, la barrière
d'envoi Gmail est dans le serveur, et une mise à jour n'ajoute qu'EN FIN (l'approbation de Codex est positionnelle).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from unittest import mock
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import codex  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

LIB = ROOT / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh"


def instance(outil: str | None, racine: Path, **plus) -> Path:
    rep = dict(test_init.REP, **plus)
    if outil is not None:
        rep["outil"] = outil
    d = racine / f"ada-{outil or 'defaut'}"
    init.appliquer(init.plan(rep, d, date(2026, 11, 18)), d)
    subprocess.run(["git", "init", "-q", str(d)], check=True)
    return d


@unittest.skipUnless(LIB.is_file() and shutil.which("jq"), "moteur assemblé avec le socle 1.3.5 et jq requis")
class InstanceCodex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        r = Path(cls.t.name).resolve()
        cles = {"GOOGLE_OAUTH_CLIENT_ID": "id-fictif", "GOOGLE_OAUTH_CLIENT_SECRET": "secret-fictif"}
        with mock.patch.dict(os.environ, cles):          # F6 (02/12) : le connecteur s'inscrit avec les clés
            cls.defaut, cls.cx, cls.deux = instance(None, r), instance("codex", r), instance("les-deux", r)

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def test_temoin_sans_reponse_rien_de_codex(self):
        d = self.defaut
        self.assertFalse((d / ".codex").exists())
        self.assertFalse((d / ".agents").exists())
        self.assertFalse((d / "AGENTS.md").exists())
        self.assertTrue((d / "CLAUDE.md").is_file())
        self.assertIn("outil: claude", (d / "config/instance.yml").read_text(encoding="utf-8"))

    def test_codex_seul(self):
        d = self.cx
        self.assertTrue((d / "AGENTS.md").is_file())
        self.assertFalse((d / "CLAUDE.md").exists())
        self.assertFalse((d / ".claude/settings.json").exists())
        self.assertFalse((d / ".mcp.json").exists())
        self.assertTrue((d / ".claude/neoclast-profil").is_file())       # la garde lit le profil `socle` sous Codex aussi
        regles = (d / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("$morning-routine", regles)
        self.assertNotIn(".claude/settings.json", regles)
        self.assertIn(".env.local", regles)                              # 25/11 : les clés Google dans .env.local,
        self.assertIn("connecteur_google.py", regles)                    # lues par le lanceur, rien à exporter
        self.assertNotIn("exporte", regles)

    def test_les_deux(self):
        d = self.deux
        for f in ("AGENTS.md", "CLAUDE.md", ".claude/settings.json", ".mcp.json", ".codex/hooks.json", ".codex/config.toml"):
            self.assertTrue((d / f).exists(), f)

    def test_chaque_pointeur_mene_a_un_fichier(self):
        d = self.cx
        skills = sorted((d / ".agents/skills").glob("*/SKILL.md"))
        self.assertGreater(len(skills), 15)
        for s in skills:
            t = s.read_text(encoding="utf-8")
            if codex.MARQUE not in t:
                continue                                                 # presse, scoring : liées telles quelles
            cible = t.split("la vérité est ", 1)[1].split(" -->", 1)[0]
            self.assertTrue((d / cible).is_file(), f"{s.parent.name} → {cible}")
            self.assertIn(codex.EQUIVALENCES, t)
        self.assertTrue((d / codex.EQUIVALENCES).is_file())             # la table de traduction existe dans l'instance
        self.assertTrue((d / ".agents/skills/problem/SKILL.md").is_file())
        self.assertTrue((d / ".agents/skills/contribute/SKILL.md").is_file())   # T7 : /contribute aussi sous Codex
        self.assertTrue((d / ".agents/skills/scoring/SKILL.md").is_file())
        agents = sorted((d / ".codex/agents").glob("*.toml"))
        self.assertGreater(len(agents), 10)
        for a in agents:
            t = a.read_text(encoding="utf-8")
            cible = t.split("la vérité est ", 1)[1].split("\n", 1)[0]
            self.assertTrue((d / cible).is_file(), f"{a.name} → {cible}")
            self.assertNotIn("model = ", t)                              # aucun modèle deviné

    def test_hooks_dans_l_ordre_et_executables(self):
        h = json.loads((self.cx / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
        stop = [g["hooks"][0]["command"] for g in h["Stop"]]
        self.assertEqual(len(stop), 3)
        self.assertTrue(stop[0].endswith("/socle_commun/_METHODOLOGY/hooks/cta-gate.sh"))
        self.assertTrue(stop[1].endswith("/socle_commun/_METHODOLOGY/hooks/contexte-gate.sh --harness=codex"))
        # 19/11 : la garde du moteur vient EN DERNIER (l'approbation de Codex est positionnelle : les deux du socle
        # gardent leur rang, donc leur empreinte approuvée).
        self.assertEqual(stop[2], 'python3 "$(git rev-parse --show-toplevel)"/scripts/hooks/ras_attente.py')
        for c in stop:
            chemin = c.replace("python3 ", "").replace('"$(git rev-parse --show-toplevel)"', str(self.cx)).split(" ")[0]
            self.assertTrue(os.access(chemin, os.X_OK), chemin)
        self.assertIn("MOTEUR INTROUVABLE", h["SessionStart"][0]["hooks"][0]["command"])
        self.assertTrue(all(g["hooks"][0].get("statusMessage") for ev in h.values() for g in ev))

    def test_cache_uv_dans_l_instance(self):
        """19/11 : sous Codex, `uv` écrit son cache dans l'instance (mesuré : hors du dossier, 8 élévations par brief)."""
        t = (self.cx / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("[shell_environment_policy]", t)
        self.assertIn(f'UV_CACHE_DIR = "{self.cx / ".uv-cache"}"', t)
        self.assertNotIn("network_access", t)                            # le réseau reste fermé : un choix à part
        self.assertIn(".uv-cache/", (self.cx / ".gitignore").read_text(encoding="utf-8").splitlines())
        import tomllib
        self.assertEqual(tomllib.loads(t)["shell_environment_policy"]["set"]["UV_CACHE_DIR"], str(self.cx / ".uv-cache"))
        self.assertEqual(tomllib.loads(t)["shell_environment_policy"]["set"]["UV_OFFLINE"], "1")   # 19/11 : sinon PyPI, refusé
        self.assertNotIn("shell_environment_policy", codex.config(False))    # témoin : sans instance connue, rien d'inventé
        racines = tomllib.loads(t)["sandbox_workspace_write"]["writable_roots"]   # 25/11 : là où le rangement déplace
        self.assertEqual(racines, [str(Path(os.path.expanduser(x)).resolve()) for x in
                                   ("~/Desktop", "~/Downloads", "~/Documents", "~/À vérifier avant suppression",
                                    "~/NeoClast")])                               # 06/12 (B) : le dossier des projets
        self.assertNotIn(str(Path.home()), racines)                               # témoin : jamais tout le dossier personnel
        self.assertNotIn("sandbox_workspace_write", codex.config(False))

    def test_une_instance_codex_d_avant_recoit_le_dossier_des_projets(self):
        """06/12/2026 (B) : la config Codex d'une instance d'avant (marquée « à nous », sans `~/NeoClast`) est reposée
        par la mise à jour, jamais gardée telle quelle : `passage` y écrira sous Codex aussi."""
        import tomllib
        f = self.cx / ".codex/config.toml"
        neuf = f.read_text(encoding="utf-8")
        projets = str(Path(os.path.expanduser("~/NeoClast")).resolve())
        try:
            f.write_text(neuf.replace(", " + json.dumps(projets), ""), encoding="utf-8")    # la config d'avant le 06/12
            self.assertNotIn(projets, tomllib.loads(f.read_text(encoding="utf-8"))["sandbox_workspace_write"]["writable_roots"])
            ops, gardes = init.plan_maj_reglages(self.cx)
            repose = [o for o in ops if o[1] == ".codex/config.toml"]
            self.assertEqual([o[0] for o in repose], ["remplacer"])
            self.assertNotIn(".codex/config.toml", gardes)
            self.assertIn(projets, tomllib.loads(repose[0][2])["sandbox_workspace_write"]["writable_roots"])
        finally:
            f.write_text(neuf, encoding="utf-8")

    def test_reseau_limite_aux_api_google(self):
        """19/11 : avec le courrier, le bac à sable joint les seules API Google (mesuré sous Codex 0.163 et 0.169)."""
        import tomllib
        d = tomllib.loads(codex.config(True, self.cx))
        self.assertEqual(d["default_permissions"], "google")             # clé de tête : sous une table, Codex l'ignore
        self.assertTrue(d["features"]["network_proxy"])
        r = d["permissions"]["google"]["network"]
        self.assertEqual(r["mode"], "full")                              # `limited` refuse le POST du jeton OAuth
        self.assertEqual(set(r["domains"]), {"gmail.googleapis.com", "www.googleapis.com", "oauth2.googleapis.com"})
        self.assertTrue(all(v == "allow" for v in r["domains"].values()))
        self.assertNotIn("network_access", codex.config(True, self.cx))  # jamais le réseau ouvert à tout
        sans = tomllib.loads(codex.config(False, self.cx))               # témoin : sans courrier, aucun réseau
        self.assertNotIn("default_permissions", sans)
        self.assertNotIn("permissions", sans)
        for f in Path(codex.__file__).parent.parent.glob("s*/*.py"):     # httplib2 ignore le proxy sans pysocks
            tete = f.read_text(encoding="utf-8")[:600]
            if "google-api-python-client" in tete:
                self.assertIn("pysocks", tete, f.name)

    def test_controle_de_demarrage(self):
        c = json.loads((self.cx / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        ok = subprocess.run(["bash", "-c", c], cwd=self.cx, capture_output=True, text=True)
        self.assertEqual(ok.stdout, "")
        with tempfile.TemporaryDirectory() as vide:                      # témoin : hors d'une instance, il le dit
            subprocess.run(["git", "init", "-q", vide], check=True)
            ko = subprocess.run(["bash", "-c", c], cwd=vide, capture_output=True, text=True)
            self.assertIn("MOTEUR INTROUVABLE", ko.stdout)

    def test_garde_sherpa_sous_codex(self):
        c = json.loads((self.cx / ".codex/hooks.json").read_text(encoding="utf-8"))["hooks"]["Stop"][0]["hooks"][0]["command"]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NEOCLAST_", "CLAUDE_"))}
        env["CLAUDE_CONFIG_DIR"] = str(Path(self.t.name) / "cfg")

        def fin(message):
            entree = json.dumps({"last_assistant_message": message, "cwd": str(self.cx), "session_id": "banc-codex",
                                 "turn_id": "t1", "model": "gpt-banc", "hook_event_name": "Stop", "stop_hook_active": False})
            return subprocess.run(["bash", "-c", c], input=entree, cwd=self.cx, capture_output=True, text=True, env=env)
        r = fin("Voilà, c'est fait.")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)           # fin sans 🥾 : refusée
        self.assertIn("socle/SHERPA-FORMAT.md", r.stderr)                # profil socle trouvé sans CLAUDE_PROJECT_DIR
        self.assertLessEqual(len(r.stderr.split("{")[0].strip().splitlines()), 6)   # 19/11 : refus court, il s'affiche
        self.assertNotIn("fondateur", r.stderr)                          # (sinon : les règles de la méthode)
        r = fin("C'est fait.\n\n🥾 RAS — rien n'attend personne.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)           # témoin : la fin conforme passe

    def test_barriere_d_envoi_dans_le_serveur(self):
        t = (self.cx / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn('"--permissions", "gmail:drafts"', t)
        self.assertIn('"--disabled-tools", "send_gmail_message"', t)
        self.assertNotIn("env_vars", t)                                  # 25/11 : plus rien à exporter dans le terminal
        self.assertIn('command = "python3"', t)
        self.assertIn(str(self.cx.resolve() / "scripts/connecteur_google.py"), t)   # le lanceur lit .env.local
        self.assertIn('"uvx", "--quiet", "workspace-mcp@', t)
        self.assertNotIn("SECRET =", t)
        self.assertIn('sandbox_mode = "workspace-write"', t)

    def test_sans_courrier_pas_de_serveur(self):
        with tempfile.TemporaryDirectory() as r:
            d = instance("codex", Path(r).resolve(), modules=["famille"], comptes={}, priorites=["projets"])
            self.assertNotIn("mcp_servers", (d / ".codex/config.toml").read_text(encoding="utf-8"))

    def test_outil_inconnu_refuse_sans_rien_ecrire(self):
        with tempfile.TemporaryDirectory() as r:
            d = Path(r) / "x"
            with self.assertRaises(init.Refus):
                init.plan(dict(test_init.REP, outil="gemini"), d)
            self.assertFalse(d.exists())


@unittest.skipUnless(LIB.is_file() and shutil.which("jq"), "moteur assemblé avec le socle 1.3.5 et jq requis")
class MajCodex(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = instance("codex", Path(self.t.name).resolve(), modules=["email"], priorites=["projets"])

    def tearDown(self):
        self.t.cleanup()

    def test_idempotent(self):
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertEqual([o for o in ops if o[1].startswith((".codex", ".agents"))], [])

    def test_hook_manquant_ajoute_en_fin(self):
        f = self.d / ".codex/hooks.json"
        h = json.loads(f.read_text(encoding="utf-8"))
        cta = h["hooks"]["Stop"].pop(0)                                  # une instance d'avant : cta-gate absent
        f.write_text(json.dumps(h), encoding="utf-8")
        avant = [g["hooks"][0]["command"] for g in h["hooks"]["Stop"]]
        ops, _ = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        apres = [g["hooks"][0]["command"] for g in json.loads(f.read_text(encoding="utf-8"))["hooks"]["Stop"]]
        self.assertEqual(apres[:len(avant)], avant)                      # rien de réordonné : les approbations tiennent
        self.assertEqual(apres[-1], cta["hooks"][0]["command"])

    def test_temoin_fichier_pas_a_nous_garde(self):
        f = self.d / ".codex/config.toml"
        f.write_text("# le mien\n", encoding="utf-8")
        ops, gardes = init.plan_maj_reglages(self.d)
        self.assertIn(".codex/config.toml", gardes)
        self.assertNotIn(".codex/config.toml", [o[1] for o in ops])

    def test_doctor_lit_les_gardes_de_codex(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import doctor
        etat, texte = doctor.diagnostic_instance(self.d)[0]
        self.assertEqual(etat, "✅", texte)
        f = self.d / ".codex/hooks.json"                                 # témoin : la garde débranchée se voit
        h = json.loads(f.read_text(encoding="utf-8"))
        h["hooks"]["Stop"] = h["hooks"]["Stop"][1:]
        f.write_text(json.dumps(h), encoding="utf-8")
        etat, texte = doctor.diagnostic_instance(self.d)[0]
        self.assertEqual(etat, "❌")
        self.assertIn(".codex/hooks.json", texte)

    def test_ajouter_un_module_pose_ses_pointeurs(self):
        ops, ajoutes, _ = init.plan_ajout(self.d, ["veille"])              # 21/12 : l'ancien nom du module se lit encore
        self.assertIn("digest", ajoutes)
        self.assertIn(".agents/skills/digest/SKILL.md", [o[1] for o in ops])
        self.assertIn(".codex/agents/kiosque.toml", [o[1] for o in ops])


class MoteurCodex(unittest.TestCase):
    @unittest.skipUnless(LIB.is_file(), "moteur assemblé avec le socle 1.3.5 requis")
    def test_installer_existe_sous_codex_et_suit_sa_commande(self):
        attendu = subprocess.run(["bash", str(LIB), "skill", str(ROOT / ".claude/commands/installer.md"), codex.MARQUE,
                                  ".claude/commands/installer.md", codex.EQUIVALENCES], capture_output=True, text=True).stdout
        self.assertEqual((ROOT / ".agents/skills/installer/SKILL.md").read_text(encoding="utf-8"), attendu,
                         "regénérer : bash socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh skill … > .agents/skills/installer/SKILL.md")

    def test_agents_md_du_moteur(self):
        t = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("$installer", t)
        self.assertTrue((ROOT / codex.EQUIVALENCES).is_file())


if __name__ == "__main__":
    unittest.main()


class VerrouConnecteurNatif(unittest.TestCase):
    """19/11 : sous Codex, le connecteur Gmail/Agenda NATIF (`mcp__codex_apps__…`) servait sans aucune garde (22 appels
    dans une session d'instance, archivage compris). Le verrou du courrier le couvre, branché en PreToolUse."""

    def juger(self, outil, args=None):
        with tempfile.TemporaryDirectory() as t:                     # aucune config : le natif ne nomme pas de compte
            out = subprocess.run([sys.executable, str(ROOT / "scripts/hooks/verrou_gmail.py")],
                                 input=json.dumps({"tool_name": outil, "tool_input": args or {}}), cwd=t,
                                 capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}).stdout
        return "deny" if '"deny"' in out else "allow"

    def test_refuse_envoi_suppression_et_ecriture_d_agenda(self):
        for outil in ("gmail_send_email", "gmail_reply_to_email", "gmail_forward_email", "gmail_trash_emails",
                      "gmail_delete_draft", "google_calendar_create_event", "google_calendar_update_event",
                      "google_calendar_delete_event", "google_calendar_respond_event",
                      "google_calendar_set_event_label_silently"):
            self.assertEqual(self.juger("mcp__codex_apps__" + outil), "deny", outil)
        self.assertEqual(self.juger("mcp__codex_apps__gmail_batch_modify_email", {"add_labels": ["TRASH"]}), "deny")
        self.assertEqual(self.juger("mcp__codex_apps__gmail_apply_labels_to_emails", {"add_label_names": ["spam"]}), "deny")

    def test_l_etoile_native_est_refusee_la_tienne_passe(self):
        # C-022 (02/12) : une session a posé l'étoile Gmail au lieu de l'étiquette `a_traiter`, sur deux fils
        self.assertEqual(self.juger("mcp__codex_apps__gmail_batch_modify_email", {"add_labels": ["STARRED"]}), "deny")
        self.assertEqual(self.juger("mcp__codex_apps__gmail_apply_labels_to_emails", {"add_label_names": ["starred"]}), "deny")
        self.assertEqual(self.juger("mcp__codex_apps__gmail_batch_modify_email", {"add_labels": ["Label_42"]}), "allow")
        with tempfile.TemporaryDirectory() as t:                     # le serveur de Claude : la boîte est nommée
            (Path(t) / "config").mkdir()
            (Path(t) / "config/comptes.yml").write_text("comptes:\n  pro:\n    adresse: lou@exemple.fr\n", encoding="utf-8")
            def ws(ids):
                return subprocess.run([sys.executable, str(ROOT / "scripts/hooks/verrou_gmail.py")], capture_output=True,
                                      text=True, env={"CLAUDE_PROJECT_DIR": t, "PATH": "/usr/bin:/bin"},
                                      input=json.dumps({"tool_name": "mcp__workspace-mcp__modify_gmail_message_labels",
                                                        "tool_input": {"user_google_email": "lou@exemple.fr",
                                                                       "add_label_ids": ids}})).stdout
            refus = ws(["STARRED"])
            self.assertIn('"deny"', refus)
            self.assertIn("a_traiter", refus)                          # le refus dit quoi poser à la place
            self.assertNotIn('"deny"', ws(["Label_42"]))                # témoin : l'étiquette de solo passe

    def test_temoin_lecture_libelles_et_brouillons_passent(self):
        for outil, args in (("gmail_search_emails", {}), ("gmail_read_email_thread", {}), ("gmail_list_labels", {}),
                            ("gmail_create_draft", {}), ("gmail_archive_emails", {}),
                            ("gmail_batch_modify_email", {"add_labels": ["Label_1"], "remove_labels": ["INBOX"]}),
                            ("google_calendar_search_events", {}), ("google_calendar_list_calendars", {}),
                            ("google_calendar_read_event", {}), ("google_calendar_batch_read_event", {})):
            self.assertEqual(self.juger("mcp__codex_apps__" + outil, args), "allow", outil)

    @requis
    def test_branche_seulement_avec_le_courrier(self):
        import re as re_
        avec = json.loads(codex.hooks(ROOT, True))["hooks"]
        groupe = avec["PreToolUse"][0]
        self.assertIn("verrou_gmail.py", groupe["hooks"][0]["command"])
        m = re_.compile(groupe["matcher"])
        self.assertTrue(m.search("mcp__codex_apps__gmail_send_email"))
        self.assertTrue(m.search("mcp__codex_apps__google_calendar_create_event"))
        self.assertTrue(m.search("mcp__workspace-mcp__send_gmail_message"))
        self.assertFalse(m.search("Bash"))                                # témoin : le reste n'est pas ralenti
        self.assertFalse(m.search("mcp__codex_apps__google_drive_read_file"))
        sans_courrier = json.loads(codex.hooks(ROOT, False))["hooks"]
        self.assertFalse([g for g in sans_courrier["PreToolUse"] if "verrou_gmail.py" in g["hooks"][0]["command"]])
        for hooks in (avec, sans_courrier):                               # 25/11 : les fichiers protégés, pour toute instance
            fichiers = next(g for g in hooks["PreToolUse"] if g["matcher"] == codex.MATCHER_FICHIERS)
            self.assertIn("verrou_fichiers.py", fichiers["hooks"][0]["command"])
            ecriture = hooks["PreToolUse"][-1]                            # S42 (01/12) : apply_patch, ajouté EN FIN
            self.assertTrue(re_.search(ecriture["matcher"], "apply_patch"))
            self.assertFalse(re_.search(ecriture["matcher"], "Bash"))
            self.assertTrue(ecriture["hooks"][0]["command"].endswith("verrou_fichiers.py --ecriture"))
            self.assertTrue(re_.search(fichiers["matcher"], "Bash"))
            self.assertFalse(re_.search(fichiers["matcher"], "mcp__codex_apps__gmail_search_emails"))
        sans = {k: v for k, v in avec.items() if k != "PreToolUse"}       # les autres hooks ne bougent pas
        self.assertEqual(sans, {k: v for k, v in sans_courrier.items() if k != "PreToolUse"})

    def test_apps_sans_outil_destructif(self):
        import tomllib
        self.assertFalse(tomllib.loads(codex.config(True))["apps"]["_default"]["destructive_enabled"])
        self.assertNotIn("apps", tomllib.loads(codex.config(False)))
