"""La banque de questions d'une formation et ce qu'on en tire (20/11/2026) : `questions.yml` (écrite par la session,
validée ici), `reponses.jsonl` (ajout seul — sauf un effacement demandé, `oublier` : ouvertures de séance, réponses, notes, réponses gardées, clôtures), la
maîtrise par notion, le tirage d'un re-test (révision espacée — spaced repetition), la correction.

Une question ouverte n'est jamais notée par le code : la session la note contre ses points attendus (`noter`). Une
réponse « gardée » (elle ressemble à l'utilisateur) est copiée mot pour mot dans ses exemples ; aucune règle de style
n'en sort sans lui (l'agent greffier propose, il tranche)."""
from __future__ import annotations

import json
import random
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import frontmatter  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402
from formation_fiche import (DOSSIER, RESSOURCES, Refus, dossier_formation, hors_git, lire,  # noqa: E402
                             seance_sous_verrou, slug, verrou)

BANQUE = "questions.yml"
COURS = "cours.yml"
CAS_EXEMPLE = ("existe", "pourrait")
DEFINITION_MAX = 320                 # signes : une ou deux phrases, pas un paragraphe
GLOSSE_MAX = 200                     # signes : la définition d'un mot étoilé (« embeddings* »)
BLOCS_TEXTE = ("definition", "analogie", "mecanisme", "nuance")
NIVEAUX = ("compris", "pas_sur", "pas_compris")        # FS-5 : le ressenti, encadré par encadré
DEMANDES = ("autrement", "exemple")                    # « dis-le autrement » · « un autre exemple »
REPONSES = "reponses.jsonl"
TYPES = ("qcm", "ouverte")
MODES_TIRAGE = {"qcm": ("qcm",), "ouvertes": ("ouverte",), "mixte": TYPES}
MODES_REPONSE = ("ecrit", "oral")


ENTIERS = {"questions_par_seance": 1, "reussite": 0, "fenetre": 1, "maitrise": 0, "reponses_min": 1,
           "page_delai_min": 1, "chrono_entretien": 0}                      # clé → minimum


def loi(racine: Path) -> dict:
    """La loi du moteur, à laquelle `config/formation.yml` de l'instance ajoute ses réglages : une clé que le moteur
    ajoute plus tard ne manque jamais à une instance. Types vérifiés : un réglage faux est refusé, jamais un plantage."""
    defaut = yaml.safe_load((RESSOURCES / "config/formation.yml").read_text(encoding="utf-8")) or {}
    p = racine / "config/formation.yml"
    propre = {}
    if p.is_file():
        try:
            propre = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as e:
            raise Refus(f"config/formation.yml illisible : {e}")
        if not isinstance(propre, dict):
            raise Refus("config/formation.yml : un dictionnaire de réglages attendu")
    regles = defaut | propre
    for k, mini in ENTIERS.items():
        v = regles.get(k)
        if not isinstance(v, int) or isinstance(v, bool) or v < mini:
            raise Refus(f"config/formation.yml : `{k}` attend un entier ≥ {mini} (lu : {v!r})")
    for k in ("reussite", "maitrise"):
        if regles[k] > 100:
            raise Refus(f"config/formation.yml : `{k}` est un score sur 100 (lu : {regles[k]})")
    rj = regles.get("revision_jours")
    if not isinstance(rj, list) or not rj or not all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in rj):
        raise Refus(f"config/formation.yml : `revision_jours` attend une liste de jours ≥ 1 (lu : {rj!r})")
    return regles


def dossier(racine: Path, nom: str) -> Path:
    return dossier_formation(racine, nom)


# ─────────────────────────────── la banque ───────────────────────────────

def controle(questions) -> list[str]:
    """Ce qui rend une banque inutilisable. Vide = valide."""
    if not isinstance(questions, list) or not questions:
        return ["la banque est vide : une liste `questions:` d'au moins une question"]
    out, vus = [], set()
    for i, q in enumerate(questions, 1):
        if not isinstance(q, dict):
            out.append(f"question {i} : pas un dictionnaire")
            continue
        qid = str(q.get("id") or "").strip()
        nom = qid or f"n°{i}"
        if not qid:
            out.append(f"question {i} : `id` manquant")
        elif qid in vus:
            out.append(f"{qid} : `id` en double")
        vus.add(qid)
        if q.get("type") not in TYPES:
            out.append(f"{nom} : type {q.get('type')!r} ({' · '.join(TYPES)})")
        for k in ("notion", "enonce"):
            if not str(q.get(k) or "").strip():
                out.append(f"{nom} : `{k}` manquant")
        if q.get("type") == "qcm":
            choix = q.get("choix")
            if not isinstance(choix, list) or len(choix) < 2 or len({str(c) for c in choix}) != len(choix):
                out.append(f"{nom} : `choix` attend au moins deux réponses distinctes")
            elif not isinstance(q.get("bonne"), int) or isinstance(q.get("bonne"), bool) or not 1 <= q["bonne"] <= len(choix):
                out.append(f"{nom} : `bonne` attend le rang de la bonne réponse (1 à {len(choix)})")
            if not str(q.get("explication") or "").strip():
                out.append(f"{nom} : `explication` manquante (pourquoi c'est la bonne réponse)")
        if q.get("type") == "ouverte":
            att = q.get("attendu")
            if not isinstance(att, list) or not att or not all(str(a).strip() for a in att):
                out.append(f"{nom} : `attendu` attend la liste des points qu'une bonne réponse contient")
    return out


