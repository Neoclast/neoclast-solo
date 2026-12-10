#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo promoter` — raconter ses projets et soi-même selon la cible, chaque affirmation reliée à sa preuve (21/11/2026).

Une fiche par sujet × public : `60-strategie/discours/pitchs/<sujet>--<public>.md` (sujet = slug d'une venture, ou
`moi`), trois formats dans le corps (`## COURTE` · `## MOYENNE` · `## LONGUE`). Les personas des publics vivent dans le
moteur (`templates/discours/publics/`) ; un fichier de même nom dans `60-strategie/discours/publics/` les remplace.

  carte [--ecrire]                 sujets × publics, l'état de chaque format : ✅ validé · · manquant · ⚠️ à relire
  pour <sujet> <public>            le pitch validé et, pour chaque preuve citée, son passage source ; un format à relire
       [--format f] [--occasion X]   rend son statut et les preuves changées, jamais son texte ; avec une occasion
       [--type t]                    (annonce, ordre du jour), les preuves disponibles qui y répondent, et les questions
                                     qui manquent pour ce type d'occasion
  trous <sujet> <public> [--type]  les questions du persona sans réponse, qui changent le pitch
  formulations                     les formulations datées des réunions (Souffleur) qu'aucun pitch ne cite encore
  amorce                           le pitch court que la réponse d'installation attend encore
  --issues F                       écrire : réponses mot pour mot (rangées, citables), puis seules les propositions
                                     « appliquer », chacune contrôlée avant la moindre écriture (`--aide-issues`)

Preuve : `[p:<id>]` = une ligne de `<dossier>/faits.md` qui porte un Id (colonnes `Id | Périmètre | Période`) ;
`[p:<chemin>#<ancre>]` = un passage (titre `##`/`###` du fichier, en slug). Une affirmation chiffrée sans preuve, une
valeur absente de sa preuve, une période omise, un chiffre d'un autre projet : refusés. L'empreinte de chaque preuve
citée est gardée par format ; seule une preuve citée qui change fait passer le format à relire.
"""
from __future__ import annotations

import argparse
import hashlib
import unicodedata
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import frontmatter  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

DISCOURS = Path("60-strategie/discours")
PITCHS, PUBLICS_INSTANCE, REPONSES = DISCOURS / "pitchs", DISCOURS / "publics", DISCOURS / "reponses.md"
PUBLICS_MOTEUR = ROOT / "templates/discours/publics"
FORMATS = ("courte", "moyenne", "longue")
TITRES = {f: f"## {f.upper()}" for f in FORMATS}
ISSUES = ("appliquer", "refuser", "plus_tard")
TYPES_OCCASION = ("candidature", "rendez-vous", "interview", "presse", "proposition", "nouvelles", "oral")   # 28/11 : les trois derniers
REPORTS = DISCOURS / "reports.yml"                       # les questions remises à plus tard (date, occasion)
CAP = "00-boussole/cap.md"
REF = re.compile(r"\[p:([^\]\s]+)\]")
ICONE = {"valide": "✅", "manquant": "·", "a_relire": "⚠️"}
AIDE_ISSUES = """Fichier YAML : les réponses de l'utilisateur et sa décision sur chaque proposition.

sujet: moi                              # slug d'une venture (20-ventures/<slug>/) ou « moi »
public: recruteur-rh                    # un persona (templates/discours/publics/ ou 60-strategie/discours/publics/)
questions:                              # facultatif : rangées datées dans 60-strategie/discours/reponses.md, citables
  - cle: projet-phare                   # la clé de la question du persona (`trous`)
    question: "…"
    reponse: "…"                        # mot pour mot ; ou `passe: true` (elle reste un trou, en tête de /interview) ;
                                        # ou `plus_tard: 2026-12-04` (+ `occasion: <id de l'action>`) : muette jusqu'à ce
                                        # jour, et rendue seulement si cette occasion attend encore
propositions:
  - format: courte                      # courte · moyenne · longue
    apres: "Texte complet du format, chaque affirmation chiffrée suivie de [p:<id>]."
    issue: appliquer                    # appliquer · refuser · plus_tard (+ date: AAAA-MM-JJ)
    origine: "70-organisations/x/reunions/f.md#…"   # facultatif : la formulation réelle qui l'inspire
occasion: "70-organisations/x/annexes/…/annonce.md"   # OBLIGATOIRE quand le pitch est écrit pour une occasion (chemin ou
                                        # texte) : un détail repris de l'annonce doit être dans la preuve citée
