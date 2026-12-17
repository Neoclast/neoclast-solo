#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo objectif` — tenir un objectif vérifiable jusqu'à son résultat : un plan de jalons et leurs preuves.

Le plan (`objectifs/<slug>/objectif.yml`) est ce que l'utilisateur valide ou ajuste. Chaque jalon validé devient une
action du suivi (`OBJ-<slug>-<id>`) : l'état et les preuves vivent là, une seule fois. Le journal
(`objectifs/<slug>/journal.jsonl`, ajout seul) garde les validations, les détours, les trajectoires, les sources, les
notes, les relevés et les prolongements : tout texte libre qu'on y écrit y reste (L3), sauf `oublier`, la seule
réécriture — elle remplace un texte par « [effacé le …] » partout où il est recopié, sans rien changer aux décisions.
La dernière version entièrement validée fait foi.

  solo objectif nouveau <slug> --projet P --objectif "…"     crée le dossier et le plan depuis le gabarit
  solo objectif controler <slug>                             la forme du plan (critère chiffré ou observation de terrain)
  solo objectif valider <slug> [--reprendre]                 fige la version 1 dans le suivi ; reprend une validation
                                                             interrompue sans doublon
  solo objectif point <slug>                                 vérifié · prochain geste · chemin restant ; `--resume`
  solo objectif prouver <slug> <jalon> --observation "…" [--par qui] [--etape] | --reference fichier
                                                             jalon final : --le AAAA-MM-JJ et --par (terrain) ou
                                                             --valeur N --source S (chiffré)
                                                             ou rien de plus (OKR : ses relevés, `mesure --rc`)
  solo objectif detour <slug> --declencheur "…" --appris "…" --reprise "…" [--change-plan]
  solo objectif trajectoire <slug> --explication "…"          propose la version suivante (le plan modifié) ; seuls
                                                             les jalons qui en dépendent sont suspendus
  solo objectif trancher <slug> accepter|refuser [--raison "…"]
  solo objectif source <slug> <jalon> --source S --passage P --objet O
  solo objectif note <slug> --projet P --jalons J-a,J-b [--deposee chemin]   réutilisée si ses jalons n'ont pas changé
  solo objectif mesure <slug> --valeur N --source S [--le AAAA-MM-JJ] [--rc RC-x]
                                                             relevé d'un critère chiffré, ou d'un résultat clé (OKR)
  solo objectif prolonger <slug> proposer|accepter|refuser --titre "…" [--raison "…"]
  solo objectif oublier <slug> --texte "…" [--oui]           montre puis efface un texte (un nom…) du journal, du plan,
                                                             des preuves et du suivi ; structure et décisions gardées
  solo objectif page <slug> [--lien] · lien <slug> <adresse>   la page d'un OKR, et son lien privé gardé
  solo objectif sprint <slug> ouvrir --but "…" [--semaines N] · clore --appris "…" --verdict V   (objectif_sprint.py)
  solo objectif                                              tous les objectifs ; `--resume` : une ligne chacun
  solo done objectif                                         refuse un objectif atteint sans preuve du critère
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import objectif_sprint  # noqa: E402
import objectif_vue as vue  # noqa: E402
import tracking  # noqa: E402
from objectif_vue import VERROU, VERROU_DIT, VERROU_VIEUX, dire_oubli, ecran, resume  # noqa: E402,F401
from objectif_plan import (  # noqa: E402
    DOSSIER, JOURNAL, PLAN, PROPOSEE, SLUG, Refus, controler as _controler, dependants, ecart, empreinte, lire_yaml,
    _nombre as nombre, date_passee, libelle_critere, ordre_topologique, preuve_finale, touches, appartient as _a,
    refuser_nouveau)

RESSOURCES = ROOT / "templates/objectif"
_V, _T, _D = "version", "texte", "bloc"                     # un entier ≥ 1 · du texte · un dict
FORME = {                                                   # D4 : chaque entrée relue a la forme que les gestes écrivent
    "validation_commencee": {"version": _V, "empreinte": _T, "plan": "plan"},
    "validation_terminee": {"version": _V, "empreinte": _T},
    "trajectoire_proposee": {"version": _V, "empreinte": _T, "plan": "plan", "ecart": "ecart", "explication": _T,
                             "suspendus": "suspendus"},
    "trajectoire_tranchee": {"version": _V, "decision": ("accepter", "refuser"), "raison": str},
    "detour": {"declencheur": _T, "appris": _T, "reprise": _T, "change_plan": bool},
    "preuve": {"jalon": _T, "kind": ("critere", "etape", "observation"), "reference": _T},
    "source": {"jalon": _T, "source": _T, "passage": _T, "objet": _T},
    "note": {"projet": str, "version": _V, "jalons": "ids", "empreinte_jalons": _T, "chemin": _T,
             "etat": ("deposee", "reutilisee")},
    "mesure": {"valeur": "nombre", "source": _T, "le": "date"},
    "prolongement": {"id": _T, "titre": _T, "etat": ("propose", "accepte", "refuse"), "raison": str},
    "rouvert": {"jalon": _T, "version": _V},
    **objectif_sprint.FORME,                                # C-031, C-033 : sprints, carnet, bilan (frères du paquet)
}
QUOI = set(FORME)


# ── lecture ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def dossier(racine: Path, slug: str) -> Path:
    if not isinstance(slug, str) or not SLUG.fullmatch(slug):
        raise Refus(f"« {slug} » : un nom d'objectif en minuscules et tirets")
    for rel in ("", "/" + PLAN, "/" + JOURNAL, "/preuves"):     # Y1 : jamais un lien qui sort de l'instance
        try:
            tracking.local(racine, f"{DOSSIER}/{slug}{rel}")
        except tracking.Invalid:
            raise Refus(f"{DOSSIER}/{slug}{rel} mène hors de l'instance (lien symbolique) : rien ne s'y lit ni ne s'y "
                        "écrit")
    return racine / DOSSIER / slug


def verrou(racine: Path) -> str | None:
    """Le verrou du suivi : None (libre), « en_cours » (récent : un geste écrit, peut-être une autre session) ou
    « residuel » (vieux : un geste coupé net). Seul un verrou résiduel se retire (Y7) — jamais un verrou vivant."""
    v = tracking.local(racine, VERROU)
    try:
        age = datetime.now().timestamp() - v.stat().st_mtime
    except FileNotFoundError:
        return None
    return "residuel" if age > VERROU_VIEUX else "en_cours"


def maintenant() -> str:
    """L'horodatage d'une preuve, avec son fuseau (Y8)."""
    return datetime.now(ZoneInfo("Europe/Paris")).isoformat(timespec="seconds")


def aid(slug: str, jid: str) -> str:
    return f"OBJ-{slug}-{jid}"


def journal(d: Path) -> list[dict]:
    p = d / JOURNAL
    if not p.is_file():
        return []
    out = []
    for n, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not l.strip():
            continue
        try:
            x = json.loads(l)
        except json.JSONDecodeError:
            raise Refus(f"{JOURNAL} ligne {n} illisible")
        if not isinstance(x, dict) or x.get("quoi") not in QUOI:
            raise Refus(f"{JOURNAL} ligne {n} : entrée inconnue")
        if faute := _faute(x, d.name):
            raise Refus(f"{JOURNAL} ligne {n} ({x['quoi']}) : {faute} — écrite hors des gestes de "
                        "`objectif` ; à rétablir avant de continuer")
        out.append(x)
    return out


