"""Lancer le script d'un skill sur SON dossier privé, sans rouvrir le privé au shell (C-061, design C de Rex et
décision A du fondateur, 16/12/2026).

Le verrou refuse toute commande qui nomme un dossier privé, et c'est voulu : la session ne lit pas le privé par le
shell. Mais le script du skill dont c'est le travail (la compta qui inscrit une pièce) se lançait aussi refusé, et
l'utilisateur tapait chaque ligne lui-même. `fonds lancer <skill> -- <arguments>` passe par l'exemption des commandes
de solo, sans aucune exemption nouvelle dans le verrou, et ne lance le script que si :

1. le skill est installé et déclaré au registre de l'utilisateur (`~/.config/solo/ouvertures.yml`, hors de
   l'instance, que la session n'écrit pas), avec son motif ET une ligne `<skill>.lancer: <script.py> <empreinte>` ;
2. le script est un fichier ordinaire (ni lien symbolique, ni lien dur) dans `.claude/skills/<skill>/`, et son
   sha256 est l'empreinte du registre : un octet changé, il ne se lance plus (`fonds empreinte <skill>` affiche la
   ligne ; l'utilisateur la colle lui-même) ;
3. chaque argument qui ressemble à un chemin reste dans le motif du skill (jamais `..`, jamais un chemin absolu) ;
4. il tourne sans shell, `python -I` (ni PYTHONPATH, ni le dossier du script : un script d'un seul fichier),
   environnement propre, depuis la racine de l'instance ;
5. sa sortie est plafonnée, ses erreurs masquées (une trace recopie des valeurs) ; une ligne au journal.

`lancer` n'ouvre aucune lecture : après lui, `cat compta/…` reste refusé. Le contrat du script, écrit dans son
SKILL.md : il rend des comptes, des identifiants et des confirmations, jamais le contenu d'un document.

**Un skill à sortie privée** (v0.1.8, design C de Rex et décision du fondateur, 17/12/2026 — C-069 § 2) : le registre
déclare un contrat par sous-commande, `<skill>.lancer.<commande>: reseau=<domaines|non> sortie=<comptes|fichier>`.
- une sous-commande non déclarée ne se lance pas ; une commande qui va sur le réseau ne rend que des comptes (sortie
  plus courte encore) et ses domaines se journalisent — une déclaration, rien ne l'impose (pas de mur système) ;
- `sortie=fichier` : la sortie s'écrit dans le dossier privé du skill (`<motif>/.sorties/<commande>-<horodatage>.txt`,
  jamais à travers un lien, gardée) ; la session voit une ligne, et lit le fichier par l'ouverture de 2 h ;
- `<skill>.dependances: <empreinte de pyproject.toml> <empreinte de uv.lock>` : le script tourne avec l'interpréteur
  d'un environnement préparé une fois par l'utilisateur hors de l'instance (`~/.config/solo/venvs/<skill>-<lock>`),
  jamais `uv` à chaud ; un octet changé dans l'un des deux fichiers, rien ne se lance. Les jetons du skill vivent
  hors de l'instance (le trousseau de préférence) et ne passent jamais par l'environnement, les arguments ou la sortie.
- **Un script d'un seul fichier** (v0.1.9, C-076 E1) : sans `pyproject.toml`, ses dépendances se lisent dans son
  en-tête `# /// script` (PEP 723, la forme du skill creator et de `uv`). La même ligne `<skill>.dependances` porte
  alors l'empreinte de l'en-tête et celle de `<script>.py.lock` (écrit par `uv lock --script`) ; l'environnement se
  prépare par `uv sync --script --active --frozen`, toujours hors de l'instance.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import stat
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lectures import Refus, contrat  # noqa: E402

SORTIE_MAX = 4096
SORTIE_RESEAU = 1024                                      # une commande réseau : des comptes, jamais un texte venu d'un mail
VENVS = Path(os.path.expanduser("~")) / ".config/solo/venvs"
DUREE_MAX = 300
ENV_GARDE = ("HOME", "LANG", "LC_ALL", "TZ", "SOLO_DONNEES")


def _script(racine: Path, skill: str) -> tuple[Path, str]:
    """Le script déclaré du skill et son empreinte attendue, après toutes les gardes sauf l'empreinte."""
    if not contrat.SKILL.match(str(skill or "")):
        raise Refus("lancer <skill> : le nom du skill (minuscules, tirets)")
    if skill not in contrat.registre():
        raise Refus(f"« {skill} » n'a pas d'ouverture déclarée au registre ({contrat.registre_chemin()})")
    if not contrat.skill_installe(racine, skill):
        raise Refus(f"« {skill} » n'est pas un skill installé dans cette instance")
    decl = contrat.lancements().get(skill)
    if not decl:
        raise Refus(f"« {skill} » n'a pas de script approuvé : `fonds empreinte {skill} <script.py>` affiche la ligne "
                    f"à coller toi-même dans {contrat.registre_chemin()}")
    return _fichier(racine, skill, decl[0]), decl[1]


