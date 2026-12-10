#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Le canevas d'une proposition de valeur (05/12/2026, séance d'essai 4 : « c'est beaucoup mieux de l'avoir en visuel
dans son navigateur ») : ses neuf cases gardées dans l'instance, montrées case par case à l'écran, et sur une page
où l'on passe d'un projet à l'autre. Séance 6 (« je veux avoir un lien […] plutôt que d'ouvrir un file HTML ») : la
page se donne en lien privé quand l'outil de pages du harnais existe (artefact sous Claude), le fichier local en
secours. Aucun service extérieur obligatoire.

    solo canevas                                  les canevas posés, et leurs trous
    solo canevas poser <nom-court> --dit <fichier>   le canevas entier, en YAML : {projet, nom, cases, a_creuser, …}
    solo canevas montrer <nom-court | exemple> [--cases a,b]   l'écran : un trait entre deux cases
    solo canevas page [--ouvrir]                  écrit `_vues/canevas.html` (vue générée) et donne son adresse
    solo canevas page --lien                      écrit `_vues/canevas-lien.html`, la même page à publier en lien privé
    solo canevas lien <adresse>                   garde le lien publié : les mises à jour se republient au même lien
    solo canevas scan <nom-court>                 se suffit-il, ou deux propositions de valeur ? (C-032, n'écrit rien)

Une ligne d'une case est un texte (ses mots) ou {texte, detail, origine} ; origine : mots · proposition · accepte ·
a_preciser. Une case sans ligne est un trou, sauf si elle est dite `sans_objet` ; une case remplie peut aussi ne pas
dire ce qu'elle doit dire (le coût : du temps ET de l'argent) — elle est alors « à compléter », jamais « aucun trou »
(08/12/2026 : « aucun trou » rendu une vingtaine de fois sur un coût qui ne disait ni temps ni argent). Ce qui ne fait
pas la proposition de valeur va dans `a_creuser`, jamais effacé : une ligne est un texte, ou {texte, va} quand elle est
triée pour le cahier des charges (va : hors_version · hypothese · decision · regle · priorite). La méthode qui s'en
sert : le skill `canevas`, puis le skill `cahier-des-charges`.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import textwrap
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boussole  # noqa: E402
import formation_banque as banque  # noqa: E402
import formation_page as fpage  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESSOURCES = ROOT / "templates"
DOSSIER = Path("00-boussole/canevas")
VUE = "_vues/canevas.html"
VUE_LIEN = "_vues/canevas-lien.html"
PAGE_PUBLIEE = Path("00-boussole/canevas-page.yml")   # {url, depuis} : le lien privé de sa page (hors du dossier des canevas)
BASES = "les-bases-de-ton-assistant"
ORIGINES = {"mots": "✅ tes mots", "proposition": "ⓟ proposition", "accepte": "✅ accepté", "a_preciser": "✅ tes mots · à préciser"}
LIGNES_MAX, TEXTE_MAX, LARGEUR = 12, 300, 61
# C-032, la page des canevas (09/12, confirmé par l'utilisateur fondateur) : « des petits bullet points […] percutants avec
# en dessous un petit peu de détails, mais en moins gras et plus discret ». Une puce plus longue n'est jamais refusée
# (un canevas refusé disparaîtrait de la page) : elle se signale, et la puce courte se propose, ses mots allant au détail.
PUCE_MAX = 80
# « le produit, ça peut être l'icône sous forme de diamant […] la stratégie […] peut-être un cerveau » : une icône par
# dimension, jamais déduite (dite par l'utilisateur, ou absente). Le losange plein : le diamant en émoji est le repère de NeoClast.
DIMENSIONS = {"produit": ("◆", "produit"), "strategie": ("🧠", "stratégie")}
CITE = "Canevas d'origine"   # la ligne par laquelle un cahier des charges cite le canevas dont il est né (`passage`)
# Le tri de « À creuser plus tard » porté par chaque ligne (08/12/2026 : un tri recompté se fausse dès qu'on fusionne)
TRI = {"hors_version": "hors de cette version", "hypothese": "hypothèse à vérifier", "decision": "décision à prendre",
       "regle": "devenue une règle du métier", "priorite": "devenue une priorité"}
