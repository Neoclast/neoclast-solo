"""La vidéo, sa part sans effet de bord : la loi (config/video.yml), le contrôle du manifest, les fiches des vidéos
et le niveau de la formation. Lu par le rendu, les fournisseurs et la CLI (`video.py`) ; n'importe aucun d'eux."""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
RESSOURCES = ROOT / "templates"                # la loi et le gabarit de rendu ; dans un paquet, ceux qu'il embarque
import formation  # noqa: E402  (module pour tous : la vidéo s'apprend par sa formation)
import frontmatter  # noqa: E402


DOSSIER = "videos"
STATUTS = {"brouillon": "✏️ script à écrire", "script_valide": "🎬 script validé, à rendre", "rendue": "📦 rendue, à publier",
           "publiee": "✅ publiée", "abandonnee": "abandonnée"}
ROLES = ("accroche", "corps", "appel")
NIVEAUX = ("decouverte", "guide", "autonome")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
MP4 = "video.mp4"
FORMATION = "video"                         # formations/video/ : le slug du sujet « vidéo »
MARGE_VOIX = 0.5                            # secondes : la voix tient dans la vidéo, à cette marge près
FICHIER_SIMPLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")   # un fichier DU dossier de la vidéo, jamais un chemin
SCORE_MONTEE = 60                           # une séance notée au moins 60/100 au niveau actuel


class Refus(Exception):
    pass


class Partiel(Refus):
    """Arrêté en chemin : une partie est écrite (et peut-être payée). Le message dit laquelle, jamais « rien »."""


def loi(racine: Path) -> dict:
    return frontmatter.loi(racine, "video", RESSOURCES)


def lire(p: Path) -> tuple[dict, str]:
    try:
        return frontmatter.lire(p)
    except frontmatter.Illisible as e:
        raise Refus(f"{p.parent.name}/{e}")


def jour_iso(v) -> date | None:
    """Une date AAAA-MM-JJ (texte ou date YAML), sinon None : jamais une date devinée."""
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


rendre = frontmatter.rendre


# ─────────────────────────────── le manifest : un seul contrôle ───────────────────────────────

def valider_manifest(m, l: dict) -> list[str]:
    """Le contrôle du script, le même pour `video valider` et pour le rendu (V2)."""
    if not isinstance(m, dict):
        return ["le manifest n'est pas un objet JSON"]
    out = []
    if not isinstance(m.get("format"), str) or m["format"] not in (l.get("formats") or {}):
        out.append(f"`format` {m.get('format')!r} inconnu ({' · '.join(l.get('formats') or {})})")
    fps = m.get("fps", l.get("fps"))
    if not isinstance(fps, int) or not 12 <= fps <= 60:
        out.append(f"`fps` {fps!r} : un entier entre 12 et 60")
    scenes = m.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return out + ["`scenes` : au moins une scène"]
    mini, maxi, tmax = float(l.get("scene_min", 1)), float(l.get("scene_max", 4)), int(l.get("texte_max", 90))
    total = 0.0
    for i, s in enumerate(scenes, 1):
        if not isinstance(s, dict):
            out.append(f"scène {i} : illisible")
            continue
        d = s.get("duree")
        if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d):
            out.append(f"scène {i} : `duree` en secondes requise")
        else:
            total += d
            if d > maxi:
                out.append(f"scène {i} : {d} s, plus de {maxi:g} s (au-delà, l'attention décroche)")
            elif d < mini:
                out.append(f"scène {i} : {d} s, moins de {mini:g} s (trop court pour être lu)")
        texte = str(s.get("texte") or "").strip()
        if not texte:
            out.append(f"scène {i} : `texte` vide")
        elif len(texte) > tmax:
            out.append(f"scène {i} : {len(texte)} caractères à l'écran, {tmax} au plus")
        if s.get("role") not in ROLES:
            out.append(f"scène {i} : `role` {s.get('role')!r} ({' · '.join(ROLES)})")
    if isinstance(scenes[0], dict) and scenes[0].get("role") != "accroche":
        out.append("scène 1 : ce doit être l'accroche (`role: accroche`), dès la première seconde")
    if total > float(l.get("duree_max", 60)):
        out.append(f"{total:g} s au total, {l.get('duree_max', 60)} s au plus")
    couleurs = m.get("couleurs") or {}
    if not isinstance(couleurs, dict):
        return out + ["`couleurs` : un objet {fond, texte, accent}"]
    for k, v in couleurs.items():
        if k not in ("fond", "texte", "accent") or not HEX.match(str(v)):
            out.append(f"couleur {k}={v!r} : fond, texte ou accent, en #RRVVBB")
    return out


