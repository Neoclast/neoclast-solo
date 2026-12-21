#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo relance` — chaque échéance due reçoit une issue, écrite par la CLI (spec migration/05-relance.md).

  ① solo relance                       les lignes dues (même calcul que `_vues/relances-du-jour.md`), avec leur âge,
                                       leurs reports, leur blocage et l'issue proposée par la règle ; sans LLM
  ② l'utilisateur tranche par lots de 5  une issue par ligne : relancer · attendre · clore · bloquer
  ③ plume rédige les relances du lot   échange `relance-N` `brouillon` (+ brouillon Gmail si le canal est un e-mail)
  ④ solo relance --issues f.yml        la CLI écrit les fiches (échéance, étape, ligne datée dans le corps) et etat.json
  ⑤ solo done relance                  refuse s'il reste une ligne due (scripts/done.py)

Format d'un fichier d'issues : `--aide-issues`. Chaque issue laisse une ligne datée dans le corps de l'opportunité :
`- AAAA-MM-JJ /follow-up : <issue> → <cible> · <raison> [etape: <étape>]` ; c'est elle que `done relance` relit et
qui compte les reports (anti-passoire, Q2 A). Aucun envoi : l'utilisateur envoie, puis `/sent`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

CONFIG = Path("config/relances.yml")
ISSUES = ("relancer", "attendre", "clore", "bloquer")
SUCCES = {"gagne", "acceptee", "reference"}            # clore sur un succès → action `terminee`, sinon `abandonnee`
LIGNE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) /follow-up : (relancer|attendre|clore|bloquer) → (\S+) · (.*?)"
                   r"(?: \[etape: (\w+)\])?( \[assumé\])?\s*$", re.M)
AIDE_ISSUES = """Fichier d'issues (YAML), une entrée par ligne due :
- fiche: 70-organisations/<slug>/<opportunité>.md
  issue: attendre            # date > aujourd'hui et raison obligatoires ; prochaine_action facultative
  date: AAAA-MM-JJ
  raison: "le recruteur a dit fin novembre"
- fiche: …
  issue: relancer            # échange relance-N en brouillon, relié à l'opportunité (créé par plume)
  echange: 70-organisations/<slug>/echanges/AAAAMMJJ_relance-1.md
- fiche: …
  issue: clore               # étape terminale de la posture, raison obligatoire
  etape: perdu
  raison: "sans réponse après la relance-2"
- fiche: …
  issue: bloquer             # action dont elle dépend (nommée par l'utilisateur, jamais déduite), date de revue, raison
  action: ACT-OFFRE-ATELIERS
  date: AAAA-MM-JJ
  raison: "le contenu d'abord"
"""


class Refus(ValueError):
    pass


# ─────────────────────────────── lecture ───────────────────────────────

def charger(racine: Path) -> dict:
    return yaml.safe_load((racine / CONFIG).read_text(encoding="utf-8"))


# La relance est une stratégie (le fondateur, 20/12/2026 : « c'est pas relancer oui ou non, c'est relancer dans quel cas,
# sur quel scénario, avec quel canal »). Une règle vit dans la stratégie active (`relances:` de 60-strategie/<slug>.md),
# une ligne par règle : « <scénario> <canal> [<cas>…] : relance J+7 J+14 » ou « … : point J+10 ». `*` vaut tout.
SCENARIOS = ("emploi", "clients", "missions")
REGLE = re.compile(r"(emploi|clients|missions|\*) ([a-z0-9-]+|\*)((?: [a-z0-9_-]+)*) : (relance(?: J\+\d{1,3}){1,3}|point J\+\d{1,3})")


def lire_regle(texte: str) -> dict | None:
    m = REGLE.fullmatch(str(texte).strip())
    if not m:
        return None
    alors, *jours = m[4].split()
    return {"scenario": m[1], "canal": m[2], "cas": set(m[3].split()), "alors": alors,
            "delais": [int(j[2:]) for j in jours], "texte": str(texte).strip()}


def regles(racine: Path) -> list[tuple[str, dict]]:
    """(stratégie, règle) des stratégies actives, dans l'ordre des fichiers ; une ligne illisible est ignorée ici (le
    contrôle des fiches la refuse à l'écriture)."""
    out = []
    for rel, fm in fiches.fiches(racine):
        if fm.get("type") == "strategie" and fm.get("statut") == "active":
            out += [(Path(rel).stem, r) for t in (fm.get("relances") or []) if (r := lire_regle(t))]
    return out