Une réponse de ce fichier est citable dans la même écriture : [p:60-strategie/discours/reponses.md#<date>-<sujet>-<cle>].
"""


class Refus(Exception):
    pass


def empreinte(x) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def _lint_cfg(racine: Path) -> dict:
    p = racine / "config/lint.yml"
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.is_file() else {}


def _chiffres(texte: str, cfg: dict) -> set[tuple[str, float]]:
    import lint
    return {c[:2] for c in lint.chiffres(texte, cfg)}


# ─────────────────────────────── sources ───────────────────────────────

def faits(racine: Path) -> dict[str, dict]:
    """Les lignes de faits.md (au-dessus de « ## À confirmer ») qui portent un Id : seules celles-là sont citables."""
    p = racine / instance.dossier(racine) / "faits.md"
    if not p.is_file():
        return {}
    entete, out = None, {}
    for n, ligne in enumerate(p.read_text(encoding="utf-8").split("## À confirmer")[0].splitlines(), 1):
        if not ligne.startswith("|") or ligne.startswith("|---"):
            continue
        cells = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if cells and cells[0] == "Chiffre":
            entete = [fiches.slugify(c) for c in cells]
            continue
        if not entete:
            continue
        row = dict(zip(entete, cells))
        if row.get("id"):
            out[row["id"]] = {"id": row["id"], "chiffre": row.get("chiffre", ""), "source": row.get("source", ""),
                              "valide_le": row.get("valide-le", ""), "perimetre": row.get("perimetre") or "moi",
                              "periode": row.get("periode", ""), "ligne": n, "chemin": str(p.relative_to(racine))}
    return out


def _sections(texte: str) -> dict[str, tuple[int, str]]:
    """{ancre: (ligne, texte de la section)} — la lecture du socle (`frontmatter.sections`), partagée avec le fonds."""
    return frontmatter.sections(texte)


def _perimetre_passage(chemin: str, section: str) -> str:
    """20-ventures/<slug>/… vaut pour ce projet ; une réponse rangée (« ## AAAA-MM-JJ — <sujet> — <cle> ») pour son
    sujet ; tout le reste (dossier de l'utilisateur, formulations de réunion) pour « moi »."""
    parts = Path(chemin).parts
    if len(parts) > 1 and parts[0] == "20-ventures":
        return parts[1]
    if chemin == str(REPONSES) and (m := re.match(r"^## \d{4}-\d{2}-\d{2} — (\S+) — \S+$", section.splitlines()[0])):
        return m[1]
    return "moi"


def resoudre(racine: Path, ref: str, surcharge: dict[str, str] | None = None) -> dict:
    """Une preuve citée : {ref, nature, perimetre, periode, chiffres_texte, empreinte, chemin, ligne, extrait}."""
    if "#" not in ref:
        f = faits(racine).get(ref)
        if not f:
            raise Refus(f"preuve [p:{ref}] inconnue : aucune ligne de faits.md ne porte cet Id")
        return {"ref": ref, "nature": "fait", "perimetre": f["perimetre"], "periode": f["periode"],
                "valeurs": f["chiffre"], "chemin": f["chemin"], "ligne": f["ligne"],
                "extrait": f"{f['chiffre']} — {f['source']}" + (f" ({f['periode']})" if f["periode"] else ""),
                "empreinte": empreinte([f["chiffre"], f["perimetre"], f["periode"], f["source"]])}
    chemin, ancre = ref.split("#", 1)
    if ".." in Path(chemin).parts or chemin.startswith("/"):
        raise Refus(f"preuve [p:{ref}] : chemin hors de l'instance")
    if os.path.normpath(chemin) == CAP or os.path.normpath(chemin).startswith("00-boussole/"):   # ce qu'il VEUT faire
        # guide un texte, ne prouve rien (28/11) ; chemin normalisé : « ./00-boussole/cap.md » ne la contourne plus (S5)
        raise Refus(f"preuve [p:{ref}] : la boussole garde des intentions (ce que tu veux faire), jamais la preuve "
                    "d'un fait — citer une réalisation (faits.md, une réponse rangée) ou le dire comme une envie")
    texte = (surcharge or {}).get(chemin)
    if texte is None:
        if not (racine / chemin).is_file():
            raise Refus(f"preuve [p:{ref}] : {chemin} introuvable")
        texte = (racine / chemin).read_text(encoding="utf-8")
    sec = _sections(texte).get(ancre)
    if not sec:
        raise Refus(f"preuve [p:{ref}] : aucune section « {ancre} » dans {chemin}")
    return {"ref": ref, "nature": "passage", "perimetre": _perimetre_passage(chemin, sec[1]), "periode": "",
            "valeurs": sec[1], "chemin": chemin, "ligne": sec[0], "extrait": " ".join(sec[1].split())[:240],
            "empreinte": empreinte(sec[1])}


def ventures(racine: Path) -> dict[str, dict]:
    out = {}
    for p in sorted((racine / "20-ventures").glob("*/_fiche.md")):
        try:
            out[p.parent.name] = fiches.lire(p)[0]
        except fiches.Refus:
            continue
    return out


def projets_cap(racine: Path) -> dict[str, dict]:
    """Les projets que l'utilisateur a nommés à la boussole (ou à l'installation) : des sujets à part entière, sans
    fiche à préparer (28/11/2026). Un cap illisible n'en rend aucun : c'est /boussole qui le dit."""
    import boussole
    try:
        cap = boussole.lire_cap(racine)
    except boussole.Refus:
        return {}
    # l'id sert ensuite de nom de fichier (pitchs/<sujet>--<public>.md) : seul un id du format de la boussole passe,
    # même si cap.md a été modifié à la main (sécurisation du 28/11/2026, S3)
    return {p["id"]: p for p in (cap or {}).get("projets") or [] if boussole.ID.fullmatch(str(p.get("id") or ""))}


def sujets(racine: Path) -> list[str]:
    return ["moi"] + sorted(set(ventures(racine)) | set(projets_cap(racine)))


def intentions(racine: Path, sujet: str) -> list[dict]:
    """Ce que l'utilisateur a dit VOULOIR pour ce projet (sa description à la boussole, ses « pourquoi ») : mot pour
    mot. Une intention oriente le texte ; elle ne se dit jamais comme une réalisation."""
    import boussole
    p = projets_cap(racine).get(sujet)
    if not p:
        return []
    out = [{"texte": str(p["description"]).strip(), "source": f"{CAP} (description de « {p.get('nom') or sujet} »)"}] \
        if str(p.get("description") or "").strip() else []
    try:
        cap = boussole.lire_cap(racine) or {}
    except boussole.Refus:
        cap = {}
    out += [{"texte": str(e["pourquoi"]).strip(), "source": f"{CAP} (dit le {e.get('dit_le')})"}
            for e in cap.get("cap") or [] if e.get("projet") == sujet and str(e.get("pourquoi") or "").strip()]
    return out


ACCOMPLI = re.compile(r"(?i)\b(?:j['’]ai|j['’]avais|nous avons|nous avions|on a|ayant|apr[eè]s avoir)\s+(?:(?:d[ée]j[aà]|bien|aussi|ainsi|souvent|longtemps|\w+ment)\s+)?"
                      r"[a-zà-ÿ]+(?:é|ée|és|ées|i|is|it|u|us|ert|int)\b")


VOULU = re.compile(r"(?i)\b(?:je veux|je voudrais|j['’]aimerais|je souhaite|j['’]esp[eè]re|je compte|je r[eê]ve|un jour|"
                   r"mon objectif|à terme|je vais)\b")


def appui_projet(racine: Path, sujet: str, surcharge: dict[str, str] | None = None) -> set[str]:
    """Les racines de ce qui est VÉRIFIÉ pour ce projet : les faits de faits.md dont le périmètre est ce projet ou
    « moi », les réponses rangées pour ce projet ou « moi », la fiche de la venture. Jamais la boussole."""
    textes = [f"{f['chiffre']} {f['source']}" for f in faits(racine).values() if f["perimetre"] in (sujet, "moi")]
    rp = (surcharge or {}).get(str(REPONSES))
    if rp is None and (racine / REPONSES).is_file():
        rp = (racine / REPONSES).read_text(encoding="utf-8")
    for bloc in re.split(r"(?m)^(?=## \d{4}-\d{2}-\d{2} — )", rp or ""):
        m = re.match(r"## \d{4}-\d{2}-\d{2} — (\S+) — ", bloc)
        corps = re.sub(r"(?m)^(?:> question : |## ).*$", "", bloc)
        if m and m[1] in (sujet, "moi") and not (VOULU.search(corps) and not ACCOMPLI.search(corps)):
            textes.append(corps)                          # une réponse qui redit l'intention n'en est pas la preuve (S5)
    d = racine / "20-ventures" / sujet
    textes += [p.read_text(encoding="utf-8") for p in sorted(d.rglob("*.md"))] if sujet != "moi" and d.is_dir() else []
    return set(_termes("\n".join(textes)))


def deja_dit(racine: Path, sujet: str) -> list[dict]:
    """Les réponses rangées pour ce sujet ou pour « moi » (l'amorce de l'installation comprise) : ses mots, citables.
    C'est ce qu'on sait déjà de lui : on ne le lui redemande pas."""
    p = racine / REPONSES
    out = []
    for bloc in re.split(r"(?m)^(?=## \d{4}-\d{2}-\d{2} — )", p.read_text(encoding="utf-8") if p.is_file() else ""):
        m = re.match(r"## (\d{4}-\d{2}-\d{2}) — (\S+) — (\S+)\n", bloc)
        if m and m[2] in (sujet, "moi"):
            texte = "\n".join(l for l in bloc.splitlines()[1:] if l.strip() and not l.startswith(("> question :", "public :"))).strip()
            if texte:
                out.append({"ref": f"{REPONSES}#{fiches.slugify(f'{m[1]} — {m[2]} — {m[3]}')}", "sujet": m[2], "texte": texte})
    return out


def ecart_intention(phrase: str, intentions_: list[dict], appui: set[str]) -> str | None:
    """Une intention présentée comme une réalisation : la phrase dit « j'ai … » (un fait accompli), reprend au moins
    deux mots d'une intention, et rien de vérifié pour ce projet ne les porte. Rend l'intention en cause, sinon None."""
    nue = REF.sub("", phrase)
    if not ACCOMPLI.search(nue):
        return None
    mots = set(_termes(nue))
    for i in intentions_:
        communs = mots & set(_termes(i["texte"]))
        if len(communs) >= 2 and not communs <= appui:
            return i["texte"]
    return None


def verifier_brouillon(racine: Path, sujet: str, texte: str) -> None:
    """Un brouillon (mail, message) écrit pour un projet : il ne transforme pas une intention en réalisation."""
    ints = intentions(racine, sujet)
    if not ints:
        return
    appui = appui_projet(racine, sujet)
    for phrase in affirmations(texte):
        if (i := ecart_intention(phrase, ints, appui)):
            raise Refus(f"« {phrase[:110]} » : tu as dit vouloir « {i} », pas l'avoir fait — le dire comme une envie "
                        "(« je veux… », « je propose… »), ou citer une réalisation vérifiée sur ce projet")


def publics(racine: Path) -> dict[str, dict]:
    """Les personas : ceux du moteur, remplacés un à un (même nom de fichier) par ceux de l'instance."""
    trouves = {p.stem: p for p in sorted(PUBLICS_MOTEUR.glob("*.md"))}
    trouves |= {p.stem: p for p in sorted((racine / PUBLICS_INSTANCE).glob("*.md")) if p.name != "README.md"}
    out = {}
    for pid, p in sorted(trouves.items()):
        fm, corps = frontmatter.lire(p)
        out[pid] = fm | {"_chemin": str(p), "_corps": corps}
    return out


def _persona(racine: Path, public: str) -> dict:
    ps = publics(racine)
    if public not in ps:
        raise Refus(f"public inconnu : {public!r} (connus : {', '.join(ps)})")
    return ps[public]


def _sujet_valide(racine: Path, sujet: str) -> None:
    s = str(sujet)                                # un sujet devient un nom de fichier : jamais un chemin (28/11, S3)
    if "/" in s or "\\" in s or s.startswith(".") or not s.strip() or sujet not in sujets(racine):
        raise Refus(f"sujet inconnu : {sujet!r} — « moi », un projet nommé à la boussole, ou une venture de 20-ventures/")


# ─────────────────────────────── affirmations et preuves ───────────────────────────────

def affirmations(texte: str) -> list[str]:
    """Une affirmation = une phrase ; la preuve qui la suit (« … 40 %. [p:x] ») reste avec elle."""
    t = re.sub(r"\s+", " ", fiches.pour_garde(texte)).strip()            # NFC, apostrophes, invisibles : une garde lit le sens
    morceaux = re.split(r"(?<=[.!?…])\s+(?!\[p:)|(?<=\])\s+(?=[A-ZÀ-Ý«])", t)   # « … adopté. [p:x] Ensuite… » : deux
    return [m.strip() for m in morceaux if m.strip()]


# Un rapprochement avec l'occasion (22/11/2026) : un détail repris de l'annonce (« de nuit ») ne devient pas une
# expérience de l'utilisateur sans preuve. Mots comparés par leur racine (5 premières lettres, sans accent).
VIDES = {"avec", "pour", "dans", "nous", "vous", "votre", "notre", "leur", "leurs", "cette", "sont", "etre", "plus",
         "tout", "tous", "toute", "toutes", "chaque", "comme", "mais", "aussi", "bien", "faire", "fait", "avoir",
         "entre", "depuis", "sans", "sous", "vers", "chez", "elle", "elles", "ils", "quoi", "dont", "ainsi", "tres"}


def _termes(t: str) -> dict[str, str]:
    """{racine: premier mot rencontré} des mots de 4 lettres ou plus, hors mots vides."""
    out: dict[str, str] = {}
    brut = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    for m in re.findall(r"[a-z]{4,}", brut):
        if m not in VIDES:
            out.setdefault(m[:5], m)
    return out


LETTRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
           "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
           "trente": 30, "quarante": 40, "cinquante": 50, "cent": 100}


def comptes(t: str, avec_un: bool = False) -> set[float]:
    """Les nombres d'un texte, en chiffres ou en lettres, hors années (19xx, 20xx), dates (26/11) et heures (10:00).
    « un » et « une » ne comptent pas dans une phrase (articles), seulement dans une preuve si `avec_un`."""
    t = re.sub(r"\b\d{1,2}[/:h]\d{2}\b|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b", " ", REF.sub(" ", t))
    out = {float(m.replace(",", ".")) for m in re.findall(r"(?<![\w,.])(\d+(?:[.,]\d+)?)(?![\w])", t)
           if not re.fullmatch(r"(19|20)\d{2}", m)}
    for m in re.findall(r"[a-zà-ÿ]+", t.lower()):
        if m in LETTRES and (avec_un or m not in ("un", "une")):
            out.add(float(LETTRES[m]))
    return out


def corpus(racine: Path, sujet: str, surcharge: dict[str, str] | None = None) -> set[str]:
    """Les racines de tout ce que l'utilisateur a écrit ou validé : son dossier, ses ventures, ses réponses rangées.
    Jamais l'occasion, ni les réunions (une préparation y recopie l'annonce), ni les pitchs eux-mêmes."""
    textes = [v for v in (surcharge or {}).values()]
    dossiers = [racine / instance.dossier(racine)] + ([racine / "20-ventures"] if sujet == "moi" else [racine / "20-ventures" / sujet])
    for d in dossiers:
        textes += [p.read_text(encoding="utf-8") for p in sorted(d.rglob("*.md")) if p.is_file()] if d.is_dir() else []
    if (racine / REPONSES).is_file():
        textes.append((racine / REPONSES).read_text(encoding="utf-8"))
    return set(_termes("\n".join(textes)))


def fichier_occasion(racine: Path, occasion: Path | str) -> Path | None:
    """Le fichier qui porte l'occasion, s'il est DANS l'instance ; un texte libre rend None. Un chemin qui sort de
    l'instance est refusé, jamais lu (sécurisation du 28/11/2026, W1)."""
    o = str(occasion)
    if "\n" in o or len(o) > 400:
        return None
    p = Path(o) if Path(o).is_absolute() else racine / o
    if not p.is_file():
        return None
    if not p.resolve().is_relative_to(racine.resolve()):
        raise Refus(f"--occasion : {o} est hors de l'instance — écris l'occasion dans un fichier de l'instance")
    return p


def texte_occasion(racine: Path, occasion: Path | str | None) -> str:
    if not occasion:
        return ""
    p = fichier_occasion(racine, occasion) or Path("\0")
    try:
        return p.read_text(encoding="utf-8") if p.is_file() else str(occasion)
    except OSError:
        return str(occasion)


def ecart_occasion(phrase: str, preuves: list[dict], occ: set[str], sources: set[str]) -> str | None:
    """Les mots de l'occasion que la phrase reprend sans appui (absents des preuves qu'elle cite, ou, si elle n'en cite
    aucune, de toutes les sources de l'utilisateur), joints par « », « » ; None si la phrase tient."""
    mots = _termes(REF.sub("", phrase))
    appui = set().union(*[set(_termes(pr["valeurs"] + " " + pr["extrait"])) for pr in preuves]) if preuves else sources
    manque = [mot for racine_mot, mot in mots.items() if racine_mot in occ and racine_mot not in appui]
    return " », « ".join(manque) or None


def verifier_texte(racine: Path, sujet: str, texte: str, surcharge: dict[str, str] | None = None,
                   occasion: str = "") -> dict[str, str]:
    """Contrôle chaque affirmation ; rend {ref: empreinte} des preuves citées. Refus au premier écart, qui le nomme."""
    occ = set(_termes(occasion)) if occasion else set()
    sources = corpus(racine, sujet, surcharge) if occ else set()
    cfg, noms = _lint_cfg(racine), {}
    for slug, fm in ventures(racine).items():
        noms[slug] = {slug.lower(), str(fm.get("nom") or "").lower()} - {""}
    citees: dict[str, str] = {}
    ints = intentions(racine, sujet)
    for phrase in affirmations(texte):
        refs = REF.findall(phrase)
        nue = REF.sub("", phrase)
        if ints:                                          # une intention n'est pas une réalisation (28/11)
            appui = (set(_termes(" ".join(pr["valeurs"] + " " + pr["extrait"] for pr in (resoudre(racine, r, surcharge) for r in refs))))
                     if refs else appui_projet(racine, sujet, surcharge))
            if (i := ecart_intention(phrase, ints, appui)):
                raise Refus(f"« {phrase[:110]} » : tu as dit vouloir « {i} », pas l'avoir fait — le dire comme une "
                            "envie, ou citer une réalisation vérifiée sur ce projet")
        nombres = _chiffres(nue, cfg)
        if (nombres or comptes(nue)) and not refs:
            raise Refus(f"« {phrase[:90]} » : un chiffre sans preuve — ajouter [p:<id>] (faits.md) ou ne pas l'écrire")
        preuves = [resoudre(racine, r, surcharge) for r in refs]
        for pr in preuves:
            per = pr["perimetre"]
            if sujet != "moi" and per not in (sujet, "moi"):
                raise Refus(f"« {phrase[:90]} » : la preuve [p:{pr['ref']}] vaut pour « {per} », pas pour « {sujet} »")
            if sujet == "moi" and per != "moi" and not any(n in nue.lower() for n in noms.get(per, {per})):
                raise Refus(f"« {phrase[:90]} » : la preuve [p:{pr['ref']}] vaut pour « {per} » — nommer ce projet "
                            "dans la phrase, sinon le chiffre passe pour un autre")
            if nombres and pr["periode"] and pr["periode"].lower() not in nue.lower():   # une valeur dit sa période
                raise Refus(f"« {phrase[:90]} » : la preuve [p:{pr['ref']}] vaut pour la période « {pr['periode']} », "
                            "qui doit être dite")
            citees[pr["ref"]] = pr["empreinte"]
        if occ and (mot := ecart_occasion(phrase, preuves, occ, sources)):
            ou = "aucune preuve citée par la phrase ne le dit" if preuves else "aucune de tes sources ne le dit"
            raise Refus(f"« {phrase[:110]} » : « {mot} » vient de l'occasion et {ou} — garder la partie prouvée sans "
                        "ce détail ; s'il compte pour l'occasion, poser une seule question à l'utilisateur")
        disponibles = set().union(*[_chiffres(pr["valeurs"], cfg) for pr in preuves]) if preuves else set()
        cite = ", ".join(f"[p:{pr['ref']}]" for pr in preuves)
        for genre, v in sorted(nombres):
            if (genre, v) not in disponibles:
                raise Refus(f"« {phrase[:90]} » : la valeur {v:g} ({genre}) n'est pas celle de {cite}")
        dans_preuves = set().union(*[comptes(pr["valeurs"], True) for pr in preuves]) if preuves else set()
        for v in sorted(comptes(nue) - {x[1] for x in nombres}):
            if v not in dans_preuves:                 # un compte (« quatre chefs ») est celui de la preuve
                raise Refus(f"« {phrase[:90]} » : le nombre {v:g} n'est pas celui de {cite}")
    return citees


# ─────────────────────────────── état d'un pitch ───────────────────────────────

def chemin_pitch(sujet: str, public: str) -> Path:
    return PITCHS / f"{sujet}--{public}.md"


def lire_pitch(racine: Path, sujet: str, public: str) -> tuple[dict, dict[str, str]] | None:
    p = racine / chemin_pitch(sujet, public)
    if not p.is_file():
        return None
    fm, corps = frontmatter.lire(p)
    textes = {}
    for f in FORMATS:
        m = re.search(rf"^{re.escape(TITRES[f])}\n(.*?)(?=^## |\Z)", corps, re.M | re.S)
        textes[f] = m[1].strip() if m else ""
    return fm, textes


def etat_format(racine: Path, fm: dict, texte: str, f: str) -> dict:
    meta = (fm.get("formats") or {}).get(f) or {}
    if not texte or not meta.get("valide_le"):
        return {"etat": "manquant"}
    if meta.get("texte") != empreinte(texte):
        return {"etat": "a_relire", "changees": [], "raison": "texte modifié hors de « appliquer »"}
    changees = []
    for ref, emp in (meta.get("preuves") or {}).items():
        try:
            if resoudre(racine, ref)["empreinte"] != emp:
                changees.append(ref)
        except Refus:
            changees.append(ref)
    if changees:
        return {"etat": "a_relire", "changees": changees, "raison": "preuve changée depuis la validation"}
    return {"etat": "valide", "valide_le": meta["valide_le"]}


def etat_pitch(racine: Path, sujet: str, public: str) -> dict[str, dict]:
    lu = lire_pitch(racine, sujet, public)
    if not lu:
        return {f: {"etat": "manquant"} for f in FORMATS}
    fm, textes = lu
    return {f: etat_format(racine, fm, textes[f], f) for f in FORMATS}


def carte(racine: Path) -> dict:
    ss, ps = sujets(racine), list(publics(racine))
    return {"sujets": ss, "publics": ps,
            "cases": {s: {p: {f: e["etat"] for f, e in etat_pitch(racine, s, p).items()} for p in ps} for s in ss}}


def ecran_carte(c: dict) -> str:
    out = ["🗺️ CARTE DES PITCHS — C · M · L = courte · moyenne · longue ; ✅ validé · · manquant · ⚠️ à relire", "",
           "| sujet | " + " | ".join(c["publics"]) + " |", "|---" * (len(c["publics"]) + 1) + "|"]
    for s in c["sujets"]:
        out.append(f"| {s} | " + " | ".join(" ".join(ICONE[c["cases"][s][p][f]] for f in FORMATS)
                                              for p in c["publics"]) + " |")
    return "\n".join(out)


# ─────────────────────────────── questions ───────────────────────────────

def _reponses(racine: Path) -> dict[tuple[str, str], str]:
    """{(sujet, cle): ancre} des réponses rangées, et des réponses données dans /interview (clé promoter-<sujet>-<cle>)."""
    out = {}
    p = racine / REPONSES
    if p.is_file():
        for m in re.finditer(r"^## (\d{4}-\d{2}-\d{2}) — (\S+) — (\S+)$", p.read_text(encoding="utf-8"), re.M):
            out[(m[2], m[3])] = fiches.slugify(f"{m[1]} — {m[2]} — {m[3]}")
    d = racine / instance.dossier(racine) / "entretiens"
    for s in sorted(d.glob("????-??-??*.md")) if d.is_dir() else []:
        try:
            fm, _ = fiches.lire(s)
        except fiches.Refus:
            continue
        for q in fm.get("questions") or []:
            m = re.match(r"^promoter-(.+?)--(.+)$", str(q.get("cle") or ""))
            if m and not q.get("passe") and q.get("reponse"):
                out.setdefault((m[1], m[2]), f"{s.relative_to(racine)}")
    return out


def _repondu(racine: Path, sujet: str, q: dict, rep: dict, fs: dict, avec_occasion: bool = False) -> bool:
    if (sujet, q["cle"]) in rep:
        return True
    for cond in q.get("repondu_si") or []:
        genre, _, motif = str(cond).partition(":")
        if genre == "occasion" and avec_occasion:          # l'annonce ou l'ordre du jour y répond déjà (poste visé…)
            return True
        if genre == "passage":                             # une source y répond déjà (banque de réponses…)
            chemin, _, ancre = motif.replace("<dossier>", instance.dossier(racine)).partition("#")
            if (racine / chemin).is_file() and ancre in _sections((racine / chemin).read_text(encoding="utf-8")):
                return True
        if genre == "fait" and any(re.search(motif, i) and f["perimetre"] in (sujet, "moi") for i, f in fs.items()):
            return True
        if genre == "champ" and sujet != "moi" and str((ventures(racine).get(sujet) or {}).get(motif) or "").strip():
            return True
    return False


def reports(racine: Path) -> list[dict]:
    p = racine / REPORTS
    return ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("reports") or []) if p.is_file() else []


