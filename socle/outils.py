#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo outils` — les outils externes : ce qu'on sait d'eux, daté, avant de s'en servir.

Un service qui sort de Claude ou de Codex (voix de synthèse, générateur d'images, moteur de rendu…) ne s'utilise
qu'après une carte qui compare les outils de sa thématique. Ce que l'assistant sait d'un outil est DATÉ (`vu_le`) et
périmé après `veille_jours` (config/outils.yml) : une information périmée est marquée « à revoir », jamais présentée
comme actuelle. Module autonome : il ne dépend d'aucun autre module (extractible en paquet).

  solo outils                         le registre par thématique : ce qui est connu, ce qui est à revoir ; sans LLM
  solo outils choisir <thématique> [--intention initier|cout|capitaliser]
                                      la carte 🧰 OUTILS : 3 outils au plus, classés selon l'intention ; sans LLM
  solo outils liste --pour <commande> la carte de chaque thématique dont la commande se sert (`usages` de la loi)
  solo outils veille                  les thématiques en usage dont la veille est due (dernier passage de plus de
                                      `veille_jours`, ou un outil engagé au relevé périmé) ; sans LLM
  solo outils veille --faite <thématique> --constat "…"
                                      note le passage au journal ; refusé tant qu'un outil engagé reste à revoir
  solo outils mesure --file f.yml     note une ou des mesures d'usage (outil, unités, coût, note) au journal
  solo outils mesures                 l'agrégat par thématique et par outil : usages, unités, coût, note moyenne
  solo outils compte ouvrir|fermer <id> [--fait]
                                      les gestes jusqu'au bouton (l'utilisateur clique) ; `--fait`, après SON geste,
                                      note le compte ouvert ou fermé
  solo outils --resume                la ligne de /morning-routine : rien quand aucune veille n'est due
  solo outils noter --file f.yml      la session propose une fiche, l'utilisateur dit oui : elle est écrite
                                      (`outils/<id>.md`, remplace la graine du même id) ; un refus n'écrit rien
  solo done outils                    refuse une fiche mal formée

Formats : `--aide-noter`, `--aide-mesure`. Aucun compte n'est ouvert, aucun achat n'est fait : l'utilisateur clique.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RESSOURCES = ROOT / "templates"                # la loi et ses graines ; dans un paquet, celles qu'il embarque
sys.path.insert(0, str(ROOT / "socle"))
import cles  # noqa: E402
import frontmatter  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

DOSSIER = "outils"
ACCES = {"interne": "dans le LLM (Claude, Codex…)", "local": "sur la machine, sans compte", "cli": "ligne de commande",
         "mcp": "serveur MCP", "api": "API avec une clé", "app": "application ou site"}
PLANS = ("gratuit", "essai", "payant", "inconnu")
STATUTS = ("repere", "a_l_essai", "retenu", "ecarte", "ferme")
COMPTES = ("aucun", "ouvert", "ferme")
HORS_JEU = ("ecarte", "ferme")              # jamais proposés sur une carte
RANG_PLAN = {"initier": ("gratuit", "essai", "inconnu", "payant"), "cout": ("gratuit", "essai", "payant", "inconnu")}
RANG_STATUT = ("retenu", "a_l_essai", "repere")
ENGAGES = ("a_l_essai", "retenu")             # un outil dont on se sert : son relevé périmé rend la veille due
JOURNAL = "journal/outils/veille.md"
MESURES = "journal/outils/mesures.jsonl"
CLE = re.compile(r"\b(?:sk|pk|rk|xi|key|api|tok)[-_][A-Za-z0-9_-]{12,}"       # sk-…, xi_…, api_…
                 r"|(?<![A-Za-z0-9])[A-Za-z]{2,5}_[A-Za-z0-9]{30,}"             # jeton GitHub, GitLab… (après un _ aussi)
                 r"|\b[A-Za-z0-9]{32,}\b"                                       # un long jeton hexadécimal ou alphanumérique
                 r"|(?=[A-Za-z0-9+/]{40,})(?=[^\s]*\d)(?=[^\s]*[A-Z])[A-Za-z0-9+/]{40,}={0,2}")   # du base64
SANS_CLE = ("source", "licence")              # une adresse de page : seule sa partie ?requête est lue (une clé s'y cache)
ENTETE_JOURNAL = "# Veille des outils\n\n| Date | Thématique | Constat |\n|---|---|---|\n"
REQUIS = ("id", "nom", "thematique", "acces", "plan", "vu_le")
DONNEES = ("donnees_envoyees", "localisation", "conservation", "entrainement")   # ce qui part chez le fournisseur (Lex, 20/11)
CHAMPS = REQUIS + ("limites", "cout", "cout_unitaire", "unite_cout", "licence", "demande", "source", "statut", "compte", "note",
                   "cle_env") + DONNEES
