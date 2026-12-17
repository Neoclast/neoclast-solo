"""Le carnet de réflexion d'un OKR, et son bilan de fin (C-033 et débrief du 09/12/2026).

L'utilisateur fondateur : « ces phrases fortes, elles seront peut-être pas toujours associées au projet […] un petit
carnet qui va être lié aux OKR, en fait, vraiment un carnet de réflexion et de percussion […] on sait ce qu'on a mis
dans la réflexion pour ces sprints. Et puis comme ça, on l'a souvent sous le nez. Et puis à la fin, s'il y a des
choses qui doivent incorporer le produit durablement, on le fera. Mais si […] elle ne correspond plus trop à notre
projet, elle restera stockée uniquement dans cette stratégie qui sera archivée » ; « faire un point une fois qu'on a
fini nos différents sprints, de voir qu'est-ce qu'on a réfléchi et qu'est-ce qu'on garde ». Constat : une phrase forte
captée (🔥) n'existait que dans la conversation ; et un OKR manqué ou abandonné ne pouvait pas se clore.

Tout vit au journal de l'objectif (ajout seul, `oublier` efface le texte) : une phrase, mot pour mot, avec son sujet et
le sprint pendant lequel elle est née ; son tri (garder : elle entre durablement quelque part, dit où, sur son oui ;
laisser : elle reste archivée avec cet OKR) ; le bilan de fin de l'OKR (atteint · manqué · abandonné, et ce qu'on a
appris), qui veut le carnet trié et aucun sprint ouvert. Rien de ce carnet ne s'écrit ailleurs dans le même geste.

  solo objectif carnet <slug> noter --texte "…" --sujet "…" [--le AAAA-MM-JJ, le jour où elle a été dite]
  solo objectif carnet <slug> garder|laisser --phrase <numéro> [--ou "où elle entre"]
  solo objectif clore <slug> --verdict atteint|manque|abandonne --appris "…"
"""
from __future__ import annotations

from datetime import date
from html import escape as h

from objectif_plan import Refus

SORTS = {"garder": "gardée", "laisser": "laissée"}
ISSUES = {"atteint": "atteint", "manque": "manqué", "abandonne": "abandonné"}
FORME = {
    "phrase": {"n": "version", "texte": "texte", "sujet": "texte", "sprint": str, "le": "date"},
    "phrase_triee": {"n": "version", "sort": tuple(SORTS.values()), "ou": str},
    "okr_clos": {"issue": tuple(ISSUES), "appris": "texte"},
}
LIBRES = {"phrase": ("texte", "sujet"), "phrase_triee": ("ou",), "okr_clos": ("appris",)}


def phrases(js: list[dict]) -> list[dict]:
    tri = {x["n"]: x for x in js if x["quoi"] == "phrase_triee"}
    return [x | {"tri": tri.get(x["n"])} for x in js if x["quoi"] == "phrase"]


def a_trier(js: list[dict], sprint: int | None = None) -> list[dict]:
    return [x for x in phrases(js) if not x["tri"] and (sprint is None or x["sprint"] == str(sprint))]


def clos(js: list[dict]) -> dict | None:
    return next((x for x in js if x["quoi"] == "okr_clos"), None)


def noter(js: list[dict], texte: str, sujet: str, le: str | None, aujourd: date) -> dict:
    """`le` : le jour où elle a été dite (une phrase reprise d'un ancien carnet garde sa date et son sprint)."""
    import objectif_sprint
    if clos(js):
        raise Refus("cet OKR est clos : une phrase neuve va au carnet de l'OKR suivant")
    manque = [m for v, m in ((texte, "--texte : la phrase, mot pour mot, telle qu'il l'a dite"),
                             (sujet, "--sujet : de quoi elle parle, en quelques mots (pour la retrouver)"))
              if not isinstance(v, str) or not v.strip()]
    if manque:                                   # C-071 E : tout ce qui manque, en un seul refus
        raise Refus(" · ".join(manque))
    try:
        d = date.fromisoformat(le) if le else aujourd
    except ValueError:
        raise Refus("--le : le jour où elle a été dite, AAAA-MM-JJ") from None
    if d > aujourd:
        raise Refus("--le : une phrase se note le jour où elle a été dite, jamais plus tard qu'aujourd'hui")
    c = next((x for x in objectif_sprint.sprints(js) if x["debut"] <= d.isoformat() <= x["fin"]), None)
    return {"quoi": "phrase", "n": len(phrases(js)) + 1, "texte": texte.strip(), "sujet": " ".join(sujet.split()),
            "sprint": str(c["n"]) if c else "", "le": d.isoformat()}


def trier(js: list[dict], n, sort: str, ou: str | None) -> dict:
    try:
        k = int(n)
    except (TypeError, ValueError):
        k = 0
    p = next((x for x in phrases(js) if x["n"] == k), None)
    if p is None:
        raise Refus(f"--phrase : le numéro d'une phrase du carnet (1 à {len(phrases(js))})")
    if p["tri"]:
        raise Refus(f"la phrase {k} est déjà {p['tri']['sort']} : le tri est figé")
    if sort == "garder" and not (ou or "").strip():
        raise Refus("--ou : où elle entre durablement (le produit, une case d'un canevas, un document) — l'écrire là-bas "
                    "est un autre geste, sur son oui")
    return {"quoi": "phrase_triee", "n": k, "sort": SORTS[sort], "ou": " ".join((ou or "").split())}


