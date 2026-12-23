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
    solo canevas poser <nom-court> --dit <f> --ajout intro,relie   seulement ces clés (chacune : sa valeur entière, telle
                                                                    qu'elle doit être), à leur place ; le reste intact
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
sert : le skill `canevas`, puis le skill `cdc-requirements`.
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
import canevas_greffe as greffe  # noqa: E402
import canevas_liens as liens  # noqa: E402
import canevas_lignes as lignes_c  # noqa: E402
import canevas_maison as maison  # noqa: E402
import canevas_boite as boite_c  # noqa: E402
import canevas_skills as skills_c  # noqa: E402
import formation_banque as banque  # noqa: E402
import formation_page as fpage  # noqa: E402
import canevas_couche as couche  # noqa: E402  (C-074 A)
import instance  # noqa: E402
import tracking  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESSOURCES = ROOT / "templates"
DOSSIER = maison.MAISON                               # hors de la boussole (C-056) ; l'ancien dossier lu encore
VUE = "_vues/canevas.html"
VUE_LIEN = "_vues/canevas-lien.html"
VUE_PARTAGE = "_vues/canevas-partage.html"   # lot C : sans la couche privée
PAGE_PUBLIEE = Path("00-boussole/canevas-page.yml")   # {url, depuis} : le lien privé de sa page (hors du dossier des canevas)
BASES = "les-bases-de-ton-assistant"
ORIGINES = {"mots": "✅ tes mots", "proposition": "ⓟ proposition", "accepte": "✅ accepté", "a_preciser": "✅ tes mots · à préciser"}
LIGNES_MAX, TEXTE_MAX, LARGEUR = 12, 300, 61
# C-041 point 2, C-056 : un canevas peut servir autre chose qu'un projet de la boussole — une capacité de l'assistant
# lui-même, ou un savoir de l'utilisateur (un métier, des engagements) ; `projet` le nomme alors, hors boussole.
HORS_BOUSSOLE = ("assistant", "savoir")
# C-032, la page des canevas (09/12, confirmé par l'utilisateur fondateur) : « des petits bullet points […] percutants avec
# en dessous un petit peu de détails, mais en moins gras et plus discret ». Une puce plus longue n'est jamais refusée
# (un canevas refusé disparaîtrait de la page) : elle se signale, et la puce courte se propose, ses mots allant au détail.
PUCE_MAX = 80
# « le produit, ça peut être l'icône sous forme de diamant […] la stratégie […] peut-être un cerveau » : une icône par
# dimension, jamais déduite (dite par l'utilisateur, ou absente). Le losange plein : le diamant en émoji est le repère de NeoClast.
DIMENSIONS = {"reference": ("📌", "référence"), "produit": ("◆", "produit"), "strategie": ("🧠", "stratégie")}   # C-057 d12
CITE = "Canevas d'origine"   # la ligne par laquelle un cahier des charges cite le canevas dont il est né (`passage`)
# Le tri de « À creuser plus tard » porté par chaque ligne (08/12/2026 : un tri recompté se fausse dès qu'on fusionne)
TRI = {"hors_version": "hors de cette version", "hypothese": "hypothèse à vérifier", "decision": "décision à prendre",
       "regle": "devenue une règle du métier", "priorite": "devenue une priorité"}
# Ce qu'une case doit dire, au-delà d'avoir une ligne (même date : le coût rempli d'une ligne sans temps ni argent)
TEMPS = re.compile(r"\b(heures?|\d+ ?h\b|jours?|semaines?|mois|minutes?|soirs?|matins?|week-ends?|temps)\b", re.I)
ARGENT = re.compile(r"(€|\beuros?\b|\bbudget|\bgratuit|\babonnement|\bpayant|\bargent\b|\bd[ée]pens|\bprix\b|\bco[uû]ts? de|\bhonoraires?\b)", re.I)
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
        raise Refus(f"`{quoi}` : un texte d'une ligne, {TEXTE_MAX} caractères au plus" + (" (il manque)" if not s else "")
                    + (f" ({len(s)} caractères, {len(s) - TEXTE_MAX} de trop)" if len(s) > TEXTE_MAX else ""))   # C-084 F
    return s


def valider(nom_court: str, brut, projets: list[dict] | None, segs: dict | None = None) -> dict:
    """Le canevas tel qu'il sera écrit ; lève Refus sans rien écrire."""
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", nom_court or "") or nom_court == "exemple":
        raise Refus("le nom court : minuscules, chiffres, tirets (« exemple » est réservé)")
    if not isinstance(brut, dict):
        raise Refus("--dit : un YAML {projet, nom, cases}")
    brut = {k: v for k, v in brut.items() if k not in ("type", "maj", "id")}   # C-063 B : son propre fichier se repose
    inconnues = sorted(set(brut) - {"projet", "nom", "dimension", "skill", "cases", "sans_objet", "a_creuser", "hors_boussole", "branche",
                                    "intro", "commanditaire", "relie", "greffes", "nature", "reference"})
    cases = brut.get("cases") or {}
    if inconnues or not isinstance(cases, dict) or set(cases) - set(CLES):
        raise Refus(f"clés inconnues : {inconnues or sorted(set(cases) - set(CLES))} ; les cases : {', '.join(CLES)}")
    projet = _texte(brut.get("projet"), "projet")
    hors = brut.get("hors_boussole")
    if hors is not None and hors not in HORS_BOUSSOLE:
        raise Refus(f"`hors_boussole` : {' · '.join(HORS_BOUSSOLE)} (ou rien : un projet du focus)")
    if hors is None and projets is not None and projet not in {p.get("id") for p in projets}:
        raise Refus(f"« {projet} » n'est pas un projet du focus ({', '.join(p.get('id', '') for p in projets) or 'aucun'}) — "
                    "demande où ranger ce canevas, jamais le seul projet accepté par défaut : A un projet du focus · "
                    "B hors focus, une capacité de l'assistant (`hors_boussole: assistant`) ou un savoir à lui "
                    "(`hors_boussole: savoir`) · C un nouveau projet, proposé au focus (`boussole --issues`)")
    out = {"type": "canevas", "projet": projet, "nom": _texte(brut.get("nom"), "nom")} | ({"hors_boussole": hors} if hors else {})
    out |= liens.valider(brut, Refus)                       # lot B : intro, commanditaire, relie
    if (g := greffe.valider_trace(brut, Refus)):            # lot G : la trace des greffes
        out["greffes"] = g
    if brut.get("branche") is not None:                     # C-049 : la branche d'un canevas hors boussole (sinon : son projet)
        if not hors or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(brut["branche"])):
            raise Refus("`branche` : seulement hors focus (un projet du focus donne la sienne), minuscules et tirets")
        out["branche"] = brut["branche"]
    if brut.get("dimension") is not None:
        if brut["dimension"] not in DIMENSIONS:
            raise Refus(f"`dimension` : {' · '.join(DIMENSIONS)} (ou rien, tant qu'il ne l'a pas dite)")
        out["dimension"] = brut["dimension"]
    if brut.get("reference") is not None:                   # C-080 A : 📌 la référence, sans perdre sa dimension
        if brut["reference"] not in (True, "oui") or brut.get("dimension") == "reference":
            raise Refus("`reference: oui` : la référence de son projet, à côté de sa dimension (produit, stratégie)")
        out["reference"] = True
    if brut.get("skill"):
        out["skill"] = _texte(brut["skill"], "skill")
    if brut.get("nature") is not None:                      # lot 6 (C-069) : un moyen sert plusieurs projets
        if brut["nature"] not in skills_c.NATURES or brut.get("skill"):
            raise Refus(f"`nature` : {' · '.join(skills_c.NATURES)} (un skill porte `skill:`, pas `nature:`)")
        out["nature"] = brut["nature"]
    out["cases"] = {}
    for cle in CLES:
        lignes = cases.get(cle) or []
        if not isinstance(lignes, list) or len(lignes) > LIGNES_MAX:
            raise Refus(f"case `{cle}` : une liste de {LIGNES_MAX} lignes au plus")
        propres = []
        for x in lignes:
            x = x if isinstance(x, dict) else {"texte": x}
            if set(x) - lignes_c.CHAMPS or x.get("origine", "mots") not in ORIGINES:
                raise Refus(f"case `{cle}` : une ligne est un texte, ou {{texte, detail, origine, id, ressource, segment, type, "
                            f"proposition, partenaire}} ; origine : {' · '.join(ORIGINES)}")
            ligne = {"texte": _texte(x.get("texte"), f"{cle}.texte"), "origine": x.get("origine", "mots")}
            if x.get("detail"):
                ligne["detail"] = _texte(x["detail"], f"{cle}.detail")
            propres.append(ligne | lignes_c.valider_ligne(cle, x, Refus, segs))
        out["cases"][cle] = propres
    lignes_c.valider_canevas(out["cases"], Refus)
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
    c = valider(nom_court, brut, (cap or {}).get("projets") if cap else None, lignes_c.segments(racine)) | {"maj": aujourd.isoformat()}
    if lignes_c.est_reference(c):                          # C-057 d12 : un seul canevas de référence par projet
        autre = next((x["id"] for x in poses(racine) if x["id"] != nom_court and x.get("projet") == c["projet"]
                      and lignes_c.est_reference(x)), None)
        if autre:
            raise Refus(f"« {c['projet']} » a déjà son canevas de référence (« {autre} ») : un seul par projet. "
                        "Change d'abord la dimension de l'autre, sur son oui.")
    try:
        doubles = maison.demenager(racine)                  # le premier geste qui écrit déménage tout (C-056)
        p = maison.chemin(racine, nom_court)
    except maison.HorsInstance as e:
        raise Refus(str(e)) from None
    if p.exists() and _sans_maj(yaml.safe_load(p.read_text(encoding="utf-8"))) == _sans_maj(c):
        return c | {"id": nom_court, "_doubles": doubles, "_inchange": True}   # C-084 D : rien ne bouge, rien ne s'écrit
    if p.exists():                                         # 23/12 : un vieux fichier de travail décrochait le skill déjà greffé
        execs = lambda x: {str(li.get("execute")) for v in (x.get("cases") or {}).values() for li in v or [] if isinstance(li, dict)}   # noqa: E731
        avant, apres = execs(yaml.safe_load(p.read_text(encoding="utf-8")) or {}), execs(c)
        if "skill:a-creer" in apres and (perdus := sorted(e[6:] for e in avant - apres if e.startswith("skill:") and e != "skill:a-creer")):
            raise Refus(f"ce fichier est plus ancien que le canevas : il décrocherait le skill « {', '.join(perdus)} », déjà greffé. "
                        f"Repars de {p.relative_to(racine)}, qui est à jour")
    p.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(p, yaml.safe_dump(c, allow_unicode=True, sort_keys=False, width=110))
    return c | {"id": nom_court, "_doubles": doubles}


