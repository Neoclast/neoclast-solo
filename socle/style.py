#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""« Ça me ressemble, garde-le » (28/11/2026, lot 2 de la boussole) : après n'importe quelle action, un texte que
l'utilisateur a écrit ou dit lui-même se garde mot pour mot, et son style s'affine.

« Tout au long de chaque action, il faut en profiter pour peaufiner son style vocal ou écrit si l'utilisateur juge
qu'il a écrit ou parlé avec un style qui le définit bien. »

    solo style garder --texte <fichier> --mode ecrit|oral --origine <action> --sujet "<deux ou trois mots>"
    solo style                      les textes gardés, et l'état de ses deux lois (écrit, oral)

Le texte est copié mot pour mot dans `<dossier>/plume/exemples/AAAA-MM-JJ-<origine>-<mode>-<sujet>.md` (le même
dossier que les réponses de formation gardées). Rien d'autre n'est écrit : la règle de style se propose (agent
greffier), et `plume/ton-de-voix.md` (l'écrit) ou `plume/expression-orale.md` (l'oral) ne bougent que sur son accord.
Seul un texte que l'utilisateur a jugé ressemblant se garde : rien n'est relevé sans ce geste.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formation_fiche  # noqa: E402  (son verrou : /formation garde aussi dans plume/exemples)
import frontmatter  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

MODES = {"ecrit": "plume/ton-de-voix.md", "oral": "plume/expression-orale.md"}
ORIGINES = ("boussole", "promoter", "matin", "message", "post", "objectif", "formation", "autre")
EXEMPLES = "plume/exemples"
TEXTE_MAX = 50_000                  # octets : un texte qui lui ressemble, pas un document
# le texte gardé, quel que soit son auteur : « **Son texte** : » (ce module) ou « **Sa réponse** (…) : » (/formation)
TEXTE_GARDE = re.compile(r"\*\*(?:Son texte|Sa réponse)\*\*(?: \([^)]*\))? :\n\n(.*)\Z", re.S)


class Refus(ValueError):
    pass


def _slug(texte: str) -> str:
    base = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return "-".join("".join(c if c.isalnum() else " " for c in base).split()[:6])


def _exemples(racine: Path) -> Path:
    try:
        return tracking.local(racine, f"{instance.dossier(racine)}/{EXEMPLES}")   # jamais hors de l'instance
    except tracking.Invalid:
        raise Refus("le dossier des exemples sort de l'instance : vérifie `protagoniste.dossier` et plume/exemples")


def empreinte(texte: str) -> str:
    return hashlib.sha256(unicodedata.normalize("NFC", texte.strip()).encode()).hexdigest()[:16]


def _deja(racine: Path, propre: str) -> str | None:
    """Le fichier qui garde déjà ce texte — par son empreinte, ou (fichier d'avant l'empreinte, ou de /formation) par
    son corps lu sous l'un des deux intitulés (sécurisation L10 : un doublon ne passe plus d'un module à l'autre)."""
    e = empreinte(propre)
    for g in gardes(racine):
        if g.get("empreinte") == e:
            return g["fichier"]
        m = TEXTE_GARDE.search(frontmatter.lire_brut(racine / g["fichier"])[1])
        if m and empreinte(m.group(1)) == e:
            return g["fichier"]
    return None


def gardes(racine: Path) -> list[dict]:
    d = _exemples(racine)
    out = []
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        try:
            fm, _ = frontmatter.lire_brut(p)
        except frontmatter.Illisible:
            continue
        if fm.get("type") == "exemple":
            out.append({**fm, "fichier": str(p.relative_to(racine.resolve()))})
    return out