EXTERNES = ("cli", "mcp", "api", "app")         # des accès qui peuvent envoyer des données hors de la machine
AIDE_MESURE = """Fichier YAML : une liste, une entrée par usage (écrite par la commande qui s'est servie de l'outil).

- outil: elevenlabs              # l'id d'un outil connu (`solo outils`)
  commande: video                # la commande qui s'en est servie
  unites: 412                    # ce qui a été consommé…
  unite: caracteres              # …dans quelle unité (caracteres, secondes, images, minutes…)
  cout: 0                        # en euros, 0 sur un plan gratuit
  note: 4                        # facultatif : la qualité, de 1 à 5, dite par l'utilisateur
  detail: "voix de la vidéo note-tout"   # jamais le nom d'un tiers
"""
AIDE_NOTER = """Fichier YAML : une liste, une entrée par outil (une entrée dont l'id existe remplace sa fiche).

- id: elevenlabs                 # identifiant stable, minuscules
  nom: ElevenLabs
  thematique: voix               # une des thématiques de config/outils.yml
  acces: api                     # interne · local · cli · mcp · api · app
  plan: gratuit                  # gratuit · essai · payant · inconnu
  limites: "ce que le plan gratuit permet, dit comme la source le dit"
  cout: "le prix au-delà, avec son unité"
  cout_unitaire: 0.003           # facultatif : le prix chiffré d'une unité, en euros (pour estimer avant de générer)
  unite_cout: image              # l'unité de ce prix
  vu_le: 2026-11-20              # la date du relevé : requise, jamais dans le futur
  source: "https://… (la page lue)"
  statut: repere                 # repere · a_l_essai · retenu · ecarte · ferme
  compte: aucun                  # aucun · ouvert · ferme
  cle_env: ELEVENLABS_API_KEY    # facultatif : le nom de la variable de sa clé (la valeur, jamais ici)
  donnees_envoyees: "le texte du script"   # facultatif, relevé par la veille : ce qui part chez le fournisseur…
  localisation: "UE · US (garantie : …)"   # …où c'est hébergé et traité
  conservation: "30 jours"                 # …combien de temps c'est gardé
  entrainement: "non · oui · opt-out"      # …s'il entraîne ses modèles avec
"""


class Refus(Exception):
    pass


def _jour(v) -> str:
    return v.isoformat() if isinstance(v, date) else str(v or "")


def loi(racine: Path) -> dict:
    """config/outils.yml de l'instance ; à défaut, celle du moteur (une instance qui n'a pas encore le module)."""
    return frontmatter.loi(racine, "outils", RESSOURCES)


def lire(p: Path) -> tuple[dict, str]:
    try:
        return frontmatter.lire(p)
    except frontmatter.Illisible as e:
        raise Refus(str(e))


rendre = frontmatter.rendre


def ressemble_cle(v, adresse: bool = False) -> bool:
    """Une valeur, à toute profondeur (listes, dictionnaires), qui ressemble à une clé d'API. Une adresse de page
    n'est lue que dans sa requête et son fragment : son chemin peut porter un long identifiant sans être une clé."""
    if isinstance(v, dict):
        return any(ressemble_cle(x, adresse) for x in v.values())
    if isinstance(v, (list, tuple)):
        return any(ressemble_cle(x, adresse) for x in v)
    if not isinstance(v, str):
        return False
    if adresse and re.match(r"https?://", v):
        u = urllib.parse.urlsplit(v)
        return bool(CLE.search(u.query) or CLE.search(u.fragment) or re.search(r"(?i)(?:key|token|secret)=", u.query))
    return bool(CLE.search(v))


def erreurs(o: dict, thematiques, aujourd: date) -> list[str]:
    if o.get("illisible"):
        return [f"fiche illisible : {o['illisible']}"]
    out = [f"`{k}` requis" for k in REQUIS if not str(o.get(k) or "").strip()]
    if o.get("id") and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(o["id"])):
        out.append(f"`id` {o['id']!r} : minuscules, chiffres et tirets")
    if o.get("thematique") and o["thematique"] not in thematiques:
        out.append(f"`thematique` {o['thematique']!r} inconnue ({' · '.join(thematiques)})")
    for cle, vocab in (("acces", tuple(ACCES)), ("plan", PLANS), ("statut", STATUTS), ("compte", COMPTES)):
        if o.get(cle) and o[cle] not in vocab:
            out.append(f"`{cle}` {o[cle]!r} hors vocabulaire ({' · '.join(vocab)})")
    if o.get("vu_le"):
        try:
            if date.fromisoformat(_jour(o["vu_le"])) > aujourd:
                out.append(f"`vu_le` {_jour(o['vu_le'])} est dans le futur")
        except ValueError:
            out.append(f"`vu_le` {o['vu_le']!r} : une date AAAA-MM-JJ")
    cu = o.get("cout_unitaire")
    if cu is not None and (isinstance(cu, bool) or not isinstance(cu, (int, float)) or cu < 0):
        out.append(f"`cout_unitaire` {cu!r} : un nombre en euros, par `unite_cout`")
    elif cu == 0 and o.get("plan") in ("payant", "essai"):
        out.append(f"`cout_unitaire` 0 sur un plan {o['plan']} : un prix à relever, jamais 0 par défaut")
    if o.get("cle_env") is not None and not cles.NOM.fullmatch(str(o["cle_env"])):
        out.append(f"`cle_env` {o['cle_env']!r} : le NOM de la variable (majuscules, chiffres, _), jamais la clé")
    for k, v in o.items():
        if ressemble_cle(v, k in SANS_CLE):
            out.append(f"`{k}` ressemble à une clé d'API : une clé vit dans `.env.local` ou l'environnement, jamais dans une fiche")
    inconnus = sorted(set(o) - set(CHAMPS) - {"origine", "fichier", "maj", "illisible"})   # maj : posé par noter
    if inconnus:
        out.append("champ(s) inconnu(s) : " + ", ".join(inconnus))
    return out


