"""Le lexique des noms propres de l'utilisateur (C-069 F, solo v0.1.9 lot 6).

Le cas réel (17/12/2026) : une phrase dictée est entrée au carnet d'un OKR avec le nom d'un produit mal transcrit ; il
a fallu la corriger à la main. Un verbatim ne se réécrit jamais en silence : au moment de l'écrire, ce qui ressemble à
un nom de son lexique est **proposé**, une ligne, et il dit oui ou non.

    solo lexique                                   ses noms, et les formes déjà vues pour chacun
    solo lexique ajouter <nom> [--vu "forme dictée"]  un nom propre (produit, client, lieu), et une forme qui le trahit
    solo lexique verifier --texte "…"              après l'écriture d'un verbatim : ce qui ressemble à un de ses noms

`config/lexique.yml` : {noms: {<nom juste>: [formes vues]}}. Sans dépendance hors de PyYAML.
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import tracking  # noqa: E402

FICHIER = Path("config/lexique.yml")
MOT = re.compile(r"[\wÀ-ÿ'’-]+")
PROCHE = 0.8


class Refus(Exception):
    pass


def lire(racine: Path) -> dict[str, list[str]]:
    f = racine / FICHIER
    if not f.is_file():
        return {}
    d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    noms = d.get("noms") if isinstance(d, dict) else None
    if not isinstance(noms, dict):
        raise Refus(f"{FICHIER} : attendu {{noms: {{<nom>: [formes vues]}}}}")
    return {str(k): [str(x) for x in (v or [])] for k, v in noms.items()}


def ajouter(racine: Path, nom: str, vu: str = "") -> dict[str, list[str]]:
    if not nom.strip():
        raise Refus("le nom, tel qu'il s'écrit")
    noms = lire(racine)
    formes = noms.setdefault(nom.strip(), [])
    if vu.strip() and vu.strip() not in formes:
        formes.append(vu.strip())
    (racine / FICHIER).parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(racine / FICHIER, "# Tes noms propres (C-069 F) : proposés au moment d'écrire tes mots, jamais "
                          "réécrits sans ton oui\n" + yaml.safe_dump({"noms": noms}, allow_unicode=True, sort_keys=True))
    return noms


def propositions(racine: Path, texte: str) -> list[tuple[str, str]]:
    """(ce qui est écrit, le nom de son lexique) : une forme déjà vue, ou un mot à majuscule très proche d'un nom."""
    try:
        noms = lire(racine)
    except (Refus, yaml.YAMLError):
        return []
    out: list[tuple[str, str]] = []
    bas = texte.lower()
    for nom, formes in noms.items():
        for f in formes:
            if re.search(rf"(?<![\w]){re.escape(f.lower())}(?![\w])", bas):
                out.append((f, nom))
    deja = {v.lower() for v, _ in out}
    for mot in {m for m in MOT.findall(texte) if m[:1].isupper() and len(m) >= 4}:
        if mot.lower() in deja or mot in noms:
            continue
        proche = difflib.get_close_matches(mot.lower(), [n.lower() for n in noms], n=1, cutoff=PROCHE)
        if proche:
            out.append((mot, next(n for n in noms if n.lower() == proche[0])))
    return out


def ligne(racine: Path, texte: str) -> str:
    """La ligne à dire après l'écriture d'un verbatim ; vide sans proposition."""
    p = propositions(racine, texte)
    return "" if not p else ("🔤 " + " · ".join(f"« {v} » : veux-tu dire « {n} » ?" for v, n in p)
                             + " — tes mots restent tels quels sans ton oui")


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="lexique", description=__doc__.split("\n\n")[0])
    a.add_argument("action", nargs="?", choices=["ajouter", "verifier"])
    a.add_argument("--texte", default="")
    a.add_argument("nom", nargs="?", default="")
    a.add_argument("--vu", default="")
    x = a.parse_args(argv)
    racine = instance.racine()
    if x.action == "verifier":
        print(ligne(racine, x.texte) or "✅ aucun nom de ton lexique à proposer")
        return 0
    try:
        noms = ajouter(racine, x.nom, x.vu) if x.action else lire(racine)
    except Refus as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 1
    print("\n".join(f"- {n}" + (f" (vu : {', '.join(f)})" if f else "") for n, f in sorted(noms.items()))
          or f"Lexique vide : `lexique ajouter <nom>` (un produit, un client, un lieu).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