def decider(racine: Path, conf: dict, scenario: str, canal: str, cas: set[str] | None = None,
            genre: str = "organisme") -> dict:
    """{alors: relance|point, delais, pourquoi} pour un envoi. La règle de stratégie la plus précise gagne (scénario,
    canal, puis chaque cas nommé) ; sans règle, l'ancien réglage de config/relances.yml (`sans_relance`, les délais)."""
    cas = set(cas or ())
    vues = [(int(r["scenario"] != "*") + int(r["canal"] != "*") + len(r["cas"]), -i, s, r)
            for i, (s, r) in enumerate(regles(racine))
            if r["scenario"] in (scenario, "*") and r["canal"] in (canal, "*") and r["cas"] <= cas]
    if vues:
        _, _, s, r = max(vues, key=lambda v: v[:2])
        return {"alors": r["alors"], "delais": r["delais"], "pourquoi": f"stratégie {s} : « {r['texte']} »"}
    d1 = (conf.get("delais") or {}).get(genre, 7)
    if mode(conf, canal, next(iter(cas & set(conf.get("sans_relance_sauf") or [])), "")) == "point":
        return {"alors": "point", "delais": [d1], "pourquoi": f"config/relances.yml : `sans_relance` ({canal})"}
    d2 = (conf.get("relance_2") or {}).get(genre)
    return {"alors": "relance", "delais": [d1] + ([d2] if d2 else []), "pourquoi": "config/relances.yml : les délais par défaut"}


def mode(conf: dict, canal: str, categorie: str = "") -> str:
    """« relance » ou « point » pour un envoi (C-075 F, C-080 E) : un canal de `sans_relance` reçoit un point, sauf
    l'organisme dont la catégorie est dans `sans_relance_sauf` (ex. une école ou un organisme de formation)."""
    if canal not in (conf.get("sans_relance") or []):
        return "relance"
    return "relance" if categorie and categorie in (conf.get("sans_relance_sauf") or []) else "point"


def lire_etat(racine: Path) -> dict:
    return json.loads((racine / "suivi/etat.json").read_text(encoding="utf-8"))


def actions_de(etat: dict, rel: str) -> list[dict]:
    """Actions non terminales d'`etat.json` dont `fiche:` est ce fichier, bloquées comprises (≠ fiches.actions_vivantes)."""
    return [a for a in etat.get("actions", []) if a.get("fiche") == rel and a.get("status") not in tracking.TERMINAL]


def lignes(corps: str) -> list[dict]:
    return [{"date": m[1], "issue": m[2], "cible": m[3], "raison": m[4], "etape": m[5], "assume": bool(m[6])}
            for m in LIGNE.finditer(corps)]


def _stem(lien) -> str:
    return str(lien or "").strip('"').strip("[]")


def lies(par: dict, rel: str) -> list[tuple[str, dict]]:
    """Échanges et réunions reliés à l'opportunité (`opportunite: [[<nom du fichier>]]`)."""
    nom = Path(rel).stem
    return [(r, fm) for typ in ("echange", "reunion") for r, fm in par.get(typ, []) if _stem(fm.get("opportunite")) == nom]


def date_de(fm: dict) -> str:
    return str(fm.get("envoye_le") or fm.get("date") or fm.get("cree") or "")[:10]


def fait_nouveau(fm: dict, corps: str, liees: list[tuple[str, dict]]) -> bool:
    """Depuis le dernier « attendre » : l'étape a changé, ou un échange / une réunion daté d'après est relié."""
    att = [l for l in lignes(corps) if l["issue"] == "attendre"]
    if not att:
        return True
    d = att[-1]
    return bool(d["etape"] and d["etape"] != fm.get("etape")) or any(date_de(x) > d["date"] for _, x in liees)


def reports(corps: str) -> int:
    """« attendre » consécutifs en fin de journal (un relancer, un bloquer remettent à zéro)."""
    n = 0
    for l in reversed(lignes(corps)):
        if l["issue"] != "attendre":
            break
        n += 1
    return n


