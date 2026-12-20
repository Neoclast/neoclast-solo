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
"""Tri scripté d'une boîte (pro ou perso), sans LLM (migration Phase 2, point 2 ; perso en Phase 4).

Lit les fils en réception, applique `config/tri.yml` (première règle qui correspond gagne, cycle ⏳ de la règle 2 bis),
et pose les étiquettes par l'API Gmail. Ce qui demande du jugement est rendu avec `llm: <raison>` et reste en réception.

Sécurité (vérifiée par tests/test_tri.py) :
- aucun chemin d'envoi ni de brouillon ni de corbeille dans ce fichier : seuls threads.list, threads.get et
  threads.modify sont appelés ; le jeton (gmail.modify) pourrait envoyer, le code ne le fait pas ;
- `--dry-run` par défaut ; `--apply` journalise chaque fil avec son annulation ;
- « 0 non lu se mérite » : seules les catégories de MARQUABLE_LU peuvent être marquées lues, verrou dans le code ;
- une décision qui demande le LLM n'archive jamais.

Usage :
  uv run scripts/tri.py                       # dry-run sur la vraie boîte (client OAuth requis)
  uv run scripts/tri.py --fixtures f.json     # dry-run hors ligne sur des fils au format threads.get(metadata)
  uv run scripts/tri.py --apply               # applique, après un dry-run vu par l'utilisateur
"""
from __future__ import annotations

import argparse
import fnmatch
import glob
import json
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "socle")]
import cles  # noqa: E402
import instance  # noqa: E402
DONNEES = instance.racine()                       # les données de l'instance ; ROOT = le moteur

# Verrou dans le code (principe 2 de config/_sources/categories-pro.md et de categories-perso.md), indépendant de la
# configuration : seules ces catégories peuvent être marquées lues, compte par compte.
VERROU_LU = {
    "pro": frozenset({"notifications", "veille", "pubs", "cand_envoyees"}),
    # perso : les flux (P0, P4.a, P5, P6, P9, Pubs) et les simples notifications (accusé, « candidature vue »)
    "perso": frozenset({"banni", "veille", "veille_business", "veille_culture", "veille_musique", "veille_tech",
                        "abonnements", "abonnements_maison", "abonnements_services", "abonnements_telecom",
                        "agenda", "pubs", "cand_envoyees"}),
}
MARQUABLE_LU = VERROU_LU["pro"]
SYSTEME = frozenset({"INBOX", "UNREAD"})       # seuls libellés système que le script peut toucher
FAMILLE_CAND = ("cand", "cand_positives", "cand_negatives")
DOMAINES_GENERIQUES = frozenset({"gmail.com", "googlemail.com", "outlook.com", "outlook.fr", "hotmail.com",
                                 "hotmail.fr", "yahoo.fr", "yahoo.com", "icloud.com", "orange.fr", "free.fr",
                                 "wanadoo.fr", "laposte.net", "live.fr", "me.com"})


def domaines_de_l_utilisateur(racine: Path) -> set[str]:
    """Les domaines des propres adresses de l'utilisateur (config/comptes.yml) : jamais un « domaine connu »."""
    f = racine / "config/comptes.yml"
    if not f.is_file():
        return set()
    bloc = re.search(r"^comptes:\n((?:[ \t].*\n|\n)*)", f.read_text(encoding="utf-8"), re.M)   # le bloc `comptes:` seul
    return {a.split("@", 1)[1].lower() for a in ADRESSE_RE.findall(bloc.group(1) if bloc else "")}
HEADERS = ["From", "To", "Cc", "Subject", "Date", "Delivered-To"]
ADRESSE_RE = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")


# ─────────────────────────────── configuration ───────────────────────────────

class ConfigErreur(ValueError):
    pass


def charger_config(chemin: Path) -> dict:
    import yaml  # importé ici : le cœur se teste sans réseau
    cfg = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    valider_config(cfg)
    return cfg


