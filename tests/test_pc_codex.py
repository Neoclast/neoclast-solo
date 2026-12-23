"""Premier essai réel sur PC (22/12/2026 : Windows 11, Ubuntu sous WSL 2, Codex) — ce que solo doit lire de sa machine.

- `formation_ouvrir.py` : une page s'ouvre là où il y a un écran (sous WSL, par Windows) ; sans écran, rien n'est lancé et on le dit.
- `preparer.sh --verifier` : un seul bilan en quatre lignes ; un outil absent s'y lit dès ce bilan, avec son effet,
  et « machine prête » ne se dit plus.
- `doctor` : ce qui dépend de l'application est à part, et une garde n'est jamais dite active sur la seule présence
  de ses fichiers ; un savoir-faire que Codex ne voit pas est une croix, avec un seul geste.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "scripts"))
import doctor  # noqa: E402
import formation_ouvrir as ouvrir  # noqa: E402

PREPARER = ROOT / "scripts/preparer.sh"


class OuSuisJe(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.noyau = self.t / "version"

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def test_les_cinq_environnements(self):
        self.noyau.write_text("Linux version 5.15.167.4-microsoft-standard-WSL2\n")
        self.assertEqual(ouvrir.environnement({}, self.noyau, "linux"), "wsl")
        self.noyau.write_text("Linux version 6.8.0-generic (buildd@lcy02)\n")
        self.assertEqual(ouvrir.environnement({"WSL_DISTRO_NAME": "Ubuntu"}, self.noyau, "linux"), "wsl")
        self.assertEqual(ouvrir.environnement({"DISPLAY": ":0"}, self.noyau, "linux"), "linux")
        self.assertEqual(ouvrir.environnement({}, self.noyau, "linux"), "sans-ecran")       # témoin : ni WSL ni écran
        self.assertEqual(ouvrir.environnement({}, self.t / "absent", "linux"), "sans-ecran")
        self.assertEqual(ouvrir.environnement({}, self.noyau, "darwin"), "mac")
        self.assertEqual(ouvrir.environnement({}, self.noyau, "win32"), "autre")

    def test_sans_ecran_rien_n_est_lance_et_on_le_dit(self):
        with mock.patch.object(ouvrir, "environnement", return_value="sans-ecran"), \
                mock.patch.object(ouvrir.webbrowser, "open") as nav:
            ouvert, phrase = ouvrir.montrer("file:///tmp/page.html")
        self.assertFalse(ouvert)
        nav.assert_not_called()                              # jamais un navigateur en mode texte qui bloquerait
        self.assertIn("rien ne s'est ouvert", phrase)

    def test_sous_wsl_c_est_windows_qui_ouvre_avec_son_adresse(self):
        appels = []
        with mock.patch.object(ouvrir, "environnement", return_value="wsl"), \
                mock.patch.object(ouvrir, "chemin_windows", return_value=r"\\wsl.localhost\Ubuntu\home\lou\page.html"), \
                mock.patch.object(ouvrir, "_par_windows", side_effect=lambda c: appels.append(c) or True), \
                mock.patch.object(ouvrir.webbrowser, "open") as nav:
            ouvert, phrase = ouvrir.montrer("file:///home/lou/page.html")
            self.assertTrue(ouvert)
            self.assertEqual(appels, [r"\\wsl.localhost\Ubuntu\home\lou\page.html"])
            self.assertIn("oui ou non suffit", phrase)       # jamais une capture d'écran demandée
            self.assertIn("wsl.localhost", phrase)           # il n'a pas à traduire l'adresse lui-même
            ouvert, _ = ouvrir.montrer("http://127.0.0.1:8123/")   # une adresse http part telle quelle
            self.assertEqual(appels[-1], "http://127.0.0.1:8123/")
        nav.assert_not_called()

    def test_sous_wsl_un_echec_donne_un_seul_geste(self):
        with mock.patch.object(ouvrir, "environnement", return_value="wsl"), \
                mock.patch.object(ouvrir, "chemin_windows", return_value=r"\\wsl.localhost\Ubuntu\home\lou\p.html"), \
                mock.patch.object(ouvrir, "_par_windows", return_value=False):
            ouvert, phrase = ouvrir.montrer("file:///home/lou/p.html")
        self.assertFalse(ouvert)
        self.assertIn("Un seul geste", phrase)
        self.assertIn("wsl.localhost", phrase)

    def test_sur_mac_le_navigateur_du_systeme_comme_avant(self):
        with mock.patch.object(ouvrir, "environnement", return_value="mac"), \
                mock.patch.object(ouvrir.webbrowser, "open", return_value=True) as nav:
            ouvert, _ = ouvrir.montrer("file:///tmp/page.html")
        self.assertTrue(ouvert)
        nav.assert_called_once_with("file:///tmp/page.html")


class Adresse(unittest.TestCase):
    """22/12, seconde série d'essais : aucun lien vers le canevas n'avait été donné à l'utilisateur."""
    def test_sous_wsl_le_lien_s_ouvre_dans_un_navigateur_windows(self):
        with mock.patch.object(ouvrir, "environnement", return_value="wsl"):
            with mock.patch.object(ouvrir, "chemin_windows", return_value="\\\\wsl.localhost\\Ubuntu\\home\\lou\\mes textes\\c.html"):
                self.assertEqual(ouvrir.adresse("file:///home/lou/mes%20textes/c.html"),
                                 "file://wsl.localhost/Ubuntu/home/lou/mes%20textes/c.html")
            with mock.patch.object(ouvrir, "chemin_windows", return_value="C:\\Users\\lou\\c.html"):
                self.assertEqual(ouvrir.adresse("file:///mnt/c/Users/lou/c.html"), "file:///C:/Users/lou/c.html")
            self.assertEqual(ouvrir.adresse("http://127.0.0.1:8123/"), "http://127.0.0.1:8123/")
        with mock.patch.object(ouvrir, "environnement", return_value="mac"):       # témoin : le Mac ne change pas
            self.assertEqual(ouvrir.adresse("file:///tmp/c.html"), "file:///tmp/c.html")


