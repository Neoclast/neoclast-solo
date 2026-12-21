#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pyyaml>=6",
#   "google-api-python-client>=2.100",
#   "pysocks>=1.7",
#   "google-auth-oauthlib>=1.2",
# ]
# ///
"""`solo jobs` — les alertes emploi lues, dédoublonnées, triées mécaniquement, sans LLM (spec migration/05-jobs.md).

Trois temps, un seul passage de jugement (l'agent `radar`, sur les seules candidates) :
  ① solo jobs                         lit les alertes des deux boîtes (config/jobs.yml), extrait chaque offre (plateforme,
                                      identifiant stable, titre, entreprise, lieu, carte), dédoublonne contre vues.md, les
                                      fiches (`jobid`) et la passe elle-même, applique les PASSE mécaniques, écrit
                                      journal/veille-offres/candidates-du-jour.md et journal/courrier/jobs-passe.json
  ② radar                             lit l'annonce complète de chaque candidate, écrit la sélection et un fichier de
                                      verdicts (format : `--aide-verdicts`)
  ③ solo jobs --verdicts f [--apply]
                                      sans --apply : compte, n'écrit rien ; avec --apply : inscrit chaque offre dans
                                      vues.md, puis marque lus les
                                      mails d'alerte dont TOUTES les offres sont inscrites
  solo jobs jy-vais N                 Q1 A : au « j'y vais » de l'utilisateur, crée l'organisation et l'opportunité de la carte N
  solo jobs --comparer f.md           Q5 A : chaque GO d'une ancienne sélection de radar, et ce que /jobs en a fait

Ce qui reste à radar, toujours : une carte ambiguë. Un PASSE mécanique faux est un GO perdu sans bruit, une lecture de
radar ne coûte que des tokens : les règles ne jouent que sur ce que la carte dit en toutes lettres (pas de PASSE
« hors IDF » sur une ville nue, pas de date sur LinkedIn, pas de PASSE salaire sans « CDI » écrit dans la carte).

Verrou « lu » (config/tri-perso.yml : P4.a n'est jamais marqué lu par le tri) : la seule exception est ici,
`marquable_lu`, testée avec son témoin négatif. Aucun envoi, brouillon, corbeille ni suppression dans ce fichier ;
le seul appel qui modifie est `messages.modify` avec `removeLabelIds: [UNREAD]`.
"""
from __future__ import annotations

import argparse
import base64
import copy
import fnmatch
import hashlib
import html
import json
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import criteres, instance  # noqa: E401  (une ligne : jobs.py est gelé en taille)

ROOT = Path(__file__).resolve().parents[1]
PASSE = Path("journal/courrier/jobs-passe.json")           # ids de mails : gitignoré (journal/courrier/)
CANDIDATES = Path("journal/veille-offres/candidates-du-jour.md")
VUES = Path("journal/veille-offres/vues.md")
SELECTION = Path("journal/veille-offres/selection.md")
JOURNAL_LUS = Path("journal/courrier/jobs-journal.jsonl")
VERDICTS = {"GO": "GO", "A_DISCUTER": "À DISCUTER", "PASSE": "PASSE"}
NOMS = {"indeed": "Indeed", "linkedin": "LinkedIn", "collective": "Collective"}

# Identifiants stables (mesurés le 29/10) : jk= Indeed, /jobs/view/<n°> LinkedIn, slug public Collective,
# et l'identifiant d'opportunité de l'app Collective (déjà noté en `jobid` dans des fiches).
MOTIFS_ID = [
    ("indeed", re.compile(r"[?&]jk=([0-9a-f]{16})")),
    ("linkedin", re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(\d{6,})")),
    ("collective", re.compile(r"collective\.work/jobs/fr/([a-z0-9][a-z0-9-]+)")),
    ("collective", re.compile(r"collective\.work/talent/projects-activity/opportunities/([a-z0-9]{20,})")),
    # forme courte des lignes de vues.md écrites par radar (mesurée le 29/10) : « public `slug` », « opportunité `cmv…` »
    ("collective", re.compile(r"public `([a-z0-9][a-z0-9-]+)`")),
    ("collective", re.compile(r"`(cm[a-z0-9]{20,})`")),
]
URL_CANON = {
    "indeed": "https://fr.indeed.com/viewjob?jk={}",
    "linkedin": "https://www.linkedin.com/jobs/view/{}/",
    "collective": "https://www.collective.work/jobs/fr/{}",
}


# ─────────────────────────────── outils ───────────────────────────────

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.lower()).strip()


def contient(texte: str, mots: list[str]) -> str | None:
    """Premier mot (ou groupe de mots) présent, en mots entiers et sans accents."""
    t = norm(texte)
    for m in mots:
        if re.search(r"(?<![a-z0-9])" + re.escape(norm(m)) + r"(?![a-z0-9])", t):
            return m
    return None


SANS_JK = re.compile(r"`(indeed:ad-[0-9a-f]{12})`")      # offre sponsorisée : clé calculée, écrite entre accents graves


def cles_dans(texte: str) -> set[str]:
    return {f"{p}:{m}" for p, rx in MOTIFS_ID for m in rx.findall(texte or "")} | set(SANS_JK.findall(texte or ""))


def url_canon(cle: str) -> str:
    p, i = cle.split(":", 1)
    if p == "collective" and re.fullmatch(r"[a-z0-9]{20,}", i):
        return f"https://app.collective.work/talent/projects-activity/opportunities/{i}"
    if p == "indeed" and not re.fullmatch(r"[0-9a-f]{16}", i):
        return "—"                                            # offre sponsorisée : aucun jk=, jamais d'URL inventée
    return URL_CANON[p].format(i) if p in URL_CANON else "—"


# Paramètres personnels des liens d'alerte Indeed (jeton de l'alerte, du compte, du suivi) : jamais conservés.
PARAMS_PERSO = {"tk", "alid", "tmtk", "bb", "qd", "rd", "from", "sjdu", "acatk", "pub", "xkcb", "camk", "jrtk"}


def lien_propre(lien: str) -> str:
    base, _, q = lien.partition("?")
    garde = [x for x in q.split("&") if x and x.split("=")[0] not in PARAMS_PERSO]
    return base + ("?" + "&".join(garde) if garde else "")


def entetes(m: dict) -> dict:
    return {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}


def corps(m: dict, mime: str) -> str:
    def parts(p):
        if p.get("parts"):
            for q in p["parts"]:
                yield from parts(q)
        else:
            yield p
    for p in parts(m.get("payload", {})):
        if p.get("mimeType") == mime and p.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "replace")
    return ""


