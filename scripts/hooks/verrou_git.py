"""Git dans l'instance, pour le verrou du privé (découpé de `verrou_prive.py`, 01/12/2026) : git est un lecteur
(S24) — liste blanche de sous-commandes et d'options, révisions qui sont des commits, et les deux gestes que la
décision du mainteneur exempte de la règle du nom (E2 `git add <chemins>`, E3 le texte de `git commit -m`)."""
import os
import re
import subprocess
from pathlib import Path

import contrat_solo as contrat

from shell_mots import _cf, _dans, _n, _resoudre


GIT_LIBRES = {"status", "add", "commit", "rev-parse", "branch", "push", "pull", "fetch", "tag", "checkout", "switch",
              "restore", "reset", "merge", "rebase", "cherry-pick", "revert", "init", "mv", "rm", "describe",
              "rev-list", "reflog", "stash", "remote", "config", "log", "shortlog"}
GIT_CHEMINS = {"diff", "show", "grep", "blame", "ls-files", "ls-tree", "annotate"}
GIT_LOG_OPTS = re.compile(r"^(--oneline|-n|-\d+|-n\d+|--max-count=\d+|--format=.*|--pretty=.*|--since=.*|--until=.*|"
                          r"--after=.*|--before=.*|--author=.*|--graph|--decorate(=\w+)?|--all|--reverse|--date=.*|"
                          r"--no-merges|--merges|--first-parent|--abbrev-commit|--no-decorate|--branches|--tags|--)$")


def git(mots, ici, racine):
    """Raison du refus d'une commande git, ou None."""
    t = [m.texte for m in mots]
    k = t.index("git") + 1 if "git" in t else 1
    while k < len(t) and t[k].startswith("-"):
        o = t[k]
        if o in ("-C",):
            if k + 1 >= len(t):
                return "git -C sans dossier"
            base = _resoudre(t[k + 1], ici)
            if racine is not None and (_dans(Path(_n(racine)), base) and _cf(base) != _cf(Path(_n(racine)))):
                return "git -C au-dessus de l'instance : une fouille"
            ici = base
            k += 2
            continue
        if o in ("--no-pager", "-P", "--no-optional-locks"):
            k += 1
            continue
        return f"git {o} : option globale non permise (alias, pager, configuration)"
    if k >= len(t):
        return None
    sous, args = t[k], t[k + 1:]
    if sous in GIT_LIBRES:
        if sous in GIT_ECRIVAINS and racine is not None:
            raison = _retour_arriere(sous, args, ici, racine)
            if raison:
                return raison
        if sous in ("log", "reflog", "shortlog", "stash", "rev-list") and any(
                not GIT_LOG_OPTS.match(a) for a in args if a.startswith("-")):
            return f"git {sous} : seules les options de liste (--oneline, -n, --format…) — pas de patch ni d'objets"
        raison = _revs_commits(sous, args, ici)
        if raison:
            return raison
        if sous == "stash" and args[:1] == ["show"]:
            return "git stash show : le contenu d'un dépôt se lit par chemin nommé"
        if sous == "remote" and args and args[0] not in ("-v", "show", "get-url"):
            return "git remote : la liste seulement, jamais un dépôt ajouté ou déplacé"
        if sous in ("push", "fetch", "pull") and any(a.startswith(("/", "~", ".", "file:")) or "://" in a or "@" in a
                                                     for a in args if not a.startswith("-")):
            return f"git {sous} vers un chemin ou une adresse : une copie de l'instance ailleurs"
        if sous == "config" and not any(a in ("--get", "-l", "--list", "--get-all") for a in args):
            return "git config : la lecture seulement"
        return None
    if sous == "check-ignore":                                    # B (fondateur, 17/12) : des motifs comparés, rien de lu
        if any(a.startswith("-") and a not in ("-v", "--verbose", "-q", "--quiet", "-n", "--non-matching", "--no-index")
               for a in args):
            return "git check-ignore : des chemins nommés (-v, -q, -n), jamais --stdin"
        chemins = [a for a in args if not a.startswith("-")]
        if not chemins or any(re.search(r"[*?\[]", c) or c.startswith(":") for c in chemins):
            return "git check-ignore : des chemins nommés"
        return None
    if sous in GIT_CHEMINS:
        raison = _revs_commits(sous, args, ici)
        if raison:
            return raison
        if "--" in args:
            chemins = args[args.index("--") + 1:]
        elif sous == "show":
            chemins = [a.split(":", 1)[1] for a in args if ":" in a and not a.startswith("-")]
            if not chemins:
                return "git show : un fichier nommé (`rev:chemin`), jamais un commit entier"
        elif sous == "ls-files":
            chemins = [a for a in args if not a.startswith("-")]
        else:
            chemins = []
        if not chemins:
            return f"git {sous} : seulement sur des chemins nommés après `--`"
        for c in chemins:
            if not c or re.search(r"[*?\[]", c) or c.startswith(":"):
                return f"git {sous} : « {c} » n'est pas un chemin nommé"
            p = _resoudre(c, ici)
            if racine is not None and _dans(Path(_n(racine)), p):
                return f"git {sous} sur « {c} » : toute l'instance"
        return None
    return f"git {sous} : hors de la liste des sous-commandes permises (status, log, diff -- <chemin>…)"