# Ce qu'une case doit dire, au-delà d'avoir une ligne (même date : le coût rempli d'une ligne sans temps ni argent)
TEMPS = re.compile(r"\b(heures?|\d+ ?h\b|jours?|semaines?|mois|minutes?|soirs?|matins?|week-ends?|temps)\b", re.I)
ARGENT = re.compile(r"(€|\beuros?\b|\bbudget|\bgratuit|\babonnement|\bpayant|\bargent\b|\bd[ée]pens|\bprix\b|\bco[uû]ts? de)", re.I)
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()

# clé · en français · en anglais · place dans la grille de la page · « c'est quoi, cette case ? » (sans métier)
CASES = [
    ("apporte", "Ce que j'apporte", "Value proposition", "vp", "La case centrale : ce que les personnes de « Pour qui » gagnent grâce à toi. Un nom court, par ce que tu fabriques."),
    ("pour_qui", "Pour qui", "Customer segments", "se", "Les personnes pour qui tu le fais. Seulement celles qui reçoivent directement ce que tu apportes."),
    ("par_ou", "Par où", "Channels", "ca", "Le moment ou l'endroit où ce que tu apportes leur arrive."),
    ("lien", "Le lien", "Customer relationships", "re", "Ce qui les fait revenir et les attache à toi."),
    ("fais", "Ce que je fais", "Key activities", "ac", "Ce que tu fais concrètement, chaque semaine, pour que ça marche."),
    ("appui", "Ce sur quoi je m'appuie", "Key resources", "rs", "Ce dont tu te sers : tes notes, tes documents, tes savoirs, ta veille, ton matériel."),
    ("avec_qui", "Avec qui", "Key partners", "pa", "Les personnes ou les structures sans qui tu ne pourrais pas le faire."),
    ("coute", "Ce que ça me coûte", "Cost structure", "co", "Ton temps, ton argent, ton énergie. Ce qui te pèse aussi."),
    ("rapporte", "Ce que ça rapporte", "Revenue streams", "rv", "Pas seulement de l'argent : du temps gagné, un plaisir, une reconnaissance, une expérience."),
]
CLES = [c[0] for c in CASES]


class Refus(ValueError):
    pass


def _texte(v, quoi: str, requis: bool = True) -> str:
    if v is not None and not isinstance(v, (str, int, float)):
        raise Refus(f"`{quoi}` : un texte d'une ligne")
    s = str(v if v is not None else "").strip()
    if (requis and not s) or "\n" in s or len(s) > TEXTE_MAX:
        raise Refus(f"`{quoi}` : un texte d'une ligne, {TEXTE_MAX} caractères au plus" + (" (il manque)" if not s else ""))
    return s