def valider_voix(m: dict, d: Path) -> list[str]:
    """La voix et ses mots, s'il y en a : le fichier existe, la voix tient dans la vidéo, les mots sont dans la voix."""
    v = m.get("voix")
    if not v:
        return []
    if not isinstance(v, dict) or not v.get("fichier"):
        return ["`voix` : un objet avec `fichier` (posé par `video voix`)"]
    out = []
    if not fichier_du_dossier(v["fichier"]):
        out.append(f"voix : {v['fichier']!r} — un nom de fichier du dossier de la vidéo, jamais un chemin")
    elif not (d / str(v["fichier"])).is_file():
        out.append(f"voix : {v['fichier']} absent du dossier de la vidéo")
    dv, total = v.get("duree"), duree(m)
    if not isinstance(dv, (int, float)) or isinstance(dv, bool) or not math.isfinite(dv) or dv <= 0:
        out.append("voix : `duree` en secondes requise")
    elif dv > total + MARGE_VOIX:
        out.append(f"la voix dure {dv:g} s, la vidéo {total:g} s : allonger les scènes ou raccourcir le texte")
    fin = 0.0
    for i, w in enumerate(m.get("mots") or [], 1):
        if not (isinstance(w, dict) and str(w.get("texte") or "").strip() and isinstance(w.get("debut"), (int, float))
                and isinstance(w.get("fin"), (int, float)) and math.isfinite(w["debut"]) and math.isfinite(w["fin"])
                and w["debut"] < w["fin"] and w["debut"] >= fin - 1e-6):
            out.append(f"mot {i} : `texte`, `debut` < `fin`, dans l'ordre")
            break
        fin = w["fin"]
    if m.get("mots") and isinstance(dv, (int, float)) and fin > dv + MARGE_VOIX:
        out.append(f"les mots finissent à {fin:g} s, après la voix ({dv:g} s)")
    return out


def valider_visuels(m: dict, d: Path) -> list[str]:
    out = []
    for i, s in enumerate(m.get("scenes") or [], 1):
        v = s.get("visuel") if isinstance(s, dict) else None
        if v is None:
            continue
        if not isinstance(v, dict) or not str(v.get("prompt") or "").strip():
            out.append(f"scène {i} : `visuel` attend un `prompt` (ce que l'image montre)")
        elif v.get("fichier") and not fichier_du_dossier(v["fichier"]):
            out.append(f"scène {i} : {v['fichier']!r} — un nom de fichier du dossier de la vidéo, jamais un chemin")
        elif v.get("fichier") and not (d / str(v["fichier"])).is_file():
            out.append(f"scène {i} : {v['fichier']} absent du dossier de la vidéo")
    return out


def controle(d: Path, l: dict) -> tuple[dict | None, list[str]]:
    """LE contrôle d'une vidéo, pour valider, valider le script et rendre : le manifest, sa voix, ses visuels."""
    m, err = manifest(d)
    if err:
        return m, err
    return m, valider_manifest(m, l) + valider_voix(m, d) + valider_visuels(m, d)


def fichier_du_dossier(f) -> bool:
    """Un nom simple (ni chemin absolu, ni `..`, ni dossier) : le rendu ne lit que le dossier de la vidéo."""
    return isinstance(f, str) and bool(FICHIER_SIMPLE.fullmatch(f)) and ".." not in f


def duree(m: dict) -> float:
    return sum(s.get("duree") or 0 for s in m.get("scenes") or [] if isinstance(s, dict))


# ─────────────────────────────── les vidéos ───────────────────────────────

def dossier_video(racine: Path, slug: str) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug or ""):
        raise Refus(f"slug {slug!r} : minuscules, chiffres et tirets")
    d = racine / DOSSIER / slug
    base = racine / DOSSIER
    if base.is_symlink() or d.is_symlink() or (d.exists() and not d.resolve().is_relative_to(base.resolve())):
        raise Refus(f"{DOSSIER}/{slug} est un lien vers un autre dossier : une vidéo vit dans l'instance, jamais ailleurs")
    return d


def manifest(d: Path) -> tuple[dict | None, list[str]]:
    p = d / "manifest.json"
    if not p.is_file():
        return None, ["manifest.json absent"]
    try:
        return json.loads(p.read_text(encoding="utf-8")), []
    except json.JSONDecodeError as e:
        return None, [f"manifest.json illisible : {e}"]


