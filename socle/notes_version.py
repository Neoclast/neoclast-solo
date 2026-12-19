#!/usr/bin/env python3
"""notes_version.py — la note de version qui voyage avec le moteur, jouée par /update-assistant (v0.1.10).

Le fondateur, le 19/12/2026, devant un message de publication à recopier dans son instance : « ça sert à quoi ces
genres de prompt que tu me demandes de coller ? ». La note part maintenant avec le moteur (`notes/<version>.md`) ; à la
mise à jour, l'assistant la lit et en joue chaque point avec lui : il regarde si son instance est concernée, montre
l'AVANT → APRÈS, migre sur son oui. Rien ne s'écrase : la garde du message (préambule, aucun ordre d'écraser) vit ici,
et le banc du produit la passe sur chaque note livrée. Une note est publique : elle ne cite ni fiche ni instance.

    solo notes                      les notes pas encore jouées chez lui, en entier (lecture seule)
    solo notes jouee <version>      la note est jouée : elle ne revient plus (après la pose, sur son oui)
    solo notes verifier <fichier>   0 = livrable · 1 = refusée, les manques dits
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MOTEUR = Path(__file__).resolve().parents[1]
NOTES = "notes"
REGISTRE = "config/notes-jouees.yml"
COURT = "rien de ton custom n'est touché"
# Le préambule : chaque pièce, et les mots qui la prouvent (tous requis) — METHODE « rien ne s'écrase », 17/12.
PIECES = (
    ("le non-écrasement d'abord", r"rien ne s['’]écrase"),
    ("commiter l'état en cours avant la mise à jour", r"\bcommit"),
    ("l'inventaire du custom", r"inventaire"),
    ("l'AVANT → APRÈS montré au fondateur", r"AVANT\s*→\s*APRÈS"),
    ("la migration sur son oui", r"sur son oui"),
    ("le custom gardé qui revient par une fiche", r"\bfiche"),
    ("le remplacé qui part en archive", r"archive"),
    ("avant l'archive, plus aucun fichier custom ne le lit (C-074)", r"ne le lit"),
)
ORDRE = re.compile(r"\b(remplace|réécris|supprime|efface|écrase)\b[^.\n]{0,40}\b(ton|ta|tes)\b", re.I)
NEGATION = re.compile(r"\b(jamais|ne\s+\w+\s+pas|n['’]\w+\s+pas|sans)\b", re.I)
# Une note livrée est lue par toutes les instances : rien de propre à une seule.
PRIVE = ((r"\bC-\d{3}\b", "un numéro de fiche"), (r"\btes fiches\b", "« tes fiches »"),
         (r"\benvoie-moi\b", "« envoie-moi » (le retour passe par /contribute)"),
         (r"\b(du|le) \d{1,2}/\d{1,2}\b", "une date propre à une instance"))
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)(?:-[a-zé]+(?:\.(\d+))?)?$")


def cle(version: str) -> tuple:
    """L'ordre des versions : v0.1.10 après v0.1.9 ; une bêta avant sa version finale ; bêta.1 après bêta."""
    m = VERSION.match(version)
    if not m:
        return (-1,)
    a, b, c, n = m.groups()
    finale = "-" not in version
    return (int(a), int(b), int(c), 1 if finale else 0, int(n or 0))


def notes(moteur: Path | None = None) -> list[tuple[str, Path]]:
    d = (moteur or MOTEUR) / NOTES
    out = [(p.stem, p) for p in d.glob("v*.md")] if d.is_dir() else []
    return sorted((x for x in out if cle(x[0]) != (-1,)), key=lambda x: cle(x[0]))


def jouees(racine: Path) -> list[str] | None:
    """Les versions déjà jouées, ou None si l'instance n'a pas encore de registre."""
    p = racine / REGISTRE
    if not p.exists():
        return None
    return re.findall(r"^\s*-\s*['\"]?(v[^'\"\s]+)", p.read_text(encoding="utf-8"), re.M)


