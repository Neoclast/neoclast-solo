"""Le suivi git d'une entrée de la zone personnelle (27/11/2026, contribution C-005 : les fichiers d'un skill inscrit
restaient hors git). Lecture locale seulement (`git status`) : rien n'est envoyé ni commité ici — la ligne rendue dit à
l'assistant de commiter lui-même, sans geste de l'utilisateur. À part de perso.py, qui ne lance aucune commande."""
from __future__ import annotations

from pathlib import Path


def ligne(racine: Path, e: dict, registre: str = "config/perso.yml") -> str:
    """La ligne qui dit à l'assistant de commiter ce qu'il vient d'inscrire (ou que tout est déjà suivi)."""
    import subprocess
    chemins = [str(e["chemin"]).rstrip("/"), registre]
    agents = f".agents/skills/{Path(e['chemin']).name}"
    try:
        if (racine / agents).is_symlink() and subprocess.run(["git", "-C", str(racine), "check-ignore", "-q", agents],
                                                             capture_output=True, timeout=30).returncode != 0:
            chemins.append(agents)                      # C-063 C : seulement s'il n'est pas ignoré (sinon `git add` échoue)
        r = subprocess.run(["git", "-C", str(racine), "status", "--porcelain", "--", *chemins],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "→ suivi : instance hors git, rien à commiter."
    if r.returncode != 0:
        return "→ suivi : instance hors git, rien à commiter."
    if not r.stdout.strip():
        return "→ suivi : déjà commité."
    return ("→ suivi : commite-le maintenant toi-même (rien à demander) : git add " + " ".join(chemins)
            + f" && git commit -m \"perso : {Path(e['chemin']).name}\"")


def commiter(racine: Path, e: dict, registre: str = "config/perso.yml") -> str:
    """C-063 E (v0.1.7) : le commit de ce qui vient d'être posé et inscrit, par les chemins nommés de `ligne` (rien
    d'autre n'entre). Local seulement : rien ne part."""
    import subprocess
    l = ligne(racine, e, registre)
    if "git add " not in l:
        return l
    chemins = l.split("git add ", 1)[1].split(" && ", 1)[0].split()
    try:
        r = subprocess.run(["git", "-C", str(racine), "add", "--", *chemins], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            r = subprocess.run(["git", "-C", str(racine), "commit", "-q", "-m", f"perso : {Path(e['chemin']).name}", "--",
                                *chemins], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as x:
        return f"⚠️ commit impossible ({x}) — {l}"
    return "✅ commité (chemins nommés)" if r.returncode == 0 else f"⚠️ commit refusé ({r.stderr.strip()[:200]}) — {l}"
