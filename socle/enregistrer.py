"""Le travail des commandes enregistré dans git, jamais une pièce d'identité (28/11/2026).

Pourquoi : dans une instance, 205 fichiers écrits par les commandes (demandes, opportunités, remerciements, prospection)
attendaient depuis un mois sans être commités. Le seul bouton visible pour « remettre à zéro », « tout annuler »,
aurait effacé ce mois de travail ; le bouton inverse, « tout commiter », aurait fait entrer dans git une pièce
d'identité déposée dans les ressources.

  - `done <commande>` (code 0) enregistre ce que la commande a écrit : seulement les dossiers que son module déclare
    (`modules.yml` § dossiers) et `journal/`, jamais « tout », jamais un fichier ignoré par git ;
  - `solo enregistrer --liste` montre ce qui attend, par dossier ; `--tout` l'enregistre (le soir, sur l'accord) ;
  - un fichier au nom sensible (passeport, carte d'identité, permis, titre de séjour, RIB, carte vitale…) n'est
    JAMAIS enregistré : il est écarté et nommé, et le `.gitignore` de l'instance l'exclut d'office.

Rien n'est supprimé ni annulé ici : un commit se défait, un fichier effacé non.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))

# Les mots d'un nom de fichier qui désignent une pièce personnelle. Comparés mot à mot, sans accents ni majuscules :
# « contribution » ne contient pas le mot « rib ».
MOTS = {"passeport", "passport", "cni", "rib", "iban", "vitale", "ssn"}
SUITES = [("carte", "identite"), ("carte", "d", "identite"), ("id", "card"), ("identity", "card"), ("titre", "de", "sejour"),
          ("titre", "sejour"), ("permis", "de", "conduire"), ("permis", "conduire"), ("releve", "bancaire"),
          ("releve", "d", "identite", "bancaire"), ("avis", "d", "imposition"), ("avis", "imposition"),
          ("securite", "sociale"), ("piece", "d", "identite"), ("piece", "identite"), ("justificatif", "de", "domicile"),
          ("bulletin", "de", "salaire"), ("fiche", "de", "paie")]
GITIGNORE = ("# 28/11/2026 : les pièces personnelles restent hors de git (enregistrer.py), même après « tout commiter »\n"
             "*[Pp]asseport*\n*[Pp]assport*\n*[Cc]arte*[Ii]dentit*\n*[Cc]arte*[Vv]itale*\n*[Tt]itre*[Ss][eé]jour*\n"
             "*[Pp]ermis*[Cc]onduire*\n*[Pp]i[eè]ce*[Ii]dentit*\n*[Rr][Ii][Bb].pdf\n*[Rr][Ii][Bb]_*\n*[Rr][Ii][Bb]-*\n"
             "*[Rr]elev[eé]*[Bb]ancaire*\n*[Aa]vis*[Ii]mposition*\n*[Bb]ulletin*[Ss]alaire*\n*[Ff]iche*[Pp]aie*\n"
             "*[Jj]ustificatif*[Dd]omicile*\n")
# 01/12/2026 : le privé d'une instance neuve hors de git dès `init` (famille, compta) ; `experts/` attend la décision
# d'architecture (son module l'enregistre aujourd'hui). Une instance existante n'est pas touchée.
PRIVE_HORS_GIT = "# 01/12/2026 : le privé reste hors de git\n/famille/\n/compta/\n"


def _mots(nom: str) -> list[str]:
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return [m for m in re.split(r"[^a-z0-9]+", s) if m]


def sensible(chemin: str) -> bool:
    """Vrai si un élément du chemin désigne une pièce personnelle (le nom de fichier ou un dossier « papiers »)."""
    for partie in Path(chemin).parts:
        m = _mots(Path(partie).stem if "." in partie else partie)
        egal = lambda x, mot: x == mot or x == mot + "s"           # « pièces d'identité », « passeports »
        if any(egal(x, mot) for x in m for mot in MOTS):
            return True
        for suite in SUITES:
            n = len(suite)
            if any(all(egal(m[i + k], suite[k]) for k in range(n)) for i in range(len(m) - n + 1)):
                return True
    return False


def _git(racine: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(racine), *args], capture_output=True, text=True)


def signer(racine: Path) -> None:
    """22/12 (Ubuntu neuf) : git n'y connaît personne et refuse tout enregistrement, sans fin (« le soir s'en chargera »
    échouait aussi). Sans identité, l'instance reçoit la sienne, dans SON dépôt seulement : un prénom et une adresse
    qui n'existe pas. Une identité déjà réglée n'est jamais touchée."""
    if _git(racine, "config", "user.email").stdout.strip():
        return
    nom = "solo"
    try:
        m = re.search(r"(?m)^[ \t]+prenom:[ \t]*[\"']?([^\"'#\n]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
        nom = m.group(1).strip() if m else nom
    except OSError:
        pass
    _git(racine, "config", "--local", "user.email", "solo@localhost")
    if not _git(racine, "config", "user.name").stdout.strip():
        _git(racine, "config", "--local", "user.name", nom or "solo")


def est_depot(racine: Path) -> bool:
    r = _git(racine, "rev-parse", "--show-toplevel")
    return r.returncode == 0 and Path(r.stdout.strip()).resolve() == racine.resolve()


def en_attente(racine: Path, chemins: list[str] | None = None) -> list[str]:
    """Les fichiers modifiés, nouveaux ou effacés (non ignorés), relatifs à l'instance."""
    r = subprocess.run(["git", "-C", str(racine), "status", "--porcelain", "-z", "--untracked-files=all", "--",
                        *(chemins or ["."])], capture_output=True)
    if r.returncode != 0:
        return []
    out, bouts = [], r.stdout.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(bouts):
        e = bouts[i]
        if len(e) > 3:
            out.append(e[3:])
            if e[0] in "RC":                                  # renommage : le chemin d'origine suit, on le saute
                i += 1
        i += 1
    return sorted(set(out))


