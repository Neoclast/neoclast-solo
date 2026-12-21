"""Le contrat de `.solo/` et des ouvertures du privé — un seul endroit, propriété du verrou (vague du lot B, G de Rex,
01/12/2026). Python 3.9, sans dépendance : le verrou l'importe, `socle/lectures.py` aussi (par chemin), pour que la
CLI n'accepte jamais une ouverture que le verrou refuserait.

Décision 3 A du mainteneur (01/12/2026) : un skill n'ouvre que SON sous-dossier privé, déclaré dans un registre fermé ; 2 h au
plus, vérifié côté verrou ; la session n'écrit ni dans `.solo/` ni dans `config/fonds.yml`.

Le registre vit HORS de l'instance (Rex : sous Codex, l'écriture de fichier de la session n'est pas vue par le hook ;
un registre dans l'instance serait réécrit par elle) : `~/.config/solo/ouvertures.yml`, écrit par l'utilisateur.
Une ligne par skill :

    devoirs: famille/devoirs        # un sous-dossier exact
    compta: compta/*                # un enfant direct, nommé à l'ouverture (compta/<entité>)

Jamais un dossier privé entier, jamais `..`, jamais un chemin absolu. Un registre absent ou illisible : aucune
ouverture.
"""
import os
import re
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

PRIVES = ("famille", "compta", "experts")          # comme PRIVES de socle/fonds.py
ETAT = ".solo"
JOURNAL = ".solo/lectures.log"
OUVERTS = ".solo/prive-ouvert"
DUREE = timedelta(hours=2)
# Ce que la session n'écrit jamais (relatif à l'instance) : le verrou des écritures et celui de git (S62) le partagent
SENSIBLES_ECRITURE = (".solo", "config/fonds.yml", "scripts", "socle", "socle_commun", ".claude/settings.json",
                      ".claude/settings.local.json", ".codex", ".venv", ".agents", ".git/hooks", ".git/config")
SKILL = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
JOURNAL_MAX = 1024 * 1024                           # au-delà : lectures.log → lectures.log.1 (une génération)


def n(texte):
    """Une seule forme pour comparer des noms : NFC, casefold (APFS ignore la casse et NFC/NFD)."""
    return unicodedata.normalize("NFC", str(texte)).casefold()


def registre_chemin():
    return Path(os.path.expanduser("~")) / ".config/solo/ouvertures.yml"


def registre(chemin=None):
    """{skill: motif} lus dans le registre de l'utilisateur ; toute ligne mal formée est ignorée."""
    f = Path(chemin) if chemin else registre_chemin()
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 64 * 1024:
            return {}
        texte = f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    out = {}
    for ligne in texte.splitlines():
        ligne = re.sub(r"\s+#.*$", "", ligne).strip()
        m = re.match(r"^([a-z0-9][a-z0-9-]{0,40}):\s*[\"']?([^\"'\s]+)[\"']?$", ligne)
        if not m:
            continue
        motif = unicodedata.normalize("NFC", m.group(2)).strip("/")
        parts = motif.split("/")
        if (len(parts) < 2 or n(parts[0]) not in PRIVES or ".." in parts or "" in parts or motif.startswith("~")
                or any("*" in p for p in parts[:-1]) or ("*" in parts[-1] and parts[-1] != "*")):
            continue
        out[m.group(1)] = motif
    return out


LANCER = re.compile(r"^([a-z0-9][a-z0-9-]{0,40})\.lancer:\s*([A-Za-z0-9_][A-Za-z0-9_.-]{0,80}\.py)\s+([0-9a-f]{64})$")


def lancements(chemin=None):
    """{skill: (script, empreinte sha256)} : les lignes `<skill>.lancer: <script.py> <empreinte>` du registre de
    l'utilisateur (C-061, design C de Rex et décision A du fondateur, 16/12/2026). Le script d'un skill ne se lance par
    `fonds lancer` que si son empreinte est celle-là : la session ne lance jamais une version qu'il n'a pas approuvée."""
    f = Path(chemin) if chemin else registre_chemin()
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 64 * 1024:
            return {}
        texte = f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    out = {}
    for ligne in texte.splitlines():
        m = LANCER.match(re.sub(r"\s+#.*$", "", ligne).strip())
        if m:
            out[m.group(1)] = (m.group(2), m.group(3))
    return out


