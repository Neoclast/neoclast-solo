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
"""Ménage de la boîte pro par expéditeur, en lecture seule (migration Phase 2, point 5 : `/menage`).

Regroupe les messages par expéditeur (nombre, dernier, part lue, désinscription en un clic RFC 8058), écarte les
exclus d'office de `config/expediteurs.yml`, propose une action par ligne (garder · ranger · veille ·
désinscrire + supprimer · supprimer) et rend les lots de 20, triés par volume.

Sécurité (vérifiée par tests/test_menage.py) : cette version ne fait que lire. Seuls messages.list et
messages.get(metadata) sont appelés ; aucune étiquette, aucune corbeille, aucun filtre, aucune désinscription.
L'exécution d'un lot viendra après la validation de l'utilisateur, avec son verrou. Le jeton n'est jamais réécrit.

Usage :
  uv run scripts/menage.py                         # lit la boîte pro, rend le lot 1
  uv run scripts/menage.py --lot 2 --max 3000
  uv run scripts/menage.py --fixtures f.json       # hors ligne, messages au format messages.get(metadata)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "socle")]
import instance  # noqa: E402
DONNEES = instance.racine()                       # les données de l'instance ; ROOT = le moteur
_spec = importlib.util.spec_from_file_location("tri", ROOT / "scripts/tri.py")
tri = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("tri", tri)
_spec.loader.exec_module(tri)

ENTETES = ["From", "To", "Cc", "Subject", "Date", "List-Unsubscribe", "List-Unsubscribe-Post"]
ACTIONS = ("garder", "ranger", "veille", "desinscrire_supprimer", "supprimer")
LOT = 20


# ─────────────────────────────── modèle ───────────────────────────────

@dataclass
class Courrier:
    id: str
    de: str
    nom: str
    a: list[str]
    objet: str
    date: int                 # epoch ms (internalDate)
    lu: bool
    libelles: set[str]
    desinscription: str       # un_clic · lien · mailto · aucune
    lien: str | None


@dataclass
class Expediteur:
    adresse: str
    nom: str = ""
    n: int = 0
    lus: int = 0
    dernier: int = 0
    desinscription: str = "aucune"
    lien: str | None = None
    categorie: str | None = None
    regle: str = ""
    proposition: str = "garder"
    exclu: str | None = None
    objet: str = ""
    ids: list[str] = field(default_factory=list)

    @property
    def part_lue(self) -> float:
        return self.lus / self.n if self.n else 0.0


def desinscription(entete: str, post: str) -> tuple[str, str | None]:
    """RFC 8058 : un clic = un lien https ET « List-Unsubscribe=One-Click » dans List-Unsubscribe-Post.
    Un mailto n'est jamais utilisé (ce serait un envoi) : il est seulement signalé."""
    liens = re.findall(r"<([^>]+)>", entete or "")
    https = next((l for l in liens if l.lower().startswith("https://")), None)
    if https and re.search(r"List-Unsubscribe\s*=\s*One-Click", post or "", re.I):
        return "un_clic", https
    if https:
        return "lien", https
    if any(l.lower().startswith("mailto:") for l in liens):
        return "mailto", None
    return "aucune", None


def courrier_depuis_api(m: dict) -> Courrier:
    h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
    de_brut = h.get("from", "")
    adresses = tri._adresses(de_brut)
    nom = de_brut.split("<", 1)[0].strip().strip('"') if "<" in de_brut else ""
    lib = set(m.get("labelIds", []))
    mode, lien = desinscription(h.get("list-unsubscribe", ""), h.get("list-unsubscribe-post", ""))
    return Courrier(id=m["id"], de=adresses[0] if adresses else "", nom=nom,
                    a=tri._adresses(h.get("to", "")) + tri._adresses(h.get("cc", "")),
                    objet=h.get("subject", ""), date=int(m.get("internalDate", 0)), lu="UNREAD" not in lib,
                    libelles=lib, desinscription=mode, lien=lien)


# ─────────────────────────────── exclusions ───────────────────────────────

def _domaine(adresse: str) -> str:
    return adresse.split("@", 1)[1] if "@" in adresse else ""


