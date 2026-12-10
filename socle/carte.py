#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""La carte de l'ordinateur et le chantier « dépôts de code » (26/11/2026), appelés par `solo scan`.

Pourquoi : au premier vrai ménage, le périmètre est sorti d'une question (« quel dossier ? ») posée avant toute mesure.
L'utilisateur ne pouvait pas savoir ce qu'il laissait de côté. La carte passe donc avant le choix : où est le poids,
zone par zone, puis les chantiers.

  solo scan --carte     le poids de chaque grande zone du dossier personnel, sa nature, le chantier qui la traite.
                        Une zone que le système refuse de laisser lire est dite « non mesurable ici », jamais 0.
  solo scan --depots    les caches reconstructibles des dépôts de code, leur poids, et la commande à lancer par
                        l'utilisateur lui-même. Un dossier n'y entre que si git l'ignore, n'en suit aucun fichier, et
                        qu'aucune application ne tourne depuis son dépôt.

Ce script ne déplace rien et ne supprime rien. Il écrit seulement `journal/scan/carte.json` (la dernière carte).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import scan

TRACE = Path("journal/scan/carte.json")
CACHES = {".next": "cache de build", ".turbo": "cache de build", ".parcel-cache": "cache de build",
          ".vite": "cache de build", "__pycache__": "cache Python",
          ".pytest_cache": "cache de tests", ".mypy_cache": "cache d'outil", ".ruff_cache": "cache d'outil"}
A_PART = {".cache": "mémoire d'un outil non reconnu : à regarder avant, jamais proposée d'office",
          "node_modules": "dépendances : à retélécharger (réseau, plusieurs minutes)",
          ".venv": "environnement Python : à réinstaller", "venv": "environnement Python : à réinstaller",
          "dist": "sortie de build : à vérifier avant de la refaire", "build": "sortie de build : à vérifier avant de la refaire"}
ROLES = {".next": "Next.js : l'application compilée et la mémoire du compilateur (Turbopack), gardées pour relancer plus vite",
         ".turbo": "Turborepo : le résultat de chaque build passé, rangé en archives pour ne pas refaire ce qui n'a pas "
                   "changé ; l'outil ne le vide jamais lui-même",
         "__pycache__": "Python : la version précompilée des scripts, refaite à leur prochaine exécution",
         ".pytest_cache": "pytest : la mémoire des derniers tests (lesquels ont échoué)",
         ".ruff_cache": "ruff : la mémoire des fichiers déjà vérifiés", ".mypy_cache": "mypy : la mémoire des types déjà vérifiés",
         ".parcel-cache": "Parcel : la mémoire du dernier build", ".vite": "Vite : les dépendances préparées pour le serveur de dev",
         ".cache": "un outil de développement : sa mémoire de travail"}
GARANTIE = ("Au pire, le premier lancement suivant est plus lent, le temps que l'outil refasse son cache. Ton code, ton "
            "travail non commité et ton application en ligne (construite ailleurs, par l'hébergeur) ne sont jamais touchés. "
            "Et rien n'est effacé : chaque dossier va à la Corbeille, d'où tu peux le remettre tant que tu ne l'as pas vidée.")
# 27/11 (essai grandeur nature, question de l'utilisateur « es-tu certain que jamais un fichier important ne sera
# supprimé ? ») : la Corbeille plutôt qu'un effacement définitif. `trash` de macOS (essayé : 20 000 fichiers en un
# instant, deux `.next` du même nom acceptés) ; il refuse `--`, inutile ici : chaque chemin est absolu. Sans lui,
# l'écran le dit en toutes lettres : jamais un retour silencieux à l'effacement.
CORBEILLE = shutil.which("trash") or ("/usr/bin/trash" if Path("/usr/bin/trash").exists() else None)
PLACE_CORBEILLE = ("La place n'est libérée qu'une fois la Corbeille vidée (Finder → Corbeille → Vider) : à faire "
                   "toi-même, quand tu veux, après avoir relancé tes applications.")


def dit_retrait(chemins: list[str], poids: float) -> str:
    """La phrase imprimée SOUS chaque ligne à coller (30/11, essai réel : « faut que tu me dise sous la commande ce
    qu'elle est censé faire ») : ce qu'elle fait, ce qu'elle ne touche pas, comment la défaire. Le texte vient d'ici ;
    l'assistant le reprend tel quel, il ne le réécrit pas."""
    quoi = (f"le dossier `{Path(chemins[0]).name}` de `{Path(chemins[0]).parent.name}`" if len(chemins) == 1
            else f"ces {len(chemins)} petits dossiers de cache")
    ne_touche = "Elle ne touche ni ton code, ni git, ni ton application en ligne."
    if not CORBEILLE:
        return f"↳ Cette ligne EFFACE {quoi} ({scan.poids(poids)}), sans retour possible. {ne_touche}"
    point = any(Path(c).name.startswith(".") for c in chemins)
    return (f"↳ Cette ligne envoie à la Corbeille {quoi} ({scan.poids(poids)}). {ne_touche} Pour le remettre : Finder → "
            "Corbeille → clic droit → Remettre" + (" (un dossier dont le nom commence par un point y est caché : "
            "Cmd + Maj + . le montre)." if point else "."))