# Une fin vérifiée restée au moteur pour une commande sortie des modules (10/12/2026, consolidation) : `/demandes` vit dans
# la zone personnelle de l'instance qui a ce circuit, son code et `done demandes` restent ici, avec ses dossiers.
HORS_MODULE = {"demandes": ["demandes"]}


def dossiers(racine: Path, commande: str) -> list[str]:
    """Les dossiers que le module de la commande déclare (`modules.yml`), plus `journal/`. Inconnue : `journal/` seul."""
    import yaml
    mods = (yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8")) or {}).get("modules", {})
    if commande in ("menage", "inbox"):
        commande = "inbox"
    if commande == "clean-bureau":
        commande = "clean-ordinateur"
    ds = next((m.get("dossiers") or [] for m in mods.values() if commande in (m.get("commandes") or [])), [])
    ds = ds or HORS_MODULE.get(commande, [])
    try:
        import instance
        prot = instance.dossier(racine)
    except Exception:
        prot = None
    out = []
    for d in ds + ["journal"]:
        if "<dossier>" in d:
            if not prot:
                continue
            d = d.replace("<dossier>", prot)
        if (racine / d).exists() and d not in out:
            out.append(d)
    return out


def enregistrer(racine: Path, message: str, chemins: list[str] | None = None) -> tuple[list[str], list[str], str]:
    """Enregistre dans git ce qui attend dans `chemins` (tout l'instance si None), sauf les pièces personnelles.
    Rend (enregistrés, écartés, note). Ne touche jamais à ce qui est déjà préparé ailleurs : le commit ne prend que
    ses propres chemins."""
    if not est_depot(racine):
        return [], [], "l'instance n'est pas un dépôt git : rien n'est enregistré"
    if chemins is not None and not chemins:
        return [], [], ""
    attente = en_attente(racine, chemins)
    ecartes = [f for f in attente if sensible(f)]
    a_prendre = [f for f in attente if f not in ecartes]
    if not a_prendre:
        return [], ecartes, ""
    signer(racine)
    r = _git(racine, "add", "-A", "--", *a_prendre)
    if r.returncode != 0:
        return [], ecartes, "git add a refusé : " + (r.stderr.strip().splitlines() or ["?"])[-1]
    r = _git(racine, "commit", "-q", "-m", message, "--", *a_prendre)
    if r.returncode != 0:
        _git(racine, "reset", "-q", "--", *a_prendre)
        return [], ecartes, "git commit a refusé : " + ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1]
    return a_prendre, ecartes, ""


def apres_commande(racine: Path, commande: str) -> str:
    """Appelé par `done <commande>` à code 0 : une ligne à afficher (vide si rien à dire)."""
    if not est_depot(racine):
        return ""
    ds = dossiers(racine, commande)
    if poser_gitignore(racine):                             # une instance d'avant le 28/11 reçoit ses motifs ici, sans geste
        ds.append(".gitignore")
    fait, ecartes, note = enregistrer(racine, f"solo : /{commande} du {datetime.now():%d/%m %H:%M}", ds)
    lignes = []
    propres = [f for f in fait if f != ".gitignore"]
    if propres:
        lignes.append(f"📦 enregistré dans git : {len(propres)} fichier(s) de ce travail")
    if ".gitignore" in fait:
        lignes.append("🔒 .gitignore : les pièces personnelles (passeport, carte d'identité, RIB…) sont désormais exclues de git")
    if ecartes:
        lignes.append("🔒 laissé hors de git (pièce personnelle) : " + ", ".join(ecartes[:5]) + (" …" if len(ecartes) > 5 else ""))
    if note:
        lignes.append(f"⚠️ {note}")
    return "\n".join(lignes)