def valider(nom_court: str, brut, projets: list[dict] | None) -> dict:
    """Le canevas tel qu'il sera écrit ; lève Refus sans rien écrire."""
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", nom_court or "") or nom_court == "exemple":
        raise Refus("le nom court : minuscules, chiffres, tirets (« exemple » est réservé)")
    if not isinstance(brut, dict):
        raise Refus("--dit : un YAML {projet, nom, cases}")
    inconnues = sorted(set(brut) - {"projet", "nom", "dimension", "skill", "cases", "sans_objet", "a_creuser"})
    cases = brut.get("cases") or {}
    if inconnues or not isinstance(cases, dict) or set(cases) - set(CLES):
        raise Refus(f"clés inconnues : {inconnues or sorted(set(cases) - set(CLES))} ; les cases : {', '.join(CLES)}")
    projet = _texte(brut.get("projet"), "projet")
    if projets is not None and projet not in {p.get("id") for p in projets}:
        raise Refus(f"le projet « {projet} » n'est pas dans la boussole ({', '.join(p.get('id', '') for p in projets) or 'aucun projet'})")
    out = {"type": "canevas", "projet": projet, "nom": _texte(brut.get("nom"), "nom")}
    if brut.get("dimension") is not None:
        if brut["dimension"] not in DIMENSIONS:
            raise Refus(f"`dimension` : {' · '.join(DIMENSIONS)} (ou rien, tant qu'il ne l'a pas dite)")
        out["dimension"] = brut["dimension"]
    if brut.get("skill"):
        out["skill"] = _texte(brut["skill"], "skill")
    out["cases"] = {}
    for cle in CLES:
        lignes = cases.get(cle) or []
        if not isinstance(lignes, list) or len(lignes) > LIGNES_MAX:
            raise Refus(f"case `{cle}` : une liste de {LIGNES_MAX} lignes au plus")
        propres = []
        for x in lignes:
            x = x if isinstance(x, dict) else {"texte": x}
            if set(x) - {"texte", "detail", "origine"} or x.get("origine", "mots") not in ORIGINES:
                raise Refus(f"case `{cle}` : une ligne est un texte, ou {{texte, detail, origine}} ; origine : {' · '.join(ORIGINES)}")
            ligne = {"texte": _texte(x.get("texte"), f"{cle}.texte"), "origine": x.get("origine", "mots")}
            if x.get("detail"):
                ligne["detail"] = _texte(x["detail"], f"{cle}.detail")
            propres.append(ligne)
        out["cases"][cle] = propres
    sans = brut.get("sans_objet") or []
    creuser = brut.get("a_creuser") or []
    if not isinstance(sans, list) or set(sans) - set(CLES) or not isinstance(creuser, list) or len(creuser) > 3 * LIGNES_MAX:
        raise Refus("`sans_objet` : des noms de cases ; `a_creuser` : une liste de lignes")
    out["sans_objet"] = [c for c in CLES if c in sans]
    out["a_creuser"] = []
    for x in creuser:
        if isinstance(x, dict):
            if set(x) - {"texte", "va"} or x.get("va") not in TRI:
                raise Refus(f"`a_creuser` : une ligne est un texte, ou {{texte, va}} ; va : {' · '.join(TRI)}")
            out["a_creuser"].append({"texte": _texte(x.get("texte"), "a_creuser.texte"), "va": x["va"]})
        else:
            out["a_creuser"].append(_texte(x, "a_creuser"))
    return out


def creuser_texte(x) -> str:
    """Le texte d'une ligne de « À creuser plus tard », qu'elle soit triée ou non."""
    return x["texte"] if isinstance(x, dict) else str(x)


def creuser_va(x) -> str:
    """Son tri pour le cahier des charges ("" : pas encore triée)."""
    return x.get("va", "") if isinstance(x, dict) else ""


def poser(racine: Path, nom_court: str, brut, aujourd: date) -> dict:
    cap = boussole.lire_cap(racine)
    c = valider(nom_court, brut, (cap or {}).get("projets") if cap else None) | {"maj": aujourd.isoformat()}
    p = racine / DOSSIER / f"{nom_court}.yml"
    p.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(p, yaml.safe_dump(c, allow_unicode=True, sort_keys=False, width=110))
    return c | {"id": nom_court}


def citation(ids: list[str]) -> str:
    return f"- {CITE} : " + " · ".join(f"« {i} »" for i in ids) + (" (gardé par son assistant ; toute décision ajoutée ici entre d'abord dans ce canevas, dans la case qu'elle "
            "touche ou dans « À creuser plus tard » — skill `canevas` de l'assistant —, puis ici : les deux restent alignés)")


def cahiers(racine: Path, ident: str) -> list[Path]:
    """Les cahiers des charges nés de ce canevas (07/12/2026, l'utilisateur fondateur : « lorsque l'on modifie une canvas
    qui est liée à un cahier des charges, il faut que les deux soient parfaitement alignés ») : ceux du dossier des
    projets, raccordés à cet assistant, qui le citent. Lu, jamais gardé : rien à tenir à jour, rien écrit ici."""
    out = []
    for f in sorted(Path(os.path.expanduser(instance.DOSSIER_PROJETS)).glob("*/CDC.md")):
        try:
            lien = (f.parent / ".claude/neoclast-assistant").read_text(encoding="utf-8").strip()
            if Path(lien).expanduser().resolve() != racine.resolve() or f.stat().st_size > 512_000:
                continue
            if any(x.startswith(f"- {CITE}") and f"« {ident} »" in x for x in f.read_text(encoding="utf-8").splitlines()):
                out.append(f)
        except OSError:
            continue
    return out