COMMANDE = re.compile(r"^([a-z0-9][a-z0-9-]{0,40})\.lancer\.([a-z][a-z0-9-]{0,30}):\s*reseau=(non|[a-z0-9.-]+(?:,[a-z0-9.-]+)*)"
                      r"\s+sortie=(comptes|fichier)$")
DEPENDANCES = re.compile(r"^([a-z0-9][a-z0-9-]{0,40})\.dependances:\s*([0-9a-f]{64})\s+([0-9a-f]{64})$")


def _lignes_registre(chemin=None):
    f = Path(chemin) if chemin else registre_chemin()
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 64 * 1024:
            return []
        return [re.sub(r"\s+#.*$", "", l).strip() for l in f.read_text(encoding="utf-8").splitlines()]
    except (OSError, UnicodeDecodeError, ValueError):
        return []


def commandes(chemin=None):
    """{skill: {commande: {reseau: [domaines], sortie}}} : le contrat par sous-commande (v0.1.8, design C de Rex et
    décision du fondateur, 17/12/2026). Une commande qui va sur le réseau ne rend que des comptes : une ligne
    `reseau=… sortie=fichier` est ignorée (jamais de texte libre venu du réseau). Le réseau déclaré se journalise ;
    rien ne l'impose encore (pas de mur système) : une déclaration, pas une protection."""
    out = {}
    for ligne in _lignes_registre(chemin):
        if (d := re.match(r"^([a-z0-9][a-z0-9-]{0,40})\.lancer\.", ligne)):
            out.setdefault(d.group(1), {})              # une ligne de contrat, même fausse : plus jamais l'ancien mode
        m = COMMANDE.match(ligne)
        if m and not (m.group(3) != "non" and m.group(4) != "comptes"):
            out.setdefault(m.group(1), {})[m.group(2)] = {
                "reseau": [] if m.group(3) == "non" else m.group(3).split(","), "sortie": m.group(4)}
    return out


def dependances(chemin=None):
    """{skill: (empreinte de pyproject.toml, empreinte de uv.lock)}, collées par l'utilisateur."""
    return {m.group(1): (m.group(2), m.group(3)) for m in map(DEPENDANCES.match, _lignes_registre(chemin)) if m}


def couvre(motif, rel):
    """Vrai si le dossier `rel` (relatif, NFC) est exactement celui du motif, ou l'enfant direct d'un motif `x/*`."""
    a, b = n(motif).split("/"), n(rel).strip("/").split("/")
    return len(a) == len(b) and all(x == "*" or x == y for x, y in zip(a, b))


def skill_installe(racine, skill):
    for base in (".claude/skills", ".agents/skills"):
        f = Path(racine) / base / skill / "SKILL.md"
        try:
            if f.is_file() and Path(os.path.realpath(f)).is_relative_to(Path(racine).resolve()):
                return True
        except (OSError, RuntimeError, ValueError):
            continue
    return False


def valider(racine, rel, skill, reg=None):
    """None si `skill` peut ouvrir `rel` ; sinon la raison du refus. Même règle pour la CLI et pour le verrou."""
    racine = Path(racine)
    rel = unicodedata.normalize("NFC", str(rel or "")).strip().strip("/")
    if not SKILL.match(str(skill or "")):
        return "--pour <skill> : le nom du skill qui en a besoin (minuscules, tirets)"
    parts = Path(rel).parts
    if not rel or rel.startswith(("/", "~")) or ".." in parts or not parts or n(parts[0]) not in PRIVES:
        return f"un sous-dossier de {', '.join(p + '/' for p in PRIVES)} — jamais la racine ni un autre dossier"
    if len(parts) < 2:
        return f"« {rel} » est un dossier privé entier : un skill n'ouvre que son sous-dossier"
    reg = registre() if reg is None else reg
    motif = reg.get(skill)
    if not motif:
        return (f"« {skill} » n'a pas d'ouverture déclarée : l'utilisateur l'écrit lui-même dans "
                f"{registre_chemin()} (`{skill}: {rel}`)")
    if not couvre(motif, rel):
        return f"« {skill} » n'ouvre que {motif} (registre), pas « {rel} »"
    if not skill_installe(racine, skill):
        return f"« {skill} » n'est pas un skill installé dans cette instance"
    cible = racine / rel
    try:
        if not cible.is_dir() or os.path.realpath(cible) != str(racine.resolve() / rel):
            return f"« {rel} » n'est pas un dossier de l'instance (absent, ou un lien)"
    except (OSError, RuntimeError):
        return f"« {rel} » illisible"
    return None