DIT_SCAN = ("↳ Cette ligne mesure les caches de tes dépôts et regarde quelles applications tournent, en lecture seule : "
            "elle ne retire rien et ne modifie aucun fichier de tes projets. Elle écrit son résultat dans le journal de "
            "l'assistant, qui le lit lui-même.")
DIT_BUILD = ("↳ Cette ligne reconstruit l'application de ce dépôt, comme le ferait l'hébergeur, et écrit le résultat dans "
             "le journal de l'assistant. Elle ne déploie rien, ne touche à aucune base et ne modifie pas ton code ; elle "
             "refait seulement le cache de build.")


def ligne_retrait(chemins: list[str]) -> str:
    """La ligne qui retire ces caches : à la Corbeille si macOS le permet, sinon un effacement dit comme tel."""
    q = " ".join(shlex.quote(c) for c in chemins)
    return f"trash {q}" if CORBEILLE else f"rm -rf -- {q}"
# Ce que coûte la suppression, en chiffres (26/11/2026 : « dire quelles sont les différences de lenteur au premier
# lancement et au bout de combien de temps la vitesse revient »). Mesuré une fois, sur un vrai projet Next.js de taille
# moyenne (cache de 2,5 Go déplacé, puis remis) ; le reste est dit pour ce qu'il est : un ordre de grandeur.
MESURE = [("Build complet de l'application", "5 s", "14 s", "dès le build suivant"),
          ("Première page du serveur de dev", "0,8 s", "1,4 s", "dès la deuxième visite de cette page"),
          ("La même page ensuite", "0,05 s", "0,05 s", "aucune différence")]
COUTS = {".next": "le premier build et la première visite de chaque page sont plus lents, une fois",
         ".turbo": "le premier build refait toutes les tâches au lieu de les reprendre, une fois ; sur un dépôt à "
                   "plusieurs applications, compter la durée d'un build complet de chacune (non mesuré ici)",
         "__pycache__": "imperceptible : quelques millisecondes à la première exécution d'un script",
         ".pytest_cache": "imperceptible : la première série de tests oublie seulement l'ordre des échecs précédents",
         ".ruff_cache": "la première vérification relit tous les fichiers, une fois (quelques secondes)",
         ".mypy_cache": "la première vérification relit tous les fichiers, une fois",
         ".parcel-cache": "le premier build est plus lent, une fois", ".vite": "le premier démarrage du serveur de dev est plus lent, une fois",
         ".cache": "la première utilisation de l'outil est plus lente, une fois"}
SERVEURS = re.compile(r"\b(next|turbo|vite|webpack|nodemon|uvicorn|gunicorn|flask|django|npm (run|start)|pnpm|yarn|bun)\b")
PROFONDEUR = 5                                                    # niveaux sondés sous la racine d'un dépôt
DELAI = 90                                                        # secondes au plus pour mesurer une zone


def maison(cfg: dict) -> Path:
    return scan.chemin((cfg.get("carte") or {}).get("maison") or "~")


def taille(p: Path, delai: int = DELAI) -> tuple[int | None, str]:
    """(octets, état) d'un dossier : `ok`, `partiel` (une partie refusée), `refuse` (illisible), `long` (délai passé)."""
    try:
        with os.scandir(p) as it:
            next(it, None)
    except OSError:
        return None, "refuse"
    try:
        r = subprocess.run(["du", "-sk", str(p)], capture_output=True, text=True, timeout=delai)
    except subprocess.TimeoutExpired:
        return None, "long"
    except OSError:
        return None, "refuse"
    m = re.match(r"\s*(\d+)\s", r.stdout.splitlines()[-1] if r.stdout.strip() else "")
    if not m:
        return None, "refuse"
    return int(m.group(1)) * 1024, "partiel" if r.stderr.strip() else "ok"


def _a_des_depots(d: Path) -> bool:
    try:
        return any((Path(e.path) / ".git").exists() for e in list(os.scandir(d)) if e.is_dir(follow_symlinks=False))
    except OSError:
        return False


def racines_depots(cfg: dict) -> list[Path]:
    """Les dossiers qui contiennent des dépôts de code : ceux de la config, plus ceux du dossier personnel dont un
    enfant direct est un dépôt git."""
    m, out = maison(cfg), [scan.chemin(x) for x in (cfg.get("carte") or {}).get("depots") or []]
    try:
        entrees = [Path(e.path) for e in os.scandir(m) if e.is_dir(follow_symlinks=False) and not e.name.startswith(".")]
    except OSError:
        entrees = []
    for d in sorted(entrees):
        if d.name != "Library" and d not in out and _a_des_depots(d):
            out.append(d)
    return [d for d in out if d.is_dir()]