def texte_html(h: str) -> str:
    h = re.sub(r"(?s)<(style|script)\b.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def jour_du_mail(m: dict) -> date:
    return datetime.fromtimestamp(int(m.get("internalDate", 0)) / 1000, tz=timezone.utc).astimezone().date()


def adresse(de: str) -> str:
    x = re.search(r"<([^>]+)>", de or "")
    return (x.group(1) if x else de or "").strip().lower()


def format_de(de: str, cfg: dict) -> str:
    a = adresse(de)
    for e in cfg["expediteurs"]:
        if fnmatch.fnmatch(a, e["motif"].lower()):
            return e["format"]
    return "inconnu"


# ─────────────────────────────── extraction, par format ───────────────────────────────

def _cartes_texte(texte: str, motif_url: re.Pattern) -> list[tuple[list[str], str]]:
    """Coupe un mail texte en cartes : les lignes non vides entre la dernière ligne qui porte un lien et le lien de
    l'offre. Les en-têtes (« Gérer les alertes : https… », « See matching results… ») finissent toujours par un lien."""
    out, courant = [], []
    for ligne in texte.splitlines():
        s = ligne.strip()
        if "http" in s:
            u = motif_url.search(s)
            if u:
                out.append((courant, s))
            courant = []
            continue
        if s and not re.fullmatch(r"-{5,}", s):
            courant.append(s)
    return out


def _age_indeed(lignes: list[str], jour_mail: date, aujourd: date) -> int | None:
    base = (aujourd - jour_mail).days
    for l in lignes:
        n = norm(l)
        if n.startswith("publie a l'instant") or n.startswith("publie aujourd"):
            return base
        x = re.match(r"il y a (plus de )?(\d+)\+? jours?", n)
        if x:
            return base + int(x.group(2)) + (1 if x.group(1) else 0)
    return None


def extraire_indeed(m: dict, aujourd: date) -> list[dict]:
    texte = corps(m, "text/plain").split("Ne partagez pas cet email")[0]
    out = []
    for lignes, lien in _cartes_texte(texte, re.compile(r"indeed\.com/(?:rc|pagead)/clk")):
        if len(lignes) < 2:
            continue
        titre, ent_lieu = lignes[0], lignes[1]
        entreprise, _, lieu = ent_lieu.rpartition(" - ")
        jk = re.search(r"[?&]jk=([0-9a-f]{16})", lien)
        ident = jk.group(1) if jk else "ad-" + hashlib.sha1(f"{titre}|{ent_lieu}".encode()).hexdigest()[:12]
        out.append({"cle": f"indeed:{ident}", "plateforme": "indeed", "titre": titre,
                    "entreprise": entreprise or ent_lieu, "lieu": lieu, "carte": " · ".join(lignes),
                    "age": _age_indeed(lignes, jour_du_mail(m), aujourd), "stable": bool(jk),
                    **({} if jk else {"lien": lien_propre(re.search(r"https?://\S+", lien).group(0))})})
    return out


# En-têtes de section sans lien, mesurés le 29/10 (« Nouvelles offres d'emploi issues de vos autres alertes » suivi du
# nom de l'alerte en <strong>) : jamais le titre d'une carte.
ENTETE_LINKEDIN = re.compile(r"(?i)^(<|voir l|nouvelles offres d|offres d.emploi|élargissez|recommandations|votre alerte|"
                             r"aucun résultat|\d+ nouvelles offres|de nouvelles offres)")


def extraire_linkedin(m: dict, aujourd: date) -> list[dict]:
    out = []
    for lignes, lien in _cartes_texte(corps(m, "text/plain"), re.compile(r"linkedin\.com/comm/jobs/view/\d+")):
        lignes = [l for l in lignes if not ENTETE_LINKEDIN.match(l)]
        if len(lignes) < 2:
            continue
        n = re.search(r"jobs/view/(\d+)", lien).group(1)
        out.append({"cle": f"linkedin:{n}", "plateforme": "linkedin", "titre": lignes[0], "entreprise": lignes[1],
                    "lieu": lignes[2] if len(lignes) > 2 else "", "carte": " · ".join(lignes),
                    "age": None, "stable": True})                 # LinkedIn n'affiche aucune date : jamais de PASSE d'âge
    return out


def extraire_collective_brief(m: dict, aujourd: date) -> list[dict]:
    h = corps(m, "text/html")
    slug = re.search(r"collective\.work/jobs/fr/([a-z0-9][a-z0-9-]+)", h)
    if not slug:
        return []
    t = texte_html(h)
    titre = re.search(r"Offre : (.+?) Postuler", t)
    ent = re.search(rf"\[{re.escape(instance.prenom())} x ([^\]]+)\]", entetes(m).get("subject", ""))
    app = re.search(r"projects-activity/opportunities/([a-z0-9]{20,})", h)
    return [{"cle": f"collective:{slug.group(1)}", "plateforme": "collective",
             "titre": titre.group(1) if titre else slug.group(1), "entreprise": ent.group(1) if ent else "",
             "lieu": "", "carte": titre.group(1) if titre else "", "age": (aujourd - jour_du_mail(m)).days,
             "stable": True, "alias": [f"collective:{app.group(1)}"] if app else []}]


def annonce_recap(m: dict) -> int:
    t = texte_html(corps(m, "text/html"))
    return sum(int(n) for n in re.findall(r"(\d+) nouvelles? offres? correspondant", t))


EXTRACTEURS = {"indeed": extraire_indeed, "linkedin": extraire_linkedin, "collective_brief": extraire_collective_brief}


# ─────────────────────────────── PASSE mécaniques ───────────────────────────────

def salaire_annuel_max(carte: str) -> int | None:
    """Le plafond d'un salaire annuel affiché ; « à partir de » n'a pas de plafond, un salaire mensuel ne compte pas."""
    n = (carte or "").lower().replace(" ", " ").replace("\xa0", " ")
    x = re.search(r"(à partir de |jusqu.à |de [\d ,]+ € à )?(\d[\d ]*)(?:,\d+)? € par an", n)
    if not x or (x.group(1) or "").startswith("à partir"):
        return None
    return int(re.sub(r"\D", "", x.group(2)))


CHAMPS = ("verdict", "raison", "contrat", "lieu", "remuneration", "publiee", "note", "note_pourquoi", "note_formation")
PLATEFORME_FORMATS = {"indeed": ("indeed",), "linkedin": ("linkedin",), "collective": ("collective_brief", "collective_recap")}


def fraicheur(cfg: dict) -> dict:
    """Les deux seuils de fraîcheur (19/11) : ⚡ « à saisir » jusqu'à `a_saisir_jours`, écartée au-delà de `max_jours`."""
    f = cfg.get("fraicheur") or {}
    return {"a_saisir": int(f.get("a_saisir_jours", 3)),
            "max": int(f.get("max_jours", (cfg.get("passe_mecanique") or {}).get("age_max_jours", 7)))}


def publiee_txt(age: int | None, seuils: dict, jour: date | None = None) -> str:
    if age is None:
        return "date non précisée"
    le = f"{jour - timedelta(days=age):%d/%m} " if jour else ""
    return f"{le}(il y a {age} j)" + (" ⚡ à saisir" if age <= seuils["a_saisir"] else "")


def canaux_dus(cfg: dict, jour: date) -> list[dict]:
    """Les canaux actifs dus ce jour-là : `quand: jour` chaque jour, `quand: vendredi` le vendredi."""
    return [c for c in cfg.get("canaux") or [] if c.get("actif", True)
            and (c.get("quand", "jour") == "jour" or (c.get("quand") == "vendredi" and jour.weekday() == 4))]


def canaux_auto(passe: dict, cfg: dict) -> dict[str, str]:
    """Un canal `acces: mail` est passé par le script lui-même : il dit combien d'alertes il a lues (0 = à signaler)."""
    out = {}
    for c in canaux_dus(cfg, date.fromisoformat(passe["date"])):
        if c.get("acces") == "mail":
            plateforme = c["cle"].split("-")[0]
            n = sum(m["format"] in PLATEFORME_FORMATS.get(plateforme, ()) for m in passe["mails"])
            out[c["cle"]] = (f"passé ({n} alerte(s) lue(s))" if n else
                             f"passé, mais 0 alerte en {cfg.get('fenetre_jours', 7)} j : l'alerte existe-t-elle encore ?")
    return out


def passe_mecanique(o: dict, regles: dict) -> str | None:
    if o.get("age") is not None and o["age"] > regles["age_max_jours"]:
        return f"publiée il y a {o['age']} jours (> {regles['age_max_jours']} : fraîcheur fixée à l'installation)"
    pays = contient(f"{o.get('lieu', '')} {o.get('titre', '')}", regles["hors_france"])
    if pays and not contient(o.get("carte", ""), regles["remote"]):
        return f"hors de France ({pays}), aucun télétravail affiché"
    if contient(o.get("carte", ""), ["cdi"]):
        s = salaire_annuel_max(o.get("carte", ""))
        if s is not None and regles.get("cdi_salaire_min") and s < regles["cdi_salaire_min"]:   # F9 : null = pas de plancher
            return f"CDI, salaire affiché au plus {s:,} € brut annuel (< {regles['cdi_salaire_min'] // 1000} k€)".replace(",", " ")
    hs = contient(o.get("titre", ""), regles.get("titres_hors_sujet", []))
    if hs and not contient(o.get("titre", ""), regles["sauf_titre"]):
        return f"hors sujet au titre (« {hs} »)"
    dev = contient(o.get("titre", ""), regles["titres_dev"])
    if dev and not contient(o.get("titre", ""), regles["sauf_titre"]):
        return f"intitulé de développeur (« {dev} », Q2 A du 29/10)"
    if regles.get("titres_cibles") and not contient(o.get("titre", ""), regles["titres_cibles"]):
        return "titre sans mot cible (liste blanche de config/jobs.yml)"
    return None


# ─────────────────────────────── ce qui est déjà connu ───────────────────────────────

def cles_vues(racine: Path) -> set[str]:
    p = racine / VUES
    return cles_dans(p.read_text(encoding="utf-8")) if p.exists() else set()


def cles_fiches(racine: Path) -> dict[str, str]:
    """`jobid` des fiches d'opportunité → chemin. Un jobid nu (ancien format) vaut pour toute plateforme."""
    out = {}
    for f in (racine / "70-organisations").glob("*/*.md"):
        x = re.search(r"^jobid:\s*\"?([^\"\n]+)\"?\s*$", f.read_text(encoding="utf-8")[:3000], re.M)
        if x and x.group(1).strip() not in ("null", "~"):
            v = x.group(1).strip()
            out[v if ":" in v else f"*:{v}"] = str(f.relative_to(racine))
    return out


def deja_fiche(o: dict, fiches: dict[str, str]) -> str | None:
    for c in [o["cle"], *o.get("alias", [])]:
        if c in fiches:
            return fiches[c]
        if f"*:{c.split(':', 1)[1]}" in fiches:
            return fiches[f"*:{c.split(':', 1)[1]}"]
    return None


VIDES = {"freelance", "cdi", "cdd", "h", "f", "nb", "hf", "fh", "x", "confidentiel", "le", "la", "les", "de", "des",
         "du", "et", "en", "a", "au", "pour", "un", "une", "d", "l", "mois", "plus"}


def mots_titre(titre: str) -> frozenset[str]:
    """Les mots qui portent un intitulé : sans accents, ponctuation, contrat ni genre (« H/F »)."""
    t = unicodedata.normalize("NFKD", str(titre or "")).encode("ascii", "ignore").decode().lower()
    return frozenset(m for m in re.findall(r"[a-z0-9]+", t) if m not in VIDES)


def titres_connus(racine: Path) -> list[tuple[frozenset[str], str]]:
    """Intitulés déjà connus, toutes plateformes : fiches d'opportunité (`resume`), puis lignes de vues.md."""
    out = []
    for f in sorted((racine / "70-organisations").glob("*/*.md")):
        x = re.search(r"^resume:\s*\"?([^\"\n]+)\"?\s*$", f.read_text(encoding="utf-8")[:3000], re.M)
        if x and re.search(r"^type:\s*opportunite\s*$", f.read_text(encoding="utf-8")[:400], re.M):
            out.append((mots_titre(x.group(1)), str(f.relative_to(racine))))
    p = racine / VUES
    for ligne in (p.read_text(encoding="utf-8").splitlines() if p.exists() else []):
        c = [x.strip() for x in ligne.strip().strip("|").split("|")]
        if len(c) >= 7 and re.match(r"\d{2}/\d{2}/\d{4}", c[0]):
            out.append((mots_titre(c[3]), f"vues.md ({c[0]}, {c[1]}, {c[2]}, {c[5]})"))
    return [(m, ou) for m, ou in out if len(m) >= 3]


def doublon_probable(titre: str, connus: list[tuple[frozenset[str], str]]) -> str | None:
    """Même poste sous une autre clé (autre plateforme, autre intermédiaire) : signalé à radar, jamais écarté seul."""
    m = mots_titre(titre)
    if len(m) < 3:
        return None
    for k, ou in connus:
        if len(m & k) / len(m | k) >= 0.8:
            return ou
    return None


# ─────────────────────────────── ① collecte ───────────────────────────────

def collecter(mails: dict[str, list[dict]], cfg: dict, racine: Path, aujourd: date) -> dict:
    """mails : {compte: [messages au format messages.get(full)]}. Rend la passe (rien n'est écrit ici)."""
    vues, fiches, connus = cles_vues(racine), cles_fiches(racine), titres_connus(racine)
    regles = criteres.regles(racine, {**cfg["passe_mecanique"], "age_max_jours": fraicheur(cfg)["max"]})   # C-057 : une source
    passe = {"date": aujourd.isoformat(), "mails": [], "offres": {}, "session": []}
    for compte, liste in mails.items():
        for m in liste:
            h = entetes(m)
            fmt = format_de(h.get("from", ""), cfg)
            fiche_mail = {"id": m["id"], "compte": compte, "de": adresse(h.get("from", "")),
                          "objet": h.get("subject", "")[:120], "jour": jour_du_mail(m).isoformat(), "format": fmt,
                          "lu_avant": "UNREAD" not in m.get("labelIds", []), "cles": []}
            if fmt == "collective_recap":
                fiche_mail["annonce"] = annonce_recap(m)
            offres = EXTRACTEURS[fmt](m, aujourd) if fmt in EXTRACTEURS else []
            if fmt in EXTRACTEURS and not offres:
                fiche_mail["format"] = "inconnu"              # 0 offre lue = format inconnu, jamais « 0 offre »
            for o in offres:
                fiche_mail["cles"].append(o["cle"])
                if o["cle"] in passe["offres"]:               # même offre dans deux alertes : une seule lecture
                    continue
                connu = ({o["cle"], *o.get("alias", [])} & vues) or deja_fiche(o, fiches)
                if connu:
                    o["statut"], o["raison"] = "deja_vue", (deja_fiche(o, fiches) or "vues.md")
                elif (r := passe_mecanique(o, regles)):
                    o["statut"], o["raison"] = "passe_mecanique", r
                else:
                    o["statut"] = "a_lire"
                    if (d := doublon_probable(o.get("titre", ""), connus)):
                        o["doublon_probable"] = d
                o["vue_le"] = aujourd.isoformat()
                passe["offres"][o["cle"]] = o
            passe["mails"].append(fiche_mail)
    return passe


def detail_meca(passe: dict) -> str:
    """Les PASSE mécaniques par règle : ce que le script a écarté se lit dans l'écran, jamais en silence."""
    n = {}
    for o in passe["offres"].values():
        if o["statut"] == "passe_mecanique":
            k = re.split(r" [(«]", o["raison"])[0].split(",")[0]
            n[k] = n.get(k, 0) + 1
    return " · ".join(f"{v} {k}" for k, v in sorted(n.items(), key=lambda x: -x[1])) or "aucun"


def compter(passe: dict) -> dict:
    o = list(passe["offres"].values())
    par = lambda s: sum(1 for x in o if x["statut"] == s)
    v = [x.get("verdict") for x in o if x["statut"] == "a_lire"]
    return {"mails": len(passe["mails"]), "offres": len(o), "deja_vues": par("deja_vue"),
            "passe_meca": par("passe_mecanique"), "a_lire": par("a_lire"), "go": v.count("GO"),
            "a_discuter": v.count("A_DISCUTER"), "passe_radar": v.count("PASSE"),
            "recaps_non_lus": sum(1 for m in passe["mails"] if m["format"] == "collective_recap"
                                  and not recap_lu(passe, m)),
            "inconnus": sum(1 for m in passe["mails"] if m["format"] == "inconnu")}


def recap_lu(passe: dict, m: dict) -> bool:
    s = next((x for x in passe.get("session", []) if x["mail"] == m["id"]), None)
    return bool(s) and (len(s["cles"]) >= m.get("annonce", 0) or bool(s.get("relu")))   # C-084 C : relu, rien de nouveau


def lien_affiche(o: dict) -> str:
    u = url_canon(o["cle"])
    if u != "—":
        return u
    return f"— (sponsorisée : chercher « {o['titre']} » {o['entreprise']} sur Indeed ; lien de l'alerte dans {PASSE})"


def mails_des_go(passe: dict) -> list[str]:
    """Étage `1 - Offres sélectionnées` : le mail d'alerte qui porte chaque GO, à étiqueter par la session (MCP)."""
    out = []
    for c, o in passe["offres"].items():
        if o.get("verdict") == "GO":
            ms = [f"{m['compte']} {m['id']}" for m in passe["mails"] if c in m["cles"]]
            out.append(f"{c} ({o['entreprise']}) → {', '.join(ms) or 'aucun mail'}")
    return out


def ecrire_candidates(passe: dict, racine: Path, quand: datetime, cfg: dict | None = None) -> Path:
    p = racine / CANDIDATES
    o = passe["offres"].values()
    l = [f"# Candidates du jour — {quand:%d/%m/%Y à %Hh%M}", "",
         f"> Généré par `{instance.commande()} jobs` (ne pas éditer). `radar` lit l'annonce complète de chaque candidate et rend",
         f"> `journal/courrier/jobs-verdicts.json` (format : `{instance.commande()} jobs --aide-verdicts`). Les PASSE mécaniques",
         f"> s'inscrivent dans `vues.md` à l'étape ③ ; une règle douteuse se signale à {instance.prenom()}, elle ne se contourne pas.", ""]
    seuils = fraicheur(cfg or {})
    lire = sorted((x for x in o if x["statut"] == "a_lire"),          # ⚡ à saisir d'abord, puis date inconnue, puis les autres
                  key=lambda x: (0, x["age"]) if x.get("age") is not None and x["age"] <= seuils["a_saisir"]
                  else (1, 0) if x.get("age") is None else (2, x["age"]))
    l += [f"## À lire par radar ({len(lire)}) — ⚡ = publiée il y a {seuils['a_saisir']} j ou moins, à lire en premier", "",
          "| # | Clé | Plateforme | Publiée | Entreprise | Poste | Lieu | Carte | URL |",
          "|---|---|---|---|---|---|---|---|---|"]
    l += [f"| {i} | `{x['cle']}` | {NOMS[x['plateforme']]} | {publiee_txt(x.get('age'), seuils, date.fromisoformat(passe["date"]))} | {x['entreprise']} | {x['titre']}"
          + (f" ⚠️ doublon probable de {x['doublon_probable']}" if x.get("doublon_probable") else "")
          + f" | {x['lieu'] or '—'} | {x['carte'][:160].replace('|', '/')} | {lien_affiche(x)} |" for i, x in enumerate(lire, 1)]
    dus = canaux_dus(cfg or {}, date.fromisoformat(passe["date"]))
    auto = canaux_auto(passe, cfg or {})
    l += ["", f"## Canaux dus aujourd'hui ({len(dus)}) — chacun « passé » ou « non passé : raison » dans les verdicts", ""]
    l += [f"- `{c['cle']}` ({c.get('acces', 'web')}) : {auto.get(c['cle'], 'à passer par radar (Chrome, lecture seule)')}"
          for c in dus] or ["- aucun canal déclaré dans config/jobs.yml (`canaux:`) : la garde des canaux ne joue pas"]
    meca = [x for x in o if x["statut"] == "passe_mecanique"]
    l += ["", f"## PASSE mécaniques ({len(meca)})", "", "| Clé | Entreprise | Poste | Raison |", "|---|---|---|---|"]
    l += [f"| `{x['cle']}` | {x['entreprise']} | {x['titre']} | {x['raison']} |" for x in meca]
    recaps = [m for m in passe["mails"] if m["format"] == "collective_recap" and not recap_lu(passe, m)]
    l += ["", f"## Récapitulatifs Collective à lire connecté (Q3 A) : {len(recaps)}", ""]
    l += [f"- mail `{m['id']}` ({m['jour']}) : {m.get('annonce', '?')} offre(s) annoncée(s) — "
          "https://app.collective.work/talent/projects-activity/opportunities/overview (Chrome connecté, lecture seule) ; sinon "
          "« non lu (session) », ou « adresse morte » si la page s'ouvre sur la recherche (C-022)" for m in recaps] or ["- aucun"]
    inc = [m for m in passe["mails"] if m["format"] == "inconnu"]
    l += ["", f"## Format inconnu, à voir ({len(inc)}) — jamais marqués lus par /jobs", ""]
    l += [f"- `{m['id']}` · {m['de']} · « {m['objet']} »" for m in inc] or ["- aucun"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(l) + "\n", encoding="utf-8")
    return p


def ecran(passe: dict, quand: datetime) -> str:
    c, par = compter(passe), {}
    for m in passe["mails"]:
        par.setdefault(m["compte"], []).append(m)
    lu = " · ".join(f"{k} {len(v)} alertes" for k, v in par.items()) or "aucune alerte"
    l = [f"🔎 JOBS — {quand:%d/%m/%Y %Hh%M}",
         f"📥 LU        {lu}" + (f" · {c['recaps_non_lus']} récapitulatif(s) non lu(s) (session)" if c["recaps_non_lus"] else "")
         + (f" · {c['inconnus']} au format inconnu" if c["inconnus"] else ""),
         f"🧮 OFFRES    {c['offres']} extraites · {c['deja_vues']} déjà vues · {c['passe_meca']} PASSE mécaniques "
         f"({detail_meca(passe)}) · {c['a_lire']} à lire par radar"]
    if any("verdict" in x for x in passe["offres"].values()):
        l += [f"✅ GO        {c['go']}", f"🤔 À DISCUTER {c['a_discuter']}",
              f"🚫 PASSE     {c['passe_radar']} (radar) + {c['passe_meca']} (mécaniques)"]
        l += [f"📨 ÉTAGE 1   {x}" for x in mails_des_go(passe)]
    return "\n".join(l)


# ─────────────────────────────── ③ verdicts, vues.md, « lu » ───────────────────────────────

AIDE_VERDICTS = """Fichier de verdicts (radar l'écrit, journal/courrier/jobs-verdicts.json) :
{
  "verdicts": {"<clé>": {"verdict": "GO | A_DISCUTER | PASSE", "raison": "ligne de la grille",
                         "contrat": "freelance | cdi | cdd | temps_partiel | vacations | prestation | non_precise (GO : requis)",
                         "lieu": "…", "remuneration": "…",
                         "publiee": "AAAA-MM-JJ | inconnue   (GO et A_DISCUTER : requis, lu sur l'annonce complète)",
                         "note": 0-10, "note_pourquoi": "ce qui colle, ce qui manque (GO et A_DISCUTER : requis)",
                         "note_formation": "+N : formation X (durée) — facultatif"}},
  "canaux": {"<clé du canal web dû>": "passé | non passé : raison"},
  "session": [{"mail": "<id>", "relu": "rien de nouveau : ce que montre la page", "offres": [{"id": "<slug>", "titre": "…",
               "entreprise": "…", "lieu": "…", "verdict": "…", "raison": "…", "contrat": "…"}]}]
}
Chaque candidate « à lire » a son verdict ; un GO a aussi sa carte « j'y vais ? » dans selection.md (templates/fiche-offre.md)."""


def refus_propose(cle: str, x: dict, passe: dict, cfg: dict | None) -> list[str]:
    """Une offre PROPOSÉE (GO, À DISCUTER) porte sa date de publication et sa note sur 10 justifiée (19/11)."""
    refus = [f"{cle} : GO sur un contrat non précisé : c'est un À DISCUTER (C-022)"] if (x["verdict"], x.get("contrat")) == ("GO", "non_precise") else []
    pub = str(x.get("publiee") or "").strip()
    if not pub:
        refus.append(f"{cle} : offre proposée sans date de publication (AAAA-MM-JJ, ou « inconnue » si l'annonce ne la donne pas)")
    elif pub != "inconnue":
        try:
            age = (date.fromisoformat(passe["date"]) - date.fromisoformat(pub)).days
        except ValueError:
            refus.append(f"{cle} : date de publication {pub!r} illisible (AAAA-MM-JJ ou « inconnue »)")
        else:
            if age > (m := fraicheur(cfg or {})["max"]):
                refus.append(f"{cle} : publiée il y a {age} j (> {m}) : c'est un PASSE de fraîcheur, pas une offre à proposer")
    note = x.get("note")
    if not isinstance(note, int) or isinstance(note, bool) or not 0 <= note <= 10:
        refus.append(f"{cle} : note sur 10 absente ou hors de 0-10 ({note!r})")
    if len(str(x.get("note_pourquoi") or "").strip()) < 20:
        refus.append(f"{cle} : note sans justification (ce qui colle à ton CV, ce qui manque)")
    return refus


def refus_canaux(passe: dict, v: dict, cfg: dict | None) -> list[str]:
    """Garde des canaux (19/11) : chaque canal dû est passé ou nommé avec sa raison — jamais omis en silence."""
    auto, dit, refus = canaux_auto(passe, cfg or {}), v.get("canaux") or {}, []
    for c in canaux_dus(cfg or {}, date.fromisoformat(passe["date"])):
        if c["cle"] in auto:
            continue
        r = str(dit.get(c["cle"]) or "").strip()
        if not (r == "passé" or r.startswith("passé ") or re.match(r"non passé\s*:\s*\S.{3,}", r)):
            refus.append(f"canal {c['cle']} dû aujourd'hui : ni « passé » ni « non passé : raison » dans les verdicts")
    return refus


def appliquer_verdicts(passe: dict, v: dict, racine: Path, cfg: dict | None = None) -> list[str]:
    """Fusionne les verdicts dans la passe. Rend les refus (rien n'est écrit s'il y en a)."""
    refus = refus_canaux(passe, v, cfg)
    for s in v.get("session", []):
        m = next((x for x in passe["mails"] if x["id"] == s["mail"]), None)
        if not m or m["format"] != "collective_recap":
            refus.append(f"session : {s['mail']} n'est pas un récapitulatif Collective de la passe")
            continue
        vues, cles = cles_vues(racine), []                         # `relu` (C-084 C) : la page ne liste pas ses offres
        for o in s.get("offres", []):
            cle = f"collective:{o['id']}"
            cles.append(cle)
            if cle not in passe["offres"]:
                passe["offres"][cle] = {"cle": cle, "plateforme": "collective", "titre": o.get("titre", ""),
                                        "entreprise": o.get("entreprise", ""), "lieu": o.get("lieu", ""),
                                        "carte": o.get("titre", ""), "age": None, "stable": True,
                                        "statut": "deja_vue" if cle in vues else "a_lire",
                                        "vue_le": passe["date"], "raison": "vues.md" if cle in vues else None}
            if passe["offres"][cle]["statut"] == "a_lire" and "verdict" in o:
                v.setdefault("verdicts", {})[cle] = {k: o[k] for k in CHAMPS if k in o}
        m["cles"] = sorted(set(m["cles"]) | set(cles))
        passe["session"] = [x for x in passe["session"] if x["mail"] != s["mail"]] + [{"mail": s["mail"], "cles": cles, "relu": s.get("relu", "")}]
    for cle, x in (v.get("verdicts") or {}).items():
        o = passe["offres"].get(cle)
        if not o or o["statut"] != "a_lire":
            refus.append(f"{cle} : verdict pour une offre qui n'est pas « à lire » dans la passe")
        elif x.get("verdict") not in VERDICTS:
            refus.append(f"{cle} : verdict {x.get('verdict')!r} (attendu GO, A_DISCUTER ou PASSE)")
        elif not (x.get("raison") or "").strip():
            refus.append(f"{cle} : verdict sans raison")
        elif x["verdict"] != "PASSE" and (r := refus_propose(cle, x, passe, cfg)):
            refus += r
        else:
            o.update({k: x[k] for k in CHAMPS if x.get(k) is not None and x.get(k) != ""})
            if o.get("publiee") == "inconnue" and o.get("age") is not None:     # 19/11 : l'alerte la donnait (⚡ perdu)
                o["publiee"] = (date.fromisoformat(passe["date"]) - timedelta(days=o["age"])).isoformat()
    manquants = [c for c, o in passe["offres"].items() if o["statut"] == "a_lire" and "verdict" not in o]
    refus += [f"{c} : candidate sans verdict de radar" for c in manquants]
    if not refus:
        passe["canaux"] = {**(v.get("canaux") or {}), **canaux_auto(passe, cfg or {})}
    return refus


def lignes_vues(passe: dict, deja: set[str]) -> list[str]:
    jour = date.fromisoformat(passe["date"]).strftime("%d/%m/%Y")
    out = []
    for cle, o in passe["offres"].items():
        if o["statut"] == "deja_vue" or cle in deja:
            continue
        if o["statut"] == "passe_mecanique":
            verdict, raison = "PASSE", f"mécanique : {o['raison']}"
        else:
            verdict, raison = VERDICTS[o["verdict"]], o["raison"]
        champs = [jour, NOMS[o["plateforme"]] + " (/jobs)", o["entreprise"] or "—", o["titre"], url_canon(cle),
                  verdict, raison]
        if not o.get("stable"):
            champs[4] = f"{url_canon(cle)} `{cle}`" if url_canon(cle) != "—" else f"`{cle}`"
        out.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in champs) + " |")
    return out


