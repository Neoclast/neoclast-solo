"""La grille de tri posée au premier besoin (P3 = F16 du premier contact, 02/12/2026) : Radar, Atout et `scoring`
lisent `00-boussole/criteres.md` et `00-boussole/fiche-offre.md`, que rien ne créait ; le premier tri se faisait sans
grille ni format de carte. `solo criteres` pose ce qui manque, à partir des réponses d'installation (mot pour mot),
et ne touche jamais une grille qui existe : elle est à l'utilisateur."""
from __future__ import annotations

import re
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


# Une seule source pour chaque chiffre de tri (C-057 d4, 16/12/2026) : le plancher CDI se lit dans le bloc `seuils` de
# `00-boussole/criteres.md` ; sans ce bloc (une instance d'avant), la valeur de `config/jobs.yml` reste lue (F9 tient).
SEUILS = re.compile(r"```ya?ml\s*\n(seuils:.*?)```", re.S)


def seuils(racine: Path) -> dict:
    try:
        m = SEUILS.search((racine / CRITERES).read_text(encoding="utf-8"))
        d = (yaml.safe_load(m.group(1)) or {}).get("seuils") if m else None
    except (OSError, yaml.YAMLError):
        return {}
    return d if isinstance(d, dict) else {}


def deux_sources(racine: Path) -> str:
    """C-069 G (17/12) : la grille fait foi, mais une ligne `cdi_salaire_min` restée dans `config/jobs.yml` laisse deux
    sources. Le démarrage le dit une fois par session, jusqu'au retrait de la ligne, sur le oui de l'utilisateur."""
    s = seuils(racine)
    try:
        ancien = ((yaml.safe_load((racine / "config/jobs.yml").read_text(encoding="utf-8")) or {}).get("passe_mecanique")
                  or {}).get("cdi_salaire_min")
    except (OSError, yaml.YAMLError, AttributeError):
        return ""
    if "cdi_salaire_min" not in s or ancien is None:
        return ""
    ecart = "" if ancien == s["cdi_salaire_min"] else f" (elle dit {ancien}, la grille dit {s['cdi_salaire_min']})"
    return (f"🧹 DEUX SOURCES — le plancher CDI se lit dans la grille (`{CRITERES}`, bloc `seuils`) ; `config/jobs.yml` "
            f"porte encore `cdi_salaire_min`{ecart}. Propose de retirer cette ligne (sur son oui) : une seule source.")


def regles(racine: Path, base: dict) -> dict:
    """Les règles de la passe mécanique, complétées : le plancher CDI de la grille, et les outils « pas mon métier »
    validés de l'inventaire, écartés au titre (C-057 d11)."""
    out = dict(base)
    s = seuils(racine)
    if "cdi_salaire_min" in s and (s["cdi_salaire_min"] is None or isinstance(s["cdi_salaire_min"], int)):
        out["cdi_salaire_min"] = s["cdi_salaire_min"]
    try:
        import inventaire
        hors = inventaire.hors_sujet(racine)
    except Exception:                                       # le tri ne tombe jamais pour l'inventaire
        hors = []
    if hors:
        out["titres_hors_sujet"] = list(out.get("titres_hors_sujet") or []) + [x for x in hors if x not in (out.get("titres_hors_sujet") or [])]
    return out