def _faute(x: dict, slug: str) -> str | None:
    """Ce qui manque à une entrée du journal pour être relue sans surprise, ou None."""
    try:
        date.fromisoformat(x.get("date") if isinstance(x.get("date"), str) else "")
    except ValueError:
        return "« date » AAAA-MM-JJ absente"
    for champ, attendu in FORME[x["quoi"]].items():
        v = x.get(champ)
        if attendu == _V:
            ok = isinstance(v, int) and not isinstance(v, bool) and v >= 1
        elif attendu == _T:
            ok = isinstance(v, str) and bool(v.strip())
        elif attendu in (str, bool):
            ok = isinstance(v, attendu)
        elif isinstance(attendu, tuple):
            ok = v in attendu
        elif attendu == "nombre":
            try:
                ok = nombre(v, champ) is not None
            except Refus:
                ok = False
        elif attendu == "date":
            try:
                ok = bool(date.fromisoformat(v)) if isinstance(v, str) else False
            except ValueError:
                ok = False
        elif attendu == "ids":
            ok = isinstance(v, list) and all(isinstance(i, str) for i in v)
        elif attendu == "suspendus":
            ok = isinstance(v, dict) and all(isinstance(k, str) and isinstance(s, str) for k, s in v.items())
        elif attendu == "ecart":
            ok = (isinstance(v, dict) and isinstance(v.get("critere_change"), bool)
                  and all(isinstance(v.get(c), list) for c in ("ajoutes", "retires", "modifies", "deplaces")))
        else:                                                   # "plan" : la forme qu'avait le plan validé
            try:
                ok = (isinstance(v, dict) and isinstance(v.get("projet"), str)
                      and _controler(v, slug, {v["projet"]}) is not None)
            except (Refus, TypeError, KeyError, AttributeError):
                ok = False
        if not ok:
            return f"« {champ} » absent ou de forme inattendue"
    return vue.faute_rc(x)


def _journaliser(d: Path, entree: dict | list[dict], aujourd: date, remplacer: bool = False) -> None:
    """Ajout seul, réécriture atomique ; plusieurs entrées s'écrivent ensemble ou pas du tout. Appelé par `_geste`
    seul, sous le verrou du suivi. `remplacer` : le journal entier est réécrit (`oublier`, la seule réécriture)."""
    p = d / JOURNAL
    avant = p.read_text(encoding="utf-8") if p.is_file() and not remplacer else ""
    if avant and not avant.endswith("\n"):
        avant += "\n"
    lignes = "".join(json.dumps({"date": aujourd.isoformat(), **x}, ensure_ascii=False) + "\n"
                     for x in (entree if isinstance(entree, list) else [entree]))
    tracking.atomic_write(p, avant + lignes)


def reference(js: list[dict]) -> dict | None:
    """La dernière version entièrement validée (celle qui fait foi), ou None."""
    faites = {x["version"] for x in js if x["quoi"] == "validation_terminee"}
    plans = [x for x in js if x["quoi"] == "validation_commencee" and x["version"] in faites]
    return max(plans, key=lambda x: x["version"]) if plans else None


def validation_en_suspens(js: list[dict]) -> dict | None:
    faites = {x["version"] for x in js if x["quoi"] == "validation_terminee"}
    ouvertes = [x for x in js if x["quoi"] == "validation_commencee" and x["version"] not in faites]
    return ouvertes[-1] if ouvertes else None


def prochaine_version(js: list[dict]) -> int:
    """Un numéro jamais repris : une version refusée garde le sien, la suivante prend le suivant."""
    return max((x["version"] for x in js if isinstance(x.get("version"), int)), default=0) + 1


def premiere_validation(js: list[dict]) -> str | None:
    """La date d'ouverture de l'objectif : aucune observation qui le prouve ne peut la précéder."""
    return next((x["date"] for x in js if x["quoi"] == "validation_commencee"), None)


def preuve_du_critere(js: list[dict], plan: dict, jid: str) -> dict | None:
    """La dernière preuve finale du jalon, si elle a été jugée contre le critère qui fait foi (sinon None)."""
    p = next((x for x in reversed(js) if x["quoi"] == "preuve" and x["jalon"] == jid and x["kind"] == "critere"), None)
    return p if p and p.get("critere") == libelle_critere(plan["critere"]) else None


def atteint(js: list[dict], plan: dict, jid: str, action: dict | None) -> dict | None:
    """La preuve qui fait l'objectif atteint, ou None : le jalon final clos, sa dernière preuve finale jugée contre le
    critère qui fait foi, ET posée au suivi (une panne entre le journal et le suivi n'atteint rien). `point` et `done`
    lisent ce seul prédicat."""
    pc = preuve_du_critere(js, plan, jid)
    if not action or action.get("status") != "terminee" or pc is None:
        return None
    posee = any(p.get("kind") == "critere" and p.get("reference") == pc["reference"] for p in action.get("evidence", []))
    return pc if posee else None


def trajectoire_en_attente(js: list[dict]) -> dict | None:
    tranchees = {x["version"] for x in js if x["quoi"] == "trajectoire_tranchee"}
    ouvertes = [x for x in js if x["quoi"] == "trajectoire_proposee" and x["version"] not in tranchees]
    return ouvertes[-1] if ouvertes else None


def suspendus(js: list[dict]) -> dict:
    t = trajectoire_en_attente(js)
    return dict(t["suspendus"]) if t else {}


def brouillon(racine: Path, slug: str, etat: dict) -> dict:
    p = dossier(racine, slug) / PLAN
    if not p.is_file():
        raise Refus(f"{p.relative_to(racine)} absent (`objectif nouveau {slug} --projet …`)")
    plan = _controler(lire_yaml(p.read_text(encoding="utf-8")), slug, {x["id"] for x in etat["projects"]})
    vue.ancre_posee(racine, plan)
    return plan


def _etat(racine: Path) -> dict:
    return tracking.read_json(tracking.local(racine, tracking.STATE))


def objectifs(racine: Path) -> list[str]:
    base = racine / DOSSIER
    return sorted(p.name for p in base.iterdir() if p.is_dir() and (p / PLAN).is_file()) if base.is_dir() else []


# ── écriture dans le suivi ──────────────────────────────────────────────────────────────────────────────────────────

def _action(etat: dict, plan: dict, j: dict) -> dict:
    rv = {"date": j["echeance"]} if j["echeance"] != PROPOSEE else {"trigger": "prochaine_routine"}
    return {"title": j["titre"], "project_id": plan["projet"], "owner": j["qui"],
            "source": f"{DOSSIER}/{plan['slug']}/{PLAN}", "next_step": j["preuve_attendue"],
            "due": {"text": j["echeance"]}, "review": rv, "domain": "objectif",
            "execution_policy": etat.get("execution_policy", "prepare_only"),
            "dependencies": [{"action_id": aid(plan["slug"], d), "requirement": "terminee"} for d in j["depend_de"]]}


def _recalculer(etat: dict, slug: str, gel: set[str]) -> list[str]:
    """Statuts des jalons de cet objectif, jusqu'au point fixe : gelé ⇒ en_attente ; dépendance non satisfaite ⇒
    bloquee (un jalon vérifié qui en a une est ROUVERT, sa preuve reste) ; sinon prete (en_cours gardé)."""
    rouverts = []
    mien = [a for a in etat["actions"] if _a(a, slug) and a["status"] != "abandonnee"]
    change = True
    while change:
        change = False
        for a in mien:
            ouvert = bool(tracking.unresolved(a, etat))
            if a["id"] in gel:
                nouveau = "en_attente" if a["status"] != "terminee" else "terminee"
            elif a["status"] == "terminee":
                nouveau = "bloquee" if ouvert else "terminee"
                if ouvert:
                    rouverts.append(a["id"])
            elif ouvert:
                nouveau = "bloquee"
            else:
                nouveau = "en_cours" if a["status"] == "en_cours" else "prete"
            if nouveau != a["status"]:
                a["status"], change = nouveau, True
    return rouverts


