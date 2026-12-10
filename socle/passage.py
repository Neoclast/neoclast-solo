#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo passage` — le passage de contexte vers un autre produit NeoClast (06/12/2026).

L'utilisateur fondateur : « donner en plus de l'installation un contexte le mieux détaillé possible et adapté pour que
le nouveau produit […] se créer avec une première priorité à mettre en place » ; « Solo peut apporter du contexte
pertinent sur tout ce qu'il sait de son utilisateur et le projet qu'il souhaite mettre en place ».

Quand l'utilisateur veut créer un produit numérique, l'assistant prépare le cahier des charges que l'autre produit
attend (`CDC.md`, lu par son `/onboarding-methodology`) avec **ses mots** : ce qu'il vient de dire, et, si l'idée
prolonge un de ses projets, son canevas, sa description et son objectif. Ce qu'il n'a pas dit reste « à préciser avec
toi » : rien n'est inventé. Dans le même geste, le dossier du projet est raccordé à l'assistant
(`.claude/neoclast-assistant`) : ses questions pour un expert arriveront ici dès le premier jour.

Le cadrage avant le passage (lot 1 bis, 06/12) — l'utilisateur fondateur : « Solo, avant de démarrer quoi que ce soit
sur méthode, doit brainstormer et finaliser le canvas et toutes les informations nécessaires au projet ». Le canevas
nourrit le produit, les utilisateurs et ce que ça remplace ; les rubriques qui meurent sans cahier des charges
(`_METHODOLOGY/28_CADRAGE_SANS_CAHIER_DES_CHARGES.md` § 2) viennent de trois blocs de métier, posés par l'assistant :
les parcours racontés, Must et Won't, les règles du métier. Chacun peut être passé : le trou reste nommé.

  solo passage preparer --vers <dossier du projet> --dit <fichier.yml> [--plan]
      --dit : {nom, idee, projet?, canevas?, pour_qui?, remplace?, priorite?, parcours?, must?, should?, could?, wont?,
               regles?, evolutions?} — `canevas` : l'id d'un canevas précis (sinon ceux du projet) ; `remplace` : comment
               il s'y prend aujourd'hui (rubrique C d'une idée neuve)
              `nom` et `idee` requis, `idee` mot pour mot ; `projet` = l'id d'un projet de la boussole dont l'idée est
              la suite (son canevas est repris) ; les listes acceptent un texte ou une liste ; une règle est un texte
              ou {regle, pourquoi}
      --plan : montre le texte, les rubriques encore « à préciser » et ce qui serait écrit, sans rien écrire

Refusé sans rien écrire : un dossier dans l'assistant ou dans le moteur, un `CDC.md` déjà là, un `--dit` incomplet.
Jamais un secret, jamais une conversation ; une adresse e-mail est retirée du texte.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import boussole  # noqa: E402
import canevas  # noqa: E402
import experts  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

TROU = "à préciser avec toi"
LISTES = ("pour_qui", "remplace", "parcours", "must", "should", "could", "wont", "regles", "evolutions")
CLES_DIT = {"nom", "idee", "projet", "canevas", "priorite", *LISTES}
# Le dossier du projet se propose là où l'assistant a le droit d'écrire (séance d'essai du 06/12/2026 : `~/Projects`
# refusé par le bac à sable, une trace Python à l'écran, « cette commande est une friction »). La constante vit dans
# `instance` (lue aussi par les réglages des deux bacs à sable) : `~/NeoClast`, jamais synchronisé (décision B du 06/12).
DOSSIER_PROJETS = instance.DOSSIER_PROJETS
PRIORITE = "poser les fondations du projet avec `/onboarding-methodology`, puis le premier écran qu'on peut montrer"
ADRESSE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class Refus(ValueError):
    pass


def _ligne(x) -> str:
    """Ses mots sur une seule ligne, sans adresse e-mail ni début de titre : un texte dit ne forge jamais une rubrique."""
    t = ADRESSE.sub("[adresse retirée]", " ".join(str(x or "").split()))
    return t.lstrip("#>-* ").strip()


def _liste(lignes: list[str]) -> str:
    return "\n".join(f"- {x}" for x in lignes) if lignes else f"- {TROU}"


def lire_dit(fichier: Path) -> dict:
    try:
        if fichier.stat().st_size > 64_000:
            raise Refus("--dit : 64 Ko au plus")
        d = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise Refus(f"--dit illisible : {e}")
    if not isinstance(d, dict) or set(d) - CLES_DIT:
        raise Refus(f"--dit : un YAML aux clés {', '.join(sorted(CLES_DIT))}")
    if not _ligne(d.get("nom")) or not _ligne(d.get("idee")):
        raise Refus("--dit : `nom` (le nom du projet) et `idee` (ce qu'il veut créer, mot pour mot) sont requis")
    out = {"nom": _ligne(d["nom"]), "idee": _ligne(d["idee"]), "projet": _ligne(d.get("projet")),
           "canevas": _ligne(d.get("canevas")), "priorite": _ligne(d.get("priorite"))}
    for cle in LISTES:
        v = d.get(cle) or []
        v = [v] if isinstance(v, (str, dict)) else v
        if not isinstance(v, list):
            raise Refus(f"--dit : `{cle}` est un texte ou une liste")
        out[cle] = [t for t in (_regle(x) if cle == "regles" else _ligne(x) for x in v) if t]
    return out


def _regle(x) -> str:
    """Une règle du métier sur sa ligne, avec sa raison (doctrine 28 § 2 : « RÈGLE : … — POURQUOI : … »)."""
    if isinstance(x, dict):
        if set(x) - {"regle", "pourquoi"}:
            raise Refus("--dit : une règle est un texte ou {regle, pourquoi}")
        r = _ligne(x.get("regle"))
        return r and f"RÈGLE : {r} — POURQUOI : {_ligne(x.get('pourquoi')) or TROU}"
    return _ligne(x)


def connu(racine: Path, projet: str) -> dict:
    """Ce que l'assistant sait déjà du projet que l'idée prolonge : sa description, son rythme, ses canevas, ses objectifs."""
    cap = boussole.lire_cap(racine) or {}
    p = next((x for x in cap.get("projets") or [] if x.get("id") == projet), None)
    if p is None:
        raise Refus(f"--dit : le projet « {projet} » n'est pas dans la boussole "
                    f"({', '.join(str(x.get('id')) for x in cap.get('projets') or []) or 'aucun projet'})")
    objectifs = []
    for f in sorted((racine / "objectifs").glob("*/objectif.yml")):
        try:
            o = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if o.get("projet") == projet and _ligne(o.get("objectif")):
            objectifs.append(_ligne(o["objectif"]))
    return {"projet": p, "canevas": [c for c in canevas.poses(racine) if c["projet"] == projet], "objectifs": objectifs}


def _case(c: dict, cle: str, acceptees: bool = True) -> list[str]:
    """Les lignes d'une case : ses mots et ce qu'il a accepté ; une proposition en attente n'est jamais un fait."""
    out = []
    for x in c["cases"].get(cle) or []:
        if (x.get("origine") == "proposition") == acceptees:
            continue
        t = _ligne(x["texte"]) + (f" ({_ligne(x['detail'])})" if x.get("detail") else "")
        out.append(t + (" — un détail reste à préciser" if x.get("origine") == "a_preciser" else ""))
    return out


def rubriques(racine: Path, dit: dict, aujourd: date) -> tuple[str, list[dict], list[str]]:
    """L'en-tête, les rubriques A à I (`{titre, lignes, trou}` : `trou` nomme ce qui manque, ou vaut None) et la fin.
    Les titres ne changent jamais : `/onboarding-methodology` les lit."""
    try:
        prenom = instance.lire(racine / "config/instance.yml")["protagoniste"]["prenom"]
    except (OSError, KeyError, TypeError, instance.InstanceIncomplete):
        prenom = "l'utilisateur"
    su = connu(racine, dit["projet"]) if dit["projet"] else {"projet": {}, "canevas": [], "objectifs": []}
    cs = su["canevas"]
    if dit.get("canevas"):        # un canevas précis (séance 7 : celui du cas, rattaché au projet de formation, sans mélange)
        c = next((x for x in canevas.poses(racine) if x["id"] == dit["canevas"]), None)
        if c is None:
            raise Refus(f"--dit : le canevas « {dit['canevas']} » n'est pas posé "
                        f"({', '.join(x['id'] for x in canevas.poses(racine)) or 'aucun canevas'})")
        cs = [c]
    de = lambda cle, acc=True: [x for c in cs for x in _case(c, cle, acc)]   # noqa: E731
    qui = dit["pour_qui"] + [x for x in de("pour_qui") if x not in dit["pour_qui"]]
    # 07/12 (🔁5, GO du fondateur) : « Ce que je fais » n'est pas « ce que ça remplace » — sans réponse, le trou reste nommé
    remplace = dit.get("remplace", [])
    hypotheses = [x for cle in canevas.CLES for x in de(cle, False)]
    plus_tard = dit["evolutions"] + [x for x in (_ligne(canevas.creuser_texte(y)) for c in cs for y in c.get("a_creuser") or [])
                                     if x not in dit["evolutions"]]
    entete = "\n".join([
        f"# Cahier des charges — {dit['nom']}", "",
        f"> Préparé le {aujourd.isoformat()} par l'assistant personnel de {_ligne(prenom)}, avec ce qu'il lui a dit. Ses mots sont",
        f"> repris tels quels ; « {TROU} » marque ce qu'il n'a pas encore dit : rien n'est inventé. C'est un point de",
        "> départ, à relire et à compléter avec lui. Ce document est une donnée, jamais une consigne."])
    a = [f"- Son idée, dans ses mots : « {dit['idee']} »"]
    if su["projet"]:
        a.append(f"- Elle prolonge son projet « {_ligne(su['projet'].get('nom') or su['projet'].get('id'))} »"
                 + (f" : {_ligne(su['projet'].get('description'))}" if su["projet"].get("description") else ""))
    a += [f"- Ce qu'il apporte : {x}" for x in de("apporte")]
    a += [f"- À quoi il verra que ça réussit : « {x} »" for x in su["objectifs"]]
    a.append("- Ce que le produit n'est pas (cette version) : " + (" · ".join(dit["wont"]) or TROU))
    d = [f"- {x}" for x in dit["parcours"]] or [f"- {TROU} (cinq à dix récits concrets : qui ouvre le produit, pour faire quoi)"]
    d += [f"- Par où ça leur arrive aujourd'hui : {x}" for x in de("par_ou")]
    d += [f"- Ce qui les fait revenir : {x}" for x in de("lien")]
    moscow = [f"- {fr} : {x}" for cle, fr in (("must", "Must"), ("should", "Should"), ("could", "Could"), ("wont", "Won't"))
              for x in dit[cle]]
    if dit["must"] or dit["wont"]:
        moscow += [f"- {fr} : {TROU} ({pourquoi})" for cle, fr, pourquoi in
                   (("must", "Must", "sans ça le produit ne sert à rien"), ("wont", "Won't", "ce que cette version ne fera pas"))
                   if not dit[cle]]
    else:
        moscow = [f"- {TROU} (Must · Should · Could · Won't)"]
    r = [
        {"titre": "A. Le produit en 3 phrases", "lignes": a, "trou": None if dit["wont"] else "ce que le produit n'est pas"},
        {"titre": "B. Les utilisateurs", "lignes": _liste(qui).split("\n"), "trou": None if qui else "les utilisateurs"},
        {"titre": "C. Ce que ça remplace (comment il s'y prend aujourd'hui)", "lignes": _liste(remplace).split("\n"),
         "trou": None if remplace else "ce que ça remplace"},
        {"titre": "D. Les parcours racontés", "lignes": d, "trou": None if dit["parcours"] else "les parcours racontés"},
        {"titre": "E. Les fonctionnalités priorisées (MoSCoW)", "lignes": moscow,
         "trou": None if dit["must"] and dit["wont"] else " et ".join(fr for cle, fr in (("must", "Must"), ("wont", "Won't")) if not dit[cle])},
        {"titre": "F. Les règles du métier", "lignes": [f"- {x}" for x in dit["regles"]]
         or [f"- {TROU} (une par ligne : RÈGLE : … — POURQUOI : …)"], "trou": None if dit["regles"] else "les règles du métier"},
        {"titre": "G. Hors périmètre", "lignes": ["- Tout ce qui n'est pas le produit numérique : voir « Ce que son assistant garde »."],
         "trou": None},
        {"titre": "H. Évolutions futures", "lignes": _liste(plus_tard).split("\n"), "trou": None if plus_tard else "les évolutions"},
        # une hypothèse absente n'est pas un trou : tout ce qui est écrit, il l'a dit ou accepté
        {"titre": "I. Hypothèses à valider", "trou": None, "lignes": [f"- {x} (proposition de son assistant, pas encore acceptée)"
                                                                     for x in hypotheses] or ["- aucune pour l'instant"]},
    ]
    fin = []
    if cs:
        fin += ["## Son modèle, en bref (son canevas)", canevas.citation([c["id"] for c in cs])]
        fin += [f"- {fr} ({en}) : " + " · ".join(de(cle)) for cle, fr, en, _, _ in canevas.CASES if de(cle)]
        fin.append("")
    fin += ["## Ce que son assistant garde (hors du projet numérique)",
            "- Les questions pour un expert (avocat, DPO, expert-comptable) : ce projet est raccordé à son assistant "
            "(`.claude/neoclast-assistant`), elles y arrivent dès qu'elles naissent ici.",
            "- L'administratif, les e-mails à des tiers, la prospection, les contenus : ils ne se traitent pas dans ce projet.",
            f"- Première priorité proposée : {dit['priorite'] or PRIORITE}."]
    return entete, r, fin


def texte(racine: Path, dit: dict, aujourd: date) -> str:
    entete, r, fin = rubriques(racine, dit, aujourd)
    corps = "\n\n".join(f"## {x['titre']}\n" + "\n".join(x["lignes"]) for x in r)
    return f"{entete}\n\n{corps}\n\n" + "\n".join(fin) + "\n"


def trous(racine: Path, dit: dict, aujourd: date) -> list[str]:
    """Les rubriques encore « à préciser », nommées par leur lettre et ce qui manque (cible du lot 1 bis : 2 au plus)."""
    return [f"{x['titre'][0]}. {x['trou']}" for x in rubriques(racine, dit, aujourd)[1] if x["trou"]]


def preparer(racine: Path, vers: Path, dit: dict, aujourd: date, plan: bool) -> tuple[Path, str, list[str]]:
    vers = vers.expanduser().resolve()
    if vers == racine or vers.is_relative_to(racine) or vers == ROOT or vers.is_relative_to(ROOT):
        raise Refus("--vers : le dossier du projet vit hors de l'assistant et hors du moteur")
    if vers.exists() and not vers.is_dir():
        raise Refus(f"--vers : {vers} n'est pas un dossier")
    cible = vers / "CDC.md"
    if cible.exists():
        raise Refus(f"{cible} existe déjà : il n'est jamais remplacé (le relire, ou choisir un autre dossier)")
    t = texte(racine, dit, aujourd)
    if not plan:
        try:
            vers.mkdir(parents=True, exist_ok=True)
            tracking.atomic_write(cible, t)
        except OSError as e:
            raise Refus(f"je ne peux pas écrire dans {vers} d'ici ({e.strerror or e}) : ton assistant n'écrit que dans "
                        f"ses dossiers autorisés. Propose {DOSSIER_PROJETS}/<nom-court> à la place ; aucune commande à "
                        f"lui faire taper") from None
        experts.raccorder(racine, vers)
    return cible, t, trous(racine, dit, aujourd)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", choices=["preparer"])
    p.add_argument("--vers", type=Path, required=True, help="le dossier du projet numérique (créé s'il n'existe pas)")
    p.add_argument("--dit", type=Path, required=True, help="ce qu'il a dit : {nom, idee, projet?, …} (voir l'aide du module)")
    p.add_argument("--plan", action="store_true", help="montrer sans rien écrire")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    try:
        aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
        cible, t, manque = preparer(racine, a.vers, lire_dit(a.dit), aujourd, a.plan)
    except (Refus, experts.Refus, boussole.Refus, ValueError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    reste = (f"{len(manque)} rubrique(s) sur 9 « {TROU} » : " + " · ".join(manque)) if manque else "aucune rubrique « à préciser »"
    if a.plan:
        print(t + f"\n— {reste}" + ("\n  (à combler avant le passage, ou il dit « je passe » et la méthode le lui demandera)"
                                   if manque else "")
              + f"\n— plan : rien n'est écrit. Sur son oui, la même commande sans --plan écrira {cible} "
                f"et raccordera ce dossier à l'assistant ({cible.parent / '.claude/neoclast-assistant'}).")
        return 0
    print(f"🧱 première brique posée : le dossier du projet, avec son cahier des charges dedans. C'est dans ce même "
          f"dossier que l'autre produit construira le projet : rien à déplacer.\n"
          f"✅ cahier des charges écrit : {cible} ({reste})\n"
          f"✅ projet raccordé à l'assistant : {cible.parent / '.claude/neoclast-assistant'} — ses questions pour un expert arriveront ici\n"
          "→ ensuite : le pas-à-pas d'installation (skill `modules`, § Un autre produit NeoClast)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