def _occasion_attend(racine: Path, occasion: str | None) -> bool:
    """L'occasion d'un report attend-elle encore ? Une action du suivi : tant qu'elle est ouverte. Sans occasion, ou
    avec une occasion en mots : oui (rien ne dit qu'elle est passée)."""
    if not occasion or not re.fullmatch(r"[A-Za-z0-9_-]+", str(occasion)):
        return True
    p = racine / tracking.STATE
    if not p.is_file():
        return True
    actions = {a["id"]: a for a in tracking.read_json(p).get("actions") or []}
    # une occasion inconnue du suivi (faute de frappe, action retirée) ne rend jamais une question muette pour toujours
    return occasion not in actions or actions[occasion].get("status") not in tracking.TERMINAL


def _muette(racine: Path, sujet: str, cle: str, aujourd: date) -> bool:
    """Une question remise à plus tard se tait jusqu'à sa date ; ce jour venu, elle ne revient que si son occasion
    attend encore (28/11/2026 : « plus tard, vendredi » ne doit ni revenir jeudi, ni revenir pour un oral déjà passé)."""
    for r in reports(racine):
        if (r.get("sujet"), r.get("cle")) == (sujet, cle) and not r.get("passe"):
            if str(r.get("date")) > aujourd.isoformat() or not _occasion_attend(racine, r.get("occasion")):
                return True
    return False


