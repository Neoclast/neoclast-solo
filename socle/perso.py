#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""La zone personnelle d'une instance et son registre `config/perso.yml` (25/11/2026).

La règle (README du moteur, § Alignement) : une instance suit son moteur ; elle ne s'en écarte que pour une consigne
personnelle de son utilisateur que solo ne sait pas encore porter. Cet écart vit ICI, à un endroit que la mise à jour
ne touche jamais :

- **où** : aux endroits natifs du harnais, en VRAIS fichiers (jamais un lien vers le moteur) —
  `.claude/skills/<nom>/` (avec `SKILL.md`), `.claude/commands/<nom>.md`, `.claude/agents/<nom>.md` ;
- **déclaré** : une entrée de `config/perso.yml` — chemin, type, ce que ça fait, pourquoi solo ne le porte pas,
  depuis quand. C'est l'assistant qui inscrit, au moment où il crée (aucun geste de l'utilisateur).

Ce que le registre permet ensuite : `doctor` distingue le perso déclaré d'une dérive ; la mise à jour compare le perso
aux nouveautés du moteur ; le perso a son pointeur sous Codex. Un nom déjà pris par le moteur est refusé : il
masquerait la commande, le skill ou l'agent du moteur (sous Codex, une commande devient un skill du même nom).

    solo perso                                  la liste, avec l'état de chaque entrée (✅ présent · ❌ absent) ; une
                                                entrée sans canevas y est signalée une fois (C-039)
    solo perso inscrire <chemin> [--canevas <nom-court>] --quoi "…" --pourquoi "…"
                                                sans canevas rattaché : inscrit, et averti (jamais un refus)
    solo perso inscrire <chemin> --depuis <brouillon> …   C-063 E : copie le brouillon à sa place, inscrit, commite
                                                (une seule ligne `!` quand le bac à sable refuse l'écriture dans .claude/)
    solo perso canevas <chemin> <nom-court|non> rattache son canevas après coup (« non » : pas de canevas, tu)
    solo perso retirer <chemin>                 retire l'entrée (le fichier, lui, reste)
    solo perso garder <chemin> [<commande:nom>] « je garde le mien » face à ce que la mise à jour a signalé
                                                (sans clé : face à tout le moteur, pour ce fichier)
    solo perso detacher <commande> --quoi "…" --pourquoi "…"
                                                garder à soi une commande du moteur (avant qu'il la retire)

`detacher` (10/12/2026, friction de la V1 vue sur une instance réelle) : garder pour soi une commande du moteur
demandait de faire du lien un vrai fichier — geste que le verrou des fichiers refuse à la session, puisque le lien
mène dans le moteur — puis de l'inscrire, ce que `inscrire` refuse tant que le moteur porte le nom. C'est le moteur
qui joue ce geste ici, en une fois : le texte lu à travers le lien devient un vrai fichier de l'instance (un seul
renommage par-dessus le lien, jamais un moment sans fichier ; le fichier du moteur n'est pas touché), l'entrée est
inscrite — seul endroit où un nom encore porté par le moteur est accepté, puisque c'est sa copie — et le pointeur
Codex suit. Seulement une commande : un skill est un dossier, qu'un renommage ne pose pas par-dessus un lien.
"""
from __future__ import annotations

import argparse
from datetime import date
import os
from pathlib import Path
import re
import sys

import yaml

MOTEUR = Path(__file__).resolve().parents[1]
REGISTRE = "config/perso.yml"
NOM = r"[a-z0-9][a-z0-9-]*"
FORMES = (("skill", re.compile(rf"\.claude/skills/({NOM})")),
          ("commande", re.compile(rf"\.claude/commands/({NOM})\.md")),
          ("agent", re.compile(rf"\.claude/agents/({NOM})\.md")))
ENTETE = ("# Ce qui est à l'utilisateur de cette instance et que le moteur ne porte pas encore (zone personnelle).\n"
          "# Géré par `perso inscrire` / `perso retirer` ; la mise à jour du moteur ne touche jamais ces fichiers.\n")


class Refus(ValueError):
    pass


def forme(chemin: str) -> tuple[str, str]:
    """(type, nom) d'un chemin de la zone personnelle ; Refus pour tout autre chemin."""
    c = chemin.strip().rstrip("/")
    for t, motif in FORMES:
        m = motif.fullmatch(c)
        if m:
            return t, m.group(1)
    raise Refus(f"{chemin} : la zone personnelle, c'est .claude/skills/<nom>/, .claude/commands/<nom>.md ou "
                ".claude/agents/<nom>.md (nom en minuscules, chiffres et tirets)")


def pris_par_le_moteur(nom: str, moteur: Path = MOTEUR) -> str | None:
    """Le chemin du moteur qui porte déjà ce nom (commande, skill ou agent), sinon None."""
    for p in (f".claude/commands/{nom}.md", f".claude/skills/{nom}", f".claude/agents/{nom}.md"):
        if (moteur / p).exists():
            return p
    # Les commandes que le socle commun pose dans chaque instance (`/problem`…) : présentes dans le moteur assemblé,
    # pas forcément dans sa source. Lues dans init.reglages_socle(), jamais recopiées ici.
    sys.path.insert(0, str(MOTEUR / "socle"))
    import init
    for op in init.reglages_socle():
        if op[0] == "lien" and str(op[1]).startswith(".claude/commands/") and Path(op[1]).stem == nom:
            return str(op[1])
    return None


def lire(racine: Path) -> list[dict]:
    p = racine / REGISTRE
    if not p.is_file():
        return []
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise Refus(f"{REGISTRE} illisible ({e}) : rien n'est écrit")
    entrees = d.get("perso") if isinstance(d, dict) else None
    if entrees is None:
        return []
    if not isinstance(entrees, list) or not all(isinstance(e, dict) and e.get("chemin") for e in entrees):
        raise Refus(f"{REGISTRE} : la clé `perso` doit être une liste d'entrées avec un `chemin`")
    return entrees


def ecrire(racine: Path, entrees: list[dict]) -> None:
    p = racine / REGISTRE
    p.parent.mkdir(parents=True, exist_ok=True)
    corps = yaml.safe_dump({"perso": entrees}, allow_unicode=True, sort_keys=False, width=110)
    tmp = p.with_suffix(".yml.tmp")
    tmp.write_text(ENTETE + corps, encoding="utf-8")
    tmp.replace(p)


def chemins(racine: Path) -> set[str]:
    """Les chemins déclarés personnels (pour doctor, la mise à jour, le miroir Codex)."""
    return {str(e["chemin"]).rstrip("/") for e in lire(racine)}


def canevas_du_skill(racine: Path, nom: str) -> str | None:
    """Le nom court d'un canevas posé qui porte `skill: <nom>` (le canevas du skill lui-même), sinon None."""
    import yaml
    import canevas_maison
    for f in canevas_maison.fichiers(racine).values():
        try:
            if (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("skill") == nom:
                return f.stem
        except Exception:
            continue
    return None


# --- Le canevas d'abord (C-039, GO du 11/12/2026) ------------------------------------------------------------------
# « que la méthode de solo puisse toujours prendre en compte de créer un canvas lorsqu'on crée une commande ou un
# skills » : tout outil de la zone personnelle a son canevas, rattaché dans son entrée (`canevas: <nom-court>`).
# Sans lui, l'inscription se fait et le dit (jamais un refus : plus réversible) ; un ancien sans canevas est signalé
# UNE fois (`canevas_propose: <date>`), et `canevas: non` dit « pas de canevas pour celui-ci » pour toujours.
SANS = "non"
PROPOSE = "canevas_propose"
NOM_COURT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def verifier_canevas(racine: Path, nom_court: str) -> str:
    """Le nom court d'un canevas POSÉ dans l'instance ; Refus sinon (rien n'est écrit)."""
    sys.path.insert(0, str(MOTEUR / "socle"))
    import canevas
    n = (nom_court or "").strip()
    if n == SANS:
        raise Refus(f"« {SANS} » n'est pas un canevas : pour dire « pas de canevas pour celui-ci », "
                    f"`perso canevas <chemin> {SANS}` après l'inscription")
    if not NOM_COURT.fullmatch(n) or n == "exemple":
        raise Refus(f"--canevas {nom_court!r} : le nom court d'un canevas posé (minuscules, chiffres, tirets)")
    tous = canevas.maison.fichiers(racine)
    if n not in tous:
        poses = ", ".join(tous)
        raise Refus(f"aucun canevas « {n} » dans {canevas.DOSSIER}/ (posés : {poses or 'aucun'}) : construis-le d'abord "
                    "(skill `canevas`, puis `canevas poser`), rien n'est inscrit")
    return n


def canevas_de(racine: Path, e: dict) -> str | None:
    """Le canevas d'une entrée : son champ `canevas` (ou `non`), sinon un canevas posé qui la nomme (`skill: <nom>`)."""
    if str(e.get("canevas") or "").strip():
        return str(e["canevas"]).strip()
    try:
        return canevas_du_skill(racine, forme(str(e["chemin"]))[1])
    except Refus:
        return None


def sans_canevas(racine: Path, e: dict, cli: str = "", detache: bool = False) -> str:
    """La ligne dite à l'inscription d'une entrée qui n'a pas de canevas ; vide si elle en a un (ou `non`)."""
    if canevas_de(racine, e):
        return ""
    c = str(e["chemin"]).rstrip("/")
    geste = f"`{cli + ' ' if cli else ''}perso canevas {c} <nom-court>`"
    if detache:                                     # une copie du moteur, pas une création : une information
        return (f"ℹ️ aucun canevas rattaché à {c} : c'est une copie du moteur, pas une création ; si tu la fais "
                f"évoluer, son canevas d'abord (skill `canevas`), puis {geste}")
    return (f"⚠️ aucun canevas rattaché à {c} : on le fait ? (skill `canevas` : ses cases en un seul écran, "
            f"avec `skill: {forme(c)[1]}`), puis {geste}")


def rattacher(racine: Path, chemin: str, nom_court: str) -> dict:
    """`perso canevas <chemin> <nom-court | non>` : rattache après coup (ou dit « pas de canevas »). Refus sans écrire."""
    c = chemin.strip().rstrip("/")
    n = SANS if (nom_court or "").strip() == SANS else verifier_canevas(racine, nom_court)
    entrees = lire(racine)
    for e in entrees:
        if str(e["chemin"]).rstrip("/") == c:
            e["canevas"] = n
            e.pop(PROPOSE, None)
            ecrire(racine, entrees)
            return e
    raise Refus(f"{c} n'est pas inscrit : `perso inscrire {c} --canevas <nom-court> --quoi \"…\" --pourquoi \"…\"`")


def rattrapage(racine: Path, jour: date | None = None, marquer: bool = True, cli: str = "") -> str:
    """Les entrées sans canevas, une ligne chacune, dites UNE fois : la marque `canevas_propose` est posée quand la
    ligne a été montrée (`marquer`), et une entrée marquée, rattachée ou dite `non` ne revient plus. Vide sinon.
    Sans bloquer l'usage : rien n'est retiré. Un fichier absent n'est pas signalé (ni marqué)."""
    entrees = lire(racine)
    a_dire = [e for e in entrees if not e.get(PROPOSE) and not canevas_de(racine, e)
              and (racine / str(e["chemin"]).rstrip("/")).exists()]
    if not a_dire:
        return ""
    p = f"{cli} " if cli else ""
    lignes = [f"🧩 {str(e['chemin']).rstrip('/')} n'a pas de canevas : on le fait ? (skill `canevas`, puis "
              f"`{p}perso canevas {str(e['chemin']).rstrip('/')} <nom-court>` ; pas besoin : "
              f"`{p}perso canevas {str(e['chemin']).rstrip('/')} {SANS}`)" for e in a_dire]
    if marquer:
        for e in a_dire:
            e[PROPOSE] = (jour or date.today()).isoformat()
        ecrire(racine, entrees)
    return "\n".join(lignes) + "\n"


def inscrire(racine: Path, chemin: str, quoi: str, pourquoi: str, jour: date | None = None,
             moteur: Path = MOTEUR, canevas: str | None = None) -> dict:
    """Inscrit (ou met à jour) une entrée. Refus sans rien écrire si le chemin n'est pas de la zone personnelle, s'il
    n'existe pas en vrai fichier dans l'instance, si le moteur porte déjà ce nom, si quoi/pourquoi manquent, ou si
    `canevas` ne nomme pas un canevas posé. Sans `canevas`, l'inscription se fait (la CLI le dit) ; réinscrire une
    entrée garde son `canevas`."""
    c = chemin.strip().rstrip("/")
    t, nom = forme(c)
    if not quoi.strip() or not pourquoi.strip():
        raise Refus("dis en une phrase ce que ça fait (--quoi) et pourquoi solo ne le porte pas (--pourquoi)")
    if canevas is not None:
        canevas = verifier_canevas(racine, canevas)
    cible = racine / c
    for parent in (racine / ".claude", cible.parent):
        if parent.is_symlink():
            raise Refus(f"{parent.relative_to(racine)} est un lien (vers le moteur, sur une instance ancienne) : un fichier "
                        "écrit là irait dans le moteur. Réaligne d'abord (`doctor` donne le geste), puis réécris-le ici")
    if cible.is_symlink():
        raise Refus(f"{c} est un lien (vers le moteur ou ailleurs) : la zone personnelle ne porte que de vrais fichiers")
    if t == "skill" and not (cible / "SKILL.md").is_file():
        raise Refus(f"{c}/SKILL.md absent : un skill est un dossier qui porte son SKILL.md")
    if t != "skill" and not cible.is_file():
        raise Refus(f"{c} absent de l'instance : écris d'abord le fichier, puis inscris-le")
    deja = pris_par_le_moteur(nom, moteur)
    if deja:
        raise Refus(f"« {nom} » est déjà pris par le moteur ({deja}) : ton {t} le masquerait. Choisis un autre nom.")
    entrees = lire(racine)
    for e in entrees:
        if str(e["chemin"]).rstrip("/") == c:
            e.update(quoi=quoi.strip(), pourquoi=pourquoi.strip())
            if canevas:
                e["canevas"] = canevas
                e.pop(PROPOSE, None)
            ecrire(racine, entrees)
            return e
    e = {"chemin": c, "type": t, "quoi": quoi.strip(), "pourquoi": pourquoi.strip(),
         "depuis": (jour or date.today()).isoformat()} | ({"canevas": canevas} if canevas else {})
    entrees.append(e)
    ecrire(racine, entrees)
    return e


PRIVES = ("famille", "compta", "experts")                 # comme PRIVES du verrou (scripts/hooks/contrat_solo.py)


def poser_depuis(racine: Path, chemin: str, depuis: str) -> Path:
    """C-063 E (v0.1.7, décision du fondateur) : le bac à sable refuse l'écriture dans `.claude/`, l'utilisateur colle
    UNE ligne `!` qui copie le brouillon à sa place ; inscription et commit suivent. Rend la cible posée. Refus sans
    rien écrire : brouillon absent, lien, dans `.claude/` ou une zone privée ; cible déjà là ; forme qui ne colle pas."""
    import shutil
    src, c = Path(depuis.strip().rstrip("/")), chemin.strip().rstrip("/")
    t, _ = forme(c)
    if src.is_absolute() or ".." in src.parts or not src.parts or src.parts[0] in (".claude", ".agents", *PRIVES):
        raise Refus(f"--depuis {depuis} : un brouillon dans l'instance, hors de .claude/, .agents/ et des zones privées "
                    f"({', '.join(PRIVES)} : rien de privé ne part dans git)")
    s_, cible = racine / src, racine / c
    if s_.is_symlink() or not s_.exists():
        raise Refus(f"--depuis {depuis} : brouillon absent (ou un lien)")
    if (t == "skill") != s_.is_dir() or (t == "skill" and not (s_ / "SKILL.md").is_file()):
        raise Refus(f"--depuis {depuis} : un skill se pose depuis un dossier qui porte son SKILL.md, une commande ou un "
                    "agent depuis un fichier .md")
    if cible.exists() or cible.is_symlink():
        raise Refus(f"{c} existe déjà : rien n'est écrasé (retire-le ou choisis un autre nom)")
    if any(p.is_symlink() for p in s_.rglob("*")) if s_.is_dir() else False:
        raise Refus(f"--depuis {depuis} : un lien dans le brouillon — seuls de vrais fichiers se posent")
    try:                                              # séance 10 : un bac à sable qui refuse rendait une trace Python
        cible.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if s_.is_dir() else shutil.copy2)(s_, cible)
    except OSError as e:
        raise Refus(f"{c} : écriture refusée ici ({e.strerror or e}). Rien n'est posé ; ton brouillon reste dans {depuis}. "
                    "Ce geste vient de toi : la même ligne, précédée de « ! »") from None
    return cible


def retirer(racine: Path, chemin: str) -> bool:
    c = chemin.strip().rstrip("/")
    entrees = lire(racine)
    import maj_custom                                 # C-074 B : jamais le seul lecteur d'un autre fichier à lui
    if (orphelins := maj_custom.seul_lecteur(racine, entrees, c)):
        raise Refus(f"{c} est le seul à lire {', '.join(orphelins)} : le retirer les laisserait orphelins. Retire-les "
                    "ensemble, ou rebranche-les d'abord sur un autre lecteur")
    restes = [e for e in entrees if str(e["chemin"]).rstrip("/") != c]
    if len(restes) == len(entrees):
        return False
    ecrire(racine, restes)
    return True


def _lien_vers_le_moteur(p: Path, moteur: Path) -> bool:
    """Le lien `p` mène-t-il dans le moteur ? Sa cible DIRECTE suffit (le moteur relie lui-même certaines commandes à
    sa copie du socle), sinon sa cible résolue — la même lecture que `doctor`."""
    bases = {str(moteur), str(moteur.resolve())}
    direct = os.path.normpath(os.path.join(str(p.parent), os.readlink(p)))
    if any(direct == b or direct.startswith(b + os.sep) for b in bases):
        return True
    try:
        return p.resolve().is_relative_to(moteur.resolve())
    except OSError:
        return False


def detacher(racine: Path, commande: str, quoi: str, pourquoi: str, jour: date | None = None,
             moteur: Path = MOTEUR) -> dict:
    """Fait d'une commande du moteur (un lien `.claude/commands/<nom>.md`) un vrai fichier de l'instance, et l'inscrit.

    Tout se vérifie avant le moindre geste ; un refus n'écrit rien. Le texte est lu à travers le lien, écrit dans un
    fichier voisin qui n'est pas une commande (pas de `.md`), puis renommé PAR-DESSUS le lien : le renommage remplace
    le lien lui-même, jamais sa cible — le fichier du moteur reste octet pour octet, et il n'y a pas un instant sans
    commande. Le nom encore porté par le moteur est accepté ici seulement : c'est sa copie qu'on garde."""
    brut = commande.strip().lstrip("/")
    c = brut if "/" in brut else f".claude/commands/{brut.removesuffix('.md')}.md"
    t, nom = forme(c)
    if t != "commande":
        raise Refus(f"{commande} : seule une commande se détache (.claude/commands/<nom>.md) ; un skill ou un agent du "
                    "moteur se réécrit dans la zone personnelle sous un autre nom, puis `perso inscrire`")
    if not quoi.strip() or not pourquoi.strip():
        raise Refus("dis en une phrase ce que fait la commande (--quoi) et pourquoi tu la gardes (--pourquoi)")
    cible = racine / c
    for parent in (racine / ".claude", cible.parent):
        if parent.is_symlink():
            raise Refus(f"{parent.relative_to(racine)} est un lien (vers le moteur, sur une instance ancienne) : un fichier "
                        "écrit là irait dans le moteur. Réaligne d'abord (`doctor` donne le geste)")
    if not cible.is_symlink():
        if cible.is_file():
            raise Refus(f"{c} est déjà un vrai fichier de l'instance, pas un lien vers le moteur : rien à détacher "
                        "(s'il est à toi et pas encore déclaré : `perso inscrire`)")
        raise Refus(f"{c} absent de l'instance : rien à détacher")
    if not _lien_vers_le_moteur(cible, moteur):
        raise Refus(f"{c} est un lien, mais pas vers le moteur : rien à détacher")
    if not cible.is_file():
        raise Refus(f"{c} pointe dans le vide : le moteur ne porte plus ce texte, il n'y a plus rien à garder "
                    "(un détachement se fait AVANT la mise à jour qui retire la commande)")
    entrees = lire(racine)                          # un registre illisible refuse ici, avant tout geste
    texte = cible.read_bytes()
    tmp = cible.with_name(f".{nom}.detache")
    try:
        tmp.write_bytes(texte)
        os.replace(tmp, cible)
    finally:
        if tmp.exists():
            tmp.unlink()
    for e in entrees:
        if str(e["chemin"]).rstrip("/") == c:
            e.update(quoi=quoi.strip(), pourquoi=pourquoi.strip())
            ecrire(racine, entrees)
            return e
    e = {"chemin": c, "type": t, "quoi": quoi.strip(), "pourquoi": pourquoi.strip(),
         "depuis": (jour or date.today()).isoformat()}
    entrees.append(e)
    ecrire(racine, entrees)
    return e


# --- Le scan à la mise à jour (T6, 25/11/2026) -------------------------------------------------------------------
# Chaque entrée du registre est comparée, sans réseau ni modèle, aux commandes, skills et déclencheurs du moteur : les
# mots de son nom, de son `quoi` et de la description de son fichier contre ceux du moteur. Rien n'est remplacé ni
# désactivé ; un rapprochement tranché « je garde le mien » est noté dans l'entrée (`garde`) et n'est plus redit.

# Les mots qui ne disent rien du métier : grammaire, et le vocabulaire que toutes les descriptions du moteur partagent.
VIDES = set("""
avec dans pour sans chez sous vers entre depuis puis apres avant pendant selon contre comme
elle elles ils leur leurs nous vous votre notre mes tes ses mon ton son les des une aux est sont
cette ces cet tout tous toute toutes chaque autre autres plus moins tres bien deja encore jamais rien
fait faire font etre avoir peut doit quand dont mais donc aussi alors meme
utilisateur utilisatrice assistant ecrite ecrit ecrits script scripts verifiee verifie fin jour jours
envoie envoyer envoi reponse reponses issue issues fiche fiches commande commandes skill skills agent agents
""".split())
SEUIL_MOTS = 3          # mots du métier partagés avec une description du moteur pour la signaler
TOUT = "tout"            # `garde: [tout]` : « je garde le mien » pour toutes les ressemblances du fichier
SEUIL_DECLENCHEUR = 2   # mots du métier distincts (déclencheur compris) pour qu'un déclencheur rapproche
DF_MAX = 2              # un mot ne compte comme « commun » que s'il est rare dans le moteur : au plus 2 de ses entrées


def _plat(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def _racines(texte: str) -> set[str]:
    """Les mots du métier d'un texte, ramenés à leurs six premières lettres (« relances » et « relance » se
    rejoignent) ; quatre lettres au moins, sans les mots vides."""
    return {m[:6] for m in _plat(texte).split() if len(m) >= 4 and m not in VIDES}


def _description(p: Path) -> str:
    """La description du frontmatter d'un fichier (SKILL.md, commande, agent), sinon vide. Lecture tolérante."""
    try:
        t = p.read_text(encoding="utf-8")
    except OSError:
        return ""
    if not t.startswith("---"):
        return ""
    try:
        fm = yaml.safe_load(t.split("---", 2)[1]) or {}
    except (yaml.YAMLError, IndexError):
        return ""
    return str(fm.get("description") or "") if isinstance(fm, dict) else ""


def catalogue(moteur: Path = MOTEUR) -> list[dict]:
    """Ce que le moteur sait faire : une ligne par commande et par skill de chaque module (clé, module, nom, texte,
    déclencheurs du module)."""
    t = yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8")) or {}
    out, remplace = [], {str(a): str(n).split()[0] for a, n in (t.get("remplace") or {}).items()}
    for m, d in (t.get("modules") or {}).items():
        decl = [str(x) for x in (d.get("declencheurs") or []) + (d.get("declencheurs_recherche") or [])]
        for genre, cle, chemin in (("commande", "commandes", ".claude/commands/{}.md"),
                                   ("skill", "skills", ".claude/skills/{}/SKILL.md")):
            for nom in d.get(cle) or []:
                desc = _description(moteur / chemin.format(nom))
                if desc.lower().startswith("renvoi"):      # une commande remplacée ne s'adopte pas
                    continue
                out.append({"cle": f"{genre}:{nom}", "genre": genre, "module": m, "nom": nom,
                            "texte": f"{nom.replace('-', ' ')} {desc}", "declencheurs": decl,
                            "anciens": (anciens := [a for a, n in remplace.items() if n == nom]),   # 21/12 : /objectif → /okr
                            # ce qu'une instance a tranché sous l'ancien nom, ou quand c'était une commande, tient encore
                            "cles": {f"{genre}:{nom}"} | {f"commande:{a}" for a in anciens}})
    return out


def _texte_entree(racine: Path, e: dict) -> tuple[str, str]:
    """(nom, texte) d'une entrée : son nom, son `quoi`, la description de son fichier."""
    c = str(e["chemin"]).rstrip("/")
    try:
        t, nom = forme(c)
    except Refus:
        return "", ""
    f = racine / c / "SKILL.md" if t == "skill" else racine / c
    return nom, f"{nom.replace('-', ' ')} {e.get('quoi') or ''} {_description(f)}"


def ressemblances(racine: Path, moteur: Path = MOTEUR) -> list[dict]:
    """Pour chaque entrée du registre : ce qui lui ressemble dans le moteur (deux au plus, le plus proche d'abord),
    hors rapprochements déjà tranchés. Une entrée sans ressemblance n'apparaît pas."""
    cat = catalogue(moteur)
    # 10/12/2026 (V1, mesuré sur une instance réelle) : « abord », « passe », « manque », « question »… se retrouvent
    # dans beaucoup de descriptions et rapprochaient n'importe quoi ; une liste de mots vides à rallonge ne converge
    # pas (chaque mot retiré laissait monter le suivant). Un mot partagé ne compte que s'il est rare dans le catalogue
    # du moteur (DF_MAX) : le filtre suit le moteur tout seul, et garde les mots du métier (« comptable », « canevas »).
    frequence: dict[str, int] = {}
    for x in cat:
        for m in _racines(x["texte"]):
            frequence[m] = frequence.get(m, 0) + 1
    out = []
    for e in lire(racine):
        nom, texte = _texte_entree(racine, e)
        if not nom:
            continue
        plat, mots, mots_nom = f" {_plat(texte)} ", _racines(texte), _racines(nom.replace("-", " "))
        tranches = {str(x) for x in e.get("garde") or []}
        if TOUT in tranches or e.get("source_de"):   # gardé, ou source d'un skill (19/12) : plus rien n'est redit
            continue
        # Tranché face à une commande d'un module : ce module ne revient plus par son seul déclencheur.
        modules_tranches = {x["module"] for x in cat if x["cles"] & tranches}
        trouves = []
        for x in cat:
            if x["cles"] & tranches:
                continue
            communs = {m for m in mots & _racines(x["texte"]) if frequence.get(m, 0) <= DF_MAX}
            # 10/12/2026 (friction de la V1 : un mot commun rapprochait deux commandes sans rapport) — plus exigeant :
            # « même nom » veut TOUT le nom du moteur dans celui de l'entrée (`relance` dans `relances-clients`), pas un
            # mot partagé au hasard ; un déclencheur d'un seul mot (« contenu », « bureau ») doit être appuyé par un
            # autre mot du métier partagé, une expression de plusieurs mots (« boite de reception ») suffit seule.
            par_nom = any((r := _racines(n.replace("-", " "))) and r <= mots_nom for n in (x["nom"], *x["anciens"]))
            decl = [d for d in x["declencheurs"] if f" {_plat(d)} " in plat and x["module"] not in modules_tranches]
            preuves = set(communs)
            for d in decl:
                preuves |= _racines(d) or {_plat(d)}
            # Un déclencheur d'un seul mot qui EST le nom de la commande du moteur, ou celui qu'elle portait avant
            # (« objectif » → /okr, 21/12), suffit seul.
            noms = {_plat(n.replace("-", " ")) for n in (x["nom"], *x["anciens"])}
            nomme = [d for d in decl if _plat(d) in noms]
            decl = decl if len(preuves) >= SEUIL_DECLENCHEUR else nomme
            if par_nom or decl or len(communs) >= SEUIL_MOTS:
                pourquoi = (["même nom"] if par_nom else []) + [f"« {d} »" for d in decl[:2]]
                if len(communs) >= SEUIL_MOTS:
                    pourquoi.append("mots communs : " + ", ".join(sorted(communs)[:4]))
                trouves.append({**x, "pourquoi": pourquoi, "fort": par_nom or len(communs) >= SEUIL_MOTS,
                                "score": 10 * par_nom + 5 * bool(decl) + len(communs)})
        # Un déclencheur désigne un module, pas chacune de ses commandes : seule la plus proche du module reste,
        # à moins qu'une autre ressemble aussi par son nom ou ses mots.
        meilleur: dict[str, dict] = {}
        for x in trouves:
            if x["module"] not in meilleur or x["score"] > meilleur[x["module"]]["score"]:
                meilleur[x["module"]] = x
        trouves = [x for x in trouves if x["fort"] or meilleur[x["module"]] is x]
        trouves.sort(key=lambda x: -x["score"])
        if trouves:
            out.append({"chemin": str(e["chemin"]).rstrip("/"), "type": e.get("type"), "proches": trouves[:2]})
    return out


def rapport(racine: Path, actifs: list[str], cli: str = "solo", moteur: Path = MOTEUR) -> str:
    """Le rapport « ressemble à » de la mise à jour : vide s'il n'y a rien (muet)."""
    r = ressemblances(racine, moteur)
    if not r:
        return ""
    lignes = ["🔎 Ton perso et le moteur — ce qui se ressemble (rien n'est changé) :"]

    def outil(p: dict) -> str:
        return "/" + p["nom"]                    # 21/12 : un skill natif se tape aussi avec « / »

    for x in r:
        decrits = [f"{outil(p)} (module {p['module']}"
                   f"{'' if p['module'] in actifs or p['module'] == 'core' else ', pas encore activé'} ; "
                   f"{' · '.join(p['pourquoi'])})" for p in x["proches"]]
        lignes.append(f"- {x['chemin']} ressemble à {' et à '.join(decrits)}")
        p = x["proches"][0]
        adopter = (f"utiliser {outil(p)}" if p["module"] in actifs or p["module"] == "core"
                   else f"`{cli} init . --ajouter {p['module']} --plan`, puis {outil(p)}")
        lignes.append(f"    garder le tien : `{cli} perso garder {x['chemin']}` (face à tout le moteur ; face à "
                      f"{outil(p)} seulement : `{cli} perso garder {x['chemin']} {p['cle']}`) · adopter celui de solo : "
                      f"{adopter}, puis `{cli} perso retirer {x['chemin']}` · proposer le tien : /contribute · c'est une "
                      f"source d'un de tes skills : `{cli} perso source {x['chemin']} <skill>`")
    return "\n".join(lignes) + "\n"


def source(racine: Path, chemin: str, skill: str) -> bool:
    """« C'est une source de mon skill » (19/12/2026, lot 2) : noté, plus redit comme doublon. Ce qu'il apporte peut
    proposer des 📚 à ce skill (`skill progres`), jamais de lui-même. False si l'entrée n'existe pas."""
    if not re.fullmatch(NOM, skill):
        raise Refus(f"{skill} : un nom de skill est en minuscules, chiffres et tirets")
    entrees = lire(racine)
    for e in entrees:
        if str(e["chemin"]).rstrip("/") == chemin.strip().rstrip("/"):
            e["source_de"] = skill
            ecrire(racine, entrees)
            return True
    return False


def garder(racine: Path, chemin: str, cle: str | None = None) -> bool:
    """Note « je garde le mien » : face à ce rapprochement (`cle`), ou sans clé face à TOUT le moteur pour ce fichier
    (10/12/2026, friction de la V1 : gardé face à une commande, le même fichier était redit face à une autre). Le
    scan ne le redira plus. False si l'entrée n'existe pas. Un `garde` ancien (`commande:x`) reste lu tel quel."""
    c = chemin.strip().rstrip("/")
    cle = TOUT if cle is None else cle
    if cle != TOUT and not re.fullmatch(rf"(commande|skill):{NOM}", cle):
        raise Refus(f"{cle} : attendu commande:<nom> ou skill:<nom>, tel que le rapport le donne")
    entrees = lire(racine)
    for e in entrees:
        if str(e["chemin"]).rstrip("/") == c:
            g = [str(y) for y in e.get("garde") or []]
            if cle not in g:
                e["garde"] = g + [cle]
                ecrire(racine, entrees)
            return True
    return False


def _sous_codex(racine: Path) -> bool:
    sys.path.insert(0, str(MOTEUR / "socle"))
    import codex
    import instance
    try:
        return codex.avec_codex(codex.outil_de(instance.lire(racine / "config/instance.yml")))
    except (OSError, ValueError, TypeError):
        return False


def miroir_poser(racine: Path, entree: dict, moteur: Path = MOTEUR, poses: list | None = None,
                 refuses: list | None = None) -> list[str]:
    """Pose le miroir Codex d'une entrée (si l'instance tourne sous Codex). Un chemin déjà occupé par autre chose que
    notre miroir (fichier sans la marque, autre lien) est gardé et rendu dans la liste ; rien n'est écrasé.
    22/12 (répétition sous Codex) : le bac à sable de Codex protège `.agents/` — le raccourci était refusé, et la
    session annonçait pourtant le skill « vérifié » alors qu'une conversation neuve ne le voyait pas. Un refus du
    système va dans `refuses` : l'appelant le dit, avec le seul geste qui reste (`perso miroir`, au terminal)."""
    if not _sous_codex(racine):
        return []
    import codex
    gardes = []
    for op in codex.ops_perso(moteur, racine, [entree]):
        p = racine / op[1]
        if op[0] == "lien":
            if os.path.lexists(p):
                if not (p.is_symlink() and p.resolve() == Path(op[2]).resolve()):
                    gardes.append(op[1])
                continue
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(os.path.relpath(op[2], p.parent), p)
            except OSError:
                if refuses is None:
                    raise
                refuses.append(op[1])
                continue
            if poses is not None:                          # C-068 B8 : le lien posé est dit, plus jamais créé en silence
                poses.append(op[1])
        else:
            if p.exists() and codex.MARQUE not in p.read_text(encoding="utf-8"):
                gardes.append(op[1])
                continue
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(op[2], encoding="utf-8")
            except OSError:
                if refuses is None:
                    raise
                refuses.append(op[1])
    return gardes


def dire_miroir(racine: Path, entree: dict) -> int:
    """Pose le miroir Codex d'une entrée et DIT ce qui s'est passé. Rend le nombre de refus du système."""
    import instance
    poses: list = []
    refuses: list = []
    for g in miroir_poser(racine, entree, poses=poses, refuses=refuses):
        print(f"⚠️ miroir Codex : {g} est déjà occupé par autre chose, gardé tel quel", file=sys.stderr)
    for p_ in poses:
        print(f"🔗 lien Codex créé : {p_} (rien à faire à la main)")
    for r_ in refuses:
        print(f"⛔ PAS ENCORE VISIBLE SOUS CODEX : {r_} n'a pas pu être posé (le bac à sable de Codex protège ce "
              f"dossier). Ne dis pas que c'est vérifié. Un seul geste pour l'utilisateur, dans un terminal, dans "
              f"{racine} : {instance.cli()} perso miroir — puis une nouvelle conversation le verra.")
    return len(refuses)


def miroir_retirer(racine: Path, entree: dict) -> None:
    """Retire le miroir Codex d'une entrée : seulement ce qui est à nous (le lien vers l'entrée, un fichier marqué)."""
    sys.path.insert(0, str(MOTEUR / "socle"))
    import codex
    c = str(entree.get("chemin") or "").rstrip("/")
    nom = Path(c).stem if c.endswith(".md") else Path(c).name
    lien = racine / ".agents/skills" / nom
    if lien.is_symlink() and lien.resolve() == (racine / c).resolve():
        lien.unlink()
    for f in (racine / ".agents/skills" / nom / "SKILL.md", racine / ".codex/agents" / f"{nom}.toml"):
        if f.is_file() and not f.is_symlink() and codex.MARQUE in f.read_text(encoding="utf-8"):
            f.unlink()
            if f.parent.name == nom and not any(f.parent.iterdir()):
                f.parent.rmdir()


def main(argv: list[str] | None = None) -> int:
    sys.path.insert(0, str(MOTEUR / "socle"))
    import instance
    a = argparse.ArgumentParser(prog="perso", description="La zone personnelle de l'instance et son registre.")
    sous = a.add_subparsers(dest="action")
    i = sous.add_parser("inscrire")
    i.add_argument("chemin")
    i.add_argument("--quoi", required=True)
    i.add_argument("--pourquoi", required=True)
    i.add_argument("--canevas", help="le nom court de son canevas posé (canevas/<nom-court>.yml)")
    i.add_argument("--depuis", help="C-063 E : le brouillon à poser d'abord (copie, inscription, commit, une ligne `!`)")
    cv = sous.add_parser("canevas")
    cv.add_argument("chemin")
    cv.add_argument("nom_court", help=f"le nom court d'un canevas posé, ou « {SANS} » : pas de canevas pour celui-ci")
    r = sous.add_parser("retirer")
    r.add_argument("chemin")
    g = sous.add_parser("garder")
    g.add_argument("chemin")
    g.add_argument("cle", nargs="?", help="commande:<nom> ou skill:<nom> ; sans elle, tout le fichier")
    so = sous.add_parser("source")
    so.add_argument("chemin")
    so.add_argument("skill")
    sous.add_parser("miroir", help="sous Codex : (re)pose les raccourcis de tout ce qui est inscrit — au terminal")
    dt = sous.add_parser("detacher")
    dt.add_argument("commande")
    dt.add_argument("--quoi", required=True)
    dt.add_argument("--pourquoi", required=True)
    x = a.parse_args(argv)
    racine = instance.racine()
    try:
        if x.action == "miroir":
            if not _sous_codex(racine):
                print("Rien à poser : cet assistant ne tourne pas sous Codex.")
                return 0
            manque = sum(dire_miroir(racine, e) for e in lire(racine))
            print("⛔ lance cette commande dans un terminal ordinaire, hors de Codex." if manque else
                  "✅ tout ce qui est inscrit est visible sous Codex (une nouvelle conversation le verra)")
            return 1 if manque else 0
        if x.action == "garder":
            if garder(racine, x.chemin, x.cle):
                face = x.cle or "tout le moteur (toutes ses ressemblances)"
                print(f"✅ noté : {x.chemin} reste le tien face à {face} ; la mise à jour ne le redira plus")
                return 0
            print(f"⚠️ {x.chemin} n'est pas inscrit", file=sys.stderr)
            return 1
        if x.action == "source":
            if source(racine, x.chemin, x.skill):
                print(f"✅ noté : {x.chemin} est une source du skill {x.skill} ; la mise à jour ne le redira plus")
                return 0
            print(f"⚠️ {x.chemin} n'est pas inscrit", file=sys.stderr)
            return 1
        if x.action == "detacher":
            e = detacher(racine, x.commande, x.quoi, x.pourquoi)
            nom = Path(e["chemin"]).stem
            print(f"✅ {e['chemin']} détaché du moteur : un vrai fichier de l'instance, inscrit dans {REGISTRE}. Il prend la "
                  f"place de /{nom} du moteur : ses changements ne t'arrivent plus, et la mise à jour n'y touchera pas")
            dire_miroir(racine, e)
            import suivi
            print(suivi.ligne(racine, e, REGISTRE))
            if (info := sans_canevas(racine, e, detache=True)):
                print(info)
            return 0
        if x.action == "canevas":
            e = rattacher(racine, x.chemin, x.nom_court)
            print(f"✅ {e['chemin']} : pas de canevas pour celui-ci, c'est noté ; plus rien ne le redira" if e["canevas"] == SANS
                  else f"✅ {e['chemin']} rattaché au canevas « {e['canevas']} » dans {REGISTRE}")
            import suivi
            print(suivi.ligne(racine, e, REGISTRE))
            return 0
        if x.action == "inscrire":
            import premier_projet                     # 23/12 : le premier skill se greffe au premier projet, jamais avant lui
            if (non := premier_projet.refuser_skill(racine, x.chemin, x.canevas)):
                raise Refus(non)
            pose = poser_depuis(racine, x.chemin, x.depuis) if x.depuis else None
            try:
                e = inscrire(racine, x.chemin, x.quoi, x.pourquoi, canevas=x.canevas)
            except Refus:
                if pose is not None:                  # une inscription refusée ne laisse pas la copie derrière elle
                    import shutil
                    shutil.rmtree(pose) if pose.is_dir() else pose.unlink()
                raise
            print(f"✅ {e['chemin']} inscrit ({e['type']}) dans {REGISTRE} : la mise à jour du moteur n'y touchera pas")
            dire_miroir(racine, e)
            if e["type"] == "skill" and x.canevas and premier_projet.greffer(racine, Path(e["chemin"]).name, x.canevas):
                print(f"🌿 greffé à son projet : la ligne en attente du canevas « {x.canevas} » porte maintenant son nom "
                      f"(relance `canevas page` et remontre-la ; ajoute canevas/{x.canevas}.yml au `git add` ci-dessous)")
            # 27/11 (contribution C-005) : les fichiers créés restaient hors git — l'assistant les commite lui-même, sans geste
            # de l'utilisateur ; et un skill personnel déclare sa fin comme une commande du moteur.
            import suivi
            print(suivi.commiter(racine, e, REGISTRE) if pose is not None else suivi.ligne(racine, e, REGISTRE))
            nom = Path(e["chemin"]).stem
            print(f"→ fin : `done {nom}` — vérifiée si le dossier porte un fin.py, sinon `done {nom} --resultat \"…\"`.")
            if (avert := sans_canevas(racine, e)):
                # 07/12 (GO du fondateur, « le canevas d'abord, sur un seul écran pour un skill simple »), élargi le 11/12 à
                # tout outil (C-039) : un outil sans son canevas se dit ici, au moment où il naît — un avertissement,
                # jamais un refus (un ancien outil s'inscrit encore) ; `--canevas` ou `perso canevas` le rattache.
                print(avert)
            if e["type"] == "skill":                  # l'auto-formation d'office, au moment où il rencontre la notion (04/12)
                import formation_fiche
                if (ligne := formation_fiche.invite_notion(racine, "le skill")):
                    print(ligne)
            return 0
        if x.action == "retirer":
            avant = [e for e in lire(racine) if str(e["chemin"]).rstrip("/") == x.chemin.strip().rstrip("/")]
            if retirer(racine, x.chemin):
                for e in avant:
                    miroir_retirer(racine, e)
                print(f"✅ {x.chemin} retiré de {REGISTRE} (le fichier reste)")
                return 0
            print(f"⚠️ {x.chemin} n'était pas inscrit", file=sys.stderr)
            return 1
        entrees = lire(racine)
        if not entrees:
            print(f"Zone personnelle : vide ({REGISTRE} absent ou sans entrée). Tout vient du moteur.")
            return 0
        print(f"Zone personnelle ({REGISTRE}) :")
        for e in entrees:
            etat = "✅" if (racine / str(e["chemin"])).exists() else "❌ absent"
            cv = canevas_de(racine, e)
            lie = "" if not cv else (" · pas de canevas" if cv == SANS else f" · canevas « {cv} »")
            print(f"  {etat} {e['chemin']} ({e.get('type', '?')}, depuis {e.get('depuis', '?')}) — {e.get('quoi', '')}{lie}")
        if (r := rattrapage(racine)):                 # C-039 : les entrées sans canevas, dites une fois (la marque s'écrit)
            import suivi
            print(r + suivi.ligne(racine, {"chemin": REGISTRE}, REGISTRE))
        return 0
    except Refus as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