def erreurs_fiche(fm: dict, l: dict) -> list[str]:
    out = [f"`{k}` requis" for k in ("type", "statut", "titre", "canal", "format", "niveau", "cree") if not str(fm.get(k) or "").strip()]
    if fm.get("type") and fm["type"] != "video":
        out.append(f"`type` {fm['type']!r} : video")
    if fm.get("statut") and fm["statut"] not in STATUTS:
        out.append(f"`statut` {fm['statut']!r} ({' · '.join(STATUTS)})")
    if fm.get("canal") and fm["canal"] not in (l.get("canaux") or {}):
        out.append(f"`canal` {fm['canal']!r} inconnu ({' · '.join(l.get('canaux') or {})})")
    if fm.get("format") and fm["format"] not in (l.get("formats") or {}):
        out.append(f"`format` {fm['format']!r} inconnu")
    if fm.get("niveau") and fm["niveau"] not in NIVEAUX:
        out.append(f"`niveau` {fm['niveau']!r} ({' · '.join(NIVEAUX)})")
    if fm.get("statut") == "publiee" and not (fm.get("publiee_le") and fm.get("lien")):
        out.append("publiée sans `publiee_le` ni `lien` (donnés par l'utilisateur)")
    if fm.get("publiee_le") and jour_iso(fm["publiee_le"]) is None:
        out.append(f"`publiee_le` {fm['publiee_le']!r} : une date AAAA-MM-JJ")
    ms = fm.get("mesures") or []
    if not isinstance(ms, list) or any(not isinstance(x, dict) or jour_iso(x.get("date")) is None for x in ms):
        out.append("`mesures` : une liste, chacune avec sa `date` AAAA-MM-JJ")
    if fm.get("statut") == "abandonnee" and not fm.get("raison"):
        out.append("abandonnée sans `raison`")
    return out


def erreurs_rendu(fm: dict, d: Path) -> list[str]:
    if fm.get("statut") in ("rendue", "publiee"):
        mp4 = d / MP4
        if not mp4.is_file() or mp4.stat().st_size == 0:
            return [f"{fm.get('statut')} sans {MP4} dans le dossier (`video rendu`)"]
    return []


def videos(racine: Path) -> list[dict]:
    l = loi(racine)
    out = []
    d = racine / DOSSIER
    for v in sorted(p for p in d.iterdir() if p.is_dir()) if d.is_dir() else []:   # rendu-video/ vit hors de videos/
        f = v / "video.md"
        try:
            fm, _ = lire(f) if f.is_file() else ({}, "")
            err = erreurs_fiche(fm, l) if fm else ["video.md absent"]
        except (Refus, yaml.YAMLError) as e:
            fm, err = {}, [str(e)]
        m, err_m = controle(v, l)
        if fm:
            err = err + erreurs_rendu(fm, v)
        if fm.get("statut") in ("script_valide", "rendue") and err_m:
            err = err + [f"script validé mais manifest refusé : {' · '.join(err_m)}"]
        out.append({"slug": v.name, **fm, "manifest": m is not None, "manifest_ok": m is not None and not err_m,
                    "duree": duree(m) if m else None, "erreurs": err, "erreurs_manifest": err_m})
    return out


def niveau_formation(racine: Path) -> str | None:
    p = racine / formation.DOSSIER / FORMATION / "README.md"
    return formation.lire(p)[0].get("niveau") if p.is_file() else None


def etat_niveau(racine: Path) -> dict:
    """Le niveau de la formation vidéo et ce qui manque pour monter : une séance notée et une vidéo rendue, au niveau actuel."""
    d = racine / formation.DOSSIER / FORMATION
    if not (d / "README.md").is_file():
        return {"niveau": None, "suivant": "decouverte", "manque": ["une première vidéo (`video nouvelle`)"]}
    fm, _ = formation.lire(d / "README.md")
    niveau = fm.get("niveau")
    depuis = str(fm.get("niveau_depuis") or fm.get("cree") or "")
    i = NIVEAUX.index(niveau) if niveau in NIVEAUX else 0
    suivant = NIVEAUX[i + 1] if i + 1 < len(NIVEAUX) else None
    manque = []
    if fm.get("statut") != "en_cours":
        manque.append(f"la formation est {fm.get('statut')}")
    deja = int(fm.get("seances_avant_niveau") or 0)          # les séances notées avant la montée ne comptent plus
    if not any(s["score"] >= SCORE_MONTEE for s in formation.seances(d)[deja:]):
        manque.append(f"une séance notée {SCORE_MONTEE}/100 ou plus au niveau {niveau} (`formation seance video`)")
    if not any(v.get("niveau") == niveau and v.get("statut") in ("rendue", "publiee") for v in videos(racine)):
        manque.append(f"une vidéo rendue au niveau {niveau} (`video rendu`)")
    return {"niveau": niveau, "depuis": depuis, "suivant": suivant, "manque": manque if suivant else []}


def niveau_atteint(racine: Path, requis: str) -> bool:
    n = etat_niveau(racine)["niveau"]
    return n in NIVEAUX and NIVEAUX.index(n) >= NIVEAUX.index(requis)