def marquable_lu(cfg: dict) -> frozenset:
    if cfg.get("classement") == "standard":           # instance neuve : la classification standard dans chaque boîte
        return VERROU_LU["pro"]
    if cfg.get("compte") not in VERROU_LU:
        raise ConfigErreur(f"compte inconnu {cfg.get('compte')!r} : verrou « lu » absent du code")
    return VERROU_LU[cfg["compte"]]


def valider_config(cfg: dict) -> None:
    etiq = cfg.get("etiquettes") or {}
    vides = sorted(k for k, v in etiq.items() if not v or str(v).startswith("<id:"))
    if vides:                                         # instance neuve : libellés pas encore relevés dans Gmail
        raise ConfigErreur(f"libellés sans identifiant Gmail ({', '.join(vides)}) : lancer `solo libelles`")
    verrou = marquable_lu(cfg)
    if not set(cfg.get("marquable_lu", [])) <= verrou:
        raise ConfigErreur(f"marquable_lu sort du verrou du code : {sorted(set(cfg['marquable_lu']) - verrou)}")
    ids_vus = set()
    for r in cfg.get("regles", []):
        rid = r.get("id")
        if not rid or rid in ids_vus:
            raise ConfigErreur(f"règle sans id ou id en double : {rid!r}")
        ids_vus.add(rid)
        cat = r.get("categorie")
        if cat is not None and cat not in etiq:
            raise ConfigErreur(f"{rid} : catégorie inconnue {cat!r}")
        if r.get("lu") and cat not in verrou:
            raise ConfigErreur(f"{rid} : « lu » interdit pour {cat!r} (0 non lu se mérite)")
        if r.get("llm") and r.get("archiver"):
            raise ConfigErreur(f"{rid} : une règle qui demande le LLM ne peut pas archiver")
        if not any(k in r for k in ("de", "a", "objet", "texte", "domaine_connu", "domaine_media")):
            raise ConfigErreur(f"{rid} : aucune condition")
        for cle in ("objet", "texte"):
            if cle in r:
                re.compile(r[cle])
    if any(r.get("etoile") for r in cfg.get("regles", [])) and "a_traiter" not in etiq:
        raise ConfigErreur("une règle pose ⭐ mais `a_traiter` n'a pas d'étiquette")
    for cle in cfg.get("sans_attente", []):
        if cle not in etiq:
            raise ConfigErreur(f"sans_attente : clé inconnue {cle!r}")
    for src, dst in {**cfg.get("attente", {}), **cfg.get("etage_apres_envoi", {})}.items():
        if src not in etiq or dst not in etiq:
            raise ConfigErreur(f"attente/étage : clé inconnue {src!r} → {dst!r}")


def fichiers_configures(racine: Path, motifs) -> list[Path]:
    """Chaque motif (chemin ou glob) doit trouver au moins un fichier : fermé à l'échec, jamais une liste vide en silence
    (après la migration, `entreprises/*.md` ne trouvait plus rien et le tri perdait ses 30 domaines sans erreur)."""
    trouves: list[Path] = []
    for motif in ([motifs] if isinstance(motifs, str) else motifs or []):
        liste = sorted(Path(f) for f in glob.glob(str(racine / motif)))
        base = racine / motif.split("/")[0]
        if not liste and base.is_dir() and not [x for x in base.iterdir() if not x.name.startswith(".")]:
            continue                                  # dossier présent et encore vide (instance neuve) : rien à lire
        if not liste:
            raise ConfigErreur(f"aucun fichier pour {motif!r} (config) : chemin à mettre à jour, rien n'est trié")
        trouves += liste
    return trouves


