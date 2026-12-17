"""Le verrou du privé — décision 2 B du mainteneur (01/12/2026) : refus par le TEXTE, revu par Rex avant le code.

Le lot B (FB-6) lisait la ligne de commande comme un shell simplifié : boucles, globs, expansions, `git`, liens… la
contournaient (S24-S29). Désormais :

1. Nom : une commande dont le texte nomme `famille`, `compta` ou `experts` (composant exact, casse et accents ignorés)
   est refusée — sauf une commande de module (liste fermée, A.4), une lecture pure d'un dossier ouvert pour son skill
   (décision 3 A), et, depuis la décision A du 17/12/2026 (check Rex), une liste fermée d'emplacements de TEXTE :
   le motif d'une recherche, le message de `git commit -m`, les mots d'`echo`/`printf`, le nom cherché par find, une
   phrase (un mot à espace) donnée à ce qui ne lance pas de code, le corps d'un heredoc quand rien ne lance de code.
   Chaque mot reste jugé comme un CHEMIN, valeurs d'options comprises (`--opt=val`, `if=val`, `-Xval`, `rev:chemin`
   depuis la racine du dépôt) ; le code (interprètes, programmes d'awk/sed/jq, ce qui lance une commande) garde la
   règle du mot. Limite assumée : une phrase donnée à un programme inconnu qui l'exécuterait (S36).
2. Motif : un glob ou des accolades non citées qui peuvent mener au privé (préfixe = la racine ou un ancêtre) ;
   `{a..b}` et les accolades qu'on ne sait pas développer sont refusées, comme au-delà de 256 développements.
3. Expansion : `$` (sauf `$?`, `$#`), `$'…'`, accent grave, `~+`, `~-`, `eval`, `source`, `.`, `xargs`/`parallel`
   devant une lecture — on ne sait pas où elles mènent. Le corps d'un heredoc à délimiteur cité est du texte.
4. Fouille sans nommer : une lecture récursive de la racine ou d'un ancêtre (`rg x .`, `find .`, `cp -a .`).
5. git est un lecteur : une liste blanche de sous-commandes et, pour `log`, d'options ; `diff`, `show`, `grep`…
   seulement sur des chemins nommés ; `clone`, `worktree`, `remote add`, un push vers un chemin : refusés.
6. Lien dur : un fichier de l'instance à plusieurs noms ne se lit pas en direct (blanchiment, S29).
7. Écritures de la session refusées : `.solo/` (le journal, les ouvertures), `config/fonds.yml` (le registre, le
   second oui, l'identité), le moteur et le harnais (`scripts/`, `socle/`, `.claude/settings*.json`, `.codex/`,
   `.venv/`) — sous Claude par l'outil d'écriture aussi (`--ecriture`).

Limites assumées (décision 2, carnet S36) : un interpréteur qui parcourt l'instance sans nommer le dossier ni
l'atteindre par un motif visible (`python3 -c "os.walk('.')"`) ; un lien dur créé par un programme puis lu par une
fouille d'un dossier voisin ; un script de skill réécrit par la session puis lancé sous son ouverture. Sous Codex,
l'écriture de fichier (apply_patch) n'est pas vue par ce hook. Le mur au niveau du système est mesuré au lot C.
"""
import ast
import fnmatch
import os
import re
from pathlib import Path

import contrat_solo as contrat
from shell_mots import Refus, _cf, _dans, _n, _resoudre, decouper, developper, segments, segments_sep, verbe_de, _textes  # noqa: F401
import verrou_xargs
from verrou_git import exemptions_git, git  # noqa: E402

PRIVES = contrat.PRIVES
MECANIQUE = ("config", "suivi")
# « - » et « . » collent au nom (check Rex 17/12, C-069 § 5 A) : seul un composant exact mène au dossier privé.
MOT_PRIVE = re.compile(r"(?<![a-z0-9_.-])(" + "|".join(PRIVES) + r")(?![a-z0-9_.-])")
LECTEURS = {"cat", "less", "more", "head", "tail", "sed", "awk", "gawk", "nl", "grep", "egrep", "fgrep", "rg", "ag", "ack",
            "find", "fd", "ls", "tree", "strings", "xxd", "od", "hexdump", "bat", "wc", "cp", "rsync", "tar", "zip", "open",
            "diff", "cmp", "jq", "yq", "du", "file", "stat", "base64", "column", "sort", "uniq", "cut", "tac", "rev", "view",
            "vi", "vim", "nano", "emacs", "pbcopy", "scp", "ditto", "mdls", "textutil", "pandoc", "iconv", "pax", "cpio",
            "hdiutil", "dd", "md5", "shasum"}
RECURSIFS = {"rg", "ag", "ack", "find", "fd", "tree", "du", "tar", "zip", "rsync", "ditto", "pax", "cpio", "hdiutil"}
COPIEURS = {"cp", "rsync", "tar", "zip", "ditto", "scp", "pbcopy", "open", "pax", "cpio", "hdiutil", "dd"}
ECRIVAINS = {"tee", "mv", "ln", "cp", "dd", "truncate", "install", "rsync", "ditto", "touch", "mkdir", "rm", "unlink",
             "chmod", "chflags", "xattr", "patch"}
