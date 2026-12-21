#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""`solo facon` — « à ma façon » : la surcouche d'une pièce native (21/12/2026).

L'utilisateur fondateur, le 21/12 : « le but de Solo est de pouvoir être customisé ». Avant ce jour, avoir « le sien »
voulait dire écrire une pièce à côté, sous un autre nom, ou copier une commande (`perso detacher`) qui ne suivait
plus les mises à jour. Ici, la pièce native reste où elle est et continue de s'améliorer ; un fichier de l'utilisateur
dit seulement CE QUI CHANGE CHEZ LUI, et passe devant le natif là où ils diffèrent.

  solo facon                 ses surcouches, avec leur état (✅ · ⚠️ le natif a changé depuis · ❌ la pièce n'est plus là)
  solo facon poser <nom>     crée `00-boussole/a-ma-facon/<nom>.md` pour un skill, une commande ou un agent natif posé ici
  solo facon vu <nom>        « j'ai relu ma façon face au natif d'aujourd'hui » : l'avertissement ⚠️ s'éteint

Le fichier est à lui (une mise à jour n'y touche jamais) et vit dans ses données, jamais dans `.claude/` : il ne
masque rien et ne casse aucun lien. Sa tête garde l'empreinte du natif au jour où il a été écrit ou relu : quand le
natif change, la session le dit au démarrage, et rien d'autre ne bouge. Aucune dépendance : le démarrage d'une session
le lit avec le Python de la machine, sans PyYAML (essai réel du 21/12 : avec PyYAML, la ligne se taisait). Ce script n'écrit jamais le contenu d'une
façon : l'assistant l'écrit avec l'utilisateur, sur son oui.
"""
from __future__ import annotations

import hashlib
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402

MOTEUR = Path(__file__).resolve().parents[1]
DOSSIER = "00-boussole/a-ma-facon"
GENRES = (("skill", ".claude/skills/{}/SKILL.md"), ("commande", ".claude/commands/{}.md"), ("agent", ".claude/agents/{}.md"))
NOM = r"[a-z0-9][a-z0-9-]*"


class Refus(ValueError):
    pass


def native(racine: Path, nom: str) -> tuple[str, Path] | None:
    """(genre, fichier) de la pièce native de ce nom posée dans l'instance : un lien vers le moteur, jamais un fichier
    à lui (une pièce à lui se modifie directement)."""
    for genre, motif in GENRES:
        f = racine / motif.format(nom)
        if f.is_file() and (f.is_symlink() or f.parent.is_symlink()):
            return genre, f
    return None


def _empreinte(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()[:12]


def _tete(f: Path) -> dict:
    m = re.match(r"---\n(.*?)\n---\n", f.read_text(encoding="utf-8"), re.S)      # trois clés simples, écrites par `poser`
    return dict(re.findall(r"(?m)^(\w+):[ \t]*(.*?)[ \t]*$", m.group(1))) if m else {}


def lire(racine: Path) -> list[dict]:
    """Ses façons : nom, genre, état (`ok` · `change` : le natif a bougé depuis · `orpheline` : la pièce n'est plus là)."""
    out, base = [], racine / DOSSIER
    for f in sorted(base.glob("*.md")) if base.is_dir() else []:
        if not re.fullmatch(NOM, f.stem):
            continue
        t, n = _tete(f), native(racine, f.stem)
        etat = "orpheline" if not n else "ok" if str(t.get("base") or "") == _empreinte(n[1]) else "change"
        out.append({"nom": f.stem, "genre": n[0] if n else str(t.get("piece") or "").split(":")[0], "etat": etat,
                    "depuis": str(t.get("depuis") or ""), "chemin": f"{DOSSIER}/{f.name}"})
    return out


def poser(racine: Path, nom: str, jour: date | None = None) -> str:
    """Crée le fichier vide de la façon ; Refus si la pièce n'est pas native ici, ou si la façon existe déjà."""
    if not re.fullmatch(NOM, nom):
        raise Refus(f"{nom} : un nom de pièce est en minuscules, chiffres et tirets")
    n = native(racine, nom)
    if not n:
        raise Refus(f"« {nom} » n'est pas une pièce native posée ici (une pièce à toi se modifie directement ; "
                    "un module pas encore activé s'active d'abord)")
    f = racine / DOSSIER / f"{nom}.md"
    if f.exists():
        raise Refus(f"{DOSSIER}/{nom}.md existe déjà : c'est lui qui se modifie")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"---\npiece: {n[0]}:{nom}\ndepuis: {(jour or date.today()).isoformat()}\nbase: {_empreinte(n[1])}\n---\n"
                 f"# {nom}, à ma façon\n\nCe fichier passe devant la pièce native « {nom} » là où ils diffèrent. Le reste "
                 "du natif s'applique tel quel.\n\n## Ce qui change chez moi\n\n", encoding="utf-8")
    return f"{DOSSIER}/{nom}.md"


def vu(racine: Path, nom: str) -> bool:
    """Note que la façon a été relue face au natif d'aujourd'hui. False si la façon ou la pièce manque."""
    f, n = racine / DOSSIER / f"{nom}.md", native(racine, nom)
    if not f.is_file() or not n:
        return False
    texte = f.read_text(encoding="utf-8")
    neuf, k = re.subn(r"(?m)^base: .*$", f"base: {_empreinte(n[1])}", texte, count=1)
    if not k:
        return False
    f.write_text(neuf, encoding="utf-8")
    return True


def demarrage(racine: Path) -> str:
    """La ligne de début de session : ses façons, pour que la session les lise ; "" s'il n'en a aucune."""
    fs = lire(racine)
    if not fs:
        return ""
    cmd = instance.cli()
    l = ["🎨 À ta façon — avant de suivre une de ces pièces natives, lis son fichier : il passe devant le natif. "
         + " · ".join(f"{x['nom']} ({x['chemin']})" for x in fs if x["etat"] != "orpheline")]
    for x in fs:
        if x["etat"] == "change":
            l.append(f"⚠️ « {x['nom']} » : le natif a changé depuis ta façon — relis-la avec lui, puis `{cmd} facon vu {x['nom']}`")
        elif x["etat"] == "orpheline":
            l.append(f"⚠️ « {x['nom']} » : cette pièce native n'est plus posée ici — ta façon ({x['chemin']}) ne sert plus, dis-le-lui")
    return "\n".join(l)


def ecran(racine: Path) -> str:
    fs = lire(racine)
    if not fs:
        return f"Aucune pièce native à ta façon. Pour en poser une : {instance.cli()} facon poser <nom>"
    signe = {"ok": "✅", "change": "⚠️ le natif a changé depuis", "orpheline": "❌ la pièce n'est plus là"}
    return "\n".join(f"{signe[x['etat']]} {x['nom']} ({x['genre']}) — {x['chemin']}, depuis le {x['depuis']}" for x in fs)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    racine = instance.racine().resolve()
    try:
        if not argv:
            print(ecran(racine))
        elif argv[0] == "poser" and len(argv) == 2:
            print(f"✅ posé : {poser(racine, argv[1])} — écris-y seulement ce qui change, avec ses mots, sur son oui")
        elif argv[0] == "vu" and len(argv) == 2:
            if not vu(racine, argv[1]):
                raise Refus(f"aucune façon « {argv[1]} » à relire ici")
            print(f"✅ « {argv[1]} » : relue face au natif d'aujourd'hui")
        elif argv[0] in ("-h", "--help", "aide"):
            print("facon · facon poser <nom> · facon vu <nom> — <nom> : un skill, une commande ou un agent natif posé ici")
        else:
            raise Refus("attendu : facon · facon poser <nom> · facon vu <nom>")
    except Refus as e:
        print(f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