def banque(d: Path) -> list[dict]:
    p = d / BANQUE
    if not p.is_file():
        raise Refus(f"{d.name} n'a pas de banque de questions ({BANQUE}) : la session l'écrit, puis `formation questions {d.name}`")
    try:
        t = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise Refus(f"{BANQUE} illisible : {e}")
    questions = t.get("questions") if isinstance(t, dict) else None
    if e := controle(questions):
        raise Refus(f"{BANQUE} refusée : " + " · ".join(e[:6]) + (f" · … ({len(e)} défauts)" if len(e) > 6 else ""))
    return questions


def _texte(v) -> bool:
    """Du texte non vide — jamais une conversion : `projet: 42` ou `texte: [..]` sont refusés, pas « réparés » (une
    valeur convertie au contrôle mais brute à l'affichage cassait la page et le terminal)."""
    return isinstance(v, str) and bool(v.strip())


def _controle_exemples(nom: str, genre: str, exemples: list, ids: set) -> list[str]:
    out = []
    for j, e in enumerate(exemples, 1):
        if not isinstance(e, dict) or not _texte(e.get("texte")):
            out.append(f"cours « {nom} », {genre} {j} : `texte` manquant (du texte)")
            continue
        if not _texte(e.get("projet")):
            out.append(f"cours « {nom} », {genre} {j} : `projet` manquant — un exemple nomme le projet de "
                       "l'utilisateur (ou « ta vie ») : sans lui, ce n'est pas un exemple de chez lui")
        if e.get("cas") not in CAS_EXEMPLE:
            out.append(f"cours « {nom} », {genre} {j} : `cas` attend {' ou '.join(CAS_EXEMPLE)} "
                       "(c'est déjà là, ou ça pourrait y servir)")
        if e.get("fichier") is not None and not _texte(e["fichier"]):
            out.append(f"cours « {nom} », {genre} {j} : `fichier` attend un chemin (du texte)")
        if e.get("id") is not None:
            if not _texte(e["id"]):
                out.append(f"cours « {nom} », {genre} {j} : `id` attend un nom court (du texte)")
            elif str(e["id"]).strip() in ids:
                out.append(f"cours « {nom} » : exemple `{e['id']}` en double")
            ids.add(str(e["id"]).strip())
    return out


def blocs(c: dict) -> list[str]:
    """Les encadrés d'un cours, dans l'ordre de la page : chacun reçoit « compris · pas sûr · pas compris »."""
    out = ["definition"] + [f"exemple-{i}" for i in range(1, len(c.get("exemples") or []) + 1)]
    return out + [k for k in ("analogie", "mecanisme", "nuance") if c.get(k)]


def controle_cours(entrees, questions: list[dict]) -> list[str]:
    """Ce qui rend un cours inutilisable (FS-4, 21/11/2026). Vide = valide. Deux paroles de l’utilisateur le fondent :
    « uniquement des exemples qui touchent à des choses reeles dans mes projet […] ou qui pourraint etre mise en place
    dans mes projet ou dans ma vie » et « la definition en tant que tel […] comme on l'apprendrait à un débutant voir
    meme un enfant », puis « imediatement après […] un exemple existant dans mes projet ». D'où : une `definition`
    courte d'abord ; chaque exemple nomme son `projet` (ou « ta vie ») et dit son `cas` — `existe` (c'est déjà là)
    ou `pourrait` (ça pourrait y servir). Chaque notion de la banque a son cours dès qu'il est écrit."""
    if not isinstance(entrees, list):
        return ["`cours:` attend une liste, une entrée par notion"]
    out, vues, ids = [], set(), {}
    for i, c in enumerate(entrees, 1):
        if not isinstance(c, dict):
            out.append(f"cours {i} : pas un dictionnaire")
            continue
        notion = c.get("notion").strip() if _texte(c.get("notion")) else ""
        nom = notion or f"n°{i}"
        if not notion:
            out.append(f"cours {i} : `notion` manquante (du texte)")
        elif notion in vues:
            out.append(f"cours « {notion} » en double")
        vues.add(notion)
        definition = c.get("definition")
        if not isinstance(definition, str) or not definition.strip():
            out.append(f"cours « {nom} » : `definition` manquante (« {nom}, c'est… », dite à un débutant)")
        elif len(definition) > DEFINITION_MAX:
            out.append(f"cours « {nom} » : `definition` trop longue ({len(definition)} > {DEFINITION_MAX} signes) — "
                       "une ou deux phrases ; le détail va dans `mecanisme`")
        for k in ("mecanisme", "analogie", "nuance"):
            if c.get(k) is not None and not isinstance(c.get(k), str):
                out.append(f"cours « {nom} » : `{k}` attend du texte")
        exemples = c.get("exemples")
        if not isinstance(exemples, list) or not exemples:
            out.append(f"cours « {nom} » : `exemples` attend au moins un exemple tiré de tes projets ou de ta vie")
            continue
        ids[notion] = set()
        out += _controle_exemples(nom, "exemple", exemples, ids[notion])
        plus = c.get("exemples_en_plus")
        if plus is not None:
            if not isinstance(plus, list):
                out.append(f"cours « {nom} » : `exemples_en_plus` attend une liste d'exemples")
            else:
                out += _controle_exemples(nom, "exemple en plus", plus, set())
        en_plus = plus if isinstance(plus, list) else []
        autres = list(c["autrement"].values()) if isinstance(c.get("autrement"), dict) else []
        textes = " ".join([c[k] for k in BLOCS_TEXTE if isinstance(c.get(k), str)]
                          + [e["texte"] for e in exemples + en_plus if isinstance(e, dict) and isinstance(e.get("texte"), str)]
                          + [t for t in autres if isinstance(t, str)]).lower()
        glossaire = c.get("glossaire")
        if glossaire is not None:
            if not isinstance(glossaire, dict):
                out.append(f"cours « {nom} » : `glossaire` attend « mot: sa définition simple »")
            else:
                for mot, glose in glossaire.items():
                    if not _texte(mot):
                        out.append(f"cours « {nom} », glossaire : le mot {mot!r} attend du texte")
                        continue
                    if not isinstance(glose, str) or not glose.strip():
                        out.append(f"cours « {nom} », glossaire « {mot} » : définition manquante")
                    elif len(glose) > GLOSSE_MAX:
                        out.append(f"cours « {nom} », glossaire « {mot} » : définition trop longue (> {GLOSSE_MAX} signes)")
                    if str(mot).strip().lower() not in textes:
                        out.append(f"cours « {nom} », glossaire « {mot} » : le mot n'apparaît nulle part dans le cours")
        autrement = c.get("autrement")
        if autrement is not None:
            if not isinstance(autrement, dict):
                out.append(f"cours « {nom} » : `autrement` attend « encadré: sa reformulation »")
            else:
                permis = set(blocs(c))
                for bloc, texte in autrement.items():
                    if bloc not in permis:
                        out.append(f"cours « {nom} », autrement « {bloc} » : pas un encadré de ce cours "
                                   f"({' · '.join(sorted(permis))})")
                    elif not isinstance(texte, str) or not texte.strip():
                        out.append(f"cours « {nom} », autrement « {bloc} » : reformulation vide")
    for q in questions:
        if q["notion"] not in vues:
            out.append(f"la notion « {q['notion']} » ({q['id']}) n'a pas de cours")
        elif q.get("exemple") is not None and str(q["exemple"]).strip() not in ids.get(q["notion"], set()):
            out.append(f"{q['id']} : `exemple: {q['exemple']}` n'est pas un exemple du cours « {q['notion']} »")
    return out


