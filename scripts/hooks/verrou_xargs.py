"""`xargs` derrière un producteur de noms (E1, décision du mainteneur du 01/12/2026 sur le RÉCAP, revue de Rex), et les
globs développés pour de vrai. Python 3.9, sans dépendance.

Un `xargs` ne passe que s'il lit des NOMS de fichiers séparés par NUL (`-0`), produits par un programme qui ne liste
que des fichiers sous des dossiers nommés : `grep -l --null`/`-L --null`, `rg -l0`, `find … -print0`, `fd -0`, ou un `xargs -0
grep -l --null` déjà permis. Les liens qui mèneraient au privé sont cherchés dans les dossiers parcourus. La commande lancée
par xargs est une lecture simple : `cat head tail wc nl file stat md5 shasum`, ou `grep` non récursif.
"""
import glob
import os
import re
from pathlib import Path

XARGS_CMDS = {"cat", "head", "tail", "wc", "nl", "file", "stat", "md5", "shasum", "grep", "egrep", "fgrep"}
FIND_PREDICATS = {"-name": 1, "-iname": 1, "-path": 1, "-type": 1, "-maxdepth": 1, "-mindepth": 1, "-mtime": 1,
                  "-newer": 1, "-size": 1, "-print0": 0}
PLAFOND_GLOB = 2000
PLAFOND_PARCOURS = 20000


def _options(args):
    """(lettres des options courtes, options longues, positionnels)."""
    courtes, longues, pos = set(), set(), []
    for a in args:
        if a.startswith("--"):
            longues.add(a.split("=", 1)[0] if "=" in a else a)
        elif a.startswith("-") and len(a) > 1:
            courtes |= set(a[1:])
        else:
            pos.append(a)
    return courtes, longues, pos


def liens_vers_prive(chemins, ici, prive_de, racine):
    """Raison si un dossier parcouru contient un lien qui mène au privé, ou s'il est trop grand pour être vérifié."""
    vus = 0
    for c in chemins:
        base = Path(c) if Path(c).is_absolute() else Path(ici) / c
        for d, dossiers, fichiers in os.walk(base, followlinks=False):
            for n in dossiers + fichiers:
                vus += 1
                if vus > PLAFOND_PARCOURS:
                    return f"« {c} » est trop grand pour être vérifié ({PLAFOND_PARCOURS} entrées) : un dossier plus précis"
                p = Path(d) / n
                if p.is_symlink():
                    try:
                        cible = Path(os.path.realpath(p))
                    except (OSError, RuntimeError):
                        return f"« {p} » : un lien illisible"
                    if prive_de(cible, racine):
                        return f"« {c} » contient un lien vers un dossier privé ({n})"
    return None


