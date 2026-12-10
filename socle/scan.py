#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo scan` — la photographie de l'ordinateur à l'instant T (25/11/2026) : ce qu'il y a, dossier par dossier.

Le script mesure, l'assistant comprend. Ici : l'inventaire (nombre de fichiers, poids, types, dates, doublons exacts),
le bilan daté et ce qui a changé depuis le scan précédent. Le jugement (« ce fichier a-t-il sa place ici ? ») vient de
l'assistant, qui lit l'échantillon de chaque dossier et rend ses verdicts.

  solo scan                      sonde les racines de `config/rangement.yml`, écrit le bilan, dit ce qui a changé
  solo scan --json               le même bilan, lisible par une machine
  solo scan --a-juger            ce que l'assistant doit lire : les dossiers sans verdict (échantillon compris), les
                                 dossiers dont personne n'a encore dit la raison d'être, et les destinations possibles
  solo scan --verdicts <f.json>  reçoit les jugements, calcule le % d'alignement de chaque dossier (alignés / jugés,
                                 « estimé » si tout n'a pas été lu) ; un verdict incohérent est refusé, rien n'est écrit
  solo scan --raison <dossier> "<pourquoi il est là>"        la réponse de l'utilisateur, gardée : plus jamais demandée
  solo scan --reporter <dossier> <AAAA-MM-JJ> --pourquoi "…"  la question revient à cette date, pas avant
  solo scan --reporter-reste <AAAA-MM-JJ> --pourquoi "…"      tout ce qui reste (dossiers non jugés, questions) revient
                                                              à cette date : une passe trop longue s'arrête proprement
  solo scan --carte              la carte de l'ordinateur : le poids de chaque grande zone, avant de choisir quoi ranger
  solo scan --photos             la photothèque : comptes en lecture seule ; --album range les captures (`socle/photos.py`)
  solo scan --depots             les caches reconstructibles des dépôts de code, et la commande que l'utilisateur lance
                                 lui-même (`socle/carte.py`)

Fin honnête : `solo done scan` (code 0 si rien ne reste en plan : chaque dossier jugé, chaque question répondue ou
reportée à une date).

Les dossiers d'abord : un dossier est une ligne, jamais ses fichiers un par un. Une unité fermée (dépôt git, paquet
d'application, dossier de dépendances, dépôt d'un projet de `20-ventures/`) est comptée comme une seule ligne et n'est
pas ouverte. La mémoire tient en une ligne par dossier (`suivi/rangement/dossiers.yml`) : sa raison d'être, dite par
l'utilisateur ; elle n'est lue que pendant un scan. Les liens ne sont jamais suivis. Ce script ne déplace rien, ne supprime rien, n'écrit que dans l'instance :
`journal/scan/<jour>.json` (le bilan) et `_vues/scan.md` (la vue, écrasée à chaque scan).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import unicodedata
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import tracking  # noqa: E402,F401  (`done` y lit le jour de référence)

CONFIG = Path("config/rangement.yml")
JOURNAL = Path("journal/scan")
VUE = Path("_vues/scan.md")
MEMOIRE = Path("suivi/rangement/dossiers.yml")
FERMES_NOM = {"node_modules", ".venv", "venv", "__pycache__", "Library", "$RECYCLE.BIN"}
FERMES_SUFFIXE = (".app", ".photoslibrary", ".musiclibrary", ".bundle", ".framework", ".xcodeproj", ".logicx", ".band")
DEFAUT = {"racines": ["~/Desktop", "~/Downloads", "~/Documents"], "exclure": [], "profondeur": 3, "echantillon": 12,
          "proteges": {"extensions": [], "chemins": []}, "seuils": {"disque_libre_go": 20, "bureau_elements": 30}}


class Refus(ValueError):
    pass


def config(racine: Path) -> dict:
    f = racine / CONFIG
    lu = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    cfg = {**DEFAUT, **lu}
    cfg["proteges"] = {**DEFAUT["proteges"], **(lu.get("proteges") or {})}
    cfg["seuils"] = {**DEFAUT["seuils"], **(lu.get("seuils") or {})}
    return cfg


def zones_ecriture(cible: Path | None = None) -> list[str]:
    """Là où le bac à sable écrit (Claude Code comme Codex) : les zones du rangement, puis le dossier des projets
    (décision B du 06/12/2026), qui n'est PAS une zone du rangement (ni sondé, ni sous le verrou des fichiers)."""
    zones = zones_rangement(cible)
    return zones + ([instance.DOSSIER_PROJETS] if instance.DOSSIER_PROJETS not in zones else [])


