#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""La boussole : ce qui compte pour l'utilisateur, et l'ordre de ses projets (28/11/2026).

Deux choses, tenues à part :

- **la table des familles** (`modules.yml` § boussole, dans le moteur) : pour chaque sous-priorité, les modules
  qu'elle demande et ce qui la sert. Aucune donnée de personne.
- **le cap** (`00-boussole/cap.md`, dans l'instance) : les projets de l'utilisateur dans son ordre durable, avec ses
  mots, et les passages devant qu'il a dits pour un jour, jusqu'à une date, ou durablement.

Le format du cap (frontmatter de `00-boussole/cap.md`) :

    projets:                       # l'ordre de la liste EST l'ordre durable
      - id: livre                  # minuscules, chiffres, tirets : le même id que dans suivi/etat.json
        nom: "Mon livre"
        description: "…"           # ses mots, mot pour mot : une INTENTION, jamais la preuve d'un fait
        rythme: "…"                # facultatif : quand il s'y met et combien de temps (créneaux, heures par semaine), ses mots
        famille: connaissances     # facultatif : modules.yml § boussole
        sous: ecrire
        dit_le: 2026-11-30
        skills: [revision-manuscrit]   # ses skills personnels acceptés pour ce projet (config/perso.yml)
    cap:                           # les passages devant, datés ; un passage périmé ne compte plus, sans geste
      - projet: livre
        portee: jour               # jour · jusqu_au · durable
        date: 2026-12-02           # requis pour jour et jusqu_au (dernier jour compris)
        moment: matin              # jour seulement : matin (jusqu'à 12 h) · journee (défaut)
        devant: atelier            # facultatif : juste devant ce projet ; absent = en tête
        pourquoi: "…"              # ses mots
        dit_le: 2026-11-30

Une échéance n'est pas un passage devant : elle vit sur l'action (suivi/etat.json) et remonte par sa date.

Une seule écriture (`preparer` puis `poser`), prise par `/focus-board` et par `/weekly-routine` : tout est contrôlé avant d'écrire,
rien n'est écrit sans `issue: appliquer`, chaque changement laisse une ligne datée dans `historique`.

    solo boussole                      la carte : projet, pourquoi il remonte, prochain geste
    solo boussole --detail             + familles, ce qui sert chaque projet, ce qui manque
    solo boussole --issues f.yml       AVANT → APRÈS, puis l'écriture si `issue: appliquer` (format : --aide-issues)
    solo boussole arbre                branche → savoir → projet (C-059), lecture seule
    solo boussole noms-courts          la migration des noms préfixés « Branche › … › Nom » (C-049), proposée, rien d'écrit
    solo boussole favoris              ce que l'assistant préfère maintenant : la table, et ses skills personnels
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontmatter  # noqa: E402  (ne lit que yaml : sûr à l'import)
import boussole_arbre as arbre  # noqa: E402  (C-057, C-059 : savoirs, arbre, retrait)
import boussole_historique as hist  # noqa: E402  (C-066 C : l'historique hors du cap, un fichier par mois)


class _Tardif:
    """`fiches` et `tracking` lisent l'instance à l'import : ils ne se chargent qu'au premier usage, pour que la table
    et le format du cap restent lisibles sans instance (tests, `init`)."""

    def __init__(self, nom: str):
        self._nom = nom

    def __getattr__(self, attr):
        import importlib
        return getattr(importlib.import_module(self._nom), attr)


fiches, tracking = _Tardif("fiches"), _Tardif("tracking")

MOTEUR = Path(__file__).resolve().parents[1]
CAP = Path("00-boussole/cap.md")
ETAT = Path("suivi/etat.json")
PRIORITES = Path("00-boussole/priorites.md")
CONTEXTES = ("personnel", "professionnel", "artistique")
ISSUES = ("appliquer", "refuser")
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
A_DIRE = "à dire — par quoi commencer ?"
AIDE_ISSUES = """Fichier YAML : ce que l'utilisateur a dit, et sa décision. Rien n'est écrit sans `issue: appliquer`.

issue: appliquer                     # appliquer · refuser
projets:                             # un projet nouveau, ou ses mots mis à jour (les champs absents restent)
  - id: livre                        # minuscules, chiffres, tirets
    nom: "Mon livre"
    contexte: artistique             # personnel · professionnel · artistique (requis pour un projet nouveau)
    description: "…"                 # ses mots, mot pour mot
    famille: connaissances           # facultatif : modules.yml § boussole
    sous: ecrire
    branche: pro                     # facultatif : pro · perso · famille · assistant (config/branches.yml, C-049)
    sous_projet_de: atelier          # facultatif : un projet de second niveau (il hérite de la branche)
    boussole: non                    # facultatif : « non » = un moyen, pas une fin ; il ne prend pas de rang
    contrats: [freelance, cdd, cdi]  # facultatif (C-057) : l'ordre des contrats d'un métier ou d'un savoir
    publics: [recruteur-rh]          # facultatif (C-057) : les publics de /pitch du 🎤 de sa référence
    maison: atelier                  # facultatif (v0.1.7) : le dossier de l'instance où il vit
    skills: [revision-manuscrit]     # un skill personnel qu'il a accepté pour ce projet (déjà dans config/perso.yml)
retirer_branches: [famille]         # facultatif (C-077 E4) : une branche du modèle qui ne te sert pas (vide d'abord)
retirer_projets: [ancien]            # facultatif (C-059) : il quitte la boussole ; ce qui en dépend est montré avant
clore_projets: [fini]                # facultatif (v0.1.7) : retiré ET sa maison (`maison:`) rangée dans un _archive/ voisin
ordre: [livre, atelier]              # facultatif : l'ordre durable des projets, complet
passages:                            # ce qui passe devant
  - projet: livre
    portee: jusqu_au                 # jour · jusqu_au · durable (durable = l'ordre durable change)
    date: 2026-12-06                 # jour et jusqu_au
    moment: matin                    # jour seulement : la matinée (jusqu'à midi) ; absent = la journée
    devant: atelier                  # facultatif : juste devant ce projet ; absent = en tête
    pourquoi: "…"                    # ses mots
retirer:                             # un passage qu'il annule
  - {projet: livre, portee: jour, date: 2026-12-02}
cles: [projets, sortant]             # facultatif : l'ordre des familles du matin (00-boussole/priorites.md), complet
"""
PORTEES = ("jour", "jusqu_au", "durable")
MOMENTS = ("matin", "journee")
MIDI = time(12, 0)
ID = re.compile(r"[a-z0-9][a-z0-9-]*")
PAS_OUTILLEE = "pas encore outillée"


class Refus(ValueError):
    pass


# ─────────────────────────────── la table des familles (moteur) ───────────────────────────────

def table(moteur: Path = MOTEUR) -> dict:
    return yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8"))


def sous_priorites(t: dict) -> dict[tuple[str, str], dict]:
    return {(f, s): d or {} for f, fam in ((t.get("boussole") or {}).get("familles") or {}).items()
            for s, d in (fam.get("sous") or {}).items()}


def outillee(sp: dict) -> bool:
    sert = sp.get("sert") or {}
    return bool(sert.get("commandes") or sert.get("agents") or sert.get("skills"))


def coherence(t: dict, moteur: Path = MOTEUR) -> list[str]:
    """Ce que la table nomme existe : module, commande, agent, skill. Une commande ou un agent appartient à l'un des
    modules demandés (ou à un module pour tous) ; une sous-priorité non outillée ne demande rien."""
    erreurs = []
    modules = t.get("modules") or {}
    pour_tous = [m for m, d in modules.items() if d.get("toujours")]
    for (f, s), sp in sous_priorites(t).items():
        ou = f"boussole.{f}.{s}"
        if not str(sp.get("titre") or "").strip():
            erreurs.append(f"{ou} : titre absent")
        demandes = sp.get("modules") or []
        erreurs += [f"{ou} : module {m!r} inconnu" for m in demandes if m not in modules]
        portee = [m for m in [*demandes, *pour_tous] if m in modules]
        sert = sp.get("sert") or {}
        for genre, dossier, suffixe in (("commandes", ".claude/commands", ".md"), ("agents", ".claude/agents", ".md"),
                                        ("skills", ".claude/skills", "")):
            for nom in sert.get(genre) or []:
                if not (moteur / dossier / f"{nom}{suffixe}").exists():
                    erreurs.append(f"{ou} : {genre[:-1]} {nom!r} absent de {dossier}")
                elif not any(nom in (modules[m].get(genre) or []) for m in portee):
                    erreurs.append(f"{ou} : {genre[:-1]} {nom!r} n'est installé par aucun des modules demandés ({', '.join(demandes) or 'aucun'})")
        erreurs += [f"{ou} : colonne {k!r} retirée (C-068 A7, 17/12 : lue par aucun calcul)" for k in ("cles", "publics") if k in sp]
        if not outillee(sp) and demandes:
            erreurs.append(f"{ou} : {PAS_OUTILLEE}, elle ne demande aucun module")
    return erreurs


# ─────────────────────────────── le cap (instance) ───────────────────────────────

def branches(racine: Path) -> dict[str, str]:
    """{id: titre} des branches (C-049) : celles du moteur, puis celles que l'instance ajoute dans config/branches.yml."""
    out = {}
    for f in (MOTEUR / "templates/config/branches.yml", racine / "config/branches.yml"):
        try:
            d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("branches") or {} if f.is_file() else {}
        except (yaml.YAMLError, AttributeError) as e:
            raise Refus(f"{f.name} illisible : {e}")
        out |= {str(k): str((v or {}).get("titre") or k) for k, v in d.items() if ID.fullmatch(str(k))}
    return {k: t for k, t in out.items() if k not in arbre.retirees(racine)}      # C-077 E4 : celles qu'il a retirées


branche_de = arbre.branche_de   # la branche d'un projet, héritée de son parent quand il n'en dit pas (C-049)


def noms_courts(cap: dict, racine: Path) -> list[dict]:
    """La migration des noms préfixés (C-049) : « Branche › Sous › Nom » redevient « Nom » ; la branche et le parent
    devinés quand un morceau du préfixe les nomme. Une proposition à montrer, jamais écrite d'ici (`--issues` l'écrit)."""
    br = {t.lower(): k for k, t in branches(racine).items()} | {k: k for k in branches(racine)}
    out = []
    for p in cap.get("projets") or []:
        morceaux = [x.strip() for x in str(p.get("nom") or "").split("›")]
        if len(morceaux) < 2:
            continue
        prefixe = [re.sub(r"^\d+\s*·\s*", "", x) for x in morceaux[:-1]]
        court = {"id": p["id"], "nom": morceaux[-1], "avant": p["nom"]}
        b = next((br[x.lower()] for x in prefixe if x.lower() in br), None)
        if b and not p.get("branche"):
            court["branche"] = b
        parent = next((q["id"] for x in reversed(prefixe) for q in cap["projets"] if q["id"] != p["id"]
                       and x.lower() in (str(q.get("nom") or "").split("›")[-1].strip().lower(), q["id"])), None)
        if parent and not p.get("sous_projet_de"):
            court["sous_projet_de"] = parent
        out.append(court)
    return out


def lire_cap(racine: Path) -> dict | None:
    """Le frontmatter de `00-boussole/cap.md` ; None quand l'instance n'a pas (encore) de cap."""
    p = racine / CAP
    if not p.is_file():
        return None
    return _cap_du_texte(p.read_text(encoding="utf-8"))


TEXTES = ("id", "nom", "description", "rythme", "famille", "sous", "pourquoi", "projet", "portee", "moment", "devant", "par", "quoi",
          "branche", "sous_projet_de", "boussole")


def _cap_du_texte(texte: str) -> dict:
    """Le cap lu d'un texte : découpage ancré (frontmatter.lire_brut), forme contrôlée. Un YAML cassé, une entrée qui
    n'est pas un dictionnaire, un texte qui n'en est pas un (une ancre YAML qui se déplierait au rendu) : refusés avec
    leur raison, jamais un plantage (sécurisation du 28/11/2026)."""
    try:
        d, _ = frontmatter.lire_brut(Path(CAP), str(CAP), texte=texte)
    except frontmatter.Illisible as e:
        raise Refus(str(e))
    cap = {"projets": d.get("projets") or [], "cap": d.get("cap") or [], "historique": d.get("historique") or []}
    for bloc, entrees in cap.items():
        if not isinstance(entrees, list):
            raise Refus(f"{CAP} : `{bloc}` doit être une liste")
        for k, e in enumerate(entrees, 1):
            if not isinstance(e, dict):
                raise Refus(f"{CAP} : {bloc}[{k}] n'est pas une entrée (clé: valeur)")
            mauvais = [c for c in TEXTES if e.get(c) is not None and not isinstance(e[c], str)]
            if mauvais:
                raise Refus(f"{CAP} : {bloc}[{k}] : {', '.join(mauvais)} doit être un texte")
    return cap


def _jour(v, ou: str) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise Refus(f"{ou} : date {v!r} illisible (AAAA-MM-JJ)")


def valider(cap: dict, t: dict | None = None) -> None:
    """Refuse un cap que la suite ne saurait pas lire : rien n'est deviné, rien n'est réparé en silence."""
    t = t if t is not None else table()
    connues = sous_priorites(t)
    ids = []
    for k, p in enumerate(cap.get("projets") or [], 1):
        ou = f"projets[{k}]"
        pid = str(p.get("id") or "")
        if not ID.fullmatch(pid):
            raise Refus(f"{ou} : id {pid!r} (minuscules, chiffres, tirets)")
        if pid in ids:
            raise Refus(f"{ou} : id {pid!r} en double")
        ids.append(pid)
        if not str(p.get("nom") or "").strip():
            raise Refus(f"{ou} ({pid}) : nom absent")
        if p.get("dit_le") is not None:
            _jour(p["dit_le"], f"{ou}.dit_le")
        if p.get("famille") is not None or p.get("sous") is not None:
            if (p.get("famille"), p.get("sous")) not in connues:
                raise Refus(f"{ou} ({pid}) : famille {p.get('famille')!r} / sous-priorité {p.get('sous')!r} inconnue (modules.yml § boussole)")
        if not isinstance(p.get("skills") or [], list):
            raise Refus(f"{ou} ({pid}) : skills attend une liste")
        if p.get("branche") is not None and not ID.fullmatch(p["branche"]):
            raise Refus(f"{ou} ({pid}) : branche {p['branche']!r} (minuscules, chiffres, tirets)")
        if p.get("boussole") is not None and p["boussole"] not in ("oui", "non"):
            raise Refus(f"{ou} ({pid}) : boussole {p['boussole']!r} (oui · non)")
        arbre.valider_listes(p, f"{ou} ({pid})", Refus)
    parents = {str(p.get("id")): p.get("sous_projet_de") for p in cap.get("projets") or []}
    for pid, parent in parents.items():                   # C-049 : un parent qui existe, jamais une boucle
        vus = {pid}
        while parent is not None:
            if parent not in parents:
                raise Refus(f"projet {pid} : sous_projet_de {parent!r} n'est pas un projet")
            if parent in vus:
                raise Refus(f"projet {pid} : sous_projet_de forme une boucle ({' › '.join(vus)})")
            vus.add(parent)
            parent = parents[parent]
    for k, e in enumerate(cap.get("cap") or [], 1):
        ou = f"cap[{k}]"
        if e.get("projet") not in ids:
            raise Refus(f"{ou} : projet {e.get('projet')!r} inconnu (projets : {', '.join(ids) or 'aucun'})")
        portee = e.get("portee")
        if portee not in PORTEES:
            raise Refus(f"{ou} : portee {portee!r} ({' · '.join(PORTEES)})")
        if portee == "durable":
            if e.get("date") is not None or e.get("moment") is not None:
                raise Refus(f"{ou} : un passage durable n'a ni date ni moment")
        else:
            if e.get("date") is None:
                raise Refus(f"{ou} : portee {portee} exige une date")
            _jour(e["date"], f"{ou}.date")
        if e.get("moment") is not None and (portee != "jour" or e["moment"] not in MOMENTS):
            raise Refus(f"{ou} : moment {e['moment']!r} ({' · '.join(MOMENTS)}, pour une portee « jour » seulement)")
        if e.get("devant") is not None and (e["devant"] not in ids or e["devant"] == e["projet"]):
            raise Refus(f"{ou} : devant {e['devant']!r} doit nommer un autre projet")
        if not str(e.get("pourquoi") or "").strip():
            raise Refus(f"{ou} : pourquoi absent (ses mots)")


def en_vigueur(e: dict, quand: datetime) -> bool:
    """Un passage devant compte-t-il à cet instant ? `jour` : ce jour-là seulement (et jusqu'à midi s'il réserve la
    matinée) ; `jusqu_au` : jusqu'à la date comprise ; `durable` : toujours."""
    if e["portee"] == "durable":
        return True
    d = _jour(e["date"], "cap.date")
    if e["portee"] == "jusqu_au":
        return quand.date() <= d
    return quand.date() == d and not (e.get("moment") == "matin" and quand.time() >= MIDI)


def premiers(racine: Path, quand: datetime | None = None) -> list[dict]:
    """C-068 A6 (17/12) : LE calcul du « premier projet », appelé par le brief d'accueil, la page des canevas et le
    matin — l'ordre durable, les passages devant en vigueur, sans les moyens. [] sans cap ou sur un cap illisible."""
    try:
        cap = lire_cap(racine)
        return ordre_projets(cap, quand or datetime.now()) if cap else []
    except Exception:                                   # l'appelant garde son repli (le brief d'accueil : ses réponses)
        return []


def ordre_projets(cap: dict, quand: datetime) -> list[dict]:
    """Les projets dans l'ordre qui vaut à cet instant : l'ordre durable (la liste), puis chaque passage devant en
    vigueur, du plus large au plus précis (durable, jusqu'à une date, un jour) : le plus précis a le dernier mot.
    Chaque projet rend `raison` : pourquoi il est là où il est (None = son rang durable)."""
    rangs = [dict(p, raison=None) for p in cap.get("projets") or [] if p.get("boussole") != "non"]   # C-049 : un moyen, pas de rang
    poids = {"durable": 0, "jusqu_au": 1, "jour": 2}
    for e in sorted((x for x in cap.get("cap") or [] if en_vigueur(x, quand)), key=lambda x: poids[x["portee"]]):
        k = next((i for i, p in enumerate(rangs) if p["id"] == e["projet"]), None)
        if k is None:
            continue
        p = rangs.pop(k)
        p["raison"] = e
        cible = next((i for i, x in enumerate(rangs) if x["id"] == e.get("devant")), 0)
        rangs.insert(cible, p)
    return rangs


def raison_en_mots(e: dict | None) -> str:
    """Pourquoi ce projet remonte, tel qu'on le lit sur la carte et dans le matin."""
    if e is None:
        return "son rang habituel"
    d = e.get("date")
    if e["portee"] == "jour":
        quoi = "matinée réservée" if e.get("moment") == "matin" else "journée réservée"
    elif e["portee"] == "jusqu_au":
        quoi = f"devant jusqu'au {_jour(d, 'cap.date'):%d/%m}"
    else:
        quoi = "devant, durablement"
    dit = f" (dit le {_jour(e['dit_le'], 'cap.dit_le'):%d/%m})" if e.get("dit_le") else ""
    return f"{quoi}{dit} : « {str(e['pourquoi']).strip()} »"


# ─────────────────────────────── l'ordre du matin (familles, 00-boussole/priorites.md) ───────────────────────────────

def modules_actifs(racine: Path) -> list[str]:
    """Une seule lecture des modules actifs : `modules.actifs` (sécurisation du 28/11/2026, W6)."""
    import modules
    return modules.actifs(racine)


def cles_du_matin(racine: Path) -> list[dict]:
    p = racine / PRIORITES
    return sorted((fiches.lire(p)[0] or {}).get("ordre") or [], key=lambda x: x["rang"]) if p.is_file() else []


FAIT_FOI = ("> 🔢 L'ordre qui fait foi est la liste `ordre:` ci-dessus, écrite par /focus-board ; le texte qui suit "
            "l'explique, il ne la recopie pas.")


def _priorites_reordonnees(racine: Path, cles: list[str], t: dict, jour: date) -> str:
    """Le texte de `priorites.md` avec son bloc `ordre:` dans le nouvel ordre : mêmes titres, mêmes sources, rangs
    refaits. Une clé nouvelle vient de `modules.yml § priorites` si son module est actif ; une clé oubliée est refusée
    (l'ordre se donne complet, on ne retire pas une priorité par omission)."""
    p = racine / PRIORITES
    if not p.is_file():
        raise Refus(f"{PRIORITES} absent : l'ordre du matin ne se crée pas ici (`init`)")
    actuelles = {o["cle"]: o for o in cles_du_matin(racine)}
    if len(set(cles)) != len(cles):
        raise Refus("cles : une clé en double")
    oubliees = [c for c in actuelles if c not in cles]
    if oubliees:
        raise Refus(f"cles : l'ordre se donne complet, il manque {', '.join(oubliees)}")
    actifs, lignes, titres = modules_actifs(racine), [], []
    for rang, cle in enumerate(cles, 1):
        o = actuelles.get(cle)
        if o is None:
            cat = (t.get("priorites") or {}).get(cle)
            if cat is None:
                raise Refus(f"cles : priorité {cle!r} inconnue (connues : {', '.join(t.get('priorites') or {})})")
            if actifs and cat["module"] not in actifs:
                raise Refus(f"cles : la priorité {cle} demande le module {cat['module']}, inactif")
            o = {"cle": cle, "titre": cat["titre"], "sources": list(cat["sources"])}
        titres.append(str(o["titre"]))
        lignes.append(f"  - {{rang: {rang}, cle: {cle}, titre: {json.dumps(str(o['titre']), ensure_ascii=False)}, "
                      f"sources: [{', '.join(o.get('sources') or [])}]}}")
    texte = p.read_text(encoding="utf-8")
    try:
        fin = frontmatter.fin_du_bloc(texte, str(PRIORITES))
    except frontmatter.Illisible as e:
        raise Refus(str(e))
    tete, corps = texte[:fin], texte[fin:]
    tete, n = re.subn(r"(?ms)^ordre:\n.*?(?=^\S|\Z)", "ordre:\n" + "\n".join(lignes) + "\n", tete + "\n", count=1)
    if n != 1:
        raise Refus(f"{PRIORITES} : bloc `ordre:` introuvable dans le frontmatter")
    tete = re.sub(r"(?m)^maj: .*$", f"maj: {jour.isoformat()}", tete.rstrip("\n"), count=1)
    liste = "\n".join(f"{k}. **{x}**" for k, x in enumerate(titres, 1))
    n = 0                                             # une liste dont une ligne est commentée ne se réécrit pas du tout
    if not re.search(r"(?m)^\d+\. \*\*.*\*\*\S.*$|^\d+\. \*\*.*\*\* +\S.*$", corps):
        corps, n = re.subn(r"(?m)(^\d+\. \*\*[^\n]*\*\*$\n?)+", liste + "\n", corps, count=1)   # ligne entière (17/12)
    if n == 0 and FAIT_FOI not in corps:              # C-068 A3 (17/12) : une liste commentée ne se réécrit pas ; elle cite
        corps = re.sub(r"(?m)^(# .*\n)", lambda m: m.group(1) + "\n" + FAIT_FOI + "\n", corps, count=1) \
            if re.search(r"(?m)^# ", corps) else FAIT_FOI + "\n\n" + corps.lstrip("\n")
    return tete + corps


# ─────────────────────────────── ce qui est à lui : ses skills, commandes et agents personnels ───────────────────────────────

def perso_du_registre(racine: Path) -> list[dict]:
    """Ce que l'utilisateur a déjà déclaré dans sa zone personnelle (`config/perso.yml`, tenu par socle/perso.py) :
    `{nom, type, quoi}`. La boussole RÉUTILISE ce registre : aucune question de classement, ni à l'installation ni
    après (28/11/2026). Un registre illisible ne rend rien : c'est `perso` et `doctor` qui le disent."""
    import perso
    try:
        entrees = perso.lire(racine)
    except perso.Refus:
        return []
    out = []
    for e in entrees:
        try:
            t, nom = perso.forme(str(e["chemin"]))
        except perso.Refus:
            continue
        out.append({"nom": nom, "type": t, "quoi": str(e.get("quoi") or "").strip()})
    return out


def favoris(racine: Path, quand: datetime) -> dict:
    """Ce que l'assistant préfère en ce moment : pour le projet en tête, ce que la table nomme et ce qui est à
    l'utilisateur pour ce projet ; et ce qu'il possède sans l'avoir encore rattaché (à proposer s'il sert l'action)."""
    c = carte(racine, quand)
    registre = perso_du_registre(racine)
    lies = {s for p in c["projets"] for s in p["skills"]}
    return {"projets": [{"id": p["id"], "nom": p["nom"], "commandes": p["sert"].get("commandes") or [],
                         "agents": p["sert"].get("agents") or [],
                         "a_lui": [x for x in registre if x["nom"] in p["skills"]]} for p in c["projets"]],
            "a_proposer": [x for x in registre if x["nom"] not in lies]}


# ─────────────────────────────── la carte ───────────────────────────────

def lire_etat(racine: Path) -> dict | None:
    p = racine / ETAT
    return tracking.read_json(p) if p.is_file() else None


def prochain_geste(etat: dict | None, pid: str) -> dict | None:
    """Le prochain geste d'un projet : son action ouverte et non bloquée la plus pressée (priorité, puis date de revue)."""
    if not etat:
        return None
    ouvertes = [a for a in etat.get("actions") or [] if a.get("project_id") == pid and a.get("status") not in tracking.TERMINAL
                and a.get("status") != "bloquee" and not tracking.unresolved(a, etat)]
    if not ouvertes:
        return None
    a = min(ouvertes, key=lambda a: (a.get("priority", 50), (a.get("review") or {}).get("date") or "9999", a["id"]))
    return {"id": a["id"], "texte": str(a.get("next_step") or a.get("title") or "").strip(), "revue": (a.get("review") or {}).get("date")}


def carte(racine: Path, quand: datetime, cap: dict | None = None, etat: dict | None = None) -> dict:
    if cap is None:
        cap = lire_cap(racine)
        if cap is not None:
            valider(cap)                                  # un cap édité à la main : refusé avec sa raison (28/11, W3)
    etat = etat if etat is not None else lire_etat(racine)
    t = table()
    connues, actifs = sous_priorites(t), modules_actifs(racine)
    projets = []
    for rang, p in enumerate(ordre_projets(cap, quand) if cap else [], 1):
        sp = connues.get((p.get("famille"), p.get("sous")))
        geste = prochain_geste(etat, p["id"])
        projets.append({
            "rang": rang, "id": p["id"], "nom": p["nom"], "pourquoi": raison_en_mots(p["raison"]),
            "remonte": p["raison"] is not None, "geste": geste["texte"] if geste else None,
            "action": geste["id"] if geste else None, "description": bool(str(p.get("description") or "").strip()),
            "famille": ((t["boussole"]["familles"][p["famille"]]["titre"] + " › " + sp["titre"]) if sp else None),
            "outillee": outillee(sp) if sp else None, "sert": (sp or {}).get("sert") or {},
            "modules_manquants": [m for m in (sp or {}).get("modules") or [] if actifs and m not in actifs],
            "skills": list(p.get("skills") or [])})
    faits = [x for p in projets for x in (p["description"], p["geste"] is not None, not p["modules_manquants"])]
    connus, hors = {p.get("id") for p in (cap or {}).get("projets") or []}, {}
    for x in (etat or {}).get("actions") or []:       # C-068 A2 (17/12) : un second registre, proposé, jamais refusé
        if cap and x.get("status") not in tracking.TERMINAL and x.get("project_id") not in connus:
            k = str(x.get("project_id") or "sans projet")
            hors[k] = hors.get(k, 0) + 1
    return {"quand": quand.isoformat(timespec="minutes"), "cap": cap is not None, "projets": projets, "hors": hors,
            "matin": [{"rang": o["rang"], "titre": o["titre"], "sans_source": not o.get("sources"),   # C-068 A8
                       "inconnue": o.get("cle") not in (t.get("priorites") or {})} for o in cles_du_matin(racine)],
            "complet": {"n": sum(bool(x) for x in faits), "m": len(faits)}}


def _date_en_mots(quand: datetime) -> str:
    return f"{JOURS[quand.weekday()]} {quand.day} {MOIS[quand.month - 1]} {quand.year}, {quand:%H:%M}"


DEPARTAGE = ("🔀 Le rang d'un projet départage seulement : le matin trie d'abord ce qui passe devant, les échéances "
             "proches, puis les familles du matin ; entre deux actions d'une même famille, le projet le mieux classé "
             "passe le premier. Pour peser sur ta journée : un passage devant (un jour, jusqu'à une date, durablement).")


def ecran_carte(c: dict, detail: bool = False) -> str:
    quand = datetime.fromisoformat(c["quand"])
    l = [f"🧭 FOCUS — {_date_en_mots(quand)}"]
    if not c["projets"]:
        l.append("Aucun projet nommé pour l'instant : dis-moi ce qui compte pour toi, une phrase suffit.")
    for p in c["projets"]:
        l.append(f"{p['rang']}. {p['nom']} — {p['pourquoi']}")
        l.append(f"   ➜ prochain geste : {p['geste'] or A_DIRE}")
        if detail:
            l.append("   · " + (p["famille"] or "famille : non dite")
                     + (f" ({PAS_OUTILLEE})" if p["outillee"] is False else ""))
            sert = [f"/{x}" for x in p["sert"].get("commandes") or []] + list(p["sert"].get("agents") or []) + p["skills"]
            if sert:
                l.append("   · ce qui le sert : " + " · ".join(sert))
            if p["modules_manquants"]:
                l.append("   · à activer : " + ", ".join(p["modules_manquants"]))
            if not p["description"]:
                l.append("   · sa description manque (tes mots)")
    if c["projets"]:                                  # C-068 A1 (17/12) : il croyait que classer pesait sur sa journée
        l.append(DEPARTAGE)
    if c.get("hors"):
        l.append("🧩 Hors du focus : " + " · ".join(f"{k} ({n} action(s) ouverte(s))" for k, n in sorted(c["hors"].items()))
                 + " — à classer (un projet de plus) ou à rattacher à un projet classé ; je te propose, tu choisis.")
    if c["matin"]:
        l.append("📐 Ordre du matin (familles) : " + " · ".join(f"{o['rang']}. {o['titre']}" for o in c["matin"]))
    if detail and (sans := [o["titre"] for o in c["matin"] if o.get("sans_source")]):
        l.append("⚠️ Famille(s) du matin sans source (elles n'amènent rien au matin, elles se lisent) : " + " · ".join(sans))
    if detail and (inc := [o["titre"] for o in c["matin"] if o.get("inconnue")]):
        l.append("⚠️ Famille(s) au nom inconnu du moteur (ses sources ne s'y ajoutent pas) : " + " · ".join(inc))
    if detail and c["projets"]:
        l.append(f"📊 Renseigné : {c['complet']['n']}/{c['complet']['m']} (description, prochain geste, modules actifs — par projet)")
    elif c["projets"]:
        l.append("ℹ️ Les familles, ce qui sert chaque projet et ce qui manque : demande le détail.")
    return "\n".join(l)


# ─────────────────────────────── la seule écriture ───────────────────────────────

def rendre_cap(cap: dict) -> str:
    fm = {"type": "boussole-cap", "resume": "Les projets de l'utilisateur dans son ordre, et ce qui passe devant",
          "projets": cap["projets"], "cap": cap["cap"]} | ({"historique": cap["historique"]} if cap.get("historique") else {})
    corps = ["# Le cap", "", "> Écrit par `boussole --issues` (depuis /focus-board ou /weekly-routine). Ne pas éditer : dis-le, c'est rangé.", ""]
    corps += [f"{k}. **{p['nom']}**" + (f" — {str(p['description']).strip()}" if str(p.get("description") or "").strip() else "")
              + (f" · rythme : {str(p['rythme']).strip()}" if str(p.get("rythme") or "").strip() else "")
              for k, p in enumerate(cap["projets"], 1)]
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + "---\n" + "\n".join(corps) + "\n"


def _meme_passage(a: dict, b: dict) -> bool:
    return (a.get("projet"), a.get("portee"), str(a.get("date") or "")) == (b.get("projet"), b.get("portee"), str(b.get("date") or ""))


def poser_passage(cap: dict, brut: dict, quand: datetime, t: dict) -> str:
    """Un passage devant, posé dans le cap (en place) ; rend sa ligne d'historique. La seule traduction, partagée par
    /focus-board, /weekly-routine et l'installation (28/11, S7 : `init` rangeait un durable dans `cap:`, une seconde vérité) :
    un passage durable EST un changement de l'ordre durable ; une date passée, ou une matinée déjà passée, est refusée."""
    jour = quand.date()
    e = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in brut.items() if v is not None}
    e["dit_le"] = jour.isoformat()
    valider({"projets": cap["projets"], "cap": [e]}, t)
    par_id = {p["id"]: p for p in cap["projets"]}
    if e["portee"] != "durable":
        d = _jour(e["date"], "passages.date")
        if d < jour or (d == jour and e.get("moment") == "matin" and quand.time() >= MIDI):
            raise Refus(f"passage {e['projet']} : {'la matinée' if d == jour else 'la date'} {e['date']} est passée")
    if e["portee"] == "durable":
        p = par_id[e["projet"]]
        cap["projets"].remove(p)
        cap["projets"].insert(next((i for i, x in enumerate(cap["projets"]) if x["id"] == e.get("devant")), 0), p)
    else:
        cap["cap"] = [x for x in cap["cap"] if not _meme_passage(x, e)] + [e]
    return (f"{par_id[e['projet']]['nom']} — {raison_en_mots(e)}"
            + (f" (devant {par_id[e['devant']]['nom']})" if e.get("devant") else ""))


