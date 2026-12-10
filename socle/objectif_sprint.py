"""Les sprints d'un objectif (C-031, T7c, 08/12/2026).

L'utilisateur fondateur : « des sprints de 2 semaines […] ceux qui sont déjà passés, celui qui est en cours […] les
futurs » ; constat du prototype : des jalons datés, aucune revue « mesurer → garder · affiner · changer de cap ».
Calqué sur NeoClast App : une itération dure de 1 à 12 semaines, s'ouvre avec son but, et ne se ferme que par un
bilan dont le seul champ obligatoire est « ce qu'on a appris », avec un verdict ; le bilan est une entrée du journal
(ajout seul), jamais réécrite ensuite. Un verdict « changer de cap » PROPOSE une trajectoire et le changement du
canevas, sur le oui de l'utilisateur : rien ne s'écrit dans le même geste.

  solo objectif sprint <slug> ouvrir --but "…" [--focus "a ; b"] [--semaines N, la durée du précédent sinon 2] [--le AAAA-MM-JJ]
  solo objectif sprint <slug> clore --appris "…" --verdict garder|affiner|changer_de_cap
"""
from __future__ import annotations

from datetime import date, timedelta
from html import escape as h

import objectif_carnet as carnet
from objectif_plan import PROPOSEE, Refus

VERDICTS = {"garder": "on garde le cap", "affiner": "on affine le plan", "changer_de_cap": "on change de cap"}
SEMAINES = range(1, 13)
A_VENIR, A_VENIR_MAX = 2, 26          # les sprints à créer sur la frise : jusqu'à l'échéance de l'OKR (09/12), sinon 2
FORME = {"sprint_ouvert": {"n": "version", "debut": "date", "fin": "date", "but": "texte"},
         "sprint_clos": {"n": "version", "appris": "texte", "verdict": tuple(VERDICTS)},
         "sprint_focus": {"n": "version", "focus": "ids"}} | carnet.FORME       # 09/12 : 2 à 4 points de focus
LIBRES = {"sprint_ouvert": ("but",), "sprint_clos": ("appris",), "sprint_focus": ("focus",)} | carnet.LIBRES
FOCUS_MAX = 4


def sprints(js: list[dict]) -> list[dict]:
    """Les sprints ouverts, dans l'ordre, chacun avec son bilan s'il est clos."""
    clos = {x["n"]: x for x in js if x["quoi"] == "sprint_clos"}
    focus = {x["n"]: x["focus"] for x in js if x["quoi"] == "sprint_focus"}
    return [x | {"bilan": clos.get(x["n"]), "focus": focus.get(x["n"], [])} for x in js if x["quoi"] == "sprint_ouvert"]


def points(focus) -> list[str]:
    """`--focus "a ; b ; c"` : 1 à 4 points de focus, ce que le sprint regarde (le prototype les gardait ; perdus sinon)."""
    if focus is None:
        return []
    l = [" ".join(x.split()) for x in str(focus).split(";") if x.strip()]
    if not 1 <= len(l) <= FOCUS_MAX:
        raise Refus(f"--focus : 1 à {FOCUS_MAX} points, séparés par « ; »")
    return l


def en_cours(js: list[dict]) -> dict | None:
    s = sprints(js)
    return s[-1] if s and not s[-1]["bilan"] else None


def duree(x: dict) -> int:
    """La durée d'un sprint, en semaines : celle du suivant si l'utilisateur n'en redit pas une autre (09/12 :
    « des sprints de 2 semaines », choisi une fois ; la redemander à chaque sprint était une question de trop)."""
    return ((date.fromisoformat(x["fin"]) - date.fromisoformat(x["debut"])).days + 1) // 7


