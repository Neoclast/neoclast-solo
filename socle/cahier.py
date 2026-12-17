#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo cahier` — le cahier des charges, depuis le canevas (08/12/2026).

L'utilisateur fondateur (07/12) : « il faut vraiment que tu sois proactif et que tu saches me solliciter […] pour
finaliser un beau cahier des charges » ; (08/12, impératif) : « lorsqu'on a terminé un cahier des charges, la première
chose que doit faire la méthode, c'est s'assurer que […] la canvas […] soit parfaitement alignée au cahier des charges
[…] Je ne dois pas avoir à te dire maintenant tu alignes les deux ».

Prototypé sur un vrai projet le 08/12 (4 h, 22 questions) avant d'entrer ici. Ce qu'il a appris, et qui fait ce module :
une seule source de travail (le journal) ; le canevas d'abord à chaque décision ; un contrôle de fin qui nomme ce qui
manque, jamais « aucun trou » par un compte ; le tri de « À creuser plus tard » porté par chaque ligne du canevas ;
chaque mesure de l'effet reliée à la priorité qui la rend possible ; le lien vérifié comme le moteur le lit
(`canevas.cahiers`), pas par la présence d'un mot ; le cahier des charges écrit d'un seul geste depuis le journal et le
canevas — jamais en relisant sa propre sortie —, puis l'alignement joué d'office dans les deux sens.

