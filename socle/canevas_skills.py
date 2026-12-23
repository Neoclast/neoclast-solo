"""La page des canevas en quatre étages, et « 🧰 Ma boîte à outils » (retour d'une instance, C-069 § 4, solo v0.1.7 lot 6).

Le fondateur, le 17/12 : « il faut savoir différencier sur cette page Canvas les branches, les savoirs, les projets et
les skills, tout en comprenant que les skills, même s'ils ont aussi des matrices Canvas, ils viennent se greffer au
Canvas des projets » ; « là, c'est un gros fourre-tout ».
- Étages : branche (un domaine de vie ; l'assistant n'en est pas une) › savoir › projet. Un canevas qui porte
  `skill:` n'est jamais dans la grille des projets : il est sur « Ma boîte à outils », branché sur les lignes de projets qui
  le citent (`execute: skill:<nom>`). Un canevas `nature: moyen` (contenu, médias, fabrique) sert plusieurs projets
  (ses `relie` de sens `sert`) : il est aussi sur « Ma boîte à outils », dans son groupe. Le canevas de l'assistant
  (`hors_boussole: assistant` sans `skill:`) est en tête.
- « Venus de Solo » : le moteur a un skill ou une commande de ce nom ; sinon « à moi » ; ni l'un ni l'autre dans
  l'instance → ❔ introuvable, montré, jamais caché. Aucun skill perdu : chaque canevas `skill:` a sa fiche.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontmatter  # noqa: E402
import progres  # noqa: E402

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
    """Le fil d'Ariane d'un canevas : Branche › Savoir… › Projet ; « Ma boîte à outils › … » hors de la grille."""
    if c["sorte"] in ("skill", "moyen", "assistant"):
        return ["Ma boîte à outils", c.get("skill") or c["nom"]]
    if c["sorte"] == "exemple":
        return ["Exemple", c["projet_nom"]]
    return [titres.get(c["branche"], c["branche"]), *[noms.get(a, a) for a in reversed(c.get("ancetres") or [])],
            c["projet_nom"]]


def page(racine: Path, moteur: Path, tous: list[dict], titres: dict, noms: dict, partage: bool = False) -> dict:
    """Pose `sorte` et `fil` sur chaque canevas ; rend les fiches de « Ma boîte à outils »."""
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
                           "branche_sur": branche.get(nom, []),
                           "progres": None if partage else progres.resume(racine, nom)})   # lot 2 : jamais sur --partage
    fiches += [{"canevas": None, "skill": nom, "nom": nom, "origine": origine(racine, moteur, nom), "sans_canevas": True,
                "branche_sur": branche.get(nom, []), "progres": None if partage else progres.resume(racine, nom)}
               for nom in cites_sans_canevas([c for c in tous if c["sorte"] in ("projet", "skill")])]   # C-078 A
    par_id = {c["id"]: c for c in tous}
    moyens = [{"canevas": c["id"], "nom": c["nom"],
               "sert": [{"canevas": r["canevas"], "projet": par_id[r["canevas"]]["projet_nom"]}
                        for r in c.get("relie") or [] if r.get("sens") == "sert" and r.get("canevas") in par_id]}
              for c in tous if c["sorte"] == "moyen"]
    return {"assistant": [{"canevas": c["id"], "nom": c["nom"]} for c in tous if c["sorte"] == "assistant"],
            "solo": sorted((f for f in fiches if f["origine"] == "solo"), key=lambda f: f["skill"]),
            "moi": sorted((f for f in fiches if f["origine"] != "solo"), key=lambda f: f["skill"]),
            "moyens": moyens}


def cites_sans_canevas(tous: list[dict]) -> list[str]:
    """C-077, C-078 A (19/12/2026) : les skills cités par une ligne (`execute: skill:<nom>`) qui n'ont pas de canevas."""
    ont = {str(c["skill"]) for c in tous if c.get("skill")}
    cites = {str(x.get("execute"))[6:] for c in tous if not c.get("skill") for lignes in (c.get("cases") or {}).values()
             for x in lignes if str(x.get("execute") or "").startswith("skill:")}
    return sorted(cites - ont - {"a-creer"})               # 23/12 : le premier skill en attente n'est pas un oubli


def rattaches(racine: Path) -> set[str]:
    """Les skills de l'utilisateur déjà rattachés à un canevas par leur inscription (`perso inscrire --canevas`, lu dans
    config/perso.yml). 22/12 : après ce rattachement, `canevas check` disait encore « skill cité sans canevas » et
    renvoyait vers `canevas defaut`, qui aurait créé un second canevas pour un skill qui a déjà le sien."""
    import yaml
    try:
        entrees = (yaml.safe_load((racine / "config/perso.yml").read_text(encoding="utf-8")) or {}).get("perso") or []
    except (OSError, yaml.YAMLError, AttributeError):
        return set()
    return {Path(str(e.get("chemin") or "").rstrip("/")).name for e in entrees
            if isinstance(e, dict) and str(e.get("canevas") or "").strip() not in ("", "non")}


def description(racine: Path, moteur: Path, nom: str) -> str:
    """La `description:` d'une commande ou d'un skill (l'instance d'abord, puis le moteur), sa première phrase."""
    for base in (racine, moteur):
        for p in (base / ".claude/skills" / nom / "SKILL.md", base / ".claude/commands" / f"{nom}.md"):
            if p.is_file():
                try:
                    d = str(frontmatter.lire_brut(p)[0].get("description") or "").strip()
                except frontmatter.Illisible:                # un en-tête illisible : la description manque, pas la page
                    d = ""
                if d:
                    return re.split(r"(?<=[.!?])\s|\s—\s", d, maxsplit=1)[0][:240]
    return ""


def defaut(racine: Path, moteur: Path, nom: str) -> dict:
    """Le canevas par défaut d'un skill ou d'une commande : anonyme, générique, sa case centrale en `proposition`
    (tirée de sa description), le reste en trous à combler. L'utilisateur accepte ou retouche ; rien sans son oui."""
    d = description(racine, moteur, nom)
    if not d:
        raise ValueError(f"{nom} : ni skill ni commande de ce nom (ou sans description), dans ton assistant ni dans Solo")
    return {"projet": nom, "nom": nom.replace("-", " ").capitalize(), "hors_boussole": "assistant", "skill": nom,
            "cases": {"apporte": [{"texte": d, "origine": "proposition"}]}}