def _sans_maj(c) -> dict:
    return {k: v for k, v in c.items() if k != "maj"} if isinstance(c, dict) else {}


AJOUTS = ("intro", "commanditaire", "relie", "nature", "hors_boussole", "skill", "reference")   # C-078 C : les clés de rangement aussi


def ajouter(racine: Path, nom_court: str, brut, cles: str, aujourd: date) -> dict:
    """C-072 D3 : `poser --ajout intro,relie` n'écrit que ces clés, sur un canevas qui existe ; le reste du fichier ne
    bouge pas d'un octet (sauf `maj`), et la relecture le prouve avant l'écriture."""
    voulues = [k.strip() for k in (cles or "").split(",") if k.strip()]
    if not voulues or any(k not in AJOUTS for k in voulues):
        raise Refus(f"--ajout : une ou plusieurs de {', '.join(AJOUTS)}, séparées par des virgules")
    if not isinstance(brut, dict) or any(k not in brut for k in voulues):
        raise Refus(f"--dit : le YAML porte les clés de --ajout ({', '.join(voulues)})")
    try:
        p = maison.chemin(racine, nom_court)
    except maison.HorsInstance as e:
        raise Refus(str(e)) from None
    if not p.is_file():
        raise Refus(f"« {nom_court} » n'existe pas : --ajout complète un canevas posé ; pose-le d'abord en entier")
    texte = p.read_text(encoding="utf-8")
    ancien = yaml.safe_load(texte) or {}
    cap = boussole.lire_cap(racine)
    c = valider(nom_court, {k: v for k, v in ancien.items() if k != "maj"} | {k: brut[k] for k in voulues},
                (cap or {}).get("projets") if cap else None, lignes_c.segments(racine))
    def bloc(k: str) -> str:
        return yaml.safe_dump({k: c[k]}, allow_unicode=True, sort_keys=False, width=110) if k in c else ""
    garde, saute, poses_ = [], False, set()
    for ligne in texte.splitlines(keepends=True):
        if ligne[:1] not in (" ", "-", "\n", "#", "") or ligne.startswith("---"):
            k = ligne.split(":", 1)[0]
            saute = k in voulues
            if saute and k not in poses_:                    # C-076 : la clé reprend sa place, l'ordre du fichier tient
                garde.append(bloc(k))
                poses_.add(k)
            if ligne.startswith("maj:"):
                ligne = f"maj: '{aujourd.isoformat()}'\n"
        if not saute:
            garde.append(ligne)
    neuf = "".join(garde).rstrip("\n") + "\n" + "".join(bloc(k) for k in voulues if k not in poses_)
    relu = yaml.safe_load(neuf)
    reste = [k for k in ancien.keys() | relu.keys() if k not in voulues and k != "maj" and ancien.get(k) != relu.get(k)]
    if reste or any(relu.get(k) != c.get(k) for k in voulues):
        raise Refus(f"--ajout : la relecture diffère hors de {', '.join(voulues)} ({', '.join(reste)}) : rien n'est écrit")
    tracking.atomic_write(p, neuf)
    return relu | {"id": nom_court}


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