def cours(d: Path, questions: list[dict]) -> dict | None:
    """Le cours d'une formation, par notion — `None` tant qu'il n'est pas écrit (fichier absent ou `cours: []` :
    la séance s'ouvre alors sur les questions, comme avant le 21/11). Dès qu'il est écrit, il couvre toute la banque."""
    p = d / COURS
    if not p.is_file():
        return None
    try:
        t = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise Refus(f"{COURS} illisible : {e}")
    if not isinstance(t, dict):
        raise Refus(f"{COURS} refusé : « cours: » puis une entrée par notion attendu (pas {type(t).__name__})")
    entrees = t.get("cours")
    if entrees in (None, []):
        return None
    if e := controle_cours(entrees, questions):
        raise Refus(f"{COURS} refusé : " + " · ".join(e[:6]) + (f" · … ({len(e)} défauts)" if len(e) > 6 else ""))
    garder = ("notion", "definition", "exemples", "analogie", "mecanisme", "nuance", "glossaire", "autrement",
              "exemples_en_plus")
    return {c["notion"].strip(): {k: c[k] for k in garder if c.get(k) is not None} for c in entrees}


def bilan_banque(questions: list[dict]) -> dict:
    notions = sorted({q["notion"] for q in questions})
    return {"questions": len(questions), "qcm": sum(q["type"] == "qcm" for q in questions),
            "ouvertes": sum(q["type"] == "ouverte" for q in questions), "notions": notions,
            "avec_source": sum(bool(q.get("source")) for q in questions)}


# ─────────────────────────────── le journal des réponses ───────────────────────────────

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FORME = {"ouverture": {"seance": str, "date": "date", "questions": list},
         "reponse": {"id": str, "seance": str, "date": "date", "question": str, "notion": str, "type": str},
         "note": {"reponse": str, "score": "score", "date": "date"},
         "garde": {"reponse": str, "exemple": str, "date": "date"},
         "cloture": {"seance": str, "date": "date", "score": "score"},
         "comprehension": {"seance": str, "date": "date", "notion": str, "bloc": str, "niveau": str},
         "demande": {"seance": str, "date": "date", "notion": str, "bloc": str, "quoi": str, "servie": bool}}


def _forme(x, n: int) -> dict:
    """Une ligne du journal a la forme de son genre, sinon elle est refusée avec son numéro (jamais un plantage)."""
    if not isinstance(x, dict) or x.get("k") not in FORME:
        raise Refus(f"{REPONSES} ligne {n} : genre inconnu ({' · '.join(FORME)})")
    for cle, attendu in FORME[x["k"]].items():
        v = x.get(cle)
        ok = (isinstance(v, str) and bool(_DATE.fullmatch(v)) if attendu == "date" else
              isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 100 if attendu == "score" else
              isinstance(v, attendu))
        if attendu == "date" and ok:
            try:
                date.fromisoformat(v)
            except ValueError:
                ok = False
        if not ok:
            raise Refus(f"{REPONSES} ligne {n} ({x['k']}) : `{cle}` manquant ou mal formé")
    if x["k"] == "comprehension" and x["niveau"] not in NIVEAUX:
        raise Refus(f"{REPONSES} ligne {n} (comprehension) : niveau {x['niveau']!r}")
    if x["k"] == "demande" and x["quoi"] not in DEMANDES:
        raise Refus(f"{REPONSES} ligne {n} (demande) : {x['quoi']!r}")
    if x["k"] == "reponse":
        if x["type"] not in TYPES:
            raise Refus(f"{REPONSES} ligne {n} (reponse) : type {x['type']!r}")
        s = x.get("score")
        if s is not None and (not isinstance(s, int) or isinstance(s, bool) or not 0 <= s <= 100):
            raise Refus(f"{REPONSES} ligne {n} (reponse) : `score` mal formé")
        if x["type"] == "ouverte" and not isinstance(x.get("texte"), str):
            raise Refus(f"{REPONSES} ligne {n} (reponse) : `texte` manquant")
    return x