def domaines_connus(cfg: dict, racine: Path = DONNEES) -> set[str]:
    spec = cfg.get("domaines_connus") or {}
    domaines: set[str] = set()
    for f in fichiers_configures(racine, spec.get("fichiers_domaines")):
        for ligne in f.read_text(encoding="utf-8").splitlines():
            bas = ligne.lower()
            if bas.startswith("domaines e-mail"):                  # « Domaines e-mail : `x.fr` » (fiche entreprise)
                domaines.update(d.strip().lower() for d in re.findall(r"`([^`]+)`", ligne))
            elif bas.startswith("domaines_email:"):                # frontmatter d'une fiche organisation
                domaines.update(d.strip(" '\"").lower() for d in ligne.split(":", 1)[1].strip(" []").split(","))
    for f in fichiers_configures(racine, spec.get("fichiers_adresses")):
        domaines.update(a.split("@", 1)[1].lower() for a in ADRESSE_RE.findall(f.read_text(encoding="utf-8")))
    exclus = DOMAINES_GENERIQUES | domaines_de_l_utilisateur(racine)
    connus = DomainesConnus(d for d in domaines if d and d not in exclus)
    connus.medias = domaines_medias(cfg, racine)
    return connus


class DomainesConnus(set):
    """Les domaines connus, plus `.medias` : ceux des fiches `pipeline: media` (équipe média, 03/11/2026)."""
    medias: set[str] = set()


def domaines_medias(cfg: dict, racine: Path = DONNEES) -> set[str]:
    spec = cfg.get("domaines_connus") or {}
    out: set[str] = set()
    for f in fichiers_configured_safe(racine, spec.get("fichiers_domaines")):
        texte = f.read_text(encoding="utf-8")
        tete = texte.split("---", 2)[1] if texte.startswith("---") else ""
        if not re.search(r"^pipeline:\s*media\s*$", tete, re.M):
            continue
        for ligne in tete.splitlines():
            if ligne.lower().startswith("domaines_email:"):
                out.update(d.strip(" '\"").lower() for d in ligne.split(":", 1)[1].strip(" []").split(","))
    return {d for d in out if d}


def fichiers_configured_safe(racine: Path, motifs) -> list[Path]:
    try:
        return fichiers_configures(racine, motifs)
    except ConfigErreur:
        return []


# ─────────────────────────────── modèle d'un fil ───────────────────────────────

@dataclass
class Message:
    de: str
    a: list[str]
    objet: str
    extrait: str
    libelles: set[str]


@dataclass
class Fil:
    id: str
    libelles: set[str]
    messages: list[Message]

    @property
    def dernier(self) -> Message:
        return self.messages[-1]


def _adresses(valeur: str) -> list[str]:
    return [a.lower() for a in ADRESSE_RE.findall(valeur or "")]


def fil_depuis_api(t: dict) -> Fil:
    """Format de users.threads.get(format='metadata')."""
    messages = []
    for m in t.get("messages", []):
        h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
        de = _adresses(h.get("from", ""))
        messages.append(Message(
            de=de[0] if de else "",
            a=_adresses(h.get("to", "")) + _adresses(h.get("cc", "")) + _adresses(h.get("delivered-to", "")),
            objet=h.get("subject", ""),
            extrait=m.get("snippet", ""),
            libelles=set(m.get("labelIds", [])),
        ))
    libelles = set().union(*(m.libelles for m in messages)) if messages else set()
    return Fil(id=t["id"], libelles=libelles, messages=messages)


# ─────────────────────────────── décision ───────────────────────────────

@dataclass
class Decision:
    fil: str
    regle: str
    ajouter: list[str] = field(default_factory=list)
    retirer: list[str] = field(default_factory=list)
    llm: str | None = None
    note: str | None = None
    de: str = ""
    objet: str = ""
    projet: str = ""                       # la venture du fil (socle/projets.py), jamais devinée

    @property
    def change(self) -> bool:
        return bool(self.ajouter or self.retirer)


def _correspond(motifs: list[str], adresses: list[str]) -> bool:
    return any(fnmatch.fnmatch(a, m.lower()) for m in motifs for a in adresses)


