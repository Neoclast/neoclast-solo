"""Ouvrir une page là où il y a un écran (retour du premier essai sur PC, 22/12/2026).

Sous Ubuntu dans Windows (WSL), aucun navigateur n'est installé côté Linux : la page était bien écrite, et
`webbrowser.open` échouait. L'utilisateur devait alors traduire lui-même une adresse Linux en adresse Windows, ou
envoyer une capture d'écran. Ici, on regarde d'abord où l'on tourne :

- macOS, ou Linux avec un écran : le navigateur du système, comme avant ;
- WSL : c'est Windows qui ouvre (le fichier est donné sous son adresse Windows, une adresse http telle quelle) ;
- aucun écran (serveur, conteneur, test) : rien n'est lancé, et on le dit.

`montrer(url)` rend `(ouvert, phrase)` : la phrase dit à l'utilisateur ce qui vient de se passer et, si rien ne s'est
ouvert, le seul geste qui reste. Rien n'est jamais envoyé ailleurs que sur cette machine.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

VERSION_NOYAU = Path("/proc/version")


def environnement(env: dict | None = None, noyau: Path = VERSION_NOYAU, plateforme: str | None = None) -> str:
    """`mac`, `wsl`, `linux` (avec écran), `sans-ecran` ou `autre` — lu, jamais deviné."""
    env = os.environ if env is None else env
    plateforme = sys.platform if plateforme is None else plateforme
    if plateforme == "darwin":
        return "mac"
    if plateforme.startswith("linux"):
        try:
            texte = noyau.read_text(encoding="utf-8", errors="replace").lower()
        except OSError:
            texte = ""
        if env.get("WSL_DISTRO_NAME") or "microsoft" in texte:
            return "wsl"
        return "linux" if (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")) else "sans-ecran"
    return "autre"


def chemin_windows(chemin: str) -> str | None:
    """L'adresse Windows d'un fichier d'Ubuntu (`\\\\wsl.localhost\\Ubuntu\\home\\…`), donnée par `wslpath`."""
    if not shutil.which("wslpath"):
        return None
    try:
        r = subprocess.run(["wslpath", "-w", chemin], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def adresse(url: str, env: dict | None = None) -> str:
    """L'adresse à donner à l'utilisateur, cliquable depuis SON navigateur. Sous WSL, `file:///home/…` ne mène nulle part
    dans un navigateur Windows : c'est `file://wsl.localhost/Ubuntu/home/…` (essais du 22/12 : aucun lien ne lui
    avait été donné)."""
    u = urlparse(url)
    if u.scheme != "file" or environnement(env) != "wsl":
        return url
    w = chemin_windows(unquote(u.path))
    if not w:
        return url
    w = w.replace("\\", "/")
    return "file:" + ("" if w.startswith("//") else "///") + quote(w, safe="/:$")


def _par_windows(cible: str) -> bool:
    """Demande à Windows d'ouvrir `cible` (fichier ou adresse). `explorer.exe` rend 1 même quand il a ouvert : seul
    son absence (ou un refus de lancement) compte comme un échec."""
    for outil in ("wslview", "explorer.exe"):
        exe = shutil.which(outil) or ("/mnt/c/Windows/explorer.exe" if outil == "explorer.exe"
                                      and Path("/mnt/c/Windows/explorer.exe").is_file() else None)
        if not exe:
            continue
        try:
            subprocess.run([exe, cible], capture_output=True, timeout=20)
            return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def montrer(url: str, env: dict | None = None) -> tuple[bool, str]:
    ou = environnement(env)
    if ou == "wsl":
        u = urlparse(url)
        cible = url
        if u.scheme == "file":
            cible = chemin_windows(unquote(u.path)) or ""
        if cible and _par_windows(cible):
            return True, ("→ j'ai demandé à Windows de l'ouvrir dans ton navigateur. Tu la vois ? (oui ou non suffit)"
                          + (f"\n   sinon, son lien : {adresse(url, env)}\n   (ou, dans l'Explorateur de fichiers : {cible})"
                             if cible != url else ""))
        return False, ("→ je n'ai pas pu l'ouvrir depuis Ubuntu. Un seul geste : dans l'Explorateur de fichiers de "
                       "Windows, colle cette adresse dans la barre du haut : " + (cible or url))
    if ou == "sans-ecran":
        return False, "→ pas d'écran ici : rien ne s'est ouvert. L'essentiel de la page est dit dans la conversation."
    try:
        ok = bool(webbrowser.open(url))
    except Exception:                                    # pas de navigateur : l'adresse est déjà affichée
        ok = False
    if ok:
        return True, "→ elle s'ouvre dans ton navigateur ; sinon, copie l'adresse ci-dessus dans sa barre d'adresse"
    return False, "→ rien ne s'est ouvert : copie l'adresse ci-dessus dans la barre d'adresse de ton navigateur"
