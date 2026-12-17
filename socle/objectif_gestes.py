"""Retirer un objectif, rouvrir un jalon abandonné à tort (lot E du plan v2, 17/12/2026 — C-051 point 3), à côté de
`objectif.py` (gelé) : chaque geste passe par son passage unique (`objectif._geste`, sous le verrou du suivi).

- **`objectif retirer <slug> --raison "…"`** : un objectif créé par erreur ne reste plus listé pour toujours. Ses
  jalons encore ouverts passent `abandonnee` (preuve : la décision, écrite à côté de lui), son dossier part dans
  `_archive/objectifs/<slug>-<date>/` — jamais supprimé ; les lignes de canevas qui le nomment (`execute: okr:<slug>`)
  sont dites, jamais réécrites seules.
- **`objectif rouvrir <slug> <jalon>`** : un jalon abandonné alors qu'il est toujours au plan validé (le cas des
  préfixes de C-051) revit, preuves gardées, avec la même règle que le plan réintroduit (`objectif._appliquer`) ; le
  journal le dit (`rouvert`). Un jalon terminé ne se rouvre pas ici ; un jalon sorti du plan se remet par le plan.
- **`objectif renommer <slug> --vers <nouveau>`** (v0.1.7 lot 4, 17/12/2026) : l'identifiant change partout d'un geste,
  sous le verrou du suivi — dossier, plan, journal, ids `OBJ-<slug>-…` et leurs renvois au suivi, lignes `okr:<slug>`
  des canevas. Refusé quand un de ses jalons est déjà archivé (une archive est une preuve figée : retirer puis recréer)
  ou pendant une validation commencée. Une panne remet tout en place ; un renvoi ailleurs est dit, jamais réécrit.
- Les trois montrent l'AVANT → APRÈS et n'écrivent que sur `--appliquer`, son oui.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import objectif as o  # noqa: E402
from objectif_plan import DOSSIER, SLUG, Refus, appartient  # noqa: E402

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


def _remplacer(v, ids: dict[str, str], vieux: str, neuf: str, slug: str, nouveau: str):
    """Une valeur du suivi ou du journal, ses renvois à l'objectif refaits : un id exact, un chemin `objectifs/<slug>/…`,
    le `slug` d'un plan."""
    if isinstance(v, dict):
        return {k: (nouveau if k == "slug" and x == slug else _remplacer(x, ids, vieux, neuf, slug, nouveau)) for k, x in v.items()}
    if isinstance(v, list):
        return [_remplacer(x, ids, vieux, neuf, slug, nouveau) for x in v]
    if isinstance(v, str):
        return ids.get(v) or (neuf + v[len(vieux):] if v.startswith(vieux) else v)
    return v


def _citent(racine: Path, slug: str, sauf: set[str]) -> list[str]:
    motif = re.compile(rf"okr:\s*{re.escape(slug)}(?![a-z0-9-])|objectifs/{re.escape(slug)}/")
    out = []
    for f in sorted(racine.rglob("*")):
        rel = f.relative_to(racine)
        if (rel.parts[0] in {".git", "socle_commun", "_archive", "objectifs", "suivi", "_vues"} or str(rel) in sauf
                or f.suffix not in (".md", ".yml", ".yaml") or f.is_symlink() or not f.is_file()):
            continue
        try:
            if motif.search(f.read_text(encoding="utf-8")):
                out.append(str(rel))
        except (OSError, UnicodeDecodeError):
            continue
    return out[:20]