def outils(racine: Path) -> list[dict]:
    """Les graines de la loi, remplacées une à une par les fiches de l'instance (même id)."""
    par_id = {}
    for g in loi(racine).get("graines") or []:
        o = {k: _jour(v) if isinstance(v, date) else v for k, v in g.items()}
        par_id[str(o.get("id"))] = o | {"origine": "graine"}
    d = racine / DOSSIER
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        try:
            fm, _ = lire(p)
        except (Refus, yaml.YAMLError) as e:                 # une fiche cassée se dit (FORMAT), jamais en traceback
            fm = {"id": p.stem, "illisible": str(e).splitlines()[0]}
        ident = str(fm.get("id") or p.stem)
        herite = {"cle_env": par_id[ident]["cle_env"]} if par_id.get(ident, {}).get("cle_env") else {}   # le nom de la clé est
        par_id[ident] = herite | fm | {"origine": "fiche", "fichier": f"{DOSSIER}/{p.name}"}            # un fait du moteur
    return list(par_id.values())


def registre(racine: Path, aujourd: date) -> dict:
    l = loi(racine)
    themes = l.get("thematiques") or {}
    limite = int(l.get("veille_jours") or 30)
    derniers = {}
    for m in mesures(racine):
        derniers[m["outil"]] = max(derniers.get(m["outil"], m["date"]), m["date"])
    lignes = []
    for o in outils(racine):
        e = erreurs(o, themes, aujourd)
        try:
            age = (aujourd - date.fromisoformat(_jour(o.get("vu_le")))).days
        except ValueError:
            age = None
        u = derniers.get(str(o.get("id")))
        lignes.append({**o, "thematique": o.get("thematique") or "", "statut": o.get("statut") or "repere", "compte": o.get("compte") or "aucun",
                       "age": age, "a_revoir": age is None or age < 0 or age > limite or o.get("plan") == "inconnu", "erreurs": e,
                       "utilise_le": u, "utilise": bool(u) and (aujourd - date.fromisoformat(u)).days <= limite})
    return {"thematiques": themes, "veille_jours": limite, "lignes": lignes,
            "a_revoir": sum(1 for x in lignes if x["a_revoir"]), "mal_formees": sum(1 for x in lignes if x["erreurs"])}


def _rang(seq, v) -> int:
    return seq.index(v) if v in seq else len(seq)


def choisir(racine: Path, thematique: str, intention: str, aujourd: date) -> dict:
    """La carte d'une thématique. initier : rester chez soi (accès local d'abord), sans dépense ; cout : le plan le
    moins cher d'abord ; capitaliser : ce qui a déjà fait ses preuves (retenu, puis à l'essai). Un relevé périmé passe
    après un relevé frais à rang égal, et la carte le dit : on ne choisit pas sur une information périmée."""
    l = loi(racine)
    if thematique not in (l.get("thematiques") or {}):
        raise Refus(f"thématique {thematique!r} inconnue ({' · '.join(l.get('thematiques') or {})})")
    if intention not in (l.get("intentions") or {}):
        raise Refus(f"intention {intention!r} inconnue ({' · '.join(l.get('intentions') or {})})")
    pref = tuple(l.get("preference") or ACCES)
    r = registre(racine, aujourd)
    candidats = [x for x in r["lignes"] if x["thematique"] == thematique and not x["erreurs"] and x["statut"] not in HORS_JEU]
    if intention == "initier":
        cle = lambda x: (_rang(pref, x["acces"]), _rang(RANG_PLAN["initier"], x["plan"]), x["a_revoir"])
    elif intention == "cout":
        cle = lambda x: (_rang(RANG_PLAN["cout"], x["plan"]), x["a_revoir"], _rang(pref, x["acces"]))
    else:                                       # le plus performant : ce qui a fait ses preuves, puis la note mesurée
        notes = {i: o["note"] for outs in agregat(racine).values() for i, o in outs.items()}
        cle = lambda x: (_rang(RANG_STATUT, x["statut"]), -(notes.get(str(x["id"])) or 0), x["a_revoir"], _rang(pref, x["acces"]))
    rangs = sorted(candidats, key=cle)[:3]          # tri stable : à égalité, l'ordre de la loi (graines, puis fiches)
    return {"thematique": thematique, "but": l["thematiques"][thematique], "intention": intention,
            "intention_dite": l["intentions"][intention], "outils": rangs,
            "veille_a_faire": not rangs or rangs[0]["a_revoir"]}