DEUX_POINTS = re.compile(r"(?m)^(\s*(?:- )?[a-z_]+: )([^\"'\[{|>&*!#\s][^\n]*?: [^\n]*?)\s*$")


def _lire_dit(f: Path):
    """Le YAML de `--dit` ; une erreur de « : » dans un texte dit comment la corriger (C-063 B)."""
    brut = f.read_text(encoding="utf-8")
    try:
        return yaml.safe_load(brut)
    except yaml.YAMLError as e:
        try:                                                # C-084 F : un texte à « : » non cité, la CLI le cite elle-même
            return yaml.safe_load(DEUX_POINTS.sub(lambda m: m[1] + '"' + m[2].replace("\\", "\\\\").replace('"', '\\"') + '"', brut))
        except yaml.YAMLError:
            pass
        m = getattr(e, "problem_mark", None)
        ou = f" (ligne {m.line + 1})" if m else ""
        aide = (" — un texte qui contient « : » se met entre guillemets : detail: \"Le club : le mardi\""
                if "mapping values" in str(e) or "got ':'" in str(e) or "simple key" in str(e) else "")
        raise Refus(f"--dit illisible{ou}{aide}")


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
    return ("📌 " if c.get("reference") is True else "") + (DIMENSIONS[c["dimension"]][0] + " " if c.get("dimension") in DIMENSIONS else "")


