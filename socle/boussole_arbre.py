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