def usages(racine: Path, commande: str) -> list[str]:
    """Les thématiques dont une commande se sert : la loi de l'instance, complétée par celle du moteur (une commande
    arrivée avec une mise à jour du moteur est connue sans réécrire config/outils.yml)."""
    moteur = yaml.safe_load((RESSOURCES / "config/outils.yml").read_text(encoding="utf-8")) or {}
    table = (moteur.get("usages") or {}) | (loi(racine).get("usages") or {})
    return list(table.get(commande) or [])


def carte(c: dict) -> str:
    out = [f"🧰 OUTILS — {c['thematique']} : {c['but']}", f"Intention : {c['intention']} ({c['intention_dite']})"]
    if not c["outils"]:
        return "\n".join(out + ["_aucun outil connu : veille à faire avant de choisir_ (`/outillage`)"]) + "\n"
    out += ["| # | Outil | Accès | Plan | Limites | Coût | Relevé |", "|---|---|---|---|---|---|---|"]
    for i, x in enumerate(c["outils"], 1):
        releve = f"{x.get('vu_le')}{' ⚠️ à revoir' if x['a_revoir'] else ''}"
        out.append(f"| {i} | {x.get('nom')} | {ACCES.get(x['acces'], x['acces'])} | {x.get('plan')} | "
                   f"{x.get('limites') or '—'} | {x.get('cout') or '—'} | {releve} |")
    for x in c["outils"]:
        if x["acces"] in EXTERNES and any(x.get(k) for k in DONNEES):
            out.append(f"📤 {x.get('nom')} : {x.get('donnees_envoyees') or '—'} · hébergement {x.get('localisation') or '—'} · "
                       f"conservation {x.get('conservation') or '—'} · entraînement {x.get('entrainement') or '—'}")
        elif x["acces"] in EXTERNES:
            out.append(f"📤 {x.get('nom')} : données envoyées, hébergement et entraînement inconnus (veille à faire)")
    if c["veille_a_faire"]:
        out.append("⚠️ Le premier outil a un relevé périmé ou jamais fait : veille avant de s'engager (compte, achat).")
    return "\n".join(out) + "\n"


def engage(x: dict) -> bool:
    """On s'en sert : à l'essai, retenu, un compte ouvert, ou un usage mesuré dans la période de veille."""
    return x.get("statut") in ENGAGES or x.get("compte") == "ouvert" or bool(x.get("utilise"))


# ─────────────────────────────── mesures ───────────────────────────────

def mesures(racine: Path) -> list[dict]:
    p = racine / MESURES
    out, illisibles = [], 0
    for ligne in p.read_text(encoding="utf-8").splitlines() if p.is_file() else []:
        try:
            m = json.loads(ligne)
        except json.JSONDecodeError:
            m = None
        try:
            ok = isinstance(m, dict) and bool(m.get("outil")) and bool(date.fromisoformat(str(m.get("date"))))
        except ValueError:
            ok = False
        if ok:
            out.append(m)
        elif ligne.strip():
            illisibles += 1
    ILLISIBLES[str(p)] = illisibles
    return out


ILLISIBLES: dict[str, int] = {}                  # lignes du journal ignorées à la lecture : dites, jamais tues


def mesurer(racine: Path, entrees: list[dict], aujourd: date) -> int:
    """Ajoute des mesures au journal. Tout ou rien ; l'outil doit être connu, la note de 1 à 5."""
    if isinstance(entrees, dict):
        entrees = [entrees]
    if not isinstance(entrees, list) or not entrees:
        raise Refus("une liste de mesures est attendue (`--aide-mesure`)")
    connus = {str(o.get("id")): o for o in outils(racine)}
    lignes = []
    for e in entrees:
        if not isinstance(e, dict):
            raise Refus(f"mesure illisible : {e!r}")
        if str(e.get("outil")) not in connus:
            raise Refus(f"outil {e.get('outil')!r} inconnu : on mesure un outil connu (`solo outils`), noté d'abord")
        if not str(e.get("commande") or "").strip():
            raise Refus("`commande` requise : la commande qui s'est servie de l'outil")
        for k in ("unites", "cout"):
            v = e.get(k, 0)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                raise Refus(f"`{k}` : un nombre positif ou nul")
        if e.get("note") is not None and e["note"] not in (1, 2, 3, 4, 5):
            raise Refus("`note` : de 1 à 5, dite par l'utilisateur")
        if ressemble_cle(e):
            raise Refus("une valeur ressemble à une clé d'API : jamais dans le journal")
        m = {"date": aujourd.isoformat(), "outil": str(e["outil"]), "thematique": connus[str(e["outil"])].get("thematique"),
             "commande": str(e["commande"]), "unites": e.get("unites", 0), "unite": str(e.get("unite") or ""),
             "cout": e.get("cout", 0)}
        for k in ("note", "detail"):
            if e.get(k) is not None:
                m[k] = e[k]
        lignes.append(json.dumps(m, ensure_ascii=False))
    p = racine / MESURES
    with tracking.writer(racine):
        p.parent.mkdir(parents=True, exist_ok=True)
        avant = p.read_text(encoding="utf-8") if p.is_file() else ""
        tracking.atomic_write(p, avant + "".join(x + "\n" for x in lignes))
    return len(lignes)


