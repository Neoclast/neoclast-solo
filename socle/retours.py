#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo retours` — la boucle de retour des publications (C-034, 09/12/2026).

L'utilisateur fondateur : « on va mettre des posts et […] tu devrais être censé comprendre que ces posts vont apporter
des statistiques […] le nombre de vues, le nombre de commentaires, […] de réactions, […] vont devoir être aussi
analysées » ; « Solo doit être assez intelligent pour comprendre que là on est dans une stratégie, il a compris qu'il y
allait avoir des posts, et peu importe les outils ». Constat : une stratégie de publication complète, et une section
« mesurer » qui comptait les publications sans jamais relever ce qu'elles donnaient.

Indépendant des réseaux : la méthode connaît « une publication » (celles que `/editorial` a déjà rangées dans
`publies/`, avec leur lien — une seule source) et « ses chiffres » (vues, réactions, commentaires, et ce que le canal
offre de plus : les clés sont libres). Le canal se lit dans le frontmatter (`canal`), sinon dans l'adresse ; aucune
liste de réseaux codée ici. Aucun chiffre deviné : chaque relevé porte sa source (« capture du 09/12 », « export
CSV »…) et sa date ; un canal illisible est dit illisible, jamais compté zéro. L'analyse rend une décision par
publication — garder · ajuster · arrêter · attendre le prochain relevé —, écrite par l'utilisateur, jamais devinée.

  solo retours                       le relevé sans LLM : chaque publication, son dernier relevé, ce qui est dû
  solo retours --dit <fichier.yml>   écrit les relevés et les décisions dits par l'utilisateur (`--aide`)
  solo retours --csv <fichier.csv> --source "…"   un export du réseau : une ligne par publication, reliée par son lien
  solo retours --rythme quotidien|hebdomadaire|demande [--voie <canal>=api|export|navigateur|copie …]   la boucle posée
  solo retours --voie <canal>=<voie> --doc <canal>=<adresse de la documentation officielle lue>   [--lu-le AAAA-MM-JJ]
  solo retours --illisible <canal>=<pourquoi> · --retirer <canal>    un canal illisible par décision · une voie qui ne sert plus

Le signal du 09/12 au soir (« dès qu'on en ajoute un, il doit aller lire […] la documentation », puis « me recommander
ce qui est le plus sûr ») : une voie ne se garde qu'avec la documentation officielle du canal, lue et citée (son
adresse, sa date) ; relue au-delà de 90 jours. Constat : une page d'aide périmée avait fait proposer un réglage que le
réseau avait retiré.

