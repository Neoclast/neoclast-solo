"""La page d'un OKR, et son bloc sur le canevas (C-031, 08/12/2026).

L'utilisateur fondateur : « lorsque je clique sur OKR, on puisse avoir accès directement à un artefact avec les OKR et
les différents sprints » ; « si mon OKR change, il faut l'aligner avec la canvas. Mais en tout cas, les deux sont
toujours liés ». Constat du prototype : l'OKR était une ligne de texte dans « Ce que ça rapporte », non vue, et son lien
posé en `detail` s'affichait en texte, non cliquable.

Ici : la page d'un objectif de forme okr (`_vues/okr-<slug>.html`, ou `-lien` pour la publier en lien privé), lue
depuis son plan et son journal — jamais une valeur recopiée —, et le résumé que la page du canevas montre à part, avec
un lien cliquable : la page locale à côté d'elle, ou le lien privé gardé (`objectif lien <slug> <https://…>`). Rien ici
n'écrit dans le plan ni dans le journal.
"""
from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

import yaml

import objectif_strategie
from objectif_plan import CASES_CANEVAS, PROPOSEE, Refus, satisfait

ROOT = Path(__file__).resolve().parents[1]
RESSOURCES = ROOT / "templates/objectif"
CANEVAS_PAGE = "00-boussole/canevas-page.yml"   # le lien privé de la page des canevas, lu tel quel (paquet : pas d'import)
LIEN = "page.yml"                    # objectifs/<slug>/page.yml : {url, depuis} — le lien privé de sa page
URL = re.compile(r"https://[^\s<>\"']{8,300}")
STATUTS = {"terminee": "✔ vérifié", "prete": "à faire maintenant", "en_cours": "en cours", "bloquee": "attend un jalon d'avant",
           "en_attente": "attend la fin d'une validation", "abandonnee": "retiré"}
CASES_FR = {"apporte": "Ce que j'apporte", "fais": "Ce que je fais", "appui": "Ce sur quoi je m'appuie",
            "rapporte": "Ce que ça rapporte"}


def lu(racine: Path, slug: str) -> dict:
    """Le plan qui fait foi (la dernière version validée), sinon le plan posé, contrôlé ; le journal ; le point."""
    import objectif as o
    js = o.journal(o.dossier(racine, slug))
    ref = o.reference(js)
    plan = ref["plan"] if ref else o.brouillon(racine, slug, o._etat(racine))
    return {"slug": slug, "plan": plan, "valide": bool(ref), "js": js, "point": o.point(racine, slug) if ref else None,
            "mesures": [x for x in js if x["quoi"] == "mesure"]}


def lien_publie(racine: Path, slug: str) -> str:
    f = racine / "objectifs" / slug / LIEN
    try:
        url = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("url", "") if f.is_file() else ""
    except (OSError, yaml.YAMLError, AttributeError):
        return ""
    return url if isinstance(url, str) and URL.fullmatch(url) else ""


def garder_lien(racine: Path, slug: str, url: str, aujourd: date) -> None:
    import tracking
    if not URL.fullmatch(url or ""):
        raise Refus("lien : une adresse https://… (celle que l'outil de pages a rendue)")
    lu(racine, slug)                                         # un objectif qui existe, lisible
    tracking.atomic_write(racine / "objectifs" / slug / LIEN,
                          yaml.safe_dump({"url": url, "depuis": aujourd.isoformat()}, allow_unicode=True))


def resultats(c: dict, mesures: list[dict]) -> list[dict]:
    import objectif_vue as vue
    der = vue.derniers(c, mesures)
    out = []
    for r in c["resultats"]:
        m = der.get(r["id"])
        ecart = r["valeur"] - r["depart"]
        part = (1.0 if satisfait(r, m["valeur"]) else max(0.0, min(1.0, (m["valeur"] - r["depart"]) / ecart))) if m and ecart else (
            1.0 if m and satisfait(r, m["valeur"]) else 0.0)
        out.append({"id": r["id"], "mesure": r["mesure"], "depart": r["depart"], "valeur": r["valeur"],
                    "sens": "≥" if r["sens"] == "au_moins" else "≤", "echeance": r["echeance"], "source": r["source"],
                    "releve": m["valeur"] if m else None, "le": m["le"] if m else None,
                    "atteint": bool(m and satisfait(r, m["valeur"])), "part": round(part, 3),
                    "unite": r.get("unite", ""), "compte": r.get("compte", "")})
    return out


