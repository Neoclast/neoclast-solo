#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo ecole` — une formation suivie en école ou en centre (28/11/2026, lot 2 de la boussole).

« Le contenu pédagogique sera indispensable pour affiner le contexte de l'assistant […] un dossier ressources […]
enrichi au fil des études et [qui] prendra aussi en compte les travaux de groupe avec d'autres élèves. »

  solo ecole poser <formation>   pose le cadre école sur une formation existante (`solo formation nouvelle`) :
                                 `ressources/` (les documents reçus : pdf, .md), `planning.yml`, `groupe.yml`
  solo ecole <formation>         le bilan : planning valide, ce qui tombe aujourd'hui, les 7 jours qui viennent,
                                 les ressources, les tâches du groupe ; refuse un planning ou un groupe illisible

Aucune connexion à une plateforme : l'utilisateur dépose ses documents, la session recopie le planning date par date.
Le jour dit (pas la veille), `/morning-routine` montre la séance ou la tâche de groupe de « moi ».
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formation_fiche as fiche  # noqa: E402
import frontmatter  # noqa: E402
import tracking  # noqa: E402

CADRE = "ecole"
TYPES = ("cours", "rendu", "examen", "groupe", "autre")
LUS = (".pdf", ".md")
RESSOURCES_DOSSIER = "ressources"
TAILLE_MAX = 256_000                # octets : un planning recopié, jamais un document collé


def _date(v, ou: str) -> date:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        raise fiche.Refus(f"{ou} : date {v!r} (AAAA-MM-JJ)")


def _texte(v, ou: str, champ: str, fautes: list) -> str:
    """Une ligne de texte, 300 caractères au plus : une liste ou un alias YAML ne se développe jamais (sécurisation L17)."""
    if v is not None and not isinstance(v, (str, int, float)):
        fautes.append(f"{ou} : `{champ}` est un texte")
        return ""
    s = str(v or "").strip()
    if not s or "\n" in s or len(s) > 300:
        fautes.append(f"{ou} : `{champ}` manque, dépasse 300 caractères ou tient sur plusieurs lignes")
    return s


def _yaml(p: Path) -> dict:
    try:
        if p.is_file() and p.stat().st_size > TAILLE_MAX:
            raise fiche.Refus(f"{p.name} : {TAILLE_MAX // 1000} Ko au plus")
        x = yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else None
    except yaml.YAMLError as e:
        raise fiche.Refus(f"{p.name} illisible : {e}")
    if not isinstance(x, dict):
        raise fiche.Refus(f"{p.name} : absent ou mal formé (poser le cadre : `solo ecole poser <formation>`)")
    return x


def est_ecole(d: Path) -> bool:
    return frontmatter.lire(d / "README.md")[0].get("cadre") == CADRE


def poser(racine: Path, nom: str, aujourd: date) -> list[str]:
    d = fiche.dossier_formation(racine, nom)
    poses = []
    with fiche.verrou(racine):                         # lu sous le verrou : la page et la session écrivent aussi
        fm, corps = frontmatter.lire(d / "README.md")
        if fm.get("cadre") == CADRE:
            raise fiche.Refus(f"{nom} est déjà une formation en école")
        if fm.get("cadre"):
            raise fiche.Refus(f"{nom} a déjà le cadre {fm['cadre']!r} : il ne s'écrase pas")
        (d / RESSOURCES_DOSSIER).mkdir(exist_ok=True)
        for f in ("planning.yml", "groupe.yml"):
            if not (d / f).exists():
                tracking.atomic_write(d / f, (fiche.MODELES / f).read_text(encoding="utf-8"))
                poses.append(f"{fiche.DOSSIER}/{nom}/{f}")
        tracking.atomic_write(d / "README.md", frontmatter.rendre(fm | {"cadre": CADRE, "maj": aujourd.isoformat()}, corps))
    return [f"{fiche.DOSSIER}/{nom}/{RESSOURCES_DOSSIER}/"] + poses


def ressources(d: Path) -> dict:
    r = d / RESSOURCES_DOSSIER
    base = r.resolve()
    tous = sorted(p for p in r.rglob("*") if p.is_file() and not p.name.startswith(".")
                  and p.resolve().is_relative_to(base)) if r.is_dir() else []    # un lien qui sort n'est pas une ressource
    return {"lus": [str(p.relative_to(r)) for p in tous if p.suffix.lower() in LUS],
            "autres": [str(p.relative_to(r)) for p in tous if p.suffix.lower() not in LUS]}