def agregat(racine: Path) -> dict:
    """Par thématique, puis par outil : usages, unités par unité, coût, note moyenne, dernier usage."""
    out = {}
    for m in mesures(racine):
        o = out.setdefault(m.get("thematique") or "?", {}).setdefault(m["outil"], {
            "usages": 0, "unites": {}, "cout": 0.0, "notes": [], "dernier": m["date"]})
        o["usages"] += 1
        o["unites"][m.get("unite") or "unités"] = o["unites"].get(m.get("unite") or "unités", 0) + (m.get("unites") or 0)
        o["cout"] += float(m.get("cout") or 0)
        if m.get("note"):
            o["notes"].append(m["note"])
        o["dernier"] = max(o["dernier"], m["date"])
    for t in out.values():
        for o in t.values():
            o["note"] = round(sum(o["notes"]) / len(o["notes"]), 1) if o["notes"] else None
            del o["notes"]
    return out


def ecran_mesures(a: dict) -> str:
    out = ["📏 MESURES DES OUTILS", ""]
    if not a:
        return "\n".join(out + ["_aucune mesure : une commande qui se sert d'un outil externe la note à chaque usage_"]) + "\n"
    for t, outs in a.items():
        out += [f"### {t}", "| Outil | Usages | Consommé | Coût | Note | Dernier |", "|---|---|---|---|---|---|"]
        for i, o in outs.items():
            conso = " · ".join(f"{v:g} {u}" for u, v in o["unites"].items())
            out.append(f"| {i} | {o['usages']} | {conso} | {o['cout']:.2f} € | {o['note'] or '—'} | {o['dernier']} |")
        out.append("")
    if sum(ILLISIBLES.values()):
        out.append(f"⚠️ {sum(ILLISIBLES.values())} ligne(s) du journal illisible(s), ignorée(s) : {MESURES}")
    return "\n".join(out).rstrip() + "\n"


# ─────────────────────────────── comptes ───────────────────────────────

def nom_cle(o: dict) -> str:
    """Le nom de la variable de la clé d'un outil : `cle_env` de sa fiche, sinon déduit de son id. Le même partout."""
    return str(o.get("cle_env") or re.sub(r"[^A-Z0-9]+", "_", str(o["id"]).upper()) + "_API_KEY")


def envoi(o: dict, quoi: str) -> str:
    """La ligne dite AVANT tout envoi à un fournisseur : quoi part, où, combien de temps, pour quoi faire."""
    inconnu = "inconnu (veille à faire)"
    return (f"📤 {quoi} part chez {o.get('nom')} — hébergement : {o.get('localisation') or inconnu} · conservation : "
            f"{o.get('conservation') or inconnu} · entraînement sur tes données : {o.get('entrainement') or inconnu}")


def utilisable(o: dict | None, ident: str, commande: str) -> dict:
    """Un outil dont une commande va se servir : connu, en jeu, sa fiche saine (revérifiée à l'usage, jamais crue)."""
    if o is None or o["statut"] in HORS_JEU:
        raise Refus(f"{ident} n'est pas un outil disponible (`{commande}`)")
    if o["erreurs"]:
        raise Refus(f"{ident} : fiche mal formée ({' · '.join(o['erreurs'])}) — corrige-la par `outils noter` avant de t'en servir")
    return o


def gestes_compte(o: dict, sens: str) -> list[str]:
    var = nom_cle(o)
    page = o.get("source") or "la page officielle de l'outil (à relever par la veille)"
    if sens == "ouvrir":
        return [f"Ouvrir {page} — vérifier que le plan relevé ({o.get('plan')}, {o.get('vu_le')}) est toujours celui proposé.",
                "🔧 compte — créer le compte : l'adresse et le mot de passe sont saisis par toi (ou ton gestionnaire de mots de passe).",
                "🔧 cgu — lire et accepter les conditions : c'est ton engagement, pas celui de l'assistant.",
                "Choisir le plan gratuit ou l'essai ; aucune carte bancaire si le plan gratuit n'en demande pas.",
                f"Si une clé d'API est nécessaire : la créer dans le tableau de bord, puis {cles.ou_la_poser(var)}.",
                f"Puis : `outils compte ouvrir {o['id']} --fait`."]
    return ["Exporter ce que tu veux garder (fichiers générés, historique).",
            "Résilier l'abonnement s'il y en a un, et vérifier qu'aucun prélèvement ne reste programmé.",
            f"Supprimer la clé d'API dans le tableau de bord, puis retirer `{var}` de `.env.local` (ou de l'environnement).",
            "🔧 suppression — supprimer le compte : c'est irréversible, c'est ton geste.",
            f"Puis : `outils compte fermer {o['id']} --fait`."]