def zones_rangement(cible: Path | None = None) -> list[str]:
    """Les dossiers où le rangement déplace (25/11/2026, décision « ouvrir + verrou durci ») : les racines et la mise
    de côté de `config/rangement.yml` de l'instance, sinon celles du gabarit. Écrits tels quels (`~/…`)."""
    f = (cible / "config/rangement.yml") if cible and (cible / "config/rangement.yml").is_file() else instance.MOTEUR / "templates/config/rangement.yml"
    cfg = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    return [str(x) for x in list(cfg.get("racines") or []) + ([cfg["mise_de_cote"]] if cfg.get("mise_de_cote") else [])]


def chemin(brut: str) -> Path:
    return Path(os.path.expanduser(str(brut))).resolve()


def ventures(racine: Path) -> dict[str, str]:
    """{dépôt résolu: slug} des projets de `20-ventures/` : leur dossier s'explique seul, il n'est pas ouvert."""
    out = {}
    for fiche in sorted((racine / "20-ventures").glob("*/_fiche.md")):
        texte = fiche.read_text(encoding="utf-8")
        tete = texte.split("---", 2)[1] if texte.startswith("---") else ""
        m = re.search(r"(?m)^depot:\s*(.+?)\s*$", tete)
        brut = m.group(1).strip().strip("\"'") if m else ""
        if brut and brut not in ("null", "~"):
            out[str(chemin(brut))] = fiche.parent.name
    return out


def protege(f: Path, cfg: dict) -> bool:
    if f.suffix.lower().lstrip(".") in {str(e).lower().lstrip(".") for e in cfg["proteges"]["extensions"]}:
        return True
    return any(_dans(f, chemin(c)) for c in cfg["proteges"]["chemins"])


def nfc(p: Path) -> Path:
    """Un chemin sous une seule forme Unicode (27/11) : macOS rend les noms lus sur le disque lettre et accent séparés
    (NFD), la config les écrit d'un bloc (NFC) ; sans ça, un chemin protégé accentué n'était pas reconnu."""
    return Path(unicodedata.normalize("NFC", str(p)))


def _dans(f: Path, dossier: Path) -> bool:
    f, dossier = nfc(f), nfc(dossier)
    return f == dossier or dossier in f.parents


def ferme(d: Path, depots: dict[str, str]) -> str | None:
    """La raison pour laquelle un dossier est compté sans être ouvert, ou None."""
    if str(d) in depots:
        return f"projet {depots[str(d)]}"
    if d.name in FERMES_NOM:
        return "dossier technique"
    if d.name.lower().endswith(FERMES_SUFFIXE):
        return "paquet d'application"
    if (d / ".git").exists():
        return "dépôt git"
    return None


def _fichiers(d: Path) -> tuple[list[Path], list[Path]]:
    """(fichiers visibles, sous-dossiers visibles) d'un dossier ; ni fichier caché, ni lien suivi, ni dossier illisible."""
    fs, ds = [], []
    try:
        entrees = sorted(os.scandir(d), key=lambda e: e.name.lower())
    except OSError:
        return fs, ds
    for e in entrees:
        if e.name.startswith(".") or e.name in ("Icon\r", "desktop.ini", "Thumbs.db") or e.is_symlink():
            continue
        (ds if e.is_dir(follow_symlinks=False) else fs).append(Path(e.path))
    return fs, ds


def _ligne(d: Path, fichiers: list[Path], cfg: dict, tasse: bool = False) -> dict:
    poids, types, dates, proteges = 0, Counter(), [], 0
    for f in fichiers:
        try:
            s = f.stat()
        except OSError:
            continue
        poids += s.st_size
        types[f.suffix.lower().lstrip(".") or "(sans extension)"] += 1
        dates.append(s.st_mtime)
        proteges += protege(f, cfg)
    return {"fichiers": len(fichiers), "poids": poids, "types": dict(types.most_common(8)),
            "plus_ancien": _jour(min(dates)) if dates else None, "plus_recent": _jour(max(dates)) if dates else None,
            "proteges": proteges, "echantillon": _echantillon(d, fichiers, int(cfg["echantillon"])),
            **({"tasse": True} if tasse else {})}


def _jour(t: float) -> str:
    return datetime.fromtimestamp(t).date().isoformat()


def _echantillon(d: Path, fichiers: list[Path], n: int) -> list[str]:
    """Jusqu'à n fichiers répartis sur tout le dossier (triés par nom), jamais seulement les premiers."""
    if len(fichiers) <= n:
        choix = fichiers
    else:
        pas = len(fichiers) / n
        choix = [fichiers[int(i * pas)] for i in range(n)]
    return [str(f.relative_to(d)) for f in choix]


def _tout(d: Path) -> list[Path]:
    """Tous les fichiers visibles sous d (dossiers au-delà de la profondeur sondée), unités fermées non ouvertes."""
    out = []
    fs, ds = _fichiers(d)
    out += fs
    for s in ds:
        if not (s.name in FERMES_NOM or s.name.lower().endswith(FERMES_SUFFIXE) or (s / ".git").exists()):
            out += _tout(s)
    return out