def signaux(c: dict, racine: Path | None = None) -> str:
    """Ce que la page attend encore de ce canevas : des puces courtes, sa dimension, ses exécutants (lot H)."""
    o = []
    if racine is not None and any(x.get("execute") for v in c["cases"].values() for x in v):
        import objectif
        o += lignes_c.introuvables(racine, ROOT, c, objectif.objectifs(racine))
    if (n := longues(c)):
        o.append(f"✂️ {n} puce(s) de plus de {PUCE_MAX} caractères : propose une puce courte, ses mots vont dans le "
                 "détail (skill canevas § 2), sur son oui")
    if not c.get("intro") and not c.get("skill"):            # C-052 : la question 1 avant toute case
        o.append("❔ sans introduction : pourquoi ce canevas, et qui le commande ? (`intro`, `commanditaire`)")
    o += lignes_c.signaux(c)
    if not c.get("dimension") and not c.get("skill"):     # C-063 A : un savoir-faire n'a pas de dimension
        o.append("❔ sa dimension n'est pas dite : référence du projet (📌), produit (◆) ou stratégie (🧠) ? Une question fermée, puis `dimension:`")
    return "".join("\n→ " + x for x in o)


def etat(c: dict) -> str:
    """« aucun trou » seulement quand rien ne manque, ni case vide ni case vide de sens."""
    t, m = trous(c), manques(c)
    if not t and not m:
        return "aucun trou"
    return " · ".join(([f"{len(t)} trou(s) : {', '.join(t)}"] if t else []) + ([f"à compléter : {' ; '.join(m)}"] if m else []))


def poses(racine: Path) -> list[dict]:
    """Les canevas de l'instance, dans l'ordre des projets du focus ; un fichier illisible est ignoré, et dit."""
    rang = {p.get("id"): i for i, p in enumerate(boussole.premiers(racine))}   # C-068 A6 : le calcul du matin
    out = []
    for f in maison.fichiers(racine).values():
        try:
            out.append(valider(f.stem, {k: v for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).items()
                                        if k not in ("type", "maj")}, None) | {"id": f.stem})
        except (Refus, yaml.YAMLError, AttributeError) as e:
            print(f"⚠️ {f.relative_to(racine)} ignoré : {e}", file=sys.stderr)
    ordre = {d: i for i, d in enumerate(DIMENSIONS)}          # C-057 d5 : la référence, les offres, les stratégies, puis le reste
    return sorted(out, key=lambda c: (rang.get(c["projet"], len(rang)), 0 if lignes_c.est_reference(c) else
                                      ordre.get(c.get("dimension"), len(ordre)), c["id"]))


def exemple(racine: Path, aujourd: date) -> dict:
    """« Maîtriser mon assistant », lignes validées par l'utilisateur testeur (04/12) ; le compte des notions se lit."""
    try:
        m = banque.maitrise(banque.dossier(racine, BASES), banque.loi(racine), aujourd)
        compte = f" · {sum(x['etat'] == 'acquise' for x in m)} notions comprises sur {len(m)} aujourd'hui"
    except Exception:                                       # pas (encore) de formation : l'exemple se montre quand même
        compte = ""                                         # choix B du 20/12 : pas de chiffre tant qu'il n'y a rien à compter
    try:
        outil = {"claude": "Claude Code", "codex": "Codex"}.get(str(instance.lire(racine / "config/instance.yml").get("outil")), "Claude Code ou Codex")
    except Exception:
        outil = "Claude Code ou Codex"
    # choix A du 20/12 : l'endroit du début en tête, les autres en détail (« VS Code », « le terminal » : mots de développeur)
    lieux, suite = {"Claude Code": ("l'app Claude, sur mon ordinateur", "mon téléphone, VS Code ou le terminal"),
                    "Codex": ("l'app Codex, sur mon ordinateur", "VS Code ou le terminal")}.get(
        outil, ("l'app de mon assistant, sur mon ordinateur", "mon téléphone, VS Code ou le terminal"))
    L = lambda t, d="", o="mots": {"texte": t, "origine": o} | ({"detail": d} if d else {})   # noqa: E731
    return {"id": "exemple", "projet": "", "nom": "Maîtriser mon assistant", "sans_objet": [], "a_creuser": [], "cases": {
        "apporte": [L("Un assistant qui fait avancer mes projets, pas à pas, à ma façon",
                     f"objectif : savoir m'en servir seul, sans mode d'emploi{compte}")],
        "pour_qui": [L("Moi : mes projets pro et perso")],
        "par_ou": [L(f"Là où je lui écris et où je lui parle : {lieux}", f"ensuite, si je veux : {suite}")],
        "lien": [L("Il organise, il analyse, il prépare. Je décide.")],
        "fais": [L("Fixer mes projets et mes priorités dans mon focus"), L("Lancer ma routine du matin, ma première command"),
                 L("Créer mon premier skill, puis les suivants"),
                 L("Décider : valider ou corriger, tout en améliorant mon assistant")],
        "appui": [L("Ma boîte à outils : focus, commands, skills, modules, agents, puis sub-agents et hooks", "clique sur un mot pour sa définition"),
                  L("Ce qu'il sait de moi : mes fiches, rangées au fil de nos échanges"),
                  L("Mes documents pro et perso, que je mets à sa disposition", o="proposition")],            # l'exemple montre un ⓟ
        "avec_qui": [L("Le modèle qui le fait tourner (Claude d'Anthropic, ChatGPT…)"), L("NeoClast, qui fait évoluer la méthode"),
                     L("Les services que je choisis de brancher (ma boîte mail, mon agenda…)")],
        "coute": [L("Une première séance de 45 minutes"), L("Mon abonnement IA")],     # séance 10 : mesuré
        "rapporte": [L("Mes objectifs tenus, rien laissé en suspens"),
                     L("Organisé et efficace, sans y laisser ma tête : je sais toujours où j'en suis, et pourquoi")]}}


