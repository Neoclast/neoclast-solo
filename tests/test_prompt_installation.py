"""Le prompt d'installation du README, joué tel qu'il est écrit (10/12/2026, fiche C-037, décision « 1 »).

Un inconnu colle ce texte dans Claude Code : sans compte GitHub, il clone le dépôt public si le Mac a les outils
d'Apple, sinon il télécharge l'archive de la dernière release et vérifie son empreinte, puis lance `preparer.sh`. Ce
test extrait le script du README même (aucune copie qui dériverait), remplace la seule adresse du dépôt par un dossier
local (`file://`), et le joue sous bash et sous zsh (le shell de Claude Code sur un Mac) : aucun réseau. Le dépôt et
l'archive sont des faux, dont `scripts/preparer.sh` note seulement qu'il a été lancé.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPOT = "https://github.com/Neoclast/neoclast-solo"
NOM = "neoclast-solo.tar.gz"
PREPARER = '#!/bin/sh\necho "préparé depuis $(cd "$(dirname "$0")/.." && pwd)" >> "$HOME/preparer.log"\n'


def script_du_readme() -> str:
    """Le bloc `( … )` du prompt, sous « ## Installer »."""
    texte = (ROOT / "README.md").read_text(encoding="utf-8")
    section = texte.split("\n## Installer\n", 1)[1].split("\n## ", 1)[0]
    bloc = re.search(r"```text\n(.*?)\n```", section, re.S).group(1)
    m = re.search(r"^\($.*?^\)$", bloc, re.S | re.M)
    return m.group(0)


def tgz(membres: dict[str, bytes | str]) -> bytes:
    """Une archive à la forme de la release : tout sous neoclast-solo/ ; une valeur str = un lien symbolique."""
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for nom, v in membres.items():
            i = tarfile.TarInfo(f"neoclast-solo/{nom}")
            if isinstance(v, str):
                i.type, i.linkname = tarfile.SYMTYPE, v
                t.addfile(i)
            else:
                i.size, i.mode = len(v), 0o755 if nom.endswith(".sh") else 0o644
                t.addfile(i, io.BytesIO(v))
    return b.getvalue()