def relances_sans_fiche(racine: Path, rel: str) -> list[str]:
    """Relances d'avant la migration sans frontmatter dans `echanges/` de l'organisation : invisibles au compte
    (ex. : relance-1 envoyée, échange encore brouillon). Tant qu'il en reste, « relancer » est refusé : pas de relance en double."""
    d = (racine / rel).parent / "echanges"
    sortie = []
    for p in sorted(d.glob("*_relance-*.md")) if d.is_dir() else []:
        try:
            fiches.lire(p)
        except fiches.Refus:
            sortie.append(str(p.relative_to(racine)))
    return sortie


def relances_envoyees(liees: list[tuple[str, dict]]) -> int:
    return sum(1 for _, x in liees if str(x.get("type_echange", "")).startswith("relance-") and x.get("statut") == "envoye")


def tout(racine: Path) -> tuple[list, dict]:
    t = list(fiches.fiches(racine))
    par: dict = {}
    for rel, fm in t:
        par.setdefault(fm["type"], []).append((rel, fm))
    return t, par


def proposer(cfg: dict, fm: dict, corps: str, liees: list, bloquee: list[str], aujourd: date) -> str:
    if bloquee:
        return f"bloquer (déjà : {', '.join(bloquee)})"
    if "Fixer l" in str(fm.get("prochaine_action") or ""):
        return "à trancher (héritée de la migration)"
    n = relances_envoyees(liees)
    brouillon = [r for r, x in liees if str(x.get("type_echange", "")).startswith("relance-") and x.get("statut") == "brouillon"]
    envoyes = [date_de(x) for _, x in liees if x.get("statut") == "envoye" and x.get("type_echange") != "remerciement"]
    p = "attendre"
    if n >= 2 or (n == 1 and cfg["relance_2"]["offre"] is None):
        p = "clore"
    elif brouillon:
        p = f"relancer (brouillon prêt : {brouillon[0]})"
    elif envoyes and (aujourd - date.fromisoformat(max(envoyes))).days >= (
            cfg["delais"]["offre"] if n == 0 else cfg["relance_2"]["offre"]):
        p = f"relancer (relance-{n + 1})"
    if p == "attendre" and reports(corps) >= cfg["reports_sans_fait"] and not fait_nouveau(fm, corps, liees):
        p = "relancer ou clore (report signalé)"
    return p


def dues(racine: Path, aujourd: date) -> list[dict]:
    """Les lignes dues ≤ aujourd'hui, exactement celles de `fiches.relances` (vue relances-du-jour)."""
    cfg, etat = charger(racine), lire_etat(racine)
    _, par = tout(racine)
    sortie = []
    for du, quoi, rel, texte in sorted(fiches.relances(par, fiches.actions_vivantes(racine), aujourd.isoformat())):
        fm, corps = fiches.lire(racine / rel)
        opp = rel if fm.get("type") == "opportunite" else None
        if opp is None and fm.get("opportunite"):
            opp = next((r for r, x in par.get("opportunite", []) if Path(r).stem == _stem(fm["opportunite"])), None)
        ofm, ocorps = fiches.lire(racine / opp) if opp else (fm, corps)
        liees = lies(par, opp) if opp else []
        bloquee = [a["id"] for a in actions_de(etat, opp or rel) if a.get("status") == "bloquee"]
        prop = proposer(cfg, ofm, ocorps, liees, bloquee, aujourd)
        if (anciennes := relances_sans_fiche(racine, opp or rel)):
            prop += f" · ⚠️ relance d'avant la migration sans fiche : {anciennes[0]}"
        sortie.append({"du": du, "age": (aujourd - date.fromisoformat(du)).days, "fiche": opp or rel, "quoi": quoi,
                       "texte": texte, "reports": reports(ocorps), "bloquee": bloquee, "proposition": prop})
    return sortie


def organismes_bloques(racine: Path) -> tuple[int, str | None]:
    """(organismes contactés, action qui les bloque si elle est `bloquee`) : affichés, jamais relancés (Q1 A)."""
    cfg, etat = charger(racine), lire_etat(racine)
    _, par = tout(racine)
    n = sum(1 for _, fm in par.get("organisation", []) if fm.get("etape_prospection") == "contacte")
    act = next((a for a in etat.get("actions", []) if a["id"] == cfg.get("organismes_bloques_par")), None)
    return n, (act["id"] if act and act.get("status") == "bloquee" else None)


# ─────────────────────────────── écriture ───────────────────────────────

def _terminales(racine: Path, posture: str) -> set[str]:
    _, types = fiches.charger_schema(racine)
    t = types["opportunite"]
    return set(t["champs"]["etape"]["valeurs_par_posture"].get(posture, [])) & set(t["etapes_terminales"])