INTERPRETES = {"python", "python3", "perl", "ruby", "node", "osascript", "php", "lua", "tclsh", "swift", "bash", "sh",
               "zsh", "dash", "fish", "ksh", "uv", "uvx", "pipx", "npx"}
SENSIBLES_ECRITURE = contrat.SENSIBLES_ECRITURE
PLAFOND_TEXTE = 64 * 1024
# F (Rex) : un argument qui désigne toute l'instance (ou au-dessus) n'est permis qu'à ces programmes
SUR_LA_RACINE = {"cd", "pushd", "ls", "stat", "pwd", "test", "[", "git", "echo", "printf", "mkdir", "touch", "true",
                 "false", "which", "type", "date"}
# E (Rex) : des programmes qui écrivent là où leur texte le dit — leur texte ne nomme ni la mécanique ni le moteur
# Séance d'essai du 07/12/2026 : `sed -n` sur le contrat de fin, refusé au premier tour ; le refus dit la voie de lecture.
LECTEURS_POSSIBLES = {"sed", "awk", "gawk"}
ECRIVAINS_CACHES = INTERPRETES | {"ed", "ex", "vi", "vim", "nvim", "nano", "emacs", "awk", "gawk", "sed", "patch", "tee", "dd"}
ZONE_TEXTE = re.compile(r"(^|[\s'\"/=(<>])(\.solo\b|config/fonds\.yml|fonds\.yml|scripts/|socle/|socle_commun|\.claude/settings|"
                        r"\.codex\b|\.venv\b|\.agents\b|\.git/(hooks|config)|\.config/solo)")
VARIABLES_DE_CHARGE = re.compile(r"^(PYTHON\w*|PATH|PERL5?LIB|PERL5OPT|NODE_OPTIONS|NODE_PATH|BASH_ENV|ENV|ZDOTDIR|"
                                 r"RUBYOPT|RUBYLIB|LD_\w+|DYLD_\w+)=")


# ── accolades et motifs ──

def _motif(composant):
    """Un composant de motif pour fnmatch : toute classe `[…]` vaut `?` (sur-approxime `[[:lower:]]`, S25-c)."""
    return re.sub(r"\[[^\]]*\]?\]?", "?", _cf(composant))


def _peut_valoir_prive(composant):
    p = _motif(composant)
    return any(fnmatch.fnmatchcase(x, p) for x in PRIVES)


def motif_vers_prive(texte, ici, racine):
    """Raison si un motif (glob déjà développé) peut atteindre le privé : préfixe littéral = la racine (et le
    composant suivant peut valoir un nom privé) ou un ancêtre strict de la racine."""
    if racine is None:
        return None
    parts = texte.split("/")
    k = next((i for i, x in enumerate(parts) if re.search(r"[*?\[]", x)), None)
    if k is None:
        return None
    prefixe = "/".join(parts[:k]) or ("/" if texte.startswith("/") else ".")
    base = _resoudre(prefixe, ici)
    r = Path(_n(racine))
    if _cf(base) == _cf(r):
        if _peut_valoir_prive(parts[k]):
            return f"le motif « {texte} » peut désigner un dossier privé"
        return None
    if _dans(r, base):
        return f"le motif « {texte} » part d'au-dessus de l'instance"
    return None


# ── racine, privé, ouvertures ──

def prives(racine):
    return [Path(_n(racine)) / x for x in PRIVES] if racine else []


def prive_de(p, racine):
    for z in prives(racine):
        if _dans(p, z):
            return z
    return None


def ouvert_pour(p, ouverts):
    for o, skill in ouverts:
        if _dans(p, o):
            return skill
    return None


def _cli(racine):
    try:
        texte = (Path(racine) / "config/instance.yml").read_text(encoding="utf-8")[:20000]
    except (OSError, UnicodeDecodeError):
        return None
    m = re.search(r"(?m)^cli:\s*([a-z][a-z0-9-]{1,30})\s*(#.*)?$", texte)
    return m.group(1) if m else None


def _forme(source):
    arbre = ast.parse(source)
    corps = arbre.body
    if corps and isinstance(corps[0], ast.Expr) and isinstance(getattr(corps[0], "value", None), ast.Constant):
        corps = corps[1:]
    return [ast.dump(x) for x in corps]