def vues_apres(passe: dict, racine: Path) -> tuple[str, int]:
    """Le texte de vues.md une fois les offres de la passe inscrites, et le nombre de lignes ajoutées ; rien n'est écrit."""
    p = racine / VUES
    texte = p.read_text(encoding="utf-8") if p.exists() else (
        "# 👁️ Offres déjà lues par la veille\n\n| Veille | Plateforme | Entreprise | Poste | URL | Verdict | Raison |\n"
        "|---|---|---|---|---|---|---|\n")
    lignes = lignes_vues(passe, cles_vues(racine))
    return (texte.rstrip("\n") + "\n" + "\n".join(lignes) + "\n" if lignes else texte), len(lignes)


def inscrire_vues(passe: dict, racine: Path) -> int:
    texte, n = vues_apres(passe, racine)
    if n:
        (racine / VUES).write_text(texte, encoding="utf-8")
    return n


def cle_inscrite(cle: str, o: dict | None, vues: set[str], texte_vues: str) -> bool:
    """Inscrite = une ligne de vues.md, ou une fiche d'opportunité qui la porte (déjà vue par son jobid)."""
    if o is not None and o.get("statut") == "deja_vue" and str(o.get("raison", "")).endswith(".md") \
            and o.get("raison") != "vues.md":
        return True
    return cle in vues or (o is not None and not o.get("stable") and f"`{cle}`" in texte_vues)


