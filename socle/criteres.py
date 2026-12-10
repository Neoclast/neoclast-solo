"""La grille de tri posée au premier besoin (P3 = F16 du premier contact, 02/12/2026) : Radar, Atout et `scoring`
lisent `00-boussole/criteres.md` et `00-boussole/fiche-offre.md`, que rien ne créait ; le premier tri se faisait sans
grille ni format de carte. `solo criteres` pose ce qui manque, à partir des réponses d'installation (mot pour mot),
et ne touche jamais une grille qui existe : elle est à l'utilisateur."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402

MOTEUR = Path(__file__).resolve().parents[1]
CRITERES, FICHE = Path("00-boussole/criteres.md"), Path("00-boussole/fiche-offre.md")


def _mots(x) -> str:
    return " ".join(str(x or "").split()) or "à préciser"


def poser(racine: Path, aujourd: date | None = None) -> list[str]:
    """Les chemins posés (vide si tout existait déjà)."""
    try:
        rep = yaml.safe_load((racine / "00-boussole/reponses-installation.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        rep = {}
    poses = []
    if not (racine / CRITERES).exists():
        texte = (MOTEUR / "templates/criteres.md").read_text(encoding="utf-8")
        texte = (texte.replace("{date}", (aujourd or date.today()).strftime("%d/%m/%Y"))
                 .replace("{recherche}", _mots(rep.get("recherche"))).replace("{offre}", _mots(rep.get("offre"))))
        (racine / CRITERES).parent.mkdir(parents=True, exist_ok=True)
        (racine / CRITERES).write_text(texte, encoding="utf-8")
        poses.append(str(CRITERES))
    if not (racine / FICHE).exists():
        (racine / FICHE).write_text((MOTEUR / "templates/fiche-offre.md").read_text(encoding="utf-8"), encoding="utf-8")
        poses.append(str(FICHE))
    return poses


def main() -> int:
    racine = instance.racine()
    if not (racine / "config/instance.yml").is_file():
        print("⛔ `criteres` se lance depuis une instance (config/instance.yml introuvable)")
        return 1
    poses = poser(racine)
    print(f"✅ posé : {', '.join(poses)} (à préciser avec l'utilisateur, ligne par ligne)" if poses
          else "✅ grille déjà là : rien n'est touché")
    return 0


if __name__ == "__main__":
    sys.exit(main())
