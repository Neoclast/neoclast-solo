#!/usr/bin/env python3
"""Hook PreToolUse — verrou des fichiers protégés (rangement, 25/11/2026).

Branché sur l'outil de commandes (`Bash`), sous Claude Code comme sous Codex. Refuse toute commande qui supprime,
déplace, écrase ou convertit un fichier protégé de `config/rangement.yml` § `proteges` (une extension de la liste, ou
un chemin de la liste), et toute suppression récursive d'un dossier qui en contient.

Depuis que le bac à sable écrit dans les dossiers rangés (décision du 25/11/2026 : « ouvrir + verrou durci »), il
refuse aussi toute commande qui supprime, déplace ou écrase quoi que ce soit DANS ces dossiers (les racines et la mise
de côté de `config/rangement.yml`) : le seul chemin est `solo ranger`, sur un lot que l'utilisateur a validé. Y créer
ou y copier un fichier reste permis.

Pourquoi : un original sans perte (un enregistrement, une photo brute) ne se refait pas. L'utilisateur peut dire oui
trop vite à une proposition de « gagner de la place » ; le refus ne dépend donc ni de la proposition ni de son accord
dans la conversation. S'il veut vraiment supprimer ou convertir un de ces fichiers, il le fait lui-même.

Ce verrou est un filet, pas un mur : il lit la ligne de commande, pas ce qu'un programme arbitraire fera. Le rangement
de l'assistant passe par `solo ranger`, qui refuse ces fichiers dans son propre code.
Le privé (lot B du fonds, FB-6 puis décision 2 B du 01/12/2026) vit dans `verrou_prive.py`, le contrat de `.solo/`
dans `contrat_solo.py` : ce fichier les appelle. Sous Claude Code, le même script garde aussi Read, Grep et Glob
(`--lecture`) et l'outil d'écriture (`--ecriture` : `.solo/`, `config/fonds.yml`, le moteur, le harnais).
Refus : code 2 et la raison sur la sortie d'erreur (les deux harnais l'honorent). Toute erreur du verrou REFUSE (S26) :
une entrée illisible, une exception, un dépassement de 7 s (le harnais laisse passer au-delà de 10 s) ; une config des
originaux illisible retombe sur la liste par défaut.
Python 3.9 sans dépendance (lu par le python système).
"""
import json
import os
import re
import unicodedata
import shlex
import sys
from pathlib import Path

_RACINE = [None]                                                 # l'instance, trouvée par `racine_de` (S28)
DEFAUT = ("wav", "aiff", "aif", "flac", "alac", "dsf", "dng", "cr2", "cr3", "nef", "arw", "raf", "orf", "rw2")
DETRUIT = {"rm", "unlink", "shred", "srm", "trash", "rmtrash", "mv", "truncate", "rsync"}
CONVERTIT = {"ffmpeg", "afconvert", "sox", "lame", "flac", "oggenc", "opusenc", "faac", "xld", "sips", "magick",
             "convert", "mogrify", "avconvert", "HandBrakeCLI"}
SEPARATEURS = {";", "&&", "||", "|", "&", "(", ")"}
PLAFOND = 20000
sys.path.insert(0, str(Path(__file__).absolute().parent))


def proteges(chemin=None):
    """(extensions, chemins) lus sans PyYAML : liste en ligne `[a, b]` ou en bloc `- a`, sous `proteges:`."""
    chemin = chemin or Path(_RACINE[0] or ".") / "config/rangement.yml"
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError:
        return set(DEFAUT), []
    m = re.search(r"(?ms)^proteges:[^\n]*\n(.*?)(?=^\S|\Z)", texte)
    bloc = re.sub(r"(?m)[ \t]+#.*$", "", m.group(1)) if m else ""

    def liste(cle):
        k = re.search(r"(?ms)^\s+" + cle + r":\s*(.*?)(?=^\s+\w+:|\Z)", bloc)
        if not k:
            return None
        corps = k.group(1)
        if "[" in corps:
            return [x.strip().strip("\"'") for x in corps[corps.index("[") + 1:corps.rindex("]")].split(",") if x.strip()]
        return [x.strip().strip("\"'") for x in re.findall(r"(?m)^\s*-\s*(.+?)\s*$", corps)]

    exts = liste("extensions")
    return ({e.lower().lstrip(".") for e in exts} if exts is not None else set(DEFAUT),
            [Path(os.path.expanduser(c)).resolve() for c in (liste("chemins") or [])])


