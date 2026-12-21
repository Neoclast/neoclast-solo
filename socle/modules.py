#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo modules` — ce que l'assistant sait faire, et ce qu'il peut apprendre en un geste (20/11/2026).

Une demande hors des modules actifs (« mets-toi à la vidéo ») ne reçoit jamais « je ne sais pas faire » : le module
qui y répond est trouvé par ses déclencheurs (`modules.yml` § declencheurs), avec ses prérequis, et la commande qui
l'active. L'activation reste un geste de l'utilisateur : le plan d'abord, puis son « oui ».

  solo modules                        les modules actifs et ceux qu'on peut activer
  solo modules --pour "<phrase>"      le ou les modules qui répondent à la demande, et comment les activer ; à défaut,
                                      l'autre produit NeoClast qui y répond (`modules.yml` § produits, 06/12/2026)
  solo modules taire <produit>        ne plus proposer ce produit (réversible : `modules reproposer <produit>`)
  --json                              la même chose, pour une autre commande
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402


def _plat(s: str) -> str:
    """Minuscules, sans accents ni ponctuation : « Mets-toi à la VIDÉO ! » → « mets toi a la video »."""
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())


def table() -> dict:
    return yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8")) or {}


def normaliser(noms, t: dict | None = None) -> list[str]:
    """Les noms de modules, les anciens lus comme les nouveaux (`modules.yml` § anciens, 19/12/2026 : jobs → pipeline ;
    famille n'est plus un module), sans doublon, dans l'ordre."""
    anciens = (t if t is not None else table()).get("anciens") or {}
    return [m for m in dict.fromkeys(str(anciens.get(n, n) or "") for n in noms) if m]


def cherche(rep: dict | None) -> bool:
    """La question 5 de /installer (« Cherches-tu un emploi ou des missions ? ») a reçu autre chose qu'un non."""
    return str((rep or {}).get("recherche") or "").strip().lower() not in ("", "non", "no", "false", "…")