def _regle_correspond(r: dict, msg: Message, domaines: set[str]) -> bool:
    if "de" in r and not _correspond(r["de"], [msg.de]):
        return False
    if "a" in r and not _correspond(r["a"], msg.a):
        return False
    if "objet" in r and not re.search(r["objet"], msg.objet):
        return False
    if "texte" in r and not re.search(r["texte"], f"{msg.objet}\n{msg.extrait}"):
        return False
    if r.get("domaine_connu"):
        dom = msg.de.split("@", 1)[1] if "@" in msg.de else ""
        if not any(dom == d or dom.endswith("." + d) for d in domaines):
            return False
    if r.get("domaine_media"):
        dom = msg.de.split("@", 1)[1] if "@" in msg.de else ""
        medias = getattr(domaines, "medias", set())
        if not any(dom == d or dom.endswith("." + d) for d in medias):
            return False
    return True


def _categories_du_fil(fil: Fil, etiq: dict) -> list[str]:
    inverse = {v: k for k, v in etiq.items()}
    return [inverse[l] for l in fil.libelles if l in inverse]


def _etoile(etiq: dict) -> list[str]:
    """⭐ « à traiter » : la boîte pro l'a ; la perso n'en a pas (un fil à traiter y reste non lu en réception)."""
    return [etiq["a_traiter"]] if "a_traiter" in etiq else []


def _de_l_utilisateur(msg: Message, cfg: dict) -> bool:
    return "SENT" in msg.libelles or msg.de in {a.lower() for a in cfg["adresses_utilisateur"]}


def _est_test(msg: Message, cfg: dict) -> bool:
    if re.search(cfg.get("objet_test", r"$^"), msg.objet):
        return True
    return bool(msg.a) and all(_correspond(cfg.get("adresses_test", []), [a]) for a in msg.a)


def _est_rebond(msg: Message, cfg: dict) -> bool:
    r = cfg.get("rebonds") or {}
    return bool(r) and (_correspond(r.get("de", []), [msg.de]) or bool(re.search(r.get("objet", "(?!)"), msg.objet)))


def decider(fil: Fil, cfg: dict, domaines: set[str]) -> Decision:
    """Décision nette : n'ajoute que ce qui manque, ne retire que ce qui est là (l'annulation reste exacte)."""
    d = _decider_brut(fil, cfg, domaines)
    d.ajouter = list(dict.fromkeys(l for l in d.ajouter if l not in fil.libelles))
    d.retirer = list(dict.fromkeys(l for l in d.retirer if l in fil.libelles))
    return d


