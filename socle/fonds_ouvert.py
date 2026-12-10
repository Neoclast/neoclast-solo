"""Ce qu'un fichier dit lui-même ouvert (lot B, FB-4, 01/12/2026) — séparé de `fonds.py` pour tenir son gel de taille.

Cause (carnet L9) : l'instance marquait déjà « à confirmer » sous plusieurs formes — une section, un mot dans un champ
de fiche, une note dans un exemple — que `fonds pour` rendait comme du texte ordinaire ; seules les affirmations
posées par le geste `marquer` portaient un état. Désormais chaque passage rend aussi ses marques écrites : la ligne
qui dit « à confirmer », « à vérifier » (marque, pas verbe : « apprendre à vérifier ce que… » n'en est pas une),
« non vérifié », « non recoupé », « non confirmé », et les champs de la fiche qui le disent. Le modèle les lit comme
des marques : ce passage ne fait pas foi sur ce point.
"""
from __future__ import annotations

import re

from fonds_net import plat as _plat, une_ligne as _net

MAX = 3
LONGUEUR = 140
MARQUE = re.compile(
    r"\ba\s+confirmer\b"
    r"|\ba\s+verifier\b(?!\s+(?:ce|ces|cette|cet|un|une|le|la|les|si|que|qu|leur|leurs|son|sa|ses|l|d|des|du|en|tout)\b)"
    r"|\b(?:non|pas)\s+(?:encore\s+)?(?:verifiee?s?|recoupee?s?|confirmee?s?)\b")


def releve(texte: str, fm: dict | None = None) -> list[str]:
    """Jusqu'à MAX marques : `champ <nom>` pour un champ de fiche, sinon la ligne qui porte la marque (abrégée)."""
    out = []
    for k, v in (fm or {}).items():
        if isinstance(k, str) and isinstance(v, str) and (m := MARQUE.search(_plat(v := _net(v)))):
            out.append(f"champ {_net(k)[:40]} : {_autour(v, m)}")
    for ligne in texte.splitlines():
        if m := MARQUE.search(_plat(ligne := _net(ligne))):
            out.append(_autour(ligne, m))
    return out[:MAX]


def _autour(ligne: str, m: re.Match) -> str:
    """La marque et son contexte, dans LONGUEUR signes (la ligne aplatie garde les positions : NFKD retire les accents
    combinants, d'où un recalage par la longueur aplatie de chaque préfixe)."""
    debut, plat = len(ligne), 0         # une passe, caractère par caractère (S32 : l'ancien calcul était quadratique)
    for i, c in enumerate(ligne):
        if plat >= m.start():
            debut = i
            break
        plat += len(_plat(c))
    a = max(0, debut - 60)
    extrait = ligne[a:a + LONGUEUR].strip(" #*-|>")
    return ("…" if a else "") + extrait + ("…" if a + LONGUEUR < len(ligne) else "")