def _date_future(e: dict, aujourd: date) -> str:
    d = str(e.get("date") or "")
    if not fiches.DATE.match(d) or d <= aujourd.isoformat():
        raise Refus(f"{e['fiche']} : {e['issue']} exige une date postérieure à aujourd'hui (reçu {d or 'rien'})")
    return d


def _raison(e: dict) -> str:
    r = str(e.get("raison") or "").strip().replace("\n", " ")
    if not r:
        raise Refus(f"{e['fiche']} : {e['issue']} sans raison écrite")
    return r


def preparer(racine: Path, issues: list[dict], aujourd: date, assume: set[str]) -> tuple[list, dict]:
    """Tout contrôler avant d'écrire : (écritures de fiches, état candidat). Le moindre refus = rien n'est écrit."""
    cfg, etat = charger(racine), lire_etat(racine)
    candidat = deepcopy(etat)
    _, par = tout(racine)
    j = aujourd.isoformat()
    ecritures, vues = [], set()
    for e in issues:
        rel = str(e.get("fiche") or "")
        if e.get("issue") not in ISSUES:
            raise Refus(f"{rel or '?'} : issue inconnue {e.get('issue')!r} ({' · '.join(ISSUES)})")
        if rel in vues:
            raise Refus(f"{rel} : deux issues pour la même fiche")
        vues.add(rel)
        if not (racine / rel).is_file():
            raise Refus(f"{rel} : fiche introuvable")
        fm, corps = fiches.lire(racine / rel)
        if fm.get("type") != "opportunite" or fm.get("statut") != "ouverte":
            raise Refus(f"{rel} : pas une opportunité ouverte")
        liees = lies(par, rel)
        acts = [a for a in candidat["actions"] if a.get("fiche") == rel and a.get("status") not in tracking.TERMINAL]
        etp = f" [etape: {fm.get('etape')}]"
        i = e["issue"]
        if i in ("attendre", "relancer") and not acts:
            raise Refus(f"{rel} : {i} exige une action vivante d'etat.json avec `fiche:` = cette opportunité "
                        f"(sinon l'échéance n'est revue par personne) — l'ajouter (`{instance.commande()} add`) ou clore")
        if i == "attendre":
            d, r = _date_future(e, aujourd), _raison(e)
            signale = reports(corps) >= cfg["reports_sans_fait"] and not fait_nouveau(fm, corps, liees)
            if signale and rel not in assume:
                raise Refus(f"{rel} : {reports(corps) + 1}e « attendre » sans fait nouveau (ni étape changée, ni échange "
                            f"ou réunion daté d'après) — relancer, clore, ou `--assume {rel}` tapé par {instance.prenom()}")
            champs = {"echeance": d, "prochaine_action": e.get("prochaine_action") or f"Attendre : {r}"}
            ligne = f"- {j} /follow-up : attendre → {d} · {r}{etp}" + (" [assumé]" if signale else "")
            for a in acts:
                a["review"] = {**a.get("review", {}), "date": d}
        elif i == "relancer":
            if any(a.get("status") == "bloquee" for a in acts):
                raise Refus(f"{rel} : action bloquée ({', '.join(a['id'] for a in acts if a.get('status') == 'bloquee')}) — "
                            "jamais de relance avant que sa dépendance soit levée")
            if (anciennes := relances_sans_fiche(racine, rel)):
                raise Refus(f"{rel} : relance d'avant la migration sans frontmatter ({', '.join(anciennes)}) — la passer "
                            "en fiche d'échange (`fiche new echange`, statut envoye) avant d'en compter une nouvelle")
            ech = str(e.get("echange") or "")
            efm = next((x for r, x in liees if r == ech), None)
            if efm is None:
                raise Refus(f"{rel} : relancer exige `echange:` = un échange relié à cette opportunité (reçu {ech or 'rien'})")
            n = relances_envoyees(liees) + 1
            if efm.get("type_echange") != f"relance-{n}" or efm.get("statut") != "brouillon":
                raise Refus(f"{ech} : attendu un relance-{n} en brouillon (lu : {efm.get('type_echange')} {efm.get('statut')})")
            if n == 2 and cfg["relance_2"]["offre"] is None:
                raise Refus(f"{rel} : pas de relance-2 (config/relances.yml) — clore")
            d = (aujourd + timedelta(days=cfg["delai_envoi_brouillon"])).isoformat()
            champs = {"echeance": d, "prochaine_action": f"Envoyer la relance-{n} (brouillon prêt), puis /sent"}
            ligne = f"- {j} /follow-up : relancer → {ech} · relance-{n}{etp}"
            for a in acts:
                a["review"] = {**a.get("review", {}), "date": d}
        elif i == "clore":
            r, etape = _raison(e), str(e.get("etape") or "")
            permises = _terminales(racine, fm.get("posture"))
            if etape not in permises:
                raise Refus(f"{rel} : clore exige `etape:` terminale de la posture {fm.get('posture')} ({' · '.join(sorted(permises))})")
            champs = {"etape": etape}
            ligne = f"- {j} /follow-up : clore → {etape} · {r}{etp}"
            for a in acts:
                a["status"] = "terminee" if etape in SUCCES else "abandonnee"
                a["next_step"] = f"Close par /follow-up le {j} ({etape}) : {r}"
                a["evidence"] = a.get("evidence", []) + [{"kind": "cloture_relance", "reference": rel,
                                                          "verified_at": j, "verified_by": f"{instance.commande()} relance"}]
        else:   # bloquer
            d, r, dep = _date_future(e, aujourd), _raison(e), str(e.get("action") or "")
            if not any(a["id"] == dep for a in candidat["actions"]):
                raise Refus(f"{rel} : bloquer exige `action:` = une action d'etat.json (reçu {dep or 'rien'})")
            if not acts:
                raise Refus(f"{rel} : aucune action d'etat.json avec `fiche:` = cette opportunité, où écrire la dépendance")
            champs = {"echeance": d, "prochaine_action": f"Bloquée par {dep} : {r}"}
            ligne = f"- {j} /follow-up : bloquer → {dep} · {r}{etp}"
            for a in acts:
                a["status"] = "bloquee"
                if dep not in [x.get("action_id") for x in a.get("dependencies", [])]:
                    a["dependencies"] = a.get("dependencies", []) + [{"action_id": dep}]
                a["review"] = {**a.get("review", {}), "date": d}
        ecritures.append((rel, champs, ligne))
    erreurs = [x for x in tracking.check(candidat, racine, views=False) if not x.startswith("Note non indexée :")]
    if erreurs:    # mêmes contrôles que tracking.save : il ne peut plus refuser après l'écriture des fiches
        raise Refus("etat.json refusé : " + " · ".join(erreurs))
    return ecritures, candidat