def _lisible(f: Path) -> str:
    return "~/" + str(f.relative_to(Path.home())) if f.is_relative_to(Path.home()) else str(f)


def aligner(racine: Path, ident: str) -> str:
    """La ligne qui rappelle le second geste, là où le premier vient d'être fait ("" sans cahier des charges lié)."""
    return "".join(f"\n↔ ce canevas a un cahier des charges : {_lisible(f)} — porte-lui la même décision dans ce tour (les deux "
                   "restent alignés), puis dis-lui que les deux sont à jour" for f in cahiers(racine, ident))


def autre_produit(racine: Path, c: dict) -> str:
    """La ligne 💎 quand ce canevas parle d'un produit numérique à construire (séance d'essai du 07/12 : l'autre produit
    nommé seulement quand l'utilisateur l'a réclamé, malgré la consigne du skill) ; une fois par canevas, "" sinon."""
    try:
        import modules
        cap = boussole.lire_cap(racine) or {}
        nom_projet = next((p.get("nom") for p in cap.get("projets") or [] if p.get("id") == c.get("projet")), "")
        textes = [c.get("projet", "").replace("-", " "), nom_projet, c.get("nom", "")]
        textes += [x["texte"] for cle in ("apporte", "fais") for x in c["cases"].get(cle) or []]
        trouves = modules.pour_canevas(racine, c["id"], textes)
    except Exception:                                       # jamais une pose refusée pour une proposition
        return ""
    return "".join(f"\n💎 ce canevas parle d'un produit numérique : {x['nom']} — {x['perimetre']}\n   → dis-le à "
                   "l'utilisateur maintenant, une fois, avec le rituel du skill `modules` § 5 (le périmètre, puis « As-tu "
                   f"déjà {x['nom']} ? ») ; ne me le repropose plus : `modules taire {x['produit']}`" for x in trouves)


def trous(c: dict) -> list[str]:
    return [cle for cle in CLES if not c["cases"].get(cle) and cle not in c.get("sans_objet", [])]


def manques(c: dict) -> list[str]:
    """Les cases remplies qui ne disent pas ce qu'elles doivent dire, nommées en clair (une case vide est un trou, pas ici)."""
    out = []
    cout = " ".join(x["texte"] + " " + x.get("detail", "") for x in c["cases"].get("coute") or [])
    if cout.strip():
        if not TEMPS.search(cout):
            out.append("« Ce que ça me coûte » ne dit pas le temps que tu y mets")
        if not ARGENT.search(cout):
            out.append("« Ce que ça me coûte » ne dit pas l'argent (un budget, ou « rien »)")
    return out


def longues(c: dict) -> int:
    """Les puces de plus de PUCE_MAX caractères : à raccourcir, ses mots allant au détail (jamais coupées ici)."""
    return sum(len(x["texte"]) > PUCE_MAX for lignes in c["cases"].values() for x in lignes)


def icone(c: dict) -> str:
    return DIMENSIONS[c["dimension"]][0] + " " if c.get("dimension") in DIMENSIONS else ""


def signaux(c: dict) -> str:
    """Ce que la page attend encore de ce canevas : des puces courtes, sa dimension."""
    o = []
    if (n := longues(c)):
        o.append(f"✂️ {n} puce(s) de plus de {PUCE_MAX} caractères : propose une puce courte, ses mots vont dans le "
                 "détail (skill canevas § 2), sur son oui")
    if not c.get("dimension"):
        o.append("❔ sa dimension n'est pas dite : produit (◆) ou stratégie (🧠) ? Une question fermée, puis `dimension:`")
    return "".join("\n→ " + x for x in o)


def etat(c: dict) -> str:
    """« aucun trou » seulement quand rien ne manque, ni case vide ni case vide de sens."""
    t, m = trous(c), manques(c)
    if not t and not m:
        return "aucun trou"
    return " · ".join(([f"{len(t)} trou(s) : {', '.join(t)}"] if t else []) + ([f"à compléter : {' ; '.join(m)}"] if m else []))