def ouvrir(js: list[dict], but: str, semaines, debut: str | None, aujourd: date) -> dict:
    if not any(x["quoi"] == "validation_terminee" for x in js):
        raise Refus("un sprint s'ouvre sur un plan validé (`objectif valider`)")
    if carnet.clos(js):
        raise Refus("cet OKR est clos (son bilan est figé) : un nouveau sprint appartient à l'OKR suivant")
    if (c := en_cours(js)) is not None:
        raise Refus(f"le sprint {c['n']} est encore ouvert : sa revue d'abord (`objectif sprint <slug> clore --appris …`)")
    if not isinstance(but, str) or not but.strip():
        raise Refus("--but : ce que ce sprint doit faire avancer, en une phrase")
    s = sprints(js)
    try:
        n_sem = int(semaines if semaines is not None else duree(s[-1]) if s else 2)   # choisie une fois, reprise ensuite
    except (TypeError, ValueError):
        n_sem = 0
    if n_sem not in SEMAINES:
        raise Refus("--semaines : de 1 à 12 (comme une itération de NeoClast App)")
    plancher = date.fromisoformat(s[-1]["fin"]) + timedelta(days=1) if s else None
    try:
        d = date.fromisoformat(debut) if debut else max(plancher or aujourd, aujourd)   # après une pause : aujourd'hui
    except ValueError:
        raise Refus("--le : la date du premier jour, AAAA-MM-JJ")
    if plancher and d < plancher:
        raise Refus(f"--le : {d} chevauche le sprint {s[-1]['n']} (fini le {s[-1]['fin']}) — au plus tôt le {plancher}")
    return {"quoi": "sprint_ouvert", "n": len(s) + 1, "debut": d.isoformat(),
            "fin": (d + timedelta(days=7 * n_sem - 1)).isoformat(), "but": " ".join(but.split())}


def clore(js: list[dict], appris: str, verdict: str) -> dict:
    c = en_cours(js)
    if c is None:
        raise Refus("aucun sprint ouvert : `objectif sprint <slug> ouvrir --but …`")
    if not isinstance(appris, str) or len(appris.split()) < 3:
        raise Refus("--appris : ce qu'on a appris pendant ce sprint, avec tes mots, en une phrase — c'est le seul champ "
                    "obligatoire de la revue, il ne se passe pas")
    if verdict not in VERDICTS:
        raise Refus(f"--verdict : {' · '.join(VERDICTS)}")
    return {"quoi": "sprint_clos", "n": c["n"], "appris": " ".join(appris.split()), "verdict": verdict}


def suite(verdict: str) -> str:
    """Ce que la revue appelle, jamais fait dans le même geste."""
    return {"garder": "on continue : le sprint suivant s'ouvre avec son but (`sprint … ouvrir`)",
            "affiner": "propose ce qui s'ajuste ; un jalon qui change passe par une trajectoire, sur son oui",
            "changer_de_cap": "propose la trajectoire (`objectif trajectoire`) ET le changement de son canevas, avant → "
                              "après ; rien ne s'écrit sans son oui"}[verdict]


def ligne(js: list[dict], aujourd: date) -> str:
    """Le sprint en une ligne, pour le point et le matin : en cours, ou sa revue due ; puis le carnet (C-033)."""
    if b := carnet.clos(js):
        return f"🏁 OKR clos : {carnet.ISSUES[b['issue']]}"
    return " · ".join(x for x in (_ligne(js, aujourd), carnet.ligne(js)) if x)


def _ligne(js: list[dict], aujourd: date) -> str:
    c = en_cours(js)
    if c is None:
        return ""
    if aujourd.isoformat() > c["fin"]:
        return f"🏁 sprint {c['n']} fini le {c['fin']} : sa revue est due (ce qu'on a appris, puis garder · affiner · changer de cap)"
    jour = (aujourd - date.fromisoformat(c["debut"])).days + 1
    total = (date.fromisoformat(c["fin"]) - date.fromisoformat(c["debut"])).days + 1
    return f"🏃 sprint {c['n']} — {c['but']} · jour {max(jour, 0)} sur {total} (revue le {c['fin']})"


def _jalons_dans(plan: dict, debut: str, fin: str) -> list[str]:
    return [j["titre"] for j in plan["jalons"] if j.get("echeance", PROPOSEE) != PROPOSEE and debut <= j["echeance"] <= fin]


def echeance(plan: dict) -> date | None:
    """La date la plus lointaine que l'OKR se donne (ses résultats clés, ses jalons) : la frise va jusque-là."""
    ds = [r.get("echeance") for r in (plan.get("critere") or {}).get("resultats", [])] + [j.get("echeance") for j in plan["jalons"]]
    ds = [x for x in ds if isinstance(x, str) and x != PROPOSEE]
    try:
        return max(date.fromisoformat(x) for x in ds) if ds else None
    except ValueError:
        return None