def marquable_lu(m: dict, passe: dict, vues: set[str], texte_vues: str) -> bool:
    """La SEULE exception au verrou « lu » des alertes : un mail d'alerte au format connu dont chaque offre est
    inscrite dans vues.md ; un récapitulatif, seulement si la session l'a lu en entier (Q3 A)."""
    if m["format"] == "inconnu":
        return False
    if m["format"] == "collective_recap":
        return recap_lu(passe, m) and all(cle_inscrite(c, passe["offres"].get(c), vues, texte_vues) for c in m["cles"])
    return bool(m["cles"]) and all(cle_inscrite(c, passe["offres"].get(c), vues, texte_vues) for c in m["cles"])


# ─────────────────────────────── Gmail ───────────────────────────────

class Gmail:
    """messages.list, messages.get, et messages.modify avec removeLabelIds=[UNREAD] seulement."""

    def __init__(self, adresse_: str, jeton: Path | None = None):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        jeton = jeton or Path.home() / ".google_workspace_mcp/credentials" / f"{adresse_}.json"
        if not jeton.exists():
            sys.exit(f"Jeton absent pour {adresse_} ({jeton}) : faire start_google_auth d'abord.")
        creds = Credentials.from_authorized_user_file(str(jeton))
        if not creds.valid:
            creds.refresh(Request())                         # en mémoire seulement : le fichier n'est jamais réécrit
        self._u = build("gmail", "v1", credentials=creds, cache_discovery=False).users()
        profil = self._u.getProfile(userId="me").execute(num_retries=instance.REPRISES)
        if profil["emailAddress"].lower() != adresse_.lower():
            sys.exit(f"Jeton de {profil['emailAddress']}, attendu {adresse_} : refus (pas de compte implicite).")

    def alertes(self, libelle: str, jours: int, aussi: str | None = None) -> list[dict]:
        ids = []
        for req in requetes(libelle, jours, aussi):
            page = None
            while True:                                       # resultSizeEstimate n'est pas fiable : on pagine
                rep = self._u.messages().list(userId="me", pageToken=page, maxResults=100, **req).execute(num_retries=instance.REPRISES)
                ids += [x["id"] for x in rep.get("messages", []) if x["id"] not in ids]
                page = rep.get("nextPageToken")
                if not page:
                    break
        return [self._u.messages().get(userId="me", id=i, format="full").execute(num_retries=instance.REPRISES) for i in ids]

    def libelles(self, mid: str) -> list[str]:
        return self._u.messages().get(userId="me", id=mid, format="minimal").execute(num_retries=instance.REPRISES).get("labelIds", [])

    def marquer_lu(self, mid: str) -> None:
        self._u.messages().modify(userId="me", id=mid, body={"removeLabelIds": ["UNREAD"]}).execute(num_retries=instance.REPRISES)