def _decider_brut(fil: Fil, cfg: dict, domaines: set[str]) -> Decision:
    etiq = cfg["etiquettes"]
    d = Decision(fil=fil.id, regle="", de=fil.dernier.de if fil.messages else "",
                 objet=fil.dernier.objet if fil.messages else "")
    if not fil.messages:
        d.regle, d.note = "vide", "fil sans message"
        return d
    cats = _categories_du_fil(fil, etiq)
    dernier = fil.dernier

    # ── Règle 2 bis : l'utilisateur a écrit le dernier message ──
    if _de_l_utilisateur(dernier, cfg):
        if _est_test(dernier, cfg):
            d.regle, d.note = "R2bis-test", "envoi de test : ni ⏳ ni suivi"
            return d
        for src, dst in cfg.get("etage_apres_envoi", {}).items():
            if src in cats:
                d.regle = "R2bis-etage"
                d.ajouter = [etiq[dst]]
                d.retirer = [etiq[src], *_etoile(etiq), "INBOX"]
                return d
        attente = cfg.get("attente", {})
        if any(c in cats for c in FAMILLE_CAND):
            d.regle = "R2bis-cand"
            # pro : le parent `cand` accompagne le ⏳ ; perso : la racine P4.b veut dire « pas encore rattaché », jamais posée ici
            d.ajouter = ([etiq["cand"]] if cfg.get("attente_garde_parent", True) else []) + [etiq[attente["cand"]]]
            d.retirer = [etiq[c] for c in FAMILLE_CAND if c != "cand" or not cfg.get("attente_garde_parent", True)]
            d.retirer += [*_etoile(etiq), "INBOX"]
            return d
        for c in attente:                       # dans l'ordre de la config (pro : cash, admin, reseau)
            if c in FAMILLE_CAND:
                continue
            if c in cats:
                d.regle = f"R2bis-{c}"
                d.ajouter = [etiq[attente[c]]]
                d.retirer = [*_etoile(etiq), "INBOX"]
                return d
        if set(cats) & set(attente.values()):
            d.regle, d.note = "R2bis-deja-en-attente", f"{instance.prenom()} a écrit de nouveau dans un fil déjà en ⏳"
            d.retirer = [*_etoile(etiq), "INBOX"]
            return d
        if set(cats) & set(cfg.get("sans_attente", [])):
            d.regle, d.note = "R2bis-sans-attente", "catégorie sans cycle ⏳ (ex. famille) : rien à faire"
            return d
        if len(fil.messages) == 1:
            d.regle, d.note = "R2bis-froid", "envoi à froid : il ne vit que dans Envoyés et le suivi"
            return d
        d.regle, d.llm = "R2bis-sans-categorie", f"{instance.prenom()} a répondu à un fil sans catégorie : laquelle ?"
        return d

    # ── P3 : rebond d'un envoi (avant le retour ⏳ : un rebond n'est pas une réponse) ──
    if _est_rebond(dernier, cfg):
        d.regle = "P3-rebond"
        d.ajouter = [*_etoile(etiq), "INBOX"]
        if not [c for c in cats if c not in ("a_traiter", "perso_historique")]:
            d.llm = "rebond d'un envoi sans catégorie : à quel sujet le rattacher ?"
        return d

    # ── Règle 2 bis, retour : ils ont répondu à un ⏳ ──
    attentes = {v: k for k, v in cfg.get("attente", {}).items()}
    for c in cats:
        if c in attentes:
            d.regle = f"R2bis-retour-{c}"
            d.ajouter = _etoile(etiq)
            d.retirer = [etiq[c]]
            if c == "cand_attente":
                d.llm = "réponse revenue d'un ⏳ candidature : proposer l'étage (3.a ou 3.b)"
            if "INBOX" not in fil.libelles:
                d.note = "⏳ avalé par un filtre : message neuf hors réception, à signaler en tête du rapport"
                d.ajouter.append("INBOX")
            return d

    # ── Déjà classé : on ne retouche pas ──
    classees = [c for c in cats if c not in ("a_traiter", "perso_historique")]
    if classees:
        d.regle, d.note = "deja-classe", ",".join(sorted(classees))
        return d

    # ── Règles ordonnées : la première qui correspond gagne ──
    for r in cfg.get("regles", []):
        if not _regle_correspond(r, dernier, domaines):
            continue
        if r.get("actif") is False:
            d.note = f"proposition {r['id']} (inactive, en attente de GO) aurait correspondu"
            continue
        d.regle, d.llm, d.note = r["id"], r.get("llm"), r.get("note") or d.note
        cat = r.get("categorie")
        if cat:
            d.ajouter.append(etiq[cat])
        if r.get("etoile"):
            d.ajouter += _etoile(etiq)
        if r.get("archiver") and not d.llm:
            d.retirer.append("INBOX")
        if r.get("lu") and cat in marquable_lu(cfg):
            d.retirer.append("UNREAD")
        return d

    # ── Décisions de /menage (config/expediteurs.yml) : seulement quand aucune règle n'a parlé ──
    # Les règles passent avant : une alerte de sécurité ou une facture d'un domaine tranché garde sa catégorie.
    action = decision_expediteur(dernier.de, cfg.get("decisions_expediteurs") or {})
    if action:
        d.regle = f"menage-{action}"
        if action != "garder":
            cat = ACTION_MENAGE[action]
            d.ajouter, d.retirer = [etiq[cat]], ["INBOX", "UNREAD"]
        return d

    d.regle, d.llm = "sans-regle", "personne réelle ou automate inconnu : proposer une catégorie"
    return d


# Ce que /inbox fait d'un expéditeur tranché par /menage. La corbeille reste à /menage : ici, `pubs` archivé.
ACTION_MENAGE = {"ranger": "notifications", "veille": "veille", "desinscrire_supprimer": "pubs", "supprimer": "pubs"}


