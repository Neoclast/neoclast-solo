"""Lot B du fonds, FB-11 (30/11/2026) : la mécanique de l'instance (`config/`, `suivi/`) ne se FOUILLE pas en bloc.
Mesuré à l'essai Codex du 30/11 (B4) : `rg` sur `suivi/` et `config/` alors que le fonds rend déjà les actions du
suivi (FB-8). Fermer toute lecture casserait les modules (66 consignes lisent `config/<fichier>.yml` nommé, 12 lisent
`suivi/etat.json`) : seule la fouille récursive d'un de ces dossiers est refusée ; un fichier nommé se lit toujours,
et la lecture reste notée au journal. Données fictives seulement."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/hooks/verrou_fichiers.py"
sys.path.insert(0, str(ROOT / "scripts/hooks"))
import verrou_fichiers as v  # noqa: E402

REFUSEES = [
    "rg -n relance suivi",
    "rg -n relance suivi/",
    "rg -n tarif config",
    "grep -rn relance suivi",
    "grep -R tarif config/",
    "find config -name '*.yml'",
    "find suivi",
    "ls -R config",
    "tree suivi",
    "cd suivi && rg relance",
    "fd yml config",
    "rg -n x config/_sources",                          # un sous-dossier de la mécanique
    "bash -lc 'rg -n relance suivi'",
]
PERMISES = [
    "cat suivi/etat.json",                              # /morning-routine, /editorial, /digest… lisent ce fichier nommé
    "jq '.actions[0]' suivi/etat.json",
    "cat config/instance.yml",
    "sed -n '1,20p' config/_sources/categories-pro.md",
    "grep -n relance suivi/etat.json",                  # un fichier nommé, pas une fouille
    "grep -rn relance config/relances.yml",             # -r sur un fichier : rien à fouiller
    "ls config",                                        # lister sans descendre
    "rg -n relance notes",
    "rg -n suivi notes",                                # le mot comme motif
    "python3 scripts/ada.py status",
    "python3 scripts/ada.py fonds pour 'relance atelier'",
]


class Mecanique(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        for rel in ("config/instance.yml", "config/relances.yml", "config/_sources/categories-pro.md",
                    "suivi/etat.json", "notes/atelier.md"):
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.d / rel).write_text("{}\n" if rel.endswith(".json") else "Atelier de reliure. CANARI\n", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_une_fouille_de_la_mecanique_est_refusee(self):
        for c in REFUSEES:
            with self.subTest(c):
                r = v.lecture_privee(c, self.d, self.d)
                self.assertTrue(r, c)
                self.assertIn("fonds pour", r)                   # le refus dit où passer

    def test_un_fichier_nomme_se_lit(self):
        for c in PERMISES:
            with self.subTest(c):
                self.assertIsNone(v.lecture_privee(c, self.d, self.d), c)

    def test_les_outils_de_lecture_de_claude(self):
        def outil(nom, **x):
            return v.lecture_outil({"tool_name": nom, "tool_input": x, "cwd": str(self.d)}, self.d)
        self.assertTrue(outil("Grep", pattern="relance", path="suivi"))
        self.assertTrue(outil("Grep", pattern="tarif", path=str(self.d / "config")))
        self.assertTrue(outil("Glob", pattern="config/**/*.yml"))
        self.assertTrue(outil("Glob", pattern="**/*.yml", path="suivi"))
        self.assertIsNone(outil("Read", file_path="suivi/etat.json"))
        self.assertIsNone(outil("Read", file_path=str(self.d / "config/instance.yml")))
        self.assertIsNone(outil("Grep", pattern="relance", path="suivi/etat.json"))
        self.assertIsNone(outil("Glob", pattern="config/*.yml"))           # un seul niveau : la liste des réglages

    def test_le_hook_refuse_par_le_code_2_et_note_le_fichier_nomme(self):
        env = {"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin"}
        def jouer(commande):
            return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
                {"tool_name": "Bash", "tool_input": {"command": commande}, "cwd": str(self.d)}),
                capture_output=True, text=True, cwd=self.d, env=env)
        r = jouer("rg -n relance suivi")
        self.assertEqual(r.returncode, 2)
        self.assertIn("VERROU_FICHIERS", r.stderr)
        self.assertEqual(jouer("cat suivi/etat.json").returncode, 0)
        journal = self.d / v.JOURNAL
        self.assertTrue(journal.is_file())
        self.assertIn("suivi/etat.json", journal.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