def requetes(libelle: str, jours: int, aussi: str | None = None) -> list[dict]:
    """Les listes Gmail d'une source : le libellé d'alertes, plus (`aussi`) les expéditeurs lus même sans libellé.
    Angle mort mesuré le 02/11 : des mails Collective restés sans `02/0` quand la passe pro n'a pas tourné."""
    reqs = [{"labelIds": [libelle], "q": f"newer_than:{jours}d"}]
    if aussi:
        reqs.append({"q": f"newer_than:{jours}d ({aussi})"})
    return reqs


def lire_config(racine: Path) -> dict:
    import yaml
    return yaml.safe_load((racine / "config/jobs.yml").read_text(encoding="utf-8"))


def lire_passe(racine: Path) -> dict | None:
    p = racine / PASSE
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def ecrire_passe(passe: dict, racine: Path) -> None:
    p = racine / PASSE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(passe, ensure_ascii=False, indent=1), encoding="utf-8")


def etape_verdicts(passe: dict, v: dict, racine: Path, gmails: dict | None, appliquer: bool,
                   cfg: dict | None = None) -> tuple[int, list[str]]:
    if not appliquer:                                         # dry-run : on compte sur une copie, rien n'est écrit
        passe = copy.deepcopy(passe)
    refus = appliquer_verdicts(passe, v, racine, cfg)
    if refus:
        return 1, refus
    if appliquer:
        n = inscrire_vues(passe, racine)
        ecrire_passe(passe, racine)
        texte_vues = (racine / VUES).read_text(encoding="utf-8")
    else:
        texte_vues, n = vues_apres(passe, racine)
    vues = cles_dans(texte_vues)
    a_marquer = [m for m in passe["mails"] if not m["lu_avant"] and not m.get("marque_lu")
                 and marquable_lu(m, passe, vues, texte_vues)]
    if not appliquer:
        return 0, [f"{n} ligne(s) à ajouter à vues.md", f"{len(a_marquer)} alerte(s) à marquer lue(s) — dry-run, "
                   "rien n'est écrit : relancer avec --apply"]
    msgs = [f"{n} ligne(s) ajoutée(s) à vues.md"]
    journal = racine / JOURNAL_LUS
    journal.parent.mkdir(parents=True, exist_ok=True)
    for m in a_marquer:
        gmails[m["compte"]].marquer_lu(m["id"])
        m["marque_lu"] = True
        ecrire_passe(passe, racine)                           # chaque geste noté aussitôt : une passe rejouée ne le refait pas
        with journal.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"quand": datetime.now().astimezone().isoformat(timespec="seconds"),
                                "compte": m["compte"], "mail": m["id"], "geste": "lu", "annuler": "remettre UNREAD",
                                "cles": m["cles"]}, ensure_ascii=False) + "\n")
    msgs.append(f"{len(a_marquer)} alerte(s) marquée(s) lue(s) (journal/courrier/jobs-journal.jsonl)")
    return 0, msgs