def cherche_instance(cible: Path, ajouts) -> bool:
    """Pour un ajout à une instance : demander `jobs` (« chercher un emploi ») vaut recherche ; sinon sa réponse 5."""
    if "jobs" in ajouts:
        return True
    try:
        return cherche(yaml.safe_load((cible / "00-boussole/reponses-installation.yml").read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, AttributeError):
        return False


def choisis(cible: Path, t: dict) -> set:
    """Les modules qu'il a choisis à l'installation (ses réponses), anciens noms lus au nouveau. Depuis que la prospection
    est native (21/12/2026), la ligne `modules:` ne dit plus s'il l'a voulue : seul un module natif CHOISI amène ceux qui
    viennent avec lui (`vient_avec`). Sans réponses gardées, rien n'est amené : le doute n'ajoute rien chez quelqu'un."""
    try:
        rep = yaml.safe_load((cible / "00-boussole/reponses-installation.yml").read_text(encoding="utf-8")) or {}
        return set(normaliser([str(m) for m in rep.get("modules") or []], t))
    except (OSError, yaml.YAMLError, AttributeError, TypeError):
        return set()


def configs(module: str, t: dict, recherche: bool) -> list[str]:
    """Les lois d'un module à poser. `jobs` (la veille des offres, chaque matin) seulement pour qui cherche un emploi
    ou des missions : depuis que jobs a rejoint pipeline (19/12/2026), qui cherche des clients ne la reçoit pas."""
    return [c for c in t["modules"][module].get("configs") or [] if c != "jobs" or recherche]


def actifs(racine: Path) -> list[str]:
    p = racine / "config/instance.yml"
    if not p.is_file():
        return []
    inst = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return normaliser(m.strip() for m in str(inst.get("modules") or "").split(",") if m.strip())


TUS = Path("config/produits.yml")   # {tus: {method: "AAAA-MM-JJ"}} : « ne me le repropose plus », dit par l'utilisateur


def _fichier(racine: Path) -> dict:
    try:
        d = yaml.safe_load((racine / TUS).read_text(encoding="utf-8")) or {}
        return d if isinstance(d, dict) else {}
    except (OSError, yaml.YAMLError):
        return {}


def _ecrire(racine: Path, d: dict) -> None:
    (racine / TUS).parent.mkdir(parents=True, exist_ok=True)
    (racine / TUS).write_text("# Les produits NeoClast que l'utilisateur ne veut plus se voir proposer (`modules taire`),\n"
                              "# et les canevas sur lesquels l'autre produit a déjà été proposé (une fois, sans insister).\n"
                              + yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")


def tus(racine: Path) -> dict:
    d = _fichier(racine).get("tus") or {}
    return d if isinstance(d, dict) else {}


def taire(racine: Path, produit: str, tu: bool) -> None:
    if produit not in (table().get("produits") or {}):
        raise ValueError(f"produit inconnu : « {produit} » (connus : {', '.join(table().get('produits') or {}) or 'aucun'})")
    d = tus(racine)
    if tu:
        d[produit] = date.today().isoformat()
    else:
        d.pop(produit, None)
    _ecrire(racine, _fichier(racine) | {"tus": d})


def pour_canevas(racine: Path, ident: str, textes: list[str]) -> list[dict]:
    """Séance d'essai du 07/12 (« qu'il n'ait pas besoin de te tirer les vers du nez ») : un canevas qui parle d'un produit
    numérique fait proposer l'autre produit par le moteur, une fois par canevas, jamais un produit tu. Les produits
    rendus sont notés « proposés » sur ce canevas : la pose suivante n'en redit rien."""
    phrase = " " + " ".join(_plat(t) for t in textes if t) + " "
    trouves = produits(racine, phrase)
    if not trouves:
        return []
    d = _fichier(racine)
    proposes = d.get("proposes") if isinstance(d.get("proposes"), dict) else {}
    neufs = [x for x in trouves if ident not in (proposes.get(x["produit"]) or [])]
    if neufs:
        for x in neufs:
            proposes[x["produit"]] = [*(proposes.get(x["produit"]) or []), ident]
        _ecrire(racine, d | {"proposes": proposes})
    return neufs


def produits(racine: Path, phrase: str) -> list[dict]:
    """Les autres produits NeoClast dont un déclencheur est dans la phrase, sauf ceux qu'il a demandé de taire."""
    deja = tus(racine)
    return [{"produit": k, "nom": d.get("nom") or k, "perimetre": d.get("perimetre") or "", "apporte": d.get("apporte") or [],
             "page": d.get("page") or ""}
            for k, d in (table().get("produits") or {}).items()
            if k not in deja and any(f" {_plat(x)} " in phrase for x in d.get("declencheurs") or [])]


def _a_poser(m: str, t: dict, deja: list[str]) -> list[str]:
    """Le module et ses prérequis absents, dans l'ordre où ils s'activent (les prérequis d'abord)."""
    out: list[str] = []

    def visiter(x: str) -> None:
        for r in t[x].get("requiert") or []:
            visiter(r)
        if x not in deja and x not in out:
            out.append(x)
    visiter(m)
    return out


def etat(racine: Path, pour: str | None = None) -> dict:
    t = table()["modules"]
    deja = actifs(racine)
    try:
        cmd = f"python3 scripts/{instance.lire(racine / 'config/instance.yml')['cli']}.py"
    except (OSError, instance.InstanceIncomplete):
        cmd = "solo"
    phrase = f" {_plat(pour)} " if pour else ""
    lignes = []
    for m, d in t.items():
        decl = [str(x) for x in (d.get("declencheurs") or []) + (d.get("declencheurs_recherche") or [])]
        if pour and not any(f" {_plat(x)} " in phrase for x in decl):
            continue
        if not pour and (m in deja or not decl):
            continue
        poser = _a_poser(m, t, deja)
        # 19/12 : jobs a rejoint pipeline ; qui a la prospection sans la veille des offres l'ajoute par « --ajouter jobs »
        recherche = bool(pour) and m in deja and not (racine / "config/jobs.yml").exists() and any(
            f" {_plat(x)} " in phrase for x in d.get("declencheurs_recherche") or [])
        poser = ["jobs"] if recherche else poser
        lignes.append({"module": m, "actif": m in deja and not recherche, "commandes": d.get("commandes") or [], "a_activer": poser,
                       "activer": f"{cmd} init . --ajouter {','.join(poser)}" if poser else None})
    return {"actifs": deja, "pour": pour, "modules": lignes, "produits": produits(racine, phrase) if pour else []}


def ecran(e: dict) -> str:
    if e["pour"] is None:
        out = [f"🧩 Modules actifs : {', '.join(e['actifs']) or '—'}"]
        if e["modules"]:
            out.append("À activer en un geste (le plan d'abord, puis ton « oui ») :")
            out += [f"- {x['module']} ({', '.join('/' + c for c in x['commandes']) or 'sans commande'}) → "
                    f"`{x['activer']} --plan`" for x in e["modules"]]
        return "\n".join(out) + "\n"
    autres = [f"💎 un autre produit NeoClast y répond : {x['nom']} — {x['perimetre']}\n   " + "\n   ".join(x["apporte"])
              + f"\n   → à proposer une fois, sans insister (skill `modules`, § Un autre produit NeoClast) ; sa page : {x['page']}"
              for x in e.get("produits") or []]
    if not e["modules"]:
        if autres:
            return f"🧩 « {e['pour']} » : aucun module de ton assistant ne répond à cette demande.\n" + "\n".join(autres) + "\n"
        return f"🧩 « {e['pour']} » : aucun module ne répond à cette demande — la faire avec les modules actifs, ou la noter\n"
    out = []
    for x in e["modules"]:
        cmds = ", ".join("/" + c for c in x["commandes"]) or "ses fiches"
        if x["actif"]:
            out.append(f"✅ {x['module']} est actif : {cmds}")
        else:
            out.append(f"🧩 {x['module']} n'est pas encore activé ({cmds}) — à proposer : `{x['activer']} --plan`, "
                       f"puis sur le « oui » la même commande sans --plan, et une nouvelle session"
                       + (f" (avec {', '.join(y for y in x['a_activer'] if y != x['module'])}, requis)"
                          if len(x["a_activer"]) > 1 else ""))
    return "\n".join(out + autres) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["taire", "reproposer"])
    p.add_argument("produit", nargs="?")
    p.add_argument("--pour", help="la demande de l'utilisateur, telle qu'il l'a dite")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if a.action:
        try:
            taire((a.racine or instance.racine()).resolve(), a.produit or "", a.action == "taire")
        except ValueError as x:
            print(f"⛔ rien n'est écrit : {x}")
            return 2
        print(f"✅ {a.produit} : " + ("je ne te le proposerai plus (pour revenir en arrière : `modules reproposer "
                                      f"{a.produit}`)" if a.action == "taire" else "je pourrai te le proposer à nouveau"))
        return 0
    e = etat((a.racine or instance.racine()).resolve(), a.pour)
    print(json.dumps(e, ensure_ascii=False, indent=1) if a.json else ecran(e), end="" if not a.json else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