def compte(racine: Path, sens: str, ident: str, fait: bool, aujourd: date) -> list[str]:
    """Sans `fait` : les gestes, rien n'est écrit. Avec : la fiche dit ce que l'utilisateur a fait."""
    connus = {str(o.get("id")): o for o in outils(racine)}
    if ident not in connus:
        raise Refus(f"outil {ident!r} inconnu (`solo outils`)")
    o = connus[ident]
    if sens == "fermer" and (o.get("compte") or "aucun") != "ouvert":
        raise Refus(f"{ident} : aucun compte ouvert à fermer")
    if sens == "ouvrir" and (o.get("compte") or "aucun") == "ouvert":
        raise Refus(f"{ident} : compte déjà ouvert")
    if not fait:
        return gestes_compte(o, sens)
    champs = {k: o[k] for k in CHAMPS if k in o}
    if sens == "ouvrir":
        champs |= {"compte": "ouvert", "statut": "a_l_essai" if champs.get("statut", "repere") == "repere" else champs["statut"]}
    else:
        champs |= {"compte": "ferme", "statut": "ferme"}
    noter(racine, [champs], aujourd)
    return []


def en_usage(racine: Path, aujourd: date) -> list[str]:
    """Les thématiques suivies : celles des commandes installées dans l'instance, et celles des outils engagés."""
    installees = {p.stem for p in (racine / ".claude/commands").glob("*.md")}
    themes = [t for c in sorted(installees) for t in usages(racine, c)]
    themes += [x["thematique"] for x in registre(racine, aujourd)["lignes"] if engage(x)]
    return list(dict.fromkeys(themes))


def passages(racine: Path) -> dict[str, str]:
    """Le dernier passage de veille par thématique, lu au journal."""
    p = racine / JOURNAL
    out = {}
    for ligne in p.read_text(encoding="utf-8").splitlines() if p.is_file() else []:
        m = re.match(r"\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([a-z_]+)\s*\|", ligne)
        if m:
            out[m.group(2)] = max(out.get(m.group(2), m.group(1)), m.group(1))
    return out


def veille(racine: Path, aujourd: date) -> list[dict]:
    """Par thématique en usage : le dernier passage (au journal, sinon le plus ancien relevé connu, celui du moteur
    compris) et ce qui rend la veille due."""
    r = registre(racine, aujourd)
    faits = passages(racine)
    out = []
    for t in en_usage(racine, aujourd):
        lignes = [x for x in r["lignes"] if x["thematique"] == t and not x["erreurs"]]
        dates = [str(x["vu_le"]) for x in lignes if x.get("vu_le")]
        derniere = faits.get(t) or (min(dates) if dates else None)
        age = (aujourd - date.fromisoformat(derniere)).days if derniere else None
        perimes = [x["id"] for x in lignes if engage(x) and x["a_revoir"]]
        out.append({"thematique": t, "derniere": derniere, "age": age, "perimes": perimes,
                    "due": age is None or age > r["veille_jours"] or bool(perimes)})
    return out


def faite(racine: Path, thematique: str, constat: str, aujourd: date) -> None:
    l = loi(racine)
    if thematique not in (l.get("thematiques") or {}):
        raise Refus(f"thématique {thematique!r} inconnue ({' · '.join(l.get('thematiques') or {})})")
    if not str(constat or "").strip():
        raise Refus("`--constat` requis : ce que la veille a trouvé, même « rien de neuf »")
    if ressemble_cle(str(constat)):
        raise Refus("le constat contient une valeur qui ressemble à une clé d'API : jamais dans le journal")
    restent = [x["id"] for x in registre(racine, aujourd)["lignes"]
               if x["thematique"] == thematique and engage(x) and x["a_revoir"]]
    if restent:
        raise Refus(f"{', '.join(restent)} : outil(s) engagé(s) au relevé périmé — à relever d'abord (`outils noter`)")
    p = racine / JOURNAL
    propre = str(constat).replace("|", "/").replace("\n", " ").strip()
    with tracking.writer(racine):
        p.parent.mkdir(parents=True, exist_ok=True)
        avant = p.read_text(encoding="utf-8") if p.is_file() else ENTETE_JOURNAL
        tracking.atomic_write(p, avant.rstrip("\n") + f"\n| {aujourd.isoformat()} | {thematique} | {propre} |\n")