def decision_expediteur(adresse: str, decisions: dict) -> str | None:
    """Adresse exacte d'abord, puis `*@domaine` (couvre les sous-domaines : mail.figma.com → *@figma.com)."""
    if not adresse or "@" not in adresse:
        return None
    dec = {k.lower(): v for k, v in decisions.items()}
    if adresse in dec:
        return dec[adresse]["action"]
    parts = adresse.split("@", 1)[1].split(".")
    for i in range(len(parts) - 1):
        cle = "*@" + ".".join(parts[i:])
        if cle in dec:
            return dec[cle]["action"]
    return None


def verifier_decision(d: Decision, cfg: dict) -> None:
    """Dernier verrou avant l'API : rien hors des étiquettes connues, jamais lu hors liste, jamais archivé si LLM."""
    permis = set(cfg["etiquettes"].values()) | SYSTEME
    hors = [l for l in d.ajouter + d.retirer if l not in permis]
    if hors:
        raise RuntimeError(f"{d.fil} : libellés hors liste {hors}")
    if "UNREAD" in d.ajouter:
        raise RuntimeError(f"{d.fil} : le script ne remet jamais non lu à la main")
    if "UNREAD" in d.retirer:
        cats = {k for k, v in cfg["etiquettes"].items() if v in d.ajouter}
        if not cats & marquable_lu(cfg):
            raise RuntimeError(f"{d.fil} : marquer lu interdit hors {sorted(marquable_lu(cfg))}")
    if d.llm and "INBOX" in d.retirer:
        raise RuntimeError(f"{d.fil} : une décision LLM n'archive jamais")


# ─────────────────────────────── accès Gmail (lecture + étiquettes seulement) ───────────────────────────────

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


class Gmail:
    """Trois appels et rien d'autre : threads.list, threads.get(metadata), threads.modify."""

    def __init__(self, adresse: str, jeton: Path):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(jeton), SCOPES) if jeton.exists() else None
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if (not creds or not creds.valid) and ".google_workspace_mcp" in jeton.parts:
            sys.exit(f"Jeton workspace-mcp de {adresse} invalide : refaire start_google_auth (ce script ne le réécrit pas).")
        if not creds or not creds.valid:
            try:
                cid, sec = cles.cle("GOOGLE_OAUTH_CLIENT_ID", DONNEES), cles.cle("GOOGLE_OAUTH_CLIENT_SECRET", DONNEES)
            except cles.CleRefusee as e:
                sys.exit(str(e))
            if not cid or not sec:
                sys.exit("GOOGLE_OAUTH_CLIENT_ID / GOOGLE_OAUTH_CLIENT_SECRET absents : " + cles.ou_la_poser("GOOGLE_OAUTH_CLIENT_ID"))
            conf = {"installed": {"client_id": cid, "client_secret": sec,
                                  "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                                  "token_uri": "https://oauth2.googleapis.com/token",
                                  "redirect_uris": ["http://localhost"]}}
            creds = InstalledAppFlow.from_client_config(conf, SCOPES).run_local_server(port=0, login_hint=adresse)
            jeton.parent.mkdir(parents=True, exist_ok=True)
            jeton.write_text(creds.to_json())
            os.chmod(jeton, 0o600)
        self._t = build("gmail", "v1", credentials=creds, cache_discovery=False).users().threads()
        profil = build("gmail", "v1", credentials=creds, cache_discovery=False).users().getProfile(userId="me").execute(num_retries=instance.REPRISES)
        if profil["emailAddress"].lower() != adresse.lower():
            sys.exit(f"Jeton de {profil['emailAddress']}, attendu {adresse} : refus (pas de compte implicite).")

    def fils(self, q: str, maximum: int, libelles: list[str] | None = None) -> list[dict]:
        ids, page, self.estimation = [], None, None
        while len(ids) < maximum:
            rep = self._t.list(userId="me", q=q, labelIds=libelles or None,
                               maxResults=min(100, maximum - len(ids)), pageToken=page).execute(num_retries=instance.REPRISES)
            ids += [t["id"] for t in rep.get("threads", [])]
            page = rep.get("nextPageToken")
            if not page:
                break
        if page:                                  # C-071 C : le plafond est atteint, d'autres fils attendent
            self.estimation = max(int(rep.get("resultSizeEstimate") or 0), len(ids) + 1)
        return [self._t.get(userId="me", id=i, format="metadata", metadataHeaders=HEADERS).execute(num_retries=instance.REPRISES) for i in ids]

    def etiqueter(self, fil_id: str, ajouter: list[str], retirer: list[str]) -> None:
        self._t.modify(userId="me", id=fil_id, body={"addLabelIds": ajouter, "removeLabelIds": retirer}).execute(num_retries=instance.REPRISES)