def du_canevas(racine: Path, ident: str, lien: bool = False) -> list[dict]:
    """Les OKR rattachés à ce canevas, pour son bloc à part sur la page : ce qu'ils visent, où ils en sont, et l'adresse
    de leur page (la page locale à côté, ou le lien privé gardé — jamais une autre adresse)."""
    import objectif as o
    out = []
    for slug in o.objectifs(racine):
        try:
            x = lu(racine, slug)
        except (Refus, OSError, ValueError):
            continue                                         # un objectif illisible se dit à `/objectif`, pas ici
        p = x["plan"]
        if p["critere"]["forme"] != "okr" or (p.get("ancre") or {}).get("canevas") != ident:
            continue
        adresse = lien_publie(racine, slug) if lien else f"okr-{slug}.html"
        s = objectif_strategie.rattachee(racine, slug)
        strat = (s["url"] if lien else f"strategie-{slug}.html") if s["fichier"] else ""
        out.append({"slug": slug, "objectif": p["objectif"], "case": ou(p["ancre"]),
                    "condition": p["critere"].get("condition", ""), "valide": x["valide"],
                    "resultats": resultats(p["critere"], x["mesures"]), "page": adresse,
                    "strategie": strat})
    return out


def ou(a: dict) -> str:
    """« Ce que ça rapporte » — et, s'il sert d'autres cases (C-065 point 2), « · sert aussi : Le lien, Par où »."""
    noms = dict(CASES_CANEVAS)
    return CASES_FR[a["case"]] + (f" · sert aussi : {', '.join(noms[x] for x in a['aussi'])}" if a.get("aussi") else "")


def _n(v) -> str:
    return f"{v:g}"


def vers_le_canevas(racine: Path, lien: bool) -> str:
    """L'adresse de la page des canevas depuis celle de l'OKR (09/12 : « naviguer sur ma page OKR et Canvas qui sont
    liées ») : le fichier voisin en local ; en lien, seulement le lien privé gardé — jamais une autre adresse."""
    if not lien:
        return "canevas.html"
    try:
        url = (yaml.safe_load((racine / CANEVAS_PAGE).read_text(encoding="utf-8")) or {}).get("url", "")
    except (OSError, yaml.YAMLError, AttributeError):
        return ""
    return url if isinstance(url, str) and URL.fullmatch(url) else ""


def nom_du_canevas(racine: Path, ident: str) -> str:
    import objectif_vue as vue
    try:
        f = next((racine / d / f"{ident}.yml" for d in (vue.CANEVAS, vue.CANEVAS_ANCIEN) if (racine / d / f"{ident}.yml").is_file()),
                 racine / vue.CANEVAS / f"{ident}.yml")
        nom = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("nom")
    except (OSError, yaml.YAMLError, AttributeError):
        nom = None
    return nom if isinstance(nom, str) and nom.strip() else ident


