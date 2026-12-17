"""La page des canevas en quatre étages, et « 🧰 Mes skills » (retour d'une instance, C-069 § 4, solo v0.1.7 lot 6).

Le fondateur, le 17/12 : « il faut savoir différencier sur cette page Canvas les branches, les savoirs, les projets et
les skills, tout en comprenant que les skills, même s'ils ont aussi des matrices Canvas, ils viennent se greffer au
Canvas des projets » ; « là, c'est un gros fourre-tout ».
- Étages : branche (un domaine de vie ; l'assistant n'en est pas une) › savoir › projet. Un canevas qui porte
  `skill:` n'est jamais dans la grille des projets : il est sur « Mes skills », branché sur les lignes de projets qui
  le citent (`execute: skill:<nom>`). Un canevas `nature: moyen` (contenu, médias, fabrique) sert plusieurs projets
  (ses `relie` de sens `sert`) : il est aussi sur « Mes skills », dans son groupe. Le canevas de l'assistant
  (`hors_boussole: assistant` sans `skill:`) est en tête.
- « Venus de Solo » : le moteur a un skill ou une commande de ce nom ; sinon « à moi » ; ni l'un ni l'autre dans
  l'instance → ❔ introuvable, montré, jamais caché. Aucun skill perdu : chaque canevas `skill:` a sa fiche.
"""
from __future__ import annotations

from pathlib import Path

NATURES = ("moyen",)


def sorte(c: dict) -> str:
    if c.get("exemple"):
        return "exemple"
    if c.get("skill"):
        return "skill"
    if c.get("nature") == "moyen":
        return "moyen"
    if c.get("hors_boussole") == "assistant":
        return "assistant"
    return "projet"


def origine(racine: Path, moteur: Path, nom: str) -> str:
    if (moteur / ".claude/skills" / nom / "SKILL.md").is_file() or (moteur / ".claude/commands" / f"{nom}.md").is_file():
        return "solo"
    if (racine / ".claude/skills" / nom / "SKILL.md").is_file() or (racine / ".claude/commands" / f"{nom}.md").is_file():
        return "moi"
    return "introuvable"


def fil(c: dict, titres: dict, noms: dict) -> list[str]:
    """Le fil d'Ariane d'un canevas : Branche › Savoir… › Projet ; « Mes skills › … » hors de la grille."""
    if c["sorte"] in ("skill", "moyen", "assistant"):
        return ["Mes skills", c.get("skill") or c["nom"]]
    if c["sorte"] == "exemple":
        return ["Exemple", c["projet_nom"]]
    return [titres.get(c["branche"], c["branche"]), *[noms.get(a, a) for a in reversed(c.get("ancetres") or [])],
            c["projet_nom"]]


def page(racine: Path, moteur: Path, tous: list[dict], titres: dict, noms: dict) -> dict:
    """Pose `sorte` et `fil` sur chaque canevas ; rend les fiches de « Mes skills »."""
    for c in tous:
        c["sorte"] = sorte(c)
        c["fil"] = fil(c, titres, noms)
    projets = [c for c in tous if c["sorte"] == "projet"]
    branche = {}                                           # skill → les lignes de projets qui le citent
    for c in projets:
        for case, lignes in (c.get("cases") or {}).items():
            for i, x in enumerate(lignes):
                ex = str(x.get("execute") or "")
                if ex.startswith("skill:"):
                    branche.setdefault(ex[6:], []).append({"canevas": c["id"], "projet": c["projet_nom"], "case": case,
                                                           "ligne": f"{case}:{i}", "texte": x.get("texte", "")})
    fiches = []
    for c in tous:
        if c["sorte"] == "skill":
            nom = str(c["skill"])
            fiches.append({"canevas": c["id"], "skill": nom, "nom": c["nom"], "origine": origine(racine, moteur, nom),
                           "branche_sur": branche.get(nom, [])})
    par_id = {c["id"]: c for c in tous}
    moyens = [{"canevas": c["id"], "nom": c["nom"],
               "sert": [{"canevas": r["canevas"], "projet": par_id[r["canevas"]]["projet_nom"]}
                        for r in c.get("relie") or [] if r.get("sens") == "sert" and r.get("canevas") in par_id]}
              for c in tous if c["sorte"] == "moyen"]
    return {"assistant": [{"canevas": c["id"], "nom": c["nom"]} for c in tous if c["sorte"] == "assistant"],
            "solo": sorted((f for f in fiches if f["origine"] == "solo"), key=lambda f: f["skill"]),
            "moi": sorted((f for f in fiches if f["origine"] != "solo"), key=lambda f: f["skill"]),
            "moyens": moyens}
