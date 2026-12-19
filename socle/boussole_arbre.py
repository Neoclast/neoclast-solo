"""Les savoirs, l'arbre de la boussole et le retrait d'un projet (C-057, C-059 — 16/12/2026), à côté de `boussole.py`.

- **Un savoir** n'a aucun champ à lui : c'est un projet hors boussole (`boussole: non`) qui a des sous-projets
  (`sous_projet_de`). La page et l'écran de rangement le lisent ici, jamais dans une table écrite à la main.
- **L'arbre** branche → savoir → projet : l'écran de rangement le montre toujours (C-059 point 4 : une liste à plat a
  fait croire à l'utilisateur que ses savoirs allaient disparaître).
- **`contrats` et `publics`** d'un projet (C-057) : des listes ordonnées de mots courts ; l'ordre des contrats se règle
  dans la boussole, les publics nourrissent le 🎤 du canevas de référence.
- **Retirer un projet** (C-059 point 3) : il quitte la boussole avec ses passages ; ce qui en dépend (ses sous-projets,
  ses canevas, ses actions ouvertes du suivi) est montré avant le oui. Un projet qui a des sous-projets ne se retire
  pas : ils se rattachent ailleurs d'abord. Le suivi et les canevas ne sont jamais touchés d'ici.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ID = re.compile(r"[a-z0-9][a-z0-9-]*")
LISTES = ("contrats", "publics")
A_RANGER = "a-ranger"


def valider_listes(p: dict, ou: str, refus: type[Exception]) -> None:
    for k in LISTES:
        v = p.get(k)
        if v is None:
            continue
        if not isinstance(v, list) or not all(isinstance(x, str) and ID.fullmatch(x) for x in v):
            raise refus(f"{ou} : {k} attend une liste de mots courts (minuscules, chiffres, tirets), dans l'ordre")
        if len(set(v)) != len(v):
            raise refus(f"{ou} : {k} cite deux fois le même mot")


def enfants(cap: dict, pid: str) -> list[dict]:
    return [p for p in cap.get("projets") or [] if p.get("sous_projet_de") == pid]


def savoirs(cap: dict) -> list[dict]:
    """Les savoirs : les projets hors boussole qui ont des sous-projets, dans l'ordre de la boussole."""
    return [p for p in cap.get("projets") or [] if p.get("boussole") == "non" and enfants(cap, p["id"])]


def branche_de(cap: dict, pid: str) -> str | None:
    par_id, vus = {p.get("id"): p for p in cap.get("projets") or []}, set()
    while pid in par_id and pid not in vus:
        vus.add(pid)
        if par_id[pid].get("branche"):
            return par_id[pid]["branche"]
        pid = par_id[pid].get("sous_projet_de")
    return None


def arbre(cap: dict, titres: dict[str, str]) -> list[str]:
    """L'arbre branche → savoir → projet, une ligne par projet ; une branche vide dit « rien encore »."""
    lignes: list[str] = []

    def descendre(p: dict, prof: int) -> None:
        marque = " · savoir" if p in savoirs(cap) else (" · hors boussole" if p.get("boussole") == "non" else "")
        lignes.append(f"{'  ' * prof}├─ {p.get('nom') or p['id']}{marque}"
                      + (f" · contrats : {' › '.join(p['contrats'])}" if p.get("contrats") else ""))
        for e in enfants(cap, p["id"]):
            descendre(e, prof + 1)

    racines = [p for p in cap.get("projets") or [] if not p.get("sous_projet_de")]
    for b, titre in {**titres, A_RANGER: "À ranger"}.items():
        ici = [p for p in racines if (branche_de(cap, p["id"]) or A_RANGER) == b]
        if not ici and b == A_RANGER:
            continue
        lignes.append(f"{titre}" + ("" if ici else " — rien encore"))
        for p in ici:
            descendre(p, 1)
    return lignes


def ecran_arbre(cap: dict, titres: dict[str, str]) -> str:
    return "\n".join(["🌳 TES BRANCHES, TES SAVOIRS, TES PROJETS"] + arbre(cap, titres))