def _couvert(dom: str, domaines: set[str]) -> bool:
    return any(dom == d or dom.endswith("." + d) for d in domaines)


@dataclass
class Exclusions:
    adresses: set[str]
    domaines: dict[str, set[str]]       # raison → domaines
    categories: set[str]
    destinataires: set[str]

    def raison(self, adresse: str, categorie: str | None) -> str | None:
        dom = _domaine(adresse)
        if not adresse:
            return "sans adresse"
        if adresse in self.adresses:
            return "relation connue"
        for motif, doms in self.domaines.items():
            if _couvert(dom, doms):
                return motif
        if adresse in self.destinataires:
            return f"{instance.prenom()} lui a écrit"
        if categorie in self.categories:
            return f"tri : {categorie}"
        return None


def charger_exclusions(men: dict, cfg: dict, destinataires: set[str], racine: Path = DONNEES) -> Exclusions:
    ex = men.get("exclus") or {}
    adresses: set[str] = set()
    doms_relations: set[str] = set(tri.domaines_connus(cfg, racine)) if ex.get("domaines_connus_tri") else set()
    for p in tri.fichiers_configures(racine, ex.get("fichiers_adresses")):   # fermé à l'échec (motif sans fichier = STOP)
        trouvees = {a.lower() for a in tri.ADRESSE_RE.findall(p.read_text(encoding="utf-8"))}
        adresses |= trouvees
        doms_relations |= {_domaine(a) for a in trouvees} - tri.DOMAINES_GENERIQUES - tri.domaines_de_l_utilisateur(racine)
    marque = {a.lower() for a in cfg.get("adresses_utilisateur", [])}
    adresses |= marque
    domaines = {"relation connue": doms_relations}
    domaines |= {k: {d.lower() for d in v} for k, v in (ex.get("domaines") or {}).items()}
    tests = cfg.get("adresses_test", [])
    adresses |= {a.lower() for a in tests if "*" not in a}
    return Exclusions(adresses=adresses, domaines=domaines, categories=set(ex.get("categories_tri", [])),
                      destinataires=destinataires if ex.get("destinataires_envoyes") else set())


# ─────────────────────────────── regroupement et proposition ───────────────────────────────

def categorie_tri(c: Courrier, cfg: dict, domaines: set[str]) -> tuple[str | None, str]:
    """Ce que tri.yml ferait du dernier message de l'expéditeur, pour que la proposition parle la même langue."""
    fil = tri.Fil(id=c.id, libelles=c.libelles,
                  messages=[tri.Message(de=c.de, a=c.a, objet=c.objet, extrait="", libelles=c.libelles)])
    d = tri.decider(fil, cfg, domaines)
    en_place = [c for c in tri._categories_du_fil(fil, cfg["etiquettes"]) if c not in ("a_traiter", "perso_historique")]
    if en_place:                              # déjà étiqueté en vrai : tri répond « deja-classe », l'étiquette fait foi
        return sorted(en_place)[0], d.regle
    cat = next((r.get("categorie") for r in cfg.get("regles", []) if r.get("id") == d.regle), None)
    return cat, d.regle


def proposer(e: Expediteur) -> str:
    if e.categorie == "veille":
        return "veille"
    if e.categorie == "pubs":
        return "desinscrire_supprimer" if e.desinscription in ("un_clic", "lien") else "supprimer"
    if e.categorie in ("notifications", "alertes_produit"):
        return "ranger"
    if e.desinscription == "aucune":
        return "garder"                       # pas de liste : sans doute une personne ou un service transactionnel
    if e.part_lue < 0.2:
        return "desinscrire_supprimer"        # liste qu'il n'ouvre pas
    return "ranger"


