#!/usr/bin/env python3
"""Une remarque sur l'assistant lui-même, gardée mot pour mot (séance d'essai du 06/12/2026).

Pourquoi : pendant la séance, l'utilisateur a fait plusieurs remarques sur ce que l'assistant devrait savoir faire
(l'accueil au premier mot, l'évaluation en page, le moment de parler de l'autre produit). L'assistant n'avait aucun
endroit pour les garder : il a demandé cinq fois « où les déposer », les a d'abord écrites dans un dossier temporaire
de sa session, puis a commencé à modifier le moteur lui-même (« Maintenant la priorité c'est la routine du matin »).
Désormais : une remarque se garde ici en un geste, la session le dit en une ligne et revient à ce qu'elle faisait ;
elle part à l'équipe qui fait l'assistant seulement sur son oui, par `/contribute` (« ça pourrait servir à d'autres »).

    solo remarque ajouter --dit <fichier>   le fichier : sa remarque, mot pour mot (texte, ou YAML {dit, pendant})
    solo remarque                           les remarques gardées, pas encore proposées
    solo remarque proposee <n>              la n-ième a été proposée par /contribute (envoyée ou refusée par lui)

Personnel : `journal/remarques.md` reste dans l'instance. Aucune dépendance hors de Python.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import tracking  # noqa: E402

FICHIER = Path("journal/remarques.md")
ENTETE = ("# Tes remarques sur ton assistant — gardées mot pour mot\n\n"
          "> Ce que tu aimerais que ton assistant sache faire, ou fasse autrement. Rien ne part tout seul : chacune se\n"
          "> propose à l'équipe qui fait l'assistant seulement sur ton oui (`/contribute`), texte montré avant.\n")
TITRE = re.compile(r"^## (\d+) · (\d{4}-\d{2}-\d{2}) · (📝 gardée|📮 proposée)(?: · pendant : (.*))?$")


class Refus(Exception):
    pass


def lister(racine: Path) -> list[dict]:
    f = racine / FICHIER
    if not f.is_file():
        return []
    out, cur = [], None
    for ligne in f.read_text(encoding="utf-8").splitlines():
        m = TITRE.match(ligne)
        if m:
            cur = {"n": int(m.group(1)), "date": m.group(2), "proposee": m.group(3).startswith("📮"),
                   "pendant": m.group(4) or "", "dit": []}
            out.append(cur)
        elif cur is not None and ligne.startswith("> "):
            cur["dit"].append(ligne[2:])
    for x in out:
        x["dit"] = "\n".join(x["dit"])
    return out


def ajouter(racine: Path, dit: str, aujourd: date, pendant: str = "") -> dict:
    dit = (dit or "").strip()
    if not dit:
        raise Refus("une remarque vide ne se garde pas")
    if len(dit) > 8000:
        raise Refus("8 000 caractères au plus : une remarque, pas un document")
    f = racine / FICHIER
    deja = lister(racine)
    n = max((x["n"] for x in deja), default=0) + 1
    pendant = " ".join(pendant.split())[:120]
    bloc = (f"\n## {n} · {aujourd.isoformat()} · 📝 gardée" + (f" · pendant : {pendant}" if pendant else "") + "\n"
            + "\n".join(f"> {l}" if l.strip() else ">" for l in dit.splitlines()) + "\n")
    t = f.read_text(encoding="utf-8") if f.is_file() else ENTETE
    f.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(f, t + bloc)
    return {"n": n, "date": aujourd.isoformat(), "pendant": pendant, "dit": dit, "proposee": False}


def proposee(racine: Path, n: int) -> None:
    f = racine / FICHIER
    if not any(x["n"] == n for x in lister(racine)):
        raise Refus(f"remarque n° {n} inconnue")
    t = re.sub(rf"^(## {n} · \d{{4}}-\d{{2}}-\d{{2}} · )📝 gardée", r"\g<1>📮 proposée", f.read_text(encoding="utf-8"),
               count=1, flags=re.M)
    tracking.atomic_write(f, t)


def ligne_du_matin(racine: Path) -> str:
    """La ligne du brief du matin tant qu'une remarque attend (le rappel promis : séance 6, des remarques promises jamais
    revenues). "" quand rien n'attend : aucune ligne vide à l'écran."""
    try:
        n = sum(not x["proposee"] for x in lister(racine))
    except OSError:
        return ""
    return (f"📮 REMARQUES   {n} gardée(s) pour l'équipe qui fait ton assistant → je te les propose ? "
            "(/contribute, texte montré avant ; rien ne part sans ton oui)") if n else ""


def _lire_dit(fichier: Path) -> tuple[str, str]:
    if not fichier or not fichier.is_file() or fichier.stat().st_size > 64_000:
        raise Refus("--dit <fichier> : sa remarque, 64 Ko au plus")
    t = fichier.read_text(encoding="utf-8")
    m = re.match(r"(?s)^dit:\s*(?:\|\s*\n)?(.*?)(?:\npendant:\s*(.*))?\s*$", t)
    if t.lstrip().startswith("dit:") and m:   # YAML simple {dit, pendant}, sans dépendance
        dit = "\n".join(l[2:] if l.startswith("  ") else l for l in m.group(1).splitlines()).strip().strip('"')
        return dit, (m.group(2) or "").strip().strip('"')
    return t, ""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "ajouter", "proposee"], default="liste")
    p.add_argument("n", nargs="?", type=int)
    p.add_argument("--dit", type=Path)
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "ajouter":
            dit, pendant = _lire_dit(a.dit)
            x = ajouter(racine, dit, aujourd, pendant)
            print(f"📝 remarque n° {x['n']} gardée, mot pour mot ({FICHIER}). Dis-le en une ligne (« je la garde pour "
                  f"l'équipe qui fait ton assistant ; elle ne part que sur ton oui ») et reviens à ce que vous faisiez.")
        elif a.action == "proposee":
            if not a.n:
                raise Refus("proposee <n>")
            proposee(racine, a.n)
            print(f"📮 remarque n° {a.n} : proposée (/contribute)")
        else:
            att = [x for x in lister(racine) if not x["proposee"]]
            print("\n".join(f"📝 n° {x['n']} · {x['date']}" + (f" · pendant : {x['pendant']}" if x["pendant"] else "")
                            + f"\n   « {x['dit'][:300]} »" for x in att)
                  or "Aucune remarque en attente.")
            if att:
                print(f"→ à proposer, sur son oui seulement : /contribute (« ça pourrait servir à d'autres »), puis "
                      f"`remarque proposee <n>`")
    except Refus as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