# S62 (Rex, design check du 01/12/2026) : un geste git qui réécrit l'arbre ne ramène jamais une autre version d'un
# fichier que la session n'écrit pas (registre du fonds, hooks, moteur) — ni par un chemin nommé, ni par l'arbre entier.
GIT_ECRIVAINS = {"checkout", "switch", "restore", "reset", "stash", "merge", "rebase", "cherry-pick", "revert", "pull",
                 "rm", "mv"}


def _zone(texte, ici, racine):
    """La zone protégée que ce chemin touche (dedans, ou qui la contient : `.`, `config`), brut ou résolu, ou None."""
    r = Path(_n(racine))
    brut = Path(_n(os.path.normpath(texte if os.path.isabs(texte) else os.path.join(str(ici), texte))))
    try:
        resolu = _resoudre(texte, ici)
    except Exception:
        resolu = brut
    for z in contrat.SENSIBLES_ECRITURE:
        if any(_dans(p, r / z) or _dans(r / z, p) for p in (brut, resolu)):
            return z
    return None


def _diffs_proteges(ici, racine, *revs):
    """Les fichiers protégés qui diffèrent (entre deux révisions, ou de l'arbre si aucune) ; None si git ne répond pas."""
    zones = [z for z in contrat.SENSIBLES_ECRITURE if (Path(racine) / z).exists() or os.path.lexists(Path(racine) / z)]
    if not zones:
        return []
    cmd = ["diff", "--name-only", *revs, "--", *zones] if revs else ["status", "--porcelain", "--", *zones]
    try:
        r = subprocess.run(["git", *cmd], cwd=str(racine), capture_output=True, text=True, timeout=5,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return [l for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else None


def _est_rev(ici, x):
    try:
        return subprocess.run(["git", "rev-parse", "--verify", "--quiet", x + "^{commit}"], cwd=str(ici), capture_output=True,
                              timeout=3, stdin=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _retour_arriere(sous, args, ici, racine):
    """Raison du refus si ce geste git peut réécrire un fichier protégé, ou None (fail-closed si git ne répond pas)."""
    opts = [a for a in args if a.startswith("-") and a != "-"]
    noms = [("@{-1}" if a == "-" else a) for a in args if (not a.startswith("-") or a == "-") and a != "--"]
    # 1. un chemin nommé (après `--`, ou n'importe quel mot : un nom de branche qui est aussi un dossier se juge pareil)
    for a in noms:
        z = None if a == "@{-1}" else _zone(a, ici, racine)
        if z:
            return f"git {sous} sur « {a} » : {z} ne se réécrit pas par git (la session n'y écrit pas)"
    # 2. l'arbre entier : ce que le geste ramène, comparé sur les fichiers protégés
    if sous in ("rm", "mv", "restore") or (sous == "reset" and not ({"--hard", "--merge", "--keep"} & set(opts))):
        return None
    if sous == "pull":
        return "git pull : `git fetch`, puis `git merge <branche>` — un merge se juge sur ce qu'il ramène"
    if "--" in args and sous in ("checkout", "reset"):
        return None                                            # des chemins nommés, jugés en 1
    if sous == "stash":
        if noms and noms[0] in ("list", "show", "drop", "clear", "branch", "create", "store"):
            return None
        cible = None if not noms or noms[0] in ("push", "save") else (noms[1] if len(noms) > 1 else "stash@{0}")
        d = _diffs_proteges(ici, racine, "HEAD", cible) if cible else _diffs_proteges(ici, racine)
    elif sous == "reset":
        d = _diffs_proteges(ici, racine, "HEAD", noms[0] if noms else "HEAD")
        d = None if d is None else d + (_diffs_proteges(ici, racine) or [])
    else:                                                      # checkout/switch <branche>, merge, rebase, cherry-pick, revert
        if sous in ("checkout", "switch") and {"-b", "-B", "-c", "-C", "--orphan"} & set(opts):
            noms = noms[1:]                                    # le nom de la nouvelle branche ; reste le point de départ
        revs = [x for x in noms if _est_rev(ici, x)]
        if sous in ("merge", "rebase", "cherry-pick", "revert") and not revs:
            return f"git {sous} sans révision vérifiable : ce qu'il ramène ne se juge pas"
        d = []
        for rev in revs[:4]:
            paire = (rev + "^", rev) if sous in ("cherry-pick", "revert") else ("HEAD", rev)
            x = _diffs_proteges(ici, racine, *paire)
            if x is None:
                d = None
                break
            d += x
    if d is None:
        return f"git {sous} : ce qu'il ramène sur les fichiers protégés n'a pas pu être vérifié"
    if d:
        return f"git {sous} ramènerait une autre version de {d[0].split()[-1]} : la session n'écrit pas les fichiers protégés"
    return None


def _revs_commits(sous, args, ici):
    """D (Rex) : une révision donnée à git est un commit, jamais un arbre ni un blob (l'arbre du privé, repris par son
    empreinte, se posait ailleurs par `checkout <arbre> -- x`)."""
    import subprocess
    revs = []
    for i, a in enumerate(args):
        if a == "--":
            break
        if a.startswith(("--source=", "-s")) and len(a) > 2 and "=" in a:
            revs.append(a.split("=", 1)[1])
        elif a in ("--source", "-s") and i + 1 < len(args):
            revs.append(args[i + 1])
        elif not a.startswith("-"):
            revs.append(a.split(":", 1)[0] if ":" in a else a)
    for x in [r for r in revs if r][:8]:
        try:
            ok = subprocess.run(["git", "rev-parse", "--verify", "--quiet", x + "^{commit}"], cwd=ici, capture_output=True,
                                timeout=3, stdin=subprocess.DEVNULL).returncode == 0
            objet = ok or subprocess.run(["git", "rev-parse", "--verify", "--quiet", x], cwd=ici, capture_output=True,
                                         timeout=3, stdin=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return f"git {sous} : la révision « {x} » n'a pas pu être vérifiée"
        if objet and not ok:
            return f"git {sous} : « {x} » n'est pas un commit (un arbre ou un fichier du dépôt ne se reprend pas par son empreinte)"
    return None


GIT_ADD_COURTES = set("AufvnN")
GIT_ADD_LONGUES = {"--all", "--update", "--force", "--verbose", "--dry-run", "--intent-to-add", "--"}
GIT_COMMIT_COURTES = set("aqsn")
GIT_COMMIT_LONGUES = {"--all", "--quiet", "--amend", "--no-edit", "--allow-empty", "--allow-empty-message", "--signoff",
                      "--no-verify", "--"}


def _git_sous(t):
    """L'indice de la sous-commande dans les mots d'un segment git (après -C, --no-pager…), ou None."""
    k = t.index("git") + 1 if "git" in t else 1
    while k < len(t) and t[k].startswith("-"):
        k += 2 if t[k] == "-C" else 1
    return k if k < len(t) else None


def exemptions_git(mt):
    """(indices des mots exemptés de la règle du nom, raison de refus ou None) — décision du mainteneur du 01/12 sur le
    RÉCAP (E2, E3), revue de Rex : `git add <chemins>` (un nom n'est pas une lecture) et le texte de `git commit -m`
    (écrit par la session, rien n'est lu). Options en liste blanche, ni abrégées ni combinées hors liste."""
    t = [m.texte for m in mt]
    k = _git_sous(t)
    if k is None or t[k] not in ("add", "commit"):
        return set(), None
    sous, out, i, apres = t[k], set(), k + 1, False
    courtes, longues = (GIT_ADD_COURTES, GIT_ADD_LONGUES) if sous == "add" else (GIT_COMMIT_COURTES, GIT_COMMIT_LONGUES)
    while i < len(t):
        a = t[i]
        if apres or not a.startswith("-") or a == "-":
            if a == "-":
                return set(), f"git {sous} - : l'entrée standard ne se donne pas"
            out.add(i)                                           # un chemin : nommé, pas lu
        elif a == "--":
            apres = True
        elif sous == "commit" and a in ("-m", "--message"):
            if i + 1 < len(t):
                out.add(i + 1)
            i += 2
            continue
        elif sous == "commit" and a.startswith("--message="):
            out.add(i)
        elif sous == "commit" and a in ("-F", "--file"):         # B (fondateur, 17/12) : le message lu d'un fichier
            if i + 1 >= len(t) or t[i + 1] == "-":                # nommé, jugé comme une lecture (pas exempté)
                return set(), "git commit -F : un fichier nommé, jamais l'entrée standard"
            i += 2
            continue
        elif sous == "commit" and a.startswith("--file="):
            if a == "--file=-":
                return set(), "git commit --file=- : un fichier nommé, jamais l'entrée standard"
        elif a.startswith("--"):
            if a not in longues:
                return set(), f"git {sous} {a} : option hors de la liste permise (écrite en entier)"
        else:
            lettres = a[1:]
            if sous == "commit" and "m" in lettres:
                avant, _, reste = lettres.partition("m")
                if set(avant) - courtes:
                    return set(), f"git commit {a} : option hors de la liste permise"
                if reste:
                    out.add(i)                                   # -mTexte collé
                elif i + 1 < len(t):
                    out.add(i + 1)
                    i += 2
                    continue
            elif set(lettres) - courtes:
                return set(), f"git {sous} {a} : option hors de la liste permise (-p, -i, -e montrent le contenu)"
        i += 1
    return out, None
