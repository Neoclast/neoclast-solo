#!/usr/bin/env python3
"""Les fiches à frontmatter (un bloc YAML entre deux `---`, puis le corps) et les lois `config/<nom>.yml` : une seule
façon de les lire et de les écrire pour les modules extractibles en paquet (vague /securiser-epic du 20/11/2026).

Une date YAML devient son texte AAAA-MM-JJ ; un bloc qui n'est pas un dictionnaire est refusé. La loi de l'instance
prime ; à défaut, celle des ressources du module (le moteur, ou le paquet qui l'embarque).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from pathlib import Path

import yaml


class Illisible(ValueError):
    pass


def fin_du_bloc(t: str, nom: str) -> int:
    """L'index du `\n---\n` qui ferme le frontmatter : un `---` seul sur sa ligne, jamais une sous-chaîne d'une valeur
    (« former des équipes --- » ou un `---` collé depuis du Markdown, sécurisation du 28/11/2026). Le seul découpage
    du socle : `tests/test_paquets.py` refuse qu'on le réécrive ailleurs."""
    if not t.startswith("---\n") or (fin := t.find("\n---\n", 3)) < 0:
        raise Illisible(f"{nom} : pas de frontmatter")
    return fin


def lire_brut(p: Path, etiquette: str | None = None, texte: str | None = None) -> tuple[dict, str]:
    """(frontmatter, corps) sans toucher aux types (une date YAML reste une date) ; tout ce qui empêche de le lire —
    bloc absent, YAML invalide, bloc qui n'est pas un dictionnaire — lève Illisible. `texte` relit un rendu avant de
    l'écrire (aller-retour contrôlé)."""
    nom = etiquette if etiquette is not None else p.name
    t = texte if texte is not None else p.read_text(encoding="utf-8")
    fin = fin_du_bloc(t, nom)
    try:
        fm = yaml.safe_load(t[4:fin]) or {}
    except yaml.YAMLError as e:
        raise Illisible(f"{nom} : frontmatter illisible ({type(e).__name__})")
    if not isinstance(fm, dict):
        raise Illisible(f"{nom} : frontmatter illisible (pas un dictionnaire)")
    return fm, t[fin + 5:]


def lire(p: Path, etiquette: str | None = None) -> tuple[dict, str]:
    """(frontmatter, corps). `etiquette` nomme le fichier dans les refus (son nom, par défaut). Un YAML invalide lève
    yaml.YAMLError, comme avant la mise en commun : chaque appelant l'attrape où il l'attrapait."""
    nom = etiquette if etiquette is not None else p.name
    t = p.read_text(encoding="utf-8")
    fin = fin_du_bloc(t, nom)
    fm = yaml.safe_load(t[4:fin]) or {}
    if not isinstance(fm, dict):
        raise Illisible(f"{nom} : frontmatter illisible (pas un dictionnaire)")
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in fm.items()}, t[fin + 5:]


def rendre(fm: dict, corps: str) -> str:
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + "---\n" + corps


def loi(racine: Path, nom: str, ressources: Path) -> dict:
    """`config/<nom>.yml` de l'instance ; à défaut, `<ressources>/config/<nom>.yml`."""
    p = racine / f"config/{nom}.yml"
    if not p.is_file():
        p = ressources / f"config/{nom}.yml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def ancre(titre: str) -> str:
    """L'ancre d'un titre de section, et le slug de `fiches.slugify` qui l'appelle : une seule règle, pour qu'un repère
    `chemin#ancre` se lise pareil par Promoter et par le fonds."""
    t = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower()[:60] or "sans-nom"


def sections(texte: str) -> dict[str, tuple[int, str]]:
    """{ancre: (ligne, texte de la section)} pour chaque titre #, ## ou ###, jusqu'au titre suivant de même niveau ou
    plus. Une seule lecture des sections du socle (Promoter, le fonds) — 30/11/2026, lot 3 de la boussole."""
    lignes, out = texte.splitlines(), {}
    for i, l in enumerate(lignes):
        m = re.match(r"^(#{1,3}) (.+)$", l)
        if not m:
            continue
        niveau, fin = len(m[1]), len(lignes)
        for j in range(i + 1, len(lignes)):
            n = re.match(r"^(#{1,6}) ", lignes[j])
            if n and len(n[1]) <= niveau:
                fin = j
                break
        out.setdefault(ancre(m[2]), (i + 1, "\n".join(lignes[i:fin]).strip()))
    return out
