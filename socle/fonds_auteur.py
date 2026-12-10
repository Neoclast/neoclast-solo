"""Qui parle dans une fiche, et dans quel état elle est — pour `fonds pour` (séparé de `fonds.py` pour tenir son gel
de taille, lot B, FB-7, 01/12/2026).

État : « reçu » (testé en premier : un reçu qui porte un `envoye_le` égaré reste un reçu — Rex, FB-7 (3)) · « envoyé »
(avec sa preuve) · « envoyé (sans preuve) » · « brouillon » · rien.
Auteur : le champ déclaré ; à défaut, l'utilisateur pour ce qui vit dans son dossier ou ce qu'il a envoyé avec preuve
(essai T5, S11). Un message reçu n'est JAMAIS de l'utilisateur : seul son `de` compte, et un `de` vide laisse l'auteur
vide (Rex, FB-7 (2)).
"""
from __future__ import annotations

from pathlib import Path

import echange_recu
import frontmatter
from fonds_net import champ as _champ, net as _net
import instance

ENVOYES = {"envoye", "envoyee", "publie", "publiee", "sent"}
BROUILLONS = {"brouillon", "draft", "a-relire"}
RECUS = {"recu", "recue", "received"}


def recu(fm: dict) -> bool:
    """Un message reçu, par son statut OU son type d'échange (S48 : une seule définition, celle d'echange_recu)."""
    return any(frontmatter.ancre(_champ(fm, k)) in RECUS for k in ("statut", "status", "type_echange"))


PREUVES_VIDES = {"oui", "yes", "true", "ok", "x", "fait", "envoye"}


def _preuve(fm: dict) -> bool:
    """Une preuve dit OÙ l'envoi se constate (fil, accusé, écran) : une date ou un « oui » ne prouve rien (S37)."""
    v = _champ(fm, "preuve")
    return len(v.strip()) >= 4 and frontmatter.ancre(v) not in PREUVES_VIDES


def etat_fiche(fm: dict) -> str:
    statut = frontmatter.ancre(_champ(fm, "statut", "status"))
    if recu(fm):
        return "reçu"
    if statut in ENVOYES or fm.get("envoye") or fm.get("envoye_le"):
        return "envoyé" if _preuve(fm) else "envoyé (sans preuve)"
    if statut in BROUILLONS:
        return "brouillon"
    return ""


def _auteur(fm: dict, cles=("auteur", "de", "par", "author", "from")) -> str:
    for k in cles:
        v = fm.get(k)
        if isinstance(v, str) and _net(v).strip():
            return _net(v).strip()[:80]
    return ""


_PROTAGONISTE: dict = {}


def _protagoniste(racine: Path) -> tuple[str, str]:
    """(prénom, dossier) de l'utilisateur, ou ("", "") si l'instance ne les dit pas. Lu une fois tant que
    `config/instance.yml` ne change pas (S51 : il était relu deux fois par section)."""
    try:
        cle = (str(racine), (racine / "config/instance.yml").stat().st_mtime_ns)
    except OSError:
        cle = (str(racine), None)
    if cle not in _PROTAGONISTE:
        _PROTAGONISTE.clear()
        _PROTAGONISTE[cle] = _lire_protagoniste(racine)
    return _PROTAGONISTE[cle]


def _lire_protagoniste(racine: Path) -> tuple[str, str]:
    try:
        inst = instance.lire(racine / "config/instance.yml")
        prenom = str((inst.get("protagoniste") or {}).get("prenom") or "")
        return prenom, instance.dossier(racine) if prenom else ""
    except (OSError, KeyError, TypeError, instance.InstanceIncomplete):
        return "", ""


def auteur_de(racine: Path, rel: str, fm: dict) -> str:
    if recu(fm):
        de = _auteur(fm, ("de", "from"))
        prenom, dossier = _protagoniste(racine)
        # S30 : un reçu écrit à la main au nom de l'utilisateur n'est la parole de personne (fiche new le refuse déjà)
        return "" if de and echange_recu.de_utilisateur(racine, de, prenom, dossier) else de
    a = _auteur(fm)
    if a:
        return a
    prenom, dossier = _protagoniste(racine)
    # « envoyé » avec sa preuve seulement : un fichier de tiers marqué envoyé sans preuve n'est la parole de personne
    # (sécurisation du 30/11, S11 — décision du 30/11)
    if prenom and ((dossier and rel.startswith(dossier.rstrip("/") + "/")) or etat_fiche(fm) == "envoyé"):
        return prenom
    return ""