def _lire_journal(p: Path) -> list[dict]:
    if not p.is_file():
        return []
    out = []
    for n, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if l.strip():
            try:
                x = json.loads(l)
            except json.JSONDecodeError:
                raise Refus(f"{REPONSES} ligne {n} illisible")
            out.append(_forme(x, n))
    return out


def journal(d: Path) -> list[dict]:
    return _lire_journal(d / REPONSES)


def _lignes(xs) -> str:
    """La seule sérialisation du journal (une ligne JSON par entrée)."""
    return "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in xs)


def _ajouter(racine: Path, d: Path, lignes, verrouille: bool = False) -> list[dict]:
    """Ajoute au journal. `lignes` est une liste, ou une fonction du journal relu SOUS le verrou (qui contrôle et
    rend les lignes) : la décision et l'écriture voient le même état, aucune écriture concurrente ne se perd."""
    def faire():
        p = d / REPONSES
        avant = p.read_text(encoding="utf-8") if p.is_file() else ""
        nouvelles = lignes(_lire_journal(p)) if callable(lignes) else lignes
        if avant and not avant.endswith("\n"):
            avant += "\n"
        tracking.atomic_write(p, avant + _lignes(nouvelles))
        return nouvelles
    if verrouille:
        return faire()
    with verrou(racine):
        return faire()


def reponses(d: Path, j: list[dict] | None = None) -> list[dict]:
    """Les réponses, chacune avec sa note et son drapeau « gardée » rabattus (le journal ne se réécrit que par `oublier`)."""
    out, par_id = [], {}
    for x in journal(d) if j is None else j:
        if x.get("k") == "reponse":
            r = dict(x)
            r.setdefault("garde", False)
            out.append(r)
            par_id[r["id"]] = r
        elif x.get("k") == "note" and x.get("reponse") in par_id and par_id[x["reponse"]]["type"] == "ouverte":
            par_id[x["reponse"]] |= {"score": x["score"], "retour": x.get("retour", "")}
        elif x.get("k") == "garde" and x.get("reponse") in par_id:
            par_id[x["reponse"]] |= {"garde": True, "exemple": x.get("exemple")}
    return out


def seances_ouvertes(d: Path, j: list[dict] | None = None) -> dict[str, dict]:
    j = journal(d) if j is None else j
    closes = {x["seance"] for x in j if x.get("k") == "cloture"}
    return {x["seance"]: x for x in j if x.get("k") == "ouverture" and x["seance"] not in closes}


# ─────────────────────────────── la maîtrise par notion ───────────────────────────────

def maitrise(d: Path, regles: dict, aujourd: date, questions: list[dict] | None = None) -> list[dict]:
    questions = banque(d) if questions is None else questions
    notion_de = {q["id"]: q["notion"] for q in questions}         # une notion renommée garde son historique
    notes = [r for r in reponses(d) if r.get("score") is not None]
    clics, c = ressentis(d, questions), _cours_ou_rien(d, questions)
    out = []
    for notion in sorted({q["notion"] for q in questions}):
        rs = [r for r in notes if notion_de.get(r["question"], r.get("notion")) == notion]
        recentes = rs[-int(regles["fenetre"]):]
        taux = round(sum(r["score"] for r in recentes) / len(recentes)) if recentes else None
        serie = 0
        for r in reversed(rs):
            if r["score"] < regles["reussite"]:
                break
            serie += 1
        derniere = rs[-1]["date"] if rs else None
        delais = regles["revision_jours"]
        prochaine = None if not rs else (
            date.fromisoformat(derniere) + timedelta(days=delais[min(serie, len(delais)) - 1] if serie else 0)).isoformat()
        etat_ = ("neuve" if not rs else
                 "acquise" if taux >= regles["maitrise"] and len(rs) >= regles["reponses_min"] else
                 "a_revoir" if taux < regles["reussite"] else "en_cours")
        out.append({"notion": notion, "questions": sum(q["notion"] == notion for q in questions), "reponses": len(rs),
                    "taux": taux, "serie": serie, "derniere": derniere, "prochaine": prochaine,
                    "due": bool(rs) and prochaine <= aujourd.isoformat(), "etat": etat_,
                    "ressenti": ressenti(clics.get(notion), len(blocs(c[notion])) if c and notion in c else None)})
    return out


# ─────────────────────────────── la compréhension (FS-5) ───────────────────────────────
# « les acquis doivent se faire par le ressenti et non pas des notes » · « Les resultats et le niveau de comprehension
# doivent rester personnel » (paroles d’utilisateur, 21/11) : tout reste dans le journal de l'instance, rien ne sort ; seul
# l'assistant le relit, pour réécrire les encadrés qui ont résisté.

def _cours_de_seance(racine: Path, nom: str, sid: str, notion: str, j: list[dict]) -> dict:
    d = dossier(racine, nom)
    o = seances_ouvertes(d, j).get(sid)
    if not o:
        raise Refus(f"séance {sid!r} inconnue ou déjà close")
    toutes = banque(d)
    c = cours(d, toutes) or {}
    notions = {q["notion"] for q in toutes if q["id"] in o["questions"]}
    if notion not in notions or notion not in c:
        raise Refus(f"« {notion} » n'a pas de cours dans cette séance")
    return c[notion]