def _appliquer(etat: dict, plan: dict, d: Path, racine: Path, retour: dict, rouvrir=frozenset()) -> list[str]:
    """Le plan dans le suivi : crée ou met à jour chaque jalon (id stable : preuves et statut gardés), retire ce qui
    n'y est plus (abandonnee, preuve = la décision au journal), rouvre ce que la version remet en cause (`rouvrir` :
    un jalon final dont le critère a changé — sa preuve reste), puis recalcule. Idempotent."""
    slug = plan["slug"]
    par_id, archives = {a["id"]: a for a in etat["actions"]}, tracking.archive_index(etat)   # C-070 A : archivé = gardé
    for a in etat["actions"]:
        if a["id"] in retour and a["status"] == "en_attente":       # rien de ce qui a bougé depuis n'est écrasé
            a["status"] = retour[a["id"]]
    for j in ordre_topologique(plan["jalons"]):
        k = aid(slug, j["id"])
        champs = _action(etat, plan, j)
        if k in par_id:
            par_id[k].update(champs)
            if par_id[k]["status"] == "abandonnee":             # retiré puis réintroduit : il revit, preuves gardées
                etape = any(e.get("kind") == "etape" for e in par_id[k].get("evidence", []))   # (Q3 = A, 21/11)
                par_id[k]["status"] = "en_cours" if etape else "prete"   # Y21 : son étape prouvée compte ; recalculé
        elif k not in archives:                                 # prouvé et archivé : il reste aux archives (17/12)
            etat["actions"].append({"id": k, "status": "proposee", "priority": 50, **champs})
    ids = {aid(slug, j["id"]) for j in plan["jalons"]}
    ref = str((d / JOURNAL).relative_to(racine))
    for a in etat["actions"]:
        if _a(a, slug) and a["id"] not in ids and a["status"] not in tracking.TERMINAL:
            a["status"] = "abandonnee"
            a["evidence"] = [*a.get("evidence", []), {"kind": "decision", "reference": ref,
                             "verified_at": maintenant(), "verified_by": "utilisateur"}]
    rouverts = [a["id"] for a in etat["actions"] if a["id"] in rouvrir and a["status"] == "terminee"]
    for a in etat["actions"]:
        if a["id"] in rouverts:
            a["status"] = "prete"
    return rouverts + [k for k in _recalculer(etat, slug, set()) if k not in rouverts]


def _etat_sain(racine: Path) -> dict:
    etat = _etat(racine)
    erreurs = [e for e in tracking.check(etat, racine) if not e.startswith("Note non indexée :")]
    if erreurs:
        raise tracking.Invalid("\n".join(erreurs))
    return etat


def _ecrire(racine: Path, aujourd: date, faire) -> object:
    """Une écriture du suivi seul, sous son verrou (hors des gestes d'un objectif : ceux-là passent par `_geste`)."""
    with tracking.writer(racine):
        etat = _etat_sain(racine)
        candidat = deepcopy(etat)
        out = faire(candidat)
        if candidat != etat:
            tracking.save(racine, candidat, aujourd)
        return out


def _geste(racine: Path, d: Path, aujourd: date, faire, suivi: bool = True, poses: list[Path] | None = None,
           reecrire: bool = False) -> object:
    """Un geste = un seul passage sous le verrou du suivi. Le journal se relit là, jamais avant (D6 : rien de décidé
    sur une lecture périmée), et tout s'écrit avant de rendre le verrou (D5 : jamais une moitié de geste parce qu'un
    autre a pris la main entre deux). `faire(js, etat)` contrôle, modifie `etat` (le suivi, None si `suivi` est faux)
    et rend `(résultat, avant, après)` : `avant` s'écrit au journal, puis le suivi s'il a changé, puis `après` — l'ordre
    qui laisse un geste interrompu par une panne reprenable sans doublon. `poses` : les fichiers que `faire` a écrits ;
    tant que le journal ne les cite pas, une panne les retire (Y9 : jamais une preuve orpheline). `reecrire` : `avant`
    est le journal entier, qui remplace l'ancien (`oublier`)."""
    with tracking.writer(racine):
        js = journal(d)
        etat = _etat_sain(racine) if suivi else None
        candidat = deepcopy(etat)
        try:
            out, avant, apres = faire(js, candidat)
            if avant and reecrire:
                _journaliser(d, avant, aujourd, remplacer=True)
            elif avant:
                _journaliser(d, avant, aujourd)
        except BaseException:
            for f in poses or []:
                f.unlink(missing_ok=True)
            raise
        if suivi and candidat != etat:
            tracking.save(racine, candidat, aujourd)
        if apres:
            _journaliser(d, apres, aujourd)
        return out


def _terminer_validation(js: list[dict], etat: dict, d: Path, racine: Path, entree: dict) -> tuple[list[str], list]:
    """Inscrit la version au suivi (`etat`) et rend les réouvertures et la fin à journaliser après lui ; rejouée après
    une interruption, elle finit le travail sans doublon. Née d'une trajectoire, elle rend aux jalons gelés leur statut
    d'avant."""
    t = next((x for x in js if x["quoi"] == "trajectoire_proposee" and x["version"] == entree["version"]), None)
    retour = t["suspendus"] if t else {}
    slug = entree["plan"]["slug"]
    rouvrir = ({aid(slug, j["id"]) for j in entree["plan"]["jalons"] if j["final"]}
               if t and t["ecart"]["critere_change"] else set())
    rouverts = _appliquer(etat, entree["plan"], d, racine, retour, rouvrir)
    return rouverts, [*({"quoi": "rouvert", "jalon": k.removeprefix(f"OBJ-{slug}-"), "version": entree["version"]}
                        for k in rouverts),
                      {"quoi": "validation_terminee", "version": entree["version"], "empreinte": entree["empreinte"]}]


# ── les gestes ──────────────────────────────────────────────────────────────────────────────────────────────────────

def nouveau(racine: Path, slug: str, projet: str, objectif_: str) -> Path:
    d = dossier(racine, slug)
    refuser_nouveau(slug, d / PLAN, racine, objectifs(racine))
    if projet not in {x["id"] for x in _etat(racine)["projects"]}:
        raise Refus(f"« {projet} » n'est pas un projet du suivi")
    phrase = " ".join(instance.texte_dit(objectif_, "--objectif").split())   # une phrase ; fichier de travail lu (séance 6)
    if not phrase:
        raise Refus("--objectif : ce qu'on veut obtenir, en une phrase")
    valeur = lambda x: json.dumps(x, ensure_ascii=False)       # noqa: E731 — D10 : une valeur YAML entre guillemets
    gabarit = (RESSOURCES / PLAN).read_text(encoding="utf-8")
    texte = re.sub(r"(?m)^slug: exemple$", lambda _: f"slug: {valeur(slug)}", gabarit)
    texte = re.sub(r"(?m)^projet: exemple(?=\s)", lambda _: f"projet: {valeur(projet)}", texte)
    texte = re.sub(r"(?m)^objectif: >-\n  Ce qu'on veut obtenir, en une phrase\.$",
                   lambda _: f"objectif: {valeur(phrase)}", texte)
    brut = lire_yaml(texte)
    if not isinstance(brut, dict) or (brut.get("slug"), brut.get("projet"), brut.get("objectif")) != (slug, projet, phrase):
        raise Refus(f"gabarit {PLAN} : slug, projet ou objectif mal remplis — rien n'est écrit")
    d.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(d / PLAN, texte)
    return d / PLAN


def valider(racine: Path, slug: str, aujourd: date, reprendre: bool = False) -> dict:
    d = dossier(racine, slug)

    def faire(js, etat):
        if trajectoire_en_attente(js):
            raise Refus("une trajectoire attend ta décision : `trancher` d'abord")
        if suspens := validation_en_suspens(js):
            if not reprendre and empreinte(brouillon(racine, slug, etat)) != suspens["empreinte"]:
                raise Refus(f"la validation de la v{suspens['version']} s'est interrompue et {PLAN} a changé depuis : "
                            f"la v{suspens['version'] - 1 or '—'} fait foi. `valider {slug} --reprendre` termine la v"
                            f"{suspens['version']} telle qu'elle a été validée")
            entree, avant = suspens, []
        else:
            if ref := reference(js):
                raise Refus(f"la v{ref['version']} est validée : un changement passe par `trajectoire`")
            plan = brouillon(racine, slug, etat)
            entree = {"quoi": "validation_commencee", "version": 1, "empreinte": empreinte(plan), "plan": plan}
            avant = [entree]
        rouverts, apres = _terminer_validation(js, etat, d, racine, entree)
        return {"version": entree["version"], "reprise": not avant, "rouverts": rouverts}, avant, apres
    return _geste(racine, d, aujourd, faire)


def _jalon_ref(js: list[dict], jid: str) -> dict:
    ref = reference(js)
    if not ref:
        raise Refus("aucune version validée : `valider` d'abord")
    j = next((x for x in ref["plan"]["jalons"] if x["id"] == jid), None)
    if j is None:
        raise Refus(f"{jid} n'est pas un jalon de la v{ref['version']}")
    return j