def poses(racine: Path) -> list[dict]:
    """Les canevas de l'instance, dans l'ordre des projets de la boussole ; un fichier illisible est ignoré, et dit."""
    cap = boussole.lire_cap(racine) or {}
    rang = {p.get("id"): i for i, p in enumerate(cap.get("projets") or [])}
    out = []
    for f in sorted((racine / DOSSIER).glob("*.yml")) if (racine / DOSSIER).is_dir() else []:
        try:
            out.append(valider(f.stem, {k: v for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).items()
                                        if k not in ("type", "maj")}, None) | {"id": f.stem})
        except (Refus, yaml.YAMLError, AttributeError) as e:
            print(f"⚠️ {DOSSIER}/{f.name} ignoré : {e}", file=sys.stderr)
    return sorted(out, key=lambda c: (rang.get(c["projet"], len(rang)), c["id"]))


def exemple(racine: Path, aujourd: date) -> dict:
    """« Maîtriser mon assistant », lignes validées par l'utilisateur testeur (04/12) ; le compte des notions se lit."""
    try:
        m = banque.maitrise(banque.dossier(racine, BASES), banque.loi(racine), aujourd)
        compte = f"{sum(x['etat'] == 'acquise' for x in m)} sur {len(m)} aujourd'hui"
        total = len(m)
    except Exception:                                       # pas (encore) de formation : l'exemple se montre quand même
        compte, total = "le compte se lira quand ta formation sera créée", 6
    try:
        outil = {"claude": "Claude Code", "codex": "Codex"}.get(str(instance.lire(racine / "config/instance.yml").get("outil")), "Claude Code ou Codex")
    except Exception:
        outil = "Claude Code ou Codex"
    L = lambda t, d="", o="mots": {"texte": t, "origine": o} | ({"detail": d} if d else {})   # noqa: E731
    return {"id": "exemple", "projet": "", "nom": "Maîtriser mon assistant", "sans_objet": [], "a_creuser": [], "cases": {
        "apporte": [L("Un assistant que je maîtrise et qui travaille à ma façon", f"objectif : les {total} notions de base acquises · {compte}")],
        "pour_qui": [L("Moi d'abord"), L("Plus tard, ceux à qui je montrerai comment je travaille", o="proposition")],
        "par_ou": [L("Au fil de l'usage : une notion expliquée au moment où je la rencontre")],
        "lien": [L("Mon rythme : celui que je choisirai après mes premières questions")],
        "fais": [L("Lancer ma routine du matin"), L("Créer mon premier skill, puis les suivants")],
        "appui": [L("Les bases de mon assistant"), L("Mes fichiers : mon cap, mes fiches, mon point de reprise")],
        "avec_qui": [L(f"L'outil où je lui parle ({outil})")],
        "coute": [L("Dix minutes par jour la première semaine"), L("Mon abonnement à l'outil")],
        "rapporte": [L("Du temps gagné chaque matin : je ne réexplique plus mes projets")]}}


def ecran(c: dict, cases: list[str] | None = None) -> str:
    """Le canevas au terminal : un trait entre deux cases, une idée par ligne, d'où vient chaque ligne à droite."""
    trait, out = "─" * LARGEUR, []
    for cle, fr, en, _, _ in CASES:
        if cases and cle not in cases:
            continue
        out += [trait, f"{fr.upper()} · {en}"]
        for x in c["cases"].get(cle) or []:
            marque = ORIGINES[x["origine"]] if c.get("id") != "exemple" or x["origine"] != "mots" else ""   # l'exemple n'est pas « ses mots »
            bloc = textwrap.wrap(x["texte"], LARGEUR - len(marque) - 5) or [""]
            out.append(f"  {bloc[0]:<{LARGEUR - len(marque) - 4}}  {marque}".rstrip())
            out += [f"  {b}" for b in bloc[1:]]
            out += [f"    {b}" for b in textwrap.wrap(x.get("detail", ""), LARGEUR - 6)]
        if not c["cases"].get(cle):
            out.append("  — sans objet ici" if cle in c.get("sans_objet", []) else "  ░ trou : à trouver")
    if c.get("a_creuser") and not cases:
        out += [trait, "À CREUSER PLUS TARD"] + [f"  · {creuser_texte(x)}" + (f"  → {TRI[creuser_va(x)]}" if creuser_va(x) else "")
                                                 for x in c["a_creuser"]]
    return "\n".join(out + [trait])