def frise(js: list[dict], plan: dict, aujourd: date) -> str:
    """Passés · en cours · à venir (les deux suivants, à créer), chacun avec les jalons qui y tombent ; puis la phrase
    à dire pour ouvrir le suivant. Rien à cliquer : la page n'écrit pas."""
    s = sprints(js)
    if not s:
        return ('<p class="doux">Aucun sprint pour l\'instant. Pour ouvrir le premier, dis à ton assistant : '
                '<span class="phrase-sprint">« ouvre un sprint de 2 semaines pour … »</span></p>')
    items = []
    for x in s:
        b, cours = x["bilan"], x is s[-1] and not x["bilan"]
        cl = "passe" if b else "cours"
        corps = [f'<span class="quand">Sprint {x["n"]} · du {x["debut"]} au {x["fin"]}</span>', f"<b>{h(x['but'])}</b>"]
        corps += [f"<small>◦ {h(f)}</small>" for f in x["focus"]]
        if b:
            corps += [f'<span class="verdict">{h(VERDICTS[b["verdict"]])}</span>', f"<small>Appris : {h(b['appris'])}</small>"]
        elif cours:
            corps.append(f'<span class="verdict">{"revue due" if aujourd.isoformat() > x["fin"] else "en cours"}</span>')
        corps += [f"<small>Jalon : {h(t)}</small>" for t in _jalons_dans(plan, x["debut"], x["fin"])]
        items.append(f'<li class="{cl}">' + "".join(corps) + "</li>")
    der = s[-1]
    duree = (date.fromisoformat(der["fin"]) - date.fromisoformat(der["debut"])).days + 1
    debut = date.fromisoformat(der["fin"]) + timedelta(days=1)
    fin = echeance(plan)
    n = A_VENIR if fin is None else max(1, min(A_VENIR_MAX, -(-((fin - debut).days + 1) // duree))) if fin >= debut else 0
    for k in range(n):
        d0, d1 = debut + timedelta(days=k * duree), debut + timedelta(days=(k + 1) * duree - 1)
        corps = [f'<span class="quand">Sprint {der["n"] + k + 1} · du {d0} au {d1}</span>', "<b>à créer</b>"]
        corps += [f"<small>Jalon : {h(t)}</small>" for t in _jalons_dans(plan, d0.isoformat(), d1.isoformat())]
        if fin is not None and d0 <= fin <= d1:
            corps.append(f"<small>⚑ l'échéance de l'OKR tombe dans ce sprint ({fin})</small>")
        corps.append(f'<details><summary>Le créer</summary><span class="phrase-sprint">« ouvre le sprint {der["n"] + k + 1} '
                     f'pour … »</span> — à dire à ton assistant</details>')
        items.append('<li class="avenir">' + "".join(corps) + "</li>")
    phrase = ("« fais la revue du sprint : voilà ce que j'ai appris… »" if en_cours(js)
              else f"« ouvre le sprint {der['n'] + 1} pour … »")
    return (f'<ol class="frise">{"".join(items)}</ol>'
            f'<p class="doux">Pour la suite, dis à ton assistant : <span class="phrase-sprint">{phrase}</span></p>')


def geste(racine, a, aujourd: date) -> int:
    import objectif as o
    if a.action in ("carnet", "clore"):                          # le carnet et le bilan de fin, frère du paquet
        return carnet.geste(racine, a, aujourd)
    if a.cible not in ("ouvrir", "clore"):
        raise Refus("sprint ouvrir|clore")
    d = o.dossier(racine, a.slug)

    def faire(js, _etat_):
        e = ouvrir(js, a.but, a.semaines, a.le, aujourd) if a.cible == "ouvrir" else clore(js, a.appris, a.verdict)
        f = points(a.focus) if a.cible == "ouvrir" else []
        return e, [e] + ([{"quoi": "sprint_focus", "n": e["n"], "focus": f}] if f else []), []
    e = o._geste(racine, d, aujourd, faire, suivi=False)
    if e["quoi"] == "sprint_ouvert":
        print(f"✅ sprint {e['n']} ouvert, du {e['debut']} au {e['fin']} : {e['but']}"
              + (f" · focus : {' ; '.join(points(a.focus))}" if a.focus else "") + f"\n→ sa page : `objectif page {a.slug}`")
    else:
        print(f"✅ revue du sprint {e['n']} écrite, figée : {VERDICTS[e['verdict']]}\n→ {suite(e['verdict'])}")
        if reste := carnet.a_trier(o.journal(d), e["n"]):
            print(f"📓 le carnet de ce sprint : {len(reste)} phrase(s) à trier, une par une — garder (où elle entre, sur "
                  f"son oui) ou laisser (archivée avec l'OKR) : `objectif carnet {a.slug} garder|laisser --phrase N`\n"
                  + "\n".join(f"  {x['n']}. « {x['texte']} » ({x['sujet']})" for x in reste))
    return 0