def _expliquee(raisons: dict, d: Path | str, jour: date) -> str | None:
    """Le chantier d'une zone que l'utilisateur a déjà expliquée (ou reportée), sinon None. 28/11 (essai rejoué) : la carte
    ne lisait jamais `suivi/rangement/dossiers.yml` — après 7 réponses, les 8 zones restaient « à expliquer »."""
    if isinstance(d, Path):
        v = next((x for k, x in raisons.items() if k != scan.RACINE_FICHIERS
                  and scan._dans(d, Path(k)) and scan._dans(Path(k), d)), None)
    else:
        v = raisons.get(d)
    v = v or {}
    if v.get("raison"):
        return f"expliqué : « {v['raison']} »"
    if v.get("reporte_au") and v["reporte_au"] > jour.isoformat():
        return f"question reportée au {v['reporte_au']}"
    return None


def carte(cfg: dict, jour: date | None = None, raisons: dict | None = None) -> dict:
    jour, raisons = jour or date.today(), raisons or {}
    m = maison(cfg)
    ranges = [scan.chemin(r) for r in cfg["racines"]]
    cote = scan.chemin(cfg.get("mise_de_cote") or "~/À vérifier avant suppression")
    depots = racines_depots(cfg)

    def nature(d: Path) -> tuple[str, str]:
        if scan._dans(d, cote) and scan._dans(cote, d):                    # 27/11 : même dossier, quelle que soit la forme des accents
            return "mise de côté", "à vider toi-même, après vérification"
        if any(scan._dans(d, r) and scan._dans(r, d) for r in ranges) or any(scan._dans(r, d) for r in ranges):
            return "dossiers rangés", "bureau et dossiers"
        if d in depots or (d / ".git").exists():
            return "dépôts de code", "dépôts de code"
        if d.name == "Library":
            return "données des applications", "aucun : géré par le système"
        if any(x.suffix == ".photoslibrary" for x in _enfants(d)):
            return "photos", "photothèque : comptes, album de tri des captures"
        if d.name in ("Music", "Musique") or any(x.suffix == ".musiclibrary" for x in _enfants(d)):
            return "musique", "aucun pour l'instant"
        return "autre", _expliquee(raisons, d, jour) or "à expliquer : pourquoi est-il là ?"

    visibles, caches, racine_fichiers = [], [], 0
    try:
        entrees = sorted(os.scandir(m), key=lambda e: e.name.lower())
    except OSError:
        entrees = []
    for e in entrees:
        if e.is_symlink():
            continue
        if not e.is_dir(follow_symlinks=False):
            try:
                racine_fichiers += e.stat(follow_symlinks=False).st_size
            except OSError:
                pass
        elif e.name.startswith(".") and e.name != ".Trash":
            caches.append(Path(e.path))
        else:
            visibles.append(Path(e.path))
    photos = [x for d in visibles for x in _enfants(d) if x.suffix == ".photoslibrary"]
    with ThreadPoolExecutor(max_workers=8) as pool:
        mesures = dict(zip(visibles + caches + photos, pool.map(taille, visibles + caches + photos)))
    zones = []
    for d in visibles:
        n, c = ("corbeille", "à vider toi-même") if d.name == ".Trash" else nature(d)
        zones.append({"zone": str(d), "poids": mesures[d][0], "etat": mesures[d][1], "nature": n, "chantier": c})
    lus = [mesures[d][0] for d in caches if mesures[d][0] is not None]
    if caches:
        zones.append({"zone": "dossiers cachés", "poids": sum(lus), "nature": "réglages et caches des outils",
                      "etat": "ok" if len(lus) == len(caches) else "partiel", "chantier": "aucun pour l'instant"})
    if racine_fichiers:
        zones.append({"zone": "fichiers à la racine", "poids": racine_fichiers, "etat": "ok", "nature": "autre",
                      "chantier": _expliquee(raisons, scan.RACINE_FICHIERS, jour) or "à expliquer : pourquoi sont-ils là ?"})
    zones.sort(key=lambda z: -(z["poids"] or 0))
    return {"jour": jour.isoformat(), "maison": str(m), "disque": scan.disque(cfg), "zones": zones,
            "phototheques": [{"chemin": str(p), "poids": mesures[p][0], "etat": mesures[p][1]} for p in photos],
            "racines_depots": [str(d) for d in depots]}


def _enfants(d: Path) -> list[Path]:
    try:
        return [Path(e.path) for e in os.scandir(d)]
    except OSError:
        return []


def _poids(z: dict) -> str:
    if z["poids"] is None:
        return ("non mesurable ici — Réglages Système → Stockage" if z["etat"] == "refuse"
                else "non mesuré (trop long)")
    return scan.poids(z["poids"]) + (" au moins (lecture partielle)" if z["etat"] == "partiel" else "")


def ecran_carte(c: dict) -> str:
    d = c["disque"]
    L = [f"🗺️ CARTE DE L'ORDINATEUR — {c['jour']}",
         f"Disque : {str(d['libre_go']).replace('.', ',')} Go libres sur {str(d['total_go']).replace('.', ',')} Go"
         + (" — ❌ critique" if d["critique"] else ""), "",
         "| Zone | Poids | Ce que c'est | Chantier |", "|---|---|---|---|"]
    L += [f"| `{scan.court(z['zone'])}` | {_poids(z)} | {z['nature']} | {z['chantier']} |" for z in c["zones"]]
    for p in c["phototheques"]:
        L.append(f"| ↳ photothèque `{scan.court(p['chemin'])}` | {_poids(p)} | photos | photothèque : comptes, album de tri des captures |")
    return "\n".join(L)


