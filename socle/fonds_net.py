"""Les petites règles de texte du fonds, à un seul endroit (S52, vague du lot B, 01/12/2026).

Avant : `_net` défini cinq fois sous deux sens, `_champ` deux fois, `_nom` deux fois, le repli Unicode recopié, et
`fonds_suivi` importait `fonds` pour en emprunter deux (import circulaire). Les modules du fonds importent d'ici ;
ce module n'importe aucun d'eux.

Deux sens de « net », qui ne se confondent pas :
- `net` : le texte d'un fichier tel qu'il est rendu au modèle — sans caractère de contrôle ni de format (séquences de
  terminal, retours chariot, directions d'écriture) : une ligne rendue ne peut pas en forger une autre (S12) ;
  `lignes=True` garde les sauts de ligne et les tabulations (un extrait sur plusieurs lignes).
- `une_ligne` : une valeur rendue dans une seule ligne (un sens de sigle, une marque relevée) — tout ce qui ne
  s'imprime pas devient une espace, les espaces se resserrent.
"""
from __future__ import annotations

import unicodedata
from datetime import date
from pathlib import Path


def net(texte: str, lignes: bool = False) -> str:
    garde = "\n\t" if lignes else ""
    return "".join(x for x in texte if x in garde or unicodedata.category(x) not in ("Cc", "Cf"))


def une_ligne(texte: str) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in texte).split())


def plat(texte: str) -> str:
    """Sans accent, en minuscules larges : la forme comparée par les recherches (mots, marques)."""
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().casefold()


def nom(n: str) -> str:
    """Un nom de dossier sous une seule forme (NFC, casefold) : APFS ne distingue ni la casse ni NFC/NFD."""
    return unicodedata.normalize("NFC", n).casefold()


def champ(fm: dict, *cles: str) -> str:
    """La première valeur scalaire du frontmatter parmi ces clés. Une liste ou un dictionnaire ne se convertit jamais
    en texte : un frontmatter à alias imbriqués (329 octets) ne bloque plus une recherche (S3)."""
    for k in cles:
        v = fm.get(k)
        if isinstance(v, (str, int, float, date)) and not isinstance(v, bool) and str(v).strip():
            return str(v)
    return ""


def cache(rel: str) -> bool:
    """Vrai si un élément du chemin est caché (`.trash/`, `.env.local`) : jamais lu, à aucune profondeur (S1)."""
    return any(p.startswith(".") for p in Path(rel).parts)
