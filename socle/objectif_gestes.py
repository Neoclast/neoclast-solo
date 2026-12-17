"""Retirer un objectif, rouvrir un jalon abandonné à tort (lot E du plan v2, 17/12/2026 — C-051 point 3), à côté de
`objectif.py` (gelé) : chaque geste passe par son passage unique (`objectif._geste`, sous le verrou du suivi).

- **`objectif retirer <slug> --raison "…"`** : un objectif créé par erreur ne reste plus listé pour toujours. Ses
  jalons encore ouverts passent `abandonnee` (preuve : la décision, écrite à côté de lui), son dossier part dans
  `_archive/objectifs/<slug>-<date>/` — jamais supprimé ; les lignes de canevas qui le nomment (`execute: okr:<slug>`)
  sont dites, jamais réécrites seules.
- **`objectif rouvrir <slug> <jalon>`** : un jalon abandonné alors qu'il est toujours au plan validé (le cas des
  préfixes de C-051) revit, preuves gardées, avec la même règle que le plan réintroduit (`objectif._appliquer`) ; le
  journal le dit (`rouvert`). Un jalon terminé ne se rouvre pas ici ; un jalon sorti du plan se remet par le plan.
- Les deux montrent l'AVANT → APRÈS et n'écrivent que sur `--appliquer`, son oui.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import objectif as o  # noqa: E402
from objectif_plan import DOSSIER, Refus, appartient  # noqa: E402

ARCHIVE = Path("_archive/objectifs")
MOT = "RETIRE.md"


def canevas_qui_le_nomment(racine: Path, slug: str) -> list[str]:
    out = []
    for d in ("canevas", "00-boussole/canevas"):
        for f in sorted((racine / d).glob("*.yml")) if (racine / d).is_dir() else []:
            try:
                if f"okr:{slug}" in f.read_text(encoding="utf-8"):
                    out.append(str(f.relative_to(racine)))
            except (OSError, UnicodeDecodeError):
                continue
    return out


def retirer(racine: Path, slug: str, raison: str, aujourd: date, appliquer: bool) -> dict:
    d = o.dossier(racine, slug)
    if slug not in o.objectifs(racine):
        raise Refus(f"« {slug} » n'est pas un objectif posé (`objectif liste`)")
    if not raison.strip() or len(raison) > 500:
        raise Refus("--raison \"…\" : pourquoi il part, en une phrase (elle reste à côté de lui)")
    cible = racine / ARCHIVE / f"{slug}-{aujourd.isoformat()}"
    n = 2
    while cible.exists():
        cible = racine / ARCHIVE / f"{slug}-{aujourd.isoformat()}-{n}"
        n += 1
    ouverts = [a["id"] for a in o._etat(racine)["actions"] if appartient(a, slug) and a["status"] not in o.tracking.TERMINAL]
    r = {"slug": slug, "ouverts": ouverts, "archive": str(cible.relative_to(racine)), "canevas": canevas_qui_le_nomment(racine, slug)}
    if not appliquer:
        return r
    ref = str((cible / MOT).relative_to(racine))

    def faire(etat):                                         # sous le verrou du suivi : la preuve existe avant l'écriture
        (d / MOT).write_text(f"# Objectif retiré le {aujourd.strftime('%d/%m/%Y')}\n\n{raison.strip()}\n\n"
                             f"Jalons ouverts passés `abandonnee` : {', '.join(ouverts) or 'aucun'}.\n", encoding="utf-8")
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(cible))
        for a in etat["actions"]:
            if appartient(a, slug) and a["status"] not in o.tracking.TERMINAL:
                a["status"] = "abandonnee"
                a["evidence"] = [*a.get("evidence", []), {"kind": "decision", "reference": ref, "verified_at": o.maintenant(),
                                                          "verified_by": "utilisateur"}]

    try:
        o._ecrire(racine, aujourd, faire)
    except BaseException:                                    # le suivi n'a pas changé : le dossier revient à sa place
        if cible.is_dir() and not d.exists():
            shutil.move(str(cible), str(d))
            (d / MOT).unlink(missing_ok=True)
        raise
    return r


def rouvrir(racine: Path, slug: str, jalon: str, aujourd: date, appliquer: bool) -> dict:
    d = o.dossier(racine, slug)
    k = o.aid(slug, jalon)
    etat = o._etat(racine)
    a = next((x for x in etat["actions"] if x["id"] == k and appartient(x, slug)), None)
    ref = o.reference(o.journal(d))
    if a is None or ref is None:
        raise Refus(f"« {jalon} » n'est pas un jalon de « {slug} » au suivi")
    if a["status"] != "abandonnee":
        raise Refus(f"« {jalon} » est {a['status']} : seul un jalon abandonné se rouvre ici")
    if jalon not in {j["id"] for j in ref["plan"]["jalons"]}:
        raise Refus(f"« {jalon} » n'est plus au plan validé (v{ref['version']}) : il revient par le plan, pas ici")
    r = {"slug": slug, "jalon": jalon, "version": ref["version"]}
    if not appliquer:
        return r

    def faire(js, etat):
        x = next(y for y in etat["actions"] if y["id"] == k)
        if x["status"] != "abandonnee":                      # relu sous le verrou : un autre geste a pu passer
            raise Refus(f"« {jalon} » n'est plus abandonné : rien n'est écrit")
        etape = any(e.get("kind") == "etape" for e in x.get("evidence", []))
        x["status"] = "en_cours" if etape else "prete"       # la règle du plan réintroduit, preuves gardées
        o._recalculer(etat, slug, set())
        return x["status"], [{"quoi": "rouvert", "jalon": jalon, "version": ref["version"]}], None

    r["statut"] = o._geste(racine, d, aujourd, faire)
    return r


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="objectif", description=__doc__.split("\n\n")[0])
    p.add_argument("action", choices=["retirer", "rouvrir"])
    p.add_argument("slug")
    p.add_argument("jalon", nargs="?")
    p.add_argument("--raison", default="")
    p.add_argument("--appliquer", action="store_true", help="écrire, sur son oui")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    jour = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.action == "retirer":
            r = retirer(racine, a.slug, a.raison, jour, a.appliquer)
            print(f"🗄️ RETIRER « {a.slug} » — AVANT : listé, {len(r['ouverts'])} jalon(s) ouvert(s) · APRÈS : rangé dans "
                  f"{r['archive']}/, ses jalons ouverts abandonnés (la raison reste à côté de lui)")
            if r["canevas"]:
                print(f"  ⚠️ des canevas le nomment encore (`okr:{a.slug}`) : {', '.join(r['canevas'])} — propose de les reprendre")
        else:
            if not a.jalon:
                raise Refus("rouvrir <slug> <jalon>")
            r = rouvrir(racine, a.slug, a.jalon, jour, a.appliquer)
            print(f"↩️ ROUVRIR {a.jalon} de « {a.slug} » — AVANT : abandonné · APRÈS : "
                  f"{r.get('statut', 'prêt (ou en cours si une étape est prouvée)')}, preuves gardées (plan v{r['version']})")
        print("✅ écrit" if a.appliquer else "→ rien n'est écrit : montre-le, puis `--appliquer` sur son oui")
    except (Refus, o.tracking.Invalid, OSError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