class Bilan(unittest.TestCase):
    """`preparer.sh --verifier` avec un PATH réduit à des doublures : on choisit ce que la machine a."""
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.bin = self.t / "bin"
        self.bin.mkdir()
        for o in ("bash", "uname", "dirname"):
            (self.bin / o).symlink_to(shutil.which(o))
        if shutil.which("xcode-select"):
            (self.bin / "xcode-select").symlink_to(shutil.which("xcode-select"))
        self._exe("uv")

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def _exe(self, nom):
        p = self.bin / nom
        p.write_text("#!/bin/sh\nexit 0\n")
        p.chmod(p.stat().st_mode | stat.S_IXUSR)

    def _jouer(self, *args, zoneinfo=True):
        z = self.t / "zoneinfo"
        if zoneinfo:
            (z / "Europe").mkdir(parents=True, exist_ok=True)
            (z / "Europe/Paris").write_text("x")
        env = {"PATH": str(self.bin), "HOME": str(self.t), "SOLO_ZONEINFO": str(z)}
        return subprocess.run([shutil.which("bash"), str(PREPARER), *args], env=env, capture_output=True, text=True)

    def test_tout_est_la_quatre_lignes_et_rien_de_promis_sur_l_application(self):
        self._exe("git")
        self._exe("jq")
        r = self._jouer("--verifier")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("✅ machine prête", r.stdout)
        for repere in ("① le moteur", "② les outils        ✅ git et jq", "③ ton application   ➖ non vérifiable d'ici",
                       "④ premier usage     ➖ pas encore joué"):
            self.assertIn(repere, r.stdout)

    def test_temoin_sans_jq_ni_git_dit_des_ce_bilan_avec_l_effet(self):
        r = self._jouer("--verifier")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)             # le moteur tourne : ce n'est pas un blocage
        self.assertNotIn("✅ machine prête", r.stdout)                      # mais plus d'impression de réussite
        self.assertIn("il reste des outils à compléter", r.stdout)
        self.assertIn("jq absent : sous Codex, ton assistant ne peut pas être créé", r.stdout)
        self.assertIn("git absent : ton assistant marche, mais ton travail n'est pas sauvegardé", r.stdout)
        self.assertEqual(r.stdout.count("avec ton accord"), 1)             # git, un outil du système : jamais d'office
        self.assertIn("le pose tout seul", r.stdout)                       # jq : rien à décider pour lui

    def _faux_curl(self, corps):
        p = self.bin / "curl"                              # `curl -fsSL <adresse> -o <fichier>`
        p.write_text(f"#!/bin/sh\necho \"$2\" >> '{self.t}/adresses'\nprintf '%s' '{corps}' > \"$4\"\n")
        p.chmod(0o755)
        for o in ("mktemp", "mkdir", "chmod", "mv", "rm", "cut", "sha256sum", "shasum", "perl"):
            if shutil.which(o) and not (self.bin / o).exists():
                (self.bin / o).symlink_to(shutil.which(o))

    def test_jq_se_pose_seul_et_une_empreinte_fausse_est_refusee(self):
        import hashlib
        import re
        self._exe("git")
        corps = "#!/bin/sh\nexit 0\n"
        self._faux_curl(corps)
        r = self._jouer()                                                  # témoin : ce n'est pas le vrai jq
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)             # un échec ne bloque pas l'installation
        self.assertFalse((self.t / ".local/bin/jq").exists())
        self.assertIn("jq absent", r.stdout)
        self.assertIn("github.com/jqlang/jq/releases/download/jq-1.8.2/", (self.t / "adresses").read_text())
        copie = self.t / "moteur/scripts/preparer.sh"                      # la même, qui attend l'empreinte de la doublure
        copie.parent.mkdir(parents=True)
        copie.write_text(re.sub(r"somme=[0-9a-f]{64}", "somme=" + hashlib.sha256(corps.encode()).hexdigest(),
                                PREPARER.read_text(encoding="utf-8")), encoding="utf-8")
        with mock.patch(f"{__name__}.PREPARER", copie):
            r = self._jouer()
            self.assertTrue(os.access(self.t / ".local/bin/jq", os.X_OK), r.stdout + r.stderr)
            self.assertIn("✅ machine prête", r.stdout)
            self.assertNotIn("jq absent", r.stdout)
            self.assertIn("✅ machine prête", self._jouer("--verifier").stdout)   # retrouvé hors du PATH du terminal

    @unittest.skipIf(sys.platform == "darwin", "macOS porte toujours sa base des fuseaux")
    def test_linux_sans_fuseaux_horaires(self):
        self._exe("git")
        self._exe("jq")
        r = self._jouer("--verifier", zoneinfo=False)
        self.assertIn("fuseaux horaires absents (tzdata)", r.stdout)
        self.assertNotIn("✅ machine prête", r.stdout)

    def test_le_bon_mot_selon_l_outil(self):
        texte = PREPARER.read_text(encoding="utf-8")
        self.assertIn(r'codex, et tape \$installer', texte)
        self.assertIn("claude, et tape /installer", texte)
        self._exe("git")
        self._exe("jq")
        self._exe("codex")                                                 # Codex seul sur la machine
        r = self._jouer()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("codex, et tape $installer", r.stdout)
        self.assertNotIn("claude", r.stdout)
        self.assertIn("Reste dans la conversation", r.stdout)
        self._exe("claude")                                                # les deux : les deux mots
        self.assertIn("claude et /installer — ou codex et $installer", self._jouer().stdout)
        (self.bin / "codex").unlink()                                      # témoin : Claude Code seul, comme avant
        r = self._jouer()
        self.assertIn("claude, et tape /installer", r.stdout)
        self.assertNotIn("$installer", r.stdout)