def processus() -> list[tuple[str, str]] | None:
    """[(dossier courant, ligne de commande)] des programmes de l'utilisateur ; None si le système ne le dit pas
    (outil absent, refusé, trop long) : on ne sait pas, ce n'est pas « rien ne tourne »."""
    out = []
    try:
        ps = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=10).stdout
        lsof = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fpn"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    if not ps.strip() or not lsof.strip():
        return None
    cmd = {l.split(None, 1)[0]: l.split(None, 1)[1] for l in ps.splitlines() if len(l.split(None, 1)) == 2}
    pid = None
    for l in lsof.splitlines():
        if l.startswith("p"):
            pid = l[1:]
        elif l.startswith("n") and pid in cmd:
            out.append((l[1:], cmd[pid]))
    return out


def _git(depot: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(depot), *args], capture_output=True, text=True, timeout=30)


def detail(p: Path) -> dict:
    """Ce qu'un cache contient, pour comprendre avant de décider (26/11/2026, « je veux comprendre ce qui peut me prendre
    46 Go ») : poids, nombre de fichiers, depuis quand il s'accumule, quand il a servi pour la dernière fois, la
    répartition par mois, et ses plus gros sous-dossiers. Les dates viennent des fichiers : un indice, pas une preuve."""
    poids, n, vieux, recent, mois, sous = 0, 0, None, None, {}, {}
    for d, ds, fs in os.walk(p):
        ds[:] = [x for x in ds if not os.path.islink(os.path.join(d, x))]
        haut = Path(d).relative_to(p).parts[:3]
        for f in fs:
            try:
                st = os.lstat(os.path.join(d, f))
            except OSError:
                continue
            n += 1
            poids += st.st_size
            t = st.st_mtime
            vieux, recent = (t if vieux is None else min(vieux, t)), (t if recent is None else max(recent, t))
            m = date.fromtimestamp(t).strftime("%Y-%m")
            mois[m] = mois.get(m, 0) + st.st_size
            if haut:
                k = "/".join(haut)
                sous[k] = sous.get(k, 0) + st.st_size
    return {"poids": poids, "fichiers": n,
            "depuis": date.fromtimestamp(vieux).isoformat() if vieux else None,
            "dernier": date.fromtimestamp(recent).isoformat() if recent else None,
            "par_mois": dict(sorted(mois.items())),
            "sous_dossiers": [{"chemin": k, "poids": v} for k, v in sorted(sous.items(), key=lambda x: -x[1])[:4]]}


PETIT = 50e6                                                       # sous ce poids, un cache rejoint la dernière étape


def etapes(caches: list[dict]) -> list[dict]:
    """La commande en étapes : une ligne par cache qui pèse, dans un seul ordre, dit à l'écran — du plus anciennement
    utilisé au plus récent (à date égale, le plus léger d'abord). L'essai est donc le cache qui sert le moins. Les
    petits caches ensemble, puis, en dernier et un par un, ceux qui ont servi aujourd'hui (⚠️). Source UNIQUE : la
    commande complète est la suite de ces lignes, sans les ⚠️ (27/11, essai grandeur nature)."""
    auj = date.today().isoformat()
    du_jour = [c for c in caches if c.get("dernier") == auj]
    reste = [c for c in caches if c.get("dernier") != auj]
    gros = [c for c in reste if c["poids"] >= PETIT]
    petits = [c for c in reste if c["poids"] < PETIT]
    ordre = [[c] for c in sorted(gros, key=lambda c: (c.get("dernier") or "", c["poids"]))]
    if petits:
        ordre.append(petits)
    ordre += [[c] for c in sorted(du_jour, key=lambda c: c["poids"])]
    out = []
    for i, groupe in enumerate(ordre, 1):
        depots = sorted({c["depot"] for c in groupe})
        if len(groupe) == 1:
            commande = ligne_retrait([groupe[0]["chemin"]])
        else:                                                      # les miettes : une ligne par dépôt
            commande = "\n".join(ligne_retrait([c["chemin"] for c in groupe if c["depot"] == d]) for d in depots)
        out.append({"n": i, "chemins": [c["chemin"] for c in groupe], "depots": depots,
                    "poids": sum(c["poids"] for c in groupe), "commande": commande,
                    "dernier": groupe[0].get("dernier") if len(groupe) == 1 else None,
                    "aujourdhui": len(groupe) == 1 and groupe[0].get("dernier") == auj})
    return out


def commande_complete(et: list[dict]) -> str:
    """La suite exacte des lignes des étapes, sans celles d'un cache qui a servi aujourd'hui."""
    return "\n".join(e["commande"] for e in et if not e["aujourdhui"])