def prouver(racine: Path, slug: str, jid: str, aujourd: date, *, observation=None, reference_=None, par=None,
            etape=False, le=None, valeur=None, source=None) -> dict:
    d = dossier(racine, slug)
    k = aid(slug, jid)

    def faire(js, etat):
        j = _jalon_ref(js, jid)
        if k in suspendus(js):
            raise Refus(f"{jid} est suspendu : il dépend de la trajectoire qui attend ta décision (`trancher`)")
        if j["final"] and not etape:
            champs = preuve_finale(reference(js)["plan"]["critere"], observation=observation, par=par, le=le,
                                   valeur=valeur, source=source, aujourd=aujourd, plancher=premiere_validation(js),
                                   releves=[x for x in js if x["quoi"] == "mesure"])
            kind = "critere"
        elif reference_:
            if re.match(r"[a-z][a-z0-9+.-]*://", reference_, re.I) and not reference_.startswith("https://"):
                raise Refus(f"{reference_} : une page se cite en https:// seulement")
            if not reference_.startswith("https://"):
                f = tracking.local(racine, reference_)
                if not f.is_file():
                    raise Refus(f"{reference_} : fichier introuvable dans l'instance")
                if not f.read_bytes().strip():                  # Y2 : une capture d'écran est une preuve
                    raise Refus(f"{reference_} est vide : une preuve dit ce qu'on a constaté")
            champs, kind = {"reference": reference_, "par": par or "assistant"}, "etape" if etape else "observation"
        else:
            if not isinstance(observation, str) or not observation.strip():
                raise Refus("--observation (ce qu'on a constaté) ou --reference attendu")
            champs = {"observation": observation.strip(), "par": par or "assistant"}
            kind = "etape" if etape else "observation"
        a = next((x for x in etat["actions"] if x["id"] == k), None)
        if a is None or a["status"] == "abandonnee":
            raise Refus(f"{k} absent du suivi ou retiré")
        if a["status"] == "terminee":
            raise Refus(f"{jid} est déjà vérifié")
        if a["status"] == "en_attente":                     # D7 : gelé par une validation qui n'est pas finie
            raise Refus(f"{jid} attend la fin de la validation d'une nouvelle version "
                        f"(`objectif valider {slug} --reprendre`) : sa définition peut avoir changé")
        if a["status"] == "bloquee":
            raise Refus(f"{jid} attend {', '.join(tracking.unresolved(a, etat))} — pas encore exécutable")
        if "reference" in champs:
            ref = champs["reference"]
        else:
            n = 1
            while (d / "preuves" / f"{jid}-{n}.md").exists():   # un fichier de preuve ne s'écrase jamais
                n += 1
            fichier = d / "preuves" / f"{jid}-{n}.md"
            poses.append(fichier)
            lignes = [f"# Preuve — {j['titre']}", "", f"- **Type** : {kind}", *(f"- **{c}** : {v}" for c, v in champs.items())]
            tracking.atomic_write(fichier, "\n".join(lignes) + "\n")
            ref = str(fichier.relative_to(racine))
        a["evidence"] = [*a.get("evidence", []), {"kind": kind, "reference": ref,
                         "verified_at": maintenant(), "verified_by": champs.get("par", "assistant")}]
        a["status"] = "en_cours" if etape else "terminee"
        _recalculer(etat, slug, set(suspendus(js)))
        sortie = {"jalon": jid, "kind": kind, "reference": ref, "final": j["final"] and not etape}
        return sortie, [{"quoi": "preuve", "jalon": jid, "kind": kind, "reference": ref, **champs}], []
    poses: list[Path] = []
    return _geste(racine, d, aujourd, faire, poses=poses)


def _journal_seul(racine: Path, d: Path, aujourd: date, controle) -> object:
    """Un geste qui n'écrit que le journal : `controle(js)` rend (résultat, entrée), relu sous le verrou."""
    def faire(js, _etat_):
        out, entree = controle(js)
        return out, [entree] if entree else [], []
    return _geste(racine, d, aujourd, faire, suivi=False)


def detour(racine: Path, slug: str, aujourd: date, declencheur: str, appris: str, reprise: str,
           change_plan: bool) -> None:
    d = dossier(racine, slug)
    champs = {}
    for nom, v in (("declencheur", declencheur), ("appris", appris), ("reprise", reprise)):
        if not isinstance(v, str) or not v.strip():
            raise Refus(f"--{nom} : un détour dit ce qui l'a déclenché, ce qu'on a appris et où on reprend")
        champs[nom] = v.strip()
    _journal_seul(racine, d, aujourd, lambda js: (None, {"quoi": "detour", **champs, "change_plan": change_plan}))


def trajectoire(racine: Path, slug: str, aujourd: date, explication: str) -> dict:
    d = dossier(racine, slug)
    if not isinstance(explication, str) or not explication.strip():
        raise Refus("--explication : ce que la nouvelle trajectoire change pour l'objectif")

    def faire(js, etat):
        if trajectoire_en_attente(js) or validation_en_suspens(js):
            raise Refus("une trajectoire ou une validation est déjà en cours : `trancher` ou `valider --reprendre`")
        ref = reference(js)
        if not ref:
            raise Refus("aucune version validée : le premier plan passe par `valider`")
        plan = brouillon(racine, slug, etat)
        if empreinte(plan) == ref["empreinte"]:
            raise Refus(f"{PLAN} est identique à la v{ref['version']} : rien à trancher")
        e = ecart(ref["plan"], plan)
        finals = {j["id"] for j in plan["jalons"] if j["final"]}
        e["rouverts"] = [k.removeprefix(f"OBJ-{slug}-") for k in _appliquer(deepcopy(etat), plan, d, racine, {})]
        mien = {a["id"]: a["status"] for a in etat["actions"] if _a(a, slug)}
        deps = {a["id"]: {x["action_id"] for x in a.get("dependencies", [])} for a in etat["actions"] if a["id"] in mien}
        gel = {k: mien[k] for k in dependants({aid(slug, x) for x in touches(e, finals)} & set(mien), deps)
               if mien[k] not in tracking.TERMINAL}
        libres = [k for k, s in mien.items() if k not in gel and s not in tracking.TERMINAL]
        entree = {"quoi": "trajectoire_proposee", "version": prochaine_version(js), "empreinte": empreinte(plan),
                  "plan": plan, "ecart": e, "explication": explication.strip(), "suspendus": gel}
        _recalculer(etat, slug, set(gel))
        court = lambda ks: sorted(k.removeprefix(f"OBJ-{slug}-") for k in ks)  # noqa: E731
        return {"version": entree["version"], "ecart": e, "suspendus": court(gel), "libres": court(libres)}, [entree], []
    return _geste(racine, d, aujourd, faire)


def trancher(racine: Path, slug: str, aujourd: date, decision: str, raison: str = "") -> dict:
    d = dossier(racine, slug)

    def faire(js, etat):
        t = trajectoire_en_attente(js)
        if not t:
            raise Refus("aucune trajectoire n'attend de décision")
        tranchee = {"quoi": "trajectoire_tranchee", "version": t["version"], "decision": decision, "raison": raison}
        if decision == "refuser":                   # le suivi d'abord : interrompu, la trajectoire reste à trancher
            for a in etat["actions"]:
                if a["id"] in t["suspendus"] and a["status"] == "en_attente":
                    a["status"] = t["suspendus"][a["id"]]
            _recalculer(etat, slug, set())
            return {"version": t["version"], "decision": decision, "rouverts": []}, [], [tranchee]
        entree = {"quoi": "validation_commencee", "version": t["version"], "empreinte": t["empreinte"], "plan": t["plan"]}
        rouverts, apres = _terminer_validation(js, etat, d, racine, entree)
        # ensemble : jamais une décision sans la validation à terminer
        return {"version": t["version"], "decision": decision, "rouverts": rouverts}, [tranchee, entree], apres
    return _geste(racine, d, aujourd, faire)


def source(racine: Path, slug: str, jid: str, aujourd: date, source_: str, passage: str, objet: str) -> None:
    d = dossier(racine, slug)
    champs = {}
    for nom, v in (("source", source_), ("passage", passage), ("objet", objet)):
        if not isinstance(v, str) or not v.strip():
            raise Refus(f"--{nom} : la source, le passage utile et l'objet concerné")
        champs[nom] = v.strip()

    def controle(js):
        _jalon_ref(js, jid)
        return None, {"quoi": "source", "jalon": jid, **champs}
    _journal_seul(racine, d, aujourd, controle)