def _canevas_de(racine: Path, pid: str) -> list[str]:
    try:
        import canevas_maison
    except ImportError:
        return []
    out = []
    for stem, f in canevas_maison.fichiers(racine).items():
        try:
            if (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("projet") == pid:
                out.append(stem)
        except (OSError, yaml.YAMLError):
            continue
    return sorted(out)


def retirer(cap: dict, pid: str, racine: Path, etat: dict | None, refus: type[Exception]) -> list[str]:
    """Retire `pid` du cap (le cap est modifié sur place) et rend les lignes de l'AVANT → APRÈS, dépendances comprises."""
    par_id = {p.get("id"): p for p in cap.get("projets") or []}
    if pid not in par_id:
        raise refus(f"retirer_projets : {pid!r} n'est pas un projet de la boussole")
    fils = enfants(cap, pid)
    if fils:
        raise refus(f"retirer_projets : {par_id[pid].get('nom') or pid} a des sous-projets "
                    f"({', '.join(p.get('nom') or p['id'] for p in fils)}) : rattache-les ailleurs d'abord (`sous_projet_de`)")
    nom = par_id[pid].get("nom") or pid
    cap["projets"] = [p for p in cap["projets"] if p.get("id") != pid]
    avant = len(cap.get("cap") or [])
    cap["cap"] = [e for e in cap.get("cap") or [] if pid not in (e.get("projet"), e.get("devant"))]
    lignes = [f"projet retiré de la boussole : {nom}"]
    if avant != len(cap["cap"]):
        lignes.append(f"  ses passages retirés avec lui : {avant - len(cap['cap'])}")
    toiles = _canevas_de(racine, pid)
    if toiles:
        lignes.append(f"  ses canevas restent dans canevas/, rangés « à ranger » : {', '.join(toiles)}")
    ouvertes = [a["id"] for a in (etat or {}).get("actions") or []
                if a.get("project_id") == pid and a.get("status") not in ("terminee", "abandonnee")]
    if ouvertes:
        lignes.append(f"  ses actions ouvertes restent au suivi : {', '.join(ouvertes)}")
    return lignes


# ───── la maison d'un projet, et sa fin de vie (C-050 point 4, C-052 R8 — v0.1.7, 17/12/2026) ─────
# Chaque projet peut dire où il vit (`maison:`, un dossier de l'instance). Le clore (`clore_projets:`) le retire de la
# boussole ET range sa maison dans un `_archive/` voisin (même parent : une maison privée reste dans sa zone privée).
# Ce qui cite encore son chemin est montré avant le oui ; rien d'autre ne bouge. Git garde le chemin d'avant.
PRIVES = ("famille", "compta", "experts")              # comme PRIVES du verrou (scripts/hooks/contrat_solo.py)
HORS_MAISON = {".git", ".claude", ".agents", "suivi", "scripts", "config", "socle_commun", "_archive", "_vues",
               "00-boussole"}


def maison_valide(racine: Path, maison, refus: type[Exception]) -> None:
    if maison is None:
        return
    m = str(maison).strip().strip("/")
    parts = m.split("/")
    if not m or str(maison).startswith(("/", "~")) or ".." in parts or parts[0] in HORS_MAISON \
            or "_archive" in parts:
        raise refus(f"maison {maison!r} : un dossier de l'instance, en chemin relatif (ni moteur, ni suivi, ni archive)")
    if not (racine / m).is_dir() or (racine / m).is_symlink():
        raise refus(f"maison {maison!r} : dossier introuvable dans l'instance")


def _citent(racine: Path, maison: str, plafond: int = 3000) -> list[str]:
    out, vus = [], 0
    for f in sorted(racine.rglob("*")):
        rel = f.relative_to(racine)
        if rel.parts[0] in {".git", "socle_commun", "_archive"} or f.suffix not in (".md", ".yml", ".yaml", ".txt"):
            continue
        if str(rel).startswith(maison + "/") or f.is_symlink() or not f.is_file():
            continue
        vus += 1
        if vus > plafond:
            break
        try:
            texte = f.read_text(encoding="utf-8")
            if maison + "/" in texte or f"{maison}`" in texte:
                out.append(str(rel))
        except (OSError, UnicodeDecodeError):
            continue
    return out


def clore(cap: dict, pid: str, racine: Path, jour, etat: dict | None, refus: type[Exception]) -> tuple[list[str], tuple | None]:
    """Clore = retirer de la boussole (`retirer`) + ranger sa maison. Rend (lignes de l'AVANT → APRÈS, (source, cible))."""
    p = next((x for x in cap.get("projets") or [] if x.get("id") == pid), None)
    maison = str((p or {}).get("maison") or "").strip().strip("/")
    deplacement, lignes = None, []
    if p is not None and maison:
        maison_valide(racine, maison, refus)
        if len(maison.split("/")) == 1 and maison in PRIVES:
            raise refus(f"clore_projets : la maison de {p.get('nom') or pid} est la zone privée {maison}/ elle-même — "
                        "elle ne s'archive pas hors de sa zone ; range-la à la main")
        src = racine / maison
        dst = src.parent / "_archive" / f"{src.name}-{jour.isoformat()}"
        if dst.exists():
            raise refus(f"clore_projets : {dst.relative_to(racine)} existe déjà")
        deplacement = (maison, str(dst.relative_to(racine)))
        citent = _citent(racine, maison)
        lignes.append(f"  sa maison {maison}/ → {deplacement[1]}/ (rien ne se perd ; git garde le chemin d'avant)")
        if citent:
            lignes.append(f"  {len(citent)} fichier(s) citent encore {maison}/ : {', '.join(citent[:5])}"
                          f"{f' +{len(citent) - 5}' if len(citent) > 5 else ''} — propose de corriger leurs renvois")
    elif p is not None:
        lignes.append("  pas de maison déclarée (`maison:`) : aucun dossier ne se déplace")
    tete = retirer(cap, pid, racine, etat, refus)
    return [tete[0].replace("projet retiré de la boussole", "projet clos"), *lignes, *tete[1:]], deplacement


BRANCHES = Path("config/branches.yml")


def retirees(racine: Path) -> set[str]:
    """C-077 E4 (19/12/2026) : les branches du modèle que l'instance a retirées (`retirer:` de son config/branches.yml)."""
    f = racine / BRANCHES
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    return {str(x) for x in (d.get("retirer") or [])} if isinstance(d, dict) else set()


def retirer_branches(racine: Path, ids: list[str], connues: dict, cap: dict, refus: type[Exception]) -> tuple[str, list[str]]:
    """Le texte du config/branches.yml qui retire ces branches, et les lignes du « ce qui change ». Refus : une branche
    inconnue, celle de l'assistant, ou une branche qui porte encore un projet (il se range d'abord ailleurs)."""
    for b in ids:
        if b not in connues or b == "assistant":
            raise refus(f"retirer_branches : {b!r} n'est pas une branche qui se retire ({' · '.join(k for k in connues if k != 'assistant')})")
        portent = [p["id"] for p in cap.get("projets") or [] if branche_de(cap, p.get("id")) == b]
        import canevas_maison                         # un canevas hors boussole peut porter sa branche (C-049)
        for nom, f in canevas_maison.fichiers(racine).items():
            try:
                d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:
                continue
            if isinstance(d, dict) and d.get("branche") == b:
                portent.append(f"le canevas « {nom} »")
        if portent:
            raise refus(f"retirer_branches : {b!r} porte encore {', '.join(portent)} — range-les d'abord (`branche:`)")
    f = racine / BRANCHES
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    d["retirer"] = sorted(retirees(racine) | set(ids))
    return yaml.safe_dump(d, allow_unicode=True, sort_keys=False), [f"branche retirée du modèle : {connues[b]}" for b in ids]