def passees(racine: Path) -> set[tuple[str, str]]:
    """Les questions auxquelles il a répondu « je passe » : jamais reposées au fil d'une action (28/11/2026 : rien ne
    les notait, `pour` les reposait le lendemain). Elles restent des trous pour /interview."""
    return {(r.get("sujet"), r.get("cle")) for r in reports(racine) if r.get("passe")}


def trous(racine: Path, sujet: str, public: str, type_occasion: str | None = None, avec_occasion: bool = False,
          aujourd: date | None = None) -> list[dict]:
    """Les questions du persona à poser : sans réponse dans aucune source (l'occasion comprise, si elle est donnée), et
    qui changent l'angle ou les preuves (pour ce type d'occasion s'il est donné). Une question sans `change` n'est
    jamais posée."""
    _sujet_valide(racine, sujet)
    per, rep, fs = _persona(racine, public), _reponses(racine), faits(racine)
    out = []
    for q in per.get("questions") or []:
        if q.get("change") not in ("angle", "preuves"):
            continue
        if type_occasion and q.get("pour") and type_occasion not in q["pour"]:
            continue
        if _repondu(racine, sujet, q, rep, fs, avec_occasion):
            continue
        if _muette(racine, sujet, q["cle"], aujourd or tracking.paris_today()):
            continue
        out.append({"cle": q["cle"], "question": q["question"], "change": q["change"], "public": public, "sujet": sujet})
    return out