def note(racine: Path, slug: str, aujourd: date, projet: str, jalons: list[str], deposee: str | None) -> dict:
    """Une note couvre des jalons : déjà déposée avec les mêmes jalons (même empreinte) ⇒ réutilisée, rien à déposer."""
    d = dossier(racine, slug)
    jalons = sorted(set(jalons))                            # D13 : les mêmes jalons, la même note
    if not jalons:
        raise Refus("--jalons : les jalons que la note couvre")
    projet = projet.strip() if isinstance(projet, str) else ""
    if deposee is not None:
        deposee = deposee.strip()
        if not deposee or any(unicodedata.category(c)[0] == "C" for c in deposee):
            raise Refus("--deposee : le chemin de la note déposée, sur une ligne")
        if deposee.startswith(("/", "~", "\\")) or re.match(r"[A-Za-z]:", deposee):
            raise Refus("--deposee : un chemin relatif à l'instance (« ../produit/_INBOX/… »), jamais absolu")

    def controle(js):
        connus = {x["id"] for x in _etat(racine)["projects"]}
        ref = reference(js)
        if not ref:
            raise Refus("aucune version validée")
        tiers = {j["qui"].removeprefix("tiers:") for j in ref["plan"]["jalons"] if j["qui"].startswith("tiers:")}
        if projet not in connus | tiers:
            raise Refus(f"--projet « {projet} » : un projet du suivi ou un tiers du plan, qui reçoit la note")
        par_id = {j["id"]: j for j in ref["plan"]["jalons"]}
        if inconnus := [x for x in jalons if x not in par_id]:
            raise Refus(f"jalons inconnus de la v{ref['version']} : {inconnus}")
        cle = empreinte([par_id[x] for x in jalons])
        deja = next((x for x in js if x["quoi"] == "note" and x["projet"] == projet and x["empreinte_jalons"] == cle
                     and x["etat"] == "deposee"), None)
        if deposee:
            if deja:
                raise Refus(f"cette note est déjà déposée ({deja['chemin']}, v{deja['version']}) : réutilise-la")
            return {"verdict": "deposee", "chemin": deposee}, {
                "quoi": "note", "projet": projet, "version": ref["version"], "jalons": jalons,
                "empreinte_jalons": cle, "chemin": deposee, "etat": "deposee"}
        if not deja:                                        # Y20 : la note des mêmes jalons à mettre à jour
            avant = next((x for x in reversed(js) if x["quoi"] == "note" and x["projet"] == projet
                          and x["etat"] == "deposee" and sorted(set(x["jalons"])) == jalons), None)
            return {"verdict": "a_deposer", "precedente": avant["chemin"] if avant else None}, None
        dite = any(x["quoi"] == "note" and x["etat"] == "reutilisee" and x["version"] == ref["version"]
                   and x["empreinte_jalons"] == cle and x["projet"] == projet for x in js)
        return {"verdict": "reutilisee", "chemin": deja["chemin"], "depuis": deja["version"]}, None if dite else {
            "quoi": "note", "projet": projet, "version": ref["version"], "jalons": jalons,
            "empreinte_jalons": cle, "chemin": deja["chemin"], "etat": "reutilisee"}
    return _journal_seul(racine, d, aujourd, controle)


def mesure(racine: Path, slug: str, aujourd: date, valeur, source_: str, le: str | None, rc: str | None = None) -> None:
    """Un relevé : d'un critère chiffré, ou d'un résultat clé d'un OKR (`--rc`). Le plan ne porte jamais de valeur
    courante (C-031, comme NeoClast App) : les relevés vivent ici, le dernier fait foi."""
    d = dossier(racine, slug)
    valeur = nombre(valeur, "--valeur")
    if not isinstance(source_, str) or not source_.strip():
        raise Refus("--source : d'où vient la valeur")
    le = date_passee(le or aujourd.isoformat(), "--le (date du relevé)", aujourd)

    def controle(js):
        ref = reference(js)
        return None, vue.releve(ref["plan"]["critere"] if ref else {}, rc) | {"valeur": valeur, "source": source_.strip(), "le": le}
    _journal_seul(racine, d, aujourd, controle)


VIDES = {"a", "au", "aux", "d", "de", "des", "du", "en", "et", "l", "la", "le", "les", "pour", "un", "une"}


def _cle(titre: str) -> str:
    """La clé d'un prolongement : sans accents ni casse ni petits mots (« Export en PDF » = « Export PDF ») ; toute
    écriture garde ses lettres (Y4 : un titre sans lettre latine n'a pas une clé vide)."""
    t = "".join(c for c in unicodedata.normalize("NFKD", titre.casefold()) if not unicodedata.combining(c))
    return "-".join(m for m in re.findall(r"[^\W_]+", t) if m not in VIDES)


def _h(cle: str) -> str:
    """La clé d'un prolongement dont le titre a été effacé : une empreinte, jamais le titre (L2)."""
    return "h:" + empreinte(cle)


def _identite(x: dict) -> str:
    """Ce qui reconnaît un prolongement journalisé : sa clé recalculée, ou l'empreinte posée par `oublier`."""
    return x["id"] if x["id"].startswith("h:") else _cle(x["titre"])


def prolonger(racine: Path, slug: str, aujourd: date, geste: str, titre: str, raison: str = "") -> dict:
    """Une ambition de plus, proposée une à la fois : acceptée, elle ouvre une trajectoire ; refusée, elle n'est plus
    reproposée. L'objectif de départ reste atteignable tel quel."""
    d = dossier(racine, slug)
    if not isinstance(titre, str) or not titre.strip() or not (cle := _cle(titre)):
        raise Refus("--titre : le prolongement, en quelques mots")
    if geste == "refuser" and not (isinstance(raison, str) and raison.strip()):
        raise Refus("--raison : un refus se journalise avec sa raison")       # Y5
    raison = raison.strip() if isinstance(raison, str) else ""
    etat = {"proposer": "propose", "accepter": "accepte", "refuser": "refuse"}[geste]

    def controle(js):
        meme = lambda x: x["quoi"] == "prolongement" and _identite(x) in (cle, _h(cle))   # noqa: E731 — clé recalculée
        vus = [x for x in js if meme(x)]
        dernier = vus[-1]["etat"] if vus else None
        if geste == "proposer":
            if dernier == "refuse":
                raise Refus(f"« {titre} » a été refusé le {vus[-1]['date']} ({vus[-1].get('raison') or 'sans raison'})"
                            " : il ne se repropose pas")
            if dernier in ("propose", "accepte"):
                raise Refus(f"« {titre} » est déjà {'proposé' if dernier == 'propose' else 'accepté'}")
            if any(x["quoi"] == "prolongement" and x["etat"] == "propose"
                   and not any(y["quoi"] == "prolongement" and _identite(y) == _identite(x)
                               and y["etat"] != "propose" for y in js)
                   for x in js):
                raise Refus("un prolongement attend déjà ta réponse : un seul à la fois")
        elif dernier != "propose":
            raise Refus(f"« {titre} » n'est pas une proposition en attente")
        return {"id": cle, "etat": etat}, {"quoi": "prolongement", "id": cle, "titre": titre.strip(), "etat": etat,
                                           "raison": raison}
    return _journal_seul(racine, d, aujourd, controle)


# ── oublier (L2, Q4 = A du 21/11) ───────────────────────────────────────────────────────────────────────────────────

LIBRES = {                                                  # le texte libre de chaque entrée : rien d'autre ne change
    "trajectoire_proposee": ("explication",), "trajectoire_tranchee": ("raison",),
    "detour": ("declencheur", "appris", "reprise"), "preuve": ("observation", "par", "source"),
    "source": ("source", "passage", "objet"), "mesure": ("source",), "prolongement": ("titre", "raison"),
    **objectif_sprint.LIBRES,
}
CRITERE_LIBRE = ("mesure", "source", "qui", "fait_quoi", "ou_on_observe", "preuve_acceptee", "condition")
JALON_LIBRE = ("titre", "preuve_attendue")


