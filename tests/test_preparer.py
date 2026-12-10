"""F2 du premier contact (02/12/2026) : un Mac neuf n'a ni `uv` ni Python 3.12.

- `scripts/preparer.sh` pose uv (installeur officiel), Python 3.12 et les bibliothèques ; jamais de réseau ici :
  `curl` et `uv` sont des doublures sur le PATH.
- Le lanceur retrouve `uv` dans `~/.local/bin` quand le terminal ne le voit pas encore, et dit le seul geste s'il manque.
- Contrat gardé : `check` et `doctor` tournent sous le Python du système (3.9 sur macOS, sans PyYAML) ; `init` passe
  par uv, d'où la vérification de la machine en tête de /installer.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

MOTEUR = Path(__file__).resolve().parents[1]
PREPARER = MOTEUR / "scripts/preparer.sh"
BASE_PATH = "/usr/bin:/bin"


def _exe(p: Path, corps: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("#!/bin/sh\n" + textwrap.dedent(corps), encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)


class Preparer(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.bin = self.tmp / "bin"
        self.journal = self.tmp / "uv.log"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _env(self, avec_bin=True):
        return {"PATH": (f"{self.bin}:" if avec_bin else "") + BASE_PATH, "HOME": str(self.home)}

    def _doublure_uv(self, ou: Path):
        _exe(ou, f"""echo "$@" >> {self.journal}
            exit 0
            """)

    def test_verifier_sans_uv_dit_le_geste_et_n_ecrit_rien(self):
        r = subprocess.run(["bash", str(PREPARER), "--verifier"], env=self._env(False), capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("uv absent", r.stdout)
        self.assertIn("scripts/preparer.sh", r.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    @unittest.skipUnless(sys.platform == "darwin", "macOS seulement")
    def test_sans_outils_apple(self):
        self._doublure_uv(self.bin / "uv")
        _exe(self.bin / "xcode-select", f'echo "$@" >> {self.journal}\nexit 2\n')
        r = subprocess.run(["bash", str(PREPARER), "--verifier"], env=self._env(), capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("outils pour développeurs d'Apple", r.stdout)
        r = subprocess.run(["bash", str(PREPARER)], env=self._env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("clique « Installer »", r.stdout)
        self.assertIn("--install", self.journal.read_text(encoding="utf-8"))   # la fenêtre d'Apple est demandée
        self.assertNotIn("python install", self.journal.read_text(encoding="utf-8"))

    def test_verifier_avec_uv_et_312(self):
        self._doublure_uv(self.bin / "uv")
        r = subprocess.run(["bash", str(PREPARER), "--verifier"], env=self._env(), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("✅ machine prête", r.stdout)

    def test_pose_uv_puis_312_puis_bibliotheques(self):
        # curl rend un « installeur » qui pose une doublure de uv dans ~/.local/bin, comme l'officiel
        cible = self.home / ".local/bin/uv"
        _exe(self.bin / "curl", f"""
            cat <<'X'
            mkdir -p "$HOME/.local/bin"
            printf '#!/bin/sh\\necho "$@" >> {self.journal}\\nexit 0\\n' > "$HOME/.local/bin/uv"
            chmod +x "$HOME/.local/bin/uv"
            X
            """)
        r = subprocess.run(["bash", str(PREPARER)], env=self._env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(cible.is_file())
        appels = self.journal.read_text(encoding="utf-8")
        self.assertIn("python install 3.12", appels)
        self.assertIn("sync -q --python 3.12", appels)
        self.assertIn("NOUVEAU terminal", r.stdout)              # ~/.local/bin n'est pas dans le PATH de ce terminal

    def test_echec_reseau_dit_quoi_faire(self):
        _exe(self.bin / "curl", "exit 6\n")
        r = subprocess.run(["bash", str(PREPARER)], env=self._env(), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("a échoué", r.stdout)


class Lanceur(unittest.TestCase):
    """`solo.py brief` passe par uv : hors PATH, il le retrouve ; absent, il le dit (jamais une trace Python)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        (cls.tmp / "r.yml").write_text(textwrap.dedent("""\
            assistant: Ada
            cli: ada
            protagoniste: {prenom: Lou, nom: Test}
            raison: "m'aider"
            outil: claude
            modules: [pipeline]
            comptes: {pro: lou@exemple.fr}
            """), encoding="utf-8")
        cls.inst = cls.tmp / "inst"
        r = subprocess.run([sys.executable, str(MOTEUR / "scripts/solo.py"), "init", str(cls.inst),
                            "--reponses", str(cls.tmp / "r.yml")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _brief(self, home: Path):
        return subprocess.run([sys.executable, "scripts/ada.py", "brief"], cwd=self.inst, capture_output=True,
                              text=True, env={"PATH": BASE_PATH, "HOME": str(home)}, timeout=60)

    def test_uv_absent_partout(self):
        home = self.tmp / "h1"
        home.mkdir()
        r = self._brief(home)
        self.assertEqual(r.returncode, 1)
        self.assertIn("uv absent", r.stderr)
        self.assertIn("preparer.sh", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_uv_dans_local_bin_hors_path(self):
        home = self.tmp / "h2"
        journal = self.tmp / "h2.log"
        _exe(home / ".local/bin/uv", f'echo "$@" > {journal}\nexit 0\n')
        r = self._brief(home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--python 3.12", journal.read_text(encoding="utf-8"))

    def test_cache_interdit_passe_dans_l_instance(self):
        """G5 (02/12) : le bac à sable n'écrit ni dans ~/.cache ni dans le moteur ; le cache va dans l'instance."""
        home = self.tmp / "h3"
        journal = self.tmp / "h3.log"
        home.mkdir()
        (home / ".cache").write_text("pas un dossier", encoding="utf-8")   # ~/.cache/uv impossible à créer
        _exe(home / ".local/bin/uv", f'echo "$UV_CACHE_DIR" > {journal}\nexit 0\n')
        r = self._brief(home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(journal.read_text(encoding="utf-8").strip(), str(self.inst.resolve() / ".uv-cache"))


@unittest.skipUnless(Path("/usr/bin/python3").is_file(), "Python du système absent")
class PythonDuSysteme(unittest.TestCase):
    """check et doctor sous le Python d'origine, sans uv : ils disent ce qui manque, jamais une trace."""

    def test_init_check_doctor(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "r.yml").write_text("assistant: Ada\ncli: ada\nprotagoniste: {prenom: Lou, nom: Test}\n"
                                       "raison: x\noutil: claude\nmodules: [pipeline]\n"
                                       "comptes: {pro: lou@exemple.fr}\n", encoding="utf-8")
            env = {"PATH": BASE_PATH, "HOME": str(tmp)}
            py = "/usr/bin/python3"
            r = subprocess.run([sys.executable, str(MOTEUR / "scripts/solo.py"), "init", str(tmp / "i"), "--reponses",
                                str(tmp / "r.yml")], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            subprocess.run(["git", "init", "-q"], cwd=tmp / "i", check=True, env=env)
            for cmd in ("check", "doctor"):
                r = subprocess.run([py, "scripts/ada.py", cmd], cwd=tmp / "i", capture_output=True, text=True,
                                   env=env, timeout=120)
                self.assertNotIn("Traceback", r.stdout + r.stderr, cmd)
                self.assertNotIn("SyntaxError", r.stdout + r.stderr, cmd)
            self.assertEqual(subprocess.run([py, "scripts/ada.py", "check"], cwd=tmp / "i", capture_output=True,
                                            env=env).returncode, 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