def inventaire(cfg: dict, depots: dict[str, str]) -> tuple[dict[str, dict], list[str], list[Path]]:
    """({dossier: ligne}, racines absentes, tous les fichiers comptés)."""
    dossiers, absentes, comptes = {}, [], []
    exclus = [chemin(x) for x in cfg["exclure"]]
    fond = int(cfg["profondeur"])

    def sonder(d: Path, niveau: int) -> None:
        if any(_dans(d, x) for x in exclus):
            return
        raison = ferme(d, depots) if niveau else None          # une racine s'ouvre toujours
        if raison:
            dossiers[str(d)] = {"ferme": raison}
            return
        fs, ds = _fichiers(d)
        if niveau >= fond:                                      # plus bas : compté avec ce dossier
            fs = _tout(d)
            dossiers[str(d)] = _ligne(d, fs, cfg, tasse=bool(ds))
            comptes.extend(fs)
            return
        dossiers[str(d)] = _ligne(d, fs, cfg) | {"sous_dossiers": len(ds)}
        comptes.extend(fs)
        for s in ds:
            sonder(s, niveau + 1)

    for brut in cfg["racines"]:
        r = chemin(brut)
        if not r.is_dir():
            absentes.append(str(brut))
            continue
        sonder(r, 0)
    return dossiers, absentes, comptes


def doublons(fichiers: list[Path]) -> list[dict]:
    """Les doublons exacts : même taille puis même empreinte. Seuls les fichiers de même taille sont lus."""
    par_taille: dict[int, list[Path]] = {}
    for f in fichiers:
        try:
            t = f.stat().st_size
        except OSError:
            continue
        if t:
            par_taille.setdefault(t, []).append(f)
    out = []
    for t, groupe in par_taille.items():
        if len(groupe) < 2:
            continue
        par_hash: dict[str, list[Path]] = {}
        for f in groupe:
            try:
                par_hash.setdefault(_empreinte(f), []).append(f)
            except OSError:
                continue
        out += [{"poids": t, "fichiers": sorted(map(str, g))} for g in par_hash.values() if len(g) > 1]
    return sorted(out, key=lambda g: -g["poids"] * (len(g["fichiers"]) - 1))


def _empreinte(f: Path) -> str:
    h = hashlib.sha256()
    with f.open("rb") as flux:
        for bloc in iter(lambda: flux.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


BILAN = re.compile(r"\d{4}-\d{2}-\d{2}\.json")
# La zone de la carte qui n'est pas un dossier : sa raison se garde sous ce nom (`scan --raison "fichiers à la racine" …`).
RACINE_FICHIERS = "fichiers à la racine"


def precedent(racine: Path) -> dict | None:
    """Le dernier bilan écrit (celui du jour compris : un second scan le même jour se compare au premier).
    28/11 (essai rejoué) : `journal/scan/` porte aussi les traces des chantiers (photos.json, carte.json, depots.json…) ;
    seul un fichier daté qui contient des dossiers est un bilan — `photos.json` passait après les dates et faisait planter
    `scan`, puis `scan --raison` le recopiait sous le nom du jour. Un fichier daté abîmé ainsi est sauté, pas lu."""
    for f in sorted((p for p in (racine / JOURNAL).glob("*.json") if BILAN.fullmatch(p.name)), reverse=True):
        try:
            b = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(b, dict) and isinstance(b.get("dossiers"), dict):
            return b
    return None


def difference(avant: dict | None, dossiers: dict[str, dict]) -> dict:
    if avant is None:
        return {"apparus": [], "disparus": [], "bouge": []}
    vieux = avant["dossiers"]
    bouge = [{"dossier": d, "avant": vieux[d].get("fichiers"), "apres": l.get("fichiers")}
             for d, l in dossiers.items() if d in vieux and vieux[d].get("fichiers") != l.get("fichiers")]
    return {"apparus": sorted(set(dossiers) - set(vieux)), "disparus": sorted(set(vieux) - set(dossiers)), "bouge": bouge}


def disque(cfg: dict) -> dict:
    u = shutil.disk_usage(Path.home())
    libre = round(u.free / 1e9, 1)
    return {"libre_go": libre, "total_go": round(u.total / 1e9, 1), "critique": libre < float(cfg["seuils"]["disque_libre_go"])}


def scanner(racine: Path, jour: date) -> dict:
    cfg = config(racine)
    dossiers, absentes, fichiers = inventaire(cfg, ventures(racine))
    if not dossiers:
        raise Refus(f"aucune racine de {CONFIG} n'existe sur cette machine ({', '.join(absentes) or 'liste vide'}) : "
                    "dire avec l'utilisateur quels dossiers sonder, puis les écrire dans ce fichier")
    avant = precedent(racine)
    bilan = {"jour": jour.isoformat(), "precedent": avant["jour"] if avant else None, "premiere_fois": avant is None,
             "racines_absentes": absentes, "disque": disque(cfg), "dossiers": dossiers, "doublons": doublons(fichiers),
             "difference": difference(avant, dossiers)}
    if avant:                                                   # un verdict déjà rendu reste tant que le dossier n'a pas bougé
        for d, l in dossiers.items():
            v = avant["dossiers"].get(d, {})
            if "verdict" in v and v.get("fichiers") == l.get("fichiers"):
                l["verdict"] = v["verdict"]
    ecrire(racine, bilan)
    return bilan


def memoire(racine: Path) -> dict:
    f = racine / MEMOIRE
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}