def regrouper(courriers: list[Courrier], cfg: dict, domaines: set[str], ex: Exclusions,
              decisions: dict | None = None) -> list[Expediteur]:
    decisions = {k.lower(): v for k, v in (decisions or {}).items()}
    par: dict[str, Expediteur] = defaultdict(lambda: Expediteur(adresse=""))
    derniers: dict[str, Courrier] = {}
    for c in courriers:
        e = par[c.de]
        e.adresse, e.n, e.lus = c.de, e.n + 1, e.lus + c.lu
        e.ids.append(c.id)
        if c.date >= e.dernier:
            e.dernier, derniers[c.de] = c.date, c
        if c.desinscription == "un_clic" or (c.desinscription == "lien" and e.desinscription != "un_clic") \
                or (c.desinscription == "mailto" and e.desinscription == "aucune"):
            e.desinscription, e.lien = c.desinscription, c.lien or e.lien
    for adr, e in par.items():
        c = derniers[adr]
        e.nom, e.objet = c.nom, c.objet
        e.categorie, e.regle = categorie_tri(c, cfg, domaines)
        e.exclu = ex.raison(adr, e.categorie)
        if not e.exclu and (adr in decisions or f"*@{_domaine(adr)}" in decisions
                            or f"*@{domaine_racine(adr)}" in decisions):
            e.exclu = "déjà tranché"
        e.proposition = proposer(e)
    return sorted(par.values(), key=lambda e: (-e.n, -e.dernier))


def domaine_racine(adresse: str) -> str:
    """mail.bubble.io → bubble.io. Un domaine générique (gmail.com…) n'est jamais regroupé : l'adresse reste seule."""
    dom = _domaine(adresse)
    if dom in tri.DOMAINES_GENERIQUES or dom in tri.domaines_de_l_utilisateur(DONNEES):   # ses propres domaines non plus
        return adresse
    return ".".join(dom.split(".")[-2:])


@dataclass
class Groupe:
    domaine: str
    membres: list[Expediteur]
    cle: list[str]            # ce qu'une décision de l'utilisateur couvrira : ['*@domaine'] ou les adresses listées
    proposition: str

    @property
    def n(self) -> int:
        return sum(e.n for e in self.membres)

    @property
    def part_lue(self) -> float:
        return sum(e.lus for e in self.membres) / self.n if self.n else 0.0

    @property
    def dernier(self) -> int:
        return max(e.dernier for e in self.membres)

    @property
    def desinscription(self) -> str:
        modes = {e.desinscription for e in self.membres}
        return next(m for m in ("un_clic", "lien", "mailto", "aucune") if m in modes or m == "aucune")

    @property
    def nom(self) -> str:
        return max(self.membres, key=lambda e: e.n).nom


def proposition_groupe(membres: list[Expediteur]) -> str:
    """La plus prudente : une seule adresse à garder garde le domaine ; une adresse à ranger ou en veille interdit
    la corbeille au domaine (la désinscription en un clic ne touche que les listes, la corbeille toucherait tout)."""
    props = {e.proposition for e in membres}
    if "garder" in props:
        return "garder"
    gardees = [e for e in membres if e.proposition in ("ranger", "veille")]
    if gardees:
        volume = defaultdict(int)
        for e in gardees:
            volume[e.proposition] += e.n
        return max(volume, key=volume.get)
    return "desinscrire_supprimer" if "desinscrire_supprimer" in props else "supprimer"


def par_domaine(expediteurs: list[Expediteur]) -> list[Groupe]:
    tous: dict[str, list[Expediteur]] = defaultdict(list)
    for e in expediteurs:
        tous[domaine_racine(e.adresse)].append(e)
    groupes = []
    for dom, membres in tous.items():
        presentes = [e for e in membres if not e.exclu]
        if not presentes:
            continue
        entier = len(presentes) == len(membres) and "@" not in dom
        groupes.append(Groupe(domaine=dom, membres=sorted(presentes, key=lambda e: -e.n),
                              cle=[f"*@{dom}"] if entier else [e.adresse for e in presentes],
                              proposition=proposition_groupe(presentes)))
    return sorted(groupes, key=lambda g: (-g.n, -g.dernier))


def lots(expediteurs: list[Expediteur], taille: int = LOT) -> list[list[Groupe]]:
    groupes = par_domaine(expediteurs)
    return [groupes[i:i + taille] for i in range(0, len(groupes), taille)]


# ─────────────────────────────── rendu ───────────────────────────────