def resume_matin(v: list[dict]) -> str:
    dues = [x for x in v if x["due"]]
    if not dues:
        return ""
    parts = [x["thematique"] + (f" ({', '.join(x['perimes'])} à relever)" if x["perimes"] else
                                f" ({x['age']} j)" if x["age"] is not None else " (jamais faite)") for x in dues]
    return "🧰 veille des outils due : " + ", ".join(parts) + " → /outillage"


def ecran_veille(v: list[dict], aujourd: date) -> str:
    out = [f"🧰 VEILLE DES OUTILS — {aujourd:%d/%m/%Y}", ""]
    if not v:
        return "\n".join(out + ["_aucune thématique en usage : aucune commande installée ne se sert d'un outil externe_"]) + "\n"
    out += ["| Thématique | Dernier passage | Due | À relever |", "|---|---|---|---|"]
    for x in v:
        quand = (x["derniere"] or "jamais") + (f" ({x['age']} j)" if x["age"] is not None else "")
        out.append(f"| {x['thematique']} | {quand} | {'⚠️ oui' if x['due'] else 'non'} | {', '.join(x['perimes']) or '—'} |")
    out += ["", "Pour chaque thématique due : (1) relever les outils engagés (plan, limites, coût, date) ; (2) chercher ce qui",
            "est apparu — d'abord ce que Claude ou Codex savent faire sans outil externe, puis les plans gratuits ; (3) proposer",
            "AVANT → APRÈS, `outils noter` sur accord ; (4) `outils veille --faite <thématique> --constat \"…\"`."]
    return "\n".join(out) + "\n"


def resume(r: dict) -> str:
    n = len(r["lignes"])
    morceaux = [f"{n} outil(s) connu(s) sur {len({x['thematique'] for x in r['lignes'] if x['thematique']})} thématique(s)"]
    if r["a_revoir"]:
        morceaux.append(f"{r['a_revoir']} à revoir (relevé de plus de {r['veille_jours']} j ou jamais fait)")
    if r["mal_formees"]:
        morceaux.append(f"❌ {r['mal_formees']} fiche(s) mal formée(s)")
    return "🧰 outils : " + " · ".join(morceaux)


def ecran(r: dict, aujourd: date) -> str:
    out = [f"🧰 OUTILS EXTERNES — {aujourd:%d/%m/%Y}", resume(r), ""]
    for t, but in r["thematiques"].items():
        lignes = [x for x in r["lignes"] if x["thematique"] == t]
        out.append(f"### {t} — {but}")
        if not lignes:
            out += ["_aucun outil connu : veille à faire_", ""]
            continue
        out += ["| Outil | Accès | Plan | Limites | Coût | Relevé | Statut |", "|---|---|---|---|---|---|---|"]
        for x in lignes:
            releve = f"{x.get('vu_le')} ({x['age']} j)" if x["age"] is not None else "?"
            out.append(f"| {x.get('nom')} | {x.get('acces')} | {x.get('plan')} | {x.get('limites') or '—'} | "
                       f"{x.get('cout') or '—'} | {releve}{' ⚠️ à revoir' if x['a_revoir'] else ''} | {x['statut']} |")
        out.append("")
    mal = [x for x in r["lignes"] if x["erreurs"]]     # une thématique inconnue y est : elle n'a pas de section
    if mal:
        out.append("### ❌ Fiches mal formées")
        out += [f"- {x.get('id')} ({x.get('fichier') or 'graine'}) : {' · '.join(x['erreurs'])}" for x in mal]
    return "\n".join(out).rstrip() + "\n"


