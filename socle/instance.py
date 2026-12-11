#!/usr/bin/env python3
"""L'instance : les noms que le moteur ne contient pas (assistant, protagoniste, commande), lus dans `config/instance.yml`.

Sans dépendance (le suivi tourne avec le python3 du système) : le fichier est un YAML simple, clé: valeur sur deux
niveaux au plus, lu ici sans PyYAML. Une clé requise absente est une erreur, jamais un nom par défaut.
"""
from __future__ import annotations

import os
from pathlib import Path

MOTEUR = Path(__file__).resolve().parents[1]
REQUIS = ("assistant", "protagoniste.prenom", "cli")
# Le dossier des projets numériques (`passage` y crée `<nom>/CDC.md`, le Product Builder IA s'installe dedans). Un dossier dédié, à la
# racine du dossier personnel : jamais synchronisé (iCloud prend le Bureau et les Documents sur Mac, OneDrive les mêmes
# sur PC), écrit par les deux bacs à sable, hors des dossiers rangés (ni sondé par `scan`, ni sous le verrou des
# fichiers). Décision du 06/12/2026 (B) : « je veux qu'il n'y ait jamais de friction pour les utilisateurs de mac ou de
# PC, d'utilisateur de chat gpt ou de claude ». Une seule constante.
DOSSIER_PROJETS = "~/NeoClast"
# Un quota Google dépassé (403 rateLimitExceeded, 429) ou une erreur 5xx se reprend seul, avec une attente qui croît
# (`.execute(num_retries=instance.REPRISES)`) : `done inbox` s'arrêtait sur un 403 qu'une relance 75 s plus tard passait (C-022).
REPRISES = 5


def dossier_projets(cible: Path, plan: bool = False) -> str:
    """Crée le dossier des projets s'il manque (installation, mise à jour des réglages : hors bac à sable, car sous
    Linux un dossier inscrit au bac à sable doit exister à l'ouverture de la session) et rend la ligne qui l'annonce :
    jamais un dossier qui apparaît sans un mot. Seulement pour une instance du dossier personnel (un assistant posé
    ailleurs, un banc d'essai, n'y touche pas) ; déjà là, ou impossible → "" (`passage` redit le refus en clair)."""
    dossier = Path(os.path.expanduser(DOSSIER_PROJETS))
    try:
        if dossier.is_dir() or not Path(cible).expanduser().resolve().is_relative_to(Path.home().resolve()):
            return ""
        if not plan:
            dossier.mkdir(parents=True, exist_ok=True)
    except OSError:
        return ""
    return (f"📁 {DOSSIER_PROJETS} {'sera créé' if plan else 'créé'} : le dossier de tes futurs projets numériques "
            "(jamais synchronisé par iCloud ou OneDrive)\n")


class InstanceIncomplete(ValueError):
    pass


def _valeur(brut: str) -> str:
    v = brut.split(" #", 1)[0].strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def racine() -> Path:
    """Le dossier des données : `$SOLO_DONNEES`, sinon le premier dossier qui contient `config/instance.yml` en
    remontant depuis le dossier courant, sinon le dossier courant (une commande qui a besoin des noms refusera alors).
    Le moteur ne suppose jamais que les données sont à côté de lui."""
    if os.environ.get("SOLO_DONNEES"):
        return Path(os.environ["SOLO_DONNEES"]).expanduser().resolve()
    ici = Path.cwd().resolve()
    for d in (ici, *ici.parents):
        if (d / "config/instance.yml").is_file():
            return d
    return ici


def lire(chemin: Path | None = None) -> dict:
    chemin = chemin or racine() / "config/instance.yml"
    donnees: dict = {}
    parent = None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        if not ligne.strip() or ligne.lstrip().startswith("#"):
            continue
        cle, _, reste = ligne.strip().partition(":")
        if ligne.startswith((" ", "\t")) and parent is not None:
            donnees[parent][cle] = _valeur(reste)
        elif _valeur(reste) == "":
            parent = cle
            donnees[cle] = {}
        else:
            parent = None
            donnees[cle] = _valeur(reste)
    manquent = [c for c in REQUIS if not _chemin(donnees, c)]
    if manquent:
        raise InstanceIncomplete(f"{chemin} : clé(s) requise(s) absente(s) : {', '.join(manquent)}")
    return donnees


def _chemin(d: dict, cle: str):
    for morceau in cle.split("."):
        d = d.get(morceau) if isinstance(d, dict) else None
    return d


def assistant() -> str:
    return lire()["assistant"]


def prenom() -> str:
    return lire()["protagoniste"]["prenom"]


def nom() -> str:
    return lire()["protagoniste"].get("nom", "")


def dossier(racine: Path | None = None) -> str:
    """Le dossier du protagoniste (manifeste, plume, matière) : `protagoniste.dossier`, sinon `10-<prénom>` écrit
    en minuscules sans accents (ce que `init` écrit, et le dossier de la première instance)."""
    p = lire(racine / "config/instance.yml" if racine else None)["protagoniste"]
    return p["dossier"].rstrip("/") if p.get("dossier") else dossier_par_defaut(p["prenom"])


def dossier_par_defaut(prenom: str) -> str:
    import unicodedata
    base = unicodedata.normalize("NFKD", prenom).encode("ascii", "ignore").decode().lower()
    return "10-" + "-".join(w for w in "".join(c if c.isalnum() else " " for c in base).split())


def commande() -> str:
    """Le nom court de la commande, tel qu'on le cite dans un message : `<cli> done …`."""
    return lire()["cli"]


def cli() -> str:
    """La commande telle qu'on l'écrit dans un message : `python3 scripts/<cli>.py`."""
    return f"python3 scripts/{lire()['cli']}.py"


TEMPORAIRES = ("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")


def texte_dit(valeur: str, option: str) -> str:
    """Le texte d'une option « en une phrase » (`--objectif`, `--resultat`). Séance d'essai du 05/12/2026 (6) : l'assistant,
    qui écrit les mots de l'utilisateur dans un fichier de travail pour ne pas les couper, a passé ce chemin ; il a été
    gardé comme objectif. Un fichier de travail temporaire (8 Ko au plus) se lit donc ; tout autre fichier existant est
    refusé (PermissionError : la lecture est refusée, et l'appelant le dit comme ses autres refus d'accès) : on n'écrit jamais un chemin à la place de ses mots, ni le contenu d'un dossier qu'on ne voit pas."""
    v = (valeur or "").strip()
    if "\n" in v or not v.startswith(("/", "~", "./")) or len(v) > 1024:
        return valeur
    p = Path(v).expanduser()
    try:
        if not p.is_file():
            return valeur
        vrai = str(p.resolve())
    except OSError:
        return valeur
    if not vrai.startswith(TEMPORAIRES) or p.stat().st_size > 8192:
        raise PermissionError(f"{option} : un chemin de fichier ({v}) au lieu de ses mots — donne le texte lui-même, "
                         "ou un fichier de travail temporaire de 8 Ko au plus")
    return p.read_text(encoding="utf-8")