def planning(d: Path) -> list[dict]:
    x = _yaml(d / "planning.yml")
    seances, fautes = x.get("seances") or [], []
    if not isinstance(seances, list):
        raise fiche.Refus("planning.yml : `seances` est une liste")
    base = (d / RESSOURCES_DOSSIER).resolve()
    out = []
    for i, s in enumerate(seances, 1):
        ou = f"planning.yml, ligne {i}"
        if not isinstance(s, dict):
            fautes.append(f"{ou} : {{date, quoi, type}} attendu")
            continue
        try:
            jour = _date(s.get("date"), ou)
        except fiche.Refus as e:
            fautes.append(str(e))
            continue
        quoi = _texte(s.get("quoi"), ou, "quoi", fautes)
        if s.get("type") not in TYPES:
            fautes.append(f"{ou} : type {s.get('type')!r} ({' · '.join(TYPES)})")
        if s.get("ressource"):
            try:
                p = (base / _texte(s["ressource"], ou, "ressource", fautes)).resolve()
                dehors = not p.is_relative_to(base) or not p.is_file()
            except (ValueError, OSError):              # un caractère nul, un nom impossible : une faute, jamais une chute
                dehors = True
            if dehors:
                fautes.append(f"{ou} : ressource {s['ressource']!r} absente de {RESSOURCES_DOSSIER}/")
        out.append({"date": jour.isoformat(), "quoi": quoi, "type": s.get("type"), "ressource": s.get("ressource")})
    if fautes:
        raise fiche.Refus(" · ".join(fautes))
    return sorted(out, key=lambda s: s["date"])


def groupe(d: Path) -> dict:
    x = _yaml(d / "groupe.yml")
    membres, taches, fautes = x.get("membres") or [], x.get("taches") or [], []
    if not isinstance(membres, list) or not isinstance(taches, list):
        raise fiche.Refus("groupe.yml : `membres` et `taches` sont des listes")
    noms = {_texte(m, "groupe.yml, membres", "membre", fautes) for m in membres}
    out = []
    for i, t in enumerate(taches, 1):
        ou = f"groupe.yml, tâche {i}"
        if not isinstance(t, dict):
            fautes.append(f"{ou} : {{qui, quoi, pour}} attendu")
            continue
        qui, quoi = _texte(t.get("qui"), ou, "qui", fautes), _texte(t.get("quoi"), ou, "quoi", fautes)
        if qui not in noms:
            fautes.append(f"{ou} : {t.get('qui')!r} n'est pas un membre du groupe")
        try:
            pour = _date(t.get("pour"), ou)
        except fiche.Refus as e:
            fautes.append(str(e))
            continue
        out.append({"qui": qui, "quoi": quoi, "pour": pour.isoformat()})
    if fautes:
        raise fiche.Refus(" · ".join(fautes))
    return {"membres": sorted(noms), "taches": sorted(out, key=lambda t: t["pour"])}


def du_jour(d: Path, aujourd: date, fautes: list | None = None) -> list[str]:
    """Ce qui tombe aujourd'hui : les séances du planning et les tâches de groupe de « moi ». Rien la veille.
    Avec `fautes`, un fichier illisible s'y range et n'efface pas l'autre (sécurisation L9) ; sans, il refuse."""
    j, out = aujourd.isoformat(), []
    for lire in (lambda: [f"{s['type']} — {s['quoi']}" for s in planning(d) if s["date"] == j],
                 lambda: [f"groupe — {t['quoi']}" for t in groupe(d)["taches"] if t["pour"] == j and t["qui"].casefold() == "moi"]):
        try:
            out += lire()
        except fiche.Refus as e:
            if fautes is None:
                raise
            fautes.append(str(e))
    return out


def bilan(racine: Path, nom: str, aujourd: date) -> str:
    d = fiche.dossier_formation(racine, nom)
    if not est_ecole(d):
        raise fiche.Refus(f"{nom} n'est pas une formation en école : `solo ecole poser {nom}`")
    pl, gr, rs = planning(d), groupe(d), ressources(d)
    fin = (aujourd + timedelta(days=7)).isoformat()
    venir = [s for s in pl if aujourd.isoformat() < s["date"] <= fin]
    out = [f"🏫 ÉCOLE — {nom} · {aujourd:%d/%m/%Y}",
           "📅 AUJOURD'HUI " + (" · ".join(du_jour(d, aujourd)) or "rien"),
           f"🗓️ 7 JOURS    {len(venir)}" + "".join(f"\n   · {s['date']} {s['type']} — {s['quoi']}" for s in venir),
           f"📚 RESSOURCES {len(rs['lus'])} lisible(s)" + (f" · {len(rs['autres'])} autre(s) à convertir en pdf ou .md : "
                                                         + ", ".join(rs["autres"][:5]) if rs["autres"] else ""),
           f"👥 GROUPE     {len(gr['membres'])} membre(s) · {len(gr['taches'])} tâche(s)"
           + "".join(f"\n   · {t['pour']} {t['qui']} — {t['quoi']}" for t in gr["taches"] if t["pour"] >= aujourd.isoformat())]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    import instance
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", help="poser, ou le nom de la formation")
    p.add_argument("formation", nargs="?")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "poser":
            print("✅ cadre école posé : " + " · ".join(poser(racine, a.formation or "", aujourd))
                  + " — dépose tes documents dans ressources/, puis recopions le planning")
        elif a.action:
            print(bilan(racine, a.action, aujourd))
        else:
            raise fiche.Refus("solo ecole <formation> · solo ecole poser <formation>")
    except (fiche.Refus, tracking.Invalid, frontmatter.Illisible) as e:
        print(f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