def _candidats(depot: Path) -> list[Path]:
    """Les dossiers au nom de cache ou de dépendances d'un dépôt ; on n'entre ni dans eux, ni dans `.git`."""
    out = []

    def sonder(d: Path, niveau: int) -> None:
        try:
            entrees = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError:
            return
        for e in entrees:
            if not e.is_dir(follow_symlinks=False) or e.name == ".git":
                continue
            if (Path(e.path) / "pyvenv.cfg").exists() and e.name not in A_PART:
                continue                                           # un environnement Python sous un autre nom : on n'y entre pas
            if e.name in CACHES or e.name in A_PART:
                out.append(Path(e.path))
            elif niveau < PROFONDEUR and not (Path(e.path) / ".git").exists():
                sonder(Path(e.path), niveau + 1)

    sonder(depot, 1)
    return out


INCONNU = object()


def depots(cfg: dict, en_cours=INCONNU) -> dict:
    """`en_cours` : la liste des programmes (tests), None si elle n'a pas pu être lue ; par défaut, elle est lue ici.
    Sans elle, aucun cache n'entre dans la commande : on ne retire pas ce qu'une application utilise peut-être."""
    en_cours = processus() if en_cours is INCONNU else en_cours
    verifie = en_cours is not None
    en_cours = en_cours or []
    liste = []
    for racine in racines_depots(cfg):
        for depot in sorted(p for p in _enfants(racine) if (p / ".git").exists()):
            liste.append(depot)
    m = maison(cfg)
    liste += sorted(p for p in _enfants(m) if (p / ".git").exists() and p not in liste and not p.name.startswith("."))
    out = []
    for depot in liste:
        marche = next((c for d, c in en_cours if (Path(d) == depot or depot in Path(d).parents) and SERVEURS.search(c)), None)
        caches, a_part, laisses = [], [], []
        for p in _candidats(depot):
            rel = str(p.relative_to(depot))
            if _git(depot, "ls-files", "--", rel).stdout.strip():
                laisses.append({"chemin": str(p), "raison": "git y suit au moins un fichier"})
            elif _git(depot, "check-ignore", "-q", rel).returncode != 0:
                laisses.append({"chemin": str(p), "raison": "git ne l'ignore pas : il fait peut-être partie du projet"})
            elif p.name in A_PART:
                a_part.append({"chemin": str(p), "poids": taille(p)[0] or 0, "raison": A_PART[p.name]})
            elif marche:
                laisses.append({"chemin": str(p), "raison": "une application tourne depuis ce dépôt : l'arrêter d'abord"})
            elif not verifie:
                laisses.append({"chemin": str(p), "poids": taille(p)[0] or 0,
                                "raison": "non vérifié : impossible de savoir si une application l'utilise"})
            else:
                caches.append({"chemin": str(p), "depot": str(depot), "nature": CACHES[p.name],
                               "role": ROLES.get(p.name, CACHES[p.name]), **detail(p)})
        if caches or a_part or laisses:
            out.append({"depot": str(depot), "en_marche": bool(marche), "caches": caches, "a_part": a_part, "laisses": laisses})
    out.sort(key=lambda x: -sum(c["poids"] for c in x["caches"]))
    chemins = [c["chemin"] for x in out for c in x["caches"]]
    return {"jour": date.today().isoformat(), "depots": out, "processus_verifies": verifie,
            "total": sum(c["poids"] for x in out for c in x["caches"]), "dossiers": len(chemins),
            "etapes": (et := etapes([c for x in out for c in x["caches"]])),
            "commande": commande_complete(et), "corbeille": bool(CORBEILLE)}


def _mois(par_mois: dict) -> str:
    return " · ".join(f"{m} {scan.poids(v)}" for m, v in par_mois.items() if v >= 1e8) or "—"