def jeton_par_defaut(cfg: dict) -> Path:
    """Le jeton déjà consenti du serveur workspace-mcp (lu, jamais réécrit), sinon un jeton propre au script."""
    mcp = Path.home() / ".google_workspace_mcp/credentials" / f"{cfg['adresse']}.json"
    return mcp if mcp.exists() else Path.home() / ".config" / instance.commande() / f"gmail-{cfg['compte']}.json"


def requetes(cfg: dict, q: str) -> list[tuple[str, list[str] | None]]:
    """La réception, plus chaque ⏳ hors réception : sans cette seconde lecture, un ⏳ avalé par un filtre
    (réponse revenue mais archivée) n'est jamais vu en vrai, seulement dans les fixtures."""
    etiq = cfg["etiquettes"]
    attentes = sorted({etiq[c] for c in cfg.get("attente", {}).values()})
    return [(q, None)] + [("-in:inbox", [lid]) for lid in attentes]


def restreindre_attente(d: Decision) -> Decision:
    """Fil lu seulement par la lecture des ⏳ hors réception : on n'y touche que si une réponse est revenue.
    Un vieux fil archivé n'est jamais réétiqueté par effet de bord."""
    if not d.regle.startswith(("R2bis-retour", "P3-rebond")):
        d.ajouter, d.retirer, d.llm = [], [], None
        d.note = "lu via ⏳ hors réception, sans effet"
    return d


