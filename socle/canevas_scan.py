"""Le scan de division d'un canevas (C-032, 09/12/2026) : ce canevas se suffit-il, ou porte-t-il deux propositions de
valeur ?

L'utilisateur fondateur : « lorsque tu fais une canvas, il faut que tu sois capable aussi […] de la scanner après coup
ou qu'on te propose une canvas, la scanner et dire si cette canvas se suffit à elle-même ou s'il faut la diviser en
plusieurs canvas » ; « on a eu l'objectif de créer un outil et derrière, on désigne des OKR […] ce sont deux canvas
différentes ». Constat : un seul canevas portait le produit à construire ET la stratégie de croissance de l'entreprise
qui le porte ; les cibles de croissance sont entrées dans le cahier des charges du produit, l'OKR s'est rattaché au
produit — et c'est l'utilisateur qui l'a vu, pas l'assistant.

Mécanique puis jugé : ce module RASSEMBLE ce qui se prouve par les données (le canevas, les OKR qui s'y rattachent et
ce qu'ils comptent, une mesure que le produit ne compte pas) et pose les cinq signaux en questions ; c'est l'assistant
qui juge, avec l'utilisateur, et rien ne s'écrit ici. Aucun classement par mots-clés : une liste de mots ne prouve rien.

  solo canevas scan <nom-court>
"""
from __future__ import annotations

from pathlib import Path

# Les cinq signaux de C-032, posés en questions : l'assistant y répond en relisant le canevas, jamais une case à cocher.
SIGNAUX = (
    "Deux publics servis par deux promesses différentes (« Pour qui » × « Ce que j'apporte ») ?",
    "« Ce que ça rapporte » parle-t-il d'un autre que le sujet du canevas (l'entreprise qui porte le produit) ?",
    "Des cibles qui mesurent autre chose que le sujet du canevas (des inscrits, une audience, une notoriété) ?",
    "Un objectif dont le texte nomme une autre entité que le sujet du canevas ?",
    "Un « livrer X » et un « faire grandir Y » dans le même canevas ?",
)
QUESTION = "ce chiffre mesure-t-il le produit, ou l'entreprise qui le porte ?"


def scan(racine: Path, ident: str) -> dict:
    """Ce que les données prouvent, et les questions à juger. N'écrit rien."""
    import canevas
    import objectif_page
    c = next((x for x in canevas.poses(racine) if x["id"] == ident), None)
    if c is None:
        raise canevas.Refus(f"canevas inconnu : « {ident} » (posés : {', '.join(x['id'] for x in canevas.poses(racine)) or 'aucun'})")
    okr = objectif_page.du_canevas(racine, ident)
    preuves: list[str] = []
    hors = _hors_du_produit(racine, ident)
    for rc, mesure in hors:
        preuves.append(f"« {mesure} » ({rc}) : le cahier des charges de ce produit dit qu'il ne le compte pas (« hors du "
                       "produit ») — ce résultat clé mesure autre chose que ce canevas")
    import cahier
    if okr and cahier.chemin(racine, ident).is_file():                # un cahier des charges ouvert : c'est un produit
        preuves.append("ce canevas a un cahier des charges (c'est un produit) et un OKR s'y rattache : " + QUESTION)
    autres = [x for x in canevas.poses(racine) if x["id"] != ident and x["projet"] == c["projet"]]
    return {"canevas": c, "okr": okr, "preuves": preuves, "signaux": list(SIGNAUX), "voisins": autres}


def _hors_du_produit(racine: Path, ident: str) -> list[tuple[str, str]]:
    import cahier
    try:
        j = cahier.lire(racine, ident)
    except cahier.Refus:
        return []
    plan, _ = cahier.okr(racine, j)
    rcs = {r["id"]: r["mesure"] for r in plan["critere"]["resultats"]} if plan else {}
    return [(x["rc"], rcs.get(x["rc"], x["rc"])) for x in (j.get("effet") or {}).get("mesures", [])
            if x.get("fonction") == cahier.HORS_PRODUIT]


def ecran(s: dict) -> str:
    c = s["canevas"]
    o = [f"🔎 SCAN — « {c['nom']} » se suffit-il, ou porte-t-il deux propositions de valeur ?", ""]
    for x in s["okr"]:
        o.append(f"OKR rattaché (« {x['case']} ») : {x['objectif']}")
        o += [f"  · {r['mesure']}" for r in x["resultats"]]
    if s["voisins"]:
        o.append("Autres canevas du même projet : " + ", ".join(f"« {v['nom']} » ({v['id']})" for v in s["voisins"]))
    o += ["", "Ce que les données prouvent :"]
    o += [f"  ⚠️ {p}" for p in s["preuves"]] or ["  rien de mécanique : le jugement seul, sur les questions ci-dessous"]
    o += ["", "À juger, en relisant le canevas (pas une case à cocher) :"]
    o += [f"  {i}. {q}" for i, q in enumerate(s["signaux"], 1)]
    o += ["", "→ un signal vrai : dis-le à l'utilisateur en clair, avec l'avant → après (les lignes qui déménagent, le "
          "canevas qui naît, les renvois entre les deux) ; rien ne s'écrit sans son oui. Aucun : dis-lui que ce canevas "
          "se suffit, en une phrase."]
    return "\n".join(o)