def trous_interview(racine: Path) -> list[dict]:
    """Candidates de rang 0 pour /interview : les trous des pitchs existants, une fois par (sujet, clé)."""
    vus, out = set(), []
    for p in sorted((racine / PITCHS).glob("*--*.md")):
        sujet, _, public = p.stem.partition("--")
        try:
            ts = trous(racine, sujet, public)
        except Refus:
            continue
        for t in ts:
            if (sujet, t["cle"]) in vus:
                continue
            vus.add((sujet, t["cle"]))
            out.append({"cle": f"promoter-{sujet}--{t['cle']}", "rang": 0, "source": str(p.relative_to(racine)),
                        "question": f"[pitch {sujet} · {public}] {t['question']}"})
    return out


# ─────────────────────────────── servir ───────────────────────────────

def _mots(t: str) -> set[str]:
    return {m for m in re.findall(r"[a-zà-ÿ0-9]{4,}", t.lower())}


def pour(racine: Path, sujet: str, public: str, fmt: str | None = None, occasion: Path | str | None = None,
         type_occasion: str | None = None, aujourd: date | None = None) -> dict:
    """Ce qu'Atout, Souffleur et Vibe lisent avant d'écrire. Un format à relire ne rend jamais son texte."""
    _sujet_valide(racine, sujet)
    per = _persona(racine, public)
    lu = lire_pitch(racine, sujet, public)
    etats = etat_pitch(racine, sujet, public)
    out = {"sujet": sujet, "public": public, "fiche": str(chemin_pitch(sujet, public)) if lu else None, "formats": {}}
    for f in ([fmt] if fmt else FORMATS):
        e = dict(etats[f])
        if e["etat"] == "valide":
            fm, textes = lu
            e["texte"] = textes[f]
            occ = set(_termes(texte_occasion(racine, occasion))) if occasion else set()
            if occ:                                   # une phrase validée sans cette occasion peut la trahir : retirée
                sources, garde, retirees = corpus(racine, sujet), [], []
                for ph in affirmations(textes[f]):
                    mot = ecart_occasion(ph, [resoudre(racine, r) for r in REF.findall(ph)], occ, sources)
                    (retirees.append({"phrase": ph, "detail": mot}) if mot else garde.append(ph))
                if retirees:
                    e["texte"] = " ".join(garde)
                    e["retirees"] = retirees
                    e["consigne"] = ("phrase(s) retirée(s) pour cette occasion : un détail de l'annonce sans preuve ("
                                     + ", ".join(f"« {r['detail']} »" for r in retirees) + ") — ne pas les dire")
            e["preuves"] = [{k: v for k, v in resoudre(racine, r).items() if k in ("ref", "chemin", "ligne", "extrait")}
                            for r in dict.fromkeys(REF.findall(e["texte"]))]
        elif e["etat"] == "a_relire":
            fm, textes = lu
            restent = [r for r in (fm["formats"][f].get("preuves") or {}) if r not in e["changees"]]
            e["preuves_encore_valides"] = restent
            e["consigne"] = (f"pitch {sujet}--{public} ({f}) à relire : "
                             + (f"la preuve {', '.join(e['changees'])} a changé" if e["changees"] else e["raison"])
                             + " — continuer avec les sources habituelles, ne pas reprendre ce texte")
        else:
            e["consigne"] = f"pitch {sujet}--{public} ({f}) manquant — continuer avec les sources habituelles"
        out["formats"][f] = e
    regles = [str(DISCOURS / "README.md")]
    if per.get("strategie"):
        regles.append(str(DISCOURS / f"{per['strategie']}.md"))
    regles.append("CLAUDE.md")
    out["regles"] = [r for r in regles if (racine / r).is_file()]
    out["persona"] = per["_chemin"]
    if occasion:                                  # un fichier (annonce archivée) ou le texte même de l'occasion
        p_occ = fichier_occasion(racine, occasion) or Path("\0")
        texte = p_occ.read_text(encoding="utf-8") if p_occ.is_file() else str(occasion)
        mots = _mots(texte)
        fs = [f for f in faits(racine).values() if f["perimetre"] in (sujet, "moi") or sujet == "moi"]
        notes = sorted(((len(mots & _mots(f["chiffre"] + " " + f["source"])), f["id"]) for f in fs), reverse=True)
        out["occasion"] = {"fichier" if p_occ.is_file() else "texte": str(occasion)[:200],
                           "preuves_utiles": [i for n, i in notes if n > 0][:8]}
    deja_passees = passees(racine)
    out["questions"] = [q for q in trous(racine, sujet, public, type_occasion, bool(occasion), aujourd)
                        if (sujet, q["cle"]) not in deja_passees][:1]                              # une seule à la fois
    out["a_qui"] = {"nom": per.get("nom"), "resume": per.get("resume"), "durees": per.get("durees")}
    if (dd := deja_dit(racine, sujet)):                   # ses réponses déjà rangées : citables, jamais redemandées
        out["deja_dit"] = dd
    ints = intentions(racine, sujet)
    if ints:                                              # ce qu'il a dit vouloir : il n'a pas à le réexpliquer
        out["intentions"] = ints
        out["consigne_intentions"] = ("ce sont ses mots sur ce qu'il VEUT faire : ils guident l'angle et la demande ; "
                                      "les dire comme une envie ou une proposition, jamais comme une réalisation "
                                      "(« j'ai… » exige une preuve vérifiée sur ce projet)")
    return out