def appliquer(racine: Path, issues: list[dict], aujourd: date, assume: set[str] = frozenset()) -> list[str]:
    j = aujourd.isoformat()
    with tracking.writer(racine):                 # un seul verrou pour les fiches et etat.json
        ecritures, candidat = preparer(racine, issues, aujourd, assume)
        for rel, champs, ligne in ecritures:      # fiches d'abord ; chaque écriture repasse le schéma
            fm, corps = fiches.lire(racine / rel)
            ajout = ligne if "## Relances" in corps else "## Relances\n\n" + ligne
            fiches.modifier(racine, rel, champs, j, ajout=ajout)
        if candidat != lire_etat(racine):
            tracking.save(racine, candidat, aujourd)
    return [l for _, _, l in ecritures]


# ─────────────────────────────── contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done relance` (spec § 6) : (blocages, réserves, chiffres)."""
    sys.path.insert(0, str(ROOT / "socle"))
    import lint
    cfg, etat = charger(racine), lire_etat(racine)
    blocages, reserves = [], []
    for d in dues(racine, aujourd):
        blocages.append(f"DUE        {d['du']} · {d['fiche']} · sans issue aujourd'hui (proposé : {d['proposition']})")
    _, par = tout(racine)
    j, compte = aujourd.isoformat(), {i: 0 for i in ISSUES}
    cfg_lint = None
    for rel, fm in par.get("opportunite", []):
        _, corps = fiches.lire(racine / rel)
        du_jour = [l for l in lignes(corps) if l["date"] == j]
        for l in du_jour:
            compte[l["issue"]] += 1
            if not l["raison"].strip():
                blocages.append(f"RAISON     {rel} : {l['issue']} sans raison")
            if l["issue"] == "relancer":
                if any(a.get("status") == "bloquee" for a in actions_de(etat, rel)):
                    blocages.append(f"BLOQUÉE    {rel} : relance sur une fiche dont l'action est bloquée")
                p = racine / l["cible"]
                if not p.is_file():
                    blocages.append(f"ÉCHANGE    {rel} : {l['cible']} introuvable")
                    continue
                efm, _ = fiches.lire(p)
                if str(efm.get("canal", "")).startswith("email_") and efm.get("statut") == "brouillon":
                    if not efm.get("brouillon_gmail"):
                        blocages.append(f"GMAIL      {l['cible']} : relance par e-mail sans `brouillon_gmail` (brouillon dans le fil)")
                    else:
                        cfg_lint = cfg_lint or lint.charger(racine)
                        r = lint.verifier(racine, p, cfg_lint, aujourd)
                        if r["echecs"]:
                            blocages.append(f"LINT       {l['cible']} : " + ", ".join(r["lint"]))
        att = [l for l in lignes(corps) if l["issue"] == "attendre"]
        if reports(corps) > cfg["reports_sans_fait"] and att[-1]["date"] == j and not att[-1]["assume"]:
            # deux « attendre » consécutifs : le dernier aurait dû être assumé s'il n'y avait pas de fait nouveau
            prec = att[-2]
            liees = lies(par, rel)
            if not ((prec["etape"] and prec["etape"] != att[-1]["etape"]) or any(prec["date"] < date_de(x) <= j for _, x in liees)):
                blocages.append(f"REPORT     {rel} : « attendre » répété sans fait nouveau ni [assumé]")
    n_org, bloque_par = organismes_bloques(racine)
    if n_org and bloque_par:
        reserves.append(f"{n_org} organismes contactés bloqués par {bloque_par} (jamais relancés avant)")
    return blocages, reserves, compte


