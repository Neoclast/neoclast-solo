#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo medias` — le vivier des médias et les sollicitations reçues (décision de l'utilisateur du 03/11/2026).

  ① solo medias                     relevé sans LLM : les organisations `categorie: media` par étape de prospection,
                                    les journalistes `relation: presse`, et les lignes `pour: aim` non cochées de
                                    journal/courrier/a-traiter.md (sollicitations médias transmises par le courrier)
  ② aim cherche et qualifie         gratuit → a_contacter · payant → pas_de_suite (dit à l'utilisateur en une ligne)
  ③ l'utilisateur tranche           ce qu'il contacte, ce qu'il écarte ; il envoie lui-même
  ④ solo done medias                refuse une sollicitation non jugée (`pour: aim` encore `[ ]`), une fiche média
                                    `a_contacter` sans prochaine_action

Rien n'est envoyé, personne n'est contacté par la CLI.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

ORGS = Path("70-organisations")
PERSONNES = Path("80-personnes")
A_TRAITER = Path("journal/courrier/a-traiter.md")
ETAPES = ("a_qualifier", "a_contacter", "contacte", "en_discussion", "recommande", "pas_de_suite", "exclu")
LIGNE = re.compile(r"^- \[(?P<etat>[ x~])\] (?P<reste>.*pour: *aim.*)$", re.I)
ISSUES = ("go", "plus_tard", "ecarte")
JOURNAL = Path("journal/medias")
AIDE_ISSUES = """Fichier YAML : la réponse de l'utilisateur.

medias:                                   # un média de la carte (slug de 70-organisations/)
  - {media: magazine-exemple, issue: go, prochaine_action: "vibe écrit le pitch, envoi avec le communiqué le 16/11"}
  - {media: …, issue: plus_tard, date: 2026-12-01}
  - {media: radio-exemple, issue: ecarte, raison: "émission sponsorisée, 5 980 € HT"}
sollicitations:                           # une ligne `pour: aim` de journal/courrier/a-traiter.md, repérée par son id de fil
  - {fil: 1a1886ae96efced7, issue: ecarte, raison: "…"}     # la ligne passe [x]
  - {fil: …, issue: go}                                      # la ligne passe [~] (le pitch ou la réponse suit)
go ⇒ une action ouverte ACT-MEDIA-<SLUG>-<AAAAMMJJ> (ajoutée par la session, `solo add`) ; `done medias` la vérifie.
"""


class Refus(Exception):
    pass


def appliquer(racine: Path, rep: dict, aujourd: date) -> list[str]:
    faits, ecritures = [], []
    for it in rep.get("medias") or []:
        slug = str(it.get("media") or "")
        chemin = racine / ORGS / slug / "_fiche.md"
        if not chemin.is_file():
            raise Refus(f"média introuvable : {slug}")
        issue = it.get("issue")
        if issue not in ISSUES:
            raise Refus(f"{slug} : issue {issue!r} hors {ISSUES}")
        fm, corps = fiches.lire(chemin)
        if issue == "go":
            if not it.get("prochaine_action"):
                raise Refus(f"{slug} : go exige `prochaine_action`")
            fm["etape_prospection"], fm["prochaine_action"] = "a_contacter", it["prochaine_action"]
        elif issue == "plus_tard":
            if not it.get("date"):
                raise Refus(f"{slug} : plus_tard exige une date")
            fm["etape_prospection"], fm["prochaine_action"] = "a_qualifier", f"revoir le {it['date']} ({instance.prenom()}, {aujourd:%d/%m})"
        else:
            if not it.get("raison"):
                raise Refus(f"{slug} : ecarte exige une raison (les mots de {instance.prenom()})")
            fm["etape_prospection"], fm["prochaine_action"] = "pas_de_suite", f"écarté le {aujourd:%d/%m/%Y} : {it['raison']}"
        fm["maj"] = aujourd.isoformat()
        ecritures.append((chemin, fm, corps))
        faits.append(f"{slug} → {fm['etape_prospection']}")
    lignes = None
    p = racine / A_TRAITER
    for it in rep.get("sollicitations") or []:
        fil, issue = str(it.get("fil") or ""), it.get("issue")
        if issue not in ISSUES:
            raise Refus(f"fil {fil} : issue {issue!r} hors {ISSUES}")
        if lignes is None:
            if not p.is_file():
                raise Refus(f"{A_TRAITER} absent")
            lignes = p.read_text(encoding="utf-8").splitlines()
        trouve = False
        for i, l in enumerate(lignes):
            if LIGNE.match(l.strip()) and fil and fil in l:
                marque = "x" if issue == "ecarte" else "~"
                lignes[i] = re.sub(r"^(\s*- )\[[ x~]\]", lambda m: m.group(1) + f"[{marque}]", l, count=1)
                if it.get("raison"):
                    lignes[i] += f" · aim ({aujourd:%d/%m}) : {issue}, {it['raison']}"
                trouve = True
        if not trouve:
            raise Refus(f"aucune ligne `pour: aim` ne porte le fil {fil}")
        faits.append(f"fil {fil} → {issue}")
    for chemin, fm, corps in ecritures:
        fiches.ecrire(chemin, fm, corps)
    if lignes is not None:
        p.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    j = racine / JOURNAL
    j.mkdir(parents=True, exist_ok=True)
    (j / f"{aujourd.isoformat()}.md").write_text("# Issues médias du " + aujourd.isoformat() + "\n" + "".join(f"- {f}\n" for f in faits), encoding="utf-8")
    return faits


def medias(racine: Path) -> list[dict]:
    out = []
    for p in sorted((racine / ORGS).glob("*/_fiche.md")):
        try:
            fm, _ = fiches.lire(p)
        except Exception:
            continue
        if fm.get("categorie") == "media" or fm.get("pipeline") == "media":
            out.append({"slug": p.parent.name, "nom": fm.get("nom"), "etape": fm.get("etape_prospection"),
                        "prochaine_action": fm.get("prochaine_action"), "resume": fm.get("resume")})
    return out


def journalistes(racine: Path) -> list[dict]:
    out = []
    for p in sorted((racine / PERSONNES).glob("*.md")):
        try:
            fm, _ = fiches.lire(p)
        except Exception:
            continue
        if fm.get("relation") == "presse":
            out.append({"fichier": p.name, "nom": fm.get("nom"), "organisation": fm.get("organisation"),
                        "prochaine_action": fm.get("prochaine_action")})
    return out


def sollicitations(racine: Path) -> list[dict]:
    p = racine / A_TRAITER
    if not p.is_file():
        return []
    out = []
    for ligne in p.read_text(encoding="utf-8").splitlines():
        m = LIGNE.match(ligne.strip())
        if m:
            out.append({"etat": m.group("etat"), "ligne": m.group("reste")[:160]})
    return out


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    blocages, reserves = [], []
    ms, js, ss = medias(racine), journalistes(racine), sollicitations(racine)
    for s in ss:
        if s["etat"] == " ":
            blocages.append(f"SOLLICIT.  non jugée par aim : {s['ligne'][:100]}")
    etat = tracking.read_json(racine / tracking.STATE)
    ouvertes = [a for a in etat["actions"] if a["status"] not in tracking.TERMINAL]
    for m in ms:
        if m["etape"] == "a_contacter" and not m["prochaine_action"]:
            blocages.append(f"MEDIA      {m['slug']} : a_contacter sans prochaine_action")
        if m["etape"] in ("a_contacter", "contacte", "en_discussion"):
            refs = lambda a: " ".join([str(a.get("fiche") or ""), str(a.get("source") or ""), " ".join(a.get("local_refs") or [])])
            if not any(f"/{m['slug']}/" in refs(a) for a in ouvertes):
                blocages.append(f"ACTION     {m['slug']} : {m['etape']} sans action ouverte dans etat.json (fiche: ou source:)")
        if m["etape"] not in ETAPES:
            blocages.append(f"MEDIA      {m['slug']} : étape {m['etape']!r} hors vocabulaire")
    if not ms:
        reserves.append("aucun média dans le vivier : `/presse chercher <projet>`")
    par = {}
    for m in ms:
        par[m["etape"] or "sans"] = par.get(m["etape"] or "sans", 0) + 1
    chiffres = {"medias": len(ms), "journalistes": len(js), "sollicitations": len(ss),
                "non_jugees": sum(s["etat"] == " " for s in ss), **{f"etape_{k}": v for k, v in sorted(par.items())}}
    return blocages, reserves, chiffres


def ecran(racine: Path, aujourd: date) -> str:
    ms, js, ss = medias(racine), journalistes(racine), sollicitations(racine)
    out = [f"📣 MÉDIAS — {aujourd:%d/%m/%Y} · {len(ms)} média(s) · {len(js)} journaliste(s)"]
    for e in ETAPES:
        grp = [m for m in ms if m["etape"] == e]
        if grp:
            out.append(f"{e:<14} " + " · ".join(f"{m['nom'] or m['slug']}" for m in grp))
    for j in js:
        out.append(f"   👤 {j['nom']} ({j['organisation'] or '∅'}) · {j['prochaine_action'] or 'sans prochaine action'}")
    nj = [s for s in ss if s["etat"] == " "]
    out.append(f"📬 SOLLICIT.  {len(ss)} transmise(s) par le courrier · {len(nj)} à juger")
    for s in nj:
        out.append(f"   · {s['ligne'][:120]}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--issues", type=Path, help="③ : la réponse de l'utilisateur (`--aide-issues`)")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    if a.issues:
        import yaml
        try:
            faits = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
        except Refus as e:
            print(f"REFUS · {e} ; rien n'est écrit")
            return 2
        print("✅ medias écrit : " + " · ".join(faits) + f" ; puis `{instance.commande()} done medias`")
        return 0
    if a.json:
        print(json.dumps({"date": str(aujourd), "medias": medias(racine), "journalistes": journalistes(racine),
                          "sollicitations": sollicitations(racine)}, ensure_ascii=False, indent=2))
    else:
        print(ecran(racine, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
