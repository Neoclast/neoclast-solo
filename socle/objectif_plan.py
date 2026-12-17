"""Le plan d'un objectif : sa forme, son empreinte, l'écart entre deux versions, la suspension et le point (calculs purs).

Rien ici n'écrit : `objectif.py` lit le plan, le journal et le suivi, puis appelle ces fonctions. Un jalon a un id
stable (`J-<nom>`), jamais sa position ; l'ordre de la liste n'est que l'ordre d'affichage.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import date

import yaml

PLAN = "objectif.yml"
JOURNAL = "journal.jsonl"
DOSSIER = "objectifs"
ID_JALON = re.compile(r"J-[a-z0-9]+(-[a-z0-9]+)*")
POSITIONNEL = re.compile(r"J-\d+")
SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
FORMES = ("chiffre", "terrain", "okr")
SENS = ("au_moins", "au_plus")
RACINE = ("slug", "projet", "objectif", "critere", "jalons", "ancre")
ID_RC = re.compile(r"(RC|KR)-[a-z0-9]+(-[a-z0-9]+)*")      # 09/12 : KR (key result), le mot anglais, aussi
# C-031 (08/12/2026) : l'OKR rattaché à UN élément du canevas, comme dans NeoClast App (proposition de valeur, activité
# clé, ressource clé ; le « positionnement » n'y a pas de case). Liste fermée : l'élargir ne coûte rien, la resserrer si.
ANCRES = ("apporte", "fais", "appui", "rapporte")          # 09/12 : « dans le revenu stream […] tu mettes mon premier OKR »
CASES_CANEVAS = (("apporte", "Ce que j'apporte"), ("pour_qui", "Pour qui"), ("par_ou", "Par où"), ("lien", "Le lien"),
                 ("fais", "Ce que je fais"), ("appui", "Ce sur quoi je m'appuie"), ("avec_qui", "Avec qui"),
                 ("coute", "Ce que ça me coûte"), ("rapporte", "Ce que ça rapporte"))   # comme canevas.CASES (épinglé)
CHAMPS_RC = ("id", "mesure", "depart", "valeur", "sens", "echeance", "source", "unite", "compte")   # 09/12 : unité, ce qui compte
CHAMPS_JALON = ("id", "titre", "qui", "preuve_attendue", "depend_de", "echeance", "final")
FOND = ("qui", "preuve_attendue", "depend_de", "final")   # Q1 = B (21/11) : ce qui remet un jalon en cause
PROPOSEE = "proposée"


class Refus(Exception):
    pass


def _texte(x, ou: str) -> str:
    """Du texte non vide, ou un refus — jamais une conversion de complaisance."""
    if not isinstance(x, str) or not x.strip():
        raise Refus(f"{ou} : du texte attendu")
    return x.strip()


def _nombre(x, ou: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise Refus(f"{ou} : un nombre fini attendu")
    return x


def _echeance(x, ou: str) -> str:
    if x is None or x == PROPOSEE:
        return PROPOSEE
    if isinstance(x, date):
        return x.isoformat()
    try:
        return date.fromisoformat(_texte(x, ou)).isoformat()
    except ValueError:
        raise Refus(f"{ou} : une date AAAA-MM-JJ ou « {PROPOSEE} »")


def _oui_non(x, ou: str) -> bool:
    if isinstance(x, bool):
        return x
    if x in ("oui", "non"):
        return x == "oui"
    raise Refus(f"{ou} : oui ou non")


def qui_valide(x, ou: str) -> str:
    q = _texte(x, ou)
    if q in ("assistant", "utilisateur") or re.fullmatch(r"tiers:[a-z0-9]+(-[a-z0-9]+)*", q):
        return q
    raise Refus(f"{ou} : assistant, utilisateur ou tiers:<projet>")


def resultat_cle(r, n: int) -> dict:
    """Un résultat clé (C-031) : ce qu'on compte, d'où l'on part, ce qu'on vise, dans quel sens, pour quand, et comment
    on le voit. Jamais de valeur courante : les relevés vivent au journal (`objectif mesure --rc`), comme dans
    NeoClast App."""
    if not isinstance(r, dict):
        raise Refus(f"critere.resultats[{n}] : un bloc attendu")
    if extra := sorted(map(str, set(r) - set(CHAMPS_RC))):
        raise Refus(f"critere.resultats[{n}] : champ inconnu {extra} (jamais de valeur courante : un relevé passe par "
                    "`objectif mesure --rc`)")
    rid = _texte(r.get("id"), f"critere.resultats[{n}].id")
    if not ID_RC.fullmatch(rid):
        raise Refus(f"{rid} : id de résultat clé RC-<nom> ou KR-<nom> (minuscules, chiffres, tirets) — il ne changera plus")
    out = {"id": rid, "mesure": _texte(r.get("mesure"), f"{rid}.mesure"),
           "depart": _nombre(r.get("depart"), f"{rid}.depart (le chiffre de départ : demandé, jamais deviné)"),
           "valeur": _nombre(r.get("valeur"), f"{rid}.valeur (la cible)"),
           "sens": r.get("sens", "au_moins"), "echeance": _echeance(r.get("echeance"), f"{rid}.echeance"),
           "source": _texte(r.get("source"), f"{rid}.source (comment on le voit)")}
    if out["sens"] not in SENS:
        raise Refus(f"{rid}.sens : au_moins ou au_plus")
    for k, quoi in (("unite", "l'unité, en un ou deux mots (« inscrits », « jours sur 7 »)"),
                    ("compte", "ce qui compte, et ce qui ne compte pas (09/12 : « un post, un article, une lettre ; pas "
                               "un simple relais »)")):
        if k in r:                                           # facultatifs : un plan qui ne les a pas garde son empreinte
            out[k] = _texte(r[k], f"{rid}.{k} ({quoi})")
    return out


def critere(c) -> dict:
    """Soit chiffré (mesure, valeur visée, sens, échéance, source), soit une observation de terrain convenue
    (qui · fait quoi · seul ou aidé · où on l'observe), soit un OKR (C-031 : plusieurs résultats clés chiffrés, et la
    condition dont il dépend, s'il y en a une). Rien d'autre."""
    if not isinstance(c, dict):
        raise Refus("critere : un bloc attendu (forme: chiffre, terrain ou okr)")
    forme = c.get("forme")
    if forme not in FORMES:
        raise Refus("critere.forme : chiffre, terrain ou okr")
    if forme == "okr":
        if extra := sorted(map(str, set(c) - {"forme", "resultats", "condition"})):
            raise Refus(f"critere (okr) : champ inconnu {extra} (attendus : resultats, condition)")
        rs = c.get("resultats")
        if not isinstance(rs, list) or not rs:
            raise Refus("critere.resultats : au moins un résultat clé")
        out = {"forme": forme, "resultats": [resultat_cle(r, n) for n, r in enumerate(rs, 1)]}
        ids = [r["id"] for r in out["resultats"]]
        if len(set(ids)) != len(ids):
            raise Refus(f"critere.resultats : id en double {sorted({i for i in ids if ids.count(i) > 1})}")
        if c.get("condition") is not None:
            out["condition"] = _texte(c["condition"], "critere.condition (ce dont l'OKR dépend, en une phrase)")
        return out
    if forme == "chiffre":
        out = {"forme": forme, "mesure": _texte(c.get("mesure"), "critere.mesure"),
               "valeur": _nombre(c.get("valeur"), "critere.valeur"),
               "sens": c.get("sens", "au_moins"), "echeance": _echeance(c.get("echeance"), "critere.echeance"),
               "source": _texte(c.get("source"), "critere.source")}
        if out["sens"] not in SENS:
            raise Refus("critere.sens : au_moins ou au_plus")
        if "depart" in c:
            out["depart"] = _nombre(c["depart"], "critere.depart")
        return out
    return {"forme": forme, "qui": _texte(c.get("qui"), "critere.qui"),
            "fait_quoi": _texte(c.get("fait_quoi"), "critere.fait_quoi"),
            "seul": _oui_non(c.get("seul"), "critere.seul"),
            "ou_on_observe": _texte(c.get("ou_on_observe"), "critere.ou_on_observe"),
            "preuve_acceptee": _texte(c.get("preuve_acceptee", "observation datée qui dit qui a réalisé le test"),
                                      "critere.preuve_acceptee")}


def _jalon(j, n: int) -> dict:
    if not isinstance(j, dict):
        raise Refus(f"jalons[{n}] : un bloc attendu")
    if extra := sorted(set(j) - set(CHAMPS_JALON)):
        raise Refus(f"jalons[{n}] : champ inconnu {extra}")
    jid = _texte(j.get("id"), f"jalons[{n}].id")
    if POSITIONNEL.fullmatch(jid):
        raise Refus(f"{jid} : un id nomme le jalon (J-referentiel), jamais sa place — il ne changera plus")
    if not ID_JALON.fullmatch(jid):
        raise Refus(f"{jid} : id de jalon J-<nom> (minuscules, chiffres, tirets)")
    deps = j.get("depend_de", [])
    if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps):
        raise Refus(f"{jid}.depend_de : une liste d'ids")
    return {"id": jid, "titre": _texte(j.get("titre"), f"{jid}.titre"), "qui": qui_valide(j.get("qui"), f"{jid}.qui"),
            "preuve_attendue": _texte(j.get("preuve_attendue"), f"{jid}.preuve_attendue"),
            "depend_de": list(deps), "echeance": _echeance(j.get("echeance"), f"{jid}.echeance"),
            "final": _oui_non(j.get("final", False), f"{jid}.final")}


def controler(brut, slug: str, projets: set[str]) -> dict:
    """La forme d'un plan, normalisée. Refus explicite à la première faute."""
    if not isinstance(brut, dict):
        raise Refus(f"{PLAN} : un bloc attendu à la racine")
    if extra := sorted(map(str, set(brut) - set(RACINE))):              # D10 : rien ne s'ajoute en silence
        raise Refus(f"{PLAN} : clé inconnue {extra} (attendues : {', '.join(RACINE)})")
    if brut.get("slug") != slug:
        raise Refus(f"{PLAN}.slug : « {slug} » attendu (le nom du dossier)")
    projet = _texte(brut.get("projet"), f"{PLAN}.projet")
    if projet not in projets:
        raise Refus(f"{PLAN}.projet : « {projet} » n'est pas un projet du suivi (suivi/etat.json)")
    jalons = brut.get("jalons")
    if not isinstance(jalons, list) or not jalons:
        raise Refus(f"{PLAN}.jalons : au moins un jalon")
    js = [_jalon(j, n) for n, j in enumerate(jalons, 1)]
    ids = [j["id"] for j in js]
    if len(set(ids)) != len(ids):
        raise Refus(f"{PLAN}.jalons : id en double {sorted({i for i in ids if ids.count(i) > 1})}")
    for j in js:
        if inconnus := [d for d in j["depend_de"] if d not in ids]:
            raise Refus(f"{j['id']}.depend_de : jalon inconnu {inconnus}")
    finals = [j["id"] for j in js if j["final"]]
    if len(finals) != 1 or js[-1]["id"] != finals[0]:
        raise Refus(f"{PLAN}.jalons : un seul jalon final (final: true), en dernier — c'est la vérification du critère")
    _sans_cycle({j["id"]: j["depend_de"] for j in js})
    out = {"slug": slug, "projet": projet, "objectif": _texte(brut.get("objectif"), f"{PLAN}.objectif"),
           "critere": critere(brut.get("critere")), "jalons": js}
    if brut.get("ancre") is not None or out["critere"]["forme"] == "okr":
        out["ancre"] = ancre(brut.get("ancre"))
    return out


def ancre(a) -> dict:
    """L'élément du canevas auquel l'objectif est rattaché : un OKR l'est toujours (« les deux sont toujours liés »)."""
    if not isinstance(a, dict) or set(a) - {"canevas", "case", "aussi"}:
        raise Refus(f"{PLAN}.ancre : {{canevas: <nom court du canevas>, case: {' | '.join(ANCRES)}}} — un OKR est rattaché "
                    "à un seul élément de son canevas")
    cid = _texte(a.get("canevas"), f"{PLAN}.ancre.canevas")
    if not SLUG.fullmatch(cid):
        raise Refus(f"{PLAN}.ancre.canevas : le nom court du canevas (minuscules, chiffres, tirets)")
    if a.get("case") not in ANCRES:
        raise Refus(f"{PLAN}.ancre.case : {' · '.join(ANCRES)} (ce que j'apporte · ce que je fais · ce sur quoi je "
                    "m'appuie · ce que ça rapporte)")
    aussi = a.get("aussi") or []                       # v0.1.7 (C-065 point 2) : d'autres cases du même canevas qu'il sert
    toutes = [c for c, *_ in CASES_CANEVAS]
    if not isinstance(aussi, list) or len(set(aussi)) != len(aussi) \
            or any(x not in toutes or x == a["case"] for x in aussi):
        raise Refus(f"{PLAN}.ancre.aussi : d'autres cases du même canevas, sans la sienne ni doublon ({' · '.join(toutes)})")
    return {"canevas": cid, "case": a["case"], **({"aussi": list(aussi)} if aussi else {})}


def lieu(a: dict | None) -> tuple | None:
    """L'ancre qui compte pour le critère : son canevas et sa case (`aussi` dit où il sert, il ne rouvre rien)."""
    return (a["canevas"], a["case"]) if a else None


def _sans_cycle(deps: dict[str, list[str]]) -> None:
    etat: dict[str, int] = {}

    def visite(k):
        if etat.get(k) == 1:
            raise Refus(f"cycle de dépendances autour de {k}")
        if etat.get(k) == 2:
            return
        etat[k] = 1
        for d in deps[k]:
            visite(d)
        etat[k] = 2
    for k in deps:
        visite(k)


def lire_yaml(texte: str):
    try:
        return yaml.safe_load(texte)
    except yaml.YAMLError as e:
        raise Refus(f"{PLAN} illisible : {e}".splitlines()[0])


def empreinte(x) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def ordre_topologique(js: list[dict]) -> list[dict]:
    """Les jalons dans un ordre où chacun vient après ses dépendances (l'ordre du plan départage)."""
    faits, out = set(), []
    reste = list(js)
    while reste:
        prets = [j for j in reste if set(j["depend_de"]) <= faits]
        for j in prets:
            out.append(j)
            faits.add(j["id"])
        reste = [j for j in reste if j["id"] not in faits]
    return out


def _restent_en_place(ids: list[str], ordre: list[str]) -> set[str]:
    """La plus longue sous-suite de `ids` déjà dans l'`ordre` d'avant (longest increasing subsequence) : ces jalons
    n'ont pas bougé, les autres ont été déplacés autour d'eux. À longueur égale, garder le plus tôt placé avant."""
    rang = [ordre.index(k) for k in ids]
    queues: list[int] = []                                   # indice du plus petit rang qui finit une suite de long. n+1
    prec = [-1] * len(rang)
    for i, r in enumerate(rang):
        lo, hi = 0, len(queues)
        while lo < hi:
            m = (lo + hi) // 2
            if rang[queues[m]] < r:
                lo = m + 1
            else:
                hi = m
        prec[i] = queues[lo - 1] if lo else -1
        queues[lo:lo + 1] = [i]
    out, i = set(), queues[-1] if queues else -1
    while i != -1:
        out.add(ids[i])
        i = prec[i]
    return out


def ecart(avant: dict, apres: dict) -> dict:
    """Ce qu'une nouvelle version change : jalons ajoutés, retirés, modifiés (tout champ), dont ceux modifiés sur le
    fond (`FOND` : qui, preuve attendue, dépendances, rôle final — un titre ou une échéance n'en sont pas), déplacés (place dans la
    liste), et si le critère final change."""
    a = {j["id"]: j for j in avant["jalons"]}
    b = {j["id"]: j for j in apres["jalons"]}
    pos_a = [j["id"] for j in avant["jalons"] if j["id"] in b]
    pos_b = [j["id"] for j in apres["jalons"] if j["id"] in a]
    en_place = _restent_en_place(pos_b, pos_a)              # D9 : un jalon déplacé n'en déplace pas d'autres
    return {"ajoutes": [k for k in b if k not in a], "retires": [k for k in a if k not in b],
            "modifies": [k for k in b if k in a and {c: a[k][c] for c in CHAMPS_JALON if c != "id"}
                         != {c: b[k][c] for c in CHAMPS_JALON if c != "id"}],
            "modifies_fond": [k for k in b if k in a and any(a[k][c] != b[k][c] for c in FOND)],
            "deplaces": [k for k in pos_b if k not in en_place],
            "critere_change": (avant["critere"] != apres["critere"] or avant["objectif"] != apres["objectif"]
                               or lieu(avant.get("ancre")) != lieu(apres.get("ancre")))}


def touches(e: dict, finals=()) -> set[str]:
    """Les jalons existants qu'une trajectoire remet en cause : retirés ou modifiés sur le fond (ni un changement de
    place, ni un titre, ni une échéance — Q1 = B). Un critère qui change remet en cause le jalon final : sa preuve a été
    jugée contre l'ancien."""
    return set(e["retires"]) | set(e["modifies_fond"]) | (set(finals) if e["critere_change"] else set())


def dependants(racines: set[str], deps: dict[str, set[str]]) -> set[str]:
    """Les racines et tout ce qui en dépend, de proche en proche."""
    out = set(racines)
    while plus := {k for k, v in deps.items() if v & out} - out:
        out |= plus
    return out


def libelle_critere(c: dict) -> str:
    """Le critère en une ligne : la preuve finale le porte, `done` le compare au critère qui fait foi."""
    if c["forme"] == "terrain":
        return f"{c['qui']} · {c['fait_quoi']} · {'seul' if c['seul'] else 'aidé'} · {c['ou_on_observe']}"
    if c["forme"] == "okr":
        return " · ".join(f"{r['id']} {r['mesure']} {r['sens']} {r['valeur']}" for r in c["resultats"])
    return f"{c['mesure']} {c['sens']} {c['valeur']}"


def satisfait(r: dict, v: float) -> bool:
    return v >= r["valeur"] if r["sens"] == "au_moins" else v <= r["valeur"]


def date_passee(x, ou: str, aujourd: date, plancher: str | None = None) -> str:
    """Une date AAAA-MM-JJ déjà arrivée (une observation n'a pas lieu demain), et pas avant `plancher`."""
    try:
        le = date.fromisoformat(_texte(x, ou)).isoformat()
    except ValueError:
        raise Refus(f"{ou} : une date AAAA-MM-JJ")
    if le > aujourd.isoformat():
        raise Refus(f"{ou} : {le} n'est pas encore arrivé — une observation se date le jour où elle a eu lieu")
    if plancher and le < plancher:
        raise Refus(f"{ou} : {le} précède l'ouverture de l'objectif ({plancher})")
    return le


def preuve_finale(c: dict, *, observation: str | None, par: str | None, le: str | None,
                  valeur=None, source: str | None, aujourd: date, plancher: str | None = None,
                  releves: list[dict] | None = None) -> dict:
    """Les champs d'une preuve qui satisfait le critère convenu — contrôlés sur des champs, jamais sur de la prose.
    Un OKR se prouve par ses relevés : le dernier de chaque résultat clé, depuis l'ouverture, atteint sa cible."""
    if c["forme"] == "okr":
        derniers = {}
        for x in releves or []:
            if not plancher or x["le"] >= plancher:
                derniers[x.get("rc")] = x                    # l'ordre du journal : le dernier noté fait foi
        manque = [f"{r['id']} ({r['mesure']}) : aucun relevé (`objectif mesure --rc {r['id']}`)" for r in c["resultats"]
                  if r["id"] not in derniers]
        court = [f"{r['id']} : {derniers[r['id']]['valeur']:g} {'<' if r['sens'] == 'au_moins' else '>'} {r['valeur']:g}"
                 for r in c["resultats"] if r["id"] in derniers and not satisfait(r, derniers[r["id"]]["valeur"])]
        if manque or court:
            raise Refus("le critère n'est pas atteint, le jalon final reste ouvert : " + " ; ".join(manque + court))
        rs = [{"rc": r["id"], "valeur": derniers[r["id"]]["valeur"], "le": derniers[r["id"]]["le"]} for r in c["resultats"]]
        le_ = max(x["le"] for x in rs)
        out = {"forme": "okr", "resultats": rs, "le": le_, "par": _texte(par or "assistant", "--par"),
               "source": " · ".join(dict.fromkeys(derniers[r["id"]]["source"] for r in c["resultats"])),
               "critere": libelle_critere(c)}
        tard = [f"{r['id']} après son échéance ({r['echeance']})" for r in c["resultats"]
                if r["echeance"] != PROPOSEE and derniers[r["id"]]["le"] > r["echeance"]]
        if tard:
            out["reserve"] = "relevé " + " ; ".join(tard)
        return out
    le = date_passee(le, "--le (date de l'observation)", aujourd, plancher)
    if c["forme"] == "terrain":
        obs, qui = _texte(observation, "--observation"), _texte(par, "--par (qui a réalisé le test)")
        if len(obs.split()) < 3:                             # Y6 : conforme à la lettre ne suffit pas
            raise Refus("--observation : ce qu'on a vu, en une phrase (qui a fait quoi, seul ou aidé)")
        if sum(ch.isalpha() for ch in qui) < 2:
            raise Refus("--par : le rôle de la personne qui a réalisé le test (« un entraîneur du club »)")
        return {"forme": "terrain", "observation": obs, "par": qui, "le": le, "critere": libelle_critere(c)}
    v = _nombre(valeur, "--valeur")
    ok = v >= c["valeur"] if c["sens"] == "au_moins" else v <= c["valeur"]
    if not ok:
        raise Refus(f"{v} ne satisfait pas le critère ({c['mesure']} {'≥' if c['sens'] == 'au_moins' else '≤'} "
                    f"{c['valeur']}) : le jalon final reste ouvert")
    out = {"forme": "chiffre", "valeur": v, "source": _texte(source, "--source"), "le": le,
           "par": _texte(par or "assistant", "--par"), "critere": libelle_critere(c)}
    if c["echeance"] != PROPOSEE and le > c["echeance"]:      # Q2 = B (21/11) : accepté, le retard est dit
        out["reserve"] = f"relevé le {le}, après l'échéance du critère ({c['echeance']})"
    return out


def appartient(x: dict, slug: str) -> bool:
    """C-051 : une action est à cet objectif par sa source exacte (son plan) ET son préfixe, jamais par le seul préfixe
    de son id (`OBJ-a-b-J-x` commence par `OBJ-a-`). Sans source (ancienne entrée, archive) : le préfixe, comme avant."""
    src, a_lui = x.get("source"), str(x.get("id", "")).startswith(f"OBJ-{slug}-")
    if isinstance(src, str) and src.startswith(f"{DOSSIER}/") and src.endswith(f"/{PLAN}"):
        return a_lui and src == f"{DOSSIER}/{slug}/{PLAN}"
    return a_lui


def refuser_nouveau(slug: str, plan, racine, existants: list[str]) -> None:
    """Un plan déjà là, ou (C-051) un slug qui en prolonge un autre, ou qu'un autre prolonge : refusé, rien n'est écrit."""
    if plan.exists():
        raise Refus(f"{plan.parent.relative_to(racine)} existe déjà")
    voisin = next((x for x in existants if x != slug and (x.startswith(f"{slug}-") or slug.startswith(f"{x}-"))), None)
    if voisin:
        raise Refus(f"« {slug} » prolonge l'objectif « {voisin} » (ou l'inverse) : choisis un nom qui ne commence pas par "
                    "l'autre, sinon leurs jalons se confondent")