C-031 (08/12, l'après-midi) : « si ils ne sont pas utiles pour méthode, faut vraiment les retirer du cahier des
charges ». Les cibles (le chiffre visé, l'échéance) vivent dans l'OKR — un objectif de `/objectif` de forme okr,
rattaché à une case de ce canevas —, une seule fois. Le cahier des charges garde la mesure : ce que le produit doit
permettre de compter, son point de départ et comment on le voit, lus dans les résultats clés de l'OKR (une mesure par
résultat clé), jamais recopiés ni demandés deux fois.

  solo cahier ouvrir <canevas> [--vers <dossier>] [--titre <nom du produit>]
        ouvre le journal ; un `CDC.md` déjà là est lu (ses faits mesurés gardés tels quels, rubrique K)
  solo cahier noter <canevas> --dit <fichier.yml>
        un ou plusieurs blocs, chacun remplacé en entier : parcours · priorites · regles · remplace · effet ·
        hors_perimetre · passes · ecarts_voulus (le tri de « plus tard » vit sur le canevas : `canevas poser`)
  solo cahier etat <canevas>        où on en est : « bloc N sur 6 », ce qui reste
  solo cahier controle <canevas>    le contrôle de fin ; code 0 seulement si tout est ✓
  solo cahier ecrire <canevas> [--plan]
        écrit `CDC.md` (12 rubriques, A à L) dans le dossier du projet et le raccorde à l'assistant, puis joue
        l'alignement ; --plan montre sans rien écrire. Un CDC écrit par l'assistant est archivé puis remplacé ; un CDC
        écrit par quelqu'un d'autre, ou déjà repris par le Product Builder IA, n'est jamais touché.
  solo cahier page <canevas> [--lien]   la page du cahier des charges (`_vues/cahier-<canevas>.html`)
  solo cahier relais <canevas>   prêt pour le Product Builder IA : le dossier du produit en dépôt git, son entrée d'onboarding, la phrase
        à coller (C-031, `cahier_relais.py`)

Ce module ne pose aucune question : c'est le skill `cahier-des-charges` qui mène, une question à la fois.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import canevas  # noqa: E402
import experts  # noqa: E402
import instance  # noqa: E402
import objectif  # noqa: E402
import objectif_page  # noqa: E402
import tracking  # noqa: E402

DOSSIER = Path("journal/cahier-des-charges")
TROU = "à préciser avec toi"
ORIGINES = ("mots", "accepte", "proposition")
BLOCS = [("parcours", "les parcours"), ("priorites", "les priorités"), ("regles", "les règles du métier"),
         ("plus_tard", "« À creuser plus tard », trié"), ("remplace", "ce que ça remplace"), ("effet", "l'effet mesuré")]
COLONNES = [("indispensable", "Indispensable", "Must"), ("important", "Important", "Should"), ("un_plus", "Un plus", "Could"),
            ("pas_cette_version", "Pas dans cette version", "Won't")]
HORS_PRODUIT = "hors du produit"   # une mesure qui ne dépend d'aucune fonction (elle se lit ailleurs), dite comme telle
SEUIL = 0.6                        # part des mots d'une ligne du canevas retrouvés dans le cahier des charges
TEXTE_MAX, JOURNAL_MAX = 600, 256_000
MARQUES_ASSISTANT = (f"- {canevas.CITE}", "par l'assistant personnel de")
# Repris par le Product Builder IA : ce que son `/onboarding-methodology` pose dans le dossier (installation par projet, ou machine)
MARQUES_METHOD = (".neoclast", "PRD.md", "ROADMAP.md", "CLAUDE.md", "AGENTS.md")
ADRESSE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")   # comme `passage` : une adresse e-mail ne sort jamais dans le projet


class Refus(ValueError):
    pass


# ── le journal ─────────────────────────────────────────────────────────────────────────────────────────────────────
def chemin(racine: Path, ident: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", ident or ""):
        raise Refus("le canevas : son nom court (minuscules, chiffres, tirets)")
    return racine / DOSSIER / f"{ident}.yml"


def le_canevas(racine: Path, ident: str) -> dict:
    c = next((x for x in canevas.poses(racine) if x["id"] == ident), None)
    if c is None:
        raise Refus(f"canevas inconnu : « {ident} » (posés : {', '.join(x['id'] for x in canevas.poses(racine)) or 'aucun'}) — "
                    "le canevas d'abord (skill `canevas`), jamais un cahier des charges sans lui")
    return c


def lire(racine: Path, ident: str) -> dict:
    p = chemin(racine, ident)
    if not p.is_file():
        raise Refus(f"aucun cahier des charges ouvert pour « {ident} » : `{instance.cli()} cahier ouvrir {ident}`")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def garder(racine: Path, ident: str, j: dict) -> None:
    t = yaml.safe_dump(j, allow_unicode=True, sort_keys=False, width=110)
    if len(t.encode()) > JOURNAL_MAX:
        raise Refus("le journal dépasse 256 Ko")
    p = chemin(racine, ident)
    p.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(p, t)


def _dossier(racine: Path, vers: str | Path) -> Path:
    d = Path(vers).expanduser().resolve()
    if d == racine or d.is_relative_to(racine) or d == ROOT or d.is_relative_to(ROOT):
        raise Refus("--vers : le dossier du projet vit hors de l'assistant et hors du moteur")
    if d.exists() and not d.is_dir():
        raise Refus(f"--vers : {d} n'est pas un dossier")
    return d


def section(md: str, lettre: str) -> list[str]:
    m = re.search(rf"^## {lettre}\. .*?$(.*?)(?=^## |\Z)", md, re.S | re.M)
    return [x for x in (m.group(1).strip("\n").split("\n") if m else []) if x.strip()]


def ouvrir(racine: Path, ident: str, vers: str | None, titre: str | None, aujourd: date) -> dict:
    c = le_canevas(racine, ident)
    p = chemin(racine, ident)
    if p.is_file():
        raise Refus(f"déjà ouvert : {DOSSIER}/{ident}.yml — on reprend où on en était (`{instance.cli()} cahier etat {ident}`)")
    lisible = vers or f"{instance.DOSSIER_PROJETS}/{ident}"
    d = _dossier(racine, lisible)
    j = {"canevas": ident, "dossier": lisible, "titre": " ".join(str(titre or c["nom"]).split())[:TEXTE_MAX],
         "debut": aujourd.isoformat(), "parcours": [], "priorites": {}, "regles": [], "remplace": [], "effet": {},
         "hors_perimetre": [], "faits": [], "passes": [], "ecarts_voulus": []}
    ancien = d / "CDC.md"
    if ancien.is_file():
        md = ancien.read_text(encoding="utf-8")
        j["cdc_existant"] = True
        j["faits"] = section(md, "K")          # gardés mot pour mot, jamais demandés (rien de technique dans le parcours)
    garder(racine, ident, j)
    return j


def _t(v, quoi: str, requis: bool = True) -> str:
    s = " ".join(str(v if v is not None else "").split())
    if (requis and not s) or len(s) > TEXTE_MAX or isinstance(v, (dict, list)):
        raise Refus(f"`{quoi}` : un texte d'une ligne, {TEXTE_MAX} caractères au plus" + (" (il manque)" if not s else ""))
    return s


def _origine(x: dict, quoi: str) -> str:
    o = x.get("origine", "mots")
    if o not in ORIGINES:
        raise Refus(f"`{quoi}.origine` : {' · '.join(ORIGINES)}")
    return o


def _liste(v, quoi: str, champs: dict[str, bool]) -> list[dict]:
    if not isinstance(v, list):
        raise Refus(f"`{quoi}` : une liste")
    out = []
    for x in v:
        if not isinstance(x, dict) or set(x) - set(champs) - {"origine"}:
            raise Refus(f"`{quoi}` : chaque élément est {{{', '.join(champs)}, origine?}}")
        e = {k: _t(x.get(k), f"{quoi}.{k}", requis) for k, requis in champs.items() if k != "etapes" and (requis or x.get(k))}
        if "etapes" in champs and x.get("etapes"):
            if not isinstance(x["etapes"], list):
                raise Refus(f"`{quoi}.etapes` : une liste")
            e["etapes"] = [_t(y, f"{quoi}.etapes") for y in x["etapes"]]
        out.append(e | {"origine": _origine(x, quoi)})
    return out


def noter(racine: Path, ident: str, dit: dict) -> dict:
    j = lire(racine, ident)
    cles = {"parcours", "priorites", "regles", "remplace", "effet", "hors_perimetre", "passes", "ecarts_voulus"}
    if not isinstance(dit, dict) or not dit or set(dit) - cles:
        raise Refus(f"--dit : un YAML aux clés {', '.join(sorted(cles))} (le tri de « plus tard » se pose sur le canevas)")
    if "parcours" in dit:
        j["parcours"] = _liste(dit["parcours"], "parcours", {"qui": True, "par_ou": False, "quoi": False, "etapes": False, "fin": False})
    if "regles" in dit:
        j["regles"] = _liste(dit["regles"], "regles", {"regle": True, "pourquoi": False})
    if "remplace" in dit:
        j["remplace"] = _liste(dit["remplace"], "remplace", {"avant": True, "apres": True})
    if "priorites" in dit:
        p = dit["priorites"]
        if not isinstance(p, dict) or set(p) - {c for c, _, _ in COLONNES} - {"origine"}:
            raise Refus(f"`priorites` : {{{', '.join(c for c, _, _ in COLONNES)}, origine?}}")
        j["priorites"] = {c: [_t(x, f"priorites.{c}") for x in (p.get(c) or [])] for c, _, _ in COLONNES}
        j["priorites"]["origine"] = _origine(p, "priorites")
    if "effet" in dit:
        e = dit["effet"]
        ms = e.get("mesures") if isinstance(e, dict) else None
        if (not isinstance(e, dict) or set(e) - {"okr", "mesures", "origine"} or not isinstance(ms or [], list)
                or any(not isinstance(m, dict) or set(m) - {"rc", "fonction"} for m in ms or [])):
            raise Refus("`effet` : {okr: <l'objectif de forme okr>, mesures: [{rc: RC-…, fonction}], origine?} — "
                        "l'objectif, le point de départ, la cible et l'échéance vivent dans l'OKR, une seule fois "
                        "(`/objectif`, forme okr) : ni recopiés ici, ni demandés deux fois (C-031)")
        okr = _t(e.get("okr"), "effet.okr", False)
        if okr and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", okr):
            raise Refus("`effet.okr` : le nom court de l'objectif (minuscules, chiffres, tirets)")
        j["effet"] = {"okr": okr, "mesures": [{"rc": _t(m.get("rc"), "effet.mesures.rc"),
                                               "fonction": _t(m.get("fonction"), "effet.mesures.fonction", False)}
                                              for m in ms or []],
                      "origine": _origine(e, "effet")}
    for k in ("hors_perimetre", "ecarts_voulus"):
        if k in dit:
            j[k] = [_t(x, k) for x in (dit[k] or [])]
    if "passes" in dit:
        noms = {b for b, _ in BLOCS}
        if set(dit["passes"] or []) - noms:
            raise Refus(f"`passes` : des blocs parmi {', '.join(noms)}")
        j["passes"] = [b for b, _ in BLOCS if b in (dit["passes"] or [])]
    garder(racine, ident, j)
    return j


# ── où on en est ───────────────────────────────────────────────────────────────────────────────────────────────────
def fait(j: dict, c: dict, bloc: str) -> bool:
    if bloc in j.get("passes", []):
        return True
    if bloc == "plus_tard":
        return all(canevas.creuser_va(x) for x in c.get("a_creuser") or [])
    v = j.get(bloc)
    if bloc == "priorites":
        return bool(v and v.get("indispensable")) and v.get("origine") != "proposition"
    if bloc == "effet":
        return bool(v and v.get("okr") and v.get("mesures")) and v.get("origine") != "proposition"
    return bool(v) and all(x.get("origine") != "proposition" for x in v)


def etat(j: dict, c: dict) -> str:
    faits = [b for b, _ in BLOCS if fait(j, c, b)]
    reste = [nom for b, nom in BLOCS if b not in faits]
    if not reste:
        return f"📍 les {len(BLOCS)} blocs sont passés : vient le contrôle de fin"
    n = next(i for i, (b, _) in enumerate(BLOCS, 1) if b not in faits)
    return f"📍 bloc {n} sur {len(BLOCS)} : {BLOCS[n - 1][1]} · reste : {', '.join(reste)}"


# ── le contrôle de fin ─────────────────────────────────────────────────────────────────────────────────────────────
def _mots(s: str) -> set[str]:
    s = unicodedata.normalize("NFD", s.lower())
    return set(re.findall(r"[a-z0-9]{5,}", "".join(ch for ch in s if unicodedata.category(ch) != "Mn")))


def _lignes_canevas(c: dict) -> list[str]:
    return [x["texte"] for cle in canevas.CLES for x in c["cases"].get(cle) or []] + \
           [canevas.creuser_texte(x) for x in c.get("a_creuser") or []]


def renvoi(c: dict) -> bool:
    """Option B (07/12) : les règles vivent dans le cahier des charges, le canevas porte un renvoi vers elles."""
    return any(re.search(r"\brègles? du métier\b", x["texte"], re.I) and re.search(r"cahier des charges", x["texte"], re.I)
               for cle in canevas.CLES for x in c["cases"].get(cle) or [])


def okr(racine: Path, j: dict) -> tuple[dict | None, str]:
    """L'OKR de l'effet mesuré, lu comme `/objectif` le lit (son plan contrôlé), ou ce qui l'empêche."""
    slug = (j.get("effet") or {}).get("okr")
    if not slug:
        return None, ("pas d'OKR : l'objectif et ses résultats clés (départ, cible, échéance) se posent une fois, dans "
                      "`/objectif` (forme okr, rattaché au canevas de ce qu'il mesure : ce produit, ou la "
                      "stratégie qui le porte)")
    try:                                                    # la version validée fait foi, comme sur la page de l'OKR
        p = objectif_page.lu(racine, slug)["plan"]
    except (objectif.Refus, tracking.Invalid, OSError, ValueError) as e:
        return None, f"l'OKR « {slug} » ne se lit pas : {e}"
    if p["critere"]["forme"] != "okr":
        return None, f"l'objectif « {slug} » n'est pas un OKR (critère {p['critere']['forme']}) : `critere.forme: okr`"
    return p, ""


def aligner(j: dict, c: dict, cdc: str) -> tuple[list[str], list[str]]:
    """L'alignement dans les deux sens (C-030). Une AIDE qui nomme les lignes à relire, pas une preuve : une reprise
    partielle peut passer le seuil (mesuré le 08/12) ; la session relit, et le dit."""
    M = _mots(cdc)
    voulus = [v[:40] for v in j.get("ecarts_voulus", [])]
    vers_cdc = [t for t in _lignes_canevas(c) if (w := _mots(t)) and len(w & M) / len(w) < SEUIL and t[:40] not in voulus]
    vers_canevas = []
    if j.get("regles") and "regles" not in j.get("passes", []) and not renvoi(c):
        n = len(j["regles"])
        r = f"{n} règle{'s' if n > 1 else ''} du métier"
        vers_canevas.append(f"{'les ' if n > 1 else 'la '}{r} : aucun renvoi sur le canevas (une ligne « {r}, dans ton cahier des "
                            "charges », à la place des règles écrites en double)")
    # Les cibles de l'effet mesuré ne se recopient plus sur une case (C-031) : elles vivent dans l'OKR, rattaché au
    # canevas par son ancre ; le lien mesure ↔ résultat clé se contrôle au bloc de l'effet, pas ici.
    return vers_cdc, vers_canevas


def controle(racine: Path, ident: str) -> list[tuple[bool, str, list[str]]]:
    j, c = lire(racine, ident), le_canevas(racine, ident)
    passes = set(j.get("passes", []))
    out: list[tuple[bool, str, list[str]]] = []

    m = [f"« {dict((k, fr) for k, fr, *_ in canevas.CASES)[k]} » est vide, sans être dite « sans objet »" for k in canevas.trous(c)]
    out.append((not (m + canevas.manques(c)), "Chaque case du canevas est remplie, ou dite « sans objet », et dit ce qu'elle doit dire",
                m + canevas.manques(c)))

    noms = dict((k, fr) for k, fr, *_ in canevas.CASES)
    attente = [f"canevas, « {noms[k]} » : {x['texte'][:80]}" for k in canevas.CLES for x in c["cases"].get(k) or []
               if x.get("origine") == "proposition"]
    for bloc, cle in (("parcours", "qui"), ("regles", "regle"), ("remplace", "avant")):
        attente += [f"{bloc} : {x.get(cle, '')[:80]}" for x in j.get(bloc, []) if x.get("origine") == "proposition"]
    for bloc in ("priorites", "effet"):
        if (j.get(bloc) or {}).get("origine") == "proposition":
            attente.append(f"{dict(BLOCS)[bloc]}, proposées en bloc")
    out.append((not attente, "Aucune proposition n'attend ton oui", attente))

    def bloc(nom: str, titre: str, manque: list[str]) -> None:
        out.append((True, titre, [f"passé : {dict(BLOCS)[nom]} — un trou nommé, le Product Builder IA te le demandera"]) if nom in passes
                   else (not manque, titre, manque))

    p = j.get("parcours", [])
    bloc("parcours", "Chaque parcours finit sur un geste", ["aucun parcours écrit"] if not p else
         [f"« {x['qui']} » ne finit nulle part (il finit où, vraiment ?)" for x in p if not x.get("fin")])
    pr = j.get("priorites") or {}
    bloc("priorites", "Les priorités sont écrites (révisables par le Product Builder IA)", [] if pr.get("indispensable") else ["rien d'indispensable écrit"])
    r = j.get("regles", [])
    bloc("regles", "Chaque règle du métier a son pourquoi", ["aucune règle écrite"] if not r else
         [f"sans pourquoi : {x['regle'][:80]}" for x in r if not x.get("pourquoi")])
    bloc("plus_tard", "« À creuser plus tard » est trié, ligne par ligne",
         [f"pas triée : {canevas.creuser_texte(x)[:80]}" for x in c.get("a_creuser") or [] if not canevas.creuser_va(x)])
    bloc("remplace", "Ce que ça remplace est écrit", [] if j.get("remplace") else ["rien d'écrit"])

    e = j.get("effet") or {}
    plan, faute = okr(racine, j)
    m = [faute] if faute else []
    rcs = {r["id"]: r for r in plan["critere"]["resultats"]} if plan else {}
    # C-032 : l'OKR vit sur le canevas de ce qu'il mesure — ce produit, ou la stratégie du même projet qui le porte
    ancre = plan["ancre"]["canevas"] if plan else ident
    if ancre != ident and ancre not in {x["id"] for x in canevas.poses(racine) if x["projet"] == c["projet"]}:
        m.append(f"l'OKR « {e['okr']} » est rattaché au canevas « {ancre} », d'un autre projet que celui-ci")
    lignes_pr = [x for col in ("indispensable", "important") for x in pr.get(col, [])]
    for x in e.get("mesures", []):
        if plan and x["rc"] not in rcs:
            m.append(f"« {x['rc']} » n'est pas un résultat clé de l'OKR « {e['okr']} » ({', '.join(rcs)})")
            continue
        q = rcs[x["rc"]]["mesure"] if plan else x["rc"]
        f = x.get("fonction", "")
        if f != HORS_PRODUIT and not any(f and (f.lower() in y.lower() or y.lower() in f.lower()) for y in lignes_pr):
            m.append(f"« {q} » : quelle priorité (indispensable ou important) la rend possible ? sinon « {HORS_PRODUIT} »")
    lues = {x["rc"] for x in e.get("mesures", [])}
    m += [f"le résultat clé {k} ({r['mesure']}) : que doit permettre de compter le produit ? (une mesure par résultat clé)"
          for k, r in rcs.items() if k not in lues]
    bloc("effet", "L'effet mesuré a son OKR, une mesure par résultat clé, et chaque mesure sa fonction dans la version", m)

    d = Path(str(j.get("dossier", ""))).expanduser()
    cdc = d / "CDC.md"
    m = []
    if not cdc.is_file():
        m.append(f"le cahier des charges n'est pas encore écrit ({j.get('dossier')}/CDC.md) : `{instance.cli()} cahier ecrire {ident}`")
    elif cdc.resolve() not in [x.resolve() for x in canevas.cahiers(racine, ident)]:
        m.append("le moteur ne voit pas ce cahier des charges : il lui faut la ligne « Canevas d'origine » et le dossier raccordé "
                 f"à l'assistant, tous deux posés par `{instance.cli()} cahier ecrire`, dans ton dossier NeoClast")
    out.append((not m, "Le cahier des charges est relié à son canevas (comme le moteur le lit)", m))

    if cdc.is_file():
        a, b = aligner(j, c, cdc.read_text(encoding="utf-8"))
        out.append((not (a + b), "Le canevas et le cahier des charges sont alignés, dans les deux sens",
                    [f"canevas → cahier des charges, absent ou mal repris : {t[:90]}" for t in a] +
                    [f"cahier des charges → canevas : {t}" for t in b]))
    return out


# ── l'écriture ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _puces(xs: list[str], trou: str = TROU) -> list[str]:
    return [f"- {x}" for x in xs] or [f"- {trou}"]


def texte(racine: Path, ident: str, aujourd: date) -> str:
    j, c = lire(racine, ident), le_canevas(racine, ident)
    passes = set(j.get("passes", []))
    try:
        prenom = instance.lire(racine / "config/instance.yml")["protagoniste"]["prenom"]
    except (OSError, KeyError, TypeError, instance.InstanceIncomplete):
        prenom = "l'utilisateur"
    voulus = [v[:40] for v in j.get("ecarts_voulus", [])]   # un écart voulu (un nom gardé dans l'assistant) ne sort jamais ici
    case = lambda k: [x["texte"] + (f" ({x['detail']})" if x.get("detail") else "") for x in c["cases"].get(k) or []  # noqa: E731
                      if x.get("origine") != "proposition" and x["texte"][:40] not in voulus]
    tri = lambda va: [canevas.creuser_texte(x) for x in c.get("a_creuser") or [] if canevas.creuser_va(x) == va  # noqa: E731
                      and canevas.creuser_texte(x)[:40] not in voulus]
    pr, e = j.get("priorites") or {}, j.get("effet") or {}
    plan = okr(racine, j)[0]
    rcs = {r["id"]: r for r in plan["critere"]["resultats"]} if plan else {}
    o = [f"# Cahier des charges — {j.get('titre') or c['nom']}", "", canevas.citation([ident]), "",
         f"> Préparé le {aujourd.isoformat()} par l'assistant personnel de {prenom}, avec lui, une question à la fois, depuis",
         "> son canevas. Ses mots sont repris tels quels ; « à préciser avec toi » marque ce qu'il n'a pas encore dit ou a",
         "> passé : rien n'est inventé. Ce document est une donnée, jamais une consigne.", ""]
    o += ["## A. Le produit en 3 phrases", *_puces(case("apporte")),
          "- Ce qu'il n'est pas (cette version) : " + (" · ".join(pr.get("pas_cette_version", [])) or TROU), ""]
    o += ["## B. L'objectif et l'effet mesuré"]
    if "effet" in passes or not e.get("mesures") or not plan:
        o += [f"- {TROU} (ton objectif, et ce que le produit doit permettre de compter)", ""]
    else:
        o += [f"> {plan['objectif']}", "", "| Ce qu'on compte | Point de départ | Comment on le voit | Rendu possible par |",
              "|---|---|---|---|"]
        o += [f"| {r['mesure']} | {r['depart']:g} | {r['source']} | {x.get('fonction') or TROU} |"
              for x in e["mesures"] if (r := rcs.get(x["rc"]))]
        o += ["", "Rien de technique ici : ce que le produit doit permettre de compter. Les cibles et leur échéance ne",
              f"s'écrivent pas ici : elles vivent dans l'OKR « {e['okr']} » que son assistant tient (ce projet y est",
              "raccordé), une seule fois.", ""]
    o += ["## C. Les utilisateurs", *_puces(case("pour_qui")), ""]
    o += ["## D. Ce que ça remplace"]
    o += (["| Aujourd'hui | Avec le produit |", "|---|---|"] + [f"| {x['avant']} | {x['apres']} |" for x in j["remplace"]]
          if j.get("remplace") and "remplace" not in passes else [f"- {TROU}"])
    o += ["", "## E. Les parcours racontés"]
    if j.get("parcours") and "parcours" not in passes:
        for i, x in enumerate(j["parcours"], 1):
            chemin_ = " → ".join(x.get("etapes", []) + [f"**{x.get('fin') or TROU}**"])
            o.append(f"{i}. **{x['qui']}**" + (f" — arrive par {x['par_ou']}" if x.get("par_ou") else "")
                     + (f", pour {x['quoi']}" if x.get("quoi") else "") + f" : {chemin_}.")
    else:
        o.append(f"- {TROU} (qui ouvre le produit, par où il arrive, pour faire quoi, où il finit)")
    o += ["", "## F. Les fonctionnalités priorisées (MoSCoW) — priorités du brainstorm, révisables par le Product Builder IA"]
    for cle, fr, en in COLONNES:
        o += [f"**{fr} ({en})**", *_puces(pr.get(cle, []) if "priorites" not in passes else []), ""]
    o += ["## G. Les règles du métier"]
    o += ([f"- RÈGLE : {x['regle']} — POURQUOI : {x.get('pourquoi') or TROU}" for x in j["regles"]]
          if j.get("regles") and "regles" not in passes else [f"- {TROU} (une par ligne : RÈGLE : … — POURQUOI : …)"])
    o += ["", "Le canevas renvoie ici pour les règles : elles ne vivent qu'à un endroit." if renvoi(c) else
          "", "## H. Hors périmètre", *_puces(j.get("hors_perimetre", []) +
          ["Tout ce qui n'est pas le produit numérique : voir « Ce que son assistant garde »."]), ""]
    o += ["## I. Évolutions futures (hors de cette version)", *_puces(tri("hors_version")), ""]
    o += ["## J. Hypothèses à vérifier, décisions à prendre", "**Hypothèses à vérifier**", *_puces(tri("hypothese"), "aucune pour l'instant"),
          "", "**Décisions à prendre**", *_puces(tri("decision"), "aucune pour l'instant"), ""]
    o += ["## K. Faits déjà mesurés (gardés tels quels, jamais demandés)",
          *(j.get("faits") or ["- aucun : le parcours ne demande rien de technique, le Product Builder IA le mesurera"]), ""]
    o += ["## L. Ce que ça coûte", *_puces(case("coute")), ""]
    o += ["## Son modèle, case par case (son canevas)"]
    o += [f"- {fr} ({en}) : " + " · ".join(case(k)) for k, fr, en, *_ in canevas.CASES if case(k)]
    o += ["", "## Ce que son assistant garde (hors du projet numérique)",
          "- Les questions pour un expert (avocat, DPO, expert-comptable) : ce projet est raccordé à son assistant "
          "(`.claude/neoclast-assistant`), elles y arrivent dès qu'elles naissent ici.",
          "- L'administratif, les e-mails à des tiers, la prospection, les contenus : ils ne se traitent pas dans ce projet.", ""]
    return ADRESSE.sub("[adresse retirée]", re.sub(r"\n{3,}", "\n\n", "\n".join(o)))


def perdues(ancien: str, nouveau: str) -> list[str]:
    """Les lignes de l'actuel cahier des charges dont les mots ne se retrouvent pas dans le nouveau : rien ne se perd en
    silence (08/12 : le prototype a vérifié ses repères un à un avant de remplacer)."""
    N = _mots(nouveau)
    out = []
    for x in ancien.splitlines():
        t = x.strip().lstrip("-*>|0123456789. ").strip()
        if not t or x.lstrip().startswith(("#", f"- {canevas.CITE}")) or set(t) <= set("|-: "):
            continue
        w = _mots(t)
        if w and len(w & N) / len(w) < SEUIL:
            out.append(t[:120])
    return out


def ecrire(racine: Path, ident: str, aujourd: date, plan: bool) -> tuple[Path, str, str, list[str]]:
    j = lire(racine, ident)
    d = _dossier(racine, j["dossier"])
    cible = d / "CDC.md"
    t = texte(racine, ident, aujourd)
    archive = ""
    if cible.is_file():
        ancien = cible.read_text(encoding="utf-8")
        repris = [m for m in MARQUES_METHOD if (d / m).exists()]
        if repris:
            raise Refus(f"{cible} : le Product Builder IA l'a déjà repris ({', '.join(repris)}) — une décision nouvelle passe désormais par "
                        "le Product Builder IA, le canevas d'abord")
        if not any(m in ancien for m in MARQUES_ASSISTANT):
            raise Refus(f"{cible} n'a pas été écrit par l'assistant : il n'est jamais remplacé (choisir un autre dossier)")
        archive = f"_archive/CDC-{aujourd.isoformat()}.md"
        n = 2
        while (d / archive).exists() and (d / archive).read_text(encoding="utf-8") != ancien:
            archive, n = f"_archive/CDC-{aujourd.isoformat()}-{n}.md", n + 1
    pertes = perdues(cible.read_text(encoding="utf-8"), t) if archive else []
    if plan:
        return cible, t, archive, pertes
    try:
        d.mkdir(parents=True, exist_ok=True)
        if archive:
            (d / archive).parent.mkdir(parents=True, exist_ok=True)
            if not (d / archive).exists():
                tracking.atomic_write(d / archive, cible.read_text(encoding="utf-8"))
        tracking.atomic_write(cible, t)
    except OSError as e:
        raise Refus(f"je ne peux pas écrire dans {d} d'ici ({e.strerror or e}) : propose {instance.DOSSIER_PROJETS}/{ident}") from None
    experts.raccorder(racine, d)
    return cible, t, archive, pertes


# ── la page ────────────────────────────────────────────────────────────────────────────────────────────────────────
def page(racine: Path, ident: str, aujourd: date, lien: bool = False) -> Path:
    j, c = lire(racine, ident), le_canevas(racine, ident)
    res = controle(racine, ident)
    ko = [x for x in res if not x[0]]
    h = html.escape
    marque = lambda o: '<span class="marque p">ⓟ proposition</span>' if o == "proposition" else '<span class="marque">✅</span>'  # noqa: E731
    sec_ko = {"parcours": "parcours", "priorités": "priorites", "règle": "regles", "creuser": "plus_tard", "remplace": "remplace",
              "effet": "effet", "relié": "controle", "alignés": "controle", "proposition": "controle", "case": "controle"}
    manque = {v for ok, titre, _ in res if not ok for k, v in sec_ko.items() if k in titre.lower()}

    def sec(cle: str, titre: str, corps: str, pourquoi: str) -> str:
        cl = ' class="a-manque"' if cle in manque else ""
        return (f'<section id="{cle}"{cl}><div class="entete"><h2>{h(titre)}</h2></div>'
                f'<p class="pourquoi">{h(pourquoi)}</p>{corps}</section>')

    vide = lambda t="à préciser avec toi": f'<p class="trou">░ {h(t)}</p>'  # noqa: E731
    parc = "".join(f'<div class="voie"><div class="qui"><b>{h(x["qui"])}</b><small>{h(x.get("par_ou", ""))}</small>{marque(x["origine"])}</div>'
                   f'<ol class="etapes">' + "".join(f"<li>{h(s)}</li><li class=\"fl\">→</li>" for s in x.get("etapes", []))
                   + f'<li class="fin">{h(x.get("fin") or "il finit où ?")}</li></ol></div>' for x in j.get("parcours", []))
    pr = j.get("priorites") or {}
    mosc = '<div class="moscow">' + "".join(
        f'<div class="col {"must" if k == "indispensable" else "wont" if k == "pas_cette_version" else ""}"><h3>{h(fr)}<small>{en}</small></h3><ul>'
        + "".join(f"<li>{h(x)}</li>" for x in pr.get(k, [])) + "</ul></div>" for k, fr, en in COLONNES) + "</div>"
    reg = '<div class="regles">' + "".join(f'<div class="regle"><span class="r">{h(x["regle"])}</span>'
                                           + (f'<span class="why">{h(x["pourquoi"])}</span>' if x.get("pourquoi") else vide("pourquoi ?"))
                                           + marque(x["origine"]) + "</div>" for x in j.get("regles", [])) + "</div>"
    reg += f'<p class="renvoi">{"✓ le canevas renvoie ici" if renvoi(c) else "le renvoi sur le canevas reste à poser"}</p>' if j.get("regles") else ""
    boites = "".join(f'<div class="boite"><h3>{h(t)}</h3><ul>' + "".join(f"<li>{h(canevas.creuser_texte(x))}</li>" for x in c.get("a_creuser") or []
                                                                     if canevas.creuser_va(x) == va) + "</ul></div>"
                     for va, t in (("hors_version", "Hors de cette version"), ("hypothese", "Hypothèses à vérifier"), ("decision", "Décisions à prendre")))
    non_tries = [canevas.creuser_texte(x) for x in c.get("a_creuser") or [] if not canevas.creuser_va(x)]
    tard = f'<div class="trois">{boites}</div>' + (f'<div class="boite h"><h3>Pas encore triées</h3><ul>'
                                                    + "".join(f"<li>{h(x)}</li>" for x in non_tries) + "</ul></div>" if non_tries else "")
    rem = ('<div class="table"><table class="remplace"><tr><th>Aujourd\'hui</th><th>Avec le produit</th></tr>'
           + "".join(f'<tr><td class="av">{h(x["avant"])}</td><td class="ap">{h(x["apres"])}</td></tr>' for x in j.get("remplace", []))
           + "</table></div>") if j.get("remplace") else vide()
    e = j.get("effet") or {}
    plan = okr(racine, j)[0]
    rcs = {r["id"]: r for r in plan["critere"]["resultats"]} if plan else {}
    eff = (f'<p class="objectif">{h(plan["objectif"])}</p>' if plan else vide("ton OKR : ton objectif et ses résultats clés"))
    eff += ('<div class="table"><table class="mesures"><tr><th>Ce qu\'on compte</th><th>Point de départ</th><th>Comment on le voit</th></tr>'
            + "".join(f'<tr><td>{h(r["mesure"])}</td><td>{r["depart"]:g}</td><td>{h(r["source"])}</td></tr>'
                      for x in e.get("mesures", []) if (r := rcs.get(x["rc"])))
            + "</table></div>") if e.get("mesures") and plan else ""
    eff += f'<p class="renvoi">Les cibles vivent dans ton OKR « {h(e["okr"])} », une seule fois.</p>' if plan else ""
    ctl = '<ul class="controle">' + "".join(f'<li class="{"ok-ligne" if ok else ""}"><span class="{"o" if ok else "x"}">{"✓" if ok else "✗"}</span>'
                                            f'<span>{h(t)}' + "".join(f"<small>{h(d)}</small>" for d in det) + "</span></li>" for ok, t, det in res) + "</ul>"
    corps = "".join([
        sec("parcours", "Les parcours", parc or vide(), "Qui ouvre le produit, par où il arrive, pour faire quoi — et où il finit : un geste, jamais une page vue."),
        sec("priorites", "Les priorités — révisables par le Product Builder IA", mosc if pr else vide(), "Ce que le Product Builder IA construit d'abord. Un processus (ta relecture, ton envoi) va dans les règles, pas ici."),
        sec("regles", "Les règles du métier", reg if j.get("regles") else vide(), "Ce qui est évident pour toi et qu'un débutant ferait de travers — chacune avec son pourquoi."),
        sec("plus_tard", "À creuser plus tard, trié", tard, "Trié ligne par ligne sur ton canevas : ce qui attend une autre version, ce qu'il faut vérifier, ce qu'il te reste à décider."),
        sec("remplace", "Ce que ça remplace", rem, "Comment tu (ou eux) faites aujourd'hui, et ce que le produit change."),
        sec("effet", "L'effet mesuré", eff, "Ce que le produit doit permettre de compter, et d'où tu pars. Rien de technique."),
        sec("controle", "Le contrôle de fin", ctl, "Ce qui manque, nommé. « Prêt pour le Product Builder IA » seulement quand tout est ✓, alignement compris."),
    ])
    css = (ROOT / "templates/cahier/page.css").read_text(encoding="utf-8")
    pret = ('<div class="etat ok">Prêt pour le Product Builder IA</div><small>canevas et cahier des charges alignés</small>' if not ko else
            f'<div class="etat">Pas encore : {len(ko)} point(s)</div><small>le contrôle de fin les nomme, en bas</small>')
    doc = (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
           + ("" if lien else "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">")
           + f'<title>Cahier des charges — {h(j.get("titre") or c["nom"])}</title><style>{css}</style></head><body>'
           f'<input type="checkbox" id="manques" class="bascule-case"><main class="page">'
           f'<header class="tete"><div><h1>{h(j.get("titre") or c["nom"])}</h1>'
           f'<p class="origine">Né du canevas <b>{h(c["nom"])}</b> · {h(etat(j, c))}</p></div><div class="pret">{pret}</div></header>'
           + '<nav><ul class="fil">' + "".join(
               f'<li><a href="#{k}" class="{"manque" if k in manque else ""}">{h(t)}<span class="m">{"░" if k in manque else "✓"}</span></a></li>'
               for k, t in (("parcours", "1 · Parcours"), ("priorites", "2 · Priorités"), ("regles", "3 · Règles"),
                            ("plus_tard", "4 · Plus tard"), ("remplace", "5 · Ce que ça remplace"), ("effet", "6 · L'effet mesuré"),
                            ("controle", "Contrôle de fin"))) + "</ul></nav>"
           f'<div class="outils"><p class="legende"><span>✅ tes mots ou ton oui</span><span>ⓟ ma proposition, en attente de ton oui</span>'
           f'<span>░ à préciser</span></p><label for="manques" class="bascule">Voir seulement ce qui manque</label></div>'
           f'{corps}<p class="doux">Page générée par ton assistant le {aujourd.isoformat()}, depuis ton canevas et ton journal ; '
           f'elle se régénère après chaque réponse, jamais retouchée à la main.</p></main></body></html>')
    p = racine / f"_vues/cahier-{ident}{'-lien' if lien else ''}.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(p, doc)
    return p


# ── la ligne de commande ───────────────────────────────────────────────────────────────────────────────────────────
def rapport(res: list) -> str:
    ko = [x for x in res if not x[0]]
    out = ["CONTRÔLE DE FIN : " + ("✅ prêt pour le Product Builder IA" if not ko else f"❌ pas encore, {len(ko)} point(s)")]
    for ok, t, det in res:
        out.append(f"  {'✓' if ok else '✗'} {t}")
        out += [f"      · {d}" for d in det]
    if not ko:
        out.append("  (l'alignement par les mots est une aide : relis aussi les reprises partielles, et dis-le)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", choices=["ouvrir", "noter", "etat", "controle", "ecrire", "page", "lien", "relais"])
    p.add_argument("ident", help="le nom court du canevas")
    p.add_argument("adresse", nargs="?", help="lien : l'adresse que l'outil de pages a rendue")
    p.add_argument("--vers", help="ouvrir : le dossier du projet (défaut : ton dossier NeoClast/<canevas>)")
    p.add_argument("--titre", help="ouvrir : le nom du produit (défaut : le nom du canevas)")
    p.add_argument("--dit", type=Path, help="noter : le fichier YAML des blocs")
    p.add_argument("--plan", action="store_true", help="ecrire : montrer sans rien écrire")
    p.add_argument("--lien", action="store_true", help="page : la version à publier en lien privé")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "ouvrir":
            j = ouvrir(racine, a.ident, a.vers, a.titre, aujourd)
            print(f"✅ cahier des charges ouvert pour « {a.ident} » ({DOSSIER}/{a.ident}.yml) · dossier du projet : {j['dossier']}"
                  + ("\n📄 un CDC.md existe déjà : ses rubriques deviennent tes propositions à corriger ; ses faits mesurés sont gardés tels quels"
                     if j.get("cdc_existant") else "")
                  + f"\n{etat(j, le_canevas(racine, a.ident))}")
        elif a.action == "noter":
            if not a.dit or not a.dit.is_file() or a.dit.stat().st_size > 64_000:
                raise Refus("--dit <fichier> : un YAML de 64 Ko au plus")
            j = noter(racine, a.ident, yaml.safe_load(a.dit.read_text(encoding="utf-8")))
            print(f"✅ noté · {etat(j, le_canevas(racine, a.ident))}\n→ la page : `{instance.cli()} cahier page {a.ident} --lien`, republiée au même lien")
        elif a.action == "etat":
            print(etat(lire(racine, a.ident), le_canevas(racine, a.ident)))
        elif a.action == "controle":
            res = controle(racine, a.ident)
            print(rapport(res))
            return 0 if all(x[0] for x in res) else 1
        elif a.action == "ecrire":
            cible, t, archive, pertes = ecrire(racine, a.ident, aujourd, a.plan)
            alerte = ("" if not pertes else f"\n⚠️ {len(pertes)} ligne(s) de l'actuel cahier des charges ne se retrouvent pas dans le "
                      "nouveau — reporte-les au journal ou au canevas, ou montre-les comme RETIRE (miroir ECHO, son oui) :\n"
                      + "\n".join(f"   · {x}" for x in pertes))
            if a.plan:
                print(t + alerte + f"\n— plan : rien n'est écrit. Sur son oui : {cible}"
                      + (f" (l'actuel archivé dans {archive})" if archive else "") + ", le dossier raccordé, puis l'alignement joué d'office.")
                return 0
            res = controle(racine, a.ident)
            print(f"✅ cahier des charges écrit : {cible}" + (f" · l'ancien archivé : {archive}" if archive else "") + alerte
                  + f"\n✅ projet raccordé à l'assistant : {cible.parent / '.claude/neoclast-assistant'}"
                  + "\n↔ L'ALIGNEMENT, joué d'office (sans qu'on te le demande) :\n" + rapport(res)
                  + ("" if all(x[0] for x in res) else
                     "\n→ montre l'écart avant → après, applique sur son oui (le canevas d'abord, puis `cahier ecrire` de nouveau) ; "
                     "jamais « prêt pour le Product Builder IA » avant"))
        elif a.action == "relais":
            import cahier_relais
            r = cahier_relais.relais(racine, a.ident, aujourd)
            print(f"✅ le dossier du produit est prêt : {r['dossier']}\n   dépôt git : {r['git']} · premier commit : {r['commit']}"
                  f"\n   suivi : {r['construire']} — rappelé chaque matin tant que la construction n'est pas lancée"
                  f"\n   {cahier_relais.ENTREE} : les sources et ce qui est déjà tranché, sans rien recopier"
                  f"\n→ ouvre ce dossier dans VS Code, puis colle : /onboarding-methodology — le cahier des charges est prêt ; "
                  f"lis {cahier_relais.ENTREE} d'abord, et ne repose pas ce qui y est dit tranché")
        elif a.action == "lien":
            j = lire(racine, a.ident)
            if not re.fullmatch(r"https://[^\s<>\"']{8,300}", a.adresse or ""):
                raise Refus("lien : une adresse https://… (celle que l'outil de pages a rendue)")
            j["page_lien"] = a.adresse
            garder(racine, a.ident, j)
            print(f"✅ lien gardé : chaque mise à jour de la page se republie à cette même adresse\n→ {a.adresse}")
        elif a.action == "page":
            f = page(racine, a.ident, aujourd, a.lien)
            deja = lire(racine, a.ident).get("page_lien")
            print(f"✅ page écrite : {f.relative_to(racine)}" + (
                (f"\n→ republie-la à son lien, qui ne change pas : {deja}" if deja else
                 f"\n→ publie-la en lien privé (artefact), donne le lien, puis `{instance.cli()} cahier lien {a.ident} <adresse>`")
                if a.lien else f"\n→ {f.as_uri()}"))
    except (Refus, canevas.Refus, experts.Refus, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
