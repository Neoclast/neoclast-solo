#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""`solo mode` — économe ou rapide : faire une chose à la fois, ou un agent par domaine en fond (21/12/2026).

L'utilisateur fondateur, le 21/12 : « pour un utilisateur qui a un forfait à 20 € et un utilisateur qui a un forfait à
plus de 100 € […] deux types de scénarios possibles, un économe et un moins économe mais rapide ».

  solo mode             le mode en cours, et ce qu'il change
  solo mode rapide      le matin, un agent par domaine travaille en fond pendant qu'il fait autre chose : plus de consommation
  solo mode econome     une chose à la fois, un domaine après l'autre (le défaut)
  solo mode demo        la ligne « 🎬 À MONTRER UNE FOIS » du matin, tant que le travail en fond ne lui a pas été montré
  solo mode demo vue    c'est montré (ou refusé) : la ligne ne revient plus

Le choix ne se pose pas à l'installation (décision du 21/12, après une première mesure : la vague 1 en rapide gagnait
peu de temps pour nettement plus de consommation ; la vague 2, sur trois candidatures ouvertes, ne gagnait rien et
consommait bien plus) : économe d'office, rapide à sa demande. Redéfini le même jour, sur ses mots (« la philosophie
de solo est de pouvoir justement faire plusieurs actions en même temps ») et une troisième mesure (un agent par domaine
le matin : plus court, un peu plus de consommation) : le parallèle se coupe par domaine, jamais par élément d'un même
domaine. Chaque mesure tient à un seul essai : elle donne un sens, pas un taux, et le produit n'annonce aucun chiffre.
Un seul fichier, `config/mode.yml`, à lui (une mise à jour n'y touche pas). Ce script ne lance rien : `/morning-routine`
(« Le matin en fond ») et la porte `/opportunity` le lisent. Dans les deux modes : la collecte par script, un seul tri, rien de rédigé avant son « j'y
vais », un côté sans cible ne part pas, rien ne part sans lui. Sous Codex, le travail en parallèle n'est pas mesuré :
le mode rapide y est noté, et la porte travaille en économe. Aucune dépendance (lu aussi par la page).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402

FICHIER = "config/mode.yml"
MODES = {"econome": "économe — une chose à la fois, un domaine après l'autre : plus long, moins de consommation",
         "rapide": "rapide — le matin, un agent par domaine travaille en fond pendant que tu fais autre chose : plus de consommation"}


def lire(racine: Path) -> str:
    """Le mode posé (`econome` par défaut, et pour toute valeur inconnue)."""
    try:
        m = re.search(r"(?m)^mode:[ \t]*(\w+)", (racine / FICHIER).read_text(encoding="utf-8"))
    except OSError:
        return "econome"
    return m.group(1) if m and m.group(1) in MODES else "econome"


def _outil(racine: Path) -> str:
    try:
        m = re.search(r"(?m)^outil:[ \t]*([\w-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
    except OSError:
        return "claude"
    return m.group(1) if m else "claude"


def effectif(racine: Path) -> str:
    """Le mode que la porte joue vraiment : `rapide` seulement hors de Codex (parallèle non mesuré là-bas)."""
    return "econome" if _outil(racine) == "codex" else lire(racine)


def _champ(racine: Path, nom: str) -> str:
    try:
        m = re.search(rf"(?m)^{nom}:[ \t]*([\d-]+)", (racine / FICHIER).read_text(encoding="utf-8"))
    except OSError:
        return ""
    return m.group(1) if m else ""


def _ecrire(racine: Path, mode: str, depuis: str, demo: str) -> None:
    f = racine / FICHIER
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# La façon de travailler : econome (défaut, une chose à la fois) ou rapide (un agent par domaine, en fond).\n"
                 f"# Changé par `mode <nom>`.\nmode: {mode}\ndepuis: {depuis}\n" + (f"demo: {demo}\n" if demo else ""), encoding="utf-8")


def poser(racine: Path, mode: str, jour: date | None = None) -> None:
    if mode not in MODES:
        raise ValueError(f"mode inconnu : {mode} (econome · rapide)")
    _ecrire(racine, mode, (jour or date.today()).isoformat(), _champ(racine, "demo"))


def demo_vue(racine: Path, jour: date | None = None) -> None:
    """Montré une fois, ou refusé : la ligne du matin ne revient plus. Le mode posé ne change pas."""
    j = (jour or date.today()).isoformat()
    _ecrire(racine, lire(racine), _champ(racine, "depuis") or j, j)


def demo(racine: Path) -> str:
    """La ligne du matin qui propose de MONTRER le travail en fond, une seule fois (21/12/2026, ses mots : « montrer
    comment, grâce à son assistant, on est capable de faire sa formation pendant que derrière, un travail est en train
    d'opérer »). Vide sous Codex, en mode rapide (il l'a déjà), une fois montrée, et tant que l'assistant n'a rien
    appris (aucune action au suivi : le premier matin fait une seule chose)."""
    if _outil(racine) == "codex" or lire(racine) == "rapide" or _champ(racine, "demo"):
        return ""
    try:
        if not json.loads((racine / "suivi/etat.json").read_text(encoding="utf-8")).get("actions"):
            return ""
    except (OSError, ValueError, AttributeError):
        return ""
    return ("🎬 À MONTRER UNE FOIS — le travail en fond : deux agents avancent pendant qu'il fait autre chose "
            f"(sur son oui ; puis `{instance.cli()} mode demo vue`)")


def ecran(racine: Path) -> str:
    m, cmd = lire(racine), instance.cli()
    l = [f"Mode {MODES[m]}."]
    if m == "rapide" and effectif(racine) != "rapide":
        l.append("Sous Codex, le travail en parallèle n'est pas mesuré : la porte travaille en économe.")
    autre = "econome" if m == "rapide" else "rapide"
    l.append(f"Pour changer : {cmd} mode {autre}")
    return "\n".join(l)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    racine = instance.racine().resolve()
    if not argv:
        print(ecran(racine))
        return 0
    if argv == ["demo"]:
        if (ligne := demo(racine)):
            print(ligne)
        return 0
    if argv == ["demo", "vue"]:
        demo_vue(racine)
        print("✅ Montré : la ligne du matin ne revient plus. " + ecran(racine).splitlines()[0])
        return 0
    if len(argv) == 1 and argv[0] in MODES:
        poser(racine, argv[0])
        print("✅ " + ecran(racine))
        return 0
    print("⛔ attendu : mode · mode rapide · mode econome · mode demo · mode demo vue")
    return 1


if __name__ == "__main__":
    sys.exit(main())