def page(racine: Path, slug: str, aujourd: date, lien: bool = False) -> Path:
    import tracking
    x = lu(racine, slug)
    p, h = x["plan"], html.escape
    if p["critere"]["forme"] != "okr":
        raise Refus(f"« {slug} » n'est pas un OKR (critère {p['critere']['forme']}) : sa page est le point (`objectif point`)")
    nom, vers = nom_du_canevas(racine, p["ancre"]["canevas"]), vers_le_canevas(racine, lien)
    pt = x["point"] or {}
    etat = ("Atteint" if pt.get("atteint") else f"Version {pt['version']} validée") if x["valide"] else "Pas encore validé"
    rcs = "".join(
        f'<article class="rc{" ok" if r["atteint"] else ""}"><h3>{h(r["mesure"])}</h3>'
        f'<div class="barre" role="img" aria-label="{int(r["part"] * 100)} % du chemin"><span style="width:{r["part"] * 100:.1f}%"></span></div>'
        f'<p class="chiffres"><span>départ <b>{_n(r["depart"])}</b></span><span>relevé <b>{_n(r["releve"]) if r["releve"] is not None else "—"}</b>'
        + (f' <small>le {h(r["le"])}</small>' if r["le"] else "") + f'</span><span>visé <b>{r["sens"]} {_n(r["valeur"])}</b>'
        + (f' {h(r["unite"])}' if r["unite"] else "")
        + (f' <small>pour le {h(r["echeance"])}</small>' if r["echeance"] != PROPOSEE else "") + "</span></p>"
        + (f'<p class="doux">Ce qui compte : {h(r["compte"])}</p>' if r["compte"] else "")
        + f'<p class="doux">Comment on le voit : {h(r["source"])}{" · ✅ atteint" if r["atteint"] else ""}</p></article>'
        for r in resultats(p["critere"], x["mesures"]))
    statuts = {j["id"]: j["statut"] for j in pt.get("verifies", []) + pt.get("restant", [])}
    jal = "".join(f'<li class="{"fait" if statuts.get(j["id"]) == "terminee" else ""}"><b>{h(j["titre"])}</b>'
                  f'<small>{h(j["echeance"]) if j["echeance"] != PROPOSEE else "date à poser"} · '
                  f'{h(STATUTS.get(statuts.get(j["id"], ""), "pas encore au suivi"))}</small></li>'
                  for j in p["jalons"])
    import objectif_sprint as sp
    sprints = sp.frise(x["js"], p, aujourd)
    css = (RESSOURCES / "page.css").read_text(encoding="utf-8")
    doc = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
           + ("" if lien else "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">")
           + f'<title>OKR — {h(p["objectif"])}</title><style>{css}</style></head><body><main class="page">'
           + objectif_strategie.fil(racine, slug, lien, "okr", nom)
           + f'<header class="tete"><div><p class="origine">Ton OKR · rattaché à <b>{h(ou(p["ancre"]))}</b> de ton canevas '
           f'<b>{h(nom)}</b></p><h1>{h(p["objectif"])}</h1></div><div class="pret"><div class="etat{" ok" if pt.get("atteint") else " valide" if x["valide"] else ""}">{h(etat)}</div>'
           f'<small>les cibles vivent ici, une seule fois</small></div></header>'
           + (f'<p class="condition">À condition que : {h(p["critere"]["condition"])}</p>' if p["critere"].get("condition") else "")
           + f'<section><div class="entete"><h2>Les résultats clés</h2></div><div class="rcs">{rcs}</div></section>'
           f'<section><div class="entete"><h2>Les sprints</h2></div>{sprints}</section>'
           f'<section><div class="entete"><h2>Le carnet de réflexion</h2></div>{sp.carnet.section(x["js"])}</section>'
           f'<section><div class="entete"><h2>Les jalons du plan</h2></div><ol class="jalons">{jal}</ol></section>'
           f'<p class="doux">Page générée par ton assistant le {aujourd.isoformat()}, depuis ton OKR et ses relevés ; elle se régénère '
           'après chaque relevé ou chaque sprint, jamais retouchée à la main. Elle n\'écrit rien : ce que tu veux changer, tu le dis '
           'à ton assistant.</p></main></body></html>')
    f = racine / f"_vues/okr-{slug}{'-lien' if lien else ''}.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(f, doc)
    objectif_strategie.page(racine, slug, aujourd, lien, nom, p["objectif"], css)     # sa stratégie, si rattachée
    return f


def geste(racine: Path, a, aujourd: date) -> int:
    """`objectif page <slug> [--lien]` · `objectif lien <slug> <adresse>`."""
    import instance
    if a.action == "strategie":
        return objectif_strategie.geste(racine, a, aujourd)
    if a.action == "lien":
        garder_lien(racine, a.slug, a.cible or "", aujourd)
        print(f"✅ lien gardé : chaque mise à jour de la page se republie à cette même adresse, et ton canevas y renvoie\n→ {a.cible}")
        return 0
    f = page(racine, a.slug, aujourd, a.lien)
    deja = lien_publie(racine, a.slug)
    print(f"✅ page écrite : {f.relative_to(racine)}" + (
        (f"\n→ republie-la à son lien, qui ne change pas : {deja}" if deja else
         f"\n→ publie-la en lien privé (artefact), donne le lien, puis `{instance.cli()} objectif lien {a.slug} <adresse>`")
        if a.lien else f"\n→ {f.as_uri()}"))
    return 0