def comprendre(racine: Path, nom: str, sid: str, notion: str, bloc: str, niveau: str, aujourd: date) -> dict:
    """Le ressenti sur un encadré du cours : compris · pas sûr · pas compris. Le dernier clic compte."""
    if niveau not in NIVEAUX:
        raise Refus(f"niveau {niveau!r} ({' · '.join(NIVEAUX)})")
    d = dossier(racine, nom)

    def ligne(j):
        if bloc not in blocs(_cours_de_seance(racine, nom, sid, notion, j)):
            raise Refus(f"« {bloc} » n'est pas un encadré du cours « {notion} »")
        return [{"k": "comprehension", "seance": sid, "date": aujourd.isoformat(), "notion": notion, "bloc": bloc,
                 "niveau": niveau}]
    return _ajouter(racine, d, ligne)[0]


def demander(racine: Path, nom: str, sid: str, notion: str, bloc: str, quoi: str, servie: bool, aujourd: date) -> dict:
    """« Dis-le autrement » (sur un encadré) ou « un autre exemple » (bloc `exemples`). `servie` : la page avait une
    variante prête ; sinon l'assistant la réécrit pour la séance suivante (`formation comprehension`)."""
    if quoi not in DEMANDES:
        raise Refus(f"demande {quoi!r} ({' · '.join(DEMANDES)})")
    d = dossier(racine, nom)

    def ligne(j):
        c = _cours_de_seance(racine, nom, sid, notion, j)
        permis = ["exemples"] if quoi == "exemple" else blocs(c)
        if bloc not in permis:
            raise Refus(f"« {bloc} » : demande impossible ici")
        prete = bool(c.get("exemples_en_plus")) if quoi == "exemple" else bloc in (c.get("autrement") or {})
        return [{"k": "demande", "seance": sid, "date": aujourd.isoformat(), "notion": notion, "bloc": bloc,
                 "quoi": quoi, "servie": servie is True and prete}]   # la page ne peut pas taire une demande
    return _ajouter(racine, d, ligne)[0]


def comprehension(d: Path, j: list[dict] | None = None) -> dict[str, dict[str, str]]:
    """notion → encadré → le dernier ressenti donné."""
    out: dict[str, dict[str, str]] = {}
    for x in journal(d) if j is None else j:
        if x["k"] == "comprehension":
            out.setdefault(x["notion"], {})[x["bloc"]] = x["niveau"]
    return out


def ressenti(niveaux: dict[str, str] | None, encadres: int | None = None) -> str | None:
    """Le ressenti d'une notion, lu sur ses encadrés : pas encore (un « pas compris ») · à l'aise (tout compris, et au
    moins la moitié des `encadres` du cours jugés — décision Q6 du 21/11 : un seul ✓ sur six ne dit pas « à l'aise »)
    · presque (le reste). None tant qu'aucun encadré n'a été jugé."""
    if not niveaux:
        return None
    v = set(niveaux.values())
    if "pas_compris" in v:
        return "pas_encore"
    assez = encadres is None or 2 * len(niveaux) >= encadres
    return "a_l_aise" if v == {"compris"} and assez else "presque"


def _cours_ou_rien(d: Path, questions: list[dict]) -> dict | None:
    """Le cours pour lire le ressenti ; un cours refusé n'empêche pas de lire la maîtrise (`formation questions` le dit)."""
    try:
        return cours(d, questions)
    except Refus:
        return None


def ressentis(d: Path, questions: list[dict], j: list[dict] | None = None) -> dict[str, dict[str, str]]:
    """Le ressenti par notion ACTUELLE : une notion renommée garde ses clics (comme ses notes, via les questions
    répondues), et un encadré retiré du cours ne compte plus."""
    j = journal(d) if j is None else j
    notion_de = {q["id"]: q["notion"] for q in questions}
    renom = {r["notion"]: notion_de[r["question"]] for r in reponses(d, j) if r["question"] in notion_de}
    c = _cours_ou_rien(d, questions)
    out: dict[str, dict[str, str]] = {}
    for x in j:
        if x["k"] == "comprehension":
            n = renom.get(x["notion"], x["notion"])
            if c is None or (n in c and x["bloc"] in blocs(c[n])):
                out.setdefault(n, {})[x["bloc"]] = x["niveau"]
    return out


def a_reecrire(d: Path) -> list[dict]:
    """Ce que l'assistant reprend avant la séance suivante : les encadrés « pas compris » ou « pas sûr » (dernier
    ressenti), et les demandes que la page n'a pas pu servir."""
    j = journal(d)
    out = [{"notion": n, "bloc": b, "pourquoi": v} for n, bs in ressentis(d, banque(d), j).items()
           for b, v in bs.items() if v != "compris"]
    vus = set()
    for x in j:
        if x["k"] == "demande" and not x.get("servie") and (x["notion"], x["bloc"], x["quoi"]) not in vus:
            vus.add((x["notion"], x["bloc"], x["quoi"]))
            out.append({"notion": x["notion"], "bloc": x["bloc"], "pourquoi": f"demande : {x['quoi']}"})
    return out


# ─────────────────────────────── le tirage ───────────────────────────────

