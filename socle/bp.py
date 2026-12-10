#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo business-plan` — le dossier de financement d'un projet, en onze parties, où chaque chiffre dit sa source.

La règle : « le dossier montre, il ne prétend pas ». Un chiffre est une preuve
datée (📎), un calcul (🧮, fait par `previsionnel` depuis `hypotheses.yml`) ou un déclaré (*) ; une source absente
s'écrit « — », jamais 0. Ce script ne calcule rien : il ouvre le dossier et refuse une ligne chiffrée sans sa marque.

  ① solo business-plan nouveau <projet>     ouvre business-plans/<projet>/ : dossier.md (les onze parties)
  ② (la session remplit avec l'utilisateur, partie par partie, depuis ses fiches ; les chiffres viennent de lui ou de
     `previsionnel`, jamais inventés)
  ③ solo business-plan verifier <projet>    chaque ligne chiffrée porte 📎, 🧮 ou * ; rien n'est réécrit
  ④ solo business-plan                       les dossiers, leurs parties vides, leurs chiffres sans source
     solo done business-plan                 refuse un dossier qui a des chiffres sans source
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
import instance  # noqa: E402
import tracking  # noqa: E402

DOSSIER = "business-plans"
MODELE = ROOT / "templates/business-plan/dossier.md"
PARTIES = ("I.", "II.", "III.", "IV.", "V.", "VI.", "VII.", "VIII.", "IX.", "X.", "XI.")
MARQUES = ("📎", "🧮", "*")
# Un chiffre qui engage : un montant, un pourcentage, une quantité suivie d'une unité de gestion. Les dates, les numéros
# de partie, les années seules et les numéros de version ne sont pas des chiffres de dossier.
CHIFFRE = re.compile(r"(?<![\w/.-])(\d[\d\s  .,]*\d|\d)\s?(€|k€|K€|M€|%|\s?(?:euros?|clients?|abonn\w*|utilisateurs?|ETP|salariés?|ventes?|commandes?|mois))\b|"
                     r"(?<![\w/.-])(\d[\d\s  .,]*\d|\d)\s?(€|k€|K€|M€|%)")


class Refus(Exception):
    pass


def slug(texte: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(texte).lower()).strip("-")
    if not s:
        raise Refus(f"projet illisible : {texte!r}")
    return s


def nouveau(racine: Path, projet: str, aujourd: date) -> Path:
    d = racine / DOSSIER / slug(projet)
    if (d / "dossier.md").exists():
        raise Refus(f"{d.relative_to(racine)}/dossier.md existe : on le reprend, on ne le recrée pas")
    texte = MODELE.read_text(encoding="utf-8").format(projet=projet, prenom=instance.prenom(), date=aujourd.isoformat())
    with tracking.writer(racine):
        d.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(d / "dossier.md", texte)
    return d


def _consigne(l: str) -> bool:
    """Les lignes du gabarit (consignes en gras, citations de la règle) ne sont pas des chiffres du dossier."""
    return l.lstrip().startswith(">")


def sans_source(texte: str) -> list[tuple[int, str]]:
    out = []
    for n, l in enumerate(texte.splitlines(), 1):
        if _consigne(l) or not CHIFFRE.search(l):
            continue
        if not any(m in l for m in MARQUES):
            out.append((n, l.strip()[:120]))
    return out


def parties_vides(texte: str) -> list[str]:
    """Une partie est vide tant qu'elle ne porte que les puces du gabarit (« - **Titre** : consigne »)."""
    gabarit = {l.strip() for l in MODELE.read_text(encoding="utf-8").splitlines()}
    blocs = re.split(r"(?m)^## ", texte)[1:]
    out = []
    for b in blocs:
        titre, *corps = b.splitlines()
        propre = [l for l in corps if l.strip() and l.strip() not in gabarit]
        if not propre:
            out.append(titre.split(" ", 1)[0])
    return out


def verifier_dossier(racine: Path, projet: str) -> dict:
    p = racine / DOSSIER / slug(projet) / "dossier.md"
    if not p.is_file():
        raise Refus(f"aucun dossier pour {projet!r} (`business-plan nouveau {projet}`)")
    t = p.read_text(encoding="utf-8")
    manquantes = [x for x in PARTIES if not re.search(rf"(?m)^## {re.escape(x)} ", t)]
    return {"projet": slug(projet), "sans_source": sans_source(t), "vides": parties_vides(t), "parties_manquantes": manquantes}


def etat(racine: Path) -> list[dict]:
    d = racine / DOSSIER
    return [verifier_dossier(racine, p.parent.name) for p in sorted(d.glob("*/dossier.md"))] if d.is_dir() else []


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    blocages, reserves = [], []
    lignes = etat(racine)
    for x in lignes:
        blocages += [f"SOURCE     {x['projet']} l.{n} : chiffre sans 📎 🧮 ni * — « {l} »" for n, l in x["sans_source"]]
        if x["parties_manquantes"]:
            blocages.append(f"PLAN       {x['projet']} : partie(s) retirée(s) {', '.join(x['parties_manquantes'])} (le plan a onze parties)")
        if x["vides"]:
            reserves.append(f"{x['projet']} : partie(s) encore vide(s) {', '.join(x['vides'])}")
    return blocages, reserves, {"dossiers": len(lignes), "chiffres_sans_source": sum(len(x["sans_source"]) for x in lignes)}


def ecran(lignes: list[dict]) -> str:
    if not lignes:
        return "📑 Aucun business plan. `/business-plan <projet>` en ouvre un.\n"
    out = ["📑 BUSINESS PLANS", "", "| Projet | Parties vides | Chiffres sans source |", "|---|---|---|"]
    for x in lignes:
        out.append(f"| {x['projet']} | {', '.join(x['vides']) or '—'} | {len(x['sans_source'])} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["nouveau", "verifier"])
    p.add_argument("projet", nargs="?")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.action == "nouveau":
            if not a.projet:
                raise Refus("nouveau attend le nom du projet")
            d = nouveau(racine, a.projet, aujourd)
            print(f"✅ {d.relative_to(racine)}/dossier.md ouvert : onze parties à remplir avec {instance.prenom()}, chaque chiffre sourcé")
            return 0
        if a.action == "verifier":
            if not a.projet:
                raise Refus("verifier attend le nom du projet")
            x = verifier_dossier(racine, a.projet)
            if a.json:
                print(json.dumps(x, ensure_ascii=False, indent=1))
            else:
                for n, l in x["sans_source"]:
                    print(f"❌ l.{n} : chiffre sans 📎 🧮 ni * — « {l} »")
                if x["vides"]:
                    print(f"⚠️ parties encore vides : {', '.join(x['vides'])}")
                if not x["sans_source"]:
                    print("✅ chaque chiffre dit sa source")
            return 1 if x["sans_source"] or x["parties_manquantes"] else 0
    except (Refus, tracking.Invalid, OSError) as e:
        print(f"⛔ {e}")
        return 1
    lignes = etat(racine)
    print(json.dumps(lignes, ensure_ascii=False, indent=1) if a.json else ecran(lignes), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