class PromptInstallation(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        self.home, self.bin = self.d / "home", self.d / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self.publie = self.d / "neoclast-solo"                    # l'adresse du dépôt, en local
        self.rel = self.publie / "releases/latest/download"
        self.rel.mkdir(parents=True)
        self.script = script_du_readme().replace(f"D={DEPOT};", f"D=file://{self.publie};")
        self.assertNotEqual(self.script, script_du_readme(), "l'adresse du dépôt n'a pas été trouvée dans le prompt")
        self.release(tgz({"README.md": b"moteur\n", "scripts/preparer.sh": PREPARER.encode(),
                          ".claude/commands/vraie.md": b"cible\n", ".claude/commands/lien.md": "vraie.md"}))

    def tearDown(self):
        self.t.cleanup()

    def release(self, archive: bytes, sha: str | None = None):
        (self.rel / NOM).write_bytes(archive)
        sha = hashlib.sha256(archive).hexdigest() if sha is None else sha
        (self.rel / "latest.json").write_text(json.dumps({"version": "v", "fichier": NOM, "sha256": sha}, indent=1) + "\n")

    def outils_apple(self, present: bool):
        """Un faux `xcode-select` ; sans les outils, un faux `git` qui note tout appel (le vrai ouvrirait la fenêtre d'Apple)."""
        f = self.bin / "xcode-select"
        f.write_text(f"#!/bin/sh\nexit {0 if present else 2}\n")
        f.chmod(0o755)
        if not present:
            g = self.bin / "git"
            g.write_text(f'#!/bin/sh\necho "git $*" >> "{self.d}/git-appele"\nexit 1\n')
            g.chmod(0o755)

    def jouer(self, shell: str = "bash") -> subprocess.CompletedProcess:
        if not shutil.which(shell):
            self.skipTest(f"{shell} absent")
        if not shutil.which("shasum"):
            self.skipTest("shasum absent (le prompt vise le Mac)")
        env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}"}
        return subprocess.run([shell, "-c", self.script], env=env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=120)

    @property
    def solo(self) -> Path:
        return self.home / "neoclast-solo"

    def test_sans_les_outils_d_apple_l_archive_est_telechargee_verifiee_et_ouverte(self):
        self.outils_apple(False)
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                shutil.rmtree(self.solo, ignore_errors=True)
                (self.home / "preparer.log").unlink(missing_ok=True)
                r = self.jouer(shell)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual((self.solo / "README.md").read_text(), "moteur\n")
                self.assertTrue((self.solo / ".claude/commands/lien.md").is_symlink(), "le lien du moteur est gardé")
                self.assertIn(f"préparé depuis {self.solo}", (self.home / "preparer.log").read_text())
                self.assertFalse((self.d / "git-appele").exists(), "jamais git sans les outils d'Apple")

    def test_temoin_une_empreinte_fausse_est_refusee_et_rien_n_est_installe(self):
        self.outils_apple(False)
        self.release(tgz({"scripts/preparer.sh": PREPARER.encode()}), sha="0" * 64)
        r = self.jouer()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("empreinte fausse", r.stdout)
        self.assertFalse(self.solo.exists())
        self.assertFalse((self.home / "preparer.log").exists())

    def test_temoin_un_pointeur_sans_empreinte_est_refuse(self):
        self.outils_apple(False)
        (self.rel / "latest.json").write_text('{"version": "v"}\n')
        r = self.jouer()
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(self.solo.exists())

    def test_temoin_un_telechargement_rate_n_installe_rien(self):
        self.outils_apple(False)
        (self.rel / NOM).unlink()
        r = self.jouer()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("téléchargement impossible", r.stdout)
        self.assertFalse(self.solo.exists())

    def test_temoin_un_dossier_deja_la_n_est_jamais_touche(self):
        self.outils_apple(False)
        self.solo.mkdir()
        (self.solo / "le-mien.md").write_text("à moi\n")
        r = self.jouer()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("existe déjà", r.stdout)
        self.assertEqual(sorted(p.name for p in self.solo.iterdir()), ["le-mien.md"])
        self.assertFalse((self.home / "preparer.log").exists())

    def test_avec_les_outils_d_apple_le_depot_est_clone(self):
        if not shutil.which("git"):
            self.skipTest("git absent")
        self.outils_apple(True)
        src = self.d / "src"
        (src / "scripts").mkdir(parents=True)
        (src / "scripts/preparer.sh").write_text(PREPARER)
        (src / "README.md").write_text("cloné\n")
        g = ["git", "-c", "user.name=t", "-c", "user.email=t@exemple.fr", "-c", "commit.gpgsign=false", "-C", str(src)]
        for a in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "v1"]):
            subprocess.run(g + a, check=True, capture_output=True)
        subprocess.run(["git", "clone", "-q", "--bare", str(src), f"{self.publie}.git"], check=True, capture_output=True)
        (self.rel / NOM).unlink()                                  # témoin : le clone ne télécharge rien
        for shell in ("bash", "zsh"):
            with self.subTest(shell=shell):
                shutil.rmtree(self.solo, ignore_errors=True)
                r = self.jouer(shell)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue((self.solo / ".git").is_dir())
                self.assertEqual((self.solo / "README.md").read_text(), "cloné\n")
                self.assertIn(f"préparé depuis {self.solo}", (self.home / "preparer.log").read_text())


class TexteDuPrompt(unittest.TestCase):
    def test_adresses_fixes_de_la_derniere_release(self):
        s = script_du_readme()
        self.assertIn(f"D={DEPOT};", s)
        self.assertIn(f'"$D/releases/latest/download/{NOM}"', s)
        self.assertIn('"$D/releases/latest/download/latest.json"', s)

    def test_jamais_python_ni_un_zip(self):
        """Sur un Mac sans les outils d'Apple, `python3` ouvre leur fenêtre au lieu de répondre ; un zip perd les liens."""
        s = script_du_readme()
        self.assertNotIn("python", s)
        self.assertNotIn(".zip", (ROOT / "README.md").read_text(encoding="utf-8").replace("Download ZIP", ""))


if __name__ == "__main__":
    unittest.main()