def _remplacer_plan(plan, r):
    """Le plan, son texte libre passé par `r` (objectif, critère, titres, preuves attendues) ; ids, rôles,
    dépendances, échéances intacts. Marche sur un plan normalisé comme sur le YAML brut."""
    if not isinstance(plan, dict):
        return plan
    out = deepcopy(plan)
    if isinstance(out.get("objectif"), str):
        out["objectif"] = r(out["objectif"])
    if isinstance(out.get("critere"), dict):
        for c in CRITERE_LIBRE:
            if isinstance(out["critere"].get(c), str):
                out["critere"][c] = r(out["critere"][c])
        if isinstance(out["critere"].get("resultats"), list):
            out["critere"]["resultats"] = [vue.rc_remplace(x, r) for x in out["critere"]["resultats"]]
    for j in out.get("jalons") or []:
        if isinstance(j, dict):
            for c in JALON_LIBRE:
                if isinstance(j.get(c), str):
                    j[c] = r(j[c])
    return out


def _yaml_remplace(texte: str, brut, attendu, r) -> str:
    """Le texte du plan dont le YAML relu vaut `attendu` : remplacé ligne à ligne dans les valeurs (commentaires
    gardés), sinon réécrit d'un bloc."""
    import yaml
    lignes = []
    for l in texte.splitlines(keepends=True):
        m = re.match(r"(\s*(?:-\s+)?[A-Za-z_]+:)(.*)", l, re.S)
        lignes.append(m.group(1) + r(m.group(2)) if m else r(l))
    essai = "".join(lignes)
    try:
        if lire_yaml(essai) == attendu:
            return essai
    except Refus:
        pass
    return yaml.safe_dump(attendu, allow_unicode=True, sort_keys=False)


def _ou(x, rx, chemin: str):
    """Les chemins des textes de `x` où `rx` se trouve encore."""
    if isinstance(x, str):
        if rx.search(x):
            yield chemin
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _ou(v, rx, f"{chemin}.{k}" if chemin else str(k))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _ou(v, rx, f"{chemin}[{i}]")


def _decisions(js: list[dict]) -> tuple:
    """Ce qu'un effacement ne doit jamais changer : versions, attentes, preuve du critère, notes, prolongements."""
    ref = reference(js)
    t, s = trajectoire_en_attente(js), validation_en_suspens(js)
    pc = (tuple(j["id"] for j in ref["plan"]["jalons"] if preuve_du_critere(js, ref["plan"], j["id"]))
          if ref else ())
    notes = []
    for x in js:
        if x["quoi"] == "note":
            plans = [y["plan"] for y in js if y["quoi"] in ("validation_commencee", "trajectoire_proposee")
                     and y["version"] == x["version"]]
            par_id = {j["id"]: j for j in (plans[-1]["jalons"] if plans else [])}
            notes.append(all(i in par_id for i in x["jalons"])
                         and empreinte([par_id[i] for i in x["jalons"]]) == x["empreinte_jalons"])
    prol = [(_identite(x), x["etat"]) for x in js if x["quoi"] == "prolongement"]
    return (ref and ref["version"], ref and ref["empreinte"] == empreinte(ref["plan"]), t and t["version"],
            s and s["version"], pc, notes, len({k for k, _ in prol}), [e for _, e in prol])


def oublier(racine: Path, slug: str, aujourd: date, texte: str, confirme: bool = False) -> dict:
    """Efface un texte (un nom, une phrase) partout où cet objectif l'a recopié : le texte libre du journal (plans
    compris), le plan, les fichiers de `preuves/` et ses jalons actifs du suivi (une archive du suivi ne se réécrit
    pas : elle est dite, comme les fichiers cités hors du dossier). Chaque occurrence devient
    « [effacé le AAAA-MM-JJ] » ; les empreintes qui en dépendent sont recalculées, et rien ne s'écrit si une décision
    (version, attente, preuve du critère, note, prolongement) changerait. Sans `confirme`, rend seulement ce qui
    partirait. Rejouable : une reprise après une panne finit le travail. L'historique git, s'il existe, garde une
    trace : c'est dit, jamais réécrit ici."""
    d = dossier(racine, slug)
    frag = " ".join(texte.split()) if isinstance(texte, str) else ""
    marque = f"[effacé le {aujourd.isoformat()}]"
    if sum(c.isalpha() for c in frag) < 2:
        raise Refus("--texte : le texte à effacer (un nom, une phrase), au moins deux lettres")
    formes = {unicodedata.normalize(f, frag) for f in ("NFC", "NFD")}   # un accent composé ou décomposé
    rx = re.compile("|".join(r"\s+".join(map(re.escape, f.split())) for f in sorted(formes)), re.I)   # espaces, lignes
    if rx.search(marque):
        raise Refus(f"--texte « {frag} » se trouve dans la marque d'effacement elle-même : choisis un texte plus précis")
    r = lambda t: rx.sub(marque, t)                          # noqa: E731
    if not (d / PLAN).is_file():
        raise Refus(f"{d.relative_to(racine)} : aucun objectif à ce nom")

    def faire(js, etat):
        bilan = {"slug": slug, "texte": frag, "marque": marque, "journal": 0, "plan": False, "preuves": [],
                 "suivi": [], "restent": [], "hors": [], "ailleurs": [], "efface": False}
        nouv_js, hashes, libelles = [], {}, {}
        plans = [x["plan"] for x in js if x["quoi"] in ("validation_commencee", "trajectoire_proposee")]
        for pl in plans:
            t_pl = _remplacer_plan(pl, r)
            hashes[empreinte(pl)] = empreinte(t_pl)
            libelles[libelle_critere(pl["critere"])] = libelle_critere(t_pl["critere"])
            par_id, t_id = {j["id"]: j for j in pl["jalons"]}, {j["id"]: j for j in t_pl["jalons"]}
            for x in js:
                if x["quoi"] == "note" and all(i in par_id for i in x["jalons"]):
                    hashes[empreinte([par_id[i] for i in x["jalons"]])] = empreinte([t_id[i] for i in x["jalons"]])
        for x in js:
            y = deepcopy(x)
            if "plan" in y and y["quoi"] in ("validation_commencee", "trajectoire_proposee"):
                y["plan"] = _remplacer_plan(y["plan"], r)
            for c in LIBRES.get(y["quoi"], ()):
                if isinstance(y.get(c), str):
                    y[c] = r(y[c])
            for c in ("empreinte", "empreinte_jalons"):
                if c in y:
                    y[c] = hashes.get(y[c], y[c])
            if y["quoi"] == "preuve" and isinstance(y.get("critere"), str):
                y["critere"] = libelles.get(y["critere"], y["critere"])   # le libellé du plan remplacé, jamais à part
            if y["quoi"] == "prolongement" and y["titre"] != x["titre"]:      # ⭐ : un refus effacé bloque encore
                y["id"] = x["id"] if x["id"].startswith("h:") else _h(_cle(x["titre"]))
            if y["quoi"] == "preuve" and not y["reference"].startswith(f"{DOSSIER}/{slug}/preuves/"):
                bilan["hors"].append(y["reference"])
            if y["quoi"] == "note":
                bilan["hors"].append(y["chemin"])
            bilan["journal"] += y != x
            nouv_js.append(y)
        for x in nouv_js:
            if (faute := _faute(x, slug)) or x["quoi"] not in QUOI:
                raise Refus(f"effacer « {frag} » fausserait le journal ({x['quoi']} : {faute}) — rien n'est effacé")
        if _decisions(nouv_js) != _decisions(js):
            raise Refus(f"effacer « {frag} » changerait une décision de l'objectif (version, attente, preuve du critère,"
                        " note ou prolongement) — rien n'est effacé ; corrige le plan par `trajectoire`")
        texte_plan = (d / PLAN).read_text(encoding="utf-8")
        brut = lire_yaml(texte_plan)
        brut2 = _remplacer_plan(brut, r)
        nouveau_plan = texte_plan
        if brut2 != brut:
            try:
                avant_n = _controler(brut, slug, {x["id"] for x in etat["projects"]})
            except Refus:
                avant_n = None                              # un brouillon en cours : remplacé tel quel
            if avant_n is not None and _controler(brut2, slug, {x["id"] for x in etat["projects"]}) != \
                    _remplacer_plan(avant_n, r):
                raise Refus(f"effacer « {frag} » dans {PLAN} en changerait la structure — rien n'est effacé")
            nouveau_plan = _yaml_remplace(texte_plan, brut, brut2, r)
            bilan["plan"] = True
        preuves = {}
        for f in sorted((d / "preuves").glob("*.md")) if (d / "preuves").is_dir() else []:
            t = f.read_text(encoding="utf-8")
            if rx.search(t):
                preuves[f] = r(t)
        bilan["preuves"] = [str(f.relative_to(racine)) for f in preuves]
        mien = [a for a in etat["actions"] if _a(a, slug)]
        for a in mien:
            avant_a = deepcopy(a)
            for c in ("title", "next_step"):
                if isinstance(a.get(c), str):
                    a[c] = r(a[c])
            for e in a.get("evidence", []):
                if isinstance(e.get("verified_by"), str):
                    e["verified_by"] = r(e["verified_by"])
            if a != avant_a:
                bilan["suivi"].append(a["id"])
        bilan["hors"] += [x["path"] for x in etat.get("archives", [])     # ⭐ : une archive du suivi ne se réécrit
                          if _a(x, slug)]   # jamais (socle) : dite, non touchée
        bilan["restent"] = sorted({*_ou(nouv_js, rx, JOURNAL), *_ou(lire_yaml(nouveau_plan), rx, PLAN),
                                   *_ou(mien, rx, "suivi")})
        bilan["hors"] = sorted(set(bilan["hors"]))
        autres = {g: [x for x in v if not _a(x, slug)] if isinstance(v, list) else v
                  for g, v in etat.items() if g != "actions"} | {"actions": [a for a in etat["actions"] if a not in mien]}
        ailleurs = {*_ou(autres, rx, "suivi")}               # le reste de l'instance qui le recopie : dit, non touché
        for f in [*sorted((racine / "suivi").rglob("*")), racine / "journal/transmissions.md"]:
            if f.is_file() and f.suffix in (".json", ".md") and f.name != tracking.STATE.name \
                    and not str(f.relative_to(racine)).startswith(("suivi/actif.md",)):
                try:
                    if rx.search(f.read_text(encoding="utf-8")):
                        ailleurs.add(str(f.relative_to(racine)))
                except (OSError, UnicodeDecodeError):
                    continue
        bilan["ailleurs"] = sorted(ailleurs)
        if not confirme or not (bilan["journal"] or bilan["plan"] or preuves or bilan["suivi"]):
            raise _Montrer(bilan)                           # rien ne s'écrit : le suivi candidat est jeté
        for f, t in preuves.items():
            tracking.atomic_write(f, t)
        if bilan["plan"]:
            tracking.atomic_write(d / PLAN, nouveau_plan)
        return bilan | {"efface": True}, nouv_js if bilan["journal"] else [], []
    try:
        return _geste(racine, d, aujourd, faire, reecrire=True)
    except _Montrer as m:
        return m.bilan