def tirage(d: Path, regles: dict, aujourd: date, n: int | None = None, mode: str = "mixte", graine: int | None = None, notion: str | None = None) -> list[dict]:
    """Les questions d'une séance : d'abord les notions ratées, puis celles dues, puis les neuves, puis le reste ;
    dans une notion, la question posée le moins récemment. Le choix se fait notion par notion, à tour de rôle ; la séance
    les rend groupées par notion (FS-4 : le cours d'une notion, puis toutes ses questions)."""
    if mode not in MODES_TIRAGE:
        raise Refus(f"mode {mode!r} inconnu ({' · '.join(MODES_TIRAGE)})")
    n = int(n or regles["questions_par_seance"])
    if n < 1:
        raise Refus("au moins une question")
    toutes = banque(d)
    questions = [q for q in toutes if q["type"] in MODES_TIRAGE[mode] and (not notion or q["notion"] == notion)]   # 04/12 : une notion
    if not questions:
        raise Refus(f"aucune question de type {mode} dans la banque de {d.name}")
    rang = {"neuve": 2, "en_cours": 3, "acquise": 4}                         # après les ratées (0) et les dues (1)
    m = {x["notion"]: x for x in maitrise(d, regles, aujourd, toutes)}
    ordre = sorted({q["notion"] for q in questions},
                   key=lambda k: (0 if m[k]["etat"] == "a_revoir" else 1 if m[k]["due"] else rang[m[k]["etat"]],
                                  m[k]["taux"] if m[k]["taux"] is not None else 101, k))
    vue = {}
    for i, r in enumerate(reponses(d)):
        vue[r["question"]] = i
    alea = random.Random(graine)
    piles = {k: sorted([q for q in questions if q["notion"] == k], key=lambda q: (vue.get(q["id"], -1), alea.random()))
             for k in ordre}
    out = []
    while len(out) < n and any(piles.values()):
        for k in ordre:
            if piles[k] and len(out) < n:
                out.append(piles[k].pop(0))
    rang_notion = {}                                 # FS-4 : une notion d'un seul tenant (son cours, puis ses questions)
    for q in out:
        rang_notion.setdefault(q["notion"], len(rang_notion))
    return sorted(out, key=lambda q: rang_notion[q["notion"]])


def ouvrir(racine: Path, nom: str, aujourd: date, n: int | None = None, mode: str = "mixte", oral: bool = False,
           graine: int | None = None, notion: str | None = None) -> dict:
    """Ouvre une séance de questions : le tirage est inscrit au journal, la correction s'y référera."""
    d = dossier(racine, nom)
    qs = tirage(d, loi(racine), aujourd, n, mode, graine, notion)
    cours(d, banque(d))                      # un cours refusé l'est avant que la séance n'existe : rien n'est écrit
    hors_git(racine)                         # Q5 : une instance d'avant FS-5 reçoit ses lignes à la première séance

    def ligne(j):
        sid = f"s-{aujourd:%Y%m%d}-{sum(x['k'] == 'ouverture' for x in j) + 1:02d}"
        return [{"k": "ouverture", "seance": sid, "date": aujourd.isoformat(), "mode": mode, "oral": bool(oral),
                 "questions": [q["id"] for q in qs]}]
    o = _ajouter(racine, d, ligne)[0]
    return o | {"formation": nom}


def publique(q: dict) -> dict:
    """Ce qu'on montre AVANT la réponse : ni la bonne réponse, ni l'explication, ni les points attendus."""
    return {k: q[k] for k in ("id", "type", "notion", "enonce", "choix", "source", "niveau", "exemple") if q.get(k) is not None}


def repondre(racine: Path, nom: str, sid: str, qid: str, reponse, aujourd: date, mode: str = "ecrit") -> dict:
    """Range une réponse. QCM : corrigé tout de suite (rang du choix, à partir de 1). Ouverte : gardée mot pour mot,
    en attente de note ; les points attendus sont rendus pour que l'utilisateur se relise."""
    d = dossier(racine, nom)
    if mode not in MODES_REPONSE:
        raise Refus(f"mode {mode!r} inconnu ({' · '.join(MODES_REPONSE)})")
    o = seances_ouvertes(d).get(sid)
    if not o:
        raise Refus(f"séance {sid!r} inconnue ou déjà close")
    if qid not in o["questions"]:
        raise Refus(f"{qid} n'est pas une question de la séance {sid}")
    q = next((x for x in banque(d) if x["id"] == qid), None)
    if q is None:
        raise Refus(f"{qid} a été retirée de la banque depuis l'ouverture de la séance : passe-la")
    rid = f"{sid}-{o['questions'].index(qid) + 1:02d}"
    r = {"k": "reponse", "id": rid, "seance": sid, "date": aujourd.isoformat(), "question": qid, "notion": q["notion"],
         "type": q["type"], "mode": mode}
    if q["type"] == "qcm":
        if isinstance(reponse, int) and not isinstance(reponse, bool):
            choix = reponse
        elif isinstance(reponse, str) and reponse.strip().isdigit():
            choix = int(reponse.strip())
        else:
            raise Refus(f"{qid} : la réponse d'un QCM est le rang du choix (1 à {len(q['choix'])})")
        if not 1 <= choix <= len(q["choix"]):
            raise Refus(f"{qid} : choix {choix} hors de 1 à {len(q['choix'])}")
        r |= {"choix": choix, "score": 100 if choix == q["bonne"] else 0}
        rendu = {"juste": choix == q["bonne"], "bonne": q["bonne"], "explication": q["explication"]}
    else:
        texte = str(reponse or "").strip()
        if not texte:
            raise Refus(f"{qid} : réponse vide (une question passée ne se range pas : elle reviendra)")
        r |= {"texte": texte, "score": None}
        rendu = {"attendu": q["attendu"], "en_attente_de_note": True}

    def ligne(j):
        if sid not in seances_ouvertes(d, j):
            raise Refus(f"séance {sid!r} inconnue ou déjà close")
        if any(x["seance"] == sid and x["question"] == qid for x in reponses(d, j)):
            raise Refus(f"{qid} a déjà sa réponse dans la séance {sid}")
        return [r]
    _ajouter(racine, d, ligne)
    return {"reponse": rid} | rendu