def garder(racine: Path, texte: str, mode: str, origine: str, sujet: str, aujourd: date) -> Path:
    """Copie mot pour mot le texte jugé ressemblant. Refuse un texte vide, un mode ou une origine inconnus, un sujet
    sans mot, et le même texte gardé deux fois."""
    if mode not in MODES:
        raise Refus(f"--mode : {' ou '.join(MODES)} (l'écrit nourrit le ton de voix, l'oral l'expression orale)")
    if origine not in ORIGINES:
        raise Refus(f"--origine : l'une de {', '.join(ORIGINES)}")
    if not texte.strip():
        raise Refus("le texte est vide : rien à garder")
    s = _slug(sujet)
    if not s:
        raise Refus("--sujet : deux ou trois mots qui disent de quoi parle le texte")
    if "\n" in sujet:
        raise Refus("--sujet tient sur une ligne")
    d = _exemples(racine)
    propre = texte.strip("\n")
    try:
        prenom = instance.lire(racine / "config/instance.yml")["protagoniste"]["prenom"]
    except (KeyError, TypeError, instance.InstanceIncomplete):
        raise Refus("config/instance.yml : le prénom manque (protagoniste.prenom)")
    with formation_fiche.verrou(racine):             # le même verrou que /formation : deux gardes ne se croisent pas
        if (deja := _deja(racine, propre)):
            raise Refus(f"ce texte est déjà gardé ({deja})")
        base = f"{aujourd.isoformat()}-{origine}-{mode}-{s}"
        p, n = d / f"{base}.md", 1
        while p.exists():
            n += 1
            p = d / f"{base}-{n}.md"
        tracking.atomic_write(p, _rendu(propre, mode, origine, sujet, prenom, aujourd))
    return p


def _rendu(propre: str, mode: str, origine: str, sujet: str, prenom: str, aujourd: date) -> str:
    comment = "dit à voix haute" if mode == "oral" else "écrit"
    matiere = ("Dicté : matière pour `plume/expression-orale.md` (les défauts de la dictée ne sont pas son style)."
               if mode == "oral" else "Écrit : matière pour `plume/ton-de-voix.md`.")
    corps = (f"# Texte gardé — {sujet.strip()} ({comment}, pendant : {origine})\n\n"
             f"> Gardé le {aujourd:%d/%m/%Y} par {prenom} : « ça me ressemble ». Mot pour mot, jamais retouché.\n"
             f"> {matiere} Une règle de style ne s'y écrit que sur son accord.\n\n"
             f"**Son texte** :\n\n{propre}\n")
    meta = {"type": "exemple", "origine": origine, "mode": mode, "sujet": sujet.strip(), "cree": aujourd.isoformat(),
            "empreinte": empreinte(propre)}
    return frontmatter.rendre(meta, corps)


def lois(racine: Path) -> dict:
    """L'état des deux lois : présente, vide (en-tête seul) ou absente. Lu par les agents qui écrivent pour lui."""
    out = {}
    for mode, rel in MODES.items():
        try:
            p = tracking.local(racine, f"{instance.dossier(racine)}/{rel}")   # jamais hors de l'instance, même en lecture
        except tracking.Invalid:
            out[mode] = "hors de l'instance"
            continue
        if not p.is_file():
            out[mode] = "absente"
            continue
        lignes = [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith(("#", ">"))]
        out[mode] = "vide" if not lignes else f"{len(lignes)} ligne(s)"
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "garder"], default="liste")
    p.add_argument("--texte", type=Path, help="le fichier qui porte son texte (jamais un texte libre entre guillemets)")
    p.add_argument("--mode", help="ecrit ou oral")
    p.add_argument("--origine", help=f"l'action pendant laquelle il l'a écrit ou dit : {', '.join(ORIGINES)}")
    p.add_argument("--sujet", help="deux ou trois mots")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "garder":
            if not a.texte or not a.texte.is_file():
                raise Refus("--texte <fichier> : son texte, mot pour mot")
            if a.texte.stat().st_size > TEXTE_MAX or any(x.startswith(".") for x in a.texte.resolve().parts[1:]):
                raise Refus(f"--texte : un fichier de {TEXTE_MAX // 1000} Ko au plus, hors d'un dossier caché")
            f = garder(racine, a.texte.read_text(encoding="utf-8"), a.mode or "", a.origine or "", a.sujet or "", aujourd)
            print(f"✅ gardé mot pour mot : {f.relative_to(racine)} — greffier propose la règle ; "
                  f"{MODES[a.mode]} ne change que sur ton accord")
        else:
            g = gardes(racine)
            print("\n".join(f"- {x['fichier']} · {x.get('mode', '?')} · {x.get('origine', '?')}" for x in g)
                  or "Aucun texte gardé pour l'instant.")
            print(" · ".join(f"{m} : {MODES[m]} {e}" for m, e in lois(racine).items()))
    except (Refus, tracking.Invalid, frontmatter.Illisible, instance.InstanceIncomplete) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