def renommer(racine: Path, slug: str, nouveau: str, aujourd: date, appliquer: bool) -> dict:
    d = o.dossier(racine, slug)
    if slug not in o.objectifs(racine):
        raise Refus(f"« {slug} » n'est pas un objectif posé (`objectif liste`)")
    if not isinstance(nouveau, str) or not SLUG.fullmatch(nouveau) or nouveau == slug:
        raise Refus("--vers <nouveau> : un autre nom, en minuscules et tirets")
    n = o.dossier(racine, nouveau)
    etat = o._etat(racine)
    if n.exists() or any(str(x).startswith(f"OBJ-{nouveau}-") for x in [*(a["id"] for a in etat["actions"]),
                                                                      *o.tracking.archive_index(etat)]):
        raise Refus(f"« {nouveau} » est déjà pris (un objectif, ou des ids OBJ-{nouveau}- au suivi)")
    if [k for k in o.tracking.archive_index(etat) if k.startswith(f"OBJ-{slug}-")]:
        raise Refus(f"des jalons de « {slug} » sont déjà archivés : une archive est une preuve figée, son id ne change "
                    f"pas — retire-le (`objectif retirer`) puis recrée-le sous « {nouveau} »")
    js = o.journal(d)
    if {x["version"] for x in js if x["quoi"] == "validation_commencee"} - {x["version"] for x in js if x["quoi"] == "validation_terminee"}:
        raise Refus("une validation est commencée : termine-la (`objectif valider --reprendre`) avant de renommer")
    ids = {a["id"]: f"OBJ-{nouveau}-{a['id'][len(f'OBJ-{slug}-'):]}" for a in etat["actions"] if appartient(a, slug)}
    toiles = canevas_qui_le_nomment(racine, slug)
    r = {"slug": slug, "nouveau": nouveau, "ids": ids, "canevas": toiles,
         "ailleurs": _citent(racine, slug, set(toiles))}
    if not appliquer:
        return r
    vieux, neuf = f"{DOSSIER}/{slug}/", f"{DOSSIER}/{nouveau}/"
    okr = re.compile(rf"(okr:\s*){re.escape(slug)}(?![a-z0-9-])")
    avant = {racine / t: (racine / t).read_text(encoding="utf-8") for t in toiles}
    textes0 = {x: (d / x).read_text(encoding="utf-8") for x in (o.PLAN, o.JOURNAL) if (d / x).is_file()}

    def faire(etat):                                         # sous le verrou du suivi ; une panne remet tout en place
        for k in ("actions", "liaisons"):
            etat[k] = _remplacer(etat.get(k, []), ids, vieux, neuf, slug, nouveau)
        shutil.move(str(d), str(n))
        plan = n / o.PLAN
        plan.write_text(re.sub(rf"(?m)^slug:\s*{re.escape(slug)}\s*$", f"slug: {nouveau}",
                               plan.read_text(encoding="utf-8")).replace(vieux, neuf), encoding="utf-8")
        if js:
            o.tracking.atomic_write(n / o.JOURNAL, "".join(
                o.json.dumps(_remplacer(x, ids, vieux, neuf, slug, nouveau), ensure_ascii=False) + "\n" for x in js))
        (n / "RENOMME.md").write_text(f"# Renommé le {aujourd.strftime('%d/%m/%Y')}\n\nAncien nom : `{slug}`.\n", encoding="utf-8")
        for f, t in avant.items():
            f.write_text(okr.sub(rf"\g<1>{nouveau}", t), encoding="utf-8")
        o.journal(n)                                         # relu sous son nouveau nom : la forme tient, sinon rien

    try:
        o._ecrire(racine, aujourd, faire)
    except BaseException:
        if n.is_dir() and not d.exists():
            shutil.move(str(n), str(d))
            (d / "RENOMME.md").unlink(missing_ok=True)
            for x, t in textes0.items():
                (d / x).write_text(t, encoding="utf-8")
        for f, t in avant.items():
            f.write_text(t, encoding="utf-8")
        raise
    return r


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="objectif", description=__doc__.split("\n\n")[0])
    p.add_argument("action", choices=["retirer", "rouvrir", "renommer"])
    p.add_argument("slug")
    p.add_argument("jalon", nargs="?")
    p.add_argument("--raison", default="")
    p.add_argument("--vers", default="", help="renommer : le nouveau nom")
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
        elif a.action == "renommer":
            r = renommer(racine, a.slug, a.vers, jour, a.appliquer)
            print(f"✏️ RENOMMER « {a.slug} » → « {r['nouveau']} » — dossier, plan, journal, {len(r['ids'])} id(s) au suivi"
                  + (f", canevas réécrits (`okr:`) : {', '.join(r['canevas'])}" if r["canevas"] else ""))
            if r["ailleurs"]:
                print(f"  ⚠️ d'autres textes le citent encore : {', '.join(r['ailleurs'])} — propose de les reprendre ; ses "
                      "pages se refont à la prochaine `canevas page`")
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