def _garder(racine: Path, m: dict) -> None:
    f = racine / MEMOIRE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# La raison d'être de chaque dossier, dite par l'utilisateur. Écrit par `scan --raison` et "
                 "`scan --reporter` ; une ligne par dossier.\n"
                 + "".join(f"{json.dumps(d, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}\n"
                           for d, v in sorted(m.items())), encoding="utf-8")


def questions(bilan: dict, m: dict, jour: date) -> list[str]:
    """Les dossiers dont personne n'a dit pourquoi ils sont là : ouverts, non vides, hors racines, sans raison gardée,
    et dont la question n'est pas reportée à plus tard."""
    racines = {d for d in bilan["dossiers"] if not any(str(p) in bilan["dossiers"] for p in Path(d).parents)}
    out = []
    for d, l in bilan["dossiers"].items():
        if "ferme" in l or not l["fichiers"] or d in racines:
            continue
        v = m.get(d) or {}
        if v.get("raison") or (v.get("reporte_au") and v["reporte_au"] > jour.isoformat()):
            continue
        if any((m.get(str(p)) or {}).get("raison") for p in Path(d).parents):   # la raison d'un dossier vaut pour ce qu'il contient
            continue
        out.append(d)
    return out


def _reporte(m: dict, d: str, jour: date) -> bool:
    v = m.get(d) or {}
    return bool(v.get("reporte_au") and v["reporte_au"] > jour.isoformat())


def reporter_reste(racine: Path, au: str, pourquoi: str, jour: date) -> int:
    bilan = precedent(racine)
    if bilan is None:
        raise Refus("aucun scan : rien à reporter")
    e = a_juger(bilan, memoire(racine), jour)
    cibles = list(dict.fromkeys([x["dossier"] for x in e["a_juger"]] + e["questions"]))
    try:
        echeance = date.fromisoformat(au)
    except ValueError:
        raise Refus(f"« {au} » n'est pas une date AAAA-MM-JJ")
    if echeance <= jour or not (pourquoi or "").strip():
        raise Refus("report : une date future et un `--pourquoi`")
    m = memoire(racine)
    for d in cibles:                                            # une raison déjà dite reste ; seul le jugement attend
        m[d] = {**(m.get(d) or {}), "reporte_au": au, "pourquoi": pourquoi.strip(), "le": jour.isoformat()}
    _garder(racine, m)
    return len(cibles)


def a_juger(bilan: dict, m: dict, jour: date) -> dict:
    ouverts = {d: l for d, l in bilan["dossiers"].items() if "ferme" not in l}
    return {"jour": bilan["jour"],
            "a_juger": [{"dossier": d, "fichiers": l["fichiers"], "types": l["types"], "echantillon": l["echantillon"],
                         "raison_connue": (m.get(d) or {}).get("raison")}
                        for d, l in ouverts.items() if l["fichiers"] and "verdict" not in l and not _reporte(m, d, jour)],
            "questions": questions(bilan, m, jour),
            "destinations": [{"dossier": d, "raison": (m.get(d) or {}).get("raison")} for d in ouverts]}