def ecran(c: dict, cases: list[str] | None = None) -> str:
    """Le canevas au terminal : un trait entre deux cases, une idée par ligne, d'où vient chaque ligne à droite."""
    trait, out = "─" * LARGEUR, []
    for cle, fr, en, _, _ in CASES:
        if cases and cle not in cases:
            continue
        out += [trait, f"{fr.upper()} · {en}"]
        for x in c["cases"].get(cle) or []:
            marque = ORIGINES[x["origine"]] if c.get("id") != "exemple" or x["origine"] != "mots" else ""   # l'exemple n'est pas « ses mots »
            if x.get("execute"):                            # lot H (C-062) : qui l'exécute prime, sauf une proposition
                marque = ("ⓟ " if x["origine"] == "proposition" else "") + lignes_c.executant(x).split(" · en attente")[0]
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


A_RANGER = "a-ranger"


def _assistant() -> str:
    """La branche de l'assistant porte son nom (C-057 d1) ; « Mon assistant » si l'instance ne le dit pas."""
    try:
        return instance.assistant()
    except Exception:
        return "Mon assistant"


def rangement(cap: dict, c: dict) -> dict:
    """C-049 : la branche d'un canevas (celle de son projet, héritée du parent ; « assistant » pour un outil de
    l'assistant ; la sienne hors boussole ; sinon « à ranger ») et s'il est dans la boussole (un projet classé)."""
    p = next((x for x in cap.get("projets") or [] if x.get("id") == c.get("projet")), None)
    if c.get("hors_boussole"):
        b = c.get("branche") or ("assistant" if c["hors_boussole"] == "assistant" else None)
    else:
        b = boussole.branche_de(cap, c["projet"]) if p else None
    return {"branche": b or A_RANGER, "dans_boussole": bool(p) and not c.get("hors_boussole") and p.get("boussole") != "non"}


def donnees(racine: Path, aujourd: date, lien: bool = False, partage: bool = False) -> dict:
    cap = boussole.lire_cap(racine) or {}
    noms = {p.get("id"): p.get("nom") or p.get("id") for p in cap.get("projets") or []}
    tous = [exemple(racine, aujourd) | {"exemple": True, "projet_nom": "Maîtriser mon assistant (exemple)", "branche": "assistant",
                                         "dans_boussole": False}]
    lui = _assistant()
    tous += [c | {"exemple": False, "projet_nom": noms.get(c["projet"]) or (lui if c.get("hors_boussole") == "assistant"
                                                                           else c["projet"])} | rangement(cap, c) for c in poses(racine)]
    savoirs = liens.enrichir(racine, cap, tous)
    skills = {str(c["skill"]): c["id"] for c in tous if c.get("skill") and not c["exemple"]}   # lot H : le canevas d'un skill
    import objectif_page                                     # C-031 : l'OKR rattaché, montré à part, avec le lien de sa page
    for c in tous:
        if not c["exemple"]:
            lignes_c.pour_la_page(racine, c, partage, skills)   # lot C : ressources dépliées, segments, partenaires
        c["okr"] = [] if c["exemple"] else objectif_page.du_canevas(racine, c["id"], lien)
        c["trous"] = trous(c)
        c["icone"], c["dimension_nom"] = DIMENSIONS.get(c.get("dimension"), ("", ""))
        c["reference"] = lignes_c.est_reference(c)                   # C-080 A : 📌 devant sa propre dimension
        c["icone"] = ("📌 " + c["icone"]).strip() if c.get("dimension") != "reference" and c["reference"] else c["icone"]
        c["a_creuser"] = [creuser_texte(x) + (f" ({TRI[creuser_va(x)]})" if creuser_va(x) else "") for x in c["a_creuser"]]
    titres = {k: (lui if k == "assistant" else t) for k, t in {**boussole.branches(racine), A_RANGER: "À ranger"}.items()}
    mes_skills = skills_c.page(racine, ROOT, tous, titres, noms, partage)      # lot 6 (C-069) : quatre étages, « Ma boîte à outils »
    faits = {c["projet"] for c in tous}
    return {"cases": [{"id": k, "fr": fr, "en": en, "zone": z, "aide": a} for k, fr, en, z, a in CASES], "canevas": tous,
            "dimensions": [{"icone": i, "nom": n} for i, n in DIMENSIONS.values()], "puce_max": PUCE_MAX,
            "attente": [{"nom": n, **rangement(cap, {"projet": i}), "ancetres": liens.ancetres(cap, i)} for i, n in noms.items()
                        if i not in faits and not boussole.arbre.enfants(cap, i)],   # un parent n'attend jamais son tour (C-060)
            "branches": [{"id": k, "titre": t, "projets": sum(1 for p in (cap or {}).get("projets") or []   # C-070 C
                                                                if (boussole.branche_de(cap, p.get("id")) or A_RANGER) == k)}
                         for k, t in titres.items() if k != "assistant"], "savoirs": savoirs,
            "mes_skills": mes_skills, "boite": boite_c.boite(racine, ROOT),   # lot 4 du tri : la rangée entière
            "priorite": next(iter(noms.values()), ""), "lien": lien,
            "jour": f"{aujourd.day} {MOIS[aujourd.month - 1]} {aujourd.year}"}