def formulations(racine: Path) -> list[dict]:
    """Les formulations datées (section « ## Formulations » d'une réunion) qu'aucun pitch ne cite encore."""
    citees = set()
    for p in sorted((racine / PITCHS).glob("*--*.md")):
        citees |= set(REF.findall(p.read_text(encoding="utf-8")))
    out = []
    for p in sorted((racine / "70-organisations").glob("*/reunions/*.md")):
        texte, rel = p.read_text(encoding="utf-8"), str(p.relative_to(racine))
        if "## Formulations" not in texte:
            continue
        for ancre, (ligne, sec) in _sections(texte).items():
            if re.match(r"^\d{4}-\d{2}-\d{2}", ancre) and sec.startswith("### ") and f"{rel}#{ancre}" not in citees:
                out.append({"ref": f"{rel}#{ancre}", "ligne": ligne, "extrait": " ".join(sec.split())[:240]})
    return out


def amorce(racine: Path) -> dict | None:
    """La réponse d'installation (rangée « — moi — amorce ») attend son premier pitch court, tant qu'il n'est pas validé."""
    p = racine / REPONSES
    if not p.is_file():
        return None
    m = re.search(r"^## (\d{4}-\d{2}-\d{2}) — moi — amorce\n(.*?)(?=^## |\Z)", p.read_text(encoding="utf-8"), re.M | re.S)
    if not m:
        return None
    pub = re.search(r"^public : (\S+)$", m[2], re.M)
    public = pub[1] if pub else "ami"
    if etat_pitch(racine, "moi", public)["courte"]["etat"] == "valide":
        return None
    return {"public": public, "preuve": f"{REPONSES}#{fiches.slugify(m[1] + ' — moi — amorce')}"}