def zones(chemin=None):
    """Les dossiers rangés : les racines et la mise de côté de la config (liste en bloc ou en ligne), résolus."""
    chemin = chemin or Path(_RACINE[0] or ".") / "config/rangement.yml"
    try:
        texte = re.sub(r"(?m)[ \t]+#.*$", "", chemin.read_text(encoding="utf-8"))
    except OSError:
        return []
    out = []
    m = re.search(r"(?ms)^racines:[ \t]*(.*?)(?=^\S|\Z)", texte)
    if m:
        corps = m.group(1)
        out += ([x.strip() for x in corps[corps.index("[") + 1:corps.rindex("]")].split(",")] if "[" in corps
                else re.findall(r"(?m)^\s*-\s*(.+?)\s*$", corps))
    m = re.search(r"(?m)^mise_de_cote:[ \t]*(.+?)\s*$", texte)
    if m:
        out.append(m.group(1))
    return [Path(os.path.expanduser(x.strip().strip("\"'"))).resolve() for x in out if x.strip().strip("\"'")]


def _mots(commande):
    try:
        lex = shlex.shlex(commande, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:                                             # guillemet non fermé : découpe simple, sans rien perdre
        return re.split(r"\s+", commande)


def _segments(mots):
    seg = []
    for m in mots:
        if m in SEPARATEURS or set(m) <= set(";&|()"):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(m)
    if seg:
        yield seg


def _verbe(seg):
    """Le programme d'un segment, sans `sudo`, `env VAR=…`, `command`, `xargs`, ni son chemin."""
    for m in seg:
        if m in ("sudo", "env", "command", "exec", "nohup", "time", "xargs") or re.match(r"^\w+=", m) or m.startswith("-"):
            continue
        return os.path.basename(m)
    return ""


def _n(p):
    """Un chemin sous une seule forme Unicode (27/11, essai grandeur nature) : macOS rend les noms du disque lettre et
    accent séparés (NFD), la config et le clavier les écrivent d'un bloc (NFC) — sans ça, « Mes sons à garder » écrit
    dans la config ne protégeait pas le même dossier lu sur le disque."""
    return Path(unicodedata.normalize("NFC", str(p)))


def _dans_zone(mot, lieux, ici):
    """La zone rangée que ce mot touche (dedans, elle-même, ou au-dessus), ou None."""
    brut = mot.strip("\"'")
    if not brut or brut.startswith("-") or re.match(r"^\w+=", brut) and "/" not in brut:
        return None
    base = brut.split("*", 1)[0].split("?", 1)[0] or "."           # `~/Desktop/*.pdf` : le dossier avant le motif
    try:
        p = Path(os.path.expanduser(base))
        p = _n((p if p.is_absolute() else ici / p).resolve())
    except OSError:
        return None
    lieux = [_n(z) for z in lieux]
    for z in lieux:
        if p == z or z in p.parents or p in z.parents:
            return z
    return None


def _vise(mot, exts, chemins, recursif, ici=None):
    """La raison pour laquelle ce mot désigne un fichier protégé, ou None."""
    brut = mot.strip("\"'")
    ext = brut.rsplit(".", 1)[-1].lower().rstrip("*?]}") if "." in brut else ""
    if ext in exts:
        return f"« {brut} » est un fichier protégé (.{ext})"
    if brut.startswith("-") or not brut:
        return None
    p = Path(os.path.expanduser(brut))
    try:
        p = _n((p if p.is_absolute() or ici is None else ici / p).resolve())
    except OSError:
        return None
    chemins = [_n(c) for c in chemins]
    for c in chemins:
        if p == c or c in p.parents or p in c.parents:
            return f"« {brut} » touche un chemin protégé ({c})"
    if recursif and p.is_dir():
        vus = 0
        for _, _, noms in os.walk(p):
            for n in noms:
                vus += 1
                if "." in n and n.rsplit(".", 1)[-1].lower() in exts:
                    return f"le dossier « {brut} » contient un fichier protégé ({n})"
            if vus > PLAFOND:
                return (f"le dossier « {brut} » est trop grand pour être vérifié : pas de suppression en bloc"
                        if recursif == "supprime" else None)
    return None


def decider(commande, exts, chemins, lieux=(), ici=None):
    """Rend None (laisser passer) ou la raison du refus. `lieux` : les dossiers rangés ; `ici` : le dossier courant,
    suivi de `cd` en `cd` le long de la commande."""
    ici = Path(ici or Path.cwd())
    passage = ("ne se fait pas par une commande : le rangement passe par `/clean-ordinateur` (`solo ranger`), sur un lot "
               "validé par l'utilisateur, et chaque geste s'y annule.")
    for seg in _segments(_mots(commande)):
        verbe = _verbe(seg)
        if verbe in ("cd", "pushd") and len(seg) > 1:
            try:
                cible = Path(os.path.expanduser(seg[-1].strip("\"'")))
                ici = (cible if cible.is_absolute() else ici / cible).resolve()
            except OSError:
                pass
            continue
        if verbe in ("bash", "sh", "zsh", "dash", "fish"):         # `bash -lc "…"` : la commande est dans l'argument
            for i, m in enumerate(seg[:-1]):
                if re.match(r"^-\w*c$", m):
                    r = decider(seg[i + 1], exts, chemins, lieux, ici)
                    if r:
                        return r
            continue
        efface = (verbe in DETRUIT - {"rsync"} or (verbe == "find" and ("-delete" in seg or "-exec" in seg))
                  or (verbe == "rsync" and any(m.startswith(("--delete", "--remove-source-files")) for m in seg))
                  or (verbe == "git" and any(m in ("rm", "clean") for m in seg[1:3])))
        convertit = verbe in CONVERTIT
        ecrase = [seg[i + 1] for i, m in enumerate(seg[:-1]) if m in (">", ">|")] + \
                 [m.split("=", 1)[1] for m in seg if verbe == "dd" and m.startswith("of=")]
        for cible in ecrase:
            r = _vise(cible, exts, chemins, False, ici)
            if r:
                return f"{r} : il ne s'écrase pas."
            z = _dans_zone(cible, lieux, ici)
            if z and Path(os.path.expanduser(cible.strip("\"'"))).name and (ici / os.path.expanduser(cible.strip("\"'"))).exists():
                return f"écraser « {cible} » dans {z} {passage}"
        if not (efface or convertit):
            continue
        recursif = "deplace" if verbe == "mv" else "supprime" if verbe in ("rm", "find", "rsync", "git") else False
        for m in seg[1:]:
            r = _vise(m, exts, chemins, recursif, ici)
            if r:
                quoi = "ne se convertit pas, dans aucun format" if convertit else "ne se supprime pas et ne se déplace pas"
                return (f"{r} : il {quoi} par l'assistant. Si l'utilisateur le veut vraiment, il le fait lui-même ; "
                        "la liste est dans config/rangement.yml § proteges.")
        if efface:
            for m in seg[1:]:
                z = _dans_zone(m, lieux, ici)
                if z:
                    return f"« {m} » est dans un dossier rangé ({z}) : supprimer ou déplacer {passage}"
    return None


# ── le privé : décision 2 B, décision 3 A (verrou_prive.py, contrat_solo.py) ──

def _prive():
    import verrou_prive
    return verrou_prive


def _contrat():
    import contrat_solo
    return contrat_solo


PRIVES = ("famille", "compta", "experts")                        # vérifié égal à contrat_solo.PRIVES et fonds.PRIVES
JOURNAL = ".solo/lectures.log"
OUVERTS = ".solo/prive-ouvert"


def lecture_privee(commande, ici=None, racine=None, maintenant=None, reg=None):
    """None ou la raison du refus d'une commande shell, au regard du privé (API des tests)."""
    try:
        return _prive().juger(commande, Path(ici or Path.cwd()), racine, maintenant, reg)
    except _prive().Refus as e:
        return f"commande illisible pour le verrou ({e}) : refusée par prudence"


def lecture_outil(entree, racine=None, maintenant=None, reg=None):
    try:
        return _prive().juger_outil(entree, racine, maintenant, reg)
    except _prive().Refus as e:
        return str(e)


def lectures_directes(commande, ici=None, racine=None):
    return _prive().lectures_directes(commande, Path(ici or Path.cwd()), racine) if racine else []


def _instance(p):
    try:
        return p if p and (Path(p) / "config/instance.yml").is_file() else None
    except OSError:
        return None


def racine_de(entree):
    """L'instance (S28) : CLAUDE_PROJECT_DIR, sinon le chemin NON résolu de ce script (`<racine>/scripts/hooks/…`,
    comme le câblage de Codex l'appelle), sinon le dépôt git du dossier de travail. Aucune : None."""
    cands = [os.environ.get("CLAUDE_PROJECT_DIR")]
    if sys.argv and sys.argv[0].endswith("verrou_fichiers.py"):
        cands.append(str(Path(sys.argv[0]).absolute().parents[2]))
    for c in cands:
        if c and _instance(Path(c)):
            return Path(c).absolute()
    x = entree.get("tool_input") or {}
    for d in (x.get("workdir"), entree.get("cwd")):
        if not d:
            continue
        try:
            import subprocess
            top = subprocess.run(["git", "-C", str(d), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                                 timeout=3, stdin=subprocess.DEVNULL).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            continue
        if top and _instance(Path(top)):
            return Path(top)
    return None


def _juger(entree, mode):
    """(raison ou None, chemins lus à noter)."""
    racine = racine_de(entree)
    _RACINE[0] = racine
    x = entree.get("tool_input") or {}
    if mode == "--lecture":
        raison = lecture_outil(entree, racine)
        cible = x.get("file_path") or x.get("path")
        lus = lectures_directes("cat " + shlex.quote(str(cible)), entree.get("cwd") or racine, racine) if cible and not raison else []
        return raison, lus
    if mode == "--ecriture":
        return _prive().juger_ecriture(entree, racine), []
    commande = x.get("command") or ""
    if isinstance(commande, list):                                 # Codex peut donner la commande en liste de mots
        commande = " ".join(shlex.quote(str(m)) for m in commande)
    commande = unicodedata.normalize("NFC", str(commande))
    if not commande.strip():
        return None, []
    base = Path(entree.get("cwd") or racine or Path.cwd())
    ici = base / x["workdir"] if x.get("workdir") else base        # S28 : Codex dit où la commande tourne
    if x.get("workdir") and _prive().MOT_PRIVE.search(unicodedata.normalize("NFC", str(x["workdir"])).casefold()):
        return _prive()._refus_nom("".join(_prive().MOT_PRIVE.findall(str(x["workdir"]).casefold())[:1])), []
    raison = decider(commande, *proteges(), zones(), ici) or lecture_privee(commande, ici, racine)
    return raison, ([] if raison or not racine else lectures_directes(commande, ici, racine))


def main():
    import signal

    def trop_long(*_):
        raise TimeoutError("plus de 7 s")

    try:
        signal.signal(signal.SIGALRM, trop_long)
        signal.alarm(7)
        mode = next((a for a in sys.argv[1:] if a in ("--lecture", "--ecriture")), "")
        entree = json.load(sys.stdin)
        if not isinstance(entree, dict):
            raise ValueError("entrée inattendue")
        raison, lus = _juger(entree, mode)
        if lus and _RACINE[0]:
            _contrat().noter(lus, _RACINE[0])
        signal.alarm(0)
    except Exception as e:                                         # S26 : jamais laisser passer ce qu'on n'a pas jugé
        print(f"VERROU_FICHIERS · le verrou n'a pas pu juger cette action ({type(e).__name__}) : refusée par "
              "prudence. Réessayer sous une forme plus simple (un fichier nommé, une commande de module).", file=sys.stderr)
        return 2
    if raison:
        print("VERROU_FICHIERS · " + raison, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