def juger(racine: Path, verdicts: dict) -> dict:
    """Applique les verdicts au dernier bilan. Tout est vérifié avant d'écrire : un seul refus, rien ne change."""
    bilan = precedent(racine)
    if bilan is None:
        raise Refus("aucun scan : lancer `scan` avant de rendre des verdicts")
    cfg, refus, calcules = config(racine), [], {}
    for d, v in (verdicts.get("dossiers") or {}).items():
        l = bilan["dossiers"].get(d)
        if l is None or "ferme" in l:
            refus.append(f"{d} : absent du scan du {bilan['jour']}, ou non ouvert")
            continue
        juges, alignes, ailleurs = v.get("juges"), v.get("alignes"), v.get("ailleurs") or []
        if not isinstance(juges, int) or not isinstance(alignes, int) or not 0 <= alignes <= juges:
            refus.append(f"{d} : `juges` et `alignes` sont deux entiers, alignes ≤ juges")
            continue
        attendu = min(l["fichiers"], len(l["echantillon"]))
        if not attendu <= juges <= l["fichiers"]:
            refus.append(f"{d} : {juges} fichier(s) jugé(s) pour {l['fichiers']} présents — au moins l'échantillon "
                         f"({attendu}), au plus le dossier")
            continue
        if not str(v.get("sujet") or "").strip():
            refus.append(f"{d} : `sujet` vide — dire en une phrase de quoi parle ce dossier")
            continue
        if len(ailleurs) > juges - alignes:
            refus.append(f"{d} : {len(ailleurs)} fichier(s) à déplacer pour {juges - alignes} non aligné(s)")
            continue
        for x in ailleurs:
            f, vers = Path(d) / str(x.get("fichier", "")), chemin(x.get("vers", ""))
            if not f.is_file():
                refus.append(f"{d} : « {x.get('fichier')} » n'est pas un fichier de ce dossier")
            elif protege(f, cfg):
                refus.append(f"{d} : « {x['fichier']} » est protégé — aucun geste ne le touche, pas même une proposition")
            elif not vers.is_dir() or vers == Path(d):
                refus.append(f"{d} : destination « {x.get('vers')} » absente (un dossier qui existe déjà, et un autre)")
            elif not str(x.get("pourquoi") or "").strip():
                refus.append(f"{d} : « {x['fichier']} » sans `pourquoi`")
        calcules[d] = {"pourcent": round(100 * alignes / juges), "juges": juges, "alignes": alignes,
                       "estime": juges < l["fichiers"], "sujet": str(v["sujet"]).strip(),
                       "ailleurs": [{"fichier": x["fichier"], "vers": str(chemin(x["vers"])), "pourquoi": x["pourquoi"]}
                                    for x in ailleurs if x.get("fichier") and x.get("vers") and x.get("pourquoi")]}
    if refus:
        raise Refus("verdicts refusés, rien n'est écrit :\n- " + "\n- ".join(refus))
    if not calcules:
        raise Refus("aucun verdict dans le fichier (clé `dossiers`)")
    for d, v in calcules.items():
        bilan["dossiers"][d]["verdict"] = v
    ecrire(racine, bilan)
    return bilan


def _cle(dossier: str) -> str:
    return RACINE_FICHIERS if dossier.strip().lower() == RACINE_FICHIERS else str(chemin(dossier))


def raison(racine: Path, dossier: str, texte: str, jour: date) -> str:
    d = _cle(dossier)
    if d != RACINE_FICHIERS and not Path(d).is_dir():
        raise Refus(f"{d} n'est pas un dossier de cette machine")
    if not texte.strip():
        raise Refus("raison vide : les mots de l'utilisateur, tels qu'il les a dits")
    m = memoire(racine)
    m[d] = {"raison": texte.strip(), "le": jour.isoformat(), "source": "utilisateur"}
    _garder(racine, m)
    return d


def reporter(racine: Path, dossier: str, au: str, pourquoi: str, jour: date) -> str:
    d = _cle(dossier)
    try:
        echeance = date.fromisoformat(au)
    except ValueError:
        raise Refus(f"« {au} » n'est pas une date AAAA-MM-JJ")
    if echeance <= jour:
        raise Refus(f"report au {au} : une date future (aujourd'hui : {jour.isoformat()})")
    if not (pourquoi or "").strip():
        raise Refus("report sans `--pourquoi` : dire ce qu'on attend")
    m = memoire(racine)
    if (m.get(d) or {}).get("raison"):
        raise Refus(f"{d} a déjà sa raison d'être : rien à reporter")
    m[d] = {"reporte_au": au, "pourquoi": pourquoi.strip(), "le": jour.isoformat()}
    _garder(racine, m)
    return d


def reste(racine: Path, jour: date) -> list[str]:
    """Ce qui est encore en plan après le scan : la liste vide est la fin honnête."""
    bilan = precedent(racine)
    if bilan is None:
        return ["aucun scan n'a été lancé"]
    if bilan["jour"] != jour.isoformat():
        return [f"le dernier scan date du {bilan['jour']} : relancer `scan`"]
    e = a_juger(bilan, memoire(racine), jour)
    return ([f"dossier sans verdict : {court(x['dossier'])}" for x in e["a_juger"]]
            + [f"raison d'être ni dite ni reportée : {court(d)}" for d in e["questions"]])