# ─────────────────────────────── écrire ───────────────────────────────

def _texte(v) -> str:
    return str(v or "").strip()


def preparer(racine: Path, donnees: dict, aujourd: date) -> dict[str, str]:
    """Tout contrôler avant d'écrire : {chemin relatif: nouveau texte}. Rien n'est écrit sur un refus."""
    sujet, public = _texte(donnees.get("sujet")), _texte(donnees.get("public"))
    _sujet_valide(racine, sujet)
    _persona(racine, public)
    j = aujourd.isoformat()
    ecrits: dict[str, str] = {}
    rp = racine / REPONSES
    reponses = rp.read_text(encoding="utf-8") if rp.is_file() else (
        "# Réponses pour les pitchs — mot pour mot, datées (écrit par `solo promoter --issues`)\n")
    a_reporter: list[dict] = []
    for q in donnees.get("questions") or []:
        cle = _texte(q.get("cle"))
        if not re.fullmatch(r"[a-z0-9-]+", cle) or not _texte(q.get("question")):
            raise Refus("chaque question porte `cle` (minuscules, chiffres, tirets) et `question`")
        if q.get("passe") is True:                        # « je passe » est une réponse : notée, elle ne revient plus dans
            a_reporter.append({"sujet": sujet, "cle": cle, "passe": True, "date": j, "question": _texte(q["question"])})
            continue                                      # l'action en cours ; elle reste un trou, en tête de /interview
        if q.get("plus_tard") is not None:                # remise à plus tard : muette jusqu'à ce jour (28/11)
            quand = _texte(q["plus_tard"])
            try:
                valide = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", quand)) and date.fromisoformat(quand) > aujourd
            except ValueError:                            # « 2026-19-45 » : une date qui n'existe pas (S9)
                valide = False
            if not valide:
                raise Refus(f"{cle} : plus_tard exige une date future (AAAA-MM-JJ)")
            a_reporter.append({"sujet": sujet, "cle": cle, "date": quand, "question": _texte(q["question"]),
                               **({"occasion": _texte(q["occasion"])} if _texte(q.get("occasion")) else {})})
            continue
        if not _texte(q.get("reponse")):
            raise Refus(f"{cle} : sans `reponse` (mot pour mot) ni `passe: true`")
        titre = f"## {j} — {sujet} — {cle}"
        if titre in reponses:
            raise Refus(f"{cle} : déjà rangée aujourd'hui pour {sujet}")
        reponses = reponses.rstrip("\n") + f"\n\n{titre}\n> question : {_texte(q['question'])}\n\n{str(q['reponse']).strip()}\n"
        ecrits[str(REPONSES)] = reponses
    if a_reporter:
        garde = [r for r in reports(racine) if (r.get("sujet"), r.get("cle")) not in {(x["sujet"], x["cle"]) for x in a_reporter}]
        ecrits[str(REPORTS)] = ("# Questions de /promoter remises à plus tard (écrit par `promoter --issues`) : muettes jusqu'à leur date.\n"
                                + yaml.safe_dump({"reports": garde + a_reporter}, allow_unicode=True, sort_keys=False, width=1000))
    props = donnees.get("propositions") or []
    if not props and not ecrits:
        raise Refus("ni réponse ni proposition : rien à écrire")
    rel = str(chemin_pitch(sujet, public))
    lu = lire_pitch(racine, sujet, public)
    fm, textes = lu if lu else ({"type": "pitch", "statut": "actif", "resume": f"Pitch {sujet} pour {public}",
                                 "cree": j, "maj": j, "sujet": sujet, "public": public, "formats": {}},
                                {f: "" for f in FORMATS})
    fm = json.loads(json.dumps(fm))
    change, vus = False, set()
    for p in props:
        f, issue = p.get("format"), p.get("issue")
        if f not in FORMATS:
            raise Refus(f"format {f!r} : courte · moyenne · longue")
        if f in vus:
            raise Refus(f"deux propositions pour le format {f}")
        vus.add(f)
        if issue not in ISSUES:
            raise Refus(f"{f} : proposition sans issue ({' · '.join(ISSUES)})")
        if not _texte(p.get("apres")):
            raise Refus(f"{f} : proposition sans `apres`")
        if issue == "plus_tard" and not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", _texte(p.get("date"))) and _texte(p.get("date")) > j):
            raise Refus(f"{f} : plus_tard exige une date future")
        if issue != "appliquer":
            continue
        texte = _texte(p["apres"])
        preuves = verifier_texte(racine, sujet, texte, {str(REPONSES): reponses},
                                 texte_occasion(racine, donnees.get("occasion")))
        textes[f] = texte
        fm.setdefault("formats", {})[f] = {"valide_le": j, "texte": empreinte(texte), "preuves": preuves}
        change = True
    if change:
        fm["maj"] = j
        corps = f"# Pitch — {sujet} × {public}\n\n" + "\n\n".join(f"{TITRES[f]}\n{textes[f]}".rstrip() for f in FORMATS) + "\n"
        ecrits[rel] = frontmatter.rendre(fm, corps)
    return ecrits