def lien_publie(racine: Path) -> str:
    f = racine / PAGE_PUBLIEE
    try:
        return str((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("url") or "") if f.is_file() else ""
    except yaml.YAMLError:
        return ""


def garder_lien(racine: Path, url: str, aujourd: date) -> None:
    if not re.fullmatch(r"https://[^\s<>\"']{8,300}", url or ""):
        raise Refus("lien : une adresse https://… (celle que l'outil de pages a rendue)")
    (racine / PAGE_PUBLIEE).parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(racine / PAGE_PUBLIEE, yaml.safe_dump({"url": url, "depuis": aujourd.isoformat()}, allow_unicode=True))


def donnees(racine: Path, aujourd: date, lien: bool = False) -> dict:
    cap = boussole.lire_cap(racine) or {}
    noms = {p.get("id"): p.get("nom") or p.get("id") for p in cap.get("projets") or []}
    tous = [exemple(racine, aujourd) | {"exemple": True, "projet_nom": "Maîtriser mon assistant (exemple)"}]
    tous += [c | {"exemple": False, "projet_nom": noms.get(c["projet"], c["projet"])} for c in poses(racine)]
    import objectif_page                                     # C-031 : l'OKR rattaché, montré à part, avec le lien de sa page
    for c in tous:
        c["okr"] = [] if c["exemple"] else objectif_page.du_canevas(racine, c["id"], lien)
        c["trous"] = trous(c)
        c["icone"], c["dimension_nom"] = DIMENSIONS.get(c.get("dimension"), ("", ""))
        c["a_creuser"] = [creuser_texte(x) + (f" ({TRI[creuser_va(x)]})" if creuser_va(x) else "") for x in c["a_creuser"]]
    faits = {c["projet"] for c in tous}
    return {"cases": [{"id": k, "fr": fr, "en": en, "zone": z, "aide": a} for k, fr, en, z, a in CASES], "canevas": tous,
            "dimensions": [{"icone": i, "nom": n} for i, n in DIMENSIONS.values()], "puce_max": PUCE_MAX,
            "attente": [n for i, n in noms.items() if i not in faits],
            "priorite": next(iter(noms.values()), ""), "lien": lien,
            "jour": f"{aujourd.day} {MOIS[aujourd.month - 1]} {aujourd.year}"}


def page(racine: Path, aujourd: date, lien: bool = False) -> Path:
    """La version locale porte sa CSP par empreinte ; la version en lien la laisse à l'hôte des pages (séance 6 : l'assistant
    l'a retirée avant de publier), sans aucune ressource extérieure non plus."""
    gabarit = (RESSOURCES / "canevas/page.html").read_text(encoding="utf-8")
    politique = (f"default-src 'none'; script-src {fpage._empreinte_script(gabarit)}; style-src 'unsafe-inline'; "
                 "base-uri 'none'; form-action 'none'")
    meta = "" if lien else f'<meta http-equiv="Content-Security-Policy" content="{politique}">\n'
    p = racine / (VUE_LIEN if lien else VUE)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not lien:                                             # le lien relatif `okr-<slug>.html` mène à une page qui existe
        import objectif_page
        for c in poses(racine):
            for o in objectif_page.du_canevas(racine, c["id"]):
                objectif_page.page(racine, o["slug"], aujourd)
    tracking.atomic_write(p, gabarit.replace("__CSP__", meta).replace("__DONNEES__", fpage._json_inerte(donnees(racine, aujourd, lien))))
    return p


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "poser", "montrer", "page", "lien", "scan"], default="liste")
    p.add_argument("ident", nargs="?")
    p.add_argument("--dit", type=Path, help="le fichier YAML du canevas entier")
    p.add_argument("--cases", help="montrer : seulement ces cases (clés séparées par des virgules)")
    p.add_argument("--ouvrir", action="store_true", help="page : l'ouvrir dans le navigateur")
    p.add_argument("--lien", action="store_true", help="page : la version à publier en lien privé (artefact)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "poser":
            if not a.dit or not a.dit.is_file() or a.dit.stat().st_size > 64_000:
                raise Refus("--dit <fichier> : un YAML de 64 Ko au plus")
            c = poser(racine, a.ident or "", yaml.safe_load(a.dit.read_text(encoding="utf-8")), aujourd)
            print(f"✅ canevas « {c['nom']} » posé ({DOSSIER}/{c['id']}.yml) · " + etat(c)
                  + "\n→ sa page : " + (f"`{instance.cli()} canevas page --lien`, puis republie-la à son lien : {lien_publie(racine)}"
                                        if lien_publie(racine) else f"`{instance.cli()} canevas page --lien` (en lien), sinon "
                                        f"`{instance.cli()} canevas page --ouvrir`")
                  + signaux(c) + aligner(racine, c["id"]) + autre_produit(racine, c)
                  + f"\n→ se suffit-il ? `{instance.cli()} canevas scan {c['id']}` (deux propositions de valeur : deux canevas)")
        elif a.action == "montrer":
            c = exemple(racine, aujourd) if a.ident == "exemple" else next((x for x in poses(racine) if x["id"] == a.ident), None)
            if c is None:
                raise Refus(f"canevas inconnu : « {a.ident} » (posés : {', '.join(x['id'] for x in poses(racine)) or 'aucun'} ; ou `exemple`)")
            choix = [x.strip() for x in (a.cases or "").split(",") if x.strip()]
            if set(choix) - set(CLES):
                raise Refus(f"--cases : {', '.join(CLES)}")
            print(ecran(c, choix or None))
            if c.get("id") != "exemple" and not choix and (s := signaux(c)):
                print("\n".join(textwrap.fill(x, LARGEUR, subsequent_indent="  ") for x in s.lstrip("\n").split("\n")))
            if c.get("id") != "exemple" and not choix:
                import objectif_page
                for o in objectif_page.du_canevas(racine, c["id"]):
                    print(f"TON OKR · rattaché à « {o['case']} » : {o['objectif']}"
                          + "".join(f"\n  · {r['mesure']} — départ {r['depart']:g} → relevé "
                                    + (f"{r['releve']:g}" if r["releve"] is not None else "—") + f" → visé {r['sens']} {r['valeur']:g}"
                                    for r in o["resultats"])
                          + f"\n  → sa page : `{instance.cli()} objectif page {o['slug']}`")
        elif a.action == "scan":
            import canevas_scan
            print(canevas_scan.ecran(canevas_scan.scan(racine, a.ident or "")))
        elif a.action == "lien":
            garder_lien(racine, a.ident or "", aujourd)
            print(f"✅ lien gardé ({PAGE_PUBLIEE}) : chaque mise à jour se republie à cette même adresse\n→ {a.ident}")
        elif a.action == "page" and a.lien:
            f, deja = page(racine, aujourd, lien=True), lien_publie(racine)
            print(f"✅ page à publier en lien : {VUE_LIEN}\n→ "
                  + (f"republie-la à son lien, qui ne change pas : {deja}" if deja else
                     f"publie-la avec ton outil de pages (artefact), donne le lien, puis `{instance.cli()} canevas lien <adresse>` ; "
                     f"sans outil de pages : `{instance.cli()} canevas page --ouvrir`, le fichier local"))
        elif a.action == "page":
            f = page(racine, aujourd)
            print(f"✅ page écrite : {VUE} (un fichier de ton ordinateur, rien n'est envoyé)\n→ {f.as_uri()}")
            if a.ouvrir:
                fpage.montrer(f.as_uri())
                print("→ elle s'ouvre dans ton navigateur ; sinon, copie l'adresse ci-dessus dans sa barre d'adresse")
        else:
            print("\n".join(f"- {icone(c)}{c['id']} · « {c['nom']} » · projet {c['projet']} · "
                            + (f"{len(trous(c))} trou(s)" if trous(c) else "à compléter" if manques(c) else "complet")
                            + (f" · ✂️ {longues(c)} puce(s) longue(s)" if longues(c) else "")
                            + "".join(f" · cahier des charges : {_lisible(f)}" for f in cahiers(racine, c["id"])) for c in poses(racine))
                  or "Aucun canevas posé.")
    except (Refus, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