def veille(racine: Path, jour: date) -> dict:
    """L'état court pour le matin et la semaine, sans rien sonder : le dernier bilan, ce qui revient, et deux mesures
    immédiates (place libre, nombre d'éléments à la première racine). `alertes` est vide quand rien ne presse."""
    if not (racine / CONFIG).is_file():
        return {"actif": False, "alertes": []}
    cfg, bilan = config(racine), precedent(racine)
    e = a_juger(bilan, memoire(racine), jour) if bilan else {"a_juger": [], "questions": []}
    d, alertes = disque(cfg), []
    premiere = next((chemin(r) for r in cfg["racines"] if chemin(r).is_dir()), None)
    bureau = sum(len(x) for x in _fichiers(premiere)) if premiere else None
    if d["critique"]:
        alertes.append(f"disque : {str(d['libre_go']).replace('.', ',')} Go libres (seuil {cfg['seuils']['disque_libre_go']})")
    if bureau is not None and bureau > int(cfg["seuils"]["bureau_elements"]):
        alertes.append(f"{court(str(premiere))} : {bureau} éléments (seuil {cfg['seuils']['bureau_elements']})")
    dernier = date.fromisoformat(bilan["jour"]) if bilan else None
    return {"actif": True, "dernier": bilan["jour"] if bilan else None, "jours": (jour - dernier).days if dernier else None,
            "a_revenir": len(set(x["dossier"] for x in e["a_juger"]) | set(e["questions"])), "disque": d,
            "bureau": bureau, "alertes": alertes}


def verifier(racine: Path, jour: date) -> tuple[list[str], list[str], dict]:
    """Le contrat de `done scan` : (blocages, réserves, chiffres)."""
    blocages = reste(racine, jour)
    bilan = precedent(racine) or {"dossiers": {}, "doublons": [], "racines_absentes": []}
    juges = [l["verdict"] for l in bilan["dossiers"].values() if "verdict" in l]
    reserves = [f"racine absente : {r}" for r in bilan["racines_absentes"]]
    return blocages, reserves, {"dossiers jugés": len(juges), "estimés": sum(1 for v in juges if v["estime"]),
                                "mieux placés ailleurs": sum(len(v["ailleurs"]) for v in juges),
                                "doublons": len(bilan["doublons"])}