class _Montrer(Exception):
    """Sortie de `faire` sans rien écrire (aperçu, ou rien à effacer) : le suivi candidat est jeté."""
    def __init__(self, bilan):
        super().__init__("aperçu")
        self.bilan = bilan


# ── le point ────────────────────────────────────────────────────────────────────────────────────────────────────────

def point(racine: Path, slug: str, aujourd: date | None = None) -> dict:
    d = dossier(racine, slug)
    js = journal(d)
    ref = reference(js)
    out = {"slug": slug, "version": ref["version"] if ref else None, "validation_a_terminer": None,
           "trajectoire": None, "verifies": [], "prochain": None, "restant": [], "detours": [], "mesures": [],
           "prolongement_en_attente": None, "atteint": False, "reserve": None, "objectif": None, "critere": None,
           "versions": [], "verrou": verrou(racine)}
    if s := validation_en_suspens(js):
        out["validation_a_terminer"] = {"version": s["version"], "jalons": [j["id"] for j in s["plan"]["jalons"]]}
    if t := trajectoire_en_attente(js):
        out["trajectoire"] = {"version": t["version"], "explication": t["explication"], "ecart": t["ecart"],
                              "suspendus": sorted(k.removeprefix(f"OBJ-{slug}-") for k in t["suspendus"])}
    if not ref:
        return out
    faites = {x["version"] for x in js if x["quoi"] == "validation_terminee"}
    decisions = {x["version"]: x for x in js if x["quoi"] == "trajectoire_tranchee"}
    out["versions"] = [{"version": 1, "explication": "plan validé", "decision": "validée"}] if 1 in faites else []
    out["versions"] += [{"version": x["version"], "explication": x["explication"],
                         "decision": {"accepter": "acceptée", "refuser": "refusée"}.get(
                             decisions.get(x["version"], {}).get("decision"), "à trancher")}
                        for x in js if x["quoi"] == "trajectoire_proposee"]
    plan = ref["plan"]
    out["objectif"], out["critere"] = plan["objectif"], plan["critere"]
    actions = {a["id"]: a for a in _etat(racine)["actions"]}
    sources = {}
    for x in js:
        if x["quoi"] == "source":
            sources.setdefault(x["jalon"], []).append({c: x[c] for c in ("source", "passage", "objet")})
    for j in plan["jalons"]:
        a = actions.get(aid(slug, j["id"]), {})
        ligne = {"id": j["id"], "titre": j["titre"], "qui": j["qui"], "statut": a.get("status", "absent"),
                 "preuves": [p["reference"] for p in a.get("evidence", [])], "sources": sources.get(j["id"], [])}
        if ligne["statut"] == "terminee":
            out["verifies"].append(ligne)
        elif ligne["statut"] != "abandonnee":
            out["restant"].append(ligne)
            if out["prochain"] is None and ligne["statut"] in ("prete", "en_cours"):
                out["prochain"] = ligne
    for j in plan["jalons"]:
        if j["final"] and (pc := atteint(js, plan, j["id"], actions.get(aid(slug, j["id"])))):
            out["atteint"], out["reserve"] = True, pc.get("reserve")
    out["detours"] = [{c: x[c] for c in ("date", "declencheur", "appris", "reprise", "change_plan")}
                      for x in js if x["quoi"] == "detour"][-3:]
    out["mesures"] = [{c: x[c] for c in ("le", "valeur", "source", "rc") if c in x} for x in js if x["quoi"] == "mesure"]
    out["ancre"], out["critere"] = plan.get("ancre"), plan["critere"]
    out["sprint"] = objectif_sprint.ligne(js, aujourd or tracking.paris_today())
    attente = [x for x in js if x["quoi"] == "prolongement"]
    derniers = {_identite(x): x for x in attente}          # la clé que `prolonger` recalcule
    out["prolongement_en_attente"] = next((x["titre"] for x in derniers.values() if x["etat"] == "propose"), None)
    return out


# ── done ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    blocages, reserves = [], []
    atteints = verifies = 0
    actions = {a["id"]: a for a in _etat(racine)["actions"]} if objectifs(racine) else {}
    for slug in objectifs(racine):
        try:                                                # D4 : un dossier ou un journal faussé bloque, sans trace
            js = journal(dossier(racine, slug))
        except Refus as e:
            blocages.append(f"{slug} : {e}")
            continue
        ref = reference(js)
        if validation_en_suspens(js):
            reserves.append(f"{slug} : validation interrompue (`objectif valider {slug} --reprendre`)")
        if trajectoire_en_attente(js):
            reserves.append(f"{slug} : une trajectoire attend la décision de l'utilisateur")
        if not ref:
            reserves.append(f"{slug} : plan pas encore validé")
            continue
        for j in ref["plan"]["jalons"]:
            a = actions.get(aid(slug, j["id"]))
            if a is None:
                blocages.append(f"{slug} : {j['id']} validé mais absent du suivi")
                continue
            verifies += a["status"] == "terminee"
            if j["final"] and a["status"] == "terminee":
                pc = atteint(js, ref["plan"], j["id"], a)
                if pc is None:
                    blocages.append(f"{slug} : objectif clos sans preuve du critère qui fait foi (v{ref['version']}) "
                                    f"(`objectif prouver {slug} {j['id']}`)")
                else:
                    atteints += 1
                    if pc.get("reserve"):
                        reserves.append(f"{slug} : atteint — {pc['reserve']}")
    return blocages, reserves, {"objectifs": len(objectifs(racine)), "atteints": atteints, "jalons_verifies": verifies}