Troisième tranche (09/12, « go pour les 4 points ») : le rythme (« une commande quotidienne ou hebdomadaire, du moins
quand je le souhaite ») et la voie de chaque canal (« soit est-ce qu'il y a une API ou un MCP […] ou est-ce qu'on
envoie l'agent directement dans Chrome ») se choisissent une fois et se gardent (`config/retours.yml`) ; un rythme
quotidien met le relevé dû au matin ; la voix rejoint le canal, le public et le pilier.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import tracking  # noqa: E402

PUBLIES = Path("60-strategie/contenus/publies")
BROUILLONS = Path("60-strategie/contenus/brouillons")
JOURNAL = Path("journal/retours/releves.jsonl")
DECISIONS = {"garder": "on garde", "ajuster": "on ajuste", "arreter": "on arrête", "attendre": "on attend le prochain relevé"}
DU_APRES = 7                                                 # sans rythme choisi : un relevé de plus de 7 jours est dû
CONFIG = Path("config/retours.yml")                          # {rythme, voies: {canal: voie}, depuis} : choisis une fois
RYTHMES = {"quotidien": 1, "hebdomadaire": 7, "demande": None}   # jours avant qu'un relevé soit dû ; « demande » : jamais relancé
VOIES = {"api": "API ou MCP officiel", "export": "export du réseau", "navigateur": "ton navigateur, en lecture seule",
         "copie": "copie ou capture"}                         # l'ordre de préférence de C-034 ; la copie reste toujours possible
DOC_REVOIR = 90                                              # jours : une documentation lue plus tôt se relit
DOC = re.compile(r"(https://[^\s<>\"']{8,300}|context7\b[^\n]{0,200})", re.I)   # l'aide officielle, ou la doc par Context7
CLE = re.compile(r"[a-z][a-z0-9_]{0,30}")
TAILLE_MAX = 512_000
AIDE = """Fichier YAML : ce que l'utilisateur a donné (copié, capture lue, export), jamais deviné.

releves:
  - {contenu: post-02-vous-passer-de-moi, chiffres: {vues: 1240, reactions: 37, commentaires: 6}, source: "capture du 09/12"}
  - {contenu: post-03-…, illisible: "la page des statistiques ne s'ouvre pas sans compte pro"}
decisions:                         # l'analyse : une par publication
  - {contenu: post-02-vous-passer-de-moi, decision: garder, pourquoi: "le format question fait commenter"}
  - {contenu: post-03-…, decision: attendre, pourquoi: "publié hier"}
"""


class Refus(ValueError):
    pass


def canal(fm: dict) -> str:
    """Le réseau (frontmatter `canal`, sinon l'hôte de l'adresse), puis la voix quand il en porte plusieurs (`compte`) :
    `linkedin/marque` (C-034, retour de pose du 09/12 : le profil et la page d'une marque ont deux exports)."""
    c = fm.get("canal")
    base = c.strip() if isinstance(c, str) and c.strip() else (urlparse(str(fm.get("lien") or "")).hostname or "").removeprefix("www.")
    if not base:
        return "canal non dit"
    compte = fm.get("compte")
    return f"{base}/{compte}" if isinstance(compte, str) and compte.strip() else base


def nommes(racine: Path) -> set[str]:
    """Les canaux que ses contenus nomment, brouillons compris : une voie ne se pose que sur l'un d'eux."""
    import fiches
    out = set()
    for d in (BROUILLONS, PUBLIES):
        for p in sorted((racine / d).glob("*.md")):
            try:
                if p.read_text(encoding="utf-8").startswith("---\n"):
                    out.add(canal(fiches.lire(p)[0]))
            except (fiches.Refus, OSError):
                continue
    return out - {"canal non dit"}


def publications(racine: Path) -> list[dict]:
    """Les publications rangées par `/editorial` (statut publie), avec leur lien : l'inventaire, une seule source."""
    import fiches                                            # lit l'instance à son chargement : pas avant d'en avoir une
    out = []
    for p in sorted((racine / PUBLIES).glob("*.md")):
        try:
            fm = fiches.lire(p)[0] if p.read_text(encoding="utf-8").startswith("---\n") else {}
        except (fiches.Refus, OSError):
            continue
        if fm.get("statut") != "publie":
            continue
        out.append({"contenu": p.stem, "lien": str(fm.get("lien") or ""), "publie_le": str(fm.get("publie_le") or ""),
                    "canal": canal(fm), "projet": fm.get("projet"), "pilier": fm.get("pilier"), "public": fm.get("public"),
                    "voix": fm.get("voix")})
    return out


def reglages(racine: Path) -> dict:
    """Le rythme et la voie de chaque canal, choisis une fois par l'utilisateur ; illisible = rien de choisi."""
    f = racine / CONFIG
    try:
        d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    except (OSError, yaml.YAMLError):
        d = {}
    d = d if isinstance(d, dict) else {}
    v = d.get("voies") if isinstance(d.get("voies"), dict) else {}
    docs = d.get("docs") if isinstance(d.get("docs"), dict) else {}
    ill = d.get("illisibles") if isinstance(d.get("illisibles"), dict) else {}
    return {"illisibles": {str(c): str(x) for c, x in ill.items() if isinstance(x, str) and x.strip()},
            "rythme": d["rythme"] if d.get("rythme") in RYTHMES else None,
            "voies": {str(c): x for c, x in v.items() if x in VOIES}, "depuis": d.get("depuis"),
            "docs": {str(c): x for c, x in docs.items()
                     if isinstance(x, dict) and DOC.fullmatch(str(x.get("source") or "")) and x.get("le")}}


def doc_fraiche(doc: dict | None, aujourd: date) -> bool:
    try:
        return bool(doc) and date.fromisoformat(str(doc["le"])) > aujourd - timedelta(days=DOC_REVOIR)
    except ValueError:
        return False


def connus(racine: Path) -> set[str]:
    """Les canaux qu'une voie peut viser : ceux que portent ses contenus, et ceux que nomme une stratégie active
    (`canaux:`), avant leur premier contenu (retour de pose du 09/12 : la newsletter, illisible par décision)."""
    import fiches
    return nommes(racine) | (fiches.canaux_declares(racine) or set())


def _connu(c: str, cs: set[str]) -> bool:
    return c in cs or c.split("/")[0] in cs              # linkedin/marque : le réseau nommé suffit


def _inconnu(c: str, connus: set[str], racine: Path | None = None) -> str:
    import fiches
    if racine is not None and (pa := fiches.pas_actives(racine, c)):
        return f"« {c} » : une stratégie le nomme, mais elle n'est pas active : {' · '.join(pa)}"
    return (f"« {c} » : ni ses contenus ni ses stratégies actives ne nomment ce canal (connus : "
            f"{', '.join(sorted(connus)) or 'aucun'}). Nomme-le dans les `canaux:` de sa stratégie, sur son oui, ou range "
            "d'abord un brouillon de ce canal avec `/editorial` (`canal`, et `compte` si le réseau porte plusieurs voix : "
            "son profil, la page d'une marque) ; le canal devient alors réseau/compte")


def _canal(c: str) -> str:
    c = " ".join((c or "").split())
    if not c or len(c) > 60:
        raise Refus("un canal : son nom court, tel que tes publications le portent (60 caractères au plus)")
    return c


def regler(racine: Path, rythme: str | None, voies: list[str], aujourd: date, docs: list[str] = (),
           lu_le: date | None = None, illisibles: list[str] = (), retirer: list[str] = ()) -> dict:
    """`--rythme`, `--doc canal=adresse` et `--voie canal=voie` : ce que l'utilisateur a choisi, gardé ; une voie
    exige la documentation officielle de son canal, lue il y a moins de 90 jours ; un refus n'écrit rien."""
    r = reglages(racine)
    if rythme is not None and rythme not in RYTHMES:
        raise Refus(f"--rythme : {' · '.join(RYTHMES)}")
    le = lu_le or aujourd
    if le > aujourd:
        raise Refus("--lu-le : une lecture n'est jamais datée plus tard qu'aujourd'hui")
    for e in docs:
        c, _, s = (e or "").partition("=")
        if not DOC.fullmatch(s.strip()):
            raise Refus("--doc <canal>=<adresse https:// de la documentation officielle lue> (ou « context7 <bibliothèque> »)")
        r["docs"][_canal(c)] = {"source": s.strip(), "le": le.isoformat()}
    cs = connus(racine)
    for e in retirer:                                        # une voie orpheline (un ancien nom inventé), retirée par lui
        c = _canal(e)
        if not any(c in r[k] for k in ("voies", "illisibles", "docs")):
            raise Refus(f"--retirer « {c} » : aucune voie, documentation ni illisible gardé sous ce nom")
        for k in ("voies", "illisibles", "docs"):
            r[k].pop(c, None)
    for e in illisibles:                                     # retour de pose : la newsletter, illisible par décision
        c, _, pourquoi = (e or "").partition("=")
        c = _canal(c)
        if not _connu(c, cs):
            raise Refus(_inconnu(c, cs, racine))
        if not pourquoi.strip() or len(pourquoi) > 200:
            raise Refus("--illisible <canal>=<pourquoi> : la raison, en une phrase (une décision, une offre sans statistiques)")
        r["illisibles"][c] = " ".join(pourquoi.split())
        r["voies"].pop(c, None)
    for e in voies:
        c, _, v = (e or "").rpartition("=")
        c = " ".join(c.split())
        if not c or len(c) > 60 or v not in VOIES:
            raise Refus(f"--voie <canal>=<voie>, la voie parmi : {' · '.join(VOIES)} (dans l'ordre de préférence)")
        if not _connu(c, cs) and c not in r["voies"]:
            raise Refus(_inconnu(c, cs, racine))
        if not doc_fraiche(r["docs"].get(c), aujourd):
            vieille = r["docs"].get(c)
            raise Refus(f"{c} : lis d'abord sa documentation officielle (Context7, puis l'aide du réseau), puis dis ce que "
                        "chaque voie demande, coûte et risque ; recommande le plus sûr. Ensuite : "
                        f"`--doc \"{c}=<adresse lue>\"` avec la voie"
                        + (f" (la lecture du {vieille['le']} a plus de {DOC_REVOIR} jours)" if vieille else ""))
        r["voies"][c] = v
        r["illisibles"].pop(c, None)
    if rythme is None and r["rythme"] is None:
        raise Refus("--rythme d'abord : quotidien · hebdomadaire · demande (la boucle se pose par son rythme)")
    d = {"rythme": rythme or r["rythme"], "voies": r["voies"], "illisibles": r["illisibles"], "docs": r["docs"],
         "depuis": r["depuis"] or aujourd.isoformat()}
    f = tracking.local(racine, str(CONFIG))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return d


def journal(racine: Path) -> list[dict]:
    f = racine / JOURNAL
    if not f.is_file():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def releve(racine: Path, aujourd: date) -> dict:
    js = journal(racine)
    rg = reglages(racine)
    jours = RYTHMES[rg["rythme"]] if rg["rythme"] else DU_APRES
    out = []
    for p in publications(racine):
        r = [x for x in js if x["contenu"] == p["contenu"] and x["quoi"] == "releve"]
        d = [x for x in js if x["contenu"] == p["contenu"] and x["quoi"] == "decision"]
        der = r[-1] if r else None
        du = p["canal"] not in rg["illisibles"] and (
            der is None or (jours is not None and date.fromisoformat(der["le"]) <= aujourd - timedelta(days=jours)))
        out.append(p | {"dernier": der, "releves": len(r), "decision": d[-1] if d else None, "du": du})
    cs = connus(racine)
    return {"date": aujourd.isoformat(), "publications": out, "rythme": rg["rythme"], "voies": rg["voies"], "docs": rg["docs"],
            "illisibles": rg["illisibles"],
            "orphelines": sorted(c for c in {*rg["voies"], *rg["illisibles"]} if not _connu(c, cs))}


def dus(racine: Path, aujourd: date) -> int:
    return sum(x["du"] for x in releve(racine, aujourd)["publications"])


def revues_dues(racine: Path, aujourd: date) -> list[str]:
    """Les OKR dont le sprint est fini et la revue pas faite (C-034, point 2 : la boucle nourrit la revue de sprint,
    avant le verdict). Lu ici, jamais dans le paquet `objectif`, qui reste extractible sans le module marketing."""
    import objectif
    import objectif_sprint
    out = []
    for f in sorted((racine / objectif.DOSSIER).glob(f"*/{objectif.PLAN}")):
        try:
            c = objectif_sprint.en_cours(objectif.journal(objectif.dossier(racine, f.parent.name)))
        except (objectif.Refus, OSError, ValueError):
            continue
        if c and aujourd.isoformat() > c["fin"]:
            out.append(f.parent.name)
    return out


def routine(racine: Path, aujourd: date) -> list[dict]:
    """Le relevé dû entre dans les routines du matin (hors plafond) : chaque jour au rythme quotidien, et à tout
    rythme quand la revue d'un sprint attend (ses chiffres d'abord) ; sinon, l'hebdomadaire passe par `/weekly-routine`."""
    try:                                                     # le matin ne tombe jamais pour un journal abîmé
        k = dus(racine, aujourd)
    except (ValueError, KeyError, TypeError, OSError):
        return []
    if not k:
        return []
    revues = revues_dues(racine, aujourd)
    if reglages(racine)["rythme"] != "quotidien" and not revues:
        return []
    avant = f", avant la revue du sprint de l'OKR « {' · '.join(revues)} »" if revues else ""
    return [{"id": "RETOURS", "titre": f"le relevé des retours ({k} publication(s) à relever{avant})", "commande": "/editorial retour",
             "source": str(JOURNAL)}]


def _nombre(v, quoi: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        raise Refus(f"{quoi} : un nombre positif, tel qu'il est affiché (jamais deviné)")
    return v


def preparer(racine: Path, donnees, aujourd: date) -> list[dict]:
    if not isinstance(donnees, dict) or set(donnees) - {"releves", "decisions"}:
        raise Refus("--dit : {releves: […], decisions: […]} (`solo retours --aide`)")
    connues = {p["contenu"] for p in publications(racine)}
    out = []
    for e in donnees.get("releves") or []:
        c = e.get("contenu") if isinstance(e, dict) else None
        if c not in connues:
            raise Refus(f"« {c} » n'est pas une publication rangée (`/editorial`, statut publie) : rien n'est écrit")
        try:
            le = date.fromisoformat(str(e.get("le") or aujourd.isoformat()))
        except ValueError:
            raise Refus(f"{c} : le, la date du relevé (AAAA-MM-JJ)") from None
        if le > aujourd:
            raise Refus(f"{c} : un relevé n'est jamais daté plus tard qu'aujourd'hui")
        if "illisible" in e:
            if not isinstance(e["illisible"], str) or not e["illisible"].strip():
                raise Refus(f"{c} : illisible, et pourquoi (jamais compté zéro)")
            out.append({"quoi": "releve", "contenu": c, "le": le.isoformat(), "illisible": e["illisible"].strip()})
            continue
        ch = e.get("chiffres")
        if not isinstance(ch, dict) or not ch:
            raise Refus(f"{c} : chiffres, au moins un (vues, réactions, commentaires… ce que le canal affiche)")
        for k in ch:
            if not CLE.fullmatch(str(k)):
                raise Refus(f"{c} : « {k} » — une clé en minuscules (vues, reactions, commentaires, partages…)")
        src = e.get("source")
        if not isinstance(src, str) or not src.strip():
            raise Refus(f"{c} : source — d'où viennent ces chiffres (« capture du 09/12 », « export CSV », « copié de la page »)")
        out.append({"quoi": "releve", "contenu": c, "le": le.isoformat(), "source": src.strip(),
                    "chiffres": {str(k): _nombre(v, f"{c}.{k}") for k, v in ch.items()}})
    for e in donnees.get("decisions") or []:
        c = e.get("contenu") if isinstance(e, dict) else None
        if c not in connues:
            raise Refus(f"« {c} » n'est pas une publication rangée : rien n'est écrit")
        if e.get("decision") not in DECISIONS:
            raise Refus(f"{c} : decision — {' · '.join(DECISIONS)}")
        if not isinstance(e.get("pourquoi"), str) or not e["pourquoi"].strip():
            raise Refus(f"{c} : pourquoi — en une phrase, ce que les chiffres disent")
        out.append({"quoi": "decision", "contenu": c, "le": aujourd.isoformat(), "decision": e["decision"],
                    "pourquoi": e["pourquoi"].strip()})
    if not out:
        raise Refus("rien à écrire : au moins un relevé ou une décision")
    return out


def depuis_csv(racine: Path, f: Path, source: str, aujourd: date) -> dict:
    """Un export du réseau : la colonne de l'adresse relie chaque ligne à une publication rangée ; les colonnes
    chiffrées deviennent ses chiffres. Une ligne sans publication connue est comptée à part, jamais devinée."""
    if not isinstance(source, str) or not source.strip():
        raise Refus("--source : d'où vient ce fichier (« export du 09/12 »)")
    if not f.is_file() or f.stat().st_size > TAILLE_MAX:
        raise Refus(f"--csv : un fichier de {TAILLE_MAX // 1000} Ko au plus")
    par_lien = {p["lien"].rstrip("/"): p["contenu"] for p in publications(racine) if p["lien"]}
    lignes = list(csv.DictReader(f.read_text(encoding="utf-8-sig").splitlines()))
    col = next((k for k in (lignes[0] if lignes else {}) if re.search(r"url|lien|link|adresse", k or "", re.I)), None)
    if col is None:
        raise Refus("--csv : aucune colonne d'adresse (url, lien, link) pour relier une ligne à sa publication")
    releves, inconnues = [], 0
    for l in lignes:
        c = par_lien.get((l.get(col) or "").strip().rstrip("/"))
        if c is None:
            inconnues += 1
            continue
        ch = {}
        for k, v in l.items():
            cle = re.sub(r"[^a-z0-9]+", "_", (k or "").lower().translate(str.maketrans("éèêàâîôûç", "eeeaaiouc"))).strip("_")
            try:
                n = float(str(v).replace(" ", "").replace(" ", "").replace(",", "."))
            except ValueError:
                continue
            if k != col and CLE.fullmatch(cle) and n >= 0:
                ch[cle] = int(n) if n.is_integer() else n
        if ch:
            releves.append({"contenu": c, "chiffres": ch, "source": source})
    if not releves:
        raise Refus("--csv : aucune ligne reliée à une publication rangée (les adresses diffèrent ?) — rien n'est écrit")
    return {"releves": releves, "inconnues": inconnues}


def ecrire(racine: Path, entrees: list[dict]) -> None:
    f = tracking.local(racine, str(JOURNAL))
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as o:
        for e in entrees:
            o.write(json.dumps(e, ensure_ascii=False) + "\n")


def _voie(r: dict, c: str) -> str:
    v, doc, auj = (r.get("voies") or {}).get(c), (r.get("docs") or {}).get(c), date.fromisoformat(r["date"])
    if c in (r.get("illisibles") or {}):
        return f"illisible, par décision : {r['illisibles'][c]} (jamais compté dû, jamais zéro)"
    if not v:
        return "voie à choisir, après sa documentation officielle : " + " · ".join(VOIES.values())
    return f"voie : {VOIES[v]}" + (f" (documentation lue le {doc['le']} : {doc['source']})" if doc_fraiche(doc, auj)
                                   else f" — ⏳ documentation lue le {doc['le']}, à relire avant le prochain relevé" if doc
                                   else " — 📖 documentation officielle à lire et citer avant le prochain relevé (`--doc`)")


def ecran(r: dict) -> str:
    p, rythme = r["publications"], r.get("rythme")
    pose_ = f"rythme : {rythme}" if rythme else "rythme à choisir (`retours --rythme quotidien|hebdomadaire|demande`)"
    orph = "".join(f"\n🧹 {c} — aucune publication ni stratégie ne nomme ce canal : `retours --retirer \"{c}\"` s'il ne sert "
                   "plus" for c in r.get("orphelines") or [])
    if not p:
        return ("📈 RETOURS — aucune publication rangée pour l'instant (`/editorial` range celles qui sont parties, avec "
                f"leur lien) : rien à relever · {pose_}"
                + "".join(f"\n{c} — {_voie(r, c)}" for c in sorted({*(r.get("voies") or {}), *(r.get("illisibles") or {})})) + orph)
    o = [f"📈 RETOURS — {len(p)} publication(s), {sum(x['du'] for x in p)} relevé(s) dû(s) · {pose_}"]
    o += [f"🏁 la revue du sprint de l'OKR « {s} » attend : ces relevés la nourrissent, avant le verdict"
          for s in r.get("revues") or []]
    for c in sorted({x["canal"] for x in p}):
        v = r.get("voies", {}).get(c)
        o.append(f"\n{c} — {_voie(r, c)}")
        for x in (y for y in p if y["canal"] == c):
            d = x["dernier"]
            chiffres = ("illisible : " + d["illisible"] if d and "illisible" in d else
                        " · ".join(f"{k} {v:g}" for k, v in d["chiffres"].items()) + f" ({d['source']}, le {d['le']})" if d else
                        "jamais relevé")
            dec = f" → {DECISIONS[x['decision']['decision']]}" if x["decision"] else ""
            lu = " · ".join(f"{k} : {x[k]}" for k in ("pilier", "public", "voix") if x.get(k))
            o.append(f"  {'⏰' if x['du'] else '✓'} {x['contenu']} (publié le {x['publie_le'] or '?'}) : {chiffres}{dec}"
                     + (f" [{lu}]" if lu else ""))
    o.append("\n→ pour chaque ⏰ : les chiffres, copiés, en capture ou en export (jamais devinés), puis une décision par "
             f"publication ; `{instance.cli()} retours --dit <fichier>`")
    return "\n".join(o) + orph


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--dit", type=Path, help="les relevés et les décisions dits par l'utilisateur (`--aide`)")
    p.add_argument("--csv", type=Path, help="un export du réseau")
    p.add_argument("--source", help="--csv : d'où vient ce fichier")
    p.add_argument("--rythme", help="quotidien · hebdomadaire · demande : choisi une fois, gardé")
    p.add_argument("--voie", action="append", default=[], help="<canal>=api|export|navigateur|copie (répétable)")
    p.add_argument("--doc", action="append", default=[], help="<canal>=<adresse de sa documentation officielle lue>")
    p.add_argument("--illisible", action="append", default=[], help="<canal>=<pourquoi> : illisible par décision, gardé")
    p.add_argument("--retirer", action="append", default=[], help="<canal> : sa voie, sa documentation, son illisible, retirés")
    p.add_argument("--lu-le", help="--doc : le jour de la lecture (AAAA-MM-JJ, aujourd'hui par défaut)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide", action="store_true")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide:
        print(AIDE)
        return 0
    try:
        if a.rythme or a.voie or a.doc or a.illisible or a.retirer:
            try:
                lu = date.fromisoformat(a.lu_le) if a.lu_le else None
            except ValueError:
                raise Refus("--lu-le : AAAA-MM-JJ") from None
            d = regler(racine, a.rythme, a.voie, aujourd, a.doc, lu, a.illisible, a.retirer)
            print(f"✅ la boucle de retour est posée : rythme {d['rythme']}"
                  + "".join(f" · {c} → {VOIES[v]}" + (" (documentation lue le " + d["docs"][c]["le"] + ")" if c in d["docs"] else "")
                            for c, v in d["voies"].items())
                  + "".join(f" · {c} : illisible ({x})" for c, x in d["illisibles"].items()) + f" ({CONFIG})")
            return 0
        if a.dit or a.csv:
            if a.dit:
                if not a.dit.is_file() or a.dit.stat().st_size > TAILLE_MAX:
                    raise Refus("--dit <fichier> : un YAML qui existe")
                donnees, inconnues = yaml.safe_load(a.dit.read_text(encoding="utf-8")) or {}, 0
            else:
                d = depuis_csv(racine, a.csv, a.source, aujourd)
                donnees, inconnues = {"releves": d["releves"]}, d["inconnues"]
            e = preparer(racine, donnees, aujourd)
            ecrire(racine, e)
            print(f"✅ {sum(x['quoi'] == 'releve' for x in e)} relevé(s), {sum(x['quoi'] == 'decision' for x in e)} décision(s) "
                  f"écrits ({JOURNAL})" + (f" · {inconnues} ligne(s) du fichier sans publication rangée, laissée(s)" if inconnues else ""))
            return 0
    except (Refus, yaml.YAMLError, tracking.Invalid, UnicodeDecodeError, csv.Error) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    r = releve(racine, aujourd) | {"revues": revues_dues(racine, aujourd)}
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str) if a.json else ecran(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
