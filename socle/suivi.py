"""Le suivi git d'une entrée de la zone personnelle (27/11/2026, contribution C-005 : les fichiers d'un skill inscrit
restaient hors git). Lecture locale seulement (`git status`) : rien n'est envoyé ni commité ici — la ligne rendue dit à
l'assistant de commiter lui-même, sans geste de l'utilisateur. À part de perso.py, qui ne lance aucune commande."""
from __future__ import annotations

from pathlib import Path


def ligne(racine: Path, e: dict, registre: str = "config/perso.yml") -> str:
    """La ligne qui dit à l'assistant de commiter ce qu'il vient d'inscrire (ou que tout est déjà suivi)."""
    import subprocess
    chemins = [str(e["chemin"]).rstrip("/"), registre]
    if (racine / ".agents/skills" / Path(e["chemin"]).name).is_symlink():
        chemins.append(f".agents/skills/{Path(e['chemin']).name}")
    try:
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
