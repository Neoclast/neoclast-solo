#!/usr/bin/env python3
"""Les clés d'API : un seul point de lecture pour tout le moteur (secrets 100 % locaux, 20/11/2026).

Ordre de lecture : l'environnement d'abord (ce que Doppler injecte avec `doppler run -- …`, en option), puis le
fichier `.env.local` à la racine de l'instance. Aucun service extérieur n'est obligatoire.

Le fichier se lit ligne à ligne, `NOM=valeur` : rien n'est exécuté ni interprété (pas d'expansion `$`, pas de
`source`). Il est refusé s'il est lisible par d'autres que toi (`chmod 600 .env.local`), s'il pointe hors de
l'instance, ou si l'instance est un dépôt git qui ne l'ignore pas. Une valeur n'est jamais affichée, jamais écrite
ailleurs, jamais posée dans l'environnement d'un sous-processus : elle va à l'appel qui en a besoin, et nulle part
ailleurs. Seule exception, un serveur qui ne sait lire ses clés QUE dans son environnement (le connecteur Google,
`connecteur_google.py`, 25/11/2026) : le lanceur se remplace par lui (`exec`), les clés ne vivent que dans ce processus. Les messages citent le nom de la variable et le fichier, jamais la valeur.

Sans dépendance (bibliothèque standard seule) : extractible tel quel dans un paquet.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

FICHIER = ".env.local"
NOM = re.compile(r"[A-Z][A-Z0-9_]*")
IGNORES = (".env*", ".env.local", ".env.*", "*.local", ".env*.local")


class CleRefusee(ValueError):
    pass


def ou_la_poser(nom: str) -> str:
    """La phrase qui dit où poser une clé : la même partout (commandes, gestes de compte, refus)."""
    return (f"pose `{nom}=…` dans `{FICHIER}` à la racine de ton instance (ignoré par git, `chmod 600 {FICHIER}`), "
            f"ou dans l'environnement (Doppler en option : `doppler run -- …`) — jamais dans une fiche ni dans config/")


def _ignore_par_git(racine: Path) -> bool:
    g = racine / ".gitignore"
    if not g.is_file():
        return False
    lignes = {x.strip() for x in g.read_text(encoding="utf-8").splitlines()}
    return any(m in lignes or "/" + m in lignes for m in IGNORES)


def lire_fichier(racine: Path) -> dict[str, str]:
    """Les clés de `.env.local` ; un fichier absent rend {}. Refus (CleRefusee) si le fichier n'est pas sûr."""
    p = racine / FICHIER
    if not p.exists() and not p.is_symlink():
        return {}
    if p.is_symlink() and not p.resolve().is_relative_to(racine.resolve()):
        raise CleRefusee(f"{FICHIER} pointe hors de l'instance : remplace le lien par le fichier lui-même")
    if not p.is_file():
        raise CleRefusee(f"{FICHIER} n'est pas un fichier")
    if os.name == "posix" and p.stat().st_mode & 0o077:
        raise CleRefusee(f"{FICHIER} est lisible par d'autres que toi : `chmod 600 {FICHIER}`, puis relance")
    if (racine / ".git").exists() and not _ignore_par_git(racine):
        raise CleRefusee(f"{FICHIER} n'est pas ignoré par git : ajoute `.env*` à `.gitignore` avant d'y poser une clé")
    out: dict[str, str] = {}
    for brut in p.read_text(encoding="utf-8").splitlines():
        ligne = brut.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        if ligne.startswith("export "):
            ligne = ligne[len("export "):].lstrip()
        nom, valeur = (x.strip() for x in ligne.split("=", 1))
        if not NOM.fullmatch(nom):
            continue
        if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "\"'":
            valeur = valeur[1:-1]
        out[nom] = valeur
    return out


def cle(nom: str, racine: Path) -> str | None:
    """La clé `nom` : l'environnement, sinon `.env.local` de l'instance, sinon None. Jamais un nom hors `[A-Z0-9_]`."""
    if not NOM.fullmatch(nom or ""):
        raise CleRefusee(f"nom de clé {nom!r} : majuscules, chiffres et _")
    v = os.environ.get(nom)
    if v:
        return v
    return lire_fichier(racine).get(nom) or None