def clore(js: list[dict], issue: str, appris: str, final_prouve: bool) -> dict:
    import objectif_sprint
    if clos(js):
        raise Refus("cet OKR est déjà clos : son bilan est figé")
    if issue not in ISSUES:
        raise Refus(f"--verdict : {' · '.join(ISSUES)} (un OKR manqué ou abandonné se clôt aussi, avec ce qu'on a appris)")
    if objectif_sprint.en_cours(js):
        raise Refus("un sprint est encore ouvert : sa revue d'abord (`objectif sprint <slug> clore …`)")
    if reste := a_trier(js):
        raise Refus(f"le carnet a {len(reste)} phrase(s) à trier d'abord (garder ou laisser) : "
                    + " ; ".join(f"{x['n']}. « {x['texte'][:60]} »" for x in reste))
    if issue == "atteint" and not final_prouve:
        raise Refus("« atteint » se prouve : le jalon final d'abord (`objectif prouver <slug> J-final`) ; sinon manqué")
    if not isinstance(appris, str) or len(appris.split()) < 3:
        raise Refus("--appris : ce que cet OKR t'a appris, avec tes mots, en une phrase — le seul champ obligatoire du bilan")
    return {"quoi": "okr_clos", "issue": issue, "appris": " ".join(appris.split())}


def ligne(js: list[dict]) -> str:
    """Le carnet en une ligne, pour l'écran du point : rien s'il est vide."""
    p = phrases(js)
    if not p:
        return ""
    n = len(a_trier(js))
    return f"📓 carnet : {len(p)} phrase(s)" + (f", {n} à trier (garder ou laisser)" if n else ", toutes triées")


def section(js: list[dict]) -> str:
    """La section de la page de l'OKR : « sous le nez ». Rien à cliquer."""
    p = phrases(js)
    b = clos(js)
    fin = (f'<p class="condition">OKR clos : {h(ISSUES[b["issue"]])} — appris : {h(b["appris"])}</p>' if b else "")
    if not p:
        return fin + ('<p class="doux">Aucune phrase pour l\'instant. Une idée forte que tu dis pendant un sprint s\'écrit '
                      'ici, mot pour mot ; à la revue, on décide ce qu\'on garde.</p>')
    li = "".join(f'<li class="{"passe" if x["tri"] else "cours"}"><span class="quand">{h(x["le"])}'
                 + (f' · sprint {h(x["sprint"])}' if x["sprint"] else "") + f' · {h(x["sujet"])}</span>'
                 f'<b>« {h(x["texte"])} »</b><span class="verdict">'
                 + (h(x["tri"]["sort"] + (f' → {x["tri"]["ou"]}' if x["tri"]["ou"] else "")) if x["tri"] else "à trier")
                 + "</span></li>" for x in p)
    return fin + f'<ol class="frise">{li}</ol>'


def geste(racine, a, aujourd: date) -> int:
    import objectif as o
    d = o.dossier(racine, a.slug)
    if a.action == "clore":
        import objectif_page
        plan = objectif_page.lu(racine, a.slug)["plan"]          # la version validée fait foi, jamais le brouillon
        fin = next(j["id"] for j in plan["jalons"] if j.get("final"))
        act = next((x for x in o._etat(racine)["actions"] if x["id"] == o.aid(a.slug, fin)), None)
        prouve = bool(act and act["status"] == "terminee")

        def controle(js):
            e = clore(js, a.verdict, a.appris, prouve)
            return e, e
    elif a.cible == "noter":
        def controle(js):
            e = noter(js, a.texte, a.sujet, a.le, aujourd)
            return e, e
    elif a.cible in SORTS:
        def controle(js):
            e = trier(js, a.phrase, a.cible, a.ou)
            return e, e
    else:
        raise Refus("carnet noter|garder|laisser")
    e = o._journal_seul(racine, d, aujourd, controle)
    if e["quoi"] == "phrase":
        print(f"🔥 phrase {e['n']} au carnet de l'OKR" + (f" (sprint {e['sprint']})" if e["sprint"] else "")
              + " — tes mots, tels quels ; à la revue, on décide si elle entre durablement quelque part")
    elif e["quoi"] == "phrase_triee":
        print(f"✅ phrase {e['n']} {e['sort']}" + (f" → {e['ou']} : l'y écrire est un autre geste, sur son oui" if e["ou"] else
                                                     " : elle reste archivée avec cet OKR"))
    else:
        print(f"✅ OKR clos : {ISSUES[e['issue']]} — bilan figé\n→ propose le suivant (nouvel OKR ou cap changé), jamais "
              "écrit dans le même geste")
    return 0
