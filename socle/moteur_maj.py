"""Mettre à jour un moteur installé depuis une archive, sans git (10/12/2026).

Pourquoi : qui installe solo sur un Mac sans les outils d'Apple (donc sans git) reçoit une archive, sans `.git`, donc
sans `git pull` — le prompt du README la télécharge depuis la dernière release du dépôt public (décision « 1 » du
10/12 : solo open source, installé sans compte GitHub). Le fondateur, le 10/12 : « il faudra qu'à chaque fois que je fasse une mise à jour […] une nouvelle version
[…] puisse être mise à jour pour le téléchargement ». L'archive porte un manifeste (`.solo-version.json` : version,
commit, rang, sha256 de chaque fichier) ; ce module pose une archive plus récente par-dessus le moteur.

    solo maj-moteur [<archive.tar.gz | https://…>] [--sha256 H] [--plan] [--revenir-en-arriere]

Sans source : la dernière version publiée (`DERNIERE`, adresse fixe de la release « Latest »), son empreinte lue dans
le `latest.json` joint à la même release.

Tout est vérifié AVANT la première écriture : l'empreinte donnée, chaque chemin de l'archive (ni absolu, ni `..`, ni lien
qui sort), chaque fichier contre son manifeste, l'ordre des versions, et les fichiers du moteur que l'utilisateur aurait
modifiés (refus, listés : on n'écrase jamais son travail). Puis : une copie des fichiers remplacés dans
`.solo-maj/avant-<version>/`, chaque fichier remplacé d'un coup (`os.replace`), le manifeste en dernier ; une pose coupée
se rejoue. Rien hors du moteur (l'instance vit ailleurs) ; rien qui n'était pas à l'ancienne version (`.venv`, ajouts).
Ensuite, rien de neuf : le démarrage suivant réaligne les liens de l'assistant (`liens.py`) et `/update-assistant`
traite ses règles et réglages.

Trois installations : un clone git (`git pull`), une archive (ce module), un moteur d'atelier (ni l'un ni l'autre).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

MOTEUR = Path(__file__).resolve().parents[1]
MANIFESTE = ".solo-version.json"
SAUVEGARDES = ".solo-maj"
TAILLE_MAX = 300 * 1024 * 1024
DERNIERE = "https://github.com/Neoclast/neoclast-solo/releases/latest/download/neoclast-solo.tar.gz"
POINTEUR = DERNIERE.rsplit("/", 1)[0] + "/latest.json"

# Le pas suivant, dit à qui a installé depuis une archive (sans compte GitHub) : à la fin d'une mise à jour, quand il
# vient de voir son moteur avancer (et redit une fois par /update-assistant). Ni dans `doctor` (lancé à tout moment), ni au premier contact, qui ne parle
# que de la priorité n° 1 (C-037, point 3 : « son assistant va lui permettre de pouvoir maîtriser
# tout ce nouvel environnement technique »).
PROCHAINE_MARCHE = (
    "🌱 PROCHAINE MARCHE — un compte GitHub (gratuit, quelques minutes sur github.com/signup) te sert deux fois : "
    "sauvegarder ton assistant dans un dépôt privé à toi, et ouvrir l'accès au Product Builder IA, l'outil pour créer tes apps "
    "avec ton assistant (envoie ton identifiant GitHub à contact@neoclast.com). Quand tu veux, dis « guide-moi pour "
    "GitHub » : je t'accompagne pas à pas.")


class Refus(Exception):
    """Une raison de ne rien écrire."""


def installation(moteur: Path = MOTEUR) -> str:
    """« git », « archive » ou « atelier » (ni clone ni manifeste : un moteur assemblé dans l'atelier)."""
    if (moteur / ".git").exists():
        return "git"
    return "archive" if (moteur / MANIFESTE).is_file() else "atelier"


def geste(moteur: Path = MOTEUR) -> str:
    """Comment remettre CE moteur à jour, dans une phrase de `doctor`."""
    if installation(moteur) == "archive":
        return "remettre le moteur à jour depuis la dernière version publiée (solo maj-moteur)"
    return "remettre le moteur à jour (git pull)"


def _sha(p: Path) -> str | None:
    """L'empreinte d'un chemin du moteur : un lien par sa cible écrite, un fichier par son contenu ; None s'il n'existe pas."""
    if p.is_symlink():
        return hashlib.sha256(os.readlink(p).encode()).hexdigest()
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _chemin_sur(rel: str) -> bool:
    pp = PurePosixPath(rel)
    return bool(rel) and not pp.is_absolute() and ".." not in pp.parts and pp.parts[0] not in (".git", SAUVEGARDES)


def lire_manifeste(racine: Path) -> dict:
    try:
        m = json.loads((racine / MANIFESTE).read_text(encoding="utf-8"))
        assert isinstance(m.get("fichiers"), dict) and m.get("version") and isinstance(m.get("rang"), int)
    except (OSError, ValueError, AssertionError):
        raise Refus(f"manifeste {MANIFESTE} illisible dans {racine}")
    mauvais = [p for p in m["fichiers"] if not _chemin_sur(p)]
    if mauvais:
        raise Refus(f"manifeste refusé, chemin hors du moteur : {mauvais[0]}")
    return m


def obtenir(source: str, dossier: Path) -> Path:
    """Le fichier de l'archive : un chemin local, ou une adresse https (la release publiée), téléchargée bornée."""
    if source.startswith("http://"):
        raise Refus("adresse en http refusée : seulement https")
    if not source.startswith("https://"):
        p = Path(source).expanduser()
        if not p.is_file():
            raise Refus(f"archive introuvable : {p}")
        return p
    cible = dossier / "archive.tar.gz"
    try:
        with urllib.request.urlopen(source, timeout=60) as r, cible.open("wb") as f:
            lu = 0
            for bloc in iter(lambda: r.read(1 << 20), b""):
                lu += len(bloc)
                if lu > TAILLE_MAX:
                    raise Refus("archive trop grosse : téléchargement arrêté")
                f.write(bloc)
    except OSError as e:
        raise Refus(f"téléchargement impossible ({e}) : vérifie ta connexion, puis relance")
    return cible


def empreinte_publiee(pointeur: str = POINTEUR) -> str:
    """L'empreinte sha256 de la dernière version, lue dans le `latest.json` de la release (borné à 64 Ko)."""
    try:
        with urllib.request.urlopen(pointeur, timeout=60) as r:
            brut = r.read(1 << 16)
        h = str(json.loads(brut.decode("utf-8")).get("sha256", "")).strip().lower()
    except (OSError, ValueError, AttributeError) as e:
        raise Refus(f"empreinte de la dernière version illisible ({e}) : vérifie ta connexion, puis relance")
    if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
        raise Refus("empreinte de la dernière version illisible (latest.json) : rien n'est écrit")
    return h


def sha_archive(p: Path) -> str:
    return _sha(p) or ""


def ouvrir(archive: Path, dest: Path) -> tuple[Path, dict]:
    """Extrait l'archive dans `dest` après avoir vérifié chaque membre ; rend (sa racine, son manifeste vérifié)."""
    try:
        t = tarfile.open(archive, "r:gz")
    except (OSError, tarfile.TarError) as e:
        raise Refus(f"archive illisible ({e})")
    with t:
        try:
            membres = t.getmembers()
        except (OSError, tarfile.TarError, EOFError) as e:
            raise Refus(f"archive abîmée ({e})")
        tetes = {PurePosixPath(m.name).parts[0] for m in membres if m.name}
        if len(tetes) != 1:
            raise Refus("archive refusée : elle doit tenir dans un seul dossier")
        tete = tetes.pop()
        for m in membres:
            pp = PurePosixPath(m.name)
            if pp.is_absolute() or ".." in pp.parts:
                raise Refus(f"archive refusée, chemin hors du dossier : {m.name}")
            if not (m.isfile() or m.isdir() or m.issym()):
                raise Refus(f"archive refusée, type de fichier inattendu : {m.name}")
            if m.issym():
                vise = os.path.normpath(os.path.join(os.path.dirname(m.name), m.linkname))
                if os.path.isabs(m.linkname) or not (vise == tete or vise.startswith(tete + "/")):
                    raise Refus(f"archive refusée, lien qui sort du moteur : {m.name}")
        try:
            if hasattr(tarfile, "data_filter"):
                t.extractall(dest, filter="data")
            else:                                        # Python < 3.12 : les membres viennent d'être vérifiés un à un
                t.extractall(dest)
        except (OSError, tarfile.TarError, EOFError) as e:
            raise Refus(f"archive abîmée ({e})")
    racine = dest / tete
    m = lire_manifeste(racine)
    faux = [p for p, h in m["fichiers"].items() if _sha(racine / p) != h]
    if faux:
        raise Refus(f"archive abîmée : {len(faux)} fichier(s) ne correspondent pas à son manifeste ({faux[0]}…)")
    en_trop = [str(p.relative_to(racine)) for p in racine.rglob("*")
               if (p.is_file() or p.is_symlink()) and str(p.relative_to(racine)) not in m["fichiers"]
               and p.name != MANIFESTE]
    if en_trop:
        raise Refus(f"archive refusée : fichier hors manifeste ({en_trop[0]})")
    return racine, m


def _ordre(m: dict) -> tuple:
    """L'horodatage du commit publié d'abord (il croît même si le dépôt publié repart d'un historique neuf, où le rang
    retomberait à 1), le rang ensuite (deux publications dans la même seconde) ; jamais le nom, dont le sha n'ordonne rien."""
    return (str(m.get("horodatage", "")), int(m["rang"]))


def plan(moteur: Path, ancien: dict, nouveau: dict) -> dict:
    """Ce que la pose fera : écrire, retirer, et les fichiers de l'utilisateur qui l'en empêchent."""
    av, ap = ancien["fichiers"], nouveau["fichiers"]
    modifies = sorted(p for p in set(av) | set(ap)
                      if (h := _sha(moteur / p)) is not None and h not in (av.get(p), ap.get(p)))
    ecrire = sorted(p for p, h in ap.items() if _sha(moteur / p) != h)
    retirer = sorted(p for p in av if p not in ap and _sha(moteur / p) is not None)
    return {"ecrire": ecrire, "retirer": retirer, "modifies": modifies}


def _poser_un(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.parent / f".{dst.name}.maj-moteur"
    if tmp.is_symlink() or tmp.exists():
        tmp.unlink()
    if src.is_symlink():
        os.symlink(os.readlink(src), tmp)
    else:
        shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def poser(moteur: Path, racine: Path, ancien: dict, nouveau: dict, p: dict) -> Path:
    sauve = moteur / SAUVEGARDES / f"avant-{ancien['version']}"
    for rel in p["ecrire"] + p["retirer"]:
        src, copie = moteur / rel, sauve / rel
        if (src.is_symlink() or src.exists()) and not (copie.is_symlink() or copie.exists()):
            copie.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, copie, follow_symlinks=False)
    if (moteur / MANIFESTE).is_file() and not (sauve / MANIFESTE).exists():
        sauve.mkdir(parents=True, exist_ok=True)
        shutil.copy2(moteur / MANIFESTE, sauve / MANIFESTE)
    for rel in p["ecrire"]:
        _poser_un(racine / rel, moteur / rel)
    for rel in p["retirer"]:
        (moteur / rel).unlink()
        d = (moteur / rel).parent
        while d != moteur and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent
    _poser_un(racine / MANIFESTE, moteur / MANIFESTE)  # en dernier : une pose coupée se rejoue
    return sauve


def mettre_a_jour(source: str, moteur: Path = MOTEUR, sha256: str | None = None, ecrire: bool = True,
                  arriere: bool = False) -> str:
    """Le texte à montrer ; lève `Refus` (rien n'est écrit) au moindre doute."""
    sorte = installation(moteur)
    if sorte == "git":
        raise Refus("ce moteur est un clone git : sa mise à jour est `git pull`, pas une archive")
    if sorte == "atelier":
        raise Refus(f"ce moteur n'a pas été installé depuis une archive (pas de {MANIFESTE}) : rien n'est écrit")
    ancien = lire_manifeste(moteur)
    if source == DERNIERE and not sha256:
        sha256 = empreinte_publiee()                     # avant l'archive : une archive sans empreinte n'est jamais posée
    with tempfile.TemporaryDirectory(prefix=".maj-moteur-", dir=moteur.parent) as tmp:
        archive = obtenir(source, Path(tmp))
        if sha256 and sha_archive(archive) != sha256.strip().lower():
            raise Refus("empreinte (sha256) différente de celle annoncée : archive abîmée ou mauvaise version")
        dest = Path(tmp) / "x"
        dest.mkdir()
        racine, nouveau = ouvrir(archive, dest)
        if _ordre(nouveau) == _ordre(ancien):
            return f"✅ moteur déjà à jour (version {ancien['version']}) : rien à faire"
        if _ordre(nouveau) < _ordre(ancien) and not arriere:
            raise Refus(f"cette archive ({nouveau['version']}) est plus ancienne que le moteur ({ancien['version']}) : "
                        "rien n'est écrit (--revenir-en-arriere si c'est voulu)")
        p = plan(moteur, ancien, nouveau)
        if p["modifies"]:
            liste = ", ".join(p["modifies"][:5]) + (f" … (+{len(p['modifies']) - 5})" if len(p["modifies"]) > 5 else "")
            raise Refus(f"{len(p['modifies'])} fichier(s) du moteur ont été modifiés ici : {liste}. Rien n'est écrit ; "
                        "une consigne à toi va dans la zone personnelle de ton assistant, pas dans le moteur")
        tete = f"version {ancien['version']} → {nouveau['version']} : {len(p['ecrire'])} fichier(s) à écrire, " \
               f"{len(p['retirer'])} à retirer"
        if not ecrire:
            return "🔎 " + tete + " — rien n'est écrit (aperçu). " + ", ".join((p["ecrire"] + p["retirer"])[:8])
        sauve = poser(moteur, racine, ancien, nouveau, p)
    return (f"✅ moteur mis à jour, {tete} ; l'ancienne version des fichiers changés est gardée dans "
            f"{sauve.relative_to(moteur)}. Ensuite : ouvre une nouvelle session (les liens de l'assistant se réalignent "
            f"seuls), puis /update-assistant.\n{PROCHAINE_MARCHE}")


def main(argv: list[str]) -> int:
    a = argparse.ArgumentParser(prog="solo maj-moteur", description=__doc__.split("\n\n")[0])
    a.add_argument("source", nargs="?", default=DERNIERE,
                   help="l'archive .tar.gz (chemin) ou une adresse https ; sans elle : la dernière version publiée")
    a.add_argument("--sha256", help="l'empreinte annoncée de l'archive (refus si elle diffère)")
    a.add_argument("--plan", action="store_true", help="dire ce qui changerait, sans rien écrire")
    a.add_argument("--revenir-en-arriere", action="store_true", help="accepter une archive plus ancienne")
    a.add_argument("--moteur", type=Path, default=MOTEUR, help=argparse.SUPPRESS)
    x = a.parse_args(argv)
    try:
        print(mettre_a_jour(x.source, x.moteur.resolve(), x.sha256, not x.plan, x.revenir_en_arriere))
    except Refus as e:
        print(f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