def alias_sain(f, cli):
    """Vrai si `scripts/<cli>.py` a la forme de l'alias écrit par `solo init` (docstring libre ; `from tracking
    import *` toléré : instances d'avant le 14/11). Un alias réécrit par la session perd l'exemption (Rex, A.4)."""
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 8192:
            return False
        reel = _forme(f.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return False
    attendu = _forme(contrat.alias(cli))
    tolere = attendu[:4] + [ast.dump(ast.parse("from tracking import *").body[0])] + attendu[4:]
    return reel in (attendu, tolere)


def solo_sain(f):
    """`scripts/solo.py` de l'instance : un lien vers le solo.py du moteur de ce verrou."""
    moteur = Path(__file__).resolve().parents[1] / "solo.py"
    try:
        return f.is_symlink() and Path(os.path.realpath(f)) == moteur
    except (OSError, RuntimeError):
        return False


def commande_de_module(mots, redir, racine, ici):
    """Vrai pour `python3 scripts/solo.py …` ou `python3 scripts/<cli>.py …` (ou `uv run [-q] python3 …`) : python
    nu, sans variable en tête, sans option d'interpréteur, sans redirection, script sain."""
    if racine is None or any(not (">" in op and _vers_flux(op, x.texte)) for op, x in redir):
        return False                                     # `2>&1`, `>/dev/null` : vers un flux, rien n'est écrit ni lu
    t = [m.texte for m in mots]
    if t[:2] == ["uv", "run"]:
        t = t[2:]
        while t and t[0] in ("--quiet", "-q"):
            t = t[1:]
    if not t or t[0] not in ("python3", "python") or len(t) < 2:
        return False
    script = t[1]
    try:
        p = Path(script) if Path(script).is_absolute() else Path(ici) / script
        p = Path(_n(os.path.normpath(p)))
    except (OSError, ValueError):
        return False
    r = Path(_n(racine))
    if p.parent != r / "scripts":
        return False
    if p.name == "solo.py":
        return solo_sain(p)
    cli = _cli(racine)
    return bool(cli) and p.name == f"{cli}.py" and alias_sain(p, cli)


def script_de_skill(mots, skill, racine, ici):
    t = [m.texte for m in mots]
    if t[:2] == ["uv", "run"]:                           # `uv run [-q] [python3] .claude/skills/<skill>/x.py`
        t = [x for x in t[2:] if x not in ("--quiet", "-q")]
        t = t if t[:1] in (["python3"], ["python"]) else ["python3"] + t
    if not t or t[0] not in ("python3", "python") or len(t) < 2 or racine is None:
        return False
    try:
        p = Path(_n(os.path.normpath(Path(ici) / t[1] if not Path(t[1]).is_absolute() else t[1])))
    except (OSError, ValueError):
        return False
    r = Path(_n(racine))
    return any(p.parent == r / base / skill for base in (".claude/skills", ".agents/skills"))


# ── écritures ──

def ecriture_sensible(p, racine):
    """La zone protégée en écriture que ce chemin (résolu ou brut) touche, ou None."""
    if racine is None:
        return None
    r = Path(_n(racine))
    for z in SENSIBLES_ECRITURE:
        if _dans(p, r / z):
            return z
    reg = contrat.registre_chemin()
    try:                                  # résolu comme p (un HOME derrière un lien, /var → /private/var) : la règle du
        reg = Path(_n(reg.parent.resolve())) / reg.name     # mot ne le gardait que par chance (17/12)
    except (OSError, RuntimeError):
        pass
    if _cf(p) == _cf(reg) or _dans(p, reg.parent):
        return "~/.config/solo"
    moteur = Path(__file__).resolve().parents[2]
    if _dans(p, moteur):
        return "le moteur"
    return None


def voie_detacher(cible, ici, racine):
    """La voie à dire quand la session veut écrire une commande de l'instance qui est un lien vers le moteur (10/12/2026,
    friction de la V1 : « garder pour soi une commande du moteur ») — le moteur le fait lui-même, en un geste. Vide
    sinon : le refus, lui, ne change pas."""
    if racine is None:
        return ""
    try:
        brut = Path(_n(os.path.normpath(Path(cible) if Path(cible).is_absolute() else Path(ici) / cible)))
        m = re.fullmatch(r"\.claude/commands/([a-z0-9][a-z0-9-]*)\.md", brut.relative_to(Path(_n(racine))).as_posix())
        if not m or not brut.is_symlink():
            return ""
    except (OSError, ValueError):
        return ""
    cli = _cli(racine)
    return (f" — pour garder /{m.group(1)} à toi, le moteur la détache en un geste : `python3 scripts/"
            f"{cli + '.py' if cli else 'solo.py'} perso detacher {m.group(1)} --quoi \"…\" --pourquoi \"…\"`")


def _chemin_lu(texte):
    return bool(texte) and not texte.startswith("-") and not re.match(r"^\w+=", texte)


def _vers_flux(op, cible):
    return cible == "/dev/null" or ("&" in op and re.fullmatch(r"\d|-", cible or "") is not None)


def _cibles_ecrites(verbe, args, redir):
    out = [m.texte for op, m in redir if ">" in op and not _vers_flux(op, m.texte)]
    if verbe in ("tee", "touch", "mkdir", "truncate", "rm", "unlink", "chmod", "chflags", "xattr"):
        out += [a for a in args if _chemin_lu(a)]
    elif verbe == "mv":
        out += [a for a in args if _chemin_lu(a)]                 # la source part aussi : elle est touchée
    elif verbe in ("cp", "ln", "install", "rsync", "ditto", "scp"):
        pos = [a for a in args if _chemin_lu(a)]
        cible = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-t", "--target-directory")), None)
        out += [cible] if cible else pos[-1:]
    elif verbe == "dd":
        out += [a.split("=", 1)[1] for a in args if a.startswith("of=")]
    elif verbe in ("sed", "perl") and any(re.match(r"^-\w*i", a) or a.startswith("--in-place") for a in args):
        out += [a for a in args if _chemin_lu(a)]
    return out


# ── lecture : le jugement d'une commande ──

def _lus(verbe, mots):
    """(chemins lus, récursif) d'un segment de lecture."""
    args = [m.texte for m in mots[1:]]
    recursif = verbe in RECURSIFS or (verbe in ("grep", "egrep", "fgrep", "ls", "cp")
                                      and any(re.match(r"^-\w*[rR]", a) or a == "--recursive" for a in args)) or (
        verbe in ("grep", "egrep", "fgrep") and any(a in ("-drecurse", "--directories=recurse", "-dread") or a == "recurse"
                                                     for a in args)) or (
        verbe == "cp" and any(re.match(r"^-\w*a", a) or a == "--archive" for a in args))
    if verbe == "find":
        tete = []
        for a in args:
            if a.startswith(("-", "(", "!")):
                break
            tete.append(a)
        return tete or ["."], True
    pos, saute, motif_donne = [], False, False
    for a in args:
        if saute:
            saute = False
            continue
        if a in ("-e", "--regexp", "-f", "--file", "--expression"):
            saute, motif_donne = True, True
            continue
        if a.startswith(("--regexp=", "--expression=", "--file=")):
            motif_donne = True
            continue
        if not a.startswith("-"):
            pos.append(a)
    if verbe in {"grep", "egrep", "fgrep", "rg", "ag", "ack", "sed", "awk", "gawk", "jq", "yq"} and not motif_donne:
        pos = pos[1:]
    if not pos and (recursif or verbe in ("rg", "ag", "ack", "fd", "tree", "du")):
        pos = ["."]
    return pos, recursif


def juger(commande, ici, racine, maintenant=None, reg=None):
    """None (passe) ou la raison du refus, pour une commande shell. Lève Refus sur ce qui ne se lit pas."""
    commande = _n(commande)
    if len(commande) > PLAFOND_TEXTE:
        return "commande trop longue pour être jugée"
    mots, heredocs, expansions = decouper(commande)
    ici = Path(ici)
    r = Path(_n(racine)) if racine else None
    ouverts = contrat.ouverts(racine, maintenant, reg) if racine else []
    if expansions:
        return (f"« {expansions[0]} » : une expansion du shell, dont on ne sait pas où elle mène — dans l'instance, on "
                "nomme les fichiers en clair (pas de variable, de `$(…)`, de boucle sur des noms)")
    ecrit = False
    noms_formes = []                                             # les formes développées (`fa{m,x}ille` → famille)
    lectures_privees = []                                        # (segment, chemin privé lu) à vérifier sous ouverture
    precedent = None                                             # E1 : ce que lit un xargs
    for sep, seg in segments_sep(mots):
        mt, redir = _textes(seg)
        if not mt:
            continue
        verbe, kv = verbe_de(mt)
        tete, mt = mt[:kv], mt[kv:]
        prec, precedent = precedent, (verbe, [m.texte for m in mt[1:]], ici)
        if verbe == "xargs":                                     # E1 (décision du 01/12, revue de Rex)
            if sep != "|" or prec is None:
                return "« xargs » ne passe que derrière un producteur de noms (grep -l --null, find … -print0)"
            if prec != "noms":
                raison = verrou_xargs.producteur(prec[0], prec[1], prec[2], prive_de, r)
                if raison:
                    return raison
            raison, k = verrou_xargs.xargs([m.texte for m in mt[1:]])
            if raison:
                return raison
            mt = mt[1 + k:]
            verbe = os.path.basename(mt[0].texte)
            if verrou_xargs.produit_des_noms(verbe, [m.texte for m in mt[1:]]):
                precedent = "noms"
        if verbe in ("cd", "pushd"):
            if len(mt) > 1:
                cible = mt[-1]
                if cible.meta:
                    return f"cd « {cible.texte} » : un motif"
                ici = _resoudre(cible.texte, ici)
            continue
        if any(VARIABLES_DE_CHARGE.match(m.texte) for m in tete + mt) and (
                not verbe or verbe in ("export", "declare", "typeset", "readonly", "local", "set") or verbe in INTERPRETES):
            return "une variable qui change ce qu'un programme charge (PYTHONPATH, PATH…) ne se pose pas dans l'instance"
        if not verbe:
            continue
        if verbe in ("bash", "sh", "zsh", "dash", "ksh", "fish") and not any(
                re.match(r"^-\w*c$", m.texte) for m in mt[1:]) and not [m for m in mt[1:] if not m.texte.startswith("-")]:
            if not any(op == "<<" for op, _ in redir):
                return f"« {verbe} » lit des commandes sur son entrée : on ne voit pas ce qu'il exécute"
            for corps in heredocs:                                # G (Rex) : le corps donné à un shell est jugé
                raison = juger(corps, ici, racine, maintenant, reg)
                if raison:
                    return raison
        if verbe == "patch" and "--dry-run" not in [m.texte for m in mt]:
            return "« patch » écrit là où le diff le dit : on ne voit pas ce qu'il touche"
        if verbe == "mdfind" and "-onlyin" not in [m.texte for m in mt]:
            return "« mdfind » sans -onlyin cherche aussi dans l'instance entière"
        if verbe in INTERPRETES and any(re.match(r"^\w+=", m.texte) or m.texte == "env" for m in tete):
            return (f"une variable posée devant {verbe} change ce qu'il exécute (PYTHONPATH…) : la commande nue seulement"
                    + (" ; pour le cache : `uv run --cache-dir <dossier>`" if verbe == "uv" else ""))   # C-072, check Rex
        if verbe in ("eval", "source", ".", "parallel", "exec"):
            return f"« {verbe} » exécute un texte qu'on ne voit pas"
        if verbe in INTERPRETES and verbe not in ("python", "python3", "uv") and any(
                re.match(r"^-\w*c$", m.texte) for m in mt[1:]):
            sous = next(mt[i + 1].texte for i, m in enumerate(mt[:-1]) if re.match(r"^-\w*c$", m.texte))
            raison = juger(sous, ici, racine, maintenant, reg)
            if raison:
                return raison
        module = kv == 0 and commande_de_module(mt, redir, racine, ici)
        if module:
            continue
        # tous les mots (et cibles de redirection), développés — hors des mots qu'un geste git exempte (E2, E3)
        if verbe == "git":
            exempts, raison = exemptions_git(mt)
            if raison:
                return raison
            mt = [m for i, m in enumerate(mt) if i not in exempts]
        libre_mot, libre_chemin = textes_libres(verbe, mt) if verbe != "git" else (set(), set())
        formes, fichiers_f = [], []
        for i, m in enumerate(mt + [x for _, x in redir]):
            for f in (developper(m.texte) if m.meta else [m.texte]):
                if i not in libre_mot:
                    noms_formes.append(f)
                if i not in libre_chemin:
                    formes.append((f, m.meta, ici))
                    formes += [(v, False, base) for v, base in _valeurs(f, verbe, ici, r)]
        if verbe == "git":                                         # B : le message lu par -F est une lecture
            t_ = [m.texte for m in mt]
            fichiers_f = [t_[i + 1] for i in range(len(t_) - 1) if t_[i] in ("-F", "--file")] + [
                a.split("=", 1)[1] for a in t_ if a.startswith("--file=")]
        cibles = _cibles_ecrites(verbe, [m.texte for m in mt[1:]], redir)
        if verbe in ECRIVAINS or any(">" in op and not _vers_flux(op, x.texte) for op, x in redir):
            ecrit = True
        for c in cibles:
            if re.search(r"[*?\[]", c):
                return f"« {c} » : une écriture vers un motif — on ne sait pas quel fichier elle touche"
            for f in (developper(c) if re.search(r"[{]", c) else [c]):
                z = ecriture_sensible(_resoudre(f, ici), racine) if f != "/dev/null" else None
                if z:
                    return (f"« {f} » est dans {z} : la session n'y écrit pas (le moteur, le harnais ou la mécanique du "
                            f"fonds){voie_detacher(f, ici, racine)}")
        if verbe in ECRIVAINS_CACHES:
            script = None                                              # le script lancé : son chemin, pas son texte
            if verbe in ("python", "python3", "uv", "uvx"):
                script = next((i for i, m in enumerate(mt[1:], 1) if m.texte.endswith(".py")), None)
            mots_vus = [m.texte for i, m in enumerate(mt[1:], 1) if i != script]
            z = ZONE_TEXTE.search(_cf(" ".join(mots_vus) + " " + " ".join(heredocs)))
            if z:
                return (f"« {verbe} » et « {z.group(2)} » dans le même texte : un programme n'écrit ni la mécanique du "
                        f"fonds, ni le moteur, ni le harnais" + (" — pour seulement LIRE un fichier, prends l'outil de "
                        "lecture de fichiers (Read), jamais refusé ici" if verbe in LECTEURS_POSSIBLES else ""))
        for f, meta, _b in formes:
            if re.search(r"(^|/)\.solo(/|$)", _cf(f)):
                return "« .solo/ » : le journal et les ouvertures ne se touchent que par `fonds` (lectures, ouvrir, fermer)"
            if meta:
                raison = motif_vers_prive(f, ici, r)
                if raison:
                    return raison
                if r is not None and _chemin_lu(f):               # E1 (Rex) : le glob développé pour de vrai
                    trouves = verrou_xargs.developper_glob(f, ici)
                    if trouves is None:
                        return f"« {f} » désigne plus de {verrou_xargs.PLAFOND_GLOB} fichiers : un motif plus précis"
                    for x in trouves:
                        p = _resoudre(x, ici)
                        z = prive_de(p, r)
                        if z:
                            lectures_privees.append((verbe, mt, p, z))
                        elif p.is_file() and os.stat(p).st_nlink > 1 and not _dans(p, r / ".git"):
                            return f"« {x} » a plusieurs noms (lien dur) : il ne se lit pas en direct"
        if verbe == "git":
            raison = git(mt, ici, racine)
            if raison:
                return raison
        # lectures : privé nommé, fouille de la racine, lien dur
        lus, recursif = _lus(verbe, mt) if verbe in LECTEURS else ([], False)
        if r is not None and verbe not in SUR_LA_RACINE:                 # F (Rex) : toute l'instance, par n'importe qui
            for f in (lus if verbe in LECTEURS else [m.texte for m in mt[1:] if _chemin_lu(m.texte)]):
                p = _resoudre(re.split(r"[*?\[]", f, 1)[0] or ".", ici)
                if _cf(p) == _cf(r) or _dans(r, p):
                    return (f"« {f} » désigne toute l'instance (ou au-dessus) : {verbe} n'y travaille pas en bloc — un "
                            f"dossier nommé")
        if verbe in ECRIVAINS and verbe not in LECTEURS:
            lus = [m.texte for m in mt[1:] if _chemin_lu(m.texte)]
        lus += fichiers_f
        for op, x in redir:
            if op in ("<", "<>", "0<") and x.texte:
                lus.append(x.texte)
        for f, _, base in formes:
            if not _chemin_lu(f) or f == "/dev/null":
                continue
            try:
                p = _resoudre(f.split("*", 1)[0].split("?", 1)[0].split("[", 1)[0] or ".", base)
            except Refus as e:
                return str(e)
            z = prive_de(p, r)
            if z:
                lectures_privees.append((verbe, mt, p, z))
            elif r is not None and f in lus and p.is_file() and _dans(p, r) and not _dans(p, r / ".git"):
                try:
                    if os.stat(p).st_nlink > 1:
                        return f"« {f} » a plusieurs noms (lien dur) : il ne se lit pas en direct"
                except OSError:
                    pass
        for f in lus:
            try:
                p = _resoudre(f.split("*", 1)[0].split("?", 1)[0] or ".", ici)
            except Refus as e:
                return str(e)
            if r is not None and recursif and (_cf(p) == _cf(r) or _dans(r, p)):
                return (f"« {f} » fouille toute l'instance, dossiers privés compris : une recherche se fait sur un dossier "
                        f"nommé, pas sur « . »")
            if recursif and r is not None:
                for n in MECANIQUE:
                    if p.is_dir() and _dans(p, r / n):
                        return (f"« {f} » fouille {n}/, la mécanique de l'instance : elle ne se fouille pas en bloc. Une "
                                f"action, une décision ou une relance du suivi → `fonds pour` (ou `status`) ; un réglage → "
                                f"le fichier nommé ({n}/<fichier>)")
    # le nom : tout le texte (heredocs compris), hors des segments de module
    nomme = MOT_PRIVE.search(_texte_hors_modules(mots, heredocs, racine, ici)) or MOT_PRIVE.search(_cf(" ".join(noms_formes)))
    if lectures_privees or nomme:
        if not lectures_privees:
            return _refus_nom(nomme.group(1))
        for verbe, mt, p, z in lectures_privees:
            skill = ouvert_pour(p, ouverts)
            if not skill:
                return _refus_prive(z.name, p)
            pur = (verbe in LECTEURS and verbe not in COPIEURS) or script_de_skill(mt, skill, racine, ici)
            if not pur or ecrit:
                return (f"{z.name}/ est ouvert pour {skill} en lecture seule : ni copie, ni déplacement, ni écriture "
                        f"vers un autre dossier")
        reste = MOT_PRIVE.search(_texte_hors_chemins_ouverts(mots, heredocs, racine, ici, ouverts))
        if not reste:
            reste = next((m for f in noms_formes if (m := MOT_PRIVE.search(_cf(f)))
                          and not (_chemin_lu(f) and ouvert_pour(_resoudre(f, ici), ouverts))), None)
        if reste:
            return _refus_nom(reste.group(1))
    return None


# A (fondateur, « 1 » du 17/12, check Rex) : le nom d'un dossier privé dans un TEXTE n'est plus un refus. Liste fermée des
# emplacements de texte ; le code (interprètes, programmes d'awk/sed/jq, ce qui lance une commande) garde la règle du mot,
# et chaque emplacement reste jugé comme un chemin, sauf le motif d'une recherche et le nom cherché par find.
GREPS = {"grep", "egrep", "fgrep", "rg", "ag", "ack"}
LANCEURS = INTERPRETES | {"awk", "gawk", "sed", "jq", "yq", "find", "xargs", "parallel", "ssh", "script", "watch", "timeout",
                          "gtimeout", "make", "open", "xcrun", "expect", "at", "batch", "crontab", "launchctl", "screen",
                          "tmux", "su", "doas", "sudo", "git", "env", "nohup", "nice", "time", "caffeinate", "command", "exec"}
FIND_NOMS = {"-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename"}


def textes_libres(verbe, mt):
    """(indices hors de la règle du mot, indices hors de la règle du chemin) d'un segment — `mt[0]` est le verbe."""
    mot, chemin = set(), set()
    t = [m.texte for m in mt]
    if verbe in GREPS:
        motif_pris = False
        for i in range(1, len(t)):
            if t[i] in ("-e", "--regexp") and i + 1 < len(t) and not mt[i + 1].meta:
                mot.add(i + 1)
                chemin.add(i + 1)
                motif_pris = True
            elif t[i].startswith("--regexp="):
                mot.add(i)
                motif_pris = True
            elif t[i] in ("-f", "--file") or t[i].startswith("--file="):
                motif_pris = True
        premier = next((i for i in range(1, len(t)) if not t[i].startswith("-")), None)
        if not motif_pris and premier is not None and not mt[premier].meta:
            mot.add(premier); chemin.add(premier)
    elif verbe in ("echo", "printf"):
        mot |= {i for i in range(1, len(t)) if not mt[i].meta}
    elif verbe == "find":
        mot |= {i + 1 for i in range(1, len(t) - 1) if t[i] in FIND_NOMS and not mt[i + 1].meta}
        chemin |= {i + 1 for i in range(1, len(t) - 1) if t[i] in FIND_NOMS and not mt[i + 1].meta}
    if verbe not in LANCEURS:                                       # une phrase citée : un texte, jugée comme un chemin
        mot |= {i for i in range(1, len(t)) if " " in t[i] and not mt[i].meta}       # cité ou échappé : un texte
    return mot, chemin


def _valeurs(f, verbe, ici, racine):
    """Les chemins portés par un mot : `--opt=val`, `cle=val` (dd if=), `-Xval`, et pour git `rev:chemin` (depuis la
    racine du dépôt, ou depuis ici s'il commence par ./ ou ../)."""
    out = []
    m = re.match(r"^(--?[\w-]+|\w+)=(.+)$", f)
    if m:
        out.append((m.group(2), ici))
    elif re.match(r"^-[A-Za-z]", f) and len(f) > 2 and not f.startswith("--") and not (verbe in GREPS and f[1] == "e"):
        out.append((f[2:], ici))
    if verbe == "git" and ":" in f and not f.startswith((":", "-")):
        c = f.split(":", 1)[1]
        out.append((c, ici if c.startswith(("./", "../")) else (racine or ici)))
    return out


def _sans_exempts(mt):
    verbe, kv = verbe_de(mt)
    if verbe == "git":
        exempts, _ = exemptions_git(mt[kv:])
    else:
        exempts, _ = textes_libres(verbe, mt[kv:])
    return mt[:kv] + [m for i, m in enumerate(mt[kv:]) if i not in exempts]


def _heredocs_textes(mots):
    """Les corps de heredoc sont du texte quand aucun segment de la commande ne lance de code (A, check Rex)."""
    for seg in segments(mots):
        mt, _ = _textes(seg)
        if mt and verbe_de(mt)[0] in LANCEURS:
            return False
    return True


def _texte_hors_modules(mots, heredocs, racine, ici):
    morceaux = []
    for seg in segments(mots):
        mt, redir = _textes(seg)
        _, kv = verbe_de(mt)
        if mt and kv == 0 and commande_de_module(mt, redir, racine, ici):
            continue
        morceaux += [m.texte for m in _sans_exempts(mt)] + [x.texte for _, x in redir]
    return _cf(" ".join(morceaux) + " " + ("" if _heredocs_textes(mots) else " ".join(heredocs)))


def _texte_hors_chemins_ouverts(mots, heredocs, racine, ici, ouverts):
    """Le texte sans les mots qui se résolvent dans une ouverture : un nom privé qui reste est un nom en clair."""
    morceaux = []
    for seg in segments(mots):
        mt, redir = _textes(seg)
        _, kv = verbe_de(mt)
        if mt and kv == 0 and commande_de_module(mt, redir, racine, ici):
            continue
        for m in _sans_exempts(mt) + [x for _, x in redir]:
            try:
                if _chemin_lu(m.texte) and ouvert_pour(_resoudre(m.texte, ici), ouverts):
                    continue
            except Refus:
                pass
            morceaux.append(m.texte)
    return _cf(" ".join(morceaux) + " " + ("" if _heredocs_textes(mots) else " ".join(heredocs)))


def _refus_nom(nom):
    return (f"la commande nomme « {nom} », un dossier privé de l'instance : elle ne passe pas par le shell, même comme "
            f"motif de recherche ou pour y écrire. {_porte(nom)}")


def _refus_prive(nom, p):
    return f"« {p.name} » est dans le dossier privé {nom}/ : il ne se lit pas en direct. {_porte(nom)}"


_porte = contrat.porte


def juger_outil(entree, racine, maintenant=None, reg=None):
    """Read, Grep, Glob sous Claude Code : même règle que le shell, sur le chemin ou le motif."""
    x = entree.get("tool_input") or {}
    ici = Path(entree.get("cwd") or racine or ".")
    nom = entree.get("tool_name") or ""
    r = Path(_n(racine)) if racine else None
    ouverts = contrat.ouverts(racine, maintenant, reg) if racine else []
    if nom == "Glob":
        base, motif = str(x.get("path") or "."), str(x.get("pattern") or "")
        cible = motif if motif.startswith("/") else str(Path(base) / motif)
        for f in developper(cible):
            raison = motif_vers_prive(f, ici, r)
            if raison:
                return raison
            p = _resoudre(re.split(r"[*?\[]", f, 1)[0] or ".", ici)
            z = prive_de(p, r)
            if z and not ouvert_pour(p, ouverts):
                return _refus_prive(z.name, p)
            if "**" in f and r is not None:
                if _cf(p) == _cf(r) or _dans(r, p):
                    return f"« {motif} » fouille toute l'instance : un motif part d'un dossier nommé"
                for n in MECANIQUE:
                    if _dans(p, r / n):
                        return f"« {motif} » fouille {n}/, la mécanique de l'instance : un fichier nommé seulement"
        return None
    cible = x.get("file_path") or x.get("path") or ("." if nom == "Grep" else "")
    if not cible:
        return None
    p = _resoudre(str(cible), ici)
    z = prive_de(p, r)
    if z:
        return None if ouvert_pour(p, ouverts) else _refus_prive(z.name, p)
    if r is None:
        return None
    if nom == "Grep" and (_cf(p) == _cf(r) or _dans(r, p)):
        return f"« {cible} » : une recherche sur toute l'instance fouille aussi les dossiers privés — un dossier nommé"
    if nom == "Grep" and p.is_dir():
        for n in MECANIQUE:
            if _dans(p, r / n):
                return f"« {cible} » fouille {n}/, la mécanique de l'instance : un fichier nommé seulement"
    if p.is_file() and _dans(p, r) and not _dans(p, r / ".git"):
        try:
            if os.stat(p).st_nlink > 1:
                return f"« {cible} » a plusieurs noms (lien dur) : il ne se lit pas en direct"
        except OSError:
            pass
    return None


PATCH_CHEMIN = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", re.M)


def _cibles_du_patch(texte):
    """Les fichiers qu'un patch de Codex (apply_patch) touche, ou None s'il ne se lit pas (S42, 01/12/2026)."""
    if not isinstance(texte, str) or "*** Begin Patch" not in texte:
        return None
    cibles = PATCH_CHEMIN.findall(texte)
    return cibles or None


def juger_ecriture(entree, racine):
    """Write, Edit, MultiEdit, NotebookEdit sous Claude Code, apply_patch sous Codex (S42) : la mécanique, le moteur et
    le harnais."""
    x = entree.get("tool_input") or {}
    if entree.get("tool_name") == "apply_patch":
        cibles = _cibles_du_patch(x.get("command"))
        if cibles is None:
            return "un patch dont on ne lit pas les fichiers (*** Add/Update/Delete File, *** Move to) : refusé par prudence"
    else:
        cibles = [x.get("file_path") or x.get("notebook_path") or ""]
    if racine is None:
        return None
    ici = Path(entree.get("cwd") or racine)
    for cible in cibles:
        if not cible:
            continue
        brut = Path(_n(os.path.normpath(Path(cible) if Path(cible).is_absolute() else ici / cible)))
        for p in (brut, _resoudre(str(cible), ici)):
            z = ecriture_sensible(p, racine)
            if z:
                return (f"« {cible} » est dans {z} : la session n'y écrit pas (le moteur, le harnais ou la mécanique du "
                        f"fonds){voie_detacher(cible, ici, racine)}")
    return None


def lectures_directes(commande, ici, racine):
    """Les fichiers de l'instance lus en direct (hors moteur et harnais) par une commande qui passe — le journal B3."""
    r = Path(_n(racine))
    out = []
    try:
        mots, _, _ = decouper(_n(commande))
    except Refus:
        return out
    ici = Path(ici)
    for seg in segments(mots):
        mt, redir = _textes(seg)
        verbe, kv = verbe_de(mt)
        mt = mt[kv:]
        if verbe in ("cd", "pushd") and len(mt) > 1:
            try:
                ici = _resoudre(mt[-1].texte, ici)
            except Refus:
                pass
            continue
        if verbe in ("bash", "sh", "zsh") and len(mt) > 2 and re.match(r"^-\w*c$", mt[1].texte):
            out += lectures_directes(mt[2].texte, ici, racine)
            continue
        if verbe not in LECTEURS or (verbe in ("cat", "tee") and any(">" in op for op, _ in redir)):
            continue
        for f in _lus(verbe, mt)[0]:
            try:
                p = _resoudre(f.split("*", 1)[0].split("?", 1)[0] or ".", ici)
            except Refus:
                continue
            if p != r and _dans(p, r) and p.exists():
                rel = p.relative_to(r).as_posix()
                if rel.split("/")[0] not in {".git", ".claude", ".agents", ".codex", ".solo", "socle", "socle_commun", "scripts"}:
                    out.append(rel)
    return out