def conseil_lots(lus: int, total: int | None, maximum: int) -> str | None:
    """C-071 C : un arriéré plus grand qu'une passe se dit d'avance — combien de lots, et comment les lancer (un
    `--apply` puis `done` à part : chaque commande seule tient sous le plafond de 120 s de l'outil)."""
    if not total or total <= maximum:
        return None
    lots = -(-total // maximum)
    return (f"⚠️ {lus} premiers fils sur ~{total} en réception : {lots} lots de {maximum}. Un lot = `tri` à blanc, "
            "jugement, `tri --apply` ; `done` se lance à part, après le dernier lot (chaque commande seule). Dès le "
            "second lot : `--q \"in:inbox -has:userlabels\"`, sinon il relit les fils déjà classés (C-081 E).")


# ─────────────────────────────── CLI ───────────────────────────────

def rapport(decisions: list[Decision], appliquer: bool, lots: str | None = None) -> str:
    from collections import Counter
    par_regle = Counter(d.regle for d in decisions)
    lignes = [f"{'APPLIQUÉ' if appliquer else 'DRY-RUN'} · {len(decisions)} fils · "
              f"{sum(d.change for d in decisions)} à étiqueter · {sum(bool(d.llm) for d in decisions)} au LLM"]
    lignes += [f"  {n:>3}  {r}" for r, n in par_regle.most_common()]
    par_projet = Counter(d.projet for d in decisions if d.projet)
    if par_projet:
        lignes.append("Par projet : " + " · ".join(f"{p} {n}" for p, n in par_projet.most_common()))
    llm = [d for d in decisions if d.llm]
    if llm:
        lignes.append("Au jugement (restent en réception) :")
        lignes += [f"  {d.fil} · {d.de} · {d.objet[:60]} · {d.llm}" for d in llm]
    notes = [d for d in decisions if d.note and "avalé" in d.note]
    if notes:
        lignes.insert(1, "⚠️ ⏳ avalés par un filtre : " + ", ".join(d.fil for d in notes))
    if lots:
        lignes.insert(1, lots)
    if decisions and par_regle["deja-classe"] * 2 >= len(decisions):       # C-081 E : le lot n'avance plus
        lignes.insert(1, f"⚠️ {par_regle['deja-classe']} fils déjà classés sur {len(decisions)} : le lot suivant avec "
                         "`--q \"in:inbox -has:userlabels\"`, il ne relit que les fils sans étiquette")
    return "\n".join(lignes)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--config", type=Path, default=DONNEES / "config/tri.yml")
    p.add_argument("--fixtures", type=Path, help="fils au format threads.get(metadata), hors ligne")
    p.add_argument("--q", default="in:inbox")
    p.add_argument("--max", type=int, default=60)   # C-081 E : 200 dépassait le quota par minute de Gmail sur un arriéré
    p.add_argument("--apply", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--journal", type=Path, default=DONNEES / "journal/courrier/tri-journal.jsonl")
    p.add_argument("--jeton", type=Path, help="défaut : le jeton du serveur workspace-mcp du compte")
    p.add_argument("--expediteurs", type=Path, default=DONNEES / "config/expediteurs.yml",
                   help="décisions de /menage, appliquées quand aucune règle ne parle")
    a = p.parse_args(argv)

    cfg = charger_config(a.config)
    if a.expediteurs.exists() and cfg["compte"] == "pro":      # décisions de /menage : boîte pro seulement
        import yaml
        cfg["decisions_expediteurs"] = (yaml.safe_load(a.expediteurs.read_text(encoding="utf-8")) or {}).get("decisions") or {}
    domaines = domaines_connus(cfg)
    if a.fixtures:
        if a.apply:
            sys.exit("--apply refusé sur des fixtures.")
        brut, gmail = json.loads(a.fixtures.read_text(encoding="utf-8")), None
        lots = None
    else:
        jeton = a.jeton or jeton_par_defaut(cfg)
        gmail = Gmail(cfg["adresse"], jeton)
        brut, vus, par_attente = [], set(), set()
        lots = None
        for q, libelles in requetes(cfg, a.q):
            fils = gmail.fils(q, a.max, libelles)
            if libelles is None:
                lots = conseil_lots(len(fils), gmail.estimation, a.max)
            for t in fils:
                if t["id"] not in vus:
                    vus.add(t["id"])
                    brut.append(t)
                    if libelles:
                        par_attente.add(t["id"])

    if a.fixtures:
        par_attente = set()
    decisions = [decider(fil_depuis_api(t), cfg, domaines) for t in brut]
    decisions = [restreindre_attente(d) if d.fil in par_attente else d for d in decisions]
    for d in decisions:
        verifier_decision(d, cfg)
    import projets                                       # « vos e-mails classés par projet » (18/11/2026)
    regles_p = projets.regles_projets(DONNEES)
    for d in decisions:
        d.projet = projets.projet_de(d.de, d.objet, regles_p)

    if a.apply:
        a.journal.parent.mkdir(parents=True, exist_ok=True)
        with a.journal.open("a", encoding="utf-8") as j:
            for d in decisions:
                if not d.change:
                    continue
                gmail.etiqueter(d.fil, d.ajouter, d.retirer)
                j.write(json.dumps({"quand": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                    "compte": cfg["compte"], "fil": d.fil, "regle": d.regle,
                                    "ajoute": d.ajouter, "retire": d.retirer,
                                    "annulation": {"ajouter": d.retirer, "retirer": d.ajouter}},
                                   ensure_ascii=False) + "\n")

    if a.json:
        print(json.dumps([asdict(d) for d in decisions], ensure_ascii=False, indent=1))
    else:
        print(rapport(decisions, a.apply, lots))
    return 0


if __name__ == "__main__":
    sys.exit(main())