def en_attente(d: Path) -> list[dict]:
    """Les réponses ouvertes pas encore notées, avec l'énoncé et les points attendus : ce que la session note."""
    qs = {q["id"]: q for q in banque(d)}
    return [{"reponse": r["id"], "question": r["question"], "notion": r["notion"], "mode": r["mode"],
             "enonce": qs[r["question"]]["enonce"] if r["question"] in qs else "(question retirée de la banque)",
             "attendu": qs[r["question"]].get("attendu", []) if r["question"] in qs else [], "texte": r["texte"]}
            for r in reponses(d) if r["type"] == "ouverte" and r.get("score") is None]


def noter(racine: Path, nom: str, rid: str, score: int, retour: str, aujourd: date) -> None:
    d = dossier(racine, nom)
    try:
        score = int(str(score).strip())
    except ValueError:
        raise Refus("score sur 100 (un entier)")
    if not 0 <= score <= 100:
        raise Refus("score sur 100")
    if not str(retour or "").strip():
        raise Refus("`retour` requis : ce qui est juste, ce qui manque, en une ou deux phrases")

    def ligne(j):
        r = next((x for x in reponses(d, j) if x["id"] == rid), None)
        if not r or r["type"] != "ouverte":
            raise Refus(f"{rid} : aucune réponse ouverte à ce nom")
        if r.get("score") is not None:
            raise Refus(f"{rid} est déjà notée ({r['score']}/100)")
        return [{"k": "note", "reponse": rid, "score": score, "retour": str(retour).strip(), "date": aujourd.isoformat()}]
    _ajouter(racine, d, ligne)


def cloturer(racine: Path, nom: str, sid: str, aujourd: date) -> dict:
    """Ferme une séance : son score, les notions réussies et à revoir, et la ligne au journal des séances (formation
    en cours seulement : un re-test d'une formation acquise se range sans rouvrir son journal). Refusée tant qu'une
    réponse ouverte attend sa note."""
    d = dossier(racine, nom)
    regles = loi(racine)
    notion_de = {q["id"]: q["notion"] for q in banque(d)}
    with verrou(racine):                         # la ligne du journal des séances et la clôture : tout ou rien
        j = journal(d)
        o = seances_ouvertes(d, j).get(sid)
        if not o:
            raise Refus(f"séance {sid!r} inconnue ou déjà close")
        rs = [r for r in reponses(d, j) if r["seance"] == sid]
        if not rs:
            raise Refus(f"séance {sid} : aucune réponse, rien à clore")
        if any(r.get("score") is None for r in rs):
            raise Refus(f"séance {sid} : {sum(r.get('score') is None for r in rs)} réponse(s) ouverte(s) à noter d'abord (`formation noter {nom}`)")
        # Une question passée compte comme non réussie (0) : la séance se clôt, son score n'est pas gonflé (décision du 20/11).
        repondues = {r["question"] for r in rs}
        passees = [qid for qid in o["questions"] if qid not in repondues]
        par = {}
        for r in rs:
            par.setdefault(r["notion"], []).append(r["score"])
        for qid in passees:
            if qid in notion_de:
                par.setdefault(notion_de[qid], []).append(0)
        tous = [s for v in par.values() for s in v]
        score = round(sum(tous) / len(tous))
        ok = sorted(k for k, v in par.items() if sum(v) / len(v) >= regles["reussite"])
        ko = sorted(set(par) - set(ok))
        fm, _ = lire(d / "README.md")
        inscrite = fm.get("statut") == "en_cours"
        cloture = {"k": "cloture", "seance": sid, "date": aujourd.isoformat(), "score": score, "reponses": len(rs),
                   "passees": len(passees)}
        touches = [d / REPONSES, d / "seances.md", d / "README.md"]
        avant = {p: p.read_text(encoding="utf-8") for p in touches if p.is_file()}
        try:
            _ajouter(racine, d, [cloture], verrouille=True)
            if inscrite:
                seance_sous_verrou(racine, nom, score, ", ".join(ok) or "rien de solide encore", aujourd, ", ".join(ko), "quiz")
        except BaseException:
            for p, texte in avant.items():                        # une écriture a échoué : tout revient, la séance reste ouverte
                tracking.atomic_write(p, texte)
            raise
    return {"seance": sid, "score": score, "reponses": len(rs), "passees": len(passees), "acquis": ok, "a_revoir": ko,
            "au_journal": inscrite}


# ─────────────────────────────── garder une réponse (vers le dossier de l'utilisateur) ───────────────────────────────