def ouverts(racine, maintenant=None, reg=None):
    """[(dossier résolu, skill)] ouverts et valides À CET INSTANT : échéance future et à 2 h au plus, couple (skill, dossier) au
    registre, skill installé. Une ligne écrite à la main (2099, skill inconnu) ne vaut rien."""
    racine = Path(racine)
    f = racine / OUVERTS
    try:
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 256 * 1024:
            return []
        lignes = f.read_text(encoding="utf-8").splitlines()[-200:]
    except (OSError, UnicodeDecodeError):
        return []
    maintenant = maintenant or datetime.now()
    reg = registre() if reg is None else reg
    out = []
    for ligne in lignes:
        quand, rel, skill = (ligne.split("\t") + ["", "", ""])[:3]
        try:
            echeance = datetime.fromisoformat(quand)
        except ValueError:
            continue
        if not (maintenant < echeance <= maintenant + DUREE) or valider(racine, rel, skill, reg):
            continue
        out.append((Path(os.path.realpath(racine / rel.strip("/"))), skill))
    return out


ALIAS = ('#!/usr/bin/env python3\n"""Alias de l\'instance : `{cli}` = `solo` '
         '(`config/instance.yml` § cli). Ne rien ajouter ici : tout vit dans solo.py."""\n'
         "from pathlib import Path\nimport runpy\nimport sys\n\n"
         'sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "socle"))\n\n'
         'if __name__ == "__main__":\n    runpy.run_path(str(Path(__file__).with_name("solo.py")), run_name="__main__")\n')


def alias(cli):
    """Le script `scripts/<cli>.py` que `solo init` écrit dans l'instance : la seule forme que le verrou exempte."""
    return ALIAS.format(cli=cli)


def etat_pret(racine):
    """`.solo/` et son `.gitignore`, dans une instance solo seulement ; lève OSError sur un lien."""
    r = Path(racine)
    if not (r / "config/instance.yml").is_file():
        raise OSError("pas une instance")
    d = r / ETAT
    if d.is_symlink():
        raise OSError("lien")
    d.mkdir(exist_ok=True)
    gi = d / ".gitignore"
    if not gi.is_file():
        gi.write_text("*\n", encoding="utf-8")
    return d


def propre(texte):
    """Un nom tel qu'il s'écrit au journal : aucun caractère de contrôle (un `\\n` ou un `\\t` dans un nom de fichier
    forgeait une ligne, S38)."""
    return "".join(c if unicodedata.category(c) not in ("Cc", "Cf") else "?" for c in str(texte))


def ecrire_journal(racine, lignes):
    """Ajoute des lignes déjà formées (`quand\\tquoi`) ; rotation à 1 Mo. Lève OSError."""
    r = Path(racine)
    etat_pret(r)
    j = r / JOURNAL
    if j.is_symlink():
        raise OSError("lien")
    if j.is_file() and j.stat().st_size > JOURNAL_MAX:
        os.replace(j, r / (JOURNAL + ".1"))
    with open(j, "a", encoding="utf-8") as f:
        f.write("".join(x + "\n" for x in lignes))


def noter(chemins, racine):
    if not chemins:
        return
    quand = datetime.now().isoformat(timespec="seconds")
    try:
        ecrire_journal(racine, [f"{quand}\t{propre(c)}" for c in chemins])
    except OSError:
        pass


def porte(nom):
    """Où passer pour un dossier privé : la même phrase dans le verrou et dans la CLI du fonds (S54)."""
    portes = {"famille": "Ses modules passent par leur commande (/weekly-routine ; une note du jour, par l'outil d'écriture)",
              "experts": "Ses modules passent par leur commande (`experts retour`)",
              "compta": "Le skill de comptabilité l'ouvre lui-même (`fonds ouvrir compta/<entité> --pour compta`)"}
    return (portes.get(nom, "") + " ; un skill personnel l'ouvre pour lui seul (`fonds ouvrir <sous-dossier> --pour "
            "<skill>`, 2 h) ; pour le reste, `fonds pour`.")