def producteur(verbe, args, ici, prive_de, racine, precedent_ok=False):
    """Raison du refus, ou None si ce segment ne produit que des noms NUL sous des dossiers nommés."""
    courtes, longues, pos = _options(args)
    if verbe in ("grep", "egrep", "fgrep"):
        if not ({"l", "L"} & courtes or {"--files-with-matches", "--files-without-match"} & longues):
            return "le producteur d'un xargs liste des fichiers : grep -l ou -L"
        if "--null" not in longues:                     # -Z n'a pas le même sens partout (ugrep : approché)
            return "un xargs lit des noms séparés par NUL : grep -l --null"
        if "R" in courtes or "--dereference-recursive" in longues or "--label" in longues or "-" in args:
            return "grep -R suit les liens, --label et - nomment l'entrée : pas devant un xargs"
        motif_pris = any(a in ("-e", "--regexp", "-f", "--file") or a.startswith(("--regexp=", "--file=")) for a in args)
        chemins = pos if motif_pris else pos[1:]
        recursif = "r" in courtes or "--recursive" in longues or "recurse" in args or "--directories=recurse" in args
        if not chemins and not precedent_ok:
            return "grep -lZ devant un xargs nomme ses fichiers ou ses dossiers"
        return liens_vers_prive([c for c in chemins if Path(ici, c).is_dir()], ici, prive_de, racine) if recursif else None
    if verbe == "rg":
        if not ({"l"} & courtes or {"--files-with-matches", "--files-without-match"} & longues):
            return "le producteur d'un xargs liste des fichiers : rg -l"
        if not ("0" in courtes or "--null" in longues):
            return "un xargs lit des noms séparés par NUL : rg -l0"
        if "L" in courtes or "--follow" in longues:
            return "rg --follow suit les liens : pas devant un xargs"
        chemins = pos[1:]
        if not chemins:
            return "rg -l0 devant un xargs nomme ses dossiers"
        return liens_vers_prive(chemins, ici, prive_de, racine)
    if verbe == "find":
        chemins, i = [], 0
        while i < len(args) and not args[i].startswith(("-", "(", "!")):
            chemins.append(args[i])
            i += 1
        if not chemins:
            return "find devant un xargs nomme ses dossiers"
        reste = args[i:]
        while reste:
            o = reste.pop(0)
            if o not in FIND_PREDICATS:
                return f"find {o} : hors des prédicats permis devant un xargs (-name, -type, -print0…)"
            del reste[:FIND_PREDICATS[o]]
        if "-print0" not in args:
            return "un xargs lit des noms séparés par NUL : find … -print0"
        return liens_vers_prive(chemins, ici, prive_de, racine)
    if verbe == "fd":
        if not ("0" in courtes or "--print0" in longues):
            return "un xargs lit des noms séparés par NUL : fd -0"
        if {"L", "x", "X"} & courtes or {"--follow", "--exec", "--exec-batch"} & longues:
            return "fd --follow ou --exec : pas devant un xargs"
        chemins = pos[1:] or ["."]
        return liens_vers_prive(chemins, ici, prive_de, racine)
    return f"« {verbe} » ne produit pas des noms de fichiers sûrs pour un xargs"


def xargs(args):
    """(raison ou None, indice où commence la commande lancée) — options permises : -0, -r, -n N."""
    i, nul = 0, False
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a in ("-0", "--null"):
            nul = True
        elif a in ("-r", "--no-run-if-empty"):
            pass
        elif a == "-n" and i + 1 < len(args) and args[i + 1].isdigit():
            i += 1
        elif re.fullmatch(r"-n\d+|--max-args=\d+", a):
            pass
        else:
            return f"xargs {a} : seules -0, -r et -n N sont permises (pas -I)", 0
        i += 1
    if not nul:
        return "xargs sans -0 découpe les noms sur les blancs : xargs -0, derrière un producteur NUL", 0
    if i >= len(args):
        return "xargs sans commande", 0
    cmd = os.path.basename(args[i])
    if cmd not in XARGS_CMDS:
        return f"xargs {cmd} : seulement une lecture simple (cat, head, wc, grep…)", 0
    suite = args[i + 1:]
    courtes, longues, _ = _options(suite)
    if cmd in ("grep", "egrep", "fgrep") and ({"r", "R"} & courtes or {"--recursive", "--dereference-recursive"} & longues
                                              or "recurse" in suite or "--directories=recurse" in suite):
        return "xargs grep récursif : non", 0
    return None, i


def produit_des_noms(cmd, suite):
    """Vrai si la commande lancée par un xargs produit à son tour des noms NUL (grep -l --null, -L --null)."""
    courtes, longues, _ = _options(suite)
    return cmd in ("grep", "egrep", "fgrep") and bool({"l", "L"} & courtes or {"--files-with-matches",
                                                                               "--files-without-match"} & longues) and (
        "--null" in longues)


def developper_glob(motif, ici):
    """Les chemins réels d'un glob, pour les vérifier un à un ; Refus au-delà du plafond (rend None)."""
    base = motif if os.path.isabs(motif) else os.path.join(str(ici), motif)
    out = []
    for x in glob.iglob(base, recursive="**" in motif):
        out.append(x)
        if len(out) > PLAFOND_GLOB:
            return None
    return out
