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


def lancer(racine: Path, skill: str, args: list[str], maintenant: datetime | None = None) -> tuple[int, str]:
    racine = racine.resolve()
    f, attendue = _script(racine, skill)
    if not hmac.compare_digest(empreinte(f), attendue):
        raise Refus(f"« {f.name} » a changé depuis que tu l'as approuvé (empreinte) : il ne se lance pas. Relis le "
                    f"changement, puis `fonds empreinte {skill}` te redonne la ligne à coller")
    _arguments(args, contrat.registre()[skill])
    try:                                                    # le journal d'abord : pas de trace, pas de lancement
        contrat.ecrire_journal(racine, [f"{(maintenant or datetime.now()).isoformat(timespec='seconds')}\t[lancé pour {skill}] "
                                        f"{contrat.propre(f.name)}"])
    except OSError as e:
        raise Refus(f"le journal de l'instance ne s'écrit pas ({e}) : rien n'est lancé")
    env = {k: os.environ[k] for k in ENV_GARDE if k in os.environ} | {"PATH": "/usr/bin:/bin:/usr/local/bin"}
    try:
        r = subprocess.run([sys.executable, "-I", str(f), *args], cwd=racine, env=env, capture_output=True, text=True,
                           timeout=DUREE_MAX, shell=False)
        code, sortie = r.returncode, r.stdout
    except subprocess.TimeoutExpired:
        code, sortie = 124, ""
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