def cassees(racine: Path) -> list[str]:
    """R9 (C-052, lot E, 17/12/2026) : les citations cassées de ses canevas — un fichier illisible (la page le taisait),
    un canevas relié qui n'existe pas, une ressource de l'instance introuvable, un segment inconnu du registre."""
    tous, o = poses(racine), []
    ids, segs = {c["id"] for c in tous}, lignes_c.segments(racine)
    for f in maison.fichiers(racine).values():
        if f.stem not in ids:
            try:
                valider(f.stem, {k: v for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).items()}, None)
                pourquoi = "illisible"
            except (Refus, yaml.YAMLError, AttributeError) as e:
                pourquoi = f"illisible — {str(e).splitlines()[0][:200]}"
            o.append(f"{f.relative_to(racine)} : {pourquoi}")
    for c in tous:
        o += [f"{c['id']} : relié à « {r['canevas']} », qui n'existe pas" for r in c.get("relie") or [] if r.get("canevas")
              and r["canevas"] not in ids]
        o += [f"{c['id']} : « {r['nom']} » a un canevas (« {x['id']} ») : cite-le par `canevas: {x['id']}`"   # C-072 D2
              for r in c.get("relie") or [] if r.get("nom") for x in tous
              if r["nom"].strip().casefold() in (x["id"].casefold(), str(x.get("nom") or "").strip().casefold())]
        for x in (x for v in c["cases"].values() for x in v):
            if x.get("ressource") and lignes_c.deplier(racine, x["ressource"])["etat"] == "introuvable":
                o.append(f"{c['id']} : « {x['texte']} » cite {x['ressource']}, introuvable")
            for sid in lignes_c.ids_segment(x):
                if sid not in segs:
                    o.append(f"{c['id']} : « {x['texte']} » cite le segment « {sid} », absent du registre")
    return o


def _sous_codex() -> bool:
    """Codex n'a pas d'outil de pages : ne pas lui proposer d'abord la version à publier (22/12, aucun lien donné)."""
    return str(instance.lire().get("outil") or "") == "codex"