def ecrire(racine: Path, bilan: dict) -> None:
    j = racine / JOURNAL / f"{bilan['jour']}.json"
    j.parent.mkdir(parents=True, exist_ok=True)
    j.write_text(json.dumps(bilan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    v = racine / VUE
    v.parent.mkdir(parents=True, exist_ok=True)
    v.write_text(vue(bilan, memoire(racine)), encoding="utf-8")


def poids(n: int) -> str:
    for unite, seuil in (("Go", 1e9), ("Mo", 1e6), ("Ko", 1e3)):
        if n >= seuil:
            return f"{n / seuil:.1f} {unite}".replace(".", ",")
    return f"{n} o"


def court(d: str) -> str:
    maison = str(Path.home())
    return "~" + d[len(maison):] if d == maison or d.startswith(maison + os.sep) else d


def vue(b: dict, m: dict | None = None) -> str:
    """Le bilan lisible : écrasé à chaque scan, jamais édité ; il renvoie au journal daté."""
    L = [f"# Scan de l'ordinateur — {b['jour']}", "",
         f"> Généré par `scan` ; ne pas éditer. Bilan complet : `{JOURNAL}/{b['jour']}.json`. "
         + (f"Comparé au scan du {b['precedent']}." if b["precedent"] else "Premier scan : rien à comparer."), "",
         f"Disque : {str(b['disque']['libre_go']).replace('.', ',')} Go libres sur "
         f"{str(b['disque']['total_go']).replace('.', ',')} Go" + (" — ❌ critique" if b["disque"]["critique"] else ""), ""]
    diff = b["difference"]
    if b["precedent"]:
        L += ["## Depuis le scan précédent", ""]
        L += [f"- apparu : `{court(d)}`" for d in diff["apparus"]]
        L += [f"- disparu : `{court(d)}`" for d in diff["disparus"]]
        L += [f"- `{court(x['dossier'])}` : {x['avant']} → {x['apres']} fichiers" for x in diff["bouge"]]
        if not (diff["apparus"] or diff["disparus"] or diff["bouge"]):
            L.append("- rien n'a bougé")
        L.append("")
    L += ["## Dossiers", "", "| Dossier | Fichiers | Poids | Alignement | Protégés |", "|---|---|---|---|---|"]
    for d, l in b["dossiers"].items():
        if "ferme" in l:
            L.append(f"| `{court(d)}` | — | — | {l['ferme']} (non ouvert) | — |")
            continue
        v = l.get("verdict")
        al = "à juger" if not v else f"{v['pourcent']} %" + (" (estimé)" if v.get("estime") else "")
        L.append(f"| `{court(d)}` | {l['fichiers']}{' (tout le contenu)' if l.get('tasse') else ''} | {poids(l['poids'])} "
                 f"| {al} | {l['proteges'] or '—'} |")
    deplacer = [(d, x) for d, l in b["dossiers"].items() for x in (l.get("verdict") or {}).get("ailleurs", [])]
    if deplacer:
        L += ["", f"## Mieux placés ailleurs : {len(deplacer)} fichier(s)", ""]
        L += [f"- `{court(d)}/{x['fichier']}` → `{court(x['vers'])}` — {x['pourquoi']}" for d, x in deplacer]
    ouvertes = questions(b, m or {}, date.fromisoformat(b["jour"]))
    if ouvertes:
        L += ["", f"## Pourquoi sont-ils là ? {len(ouvertes)} dossier(s) à expliquer", ""]
        L += [f"- `{court(d)}`" for d in ouvertes]
    if b["doublons"]:
        gain = sum(g["poids"] * (len(g["fichiers"]) - 1) for g in b["doublons"])
        L += ["", f"## Doublons exacts : {len(b['doublons'])} groupe(s), {poids(gain)} à récupérer au plus", ""]
        L += [f"- {poids(g['poids'])} × {len(g['fichiers'])} : " + " · ".join(f"`{court(f)}`" for f in g["fichiers"])
              for g in b["doublons"][:20]]
    if b["racines_absentes"]:
        L += ["", "Racines absentes de cette machine : " + ", ".join(b["racines_absentes"])]
    return "\n".join(L) + "\n"


def resume(b: dict) -> str:
    ouverts = {d: l for d, l in b["dossiers"].items() if "ferme" not in l}
    n = sum(l["fichiers"] for l in ouverts.values())
    a_juger = sum(1 for l in ouverts.values() if l["fichiers"] and "verdict" not in l)
    diff = b["difference"]
    L = [f"PREMIERE_FOIS: {'oui' if b['premiere_fois'] else 'non'}",
         f"✅ scan du {b['jour']} : {len(ouverts)} dossiers ouverts, {n} fichiers, "
         f"{len(b['dossiers']) - len(ouverts)} unité(s) fermée(s) non ouverte(s)",
         f"• disque : {b['disque']['libre_go']} Go libres" + (" — ❌ critique" if b["disque"]["critique"] else ""),
         f"• doublons exacts : {len(b['doublons'])} groupe(s)",
         f"• à juger : {a_juger} dossier(s) sans verdict"]
    if b["precedent"]:
        L.append(f"• depuis le {b['precedent']} : {len(diff['apparus'])} apparu(s), {len(diff['disparus'])} disparu(s), "
                 f"{len(diff['bouge'])} dont le contenu a bougé")
    if b["racines_absentes"]:
        L.append("⚠️ racines absentes : " + ", ".join(b["racines_absentes"]))
    L.append(f"→ la vue : {VUE} · le bilan : {JOURNAL}/{b['jour']}.json")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scan")
    p.add_argument("--json", action="store_true")
    p.add_argument("--a-juger", action="store_true")
    p.add_argument("--verdicts", type=Path)
    p.add_argument("--raison", nargs=2, metavar=("DOSSIER", "TEXTE"))
    p.add_argument("--reporter", nargs=2, metavar=("DOSSIER", "DATE"))
    p.add_argument("--reporter-reste", metavar="DATE")
    p.add_argument("--carte", action="store_true")
    p.add_argument("--depots", action="store_true")
    # 27/11 (essai de faisabilité de la photothèque) : le chantier photothèque, par une petite application
    p.add_argument("--photos", action="store_true", help="la photothèque : comptes en lecture seule (socle/photos.py)")
    p.add_argument("--album", action="store_true", help="--photos : ranger les captures dans l'album de tri, après les comptes du jour")
    # 27/11 (essai grandeur nature) : le suivi des dépôts par l'assistant lui-même, sans recopie depuis le Terminal
    p.add_argument("--relire", action="store_true", help="--depots : l'écran de la dernière trace (moins de 2 h)")
    p.add_argument("--avant", type=int, metavar="N", help="--depots : la photo git de l'étape N, juste avant sa ligne")
    p.add_argument("--controle", type=int, metavar="N", help="--depots : l'étape N est-elle faite (parti, git inchangé) ?")
    p.add_argument("--preuve", metavar="DEPOT", help="--depots : la ligne qui prouve que ce dépôt se construit encore")
    p.add_argument("--preuve-lire", metavar="DEPOT", help="--depots : le résultat de cette preuve")
    p.add_argument("--depuis", help="--preuve-lire : AAAA-MM-JJTHH:MM, l'heure où la ligne a été donnée")
    p.add_argument("--pourquoi")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    jour = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.photos:
            import carte
            import photos
            if a.relire:
                r = photos.relire(racine)
            else:
                if a.album and (refus := photos.peut_ranger(racine, jour)):
                    print(f"⛔ album non créé : {refus}")
                    return 1
                comptes = photos.comptes_du_jour(racine, jour) if a.album else None
                try:
                    r = photos.verifier(photos.lancer("album" if a.album else "compter"), jour)
                except photos.OutilsManquants as e:
                    print(f"⛔ photothèque : {e}")
                    return 1
                except subprocess.TimeoutExpired:
                    print("⏳ la fenêtre d'accès à Photos attend une réponse sur le Mac (personne n'a cliqué) : rien n'a été "
                          f"lu. Devant le Mac, relancer ; la fenêtre s'ouvre au nom de « {photos.NOM_APP} ».")
                    return 1
                except (OSError, subprocess.SubprocessError, RuntimeError) as e:
                    quoi = "python3 scripts/solo.py scan --photos" + (" --album" if a.album else "")
                    print(f"⛔ l'assistant ne peut pas ouvrir la petite application d'ici ({e}).\n"
                          "À lancer dans n'importe quel Terminal (Finder → Applications → Utilitaires → Terminal), l'assistant "
                          f"lira le résultat avec `scan --photos --relire` :\n    {carte.ligne_terminal(racine, quoi)}")
                    return 1
                if comptes:
                    r = dict(r, comptes=comptes)
                photos.garder(racine, r)
            print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else photos.ecran(r))
            return 0 if r.get("acces") != "refuse" and not r.get("erreur") and r.get("intact", True) else 1
        if a.carte or a.depots:
            import carte
            if a.carte:
                r = carte.carte(config(racine), jour, memoire(racine))
                carte.garder(racine, r)
                print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else carte.ecran_carte(r))
                return 0
            if a.avant is not None:
                photo = carte.avant_etape(racine, carte.relire_depots(racine), a.avant)
                print(f"📸 étape {a.avant} : photo git prise ({len(photo['git'])} dépôt(s)) — l'utilisateur peut lancer sa ligne")
                return 0
            if a.controle is not None:
                ok, dits = carte.controle_etape(racine, a.controle)
                print(("✅" if ok else "⛔") + f" étape {a.controle} : " + " · ".join(dits))
                return 0 if ok else 1
            if a.preuve:
                b = carte.preuve_build(racine, a.preuve)
                if b.get("script"):
                    print(f"script build de {court(a.preuve)} : {b['script']}")
                print(f"🧪 preuve du build — à coller dans un Terminal, l'assistant lira le résultat :\n    {b['ligne']}\n    {carte.DIT_BUILD}"
                      if b["ligne"] else f"🧪 preuve non proposée : {b['raison']}")
                return 0
            if a.preuve_lire:
                from datetime import datetime as _dt
                ok, dit = carte.lire_build(racine, a.preuve_lire, _dt.fromisoformat(a.depuis) if a.depuis else _dt.min)
                print(("✅ " if ok else "⛔ " if ok is False else "⏳ ") + f"{court(a.preuve_lire)} : {dit}")
                return 0 if ok else 1
            if a.relire:
                r = carte.relire_depots(racine)
            else:
                r = carte.numeros_stables(racine, carte.depots(config(racine)))
                carte.garder_depots(racine, r)
            print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else carte.ecran_depots(r, racine))
            return 0
        if a.raison:
            print(f"✅ raison gardée pour {court(raison(racine, *a.raison, jour))} — elle ne sera plus demandée")
            ecrire(racine, precedent(racine)) if precedent(racine) else None
            return 0
        if a.reporter:
            print(f"✅ question reportée au {a.reporter[1]} pour {court(reporter(racine, *a.reporter, a.pourquoi, jour))}")
            ecrire(racine, precedent(racine)) if precedent(racine) else None
            return 0
        if a.reporter_reste:
            n = reporter_reste(racine, a.reporter_reste, a.pourquoi, jour)
            print(f"✅ {n} dossier(s) reporté(s) au {a.reporter_reste} : ils reviennent à cette date")
            ecrire(racine, precedent(racine))
            return 0
        if a.verdicts:
            b = juger(racine, json.loads(a.verdicts.read_text(encoding="utf-8")))
            for d, l in b["dossiers"].items():
                if "verdict" in l:
                    v = l["verdict"]
                    print(f"• {court(d)} : {v['pourcent']} %{' (estimé)' if v['estime'] else ''} — {v['alignes']}/{v['juges']} "
                          f"alignés, {len(v['ailleurs'])} mieux placé(s) ailleurs")
            return 0
        if a.a_juger:
            b = precedent(racine)
            if b is None:
                raise Refus("aucun scan : lancer `scan` d'abord")
            print(json.dumps(a_juger(b, memoire(racine), jour), ensure_ascii=False, indent=1))
            return 0
        b = scanner(racine, jour)
    except (Refus, ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"⛔ {e}")
        return 1
    print(json.dumps(b, ensure_ascii=False, indent=1) if a.json else resume(b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