LIBELLE = {"garder": "garder", "ranger": "ranger", "veille": "veille",
           "desinscrire_supprimer": "désinscrire + supprimer", "supprimer": "supprimer"}
DESINSCR = {"un_clic": "1 clic", "lien": f"lien ({instance.prenom()})", "mailto": "mailto (jamais)", "aucune": "—"}


def _jour(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%d/%m/%y") if ms else "?"


def rapport(expediteurs: list[Expediteur], n_messages: int, q: str, numero: int, taille: int = LOT,
            manquants: int = 0) -> str:
    from collections import Counter
    tous = lots(expediteurs, taille)
    exclus = Counter(e.exclu for e in expediteurs if e.exclu)
    lignes = [f"DRY-RUN · {n_messages} messages lus (`{q}`) · {len(expediteurs)} adresses · "
              f"{sum(len(l) for l in tous)} domaines à présenter en {len(tous)} lot(s) · "
              f"{sum(exclus.values())} adresses exclues d'office",
              *([f"⚠️ {manquants} messages non lus (quota Gmail) : le stock n'est pas couvert en entier"] if manquants else []),
              "Exclus : " + (" · ".join(f"{r} {n}" for r, n in exclus.most_common()) or "aucun")]
    if not tous or numero > len(tous):
        return "\n".join(lignes + [f"Lot {numero} : vide."])
    lot = tous[numero - 1]
    props = Counter(g.proposition for g in lot)
    lignes += [f"", f"Lot {numero}/{len(tous)} · " + " · ".join(f"{LIBELLE[p]} {n}" for p, n in props.most_common()), "",
               "| # | Expéditeur | Mails | Dernier | Lus | Désinscription | Portée de la décision | Proposition |",
               "|---|---|---|---|---|---|---|---|"]
    for i, g in enumerate(lot, 1):
        nom = f"{g.nom} · " if g.nom else ""
        portee = (f"`{g.cle[0]}`" if g.cle[0].startswith("*@") else
                  ", ".join(f"`{c}`" for c in g.cle) if len(g.cle) <= 2 else f"{len(g.cle)} adresses (domaine mixte)")
        mixte = {e.proposition for e in g.membres}
        detail = f" ({', '.join(LIBELLE[p] for p in sorted(mixte))})" if len(mixte) > 1 else ""
        lignes.append(f"| {i} | {nom}`{g.domaine}` | {g.n} | {_jour(g.dernier)} | {round(100 * g.part_lue)} % | "
                      f"{DESINSCR[g.desinscription]} | {portee} | **{LIBELLE[g.proposition]}**{detail} |")
    return "\n".join(lignes)


# ─────────────────────────────── lecture Gmail (lecture seule) ───────────────────────────────

class Boite:
    """messages.list et messages.get(metadata), rien d'autre. Le jeton est lu, rafraîchi en mémoire, jamais écrit."""

    def __init__(self, adresse: str, jeton: Path):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        if not jeton.exists():
            sys.exit(f"Jeton absent pour {adresse} : {jeton}")
        creds = Credentials.from_authorized_user_file(str(jeton), tri.SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds.valid:
            sys.exit(f"Jeton de {adresse} invalide : refaire start_google_auth (ce script ne le réécrit pas).")
        self._svc = build("gmail", "v1", credentials=creds, cache_discovery=False)
        self._m = self._svc.users().messages()
        self.manquants: list[str] = []          # ids jamais lus après 3 essais : comptés dans le rapport, jamais tus
        profil = self._svc.users().getProfile(userId="me").execute(num_retries=instance.REPRISES)
        if profil["emailAddress"].lower() != adresse.lower():
            sys.exit(f"Jeton de {profil['emailAddress']}, attendu {adresse} : refus (pas de compte implicite).")

    def ids(self, q: str, maximum: int) -> list[str]:
        ids, page = [], None
        while len(ids) < maximum:
            rep = self._executer(self._m.list(userId="me", q=q, maxResults=min(500, maximum - len(ids)), pageToken=page))
            ids += [m["id"] for m in rep.get("messages", [])]
            page = rep.get("nextPageToken")
            if not page:
                break
        return ids

    @staticmethod
    def _executer(requete, essais: int = 4):
        from googleapiclient.errors import HttpError
        for i in range(essais):
            try:
                return requete.execute(num_retries=instance.REPRISES)
            except HttpError as e:
                if e.resp.status not in (403, 429) or i == essais - 1:
                    raise
                time.sleep(30 * (i + 1))           # quota « par minute et par utilisateur »

    def entetes(self, ids: list[str], entetes: list[str]) -> list[dict]:
        sortie, ratees = [], list(ids)
        echecs: list[str] = []
        for essai in range(3):                               # quota : on reprend ce qui a échoué, en ralentissant
            echecs = []
            for i in range(0, len(ratees), 10):
                tranche = ratees[i:i + 10]
                lot = self._svc.new_batch_http_request()
                for mid in tranche:
                    lot.add(self._m.get(userId="me", id=mid, format="metadata", metadataHeaders=entetes),
                            callback=lambda rid, rep, exc, mid=mid: echecs.append(mid) if exc else sortie.append(rep))
                lot.execute(num_retries=instance.REPRISES)
                time.sleep(1)                                # 10 × 5 unités par seconde : 3 000 / min, loin des 15 000
            if not echecs:
                break
            ratees = echecs
            time.sleep(60)
        self.manquants += echecs
        return sortie


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--config", type=Path, default=DONNEES / "config/expediteurs.yml")
    p.add_argument("--tri", type=Path, default=DONNEES / "config/tri.yml")
    p.add_argument("--fixtures", type=Path, help="messages au format messages.get(metadata), hors ligne")
    p.add_argument("--envoyes", type=Path, help="avec --fixtures : messages envoyés (destinataires exclus)")
    p.add_argument("--q", default="-in:sent -in:drafts -in:chats -in:trash -in:spam")
    p.add_argument("--max", type=int, default=20000)
    p.add_argument("--max-envoyes", type=int, default=5000)
    p.add_argument("--lot", type=int, default=1)
    p.add_argument("--taille", type=int, default=LOT)
    p.add_argument("--json", action="store_true")
    p.add_argument("--apply", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--jeton", type=Path)
    a = p.parse_args(argv)
    if a.apply:
        sys.exit("--apply refusé : cette version de /menage ne fait que lire. L'exécution d'un lot attend la "
                 f"validation de {instance.prenom()} et son verrou.")

    import yaml
    men = yaml.safe_load(a.config.read_text(encoding="utf-8"))
    cfg = tri.charger_config(a.tri)
    domaines = tri.domaines_connus(cfg)
    if a.fixtures:
        brut = json.loads(a.fixtures.read_text(encoding="utf-8"))
        envoyes = json.loads(a.envoyes.read_text(encoding="utf-8")) if a.envoyes else []
    else:
        boite = Boite(cfg["adresse"], a.jeton or tri.jeton_par_defaut(cfg))
        ids = boite.ids(a.q, a.max)
        if len(ids) >= a.max:
            print(f"⚠️ plafond --max {a.max} atteint : stock tronqué", file=sys.stderr)
        print(f"{len(ids)} messages à lire, ~{len(ids) // 10 // 60 + 1} min", file=sys.stderr, flush=True)
        brut = boite.entetes(ids, ENTETES)
        envoyes = boite.entetes(boite.ids("in:sent", a.max_envoyes), ["To", "Cc"])
    destinataires = {adr for m in envoyes for adr in courrier_depuis_api({**m, "id": m.get("id", "")}).a}
    ex = charger_exclusions(men, cfg, destinataires)
    expediteurs = regrouper([courrier_depuis_api(m) for m in brut], cfg, domaines, ex, men.get("decisions"))
    if a.json:
        print(json.dumps({"messages": len(brut), "manquants": 0 if a.fixtures else len(boite.manquants),
                          "expediteurs": [{k: v for k, v in e.__dict__.items() if k != "ids"} for e in expediteurs]},
                         ensure_ascii=False, indent=1))
    else:
        print(rapport(expediteurs, len(brut), a.q, a.lot, a.taille, 0 if a.fixtures else len(boite.manquants)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