def noter(racine: Path, entrees: list[dict], aujourd: date) -> list[str]:
    """Écrit les fiches proposées et acceptées. Tout ou rien : une entrée fautive, rien n'est écrit."""
    if not isinstance(entrees, list) or not entrees:
        raise Refus("une liste d'outils est attendue (`--aide-noter`)")
    themes = loi(racine).get("thematiques") or {}
    textes = {}
    for e in entrees:
        if not isinstance(e, dict):
            raise Refus(f"entrée illisible : {e!r}")
        o = {k: _jour(v) if isinstance(v, date) else v for k, v in e.items()}
        o.setdefault("statut", "repere")
        o.setdefault("compte", "aucun")
        err = erreurs(o, themes, aujourd)
        if err:
            raise Refus(f"{o.get('id') or '?'} : " + " · ".join(err))
        p = racine / DOSSIER / f"{o['id']}.md"
        corps = lire(p)[1] if p.is_file() else f"\n# {o['nom']}\n\n_Notes d'essai et mesures : `solo outils` les relit._\n"
        textes[p] = rendre({k: o[k] for k in CHAMPS if k in o} | {"maj": aujourd.isoformat()}, corps)
    with tracking.writer(racine):
        (racine / DOSSIER).mkdir(parents=True, exist_ok=True)
        for p, t in textes.items():
            tracking.atomic_write(p, t)
    return sorted(p.stem for p in textes)


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done outils` : (blocages, réserves, chiffres). Un relevé périmé est une réserve, jamais un blocage."""
    r = registre(racine, aujourd)
    blocages = [f"FORMAT     {x.get('id')} ({x.get('fichier') or 'graine'}) : {' · '.join(x['erreurs'])}"
                for x in r["lignes"] if x["erreurs"]]
    reserves = [f"{r['a_revoir']} outil(s) à revoir par la veille"] if r["a_revoir"] else []
    return blocages, reserves, {"outils": len(r["lignes"]), "a_revoir": r["a_revoir"]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["noter", "choisir", "liste", "veille", "mesure", "mesures", "compte"])
    p.add_argument("--fait", action="store_true", help="compte : l'utilisateur a fait le geste")
    p.add_argument("--faite", help="veille : la thématique dont le passage est fait")
    p.add_argument("--constat", help="veille --faite : ce que la veille a trouvé")
    p.add_argument("cible", nargs="?", help="choisir : la thématique · compte : ouvrir ou fermer")
    p.add_argument("quoi", nargs="?", help="compte : l'outil")
    p.add_argument("--intention", default="initier", help="choisir, liste : initier · cout · capitaliser")
    p.add_argument("--pour", help="liste : la commande qui va se servir d'outils externes")
    p.add_argument("--file", type=Path, help="noter : le fichier des fiches (`--aide-noter`)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--resume", action="store_true", help="une ligne, pour /morning-routine")
    p.add_argument("--aide-noter", action="store_true")
    p.add_argument("--aide-mesure", action="store_true")
    a = p.parse_args(argv)
    if a.aide_noter or a.aide_mesure:
        print(AIDE_NOTER if a.aide_noter else AIDE_MESURE)
        return 0
    racine = (a.racine or instance.racine()).resolve()
    try:
        aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    except ValueError:
        print(f"⛔ rien n'est écrit : --date {a.date!r} — AAAA-MM-JJ")
        return 1
    try:
        if a.action == "noter":
            if not a.file:
                raise Refus("noter attend --file (`--aide-noter`)")
            faits = noter(racine, yaml.safe_load(a.file.read_text(encoding="utf-8")), aujourd)
            print(f"✅ {len(faits)} fiche(s) écrite(s) : " + ", ".join(faits) + f" ; puis `{instance.commande()} done outils`")
            return 0
        if a.action == "choisir":
            c = choisir(racine, a.cible or "", a.intention, aujourd)
            print(json.dumps(c, ensure_ascii=False, indent=1, default=str) if a.json else carte(c))
            return 0
        if a.action == "mesure":
            if not a.file:
                raise Refus("mesure attend --file (`--aide-mesure`)")
            n = mesurer(racine, yaml.safe_load(a.file.read_text(encoding="utf-8")), aujourd)
            print(f"✅ {n} mesure(s) au journal ({MESURES})")
            return 0
        if a.action == "mesures":
            ag = agregat(racine)
            print(json.dumps(ag, ensure_ascii=False, indent=1) if a.json else ecran_mesures(ag))
            return 0
        if a.action == "compte":
            if a.cible not in ("ouvrir", "fermer") or not a.quoi:
                raise Refus("compte attend ouvrir|fermer et l'outil")
            gestes = compte(racine, a.cible, a.quoi, a.fait, aujourd)
            if gestes:
                print(f"🔧 {a.cible.upper()} LE COMPTE {a.quoi} — les gestes, jusqu'au bouton (rien n'est écrit) :")
                print("\n".join(f"{i}. {g}" for i, g in enumerate(gestes, 1)))
            else:
                print(f"✅ {a.quoi} : compte {'ouvert' if a.cible == 'ouvrir' else 'fermé'} noté dans sa fiche")
            return 0
        if a.action == "veille":
            if a.faite:
                faite(racine, a.faite, a.constat or "", aujourd)
                print(f"✅ veille {a.faite} notée au journal ({JOURNAL})")
                return 0
            v = veille(racine, aujourd)
            print(json.dumps(v, ensure_ascii=False, indent=1) if a.json else ecran_veille(v, aujourd))
            return 0
        if a.action == "liste":
            if not a.pour:
                raise Refus("liste attend --pour <commande>")
            themes = usages(racine, a.pour)
            if not themes:
                print(f"🧰 /{a.pour} : aucune thématique déclarée, aucun service externe à choisir")
                return 0
            print("\n".join(carte(choisir(racine, t, a.intention, aujourd)) for t in themes))
            return 0
    except (Refus, tracking.Invalid, OSError, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    if a.resume:
        ligne = resume_matin(veille(racine, aujourd))
        if ligne:
            print(ligne)
        return 0
    r = registre(racine, aujourd)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str) if a.json else ecran(r, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