def appliquer(racine: Path, donnees: dict, aujourd: date) -> list[str]:
    with tracking.writer(racine):
        ecrits = preparer(racine, donnees, aujourd)
        dedans = racine.resolve()
        hors = [str(rel) for rel in ecrits if not (racine / rel).resolve().is_relative_to(dedans)]
        if hors:                                  # dernier filet : rien ne s'écrit hors de l'instance (28/11, S3)
            raise Refus(f"écriture hors de l'instance refusée : {', '.join(hors)}")
        for rel, texte in ecrits.items():
            (racine / rel).parent.mkdir(parents=True, exist_ok=True)
            tracking.atomic_write(racine / rel, texte)
    return sorted(ecrits)


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["carte", "pour", "trous", "formulations", "amorce"], default="carte")
    p.add_argument("sujet", nargs="?")
    p.add_argument("public", nargs="?")
    p.add_argument("--format", choices=FORMATS)
    p.add_argument("--occasion", help="pour : l'annonce ou l'ordre du jour de l'occasion (un chemin, ou le texte même)")
    p.add_argument("--type", choices=TYPES_OCCASION, help="pour, trous : le type d'occasion")
    p.add_argument("--ecrire", action="store_true", help="carte : écrire aussi _vues/pitchs.md")
    p.add_argument("--issues", type=Path)
    p.add_argument("--aide-issues", action="store_true")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    try:
        if a.issues:
            ecrits = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}, aujourd)
            print("✅ écrit : " + " · ".join(ecrits))
            return 0
        if a.action in ("pour", "trous") and not (a.sujet and a.public):
            p.error(f"{a.action} <sujet> <public>")
        if a.action == "carte":
            c = carte(racine)
            if a.ecrire:
                v = racine / "_vues/pitchs.md"
                v.parent.mkdir(parents=True, exist_ok=True)
                tracking.atomic_write(v, fiches.ENTETE.replace("`" + instance.cli() + " index`", "`promoter carte --ecrire`")
                                      + "\n" + ecran_carte(c) + "\n")
            print(json.dumps(c, ensure_ascii=False, indent=1) if a.json else ecran_carte(c))
        elif a.action == "pour":
            print(json.dumps(pour(racine, a.sujet, a.public, a.format, a.occasion, a.type, aujourd), ensure_ascii=False, indent=1))
        elif a.action == "trous":
            print(json.dumps(trous(racine, a.sujet, a.public, a.type, aujourd=aujourd), ensure_ascii=False, indent=1))
        elif a.action == "formulations":
            print(json.dumps(formulations(racine), ensure_ascii=False, indent=1))
        elif a.action == "amorce":
            x = amorce(racine)
            print(json.dumps(x, ensure_ascii=False) if a.json else
                  (f"🎤 le pitch court « moi × {x['public']} » attend : /promoter moi {x['public']}" if x else "RAS"))
    except (Refus, fiches.Refus, frontmatter.Illisible, tracking.Invalid) as e:
        print(f"⛔ rien n'est écrit : {e}" if a.issues else f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