def preparer(racine: Path, donnees: dict, quand: datetime, par: str = "boussole") -> dict:
    """Tout contrôler avant d'écrire. Rend `{ecritures: {chemin: texte}, etat: candidat ou None, lignes: […],
    avant: carte, apres: carte}`. Le moindre refus = rien n'est écrit. Ne prend pas le verrou : `poser` l'attend pris."""
    jour, t = quand.date(), table()
    cap = copy.deepcopy(lire_cap(racine) or {"projets": [], "cap": [], "historique": []})
    etat0 = lire_etat(racine)
    etat = copy.deepcopy(etat0)
    avant = carte(racine, quand, copy.deepcopy(cap), etat0)
    lignes: list[str] = []
    par_id = {p["id"]: p for p in cap["projets"]}

    for brut in donnees.get("projets") or []:
        pid = str(brut.get("id") or "")
        champs = {k: brut[k] for k in ("nom", "description", "rythme", "famille", "sous", "skills", "branche", "sous_projet_de",
                                       "boussole", "maison", *arbre.LISTES) if brut.get(k) is not None}
        arbre.maison_valide(racine, champs.get("maison"), Refus)      # v0.1.7 : où il vit (C-050, C-052 R8)
        if champs.get("branche") is not None and champs["branche"] not in branches(racine):
            raise Refus(f"projet {pid!r} : branche {champs['branche']!r} inconnue ({' · '.join(branches(racine))} ; "
                        "une de plus : config/branches.yml)")
        if pid in par_id:
            if champs:
                par_id[pid].update(champs)
                lignes.append(f"{par_id[pid]['nom']} : {', '.join(champs)} mis à jour")
                if "nom" in champs and etat is not None:  # un seul nom : le suivi suit le cap (28/11, W3)
                    for x in etat["projects"]:
                        if x["id"] == pid:
                            x["name"] = str(champs["nom"])
        else:
            if brut.get("contexte") not in CONTEXTES:
                raise Refus(f"projet {pid!r} : contexte attendu ({' · '.join(CONTEXTES)})")
            p = {"id": pid, **champs, "dit_le": jour.isoformat()}
            cap["projets"].append(p)
            par_id[pid] = p
            lignes.append(f"nouveau projet : {p.get('nom') or pid}")
        if etat is not None and brut.get("contexte") and pid not in {x["id"] for x in etat["projects"]}:
            etat["projects"].append({"id": pid, "name": str(par_id[pid].get("nom") or pid), "context": brut["contexte"]})

    for pid in donnees.get("retirer_projets") or []:      # C-059 : il quitte la boussole, ce qui en dépend est montré
        lignes += arbre.retirer(cap, str(pid), racine, etat, Refus)
        par_id.pop(str(pid), None)
    deplacements = []
    for pid in donnees.get("clore_projets") or []:        # v0.1.7 : clore = retirer + ranger sa maison dans `_archive/`
        l, d = arbre.clore(cap, str(pid), racine, jour, etat, Refus)
        lignes, deplacements, _ = lignes + l, deplacements + ([d] if d else []), par_id.pop(str(pid), None)

    if donnees.get("ordre") is not None:
        voulu = [str(x) for x in donnees["ordre"]]
        if sorted(voulu) != sorted(par_id):
            raise Refus(f"ordre : il se donne complet ({', '.join(par_id)}), reçu {', '.join(voulu)}")
        cap["projets"] = [par_id[x] for x in voulu]
        lignes.append("ordre durable : " + " › ".join(par_id[x]["nom"] for x in voulu))

    for r in donnees.get("retirer") or []:
        restent = [e for e in cap["cap"] if not _meme_passage(e, r)]
        if len(restent) == len(cap["cap"]):
            raise Refus(f"retirer : aucun passage {r.get('projet')} / {r.get('portee')} / {r.get('date')}")
        cap["cap"] = restent
        lignes.append(f"passage retiré : {r.get('projet')} ({r.get('portee')} {r.get('date') or ''})".replace(" )", ")"))

    for brut in donnees.get("passages") or []:
        lignes.append(poser_passage(cap, brut, quand, t))

    connus = {x["nom"] for x in perso_du_registre(racine)}
    for brut in donnees.get("projets") or []:             # un skill rattaché à un projet est un skill qu'il a déclaré
        inconnus = [s for s in brut.get("skills") or [] if s not in connus]
        if inconnus:
            raise Refus(f"projet {brut.get('id')} : {', '.join(inconnus)} absent de sa zone personnelle (config/perso.yml)")
    cap["cap"] = [e for e in cap["cap"] if e["portee"] == "durable" or _jour(e["date"], "cap.date") >= jour]   # le périmé s'en va
    ecritures: dict[Path, str] = {}
    if donnees.get("cles") is not None:
        ecritures[PRIORITES] = _priorites_reordonnees(racine, [str(x) for x in donnees["cles"]], t, jour)
        lignes.append("ordre du matin : " + " › ".join(str(x) for x in donnees["cles"]))
    if donnees.get("retirer_branches"):                   # C-077 E4 : une branche du modèle qu'il n'utilise pas
        ecritures[arbre.BRANCHES], dit = arbre.retirer_branches(racine, [str(x) for x in donnees["retirer_branches"]],
                                                                branches(racine), cap, Refus)
        lignes += dit
    if not lignes:
        raise Refus("rien à changer : ni projet, ni ordre, ni passage, ni cles, ni projet retiré")
    valider(cap, t)
    ecritures.update(hist.ecritures(racine, cap["historique"], [{"date": jour.isoformat(), "par": par, "quoi": x}
                                                                for x in lignes]))     # C-066 C : un fichier par mois
    cap["historique"] = []
    ecritures[CAP] = rendre_cap(cap)
    relu = _cap_du_texte(ecritures[CAP])              # aller-retour : ce qui s'écrit se relit à l'identique
    if relu != {k: cap[k] for k in ("projets", "cap", "historique")}:
        raise Refus(f"{CAP} : le texte rendu ne se relit pas à l'identique, rien n'est écrit")
    if etat is not None and etat != etat0:
        erreurs = [x for x in tracking.check(etat, racine, views=False) if not x.startswith("Note non indexée :")]
        if erreurs:
            raise Refus("suivi refusé : " + " · ".join(erreurs))
    return {"ecritures": ecritures, "etat": etat if etat != etat0 else None, "lignes": lignes, "avant": avant, "deplacements": deplacements,
            "apres": carte(racine, quand, cap, etat)}


