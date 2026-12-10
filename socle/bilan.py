#!/usr/bin/env python3
"""`solo bilan` — « tout s'est bien passé ? » : la réponse de l'utilisateur à la fin d'une commande (25/11/2026).

Chaque commande finit par la question, posée dans le pied de sa dernière réponse : une touche, jamais un tour de plus,
et le silence ne bloque rien. Sa réponse est gardée ici ; un NON dit pourquoi, et ouvre `/problem`.

  solo bilan <commande> oui
  solo bilan <commande> non --raison <trop-long|tache-non-faite|resultat|autre> [--mots "ce qu'il a dit"]
  solo bilan --resume             le compte par commande, et les NON encore sans suite

Journal : `journal/bilans.md`, une ligne par réponse, jamais réécrite. Sans dépendance (python3 du système).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402

JOURNAL = Path("journal/bilans.md")
RAISONS = {"trop-long": "trop long", "tache-non-faite": "une tâche n'a pas été faite", "resultat": "résultat décevant",
           "autre": "autre"}
TETE = ("# Bilans de fin de commande\n\n> « Tout s'est bien passé ? » : la réponse de l'utilisateur, écrite par "
        "`bilan`, jamais à la main.\n\n| Quand | Commande | Bilan | Raison | Ses mots |\n|---|---|---|---|---|\n")


def question(commande: str, cli: str) -> str:
    """La ligne que `done` rend à code 0 : ce que l'assistant met dans le pied de sa réponse, et quoi faire ensuite."""
    return (f"🗳️ BILAN — dans le pied de ta réponse : « 💬 Tout s'est bien passé ? OUI · NON (dis-moi pourquoi) ». "
            f"Sa réponse, s'il en donne une : `{cli} bilan {commande} oui` ou "
            f"`{cli} bilan {commande} non --raison <{'|'.join(RAISONS)}> --mots \"…\"`. Pas de réponse : rien à faire.")


def noter(racine: Path, commande: str, reponse: str, raison: str | None, mots: str | None, quand: datetime) -> str:
    if not commande.strip() or "|" in commande:
        raise ValueError("commande vide ou invalide")
    if reponse == "non" and raison not in RAISONS:
        raise ValueError(f"un NON dit pourquoi : --raison {' | '.join(RAISONS)}")
    if reponse == "non" and raison == "autre" and not (mots or "").strip():
        raise ValueError("--raison autre : ajouter --mots avec ce qu'il a dit")
    f = racine / JOURNAL
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(TETE, encoding="utf-8")
    propre = (mots or "").strip().replace("|", "/").replace("\n", " ")
    ligne = (f"| {quand:%Y-%m-%d %H:%M} | {commande.strip()} | {reponse.upper()} | "
             f"{RAISONS[raison] if reponse == 'non' else ''} | {propre} |\n")
    with f.open("a", encoding="utf-8") as flux:
        flux.write(ligne)
    return ligne


def lire(racine: Path) -> list[dict]:
    f = racine / JOURNAL
    out = []
    for l in (f.read_text(encoding="utf-8").splitlines() if f.is_file() else []):
        c = [x.strip() for x in l.split("|")]
        if len(c) >= 7 and c[3] in ("OUI", "NON"):
            out.append({"quand": c[1], "commande": c[2], "bilan": c[3], "raison": c[4], "mots": c[5]})
    return out


def resume(racine: Path) -> str:
    lignes = lire(racine)
    if not lignes:
        return "• aucun bilan encore"
    par = Counter((x["commande"], x["bilan"]) for x in lignes)
    L = [f"• {c} : {par[(c, 'OUI')]} oui · {par[(c, 'NON')]} non" for c in sorted({x["commande"] for x in lignes})]
    L += [f"⚠️ {x['quand']} · {x['commande']} : {x['raison']}" + (f" — « {x['mots']} »" if x["mots"] else "")
          for x in lignes if x["bilan"] == "NON"][-5:]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bilan")
    p.add_argument("commande", nargs="?")
    p.add_argument("reponse", nargs="?", choices=["oui", "non"])
    p.add_argument("--raison", choices=list(RAISONS))
    p.add_argument("--mots")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--racine", type=Path, default=instance.racine())
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    if a.resume:
        print(resume(racine))
        return 0
    if not (a.commande and a.reponse):
        p.error("donner <commande> <oui|non>, ou --resume")
    try:
        noter(racine, a.commande, a.reponse, a.raison, a.mots, datetime.now().astimezone())
    except ValueError as e:
        print(f"⛔ {e}")
        return 1
    if a.reponse == "oui":
        print(f"✅ bilan gardé : {a.commande} s'est bien passé")
    else:
        print(f"✅ bilan gardé : {a.commande}, {RAISONS[a.raison]}\n→ maintenant `/problem` : on règle ce qui n'a pas été, "
              "avant de passer à autre chose")
    return 0


if __name__ == "__main__":
    sys.exit(main())