# ─────────────────────────────── Q1 A : « j'y vais N » ───────────────────────────────

def carte_selection(racine: Path, n: int) -> str | None:
    t = (racine / SELECTION).read_text(encoding="utf-8") if (racine / SELECTION).exists() else ""
    x = re.search(rf"(?ms)^### {n}\. .*?(?=^### |^## |\Z)", t)
    return x.group(0) if x else None


def jy_vais(racine: Path, passe: dict, n: int, aujourd: date) -> Path:
    sys.path.insert(0, str(ROOT / "socle"))
    import fiches
    carte = carte_selection(racine, n)
    if not carte:
        raise fiches.Refus(f"aucune carte « ### {n}. » dans {SELECTION}")
    cles = [c for c in cles_dans(carte) if c in passe["offres"]]
    if not cles:
        raise fiches.Refus(f"carte {n} : aucune offre de la passe du {passe['date']} (clé introuvable dans la carte)")
    o = passe["offres"][cles[0]]
    if o.get("verdict") not in ("GO", "A_DISCUTER"):
        raise fiches.Refus(f"carte {n} : verdict {o.get('verdict')!r}, un « j'y vais » se dit sur un GO ou un À DISCUTER")
    if (f := deja_fiche(o, cles_fiches(racine))):
        raise fiches.Refus(f"{o['cle']} a déjà sa fiche : {f}")
    contrat = (o.get("contrat") or "").lower()
    if contrat not in ("cdi", "cdd", "temps_partiel", "freelance", "vacations", "prestation", "non_precise"):  # C-084 A
        raise fiches.Refus(f"carte {n} : contrat {contrat!r} inconnu, à préciser dans les verdicts avant le « j'y vais »")
    posture = "salarie" if contrat in ("cdi", "cdd", "temps_partiel") else "entrepreneur"
    slug, jour = fiches.slugify(o["entreprise"] or "a-qualifier"), aujourd.isoformat()
    if not (racine / "70-organisations" / slug / "_fiche.md").exists():
        fiches.nouvelle(racine, "organisation", {"nom": o["entreprise"], "categorie": "entreprise", "pipeline": "jobs",
                                                 "slug": slug, "resume": o["entreprise"]}, jour)
    champs = {"organisation": f"[[{slug}]]", "poste": o["titre"], "resume": f"{o['titre']} — {o['entreprise']}",
              "posture": posture, "contrat": "a_confirmer" if contrat == "non_precise" else contrat,
              "source": "linkedin" if o["plateforme"] == "linkedin" else "plateforme",
              "etape": "reperee" if posture == "salarie" else "qualifie", "jobid": o["cle"],
              "prochaine_action": ("confirmer le contrat, que l'annonce ne dit pas, puis " * (contrat == "non_precise"))
              + "monter le dossier (/opportunity), annonce archivée mot pour mot",
              "echeance": (aujourd + timedelta(days=1)).isoformat()}
    champs.update({k: o[k] for k in ("lieu", "remuneration") if o.get(k)})
    corps_ = f"# {o['titre']} — {o['entreprise']}\n\nAnnonce : {url_canon(o['cle'])} · repérée par /jobs le {passe['date']}.\n"
    return fiches.nouvelle(racine, "opportunite", champs, jour, corps=corps_)