def ecran_depots(r: dict, racine: Path | None = None) -> str:
    L = [f"🧰 DÉPÔTS DE CODE — caches reconstructibles : {scan.poids(r['total'])} dans {r['dossiers']} dossier(s)", ""]
    if not r.get("processus_verifies", True):
        lig = ligne_terminal(racine, "python3 scripts/solo.py scan --depots") if racine else \
            "python3 scripts/solo.py scan --depots (depuis le dossier de l'assistant)"
        L += ["⚠️ Lancé depuis le bac à sable de l'assistant, le scan ne voit pas les applications en marche : il ne "
              "propose donc rien, par prudence. Pour la vraie liste, ouvre un Terminal (n'importe lequel : depuis le "
              "Finder, ton éditeur ou un autre projet) et colle cette ligne ; l'assistant lira lui-même le résultat, "
              "rien à recopier ici :", "", "    " + lig, "    " + DIT_SCAN, ""]
        if not r.get("etapes"):
            return "\n".join(L)
    noms = sorted({Path(c["chemin"]).name for x in r["depots"] for c in x["caches"]})
    L += ["🛡️ La garantie : " + GARANTIE, "",
          "⏱️ Ce que coûte « plus lent », mesuré sur un vrai projet Next.js de taille moyenne (cache retiré, puis remis) :", "",
          "| | Avec le cache | Sans le cache, une seule fois | La vitesse revient |", "|---|---|---|---|"]
    L += [f"| {quoi} | {avec} | {sans} | {retour} |" for quoi, avec, sans, retour in MESURE]
    L += ["", "La lenteur ne dure qu'un lancement : l'outil refait son cache en travaillant, et tout redevient aussi rapide "
          "qu'avant. Ensuite, le cache repart d'une taille normale (0,25 Go après un build dans la mesure, contre 2,5 Go "
          "avant) : les vieux fichiers ne reviennent pas.", ""]
    if noms:                                                       # 27/11 : jamais un titre sans ligne
        L += ["Outil par outil, dans tes dépôts (seul Next.js a été mesuré ; le reste est un ordre de grandeur) :"]
        L += [f"- `{n}` : {COUTS.get(n, COUTS['.cache'])}" for n in noms] + [""]
    if r.get("etapes"):
        L += ["Après l'étape 1 (l'essai), lance une fois l'application de ce dépôt : tu vois toi-même ce que ça coûte "
              "avant de décider de la suite.", ""]
    L += [
          "Ce n'est ni une erreur ni un risque : les outils de développement gardent ces fichiers pour aller plus vite et "
          "ne font jamais le ménage eux-mêmes. Ils prennent de la place sans ralentir l'ordinateur ; le ménage est à "
          "refaire de temps en temps. Chaque dossier ci-dessous est ignoré par git et n'a aucun fichier suivi ; aucun "
          "serveur lancé depuis son dépôt n'a été vu. Une session de travail ou un éditeur ouvert sur un dépôt ne se "
          "voit pas : un cache qui a servi aujourd'hui est donc signalé ⚠️, et il passe en dernier.", ""]
    for x in r["depots"]:
        if not x["caches"]:
            continue
        L += [f"### `{scan.court(x['depot'])}` — {scan.poids(sum(c['poids'] for c in x['caches']))}", "",
              "| Cache | Poids | Fichiers | S'accumule depuis | Dernier usage | Ce que c'est |", "|---|---|---|---|---|---|"]
        menus = [c for c in x["caches"] if c["poids"] < 1e6]
        for c in sorted((c for c in x["caches"] if c["poids"] >= 1e6), key=lambda c: -c["poids"]):
            L.append(f"| `{Path(c['chemin']).relative_to(x['depot'])}` | {scan.poids(c['poids'])} | {c.get('fichiers', '—')} "
                     f"| {c.get('depuis') or '—'} | {c.get('dernier') or '—'} | {c['role']} |")
        if menus:
            L.append(f"| et {len(menus)} petit(s) cache(s) | {scan.poids(sum(c['poids'] for c in menus))} | | | | "
                     + " · ".join(sorted({c['role'].split(' :')[0] for c in menus})) + " |")
        gros = [c for c in x["caches"] if c["poids"] >= 1e9]
        for c in sorted(gros, key=lambda c: -c["poids"]):
            L.append(f"- `{Path(c['chemin']).relative_to(x['depot'])}` par mois : {_mois(c.get('par_mois') or {})} · "
                     "dedans : " + " · ".join(f"`{s['chemin']}` {scan.poids(s['poids'])}" for s in c.get("sous_dossiers") or []))
        L.append("")
    L += ["Les dates sont un indice, pas une preuve : un outil peut resservir une vieille archive si une partie du code "
          "n'a pas bougé. La garantie tient dans tous les cas : un cache encore utile se refait.", ""]
    a_part = [(x, c) for x in r["depots"] for c in x["a_part"]]
    if a_part:
        L += [f"À part, hors de la commande ({scan.poids(sum(c['poids'] for _, c in a_part))}) :"]
        vus = {}
        for _, c in a_part:
            vus.setdefault(c["raison"], [0, 0])
            vus[c["raison"]][0] += 1
            vus[c["raison"]][1] += c["poids"]
        L += [f"- {n} dossier(s), {scan.poids(p)} — {raison}" for raison, (n, p) in vus.items()] + [""]
    laisses = [c for x in r["depots"] for c in x["laisses"]]
    if laisses:
        L += ["Laissés, jamais proposés :"] + [f"- `{scan.court(c['chemin'])}` — {c['raison']}" for c in laisses] + [""]
    if not r.get("etapes"):
        return "\n".join(L + ["Rien à proposer."])
    L += ["👉 Chaque ligne se colle dans le Terminal, pas dans la conversation : l'assistant ne retire rien lui-même.", ""]
    if not r.get("corbeille", bool(CORBEILLE)):
        L += ["⚠️ Pas de Corbeille en ligne de commande sur cet ordinateur (`trash` absent) : ces lignes EFFACENT, "
              "sans retour possible. Ne les lance que si tu en es sûr.", ""]
    L += ["Par étapes, à lancer par l'utilisateur lui-même, une ligne à la fois. "
          "Ordre : du cache qui n'a pas servi depuis le plus longtemps au plus récent ; la première ligne est donc "
          "l'essai le plus sûr. Après chaque ligne, dis « fait » : l'assistant vérifie lui-même que le dossier est "
          "parti et que git ne voit rien de nouveau. On peut s'arrêter à n'importe quelle étape.", ""]
    for e in r.get("etapes") or []:
        quoi = (f"`{scan.court(e['chemins'][0])}`" if len(e["chemins"]) == 1
                else f"les {len(e['chemins'])} petits caches restants")
        if e.get("dernier"):
            quoi += f" · dernier usage {e['dernier']}"
        if e.get("aujourdhui"):
            quoi += " · ⚠️ a servi aujourd'hui : ferme d'abord ce projet (éditeur, session, serveur)"
        L += [f"{e['n']}. {scan.poids(e['poids'])} — {quoi}"] + ["   " + l for l in e["commande"].splitlines()]
        L += ["   " + dit_retrait(e["chemins"], e["poids"])]
    if r.get("corbeille", bool(CORBEILLE)):
        L += ["", PLACE_CORBEILLE + " Dans la Corbeille du Finder, les dossiers dont le nom commence par un point "
              "(`.next`, `.turbo`…) sont cachés : Cmd + Maj + . les montre (30/11, « je n'ai rien vu arriver dans ma corbeille »)."]
    du_jour = [e for e in r.get("etapes") or [] if e.get("aujourdhui")]
    L += ["", "La commande complète, pour qui la veut d'un coup — exactement les lignes ci-dessus, dans le même ordre"
          + (f", sans {'le cache' if len(du_jour) == 1 else 'les caches'} ⚠️ qui {'a' if len(du_jour) == 1 else 'ont'} "
             "servi aujourd'hui (son étape à part, projet fermé)" if du_jour else "") + " :", "", r["commande"] or "(rien)"]
    return "\n".join(L)