def _fichier(racine: Path, skill: str, nom: str) -> Path:
    dossier = (racine / ".claude/skills" / skill).resolve()
    f = racine / ".claude/skills" / skill / nom
    try:
        st = os.lstat(f)
    except OSError:
        raise Refus(f"« {nom} » absent du skill « {skill} »")
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise Refus(f"« {nom} » n'est pas un fichier ordinaire (un lien) : il ne se lance pas")
    if Path(os.path.realpath(f)).parent != dossier or not dossier.is_relative_to(racine.resolve()):
        raise Refus(f"« {nom} » n'est pas dans le dossier du skill « {skill} »")
    return f


def empreinte(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def _arguments(args: list[str], motif: str) -> list[str]:
    parts_motif = motif.split("/")
    for x in args:
        if "\x00" in x or "\n" in x or len(x) > 1000:
            raise Refus("un argument contient un caractère interdit, ou est trop long")
        val = x.split("=", 1)[1] if x.startswith("-") and "=" in x else x
        if "/" not in val and ".." not in val and "\\" not in val:
            continue
        rel = unicodedata.normalize("NFC", val)
        parts = Path(rel).parts
        if rel.startswith(("/", "~")) or ".." in parts or "\\" in rel or len(parts) < len(parts_motif) \
                or not contrat.couvre(motif, "/".join(parts[:len(parts_motif)])):
            raise Refus(f"« {val} » sort du dossier du skill ({motif}) : refusé")
    return args


PEP723 = re.compile(r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<contenu>(^#(| .*)$\s)+)^# ///$")


def _entete(f: Path) -> str | None:
    """Le bloc `# /// script` (PEP 723) du script, tel quel ; None s'il n'en a pas, refus s'il en a deux."""
    blocs = [m.group(0) for m in PEP723.finditer(f.read_text(encoding="utf-8")) if m.group("type") == "script"]
    if len(blocs) > 1:
        raise Refus(f"« {f.name} » a plusieurs en-têtes `# /// script` : un seul est permis (PEP 723)")
    return blocs[0] if blocs else None


def _sources(racine: Path, skill: str, verrou: bool = True) -> tuple[str, list[tuple[str, str]]] | None:
    """Ce qui déclare les dépendances du skill : (forme, [(nom montré, empreinte)]), ou None s'il n'en déclare pas.
    Forme « projet » : pyproject.toml et uv.lock ; forme « script » : l'en-tête PEP 723 du script et `<script>.lock`."""
    sk = racine / ".claude/skills" / skill
    if (sk / "pyproject.toml").exists() or (sk / "uv.lock").exists():
        return "projet", [(n, empreinte(_fichier(racine, skill, n))) for n in ("pyproject.toml", "uv.lock")]
    nom = (contrat.lancements().get(skill) or (None,))[0]
    if not nom or not (sk / nom).exists():
        return None
    tete = _entete(_fichier(racine, skill, nom))
    if tete is None:
        return None
    if not verrou:                                          # la question est seulement « en déclare-t-il ? »
        return "script", []
    if not (sk / f"{nom}.lock").exists():
        raise Refus(f"« {nom} » déclare ses dépendances (en-tête `# /// script`) mais n'a pas de verrou. Tape toi-même, "
                    f"une fois :\n! uv lock --script .claude/skills/{skill}/{nom}\npuis `fonds empreinte {skill} "
                    f"--dependances`")
    return "script", [(f"l'en-tête `# /// script` de {nom}", hashlib.sha256(tete.encode("utf-8")).hexdigest()),
                      (f"{nom}.lock", empreinte(_fichier(racine, skill, f"{nom}.lock")))]


def _interprete(racine: Path, skill: str) -> str:
    """L'interpréteur du script : celui de l'instance, ou l'environnement préparé hors d'elle dont le lock est approuvé."""
    attendu = contrat.dependances().get(skill)
    if not attendu:
        if _sources(racine, skill, verrou=False):
            raise Refus(f"« {skill} » a des dépendances (pyproject.toml et uv.lock, ou un en-tête `# /// script`) sans "
                        f"empreinte au registre : `fonds empreinte {skill} --dependances` te donne la ligne à coller")
        return sys.executable
    src = _sources(racine, skill)
    if not src:
        raise Refus(f"le registre approuve des dépendances pour « {skill} », mais le skill n'en déclare plus "
                    f"(ni pyproject.toml, ni en-tête `# /// script`) : rien ne se lance")
    forme, faits = src
    for (nom, sha), sha_ok in zip(faits, attendu):
        if not hmac.compare_digest(sha, sha_ok):
            raise Refus(f"« {nom} » de « {skill} » a changé depuis que tu l'as approuvé : rien ne se lance. Relis-le, "
                        f"puis `fonds empreinte {skill} --dependances`")
    venv = VENVS / f"{skill}-{attendu[1][:16]}"
    py = venv / "bin/python"
    if venv.is_symlink() or not venv.is_dir() or not py.exists() or not venv.resolve().is_relative_to(VENVS.resolve()):
        if forme == "script":
            nom = contrat.lancements()[skill][0]
            prep = (f"uv venv {venv} && VIRTUAL_ENV={venv} uv sync --script .claude/skills/{skill}/{nom} "
                    f"--active --frozen")
        else:
            prep = f"UV_PROJECT_ENVIRONMENT={venv} uv sync --frozen --project .claude/skills/{skill}"
        raise Refus(f"l'environnement de « {skill} » n'est pas préparé. Tape toi-même, une fois :\n! {prep}")
    return str(py)


def _ecrire_sortie(racine: Path, motif: str, commande: str, texte: str, quand: datetime) -> str:
    """La sortie privée, dans le dossier du skill, sans jamais suivre un lien ; rend le chemin relatif."""
    base = motif[:-2] if motif.endswith("/*") else motif
    dossier = racine / base / ".sorties"
    for d in (racine / base, dossier):
        if d.is_symlink():
            raise Refus(f"{d.relative_to(racine)} est un lien : la sortie ne s'écrit pas")
    dossier.mkdir(parents=True, exist_ok=True)
    if not dossier.resolve().is_relative_to((racine / base).resolve()):
        raise Refus("le dossier des sorties sort du dossier du skill : rien n'est écrit")
    rel = f"{base}/.sorties/{commande}-{quand.strftime('%Y%m%d-%H%M%S')}.txt"
    fd = os.open(racine / rel, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texte)
    return rel


def lancer(racine: Path, skill: str, args: list[str], maintenant: datetime | None = None) -> tuple[int, str]:
    racine, quand = racine.resolve(), maintenant or datetime.now()
    f, attendue = _script(racine, skill)
    if not hmac.compare_digest(empreinte(f), attendue):
        raise Refus(f"« {f.name} » a changé depuis que tu l'as approuvé (empreinte) : il ne se lance pas. Relis le "
                    f"changement, puis `fonds empreinte {skill}` te redonne la ligne à coller")
    motif, cmds = contrat.registre()[skill], contrat.commandes().get(skill)
    cmd = None
    if cmds is not None:                                    # un contrat par sous-commande : rien hors de la liste
        if not args or args[0] not in cmds:
            raise Refus(f"« {skill} » ne lance que ses commandes déclarées : {', '.join(sorted(cmds)) or 'aucune valide'}")
        cmd = cmds[args[0]]
    _arguments(args, motif)
    py = _interprete(racine, skill)
    reseau = f" · réseau : {','.join(cmd['reseau'])}" if cmd and cmd["reseau"] else ""
    try:                                                    # le journal d'abord : pas de trace, pas de lancement
        contrat.ecrire_journal(racine, [f"{quand.isoformat(timespec='seconds')}\t[lancé pour {skill}] "
                                        f"{contrat.propre(f.name)}{' ' + args[0] if cmd else ''}{reseau}"])
    except OSError as e:
        raise Refus(f"le journal de l'instance ne s'écrit pas ({e}) : rien n'est lancé")
    env = {k: os.environ[k] for k in ENV_GARDE if k in os.environ} | {"PATH": "/usr/bin:/bin:/usr/local/bin"}
    try:
        r = subprocess.run([py, "-I", str(f), *args], cwd=racine, env=env, capture_output=True, text=True,
                           timeout=DUREE_MAX, shell=False)
        code, sortie = r.returncode, r.stdout
    except subprocess.TimeoutExpired:
        code, sortie = 124, ""
    if cmd and cmd["sortie"] == "fichier" and sortie:
        rel = _ecrire_sortie(racine, motif, args[0], sortie, quand)
        sortie = (f"📄 résultat écrit : {rel} ({len(sortie.encode())} o), gardé dans le dossier du skill. Lis-le par "
                  f"l'ouverture de 2 h (`fonds ouvrir {rel.rsplit('/', 1)[0]} --pour {skill}`)")
    elif cmd and cmd["reseau"] and len(sortie) > SORTIE_RESEAU:
        sortie = sortie[:SORTIE_RESEAU] + "\n… (sortie coupée : une commande réseau ne rend que des comptes)"
    if len(sortie) > SORTIE_MAX:
        sortie = sortie[:SORTIE_MAX] + "\n… (sortie coupée : un script de skill rend des comptes, pas des documents)"
    if code:
        sortie = sortie.rstrip() + f"\n⚠️ échec du script (code {code}) — ses messages d'erreur ne sont pas montrés"
    return code, sortie.rstrip()


def ligne_empreinte(racine: Path, skill: str, nom: str | None) -> str:
    """La ligne à coller dans le registre : affichée, jamais écrite (le registre est à l'utilisateur)."""
    racine = racine.resolve()
    if not contrat.SKILL.match(str(skill or "")):
        raise Refus("empreinte <skill> [script.py]")
    if nom == "--dependances":
        src = _sources(racine, skill)
        if not src:
            raise Refus(f"« {skill} » ne déclare pas de dépendances : ni pyproject.toml et uv.lock, ni en-tête "
                        f"`# /// script` dans son script approuvé (approuve d'abord le script : `fonds empreinte "
                        f"{skill} <script.py>`)")
        (a, sha_a), (b, sha_b) = src[1]
        return (f"Relis {a} et {b} (dans .claude/skills/{skill}/) avant de les approuver, puis colle toi-même "
                f"cette ligne dans {contrat.registre_chemin()} :\n\n{skill}.dependances: {sha_a} {sha_b}")
    nom = nom or (contrat.lancements().get(skill) or (None,))[0]
    if not nom or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,80}\.py", nom):
        raise Refus(f"empreinte {skill} <script.py> : le nom du script, dans .claude/skills/{skill}/")
    f = _fichier(racine, skill, nom)
    return (f"Relis {f.relative_to(racine)} avant de l'approuver, puis colle toi-même cette ligne dans "
            f"{contrat.registre_chemin()} (à la place de l'ancienne s'il y en a une) :\n\n"
            f"{skill}.lancer: {nom} {empreinte(f)}")


def main(argv: list[str], racine: Path) -> int:
    action, reste = argv[0], argv[1:]
    try:
        if action == "empreinte":
            print(ligne_empreinte(racine, reste[0] if reste else "", reste[1] if len(reste) > 1 else None))
            return 0
        if not reste:
            raise Refus("lancer <skill> -- <arguments du script>")
        skill, args = reste[0], reste[1:]
        if args[:1] == ["--"]:
            args = args[1:]
        code, sortie = lancer(racine, skill, args)
        print(sortie or "(le script n'a rien rendu)")
        return code
    except (Refus, OSError) as e:                           # jamais une trace : elle recopierait des chemins
        print(f"⛔ rien n'est lancé : {e}")
        return 2