def garder(racine: Path, nom: str, rid: str, aujourd: date) -> Path:
    """« Cette réponse me ressemble » : elle est copiée mot pour mot dans les exemples de l'utilisateur
    (`<dossier>/plume/exemples/`), écrit ou oral. Rien d'autre n'est écrit dans son dossier : une règle de style se
    propose (agent greffier), il tranche."""
    d = dossier(racine, nom)
    banque_ = banque(d)
    fm, _ = lire(d / "README.md")
    with verrou(racine):                         # l'exemple et sa ligne au journal : tout ou rien, reprise possible
        j = journal(d)
        r = next((x for x in reponses(d, j) if x["id"] == rid), None)
        if not r or r["type"] != "ouverte":
            raise Refus(f"{rid} : seule une réponse ouverte se garde")
        if r["garde"]:
            raise Refus(f"{rid} est déjà gardée ({r.get('exemple')})")
        genre = "oral" if r["mode"] == "oral" else "ecrit"
        rel = f"{instance.dossier(racine)}/plume/exemples/{aujourd.isoformat()}-formation-{genre}-{slug(nom)}-{rid}.md"
        try:
            cible = tracking.local(racine, rel)                   # jamais hors de l'instance (lien, chemin absolu)
        except tracking.Invalid:
            raise Refus(f"le dossier des exemples sort de l'instance ({rel}) : vérifie `protagoniste.dossier` et plume/exemples")
        rel = str(cible.relative_to(racine.resolve()))
        if not cible.exists():                                    # existe déjà sans ligne au journal = reprise
            tracking.atomic_write(cible, _exemple(r, banque_, fm, nom, genre, aujourd, racine))
        _ajouter(racine, d, [{"k": "garde", "reponse": rid, "exemple": rel, "date": aujourd.isoformat()}], verrouille=True)
    return cible


def _exemple(r: dict, banque_: list[dict], fm: dict, nom: str, genre: str, aujourd: date, racine: Path) -> str:
    q = next((x for x in banque_ if x["id"] == r["question"]), {"enonce": "(question retirée de la banque)"})
    note = f"{r['score']}/100" if r.get("score") is not None else "pas encore notée"
    comment = "à l'oral" if genre == "oral" else "par écrit"
    matiere = ("Dictée à voix haute : matière pour `plume/expression-orale.md`." if genre == "oral" else
               "Écrite : matière pour `plume/ton-de-voix.md`.")
    corps = (f"# Réponse de formation gardée — {fm.get('sujet', nom)} ({comment})\n\n"
             f"> Gardée le {aujourd:%d/%m/%Y} par {_prenom(racine)} : « elle me ressemble ». Mot pour mot, jamais retouchée.\n"
             f"> {matiere}"
             f" Une règle de style ne s'y écrit que sur son accord.\n\n"
             f"**La question** ({r['notion']}) : {q['enonce']}\n\n**Sa réponse** ({note}) :\n\n{r['texte']}\n")
    meta = {"type": "exemple", "origine": "formation", "formation": nom, "reponse": r["id"], "mode": genre,
            "cree": aujourd.isoformat()}
    return frontmatter.rendre(meta, corps)


def _prenom(racine: Path) -> str:
    return instance.lire(racine / "config/instance.yml")["protagoniste"]["prenom"]


# ─────────────────────────────── oublier (effacer ce que l'utilisateur ne veut plus garder) ───────────────────────────────

def oublier_comprehension(racine: Path, nom: str, confirme: bool = False) -> dict:
    """Efface tout le ressenti d'une formation (compris · pas sûr · pas compris) et ses demandes de reformulation ;
    les réponses et leurs notes restent. Sans `confirme`, rend seulement ce qui partirait."""
    d = dossier(racine, nom)
    with verrou(racine):
        j = journal(d)
        lignes = [x for x in j if x["k"] in ("comprehension", "demande")]
        bilan = {"formation": nom, "comprehension": True, "lignes": len(lignes), "efface": False}
        if not confirme or not lignes:
            return bilan
        reste = [x for x in j if x["k"] not in ("comprehension", "demande")]
        tracking.atomic_write(d / REPONSES, _lignes(reste))
    return bilan | {"efface": True}


def oublier(racine: Path, nom: str, rid: str | None = None, confirme: bool = False) -> dict:
    """Efface une réponse (sa ligne, sa note, sa copie gardée) ou toute une formation (son dossier et ses copies
    gardées). La seule réécriture du journal : un effacement demandé. Sans `confirme`, rend seulement ce qui partirait.
    L'historique git de l'instance, s'il existe, en garde une trace : c'est dit, jamais réécrit ici."""
    import shutil
    d = dossier(racine, nom)
    with verrou(racine):
        j = journal(d)
        if rid is not None:
            r = next((x for x in reponses(d, j) if x["id"] == rid), None)
            if not r:
                raise Refus(f"{rid} : aucune réponse à ce nom dans {nom}")
            lignes = [x for x in j if x.get("id") == rid or x.get("reponse") == rid]
            exemples = [x["exemple"] for x in lignes if x["k"] == "garde"]
        else:
            lignes = j
            exemples = [x["exemple"] for x in j if x["k"] == "garde"]
        copies = []
        for rel in exemples:
            try:
                c = tracking.local(racine, rel)
            except tracking.Invalid:
                continue                                          # une copie hors instance ne s'efface pas d'ici
            if c.is_file():
                copies.append(c)
        bilan = {"formation": nom, "reponse": rid, "lignes": len(lignes),
                 "copies": [str(c.relative_to(racine.resolve())) for c in copies],
                 "dossier": None if rid is not None else str(d.relative_to(racine)), "efface": False}
        if not confirme:
            return bilan
        for c in copies:
            c.unlink()
        if rid is not None:
            reste = [x for x in j if x not in lignes]
            tracking.atomic_write(d / REPONSES, _lignes(reste))
        else:
            shutil.rmtree(d)
    return bilan | {"efface": True}