# ─────────────────────────────── Q5 A : comparaison avec l'ancienne veille ───────────────────────────────

def comparer(passe: dict, ancienne: str) -> tuple[int, list[str]]:
    go = re.search(r"(?ms)^## GO.*?(?=^## |\Z)", ancienne)
    cles = cles_dans(go.group(0) if go else "")
    par_alias = {a: o for o in passe["offres"].values() for a in o.get("alias", [])}
    perdus, out = 0, []
    for c in sorted(cles):
        o = passe["offres"].get(c) or par_alias.get(c)
        if o is None:
            perdus += 1
            out.append(f"{c} : ⚠️ absente de la passe (non extraite, ou canal web hors /jobs : à vérifier)")
        elif o["statut"] == "passe_mecanique":
            perdus += 1
            out.append(f"{c} : ⚠️ GO PERDU, PASSE mécanique ({o['raison']})")
        elif o["statut"] == "a_lire" and o.get("verdict") != "GO":
            perdus += 1
            out.append(f"{c} : ⚠️ GO PERDU, radar en mode /jobs : {o.get('verdict', 'sans verdict')} ({o.get('raison', '')})")
        else:
            out.append(f"{c} : {o['statut']}" + (f" · {o['verdict']}" if o.get("verdict") else ""))
    out.append(f"{len(cles)} GO de l'ancienne veille · {perdus} à examiner (PASSE mécanique, verdict différent ou absente)")
    return (1 if perdus else 0), out


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["jy-vais"], help="« j'y vais N » (Q1 A)")
    p.add_argument("n", nargs="?", type=int)
    p.add_argument("--verdicts", type=Path, help="③ : fichier de verdicts de radar")
    p.add_argument("--apply", action="store_true", help="③ : marquer lus les mails d'alerte complets")
    p.add_argument("--comparer", type=Path, help="Q5 A : une ancienne selection.md de radar")
    p.add_argument("--fixtures", type=Path, help="mails hors ligne : {compte: [messages.get(full)]}")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--aide-verdicts", action="store_true")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    quand = datetime.now().astimezone()
    if a.aide_verdicts:
        print(AIDE_VERDICTS)
        return 0
    if a.action or a.verdicts or a.comparer:
        passe = lire_passe(racine)
        if not passe or passe["date"] != aujourd.isoformat():
            print(f"⛔ aucune passe /jobs du {aujourd:%d/%m/%Y} : lancer `{instance.commande()} jobs` d'abord")
            return 1
    if a.action == "jy-vais":
        sys.path.insert(0, str(ROOT / "socle"))
        import fiches
        try:
            chemin = jy_vais(racine, passe, a.n, aujourd)
        except fiches.Refus as e:
            print(f"⛔ {e}")
            return 1
        print(f"✅ fiche créée : {chemin.relative_to(racine)}\n→ /opportunity {chemin.relative_to(racine)}")
        return 0
    if a.comparer:
        code, lignes = comparer(passe, a.comparer.read_text(encoding="utf-8"))
        print("\n".join(lignes))
        return code
    cfg = lire_config(racine)
    if not a.fixtures and "<id:" in json.dumps(cfg.get("sources") or {}):
        print(f"⛔ config/jobs.yml : libellé d'alertes sans identifiant Gmail : lancer `{instance.commande()} libelles`")
        return 1
    if a.verdicts:
        gmails = None
        if a.apply:
            gmails = ({c: Fixture(m) for c, m in json.loads(a.fixtures.read_text(encoding="utf-8")).items()}
                      if a.fixtures else {c: Gmail(s["adresse"]) for c, s in (cfg["sources"] or {}).items()})
        code, msgs = etape_verdicts(passe, json.loads(a.verdicts.read_text(encoding="utf-8")), racine, gmails, a.apply, cfg)
        print("\n".join(("⛔ " if code else "• ") + m for m in msgs))
        if not code:
            print(ecran(passe, quand))
        return code
    if a.fixtures:
        mails = json.loads(a.fixtures.read_text(encoding="utf-8"))
    else:
        mails = {c: Gmail(s["adresse"]).alertes(s["libelle"], cfg["fenetre_jours"], s.get("aussi")) for c, s in (cfg["sources"] or {}).items()}
    passe = collecter(mails, cfg, racine, aujourd)
    ecrire_passe(passe, racine)
    ecrire_candidates(passe, racine, quand, cfg)
    print(ecran(passe, quand))
    print(f"→ radar lit {CANDIDATES} puis : {instance.commande()} jobs --verdicts journal/courrier/jobs-verdicts.json --apply")
    return 0


class Fixture:
    """Gmail hors ligne pour les tests : garde la trace des gestes au lieu de les faire."""

    def __init__(self, messages: list[dict]):
        self.messages, self.lus = {m["id"]: m for m in messages}, []

    def libelles(self, mid: str) -> list[str]:
        return [l for l in self.messages[mid].get("labelIds", []) if not (l == "UNREAD" and mid in self.lus)]

    def marquer_lu(self, mid: str) -> None:
        self.lus.append(mid)


if __name__ == "__main__":
    sys.exit(main())