class SessionOuverteAvant(unittest.TestCase):
    """23/12, trouvé sur la version publiée : jq posé dans `~/.local/bin`, la session en cours ne le voyait pas, et la
    création de l'assistant sous Codex s'arrêtait sur une trace Python."""
    def setUp(self):
        self.t = Path(tempfile.mkdtemp()).resolve()
        (self.t / ".local/bin").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def test_solo_trouve_ce_que_preparer_a_pose(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("solo_cli", ROOT / "scripts/solo.py")
        solo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(solo)
        jq = self.t / ".local/bin/jq"
        jq.write_text("#!/bin/sh\nexit 0\n")
        jq.chmod(0o755)
        vide = self.t / "vide"
        vide.mkdir()
        with mock.patch.dict(os.environ, {"PATH": str(vide), "HOME": str(self.t)}):
            os.environ.pop("SOLO_PATH_RECU", None)
            self.assertIsNone(shutil.which("jq"))                          # témoin : la session d'avant
            solo._outils_a_lui()
            self.assertEqual(shutil.which("jq"), str(jq))
            e, l = doctor.diagnostic_outils()[0]
            self.assertEqual(e, "➖")                                       # posé, mais pas encore vu par la garde
            self.assertIn("ferme et rouvre ton application", l)

    def test_sans_jq_un_refus_clair_et_rien_d_ecrit(self):
        import codex
        with mock.patch.dict(os.environ, {"PATH": str(self.t)}), self.assertRaises(SystemExit) as x:
            codex.hooks(ROOT)
        self.assertIn("scripts/preparer.sh", str(x.exception))


class Integration(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp()).resolve()
        self.d = self.t / "ada"
        (self.d / "config").mkdir(parents=True)
        self.codex = self.t / "codex"
        self.codex.mkdir()

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def _instance(self, outil):
        (self.d / "config/instance.yml").write_text(f"cli: ada\noutil: {outil}\n", encoding="utf-8")

    def test_codex_la_confiance_se_lit_les_gardes_ne_se_promettent_pas(self):
        self._instance("codex")
        lignes = doctor.diagnostic_integration(self.d, self.codex)        # réglages de Codex absents
        self.assertEqual(lignes[0][0], "➖")
        self.assertIn("non vérifiable d'ici", lignes[0][1])
        (self.codex / "config.toml").write_text('[projects."/ailleurs"]\ntrust_level = "trusted"\n', encoding="utf-8")
        lignes = doctor.diagnostic_integration(self.d, self.codex)        # témoin : un AUTRE dossier est de confiance
        self.assertEqual(lignes[0][0], "➖")
        self.assertIn("pas encore tenu pour sûr", lignes[0][1])
        (self.codex / "config.toml").write_text(
            f'model = "x"\n\n[projects."/ailleurs"]\ntrust_level = "trusted"\n\n[projects."{self.d}"]\n'
            f'trust_level = "trusted"\n\n[autre]\nk = 1\n', encoding="utf-8")
        lignes = doctor.diagnostic_integration(self.d, self.codex)
        self.assertEqual(lignes[0][0], "✅")
        self.assertTrue(all("active" not in l for _, l in lignes))        # jamais « garde active » d'ici
        self.assertTrue(any(e == "➖" and "l'approbation des gardes ne se lit pas d'ici" in l for e, l in lignes))
        self.assertFalse(any(e == "❌" for e, _ in lignes))                # ➖ n'est pas un échec

    def test_un_savoir_faire_que_codex_ne_voit_pas_est_une_croix_avec_un_seul_geste(self):
        self._instance("codex")
        (self.d / ".claude/skills/traduire").mkdir(parents=True)
        (self.d / "config/perso.yml").write_text("entrees:\n  - chemin: .claude/skills/traduire\n    type: skill\n", encoding="utf-8")
        croix = [l for e, l in doctor.diagnostic_integration(self.d, self.codex) if e == "❌"]
        self.assertEqual(len(croix), 1)
        self.assertIn("Codex ne voit pas encore : traduire", croix[0])
        self.assertIn("python3 scripts/ada.py perso miroir", croix[0])
        (self.d / ".agents/skills").mkdir(parents=True)
        os.symlink("../../.claude/skills/traduire", self.d / ".agents/skills/traduire")
        self.assertFalse([l for e, l in doctor.diagnostic_integration(self.d, self.codex) if e == "❌"])

    def test_temoin_sous_claude_code_rien_de_codex(self):
        self._instance("claude")
        (self.d / ".claude/skills/traduire").mkdir(parents=True)
        (self.d / "config/perso.yml").write_text("entrees:\n  - chemin: .claude/skills/traduire\n", encoding="utf-8")
        lignes = doctor.diagnostic_integration(self.d, self.codex)
        self.assertEqual([e for e, _ in lignes], ["➖"])
        self.assertNotIn("Codex", lignes[0][1])

    def test_git_et_fuseaux(self):
        vide = self.t / "vide"
        vide.mkdir()
        self.assertEqual([e for e, _ in doctor.diagnostic_git(str(vide))], ["❌"])
        self.assertIn("avec ton accord", doctor.diagnostic_git(str(vide))[0][1])
        if shutil.which("git"):
            self.assertEqual(doctor.diagnostic_git(), [])
        if sys.platform != "darwin":
            self.assertEqual([e for e, _ in doctor.diagnostic_fuseaux(vide)], ["❌"])


class SkillRattache(unittest.TestCase):
    """22/12 (rejeu du premier matin) : un skill inscrit avec son canevas était encore dit « cité sans canevas »."""
    def test_un_skill_rattache_par_son_inscription_n_est_plus_signale(self):
        import canevas_skills
        d = Path(tempfile.mkdtemp())
        try:
            (d / "config").mkdir()
            tous = [{"cases": {"fais": [{"texte": "Comparer", "execute": "skill:comparer"},
                                        {"texte": "Publier", "execute": "skill:publier"}]}}]
            self.assertEqual(canevas_skills.cites_sans_canevas(tous), ["comparer", "publier"])
            self.assertEqual(canevas_skills.rattaches(d), set())                     # témoin : pas de registre
            (d / "config/perso.yml").write_text(
                "perso:\n- chemin: .claude/skills/comparer\n  canevas: traductions\n"
                "- chemin: .claude/skills/publier\n  canevas: non\n", encoding="utf-8")
            self.assertEqual(canevas_skills.rattaches(d), {"comparer"})              # « non » n'est pas un rattachement
            reste = [n for n in canevas_skills.cites_sans_canevas(tous) if n not in canevas_skills.rattaches(d)]
            self.assertEqual(reste, ["publier"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