def poser(racine: Path, plan: dict, quand: datetime) -> list[str]:
    """Écrit ce que `preparer` a rendu. Le verrou d'écriture est pris par l'appelant (`appliquer`, ou /weekly-routine)."""
    for src, dst in plan.get("deplacements") or []:   # la maison d'un projet clos d'abord : un refus du disque n'écrit rien
        (racine / dst).parent.mkdir(parents=True, exist_ok=True)
        os.rename(racine / src, racine / dst)
    for rel, texte in plan["ecritures"].items():
        tracking.atomic_write(racine / rel, texte)
    if plan["etat"] is not None:
        tracking.save(racine, plan["etat"], quand.date())
    return sorted(str(x) for x in plan["ecritures"])


def appliquer(racine: Path, donnees: dict, quand: datetime, par: str = "boussole") -> dict:
    with tracking.writer(racine):
        plan = preparer(racine, donnees, quand, par)
        plan["ecrits"] = poser(racine, plan, quand)
    return plan


def avant_apres(plan: dict) -> str:
    def lignes(c):
        return [f"  {p['rang']}. {p['nom']} — {p['pourquoi']}" for p in c["projets"]] or ["  (aucun projet)"]
    return "\n".join(["AVANT", *lignes(plan["avant"]), "APRÈS", *lignes(plan["apres"]), "CE QUI CHANGE",
                      *[f"  · {x}" for x in plan["lignes"]]])


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done boussole` : (blocages, réserves, chiffres). Le cap se relit, et chaque projet y a ses mots et un geste."""
    try:
        cap = lire_cap(racine)
        if cap is not None:
            valider(cap)
    except Refus as e:
        return [f"CAP        {e}"], [], {}
    c = carte(racine, datetime.combine(aujourd, time(9)), cap)
    reserves = [f"{p['nom']} : prochain geste à dire" for p in c["projets"] if not p["geste"]]
    return [], reserves, {"projets": len(c["projets"]), "renseigné": f"{c['complet']['n']}/{c['complet']['m']}"}


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["carte", "favoris", "noms-courts", "arbre"], default="carte")
    p.add_argument("--detail", action="store_true")
    p.add_argument("--issues", type=Path)
    p.add_argument("--aide-issues", action="store_true")
    p.add_argument("--par", default="boussole", choices=["boussole", "hebdo", "installer"])
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--quand", help="AAAA-MM-JJTHH:MM (tests)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if a.aide_issues:
        print(AIDE_ISSUES)
        return 0
    import instance
    racine = (a.racine or instance.racine()).resolve()
    quand = datetime.fromisoformat(a.quand) if a.quand else datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None)
    try:
        if a.issues:
            donnees = yaml.safe_load(a.issues.read_text(encoding="utf-8")) or {}
            if donnees.get("issue") not in ISSUES:
                raise Refus(f"issue attendue ({' · '.join(ISSUES)})")
            if donnees["issue"] == "refuser":
                print(avant_apres(preparer(racine, donnees, quand, a.par)))
                print("↩️ refusé : rien n'est écrit")
                return 0
            plan = appliquer(racine, donnees, quand, a.par)
            print(avant_apres(plan))
            print("✅ écrit : " + " · ".join(plan["ecrits"]))
            return 0
        if a.action == "arbre":                             # C-059 : branche → savoir → projet, jamais à plat
            print(arbre.ecran_arbre(lire_cap(racine) or {}, branches(racine)))
            return 0
        if a.action == "noms-courts":                       # C-049 : la migration des noms préfixés, proposée
            props = noms_courts(lire_cap(racine) or {}, racine)
            if not props:
                print("✅ aucun nom préfixé (« … › … ») : rien à migrer")
                return 0
            print("\n".join(f"- {x['avant']}  →  {x['nom']}" + (f" · branche {x['branche']}" if "branche" in x else "")
                            + (f" · sous {x['sous_projet_de']}" if "sous_projet_de" in x else "") for x in props))
            print("→ montre-le avant → après ; sur son oui, ce fichier (complété de ce qui manque) par `boussole --issues` :\n"
                  + yaml.safe_dump({"issue": "appliquer", "projets": [{k: v for k, v in x.items() if k != "avant"} for x in props]},
                                   allow_unicode=True, sort_keys=False))
            return 0
        if a.action == "favoris":
            print(json.dumps(favoris(racine, quand), ensure_ascii=False, indent=1))
            return 0
        c = carte(racine, quand)
        print(json.dumps(c, ensure_ascii=False, indent=1) if a.json else ecran_carte(c, a.detail))
    except (Refus, fiches.Refus, tracking.Invalid) as e:
        print(f"⛔ rien n'est écrit : {e}" if a.issues else f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