def a_jouer(racine: Path, moteur: Path | None = None) -> list[tuple[str, Path]]:
    """Les notes pas encore jouées. Sans registre, la dernière seule : l'historique n'est pas rejoué."""
    toutes = notes(moteur)
    deja = jouees(racine)
    if deja is None:
        return toutes[-1:]
    return [x for x in toutes if x[0] not in deja]


def marquer(racine: Path, version: str, moteur: Path | None = None) -> bool:
    """Inscrit la note jouée. Refuse une version que le moteur ne livre pas. False si elle l'était déjà."""
    if version not in {v for v, _ in notes(moteur)}:
        raise ValueError(f"aucune note {version!r} dans le moteur (`solo notes` les liste)")
    deja = jouees(racine) or []
    if version in deja:
        return False
    p = racine / REGISTRE
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or "jouees:" not in p.read_text(encoding="utf-8"):
        p.write_text(texte([version]), encoding="utf-8")
    else:
        with p.open("a", encoding="utf-8") as f:
            f.write(f"  - {version}\n")
    return True


def texte(versions: list[str]) -> str:
    return ("# Les notes de version jouées avec toi par /update-assistant : elles ne reviennent plus. Écrit par solo.\n"
            "jouees:\n" + "".join(f"  - {v}\n" for v in versions))


def verifier(texte: str, livree: bool = False) -> list[str]:
    """Les manques d'un message ou d'une note, ou [] s'il se tend tel quel. `livree` : la note part avec le moteur."""
    plat = " ".join(texte.split())
    if "<point" in texte or "<fiches>" in texte:
        return ["le gabarit n'est pas rempli (<point …> ou <fiches> restent)"]
    manques = []
    court = COURT in plat.lower() and len([l for l in texte.splitlines() if l.strip()]) <= 6
    if not court:
        manques += [f"préambule : {nom} (« {motif} » absent)" for nom, motif in PIECES if not re.search(motif, plat, re.I)]
    for n, ligne in enumerate(texte.splitlines(), 1):
        for m in ORDRE.finditer(ligne):
            if not NEGATION.search(ligne[max(0, m.start() - 40):m.start()] + m.group(0)):
                manques.append(f"ligne {n} : un ordre qui écrase (« {m.group(0)} ») — confronter, proposer, sur son oui")
    if livree:
        manques += [f"note publique : {nom} (« {m.group(0)} »)" for motif, nom in PRIVE for m in [re.search(motif, texte, re.I)] if m]
        if not court and "concerne ton instance si" not in plat.lower():
            manques.append("note publique : chaque point dit « Concerne ton instance si … », un signe que l'assistant vérifie")
    return manques


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="solo notes", description=__doc__.split("\n\n")[0])
    a.add_argument("action", nargs="?", choices=["jouee", "verifier"])
    a.add_argument("cible", nargs="?")
    x = a.parse_args(argv)
    if x.action == "verifier":
        manques = verifier(Path(x.cible).read_text(encoding="utf-8"), livree=True)
        print("\n".join(f"⛔ {m}" for m in manques) or "✅ note livrable : rien ne s'écrase, rien de propre à une instance")
        return 1 if manques else 0
    sys.path.insert(0, str(MOTEUR / "socle"))
    import instance
    racine = instance.racine()
    if x.action == "jouee":
        try:
            print(f"✅ note {x.cible} jouée" if marquer(racine, x.cible or "") else f"ℹ️ note {x.cible} déjà jouée")
        except ValueError as e:
            print(f"⛔ {e}")
            return 1
        return 0
    reste = a_jouer(racine)
    if not reste:
        print("✅ aucune note de version à jouer")
        return 0
    for v, p in reste:
        print(f"📝 NOTE DE VERSION {v} — à jouer point par point, sur son oui ; puis `solo notes jouee {v}`\n")
        print(p.read_text(encoding="utf-8").rstrip() + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
