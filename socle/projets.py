"""Le projet d'un e-mail (18/11/2026, « vos e-mails classés par projet ») — sans LLM, depuis les fiches des ventures.

Une venture déclare dans son frontmatter `courrier: "exemple.fr, atelier-lou"` : des domaines (l'expéditeur en vient,
sous-domaines compris) et des mots-clés (dans l'objet, mot entier, sans casse). Le premier projet qui correspond
gagne, dans l'ordre alphabétique des ventures ; aucun ne correspond → pas de projet (jamais deviné).
"""
from __future__ import annotations

import re
from pathlib import Path


def _frontmatter(texte: str) -> str:
    return texte.split("---", 2)[1] if texte.startswith("---") else ""


def regles_projets(racine: Path) -> list[tuple[str, set[str], list[str]]]:
    out = []
    for f in sorted((racine / "20-ventures").glob("*/_fiche.md")):
        tete = _frontmatter(f.read_text(encoding="utf-8"))
        m = re.search(r"(?m)^courrier:\s*(.+)$", tete)
        if not m:
            continue
        brut = m.group(1).strip().strip("[]\"'")
        termes = [t.strip().strip("\"'").lower() for t in brut.split(",") if t.strip().strip("\"'")]
        domaines = {t.lstrip("@") for t in termes if "." in t and " " not in t}
        mots = [t for t in termes if t.lstrip("@") not in domaines]
        if domaines or mots:
            out.append((f.parent.name, domaines, mots))
    return out


def projet_de(de: str, objet: str, regles: list[tuple[str, set[str], list[str]]]) -> str:
    adresse = (re.search(r"<([^>]+)>", de or "") or re.search(r"(\S+@\S+)", de or ""))
    dom = adresse.group(1).split("@")[-1].lower().strip(">") if adresse else ""
    obj = (objet or "").lower()
    for slug, domaines, mots in regles:
        if dom and any(dom == d or dom.endswith("." + d) for d in domaines):
            return slug
        if any(re.search(rf"(?<![\w-]){re.escape(m)}(?![\w-])", obj) for m in mots):
            return slug
    return ""
