"""Lot B du fonds, FB-6 (30/11/2026) : le verrou refuse la lecture directe des dossiers privés de l'instance (`famille/`,
`compta/`, `experts/`), sous Claude Code (Bash, Read, Grep, Glob) comme sous Codex (le shell). Cause mesurée : à l'essai
Codex du 30/11, la consigne seule laissait la session ouvrir 18 fichiers en direct. Écrire y reste permis ; un motif
qui porte le mot, un dossier voisin, une commande de module passent. Données fictives seulement."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/hooks/verrou_fichiers.py"
sys.path.insert(0, str(ROOT / "scripts/hooks"))
import verrou_fichiers as v  # noqa: E402
import contrat_solo as contrat  # noqa: E402

REFUSEES = [
    "cat famille/2026-11-30.md",
    "sed -n '1,40p' compta/factures.md",
    "nl -ba experts/retours/atelier.md",
    "head -5 ./famille/../famille/2026-11-30.md",
    "rg -n reliure experts",
    "rg -n reliure",                                   # sans chemin, à la racine : fouille aussi famille/
    "rg -n -i 'reliure|école' notes famille 2>/dev/null",
    "grep -rn reliure .",
    "grep -r reliure",
    "find . -name '*.md'",
    "ls famille",
    "ls -R .",
    "cp famille/2026-11-30.md /tmp/x.md",
    "tar -czf /tmp/a.tgz .",
    "FAMILLE=1 cat FAMILLE/2026-11-30.md",             # la casse ne contourne pas (APFS)
    "cd famille && cat 2026-11-30.md",
    "cd notes; cat ../compta/factures.md",
    "bash -lc \"nl -ba famille/2026-11-30.md | sed -n '1,5p'\"",
    "echo ok && cat famille/2026-11-30.md",
    "python3 scripts/ada.py status && rg -n x .",
    # décision 2 B (01/12) : le nom seul suffit — le code et l'écriture par le shell (le motif d'une recherche et le nom
    # cherché par find sont des textes depuis la décision A du 17/12, voir PERMISES)
    "rg -n x famille",
    "grep -n x famille/2026-11-30.md",
    "find famille -name x",
    "sed -n '/experts/p' notes/atelier.md",
    "cat > famille/2026-12-01.md <<'EOF'\nUne ligne du jour.\nEOF",   # une note du jour, par l'outil d'écriture
    "mkdir -p famille",
    "echo famille",
]
PERMISES = [
    # décision A du fondateur (« 1 » du 17/12, check Rex) : un motif de recherche, un nom cherché sont des textes
    "rg -n famille notes",
    "grep -n 'compta' notes/atelier.md",
    "find notes -name famille",
    "cat notes/atelier.md",
    "ls",                                              # la racine, sans descendre
    "ls notes",
    "python3 scripts/ada.py hebdo --json",
    "python3 scripts/ada.py experts retour atelier",
    "python3 scripts/ada.py fonds pour 'atelier reliure'",
    "python3 scripts/ada.py fonds ouvrir famille/devoirs --pour devoirs",   # commande de module : le nom y passe
    "rg -n reliure notes 10-lou",
    "git status --short",
]


class Lecture(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        for rel in ("famille/2026-11-30.md", "famille/devoirs/enfants.yml", "compta/factures.md", "experts/retours/atelier.md",
                    "notes/atelier.md", "10-lou/faits.md", "config/instance.yml"):
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.d / rel).write_text("Atelier de reliure. CANARI\n", encoding="utf-8")
        (self.d / "config/instance.yml").write_text("cli: ada\n", encoding="utf-8")
        (self.d / "scripts").mkdir()
        (self.d / "scripts/ada.py").write_text(contrat.alias("ada"), encoding="utf-8")   # l'alias de `solo init`
        (self.d / ".claude/skills/devoirs").mkdir(parents=True)
        (self.d / ".claude/skills/devoirs/SKILL.md").write_text("---\nname: devoirs\n---\n", encoding="utf-8")
        self.home = os.environ.get("HOME")
        os.environ["HOME"] = self.t.name                                                # le registre 3 A, hors instance
        (Path(self.t.name) / ".config/solo").mkdir(parents=True)
        (Path(self.t.name) / ".config/solo/ouvertures.yml").write_text("devoirs: famille/devoirs\n", encoding="utf-8")

    def tearDown(self):
        os.environ["HOME"] = self.home
        self.t.cleanup()

    def test_les_lectures_du_prive_sont_refusees(self):
        for c in REFUSEES:
            with self.subTest(c):
                self.assertTrue(v.lecture_privee(c, self.d, self.d), c)

    def test_le_reste_passe(self):
        for c in PERMISES:
            with self.subTest(c):
                self.assertIsNone(v.lecture_privee(c, self.d, self.d), c)

    def test_hors_de_la_racine_le_nom_reste_refuse(self):
        """Décision 2 B : le texte suffit, même là où `famille/` ne serait pas le privé (limite assumée)."""
        self.assertTrue(v.lecture_privee("cat famille/x.md", self.d / "notes", self.d))
        self.assertTrue(v.lecture_privee(f"cat {self.d}/famille/2026-11-30.md", Path("/"), self.d))   # chemin absolu

    def test_les_outils_de_lecture_de_claude(self):
        def outil(nom, **x):
            return v.lecture_outil({"tool_name": nom, "tool_input": x, "cwd": str(self.d)}, self.d)
        self.assertTrue(outil("Read", file_path=str(self.d / "famille/2026-11-30.md")))
        self.assertTrue(outil("Read", file_path="compta/factures.md"))
        self.assertTrue(outil("Grep", pattern="reliure"))                                   # sans chemin : la racine
        self.assertTrue(outil("Grep", pattern="reliure", path="experts"))
        self.assertTrue(outil("Glob", pattern="famille/**/*.md"))
        self.assertTrue(outil("Glob", pattern="**/*.md"))                                  # toute la racine
        self.assertIsNone(outil("Read", file_path=str(self.d / "notes/atelier.md")))
        self.assertIsNone(outil("Grep", pattern="famille", path="notes"))
        self.assertIsNone(outil("Glob", pattern="notes/*.md"))

    def jouer(self, entree, *args):
        return subprocess.run([sys.executable, str(HOOK), *args], input=json.dumps(entree), capture_output=True,
                              text=True, cwd=self.d, env={"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin",
                                                          "HOME": self.t.name})

    def test_le_hook_refuse_par_le_code_2_sous_les_deux_harnais(self):
        r = self.jouer({"tool_name": "Bash", "tool_input": {"command": "cat famille/2026-11-30.md"}, "cwd": str(self.d)})
        self.assertEqual(r.returncode, 2)
        self.assertIn("dossier privé famille/", r.stderr)
        self.assertNotIn("CANARI", r.stdout + r.stderr)
        r = self.jouer({"tool_name": "Bash", "tool_input": {"command": ["bash", "-lc", "rg -n reliure ."]},
                        "cwd": str(self.d)})                                                # Codex : la commande en liste
        self.assertEqual(r.returncode, 2)
        r = self.jouer({"tool_name": "Read", "tool_input": {"file_path": "famille/2026-11-30.md"}, "cwd": str(self.d)},
                       "--lecture")
        self.assertEqual(r.returncode, 2)
        for ok in ({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"}, "cwd": str(self.d)},):
            self.assertEqual(self.jouer(ok).returncode, 0)
        self.assertEqual(self.jouer({"tool_name": "Read", "tool_input": {"file_path": "notes/atelier.md"}}, "--lecture")
                         .returncode, 0)

    def test_le_gabarit_branche_les_outils_de_lecture(self):
        pre = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        lecture = [e for e in pre if "verrou_fichiers.py" in e["hooks"][0]["command"] and "--lecture" in e["hooks"][0]["command"]]
        self.assertEqual([e["matcher"] for e in lecture], ["Read|Grep|Glob"])

    def test_meme_liste_que_le_fonds(self):
        sys.path.insert(0, str(ROOT / "socle"))
        import fonds
        self.assertEqual(set(v.PRIVES), fonds.PRIVES)

    # ── B3 : le journal des lectures directes ──

    def test_les_lectures_directes_sont_relevees_hors_moteur(self):
        self.assertEqual(v.lectures_directes("cat notes/atelier.md && rg -n x 10-lou", self.d, self.d),
                         ["notes/atelier.md", "10-lou"])
        self.assertEqual(v.lectures_directes("bash -lc 'nl -ba notes/atelier.md'", self.d, self.d), ["notes/atelier.md"])
        for c in ("cat scripts/ada.py", "python3 scripts/ada.py fonds pour atelier", "cat notes/absent.md", "echo notes",
                  "cat > notes/neuf.md <<'EOF'\nx\nEOF", f"cat {self.t.name}/dehors.md"):
            self.assertEqual(v.lectures_directes(c, self.d, self.d), [], c)

    def test_le_hook_note_ce_qui_passe_et_rien_de_ce_qu_il_refuse(self):
        journal = self.d / v.JOURNAL
        self.assertEqual(self.jouer({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"},
                                     "cwd": str(self.d)}).returncode, 0)
        self.assertEqual(self.jouer({"tool_name": "Read", "tool_input": {"file_path": str(self.d / "10-lou/faits.md")},
                                     "cwd": str(self.d)}, "--lecture").returncode, 0)
        self.assertEqual(self.jouer({"tool_name": "Bash", "tool_input": {"command": "cat famille/2026-11-30.md"},
                                     "cwd": str(self.d)}).returncode, 2)
        lignes = journal.read_text(encoding="utf-8").splitlines()
        self.assertEqual([x.split("\t")[1] for x in lignes], ["notes/atelier.md", "10-lou/faits.md"])
        self.assertNotIn("famille", journal.read_text(encoding="utf-8"))

    def test_hors_d_une_instance_le_journal_se_tait(self):
        (self.d / "config/instance.yml").unlink()
        self.assertEqual(self.jouer({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"},
                                     "cwd": str(self.d)}).returncode, 0)
        self.assertFalse((self.d / ".solo").exists())

    def test_le_journal_n_entre_jamais_dans_git(self):
        subprocess.run(["git", "init", "-q"], cwd=self.d, check=True)
        self.jouer({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"}, "cwd": str(self.d)})
        self.assertTrue((self.d / v.JOURNAL).is_file())
        st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=self.d, capture_output=True,
                            text=True).stdout
        self.assertNotIn(".solo", st)
        self.assertIn("notes/atelier.md", st)                                             # témoin : git voit le reste

    # ── décision du 30/11 : un skill ouvre son seul dossier privé, pour 2 h ──

    def fonds(self, *args):
        e = {"SOLO_DONNEES": str(self.d), "PATH": "/usr/bin:/bin", "HOME": self.t.name}
        return subprocess.run([sys.executable, str(ROOT / "socle/fonds.py"), *args, "--racine", str(self.d)],
                              capture_output=True, text=True, env=e)

    def test_un_dossier_ouvert_se_lit_et_le_reste_du_prive_reste_ferme(self):
        r = self.fonds("ouvrir", "famille/devoirs", "--pour", "devoirs")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ouvert pour devoirs", r.stdout)
        for ok in ("cat famille/devoirs/enfants.yml", "rg -n x famille/devoirs"):
            self.assertIsNone(v.lecture_privee(ok, self.d, self.d), ok)
        for non in ("cat famille/2026-11-30.md", "rg -n x famille", "rg -n x .", "cat compta/factures.md"):
            self.assertTrue(v.lecture_privee(non, self.d, self.d), non)
        self.assertIsNone(v.lecture_outil({"tool_name": "Read", "tool_input": {"file_path": "famille/devoirs/enfants.yml"},
                                           "cwd": str(self.d)}, self.d))
        self.assertIn("[ouvert pour devoirs] famille/devoirs", (self.d / v.JOURNAL).read_text(encoding="utf-8"))
        self.assertEqual(self.fonds("fermer").returncode, 0)
        self.assertTrue(v.lecture_privee("cat famille/devoirs/enfants.yml", self.d, self.d))   # refermé

    def test_une_ouverture_echue_ne_vaut_plus(self):
        (self.d / ".solo").mkdir()
        (self.d / v.OUVERTS).write_text("2026-11-30T08:00:00\tfamille/devoirs\tdevoirs\n", encoding="utf-8")
        self.assertTrue(v.lecture_privee("cat famille/devoirs/enfants.yml", self.d, self.d))

    def test_ouvrir_refuse_tout_sauf_un_dossier_prive_de_l_instance(self):
        (self.d / "famille/lien").symlink_to(self.d / "notes")
        for dossier, pour in ((".", "x"), ("notes", "x"), ("famille/../notes", "x"), (str(self.d / "famille"), "x"),
                              ("famille/lien", "x"), ("famille/absent", "x"), ("famille/devoirs", ""),
                              ("famille/devoirs", "Pas Un Nom")):
            r = self.fonds("ouvrir", dossier, *(("--pour", pour) if pour else ()))
            self.assertNotEqual(r.returncode, 0, (dossier, pour, r.stdout))
            self.assertNotIn("Traceback", r.stderr, (dossier, pour))          # un refus dit, jamais une trace (S33)
        self.assertFalse((self.d / v.OUVERTS).exists())
        (self.d / ".solo").mkdir()
        (self.d / v.OUVERTS).write_text("2999-01-01T00:00:00\tnotes/../famille\tx\n2999-01-01T00:00:00\t.\tx\n",
                                        encoding="utf-8")                                 # écrit à la main : ignoré
        self.assertTrue(v.lecture_privee("cat famille/2026-11-30.md", self.d, self.d))

    def test_fonds_lectures_rend_la_liste_recente(self):
        sys.path.insert(0, str(ROOT / "socle"))
        import lectures
        from datetime import datetime
        (self.d / ".solo").mkdir()
        (self.d / lectures.JOURNAL).write_text(
            "2026-11-29T08:00:00\tvieux.md\n2026-11-30T20:00:00\tnotes/atelier.md\n"
            "2026-11-30T20:01:00\t10-lou\n2026-11-30T20:02:00\tnotes/atelier.md\nillisible\n", encoding="utf-8")
        self.assertEqual(lectures.recentes(self.d, maintenant=datetime(2026, 11, 30, 21)), ["notes/atelier.md", "10-lou"])
        self.assertIn("Lu en direct, hors du fonds (2)", lectures.ecran(["notes/atelier.md", "10-lou"]))
        self.assertIn("Aucune lecture directe", lectures.ecran([]))
        self.assertEqual((v.JOURNAL, v.OUVERTS, set(v.PRIVES)), (lectures.JOURNAL, lectures.OUVERTS, set(lectures.PRIVES)))


if __name__ == "__main__":
    unittest.main()