# ── ligne de commande ───────────────────────────────────────────────────────────────────────────────────────────────

def _sortie(a, donnees, texte: str) -> int:
    print(json.dumps(donnees, ensure_ascii=False, indent=1) if a.json else texte)
    return 0


AIDE = {"--rc": "mesure : le résultat clé relevé (RC-<nom>), pour un OKR",
        "--par": "qui a fait le geste ou le test : un rôle (« un entraîneur du club »), jamais un nom (L1)",
        "--texte": "oublier : le texte à effacer (un nom, une phrase)"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["nouveau", "controler", "valider", "point", "prouver", "detour",
                                                 "trajectoire", "trancher", "source", "note", "mesure", "prolonger",
                                                 "oublier", "page", "lien", "sprint", "carnet", "clore", "strategie"])
    p.add_argument("slug", nargs="?")
    p.add_argument("cible", nargs="?", help="prouver, source : le jalon · trancher : accepter|refuser · "
                                            "prolonger : proposer|accepter|refuser · lien : l'adresse · sprint : ouvrir|clore · "
                                            "carnet : noter|garder|laisser")
    for o in ("--projet", "--objectif", "--observation", "--reference", "--par", "--le", "--source", "--passage",
              "--objet", "--declencheur", "--appris", "--reprise", "--explication", "--raison", "--titre", "--jalons",
              "--deposee", "--texte", "--rc", "--but", "--semaines", "--verdict", "--sujet", "--ou", "--phrase", "--focus"):
        p.add_argument(o, help=AIDE.get(o))
    p.add_argument("--valeur", type=float)
    p.add_argument("--etape", action="store_true")
    p.add_argument("--change-plan", action="store_true")
    p.add_argument("--reprendre", action="store_true")
    p.add_argument("--oui", action="store_true", help="oublier : effacer pour de bon (sans : montrer ce qui partirait)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--lien", action="store_true", help="page : la version à publier en lien privé")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    try:
        try:
            aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
        except ValueError:
            raise Refus(f"--date {a.date!r} : une date AAAA-MM-JJ")
        if a.action and not a.slug:
            raise Refus(f"{a.action} attend le nom de l'objectif")
        if a.action in ("page", "lien", "strategie", "sprint", "carnet", "clore"):   # les frères du paquet
            import objectif_page
            return (objectif_page if a.action in ("page", "lien", "strategie") else objectif_sprint).geste(racine, a, aujourd)
        if a.action == "nouveau":
            if not a.projet or not a.objectif:
                raise Refus("nouveau attend --projet et --objectif")
            return _sortie(a, {"plan": str(nouveau(racine, a.slug, a.projet, a.objectif))},
                           f"✅ plan créé : {DOSSIER}/{a.slug}/{PLAN} — à remplir, puis `objectif controler {a.slug}`")
        if a.action == "controler":
            plan = brouillon(racine, a.slug, _etat(racine))
            return _sortie(a, plan, f"✅ plan conforme : {len(plan['jalons'])} jalons, critère {plan['critere']['forme']}"
                                    f" — à faire valider par l'utilisateur, puis `objectif valider {a.slug}`" + vue.scan_avant(plan))
        if a.action == "valider":
            r = valider(racine, a.slug, aujourd, a.reprendre)
            return _sortie(a, r, f"✅ v{r['version']} validée{' (reprise, sans doublon)' if r['reprise'] else ''} : "
                                 f"jalons inscrits au suivi")
        if a.action == "point":
            x = point(racine, a.slug)
            return _sortie(a, x, resume(x) if a.resume else ecran(x).rstrip("\n"))
        if a.action == "prouver":
            if not a.cible:
                raise Refus("prouver attend le jalon")
            r = prouver(racine, a.slug, a.cible, aujourd, observation=a.observation, reference_=a.reference, par=a.par,
                        etape=a.etape, le=a.le, valeur=a.valeur, source=a.source)
            return _sortie(a, r, f"✅ {a.cible} : preuve {r['kind']} posée ({r['reference']})"
                                 + (" — objectif atteint" if r["final"] else ""))
        if a.action == "detour":
            detour(racine, a.slug, aujourd, a.declencheur, a.appris, a.reprise, a.change_plan)
            return _sortie(a, {"ok": True}, "✅ détour noté" + (" — propose une trajectoire (`objectif trajectoire`)"
                                                               if a.change_plan else " — on reprend"))
        if a.action == "trajectoire":
            r = trajectoire(racine, a.slug, aujourd, a.explication)
            return _sortie(a, r, f"⚖️ v{r['version']} proposée — suspendus : {', '.join(r['suspendus']) or 'aucun'} ; "
                                 f"libres : {len(r['libres'])} — à trancher par l'utilisateur")
        if a.action == "trancher":
            if a.cible not in ("accepter", "refuser"):
                raise Refus("trancher accepter|refuser")
            r = trancher(racine, a.slug, aujourd, a.cible, a.raison or "")
            return _sortie(a, r, f"✅ v{r['version']} {'acceptée' if a.cible == 'accepter' else 'refusée'}"
                                 + (f" — rouverts : {', '.join(r['rouverts'])}" if r["rouverts"] else ""))
        if a.action == "source":
            if not a.cible:
                raise Refus("source attend le jalon")
            source(racine, a.slug, a.cible, aujourd, a.source, a.passage, a.objet)
            return _sortie(a, {"ok": True}, f"✅ source rattachée à {a.cible}")
        if a.action == "note":
            jalons = [x.strip() for x in (a.jalons or "").split(",") if x.strip()]
            r = note(racine, a.slug, aujourd, a.projet or "", jalons, a.deposee)
            txt = {"reutilisee": f"♻️ note réutilisée : {r.get('chemin')} (déposée en v{r.get('depuis')}) — rien à déposer",
                   "a_deposer": "📮 à déposer : `/transmettre` sur l'accord de l'utilisateur (un brouillon s'il n'y a "
                                "pas de dépôt), puis `--deposee <chemin>`"
                                + (f" — elle remplace {r['precedente']} (mêmes jalons, plan changé)"
                                   if r.get("precedente") else ""),
                   "deposee": f"✅ note journalisée : {r.get('chemin')}"}[r["verdict"]]
            return _sortie(a, r, txt)
        if a.action == "mesure":
            mesure(racine, a.slug, aujourd, a.valeur, a.source, a.le, a.rc)
            return _sortie(a, {"ok": True}, "✅ relevé noté")
        if a.action == "oublier":
            r = oublier(racine, a.slug, aujourd, a.texte or "", a.oui)
            return _sortie(a, r, dire_oubli(r))
        if a.action == "prolonger":
            if a.cible not in ("proposer", "accepter", "refuser"):
                raise Refus("prolonger proposer|accepter|refuser")
            r = prolonger(racine, a.slug, aujourd, a.cible, a.titre, a.raison or "")
            dit = {"propose": "proposé — à toi de l'accepter ou de le refuser", "accepte": "accepté — le plan modifié "
                   "passe par `trajectoire`", "refuse": "refusé — il ne sera plus reproposé"}[r["etat"]]
            return _sortie(a, r, f"✅ « {a.titre} » {dit}")
    except (Refus, tracking.Invalid, OSError) as e:
        print(f"⛔ {e}")
        return 1
    points, fautes = [], []                             # D4 : un objectif illisible se dit, les autres s'affichent
    for s in objectifs(racine):
        try:
            points.append(point(racine, s))
        except (Refus, tracking.Invalid, OSError) as e:
            fautes.append({"slug": s, "erreur": str(e)})
    if a.json:
        print(json.dumps(points + fautes, ensure_ascii=False, indent=1))
    else:
        lignes = [x for x in (resume(p_) for p_ in points) if x] if a.resume else [ecran(p_) for p_ in points]
        lignes += [f"⛔ {f['slug']} : {f['erreur']}" for f in fautes]
        if lignes or not a.resume:
            print("\n".join(lignes) if lignes else "Aucun objectif (`objectif nouveau <slug> …`).")
    return 1 if fautes else 0


if __name__ == "__main__":
    sys.exit(main())