# ─────────────────────────────── CLI ───────────────────────────────

def ecran(lignes_dues: list[dict], racine: Path, aujourd: date) -> str:
    n_org, bloque_par = organismes_bloques(racine)
    herit = sum(1 for d in lignes_dues if d["proposition"].startswith("à trancher"))
    out = [f"🔁 RELANCE — {aujourd:%d/%m/%Y}",
           f"📋 DUES      {len(lignes_dues)}" + (f" · {herit} héritées « Fixer l'échéance »" if herit else "")]
    if n_org and bloque_par:
        out.append(f"⛔ BLOQUÉES  {n_org} organismes ({bloque_par}) — jamais relancés avant")
    out.append("")
    out.append("| # | Dû le | Âge | Fiche | Reports | Proposé |")
    out.append("|---|---|---|---|---|---|")
    for k, d in enumerate(lignes_dues, 1):
        out.append(f"| {k} | {d['du']} | {d['age']} j | {d['quoi'][:70]} · `{d['fiche']}` | {d['reports']} | {d['proposition']} |")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="④ : fichier d'issues (YAML, `--aide-issues`)")
    p.add_argument("--assume", action="append", default=[], help="fiche dont l'utilisateur assume un nouveau report sans fait nouveau")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    p.add_argument("--canal", help="/sent ③ : relance ou point, et ses délais, pour cet envoi (règles de la stratégie)")
    p.add_argument("--scenario", choices=SCENARIOS, default="clients")
    p.add_argument("--cas", action="append", default=[], help="ce qui distingue l'envoi : une catégorie, contact, sans-contact")
    p.add_argument("--genre", choices=["organisme", "offre"], default="organisme")
    p.add_argument("--categorie", default="", help="(ancien nom de --cas)")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    if a.canal:
        d = decider(racine, charger(racine), a.scenario, a.canal, {c for c in [*a.cas, a.categorie] if c}, a.genre)
        print(f"{d['alors']} " + " puis ".join(f"J+{j}" for j in d["delais"]) + f" — {d['pourquoi']}")
        return 0
    if a.issues:
        try:
            ecrites = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or [], aujourd, set(a.assume))
        except (Refus, fiches.Refus, tracking.Invalid) as e:
            print(f"⛔ rien n'est écrit : {e}")
            return 1
        print(f"✅ {len(ecrites)} issue(s) écrite(s) ; lancer `{instance.commande()} index` puis `{instance.commande()} done relance`")
        for l in ecrites:
            print(l)
        return 0
    d = dues(racine, aujourd)
    print(json.dumps(d, ensure_ascii=False, indent=1) if a.json else ecran(d, racine, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