# --- Le suivi par l'assistant lui-même (27/11, essai grandeur nature : « hormis les AR avec le terminal ») -----------
# L'utilisateur ne recopie plus rien du Terminal vers la conversation : la ligne qu'il lance écrit sa trace, que
# l'assistant lit ; le contrôle d'une étape (dossier parti, git inchangé) et la preuve du build sont lus par l'assistant.
# La mise à la Corbeille reste lancée par l'utilisateur : c'est la sécurité choisie le 26/11.
TRACE_DEPOTS = Path("journal/scan/depots.json")
FRAIS = timedelta(hours=2)        # 30/11 : 30 min expiraient pendant que l'utilisateur prenait le temps de comprendre
#                                   (39 min de questions) ; la photo git est reprise à chaque étape (`--avant`), et le
#                                   contrôle vérifie le dossier lui-même : seule la liste des applications vieillit.


def numeros_stables(racine: Path, r: dict) -> dict:
    """Un scan rafraîchi garde les numéros d'étape de la trace du jour (30/11 : les étapes restantes étaient
    renumérotées, l'utilisateur ne retrouvait plus « l'étape 5 ») : une étape qui partage un dossier avec une étape
    d'avant reprend son numéro ; une nouvelle prend le suivant. L'ordre affiché suit les numéros, la commande complète
    aussi."""
    f = racine / TRACE_DEPOTS
    try:
        ancien = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError:
        ancien = {}
    if ancien.get("jour") != r.get("jour") or not ancien.get("etapes") or not r.get("etapes"):
        return r
    pris, suivant = set(), max(e["n"] for e in ancien["etapes"]) + 1
    for e in r["etapes"]:
        n = next((a["n"] for a in ancien["etapes"] if a["n"] not in pris and set(a["chemins"]) & set(e["chemins"])), None)
        if n is None:
            n, suivant = suivant, suivant + 1
        pris.add(n)
        e["n"] = n
    r["etapes"].sort(key=lambda e: e["n"])
    r["commande"] = commande_complete(r["etapes"])
    return r


def garder_depots(racine: Path, r: dict, quand: datetime | None = None) -> None:
    f = racine / TRACE_DEPOTS
    f.parent.mkdir(parents=True, exist_ok=True)
    r = {**r, "fait_a": (quand or datetime.now()).isoformat(timespec="seconds")}
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def relire_depots(racine: Path, maintenant: datetime | None = None) -> dict:
    """La trace du dernier `scan --depots`, seulement si elle est fraîche (moins de 2 h) : une trace de la veille
    ferait proposer des lignes périmées."""
    f = racine / TRACE_DEPOTS
    if not f.is_file():
        raise ValueError("aucune trace : la ligne du Terminal n'a pas encore été lancée")
    r = json.loads(f.read_text(encoding="utf-8"))
    age = (maintenant or datetime.now()) - datetime.fromisoformat(r.get("fait_a", "2000-01-01T00:00:00"))
    if age > FRAIS:
        raise ValueError(f"trace trop ancienne ({int(age.total_seconds() // 60)} min) : relancer la ligne du Terminal")
    return r


def ligne_terminal(racine: Path, quoi: str) -> str:
    """Une ligne à coller dans N'IMPORTE QUEL Terminal (Finder, éditeur, autre projet) : elle commence par le dossier
    de l'assistant, entre guillemets."""
    return f"cd {shlex.quote(str(racine))} && {quoi}"


def _etat_git(depot: str) -> list[str]:
    r = _git(Path(depot), "status", "--porcelain")
    return sorted(r.stdout.splitlines()) if r.returncode == 0 else ["(git illisible)"]


