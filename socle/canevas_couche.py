"""La couche d'une instance sur la page des canevas (C-074 A, solo v0.1.9 lot 5).

Le cas réel (17/12/2026) : une instance ajoutait à la fin de la page du moteur un script qui créait ses propres
sections ; la page du moteur a pris les mêmes (`#liaisons`, `#pitchs`), et l'assemblage a eu des ids en double et des
sections montrées deux fois. Désormais la couche se déclare : `canevas/_couche.html`, jointe par `canevas page` avant
`</body>` (jamais dans la page à partager), et elle s'accroche à ce que la page lui offre, sans créer de section :

- un conteneur vide après chaque section : `#instance-apres-<section>` (pourquoi, mes-skills, canevas, liaisons,
  pitchs, okr, plus-tard) ;
- après chaque affichage, `window.canevasAffiche` = {choix, canevas, skills} et l'événement `canevas:affiche` sur
  `document` (la couche lit le premier à son chargement, puis écoute le second).

Un id de la couche que la page porte déjà est un refus, et le refus les nomme. Ses scripts sont autorisés un par un
par leur empreinte dans la CSP de la page locale ; un script qui charge une ressource (`src=`) est refusé.
"""
from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

COUCHE = Path("canevas/_couche.html")
ID = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""")
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)


def ids(texte: str) -> set[str]:
    return set(ID.findall(texte))


def joindre(racine: Path, page: str, partage: bool, refus: type[Exception]) -> tuple[str, list[str]]:
    """(la page avec la couche jointe, les empreintes de ses scripts) ; la page telle quelle sans couche ou en partage."""
    f = racine / COUCHE
    if partage or not f.is_file():
        return page, []
    couche = f.read_text(encoding="utf-8")
    repris = sorted(ids(couche) & ids(page))
    if repris:
        raise refus(f"{COUCHE} reprend des ids de la page ({', '.join(repris)}) : la page n'est pas fabriquée. "
                    "Accroche-toi à `#instance-apres-<section>` ou à l'événement `canevas:affiche` (skill `canevas`)")
    scripts = SCRIPT.findall(couche)
    if any(re.search(r"\bsrc\s*=", attributs, re.I) for attributs, _ in scripts):
        raise refus(f"{COUCHE} : un script qui charge une ressource (`src=`) n'est pas joint ; écris-le dans la couche")
    empreintes = ["'sha256-" + base64.b64encode(hashlib.sha256(corps.encode("utf-8")).digest()).decode() + "'"
                  for _, corps in scripts]
    return page.replace("</body>", f"<!-- la couche de l'instance ({COUCHE}) -->\n{couche}\n</body>", 1), empreintes
