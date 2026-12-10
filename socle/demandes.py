#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo demandes` — les demandes des autres projets, rédigées puis suivies (spec migration/05-demandes.md).

  ① solo demandes                       les demandes ouvertes (liaisons d'etat.json dont la note vit dans demandes/),
                                        avec origine, nature, destinataire, âge et ce qui manque ; sans LLM
  ② plume rédige le lot                 brouillon dans le canal de la nature ; la référence va dans `echange`
  ③ l'utilisateur relit et envoie       bouton Envoyer, ou la commande `!` pour GitHub
  ④ solo demandes --issues f.yml        la CLI écrit la liaison (statut, étape, revue, reçu) et la demande (statut recopié)
  ⑤ solo done demandes                  refuse s'il reste une demande ouverte sans texte prêt ni suite datée

Le statut d'une demande est celui de sa liaison : la CLI le recopie, jamais à la main (`--sync` répare un écart).
Format d'un fichier d'issues : `--aide-issues`. Aucun envoi : l'utilisateur envoie.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from copy import deepcopy
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

ISSUES = ("redigee", "attendre", "traiter", "classer")
OUVERTS = {"a_traiter", "en_cours", "en_attente"}
# Le reçu porte le nom de l'assistant de l'instance ; un reçu déjà écrit garde son en-tête (quel que soit le nom).
RECU = "## Reçu de traitement — réservé à "
RECU_LIGNE = re.compile(r"^## Reçu de traitement — réservé à .+$", re.M)
QUALIF = ("resume", "origine", "nature", "destinataire", "objet", "contexte", "echeance")
AIDE_ISSUES = """Fichier YAML : une liste, une entrée par demande (identifiant LIA-…).

- id: LIA-20261102-ATELIER-RELANCE-CAMILLE
  champs:                       # facultatif : qualifie une note en prose (frontmatter créé) ou complète la demande
    resume: "Relance de Camille D. après la publication du site"
    origine: atelier
    nature: email               # email · relance · campagne · annonce · github · autre
    destinataire: "[[camille-d]]"
    objet: "Relance du 02/11"
    contexte: "3 lignes ou lien"
    echeance: non convenue      # ou AAAA-MM-JJ
  issue: redigee                # le texte est prêt
  echange: "brouillon Gmail r-123…"      # référence du texte prêt (brouillon, fichier de commentaire, [[échange]])
  actions: [ACT-ATELIER-RELANCE]   # facultatif : actions qui prennent la demande en charge (sinon celles déjà liées)

- id: …
  issue: attendre               # date > aujourd'hui et raison obligatoires
  date: 2026-11-06
  raison: "retour de Sam attendu"

- id: …
  issue: traiter                # preuve et reçu obligatoires ; au moins une action de prise en charge
  preuve: "fil Gmail 1a18… (SENT) · https://github.com/…#issuecomment-…"
  recu: "Ce qui a été fait, daté, et le suivi actif qui reste"

- id: …
  issue: classer                # raison et décision de l'utilisateur (citée) obligatoires
  raison: "doublon de LIA-…"
  decision: "02/11 : « on laisse tomber »"
"""


class Refus(Exception):
    pass


def lire_etat(racine: Path) -> dict:
    return json.loads((racine / tracking.STATE).read_text(encoding="utf-8"))


def demandes_de(etat: dict) -> list[dict]:
    return [l for l in etat["liaisons"] if str(l.get("note", "")).startswith("demandes/")]


def lire_note(racine: Path, rel: str) -> tuple[dict | None, str]:
    try:
        return fiches.lire(racine / rel)
    except fiches.Refus:
        return None, (racine / rel).read_text(encoding="utf-8") if (racine / rel).is_file() else ""


def depot(l: dict, fm: dict | None) -> date | None:
    if fm and fm.get("cree"):
        return date.fromisoformat(str(fm["cree"]))
    m = re.match(r"LIA-(\d{4})(\d{2})(\d{2})-", l["id"])
    return date(int(m[1]), int(m[2]), int(m[3])) if m else None


def manques(l: dict, fm: dict | None) -> list[str]:
    out = []
    if fm is None or fm.get("type") != "demande":
        out.append("frontmatter")
    if l["status"] == "a_traiter":
        out.append("issue")
    if l["status"] == "en_cours" and not (fm or {}).get("echange") and not (l.get("review") or {}).get("date"):
        out.append("texte ou date")
    if l["status"] == "en_attente" and not (l.get("review") or {}).get("date"):
        out.append("date de revue")
    if fm is not None and fm.get("statut") != l["status"]:
        out.append(f"statut {fm.get('statut')} ≠ {l['status']}")
    return out


def ouvertes(racine: Path, aujourd: date) -> list[dict]:
    out = []
    for l in demandes_de(lire_etat(racine)):
        if l["status"] not in OUVERTS:
            continue
        fm, _ = lire_note(racine, l["note"])
        d = depot(l, fm)
        out.append({"id": l["id"], "statut": l["status"], "note": l["note"], "age": (aujourd - d).days if d else None,
                    "origine": (fm or {}).get("origine"), "nature": (fm or {}).get("nature"),
                    "destinataire": (fm or {}).get("destinataire"), "objet": (fm or {}).get("objet"),
                    "echeance": (fm or {}).get("echeance"), "echange": (fm or {}).get("echange"),
                    "manque": manques(l, fm)})
    return out


# ─────────────────────────────── écriture ───────────────────────────────

def _texte(e: dict, cle: str) -> str:
    v = str(e.get(cle) or "").strip()
    if not v:
        raise Refus(f"{e.get('id')} : {e.get('issue')} sans `{cle}`")
    return v


def _recu(corps: str, j: str, lignes: list[str]) -> str:
    m = RECU_LIGNE.search(corps)
    entete = m.group() if m else RECU + instance.assistant()
    bloc = entete + "\n\n" + "\n".join(f"- {x}" for x in [f"Dernière revue : {j}", *lignes]) + "\n"
    return corps[:m.start()] + bloc if m else corps.rstrip("\n") + "\n\n" + bloc


def _frontmatter(fm: dict, corps: str) -> str:
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + "---\n" + corps


def preparer(racine: Path, issues: list[dict], aujourd: date) -> tuple[dict[str, str], dict]:
    """Tout contrôler avant d'écrire : (textes des notes, état candidat). Le moindre refus = rien n'est écrit."""
    socle, types = fiches.charger_schema(racine)
    candidat = deepcopy(lire_etat(racine))
    par_id = {l["id"]: l for l in demandes_de(candidat)}
    ids_actions = {a["id"] for a in candidat["actions"]}
    j, textes, vus = aujourd.isoformat(), {}, set()
    for e in issues:
        lid = str(e.get("id") or "")
        if lid not in par_id:
            raise Refus(f"{lid or '?'} : aucune demande de ce nom dans etat.json (note dans demandes/)")
        if lid in vus:
            raise Refus(f"{lid} : deux entrées pour la même demande")
        vus.add(lid)
        l, i = par_id[lid], e.get("issue")
        if i is not None and i not in ISSUES:
            raise Refus(f"{lid} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
        fm, corps = lire_note(racine, l["note"])
        champs = dict(e.get("champs") or {})
        if fm is None:                                    # note en prose : la qualifier d'abord
            manquants = [k for k in QUALIF if not champs.get(k)]
            if manquants:
                raise Refus(f"{lid} : note sans frontmatter, `champs` doit donner {', '.join(manquants)}")
            fm = {"type": "demande", "statut": l["status"], "resume": champs.pop("resume"),
                  "cree": (depot(l, None) or aujourd).isoformat(), "maj": j, "id": lid}
        inconnus = set(champs) - set(types["demande"]["champs"]) - {"resume"}
        if inconnus:
            raise Refus(f"{lid} : champ(s) inconnu(s) : {', '.join(sorted(inconnus))}")
        fm.update(champs)
        if e.get("actions"):
            if any(a not in ids_actions for a in e["actions"]):
                raise Refus(f"{lid} : action inconnue dans {e['actions']}")
            l["action_ids"] = list(dict.fromkeys([*l.get("action_ids", []), *e["actions"]]))
        if i == "redigee":
            fm["echange"] = _texte(e, "echange")
            l["status"], l["next_step"] = "en_cours", f"Texte prêt ({fm['echange']}) : {instance.prenom()} relit et envoie, puis --issues traiter."
        elif i == "attendre":
            d, r = str(e.get("date") or ""), _texte(e, "raison")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or date.fromisoformat(d) <= aujourd:
                raise Refus(f"{lid} : attendre exige une date postérieure à aujourd'hui (reçu {d or 'rien'})")
            l["status"], l["next_step"] = "en_attente", f"Attendre ({r}) ; revue le {d}."
            l["review"] = {**l.get("review", {}), "date": d, "trigger": None}
        elif i == "traiter":
            p, r = _texte(e, "preuve"), _texte(e, "recu")
            corps = _recu(corps, j, [f"Actions accomplies et preuves : {p}", f"Reçu : {r}", f"Statut : traite ({j})."])
            l.update(status="traite", receipt=l["note"], next_step=f"Traitée le {j} : {r}")
        elif i == "classer":
            r, dec = _texte(e, "raison"), _texte(e, "decision")
            corps = _recu(corps, j, [f"Classée sans suite : {r}", f"Décision : {dec}", f"Statut : classe_sans_suite ({j})."])
            l.update(status="classe_sans_suite", receipt=l["note"], next_step=f"Classée sans suite le {j} : {r}")
        if l["status"] not in ("a_traiter", "classe_sans_suite") and not l.get("action_ids"):
            raise Refus(f"{lid} : {l['status']} exige une action de prise en charge (`actions: [ACT-…]`)")
        fm["statut"], fm["maj"] = l["status"], j
        err = fiches.erreurs(fm, socle, types, corps)
        ech = str(fm.get("echeance") or "")
        if ech != "non convenue" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ech):
            err.append(f"echeance : date AAAA-MM-JJ ou « non convenue » (reçu {ech or 'rien'})")
        if err:
            raise Refus(f"{lid} : " + " · ".join(err))
        textes[l["note"]] = _frontmatter(fm, corps)
    erreurs = [x for x in tracking.check(candidat, racine, views=False) if not x.startswith("Note non indexée :")]
    if erreurs:
        raise Refus("etat.json refusé : " + " · ".join(erreurs))
    return textes, candidat


def appliquer(racine: Path, issues: list[dict], aujourd: date) -> list[str]:
    with tracking.writer(racine):                  # un seul verrou pour les notes et etat.json
        textes, candidat = preparer(racine, issues, aujourd)
        for rel, texte in textes.items():
            tracking.atomic_write(racine / rel, texte)
        tracking.save(racine, candidat, aujourd)
    return sorted(textes)


def synchroniser(racine: Path, aujourd: date) -> list[str]:
    """Recopie le statut de chaque liaison dans sa demande (après un `solo update` à la main)."""
    faits = []
    with tracking.writer(racine):
        for l in demandes_de(lire_etat(racine)):
            fm, corps = lire_note(racine, l["note"])
            if fm is not None and fm.get("statut") != l["status"]:
                fm.update(statut=l["status"], maj=aujourd.isoformat())
                tracking.atomic_write(racine / l["note"], _frontmatter(fm, corps))
                faits.append(l["note"])
    return faits


# ─────────────────────────────── contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done demandes` (spec Q3 A) : (blocages, réserves, chiffres)."""
    etat = lire_etat(racine)
    blocages = [f"SUIVI      {x}" for x in tracking.check(etat, racine, views=False)]
    socle, types = fiches.charger_schema(racine)
    compte = {s: 0 for s in sorted(OUVERTS)}
    for l in demandes_de(etat):
        fm, corps = lire_note(racine, l["note"])
        if fm is not None and fm.get("statut") != l["status"]:
            blocages.append(f"STATUT     {l['id']} : demande {fm.get('statut')} ≠ liaison {l['status']} (`{instance.commande()} demandes --sync`)")
        if l["status"] not in OUVERTS:
            continue
        compte[l["status"]] += 1
        if fm is None or fm.get("type") != "demande":
            blocages.append(f"FORMAT     {l['id']} : note sans frontmatter `demande` (--issues avec `champs`)")
        elif (err := fiches.erreurs(fm, socle, types, corps)):
            blocages.append(f"FORMAT     {l['id']} : " + " · ".join(err))
        d = depot(l, fm)
        if l["status"] == "a_traiter" and d and (aujourd - d).days >= 1:
            blocages.append(f"A_TRAITER  {l['id']} : déposée le {d}, sans issue depuis plus de 24 h")
        if l["status"] == "en_cours" and not (fm or {}).get("echange") and not (l.get("review") or {}).get("date"):
            blocages.append(f"SANS_TEXTE {l['id']} : en cours sans texte prêt (`echange`) ni revue datée")
        if l["status"] == "en_attente" and not (l.get("review") or {}).get("date"):
            blocages.append(f"SANS_DATE  {l['id']} : en attente sans date de revue")
    reserves = [f"hors demandes/ : {l['id']}" for l in etat["liaisons"]
                if l["status"] in OUVERTS and not str(l.get("note", "")).startswith("demandes/")]
    return blocages, reserves, compte


def ecran(lignes: list[dict], aujourd: date) -> str:
    out = [f"📥 DEMANDES — {aujourd:%d/%m/%Y}", f"📋 OUVERTES  {len(lignes)}", ""]
    if not lignes:
        return "\n".join(out + ["Aucune demande ouverte."])
    out += ["| Demande | Statut | Âge | Origine · nature | Destinataire | Manque |", "|---|---|---|---|---|---|"]
    for x in lignes:
        out.append(f"| {x['id']} | {x['statut']} | {x['age'] if x['age'] is not None else '?'} j | {x['origine'] or '?'} · "
                   f"{x['nature'] or '?'} | {x['destinataire'] or '?'} | {', '.join(x['manque']) or '—'} |")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--issues", type=Path, help="④ : fichier d'issues (YAML, `--aide-issues`)")
    p.add_argument("--sync", action="store_true", help="recopier le statut des liaisons dans les demandes")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    try:
        if a.issues:
            ecrites = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or [], aujourd)
            print(f"✅ {len(ecrites)} demande(s) écrite(s) ; puis `{instance.commande()} done demandes`")
            print("\n".join(ecrites))
            return 0
        if a.sync:
            faits = synchroniser(racine, aujourd)
            print(f"✅ {len(faits)} statut(s) recopié(s)" + ("".join(f"\n{x}" for x in faits)))
            return 0
    except (Refus, fiches.Refus, tracking.Invalid) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    lignes = ouvertes(racine, aujourd)
    print(json.dumps(lignes, ensure_ascii=False, indent=1, default=str) if a.json else ecran(lignes, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