def page(racine: Path, aujourd: date, lien: bool = False, partage: bool = False) -> Path:
    """La version locale porte sa CSP par empreinte ; la version en lien la laisse à l'hôte des pages (séance 6 : l'assistant
    l'a retirée avant de publier), sans aucune ressource extérieure non plus."""
    gabarit = (RESSOURCES / "canevas/page.html").read_text(encoding="utf-8")
    politique = (f"default-src 'none'; script-src {fpage._empreinte_script(gabarit)}; style-src 'unsafe-inline'; "
                 "base-uri 'none'; form-action 'none'")
    lien = lien or partage                                   # la page à partager se publie, comme la page en lien
    meta = "" if lien else f'<meta http-equiv="Content-Security-Policy" content="{politique}">\n'
    if (casse := cassees(racine)):                           # R9 : une citation cassée arrête tout, rien n'est écrit
        raise Refus("citation(s) cassée(s), la page n'est pas fabriquée :\n  " + "\n  ".join(casse)
                    + "\n  → répare chaque ligne (sur son oui), puis relance ; `canevas check` les relit")
    p = racine / (VUE_PARTAGE if partage else VUE_LIEN if lien else VUE)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not lien:                                             # le lien relatif `okr-<slug>.html` mène à une page qui existe
        import objectif_page
        for c in poses(racine):
            for o in objectif_page.du_canevas(racine, c["id"]):
                objectif_page.page(racine, o["slug"], aujourd)
    rendu, empreintes = couche.joindre(racine, gabarit.replace("__DONNEES__", fpage._json_inerte(donnees(racine, aujourd, lien, partage))),
                                       partage, Refus)                     # C-074 A : la couche déclarée de l'instance
    if meta and empreintes:
        meta = meta.replace("; style-src", " " + " ".join(empreintes) + "; style-src", 1)
    tracking.atomic_write(p, rendu.replace("__CSP__", meta, 1))
    return p


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "poser", "montrer", "page", "lien", "scan", "segment", "prive", "greffer", "check", "defaut"],
                   default="liste")
    p.add_argument("ident", nargs="?")
    p.add_argument("--dit", type=Path, help="le fichier YAML du canevas entier")
    p.add_argument("--ajout", help=f"poser : seulement ces clés ({', '.join(AJOUTS)}) sur un canevas qui existe ; chacune "
                                   "reçoit sa valeur entière (une liste : la liste entière, telle qu'elle doit être)")
    p.add_argument("--cases", help="montrer : seulement ces cases (clés séparées par des virgules)")
    p.add_argument("--ouvrir", action="store_true", help="page : l'ouvrir dans le navigateur")
    p.add_argument("--oui", action="store_true", help="defaut : le poser (sans lui : le montrer seulement)")
    p.add_argument("--lien", action="store_true", help="page : la version à publier en lien privé (artefact)")
    p.add_argument("--skill", help="greffer : le skill à greffer (lot G)")
    p.add_argument("--entite", help="greffer : la sorte d'entité servie (societe, foyer, personne…)")
    p.add_argument("--porteur", help="greffer : la structure qui porte (une seule greffe par porteur)")
    p.add_argument("--reponses", type=Path, help="greffer : ses réponses, YAML {cle: réponse}")
    p.add_argument("--appliquer", action="store_true", help="greffer : écrire, sur son oui")
    p.add_argument("--partage", action="store_true", help="page : la version à partager, sans la couche privée (lot C)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "poser" and a.ajout is not None:      # C-072 D3
            if not a.dit or not a.dit.is_file() or a.dit.stat().st_size > 64_000:
                raise Refus("--dit <fichier> : un YAML de 64 Ko au plus")
            c = ajouter(racine, a.ident or "", _lire_dit(a.dit), a.ajout, aujourd)
            print(f"✅ « {c.get('nom') or c['id']} » : {a.ajout} posé(s) ; le reste du canevas n'a pas bougé (relu)"
                  + aligner(racine, c["id"]))
        elif a.action == "poser":
            if not a.dit or not a.dit.is_file() or a.dit.stat().st_size > 64_000:
                raise Refus("--dit <fichier> : un YAML de 64 Ko au plus")
            c = poser(racine, a.ident or "", _lire_dit(a.dit), aujourd)
            print(f"✅ canevas « {c['nom']} » " + ("inchangé, rien n'est réécrit" if c.get("_inchange") else "posé")
                  + f" ({DOSSIER}/{c['id']}.yml) · " + etat(c)
                  + "\n→ sa page : " + (f"`{instance.cli()} canevas page --lien`, puis republie-la à son lien : {lien_publie(racine)}"
                                        if lien_publie(racine) else ("" if _sous_codex() else f"`{instance.cli()} canevas page --lien` (en lien), sinon ")
                                        + f"`{instance.cli()} canevas page --ouvrir`")
                  + signaux(c, racine) + aligner(racine, c["id"]) + autre_produit(racine, c)
                  + f"\n→ se suffit-il ? `{instance.cli()} canevas scan {c['id']}` (deux propositions de valeur : deux canevas)"
                  + "".join(f"\n⚠️ {x} : le même nom existe déjà dans {DOSSIER}/ — gardé, jamais écrasé ; dis-le, l'utilisateur choisit"
                            for x in c["_doubles"]))
        elif a.action == "montrer":
            c = exemple(racine, aujourd) if a.ident == "exemple" else next((x for x in poses(racine) if x["id"] == a.ident), None)
            if c is None:
                raise Refus(f"canevas inconnu : « {a.ident} » (posés : {', '.join(x['id'] for x in poses(racine)) or 'aucun'} ; ou `exemple`)")
            choix = [x.strip() for x in (a.cases or "").split(",") if x.strip()]
            if set(choix) - set(CLES):
                raise Refus(f"--cases : {', '.join(CLES)}")
            print(ecran(c, choix or None))
            if c.get("id") != "exemple" and not choix and (s := signaux(c, racine)):
                print("\n".join(textwrap.fill(x, LARGEUR, subsequent_indent="  ") for x in s.lstrip("\n").split("\n")))
            if c.get("id") != "exemple" and not choix:
                import objectif_page
                for o in objectif_page.du_canevas(racine, c["id"]):
                    print(f"TON OKR · rattaché à « {o['case']} » : {o['objectif']}"
                          + "".join(f"\n  · {r['mesure']} — départ {r['depart']:g} → relevé "
                                    + (f"{r['releve']:g}" if r["releve"] is not None else "—") + f" → visé {r['sens']} {r['valeur']:g}"
                                    for r in o["resultats"])
                          + f"\n  → sa page : `{instance.cli()} objectif page {o['slug']}`")
        elif a.action in ("segment", "prive"):           # lot C : un segment défini une fois ; son nom réel hors de git
            if not a.dit or not a.dit.is_file():
                raise Refus("--dit <fichier> : " + ("{segments: {<id>: {nom, prive: oui|non}}}" if a.action == "segment"
                                                   else "{segments: {<id privé>: <nom réel>}, ressources: {<famille/…>: <texte>}}"))
            brut = _lire_dit(a.dit)
            faits = (lignes_c.poser_segments if a.action == "segment" else lignes_c.poser_prive)(racine, brut, Refus)
            print(f"✅ {', '.join(faits)} · " + (str(lignes_c.SEGMENTS) if a.action == "segment"
                                                 else f"{lignes_c.PRIVE} (hors de git : jamais sur une page à partager)"))
        elif a.action == "check":                         # R9 : les citations cassées, sans rien écrire
            casse = cassees(racine)
            print("✅ aucune citation cassée dans les canevas" if not casse else
                  "⛔ citation(s) cassée(s) — la page ne se fabrique pas tant qu'elles restent :\n" + "\n".join(f"  - {x}" for x in casse))
            print("".join(f"ℹ️ skill cité sans canevas : {n} → `{instance.cli()} canevas defaut {n}` (C-078 A)\n"
                          for n in skills_c.cites_sans_canevas(poses(racine)) if n not in skills_c.rattaches(racine)), end="")
            return 1 if casse else 0
        elif a.action == "defaut":                        # C-078 A : le canevas par défaut d'un skill, sur son oui
            try:
                brut = skills_c.defaut(racine, ROOT, a.ident or "")
            except ValueError as e:
                raise Refus(str(e)) from None
            if maison.chemin(racine, brut["skill"]).exists() or brut["skill"] in {c["id"] for c in poses(racine)}:
                raise Refus(f"un canevas « {brut['skill']} » existe déjà : il reste tel quel")
            if not a.oui:
                print(yaml.safe_dump(brut, allow_unicode=True, sort_keys=False, width=110)
                      + f"→ sur son oui : `{instance.cli()} canevas defaut {brut['skill']} --oui` ; il accepte ou retouche ensuite")
                return 0
            c = poser(racine, brut["skill"], brut, aujourd)
            print(f"✅ canevas par défaut de « {c['skill']} » posé ({DOSSIER}/{c['id']}.yml) : sa case centrale est une "
                  "proposition, à accepter ou retoucher ; il apparaît sur « 🧰 Ma boîte à outils »")
        elif a.action == "greffer":                       # lot G : proposer, puis écrire sur son oui
            tous = poses(racine)
            c = next((x for x in tous if x["id"] == a.ident), None)
            if c is None:
                raise Refus(f"canevas inconnu : « {a.ident} »")
            rep = yaml.safe_load(a.reponses.read_text(encoding="utf-8")) if a.reponses else {}
            r = greffe.proposer(c, greffe.lire(racine, ROOT, a.skill or "", Refus), a.skill, a.entite or "", a.porteur,
                                rep if isinstance(rep, dict) else {}, [x for x in tous if x["id"] != c["id"]], Refus)
            if a.appliquer:
                poser(racine, c["id"], {k: v for k, v in r["apres"].items() if k not in ("type", "id", "maj")}, aujourd)
            print(greffe.ecran(c, r, a.appliquer))
        elif a.action == "page" and a.partage:
            page(racine, aujourd, partage=True)
            print(f"✅ page à partager : {VUE_PARTAGE} — sans les noms privés ni les ressources des dossiers privés")
        elif a.action == "scan":
            import canevas_scan
            print(canevas_scan.ecran(canevas_scan.scan(racine, a.ident or "")))
        elif a.action == "lien":
            garder_lien(racine, a.ident or "", aujourd)
            print(f"✅ lien gardé ({PAGE_PUBLIEE}) : chaque mise à jour se republie à cette même adresse\n→ {a.ident}")
        elif a.action == "page" and a.lien:
            f, deja = page(racine, aujourd, lien=True), lien_publie(racine)
            print(x) if (x := lignes_c.garder_hors_git(racine)) else None             # C-069 C
            print(f"✅ page à publier en lien : {VUE_LIEN}\n→ "
                  + (f"republie-la à son lien, qui ne change pas : {deja}" if deja else
                     f"publie-la avec ton outil de pages (artefact), donne le lien, puis `{instance.cli()} canevas lien <adresse>` ; "
                     f"sans outil de pages : `{instance.cli()} canevas page --ouvrir`, le fichier local"))
        elif a.action == "page":
            f = page(racine, aujourd)
            print(x) if (x := lignes_c.garder_hors_git(racine)) else None             # C-069 C
            print(f"✅ page écrite : {VUE} (un fichier de ton ordinateur, rien n'est envoyé)\n→ {fpage.adresse(f.as_uri())}")
            if a.ouvrir:
                print(fpage.montrer(f.as_uri())[1])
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