def avant_etape(racine: Path, r: dict, n: int) -> dict:
    """La photo git des dépôts de l'étape n, prise JUSTE AVANT que l'utilisateur lance sa ligne."""
    e = next((e for e in r.get("etapes") or [] if e["n"] == n), None)
    if e is None:
        raise ValueError(f"pas d'étape {n} dans la dernière trace")
    photo = {"n": n, "chemins": e["chemins"], "git": {d: _etat_git(d) for d in e.get("depots") or []},
             "quand": datetime.now().timestamp()}
    f = racine / f"journal/scan/etape-{n}-avant.json"
    f.write_text(json.dumps(photo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return photo


def _ne_apres(p: Path, quand: float | None) -> bool:
    """Le dossier est-il NÉ après la photo d'avant ? (date de création de macOS ; sans elle, on ne conclut pas.)"""
    if quand is None:
        return False
    try:
        st = p.stat()
    except OSError:
        return False
    ne = getattr(st, "st_birthtime", None)
    return ne is not None and ne > quand


def controle_etape(racine: Path, n: int) -> tuple[bool, list[str]]:
    """Après la ligne de l'utilisateur : chaque dossier est parti, et git ne voit rien de NÉ de l'étape (comparé à la
    photo d'avant — un fichier déjà modifié avant n'est pas une alerte)."""
    f = racine / f"journal/scan/etape-{n}-avant.json"
    if not f.is_file():
        raise ValueError(f"pas de photo d'avant pour l'étape {n} : `scan --depots --avant {n}` avant sa ligne")
    photo = json.loads(f.read_text(encoding="utf-8"))
    dits, ok = [], True
    restes = [c for c in photo["chemins"] if Path(c).exists()]
    refaits = [c for c in restes if _ne_apres(Path(c), photo.get("quand"))]
    restes = [c for c in restes if c not in refaits]
    if refaits:                                                    # 30/11 : `__pycache__` du moteur, recréé par le contrôle
        dits.append(f"{len(refaits)} dossier(s) parti(s) puis refait(s) aussitôt par un outil (dossier neuf, "
                    "né après la photo) : " + " · ".join(scan.court(c) for c in refaits[:3]))
    if restes:
        ok = False
        dits += [f"encore là : {scan.court(c)}" for c in restes]
    else:
        dits.append(f"{len(photo['chemins'])} dossier(s) parti(s) à la Corbeille" if CORBEILLE
                    else f"{len(photo['chemins'])} dossier(s) parti(s)")
    for d, avant in photo["git"].items():
        nes = sorted(set(_etat_git(d)) - set(avant))
        if nes:
            ok = False
            dits.append(f"git voit {len(nes)} changement(s) né(s) pendant l'étape dans {scan.court(d)} : " + " · ".join(nes[:3]))
        else:
            dits.append(f"git : rien de nouveau dans {scan.court(d)}")
    return ok, dits


DANGER_BUILD = re.compile(r"migrat|deploy|\bpush\b|seed|\bdb\b|prisma|supabase|drizzle-kit|vercel|netlify|wrangler", re.I)


def preuve_build(racine: Path, depot: str) -> dict:
    """La ligne qui prouve qu'une application se construit encore, ou pourquoi on ne la propose pas. Le script est
    montré tel quel ; un script qui touche une base ou déploie n'est JAMAIS proposé (27/11 : un `build` peut migrer)."""
    d = Path(depot)
    pj = d / "package.json"
    if not pj.is_file():
        return {"depot": depot, "ligne": None, "raison": "pas de package.json : preuve non mesurée ici"}
    try:
        script = (json.loads(pj.read_text(encoding="utf-8")).get("scripts") or {}).get("build")
    except (ValueError, OSError):
        return {"depot": depot, "ligne": None, "raison": "package.json illisible : preuve non mesurée"}
    if not script:
        return {"depot": depot, "ligne": None, "raison": "aucun script build : preuve non mesurée"}
    if DANGER_BUILD.search(script):
        return {"depot": depot, "ligne": None, "script": script,
                "raison": "le script build touche une base ou déploie : jamais proposé ici, à lancer toi-même en connaissance de cause"}
    outil = next((o for f, o in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun"))
                  if (d / f).exists()), "npm")
    sortie = racine / f"journal/scan/build-{d.name}.txt"
    q = shlex.quote(str(sortie))
    return {"depot": depot, "script": script, "sortie": str(sortie),
            "ligne": f"cd {shlex.quote(depot)} && {outil} run build > {q} 2>&1; echo \"code $?\" >> {q}"}


def lire_build(racine: Path, depot: str, depuis: datetime) -> tuple[bool | None, str]:
    """Le résultat de la preuve : None si elle n'a pas été lancée depuis `depuis`."""
    f = racine / f"journal/scan/build-{Path(depot).name}.txt"
    if not f.is_file() or datetime.fromtimestamp(f.stat().st_mtime) < depuis:
        return None, "pas encore lancée"
    lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
    code = next((l for l in reversed(lignes) if l.startswith("code ")), "")
    if not code:
        return None, "en cours (pas encore de code de sortie)"
    ok = code.strip() == "code 0"
    return ok, ("se construit : aucune erreur" if ok else "ÉCHEC du build — dernières lignes : " + " / ".join(lignes[-4:-1]))


def garder(racine: Path, c: dict) -> None:
    f = racine / TRACE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def derniere(racine: Path) -> dict | None:
    f = racine / TRACE
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