def poser_gitignore(racine: Path) -> bool:
    """Ajoute les motifs des pièces personnelles au `.gitignore` de l'instance s'ils manquent. Vrai si changé.
    Un fichier déjà suivi le reste : `git rm --cached` est le geste de l'utilisateur, l'écran le lui dit."""
    p = racine / ".gitignore"
    avant = p.read_text(encoding="utf-8") if p.is_file() else ""
    if "enregistrer.py" in avant:
        return False
    p.write_text(avant + ("" if avant.endswith("\n") or not avant else "\n") + GITIGNORE, encoding="utf-8")
    return True


def deja_suivis(racine: Path) -> list[str]:
    r = _git(racine, "ls-files")
    return [f for f in r.stdout.splitlines() if sensible(f)] if r.returncode == 0 else []


def premiere_sauvegarde(cible: Path) -> str:
    """La première photo de l'instance, prise par l'installation (séance d'essai du 05/12/2026 : au premier soir,
    « 99 fichiers » attendaient, posés par l'installation ; le testeur : « l'utilisateur n'a pas besoin de savoir qu'il y
    a 99 fichiers »). `git init` puis le commit d'`enregistrer` (jamais une pièce personnelle). Un échec se dit en une
    ligne et n'arrête rien : le soir enregistrera. Rend la ligne à afficher, fin de ligne comprise (vide si rien à dire)."""
    cible = cible.expanduser().resolve()
    try:
        if not est_depot(cible):
            r = subprocess.run(["git", "init", "-q", str(cible)], capture_output=True, text=True)
            if r.returncode != 0:
                return "ℹ️ première sauvegarde non faite (git init a refusé) : le soir s'en chargera\n"
        fait, _, note = enregistrer(cible, "solo : l'installation")
    except FileNotFoundError:
        return "ℹ️ première sauvegarde non faite (git absent) : le soir s'en chargera\n"
    if note:
        return f"ℹ️ première sauvegarde non faite ({note}) : le soir s'en chargera\n"
    return "💾 première sauvegarde faite : ton assistant peut revenir à cet état à tout moment\n" if fait else ""


def main(argv: list[str] | None = None) -> int:
    import instance
    p = argparse.ArgumentParser(prog="enregistrer")
    p.add_argument("--liste", action="store_true", help="ce qui attend, par dossier, sans rien enregistrer")
    p.add_argument("--tout", action="store_true", help="enregistrer tout ce qui attend (sauf les pièces personnelles)")
    p.add_argument("--racine", type=Path, default=instance.racine())
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    if not est_depot(racine):
        print("ℹ️ l'instance n'est pas un dépôt git : rien à enregistrer")
        return 0
    if poser_gitignore(racine):
        print("🔒 .gitignore : les pièces personnelles (passeport, carte d'identité, RIB…) sont désormais exclues de git")
    suivis = deja_suivis(racine)
    if suivis:
        print("⚠️ déjà dans git, au nom de pièce personnelle : " + ", ".join(suivis[:5])
              + " — pour les en sortir sans les effacer : git rm --cached <fichier> (ton geste)")
    if a.tout:
        fait, ecartes, note = enregistrer(racine, f"solo : le travail du {datetime.now():%d/%m}")
        print(f"📦 {len(fait)} fichier(s) enregistré(s) dans git" if fait else "✅ rien n'attendait")
        if ecartes:
            print("🔒 laissé hors de git (pièce personnelle) : " + ", ".join(ecartes))
        if note:
            print(f"⚠️ {note}")
        return 1 if note else 0
    attente = en_attente(racine)
    if not attente:
        print("✅ tout est enregistré dans git")
        return 0
    par = {}
    for f in attente:
        par.setdefault(f.split("/", 1)[0] if "/" in f else "(racine)", []).append(f)
    print(f"📝 {len(attente)} fichier(s) pas encore enregistré(s) dans git :")
    for d, fs in sorted(par.items(), key=lambda x: -len(x[1])):
        s = sum(1 for f in fs if sensible(f))
        print(f"  • {d} : {len(fs)}" + (f" (dont {s} pièce(s) personnelle(s), jamais enregistrées)" if s else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
