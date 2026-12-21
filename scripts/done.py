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
"""Fin de commande honnête : `done inbox` et `done menage` (migration Phase 2, spec migration/01-hooks-et-done.md §2).

Vérifie la condition de fin de la passe de la boîte pro, écrit une ligne dans `journal/commandes.md` et rend 0 ou 1.
Une condition non remplie est dite et nommée ; la passe ne se déclare jamais finie par consigne.

Conditions (toutes lues dans Gmail, jamais déduites) :
- NON_LUS   aucun fil non lu en réception hors ⭐ : tout est trié (décision de l'utilisateur du 27/10, « 0 non lu se mérite » :
            les ⭐ restent non lues jusqu'à ce qu'il les traite, comptées à part) ; sinon les fils restants ;
- ETOILES   chaque fil ⭐ a sa ligne ouverte dans `journal/courrier/a-traiter.md` (une ligne `[x]` = incohérence) ;
- ATTENTES  aucun ⏳ avalé : un fil ⏳ hors réception dont `tri.decider` dit « ils ont répondu » ;
- LINT      chaque brouillon créé pendant la passe a son échange (`brouillon_gmail: <id>` dans
            `70-organisations/*/echanges/`), relinté ici par `socle/lint.py` (le champ `lint` n'est jamais cru) :
            un brouillon sans échange ou en échec bloque, sauf `--sans-lint`, qui est journalisé comme réserve.

`done matin` (fichiers seuls, spec migration/05-matin.md §5) : `_vues/brief-du-jour.md` d'aujourd'hui, ses quatre blocs,
chaque source lue à une heure dite ou en `(repli)`, 3 priorités choisies parmi les candidates, aucune relance ni candidate
bloquée ; code 0 → ligne `MATIN` dans `journal/routine.md`.

`done jobs` (spec migration/05-jobs.md §7) : passe /jobs du jour, chaque candidate a son verdict, chaque offre de chaque
alerte a sa ligne dans `vues.md`, aucune alerte marquée lue avant d'être complète, chaque alerte complète marquée lue,
chaque GO a sa carte « j'y vais ? » complète (repères lus dans `templates/fiche-offre.md`) ; récapitulatif non lu
(session) et format inconnu = réserves ; code 0 → ligne `JOBS` dans `journal/routine.md`.

`done relance` (fichiers seuls, spec migration/05-relance.md §6) : aucune ligne due (même calcul que la vue
relances-du-jour), chaque issue du jour avec sa raison, aucune relance sur une fiche bloquée, chaque relance par e-mail en
brouillon Gmail relié et linté, aucun « attendre » répété sans fait nouveau ni [assumé] ; code 0 → ligne `RELANCE`.

`done demandes` (fichiers seuls, spec migration/05-demandes.md Q3 A) : le suivi passe `check`, chaque demande ouverte a son
frontmatter `demande` et le même statut que sa liaison, aucune `a_traiter` de plus de 24 h, chaque `en_cours` a un texte
prêt (`echange`) ou une revue datée, chaque `en_attente` une date de revue ; code 0 → ligne `DEMANDES`.

`done soir` (fichiers seuls, spec migration/05-soir.md Q3 A) : `journal/soir/<jour>.md` écrit avec les trois lignes de
l'utilisateur, une issue pour chaque priorité du matin, aucune revue due sans nouvelle date ni issue, aucune « avancée » sans
preuve ; code 0 → ligne `SOIR` dans `journal/routine.md`.

`done hebdo` (fichiers seuls, spec migration/05-hebdo.md §3) : `journal/hebdo/<semaine>.md` écrit (euros, week-end),
l'ordre de passage confirmé depuis 7 jours au plus, aucune action de la passoire sans issue (les bloquées en réserve),
le relevé `/menage` de la semaine vide ou son lot validé après lui ; code 0 → ligne `HEBDO` dans `journal/routine.md`.

`done veille` (fichiers seuls, spec migration/05-veille.md §3) : `90-veille/digests/<jour>.md` écrit avec une section par
projet d'etat.json (« rien cette semaine » compris), chaque 🚨 avec son issue (action créée et présente, suivie, bruit),
chaque expéditeur inconnu classé ou laissé, la corbeille répondue et, sur « oui », toute la liste figée au journal
`journal/courrier/veille-corbeille.jsonl` ; plafond atteint = réserve ; code 0 → ligne `VEILLE` dans `journal/routine.md`.

`done editorial` (fichiers seuls, spec migration/05-editorial.md §3) : `journal/editorial/<semaine>.md` écrit pour la
semaine visée (la suivante à partir du vendredi), 1 à 3 publications nommant un brouillon planifié, chaque chantier qui
débloque une action bloquée au calendrier ou reporté avec sa raison, aucun créneau passé sans issue, aucun brouillon sans
frontmatter ; code 0 → ligne `EDITORIAL` dans `journal/routine.md`.

`done create-opportunities` (fichiers seuls, prompt v2 § Phase 5) : chaque candidature ouverte créée ce jour (échange
`candidature` sans opportunité, `cree` = aujourd'hui) a sa fiche d'organisation, passe le lint-brouillon (un mail porte
son `brouillon_gmail`) et a une action ouverte datée dont `fiche:` est l'échange ; aucune = blocage, moins de 3 un jour
ouvré = réserve ; code 0 → ligne `CREATE-OPPORTUNITIES` dans `journal/routine.md`.

`done presse` (fichiers seuls, équipe média du 03/11/2026) : chaque texte `type: presse` de `60-strategie/presse/` a un
statut du vocabulaire et une cible ; un texte validé a sa date de diffusion ; aucune diffusion passée sans issue ;
code 0 → ligne `PRESSE` dans `journal/routine.md`.

`done medias` (fichiers seuls, même décision) : aucune sollicitation média transmise par le courrier (`pour: aim` dans
`journal/courrier/a-traiter.md`) laissée `[ ]` sans jugement d'aim ; aucune fiche média `a_contacter` sans
prochaine_action ; vivier vide = réserve ; code 0 → ligne `MEDIAS`.

`done scan` (fichiers seuls, rangement du 25/11/2026) : le scan du jour existe, chaque dossier ouvert non vide a son
verdict d'alignement, chaque dossier dont la raison d'être n'est pas connue a sa réponse ou un report daté ; une racine
absente = réserve ; code 0 → ligne `SCAN` dans `journal/routine.md`.

`done clean-ordinateur` (fichiers seuls, même décision ; `clean-bureau` en est l'alias) : la carte de l'ordinateur a été
montrée ce jour-là, aucune ligne proposée sans issue (validée ou laissée avec sa raison), aucune ligne validée non
exécutée ; une ligne non déplacée à l'exécution, ou un jour sans lot de rangement = réserve ; code 0 → ligne
`CLEAN-ORDINATEUR` dans `journal/routine.md`.

`done interview` (fichiers seuls, spec migration/05-interview.md §3) : la dernière séance du jour écrite (`<jour>.md`, puis `<jour>-N.md`), chaque
question avec sa réponse mot pour mot ou « je passe », chaque proposition avec son issue (appliquer · refuser · plus_tard
daté), chaque proposition appliquée présente dans sa cible, les snippets en version longue ET courte ; moins de 5
questions = réserve ; code 0 → ligne `INTERVIEW` dans `journal/routine.md`.

`done opportunite <fiche>` (fichiers seuls, spec migration/05-opportunite.md §4) : une fiche, une réponse (échange relié
ou « réponse différée : <raison> »), une prochaine action datée et vivante ; une offre a en plus son annonce archivée
et son Adéquation ; code 0 → ligne `OPPORTUNITE` dans `journal/routine.md`.

`done menage` (fichiers seuls, aucun accès Gmail) :
- LOT       `journal/menage-lot-valide.json` présent, avec un numéro et des clés ;
- DECISIONS chaque clé du lot est dans `config/expediteurs.yml` § decisions, avec le même numéro de lot ;
- EXCLUS    aucune clé du lot à geste (tout sauf `garder`) n'est un expéditeur exclu d'office (relations, domaines,
            adresses de l'utilisateur et de test). « <prénom> lui a écrit » et la catégorie de tri demandent Gmail : revus par
            l'exécuteur au moment d'agir, pas ici (réserve écrite au journal).
Rapport tiré de `journal/courrier/menage-journal.jsonl` : messages rangés, à la corbeille, désinscriptions, liens laissés à l'utilisateur.

Lecture seule : aucun appel qui modifie, envoie ou supprime (vérifié par tests/test_done.py).

Usage :
  uv run scripts/done.py inbox --debut          # au début de la passe : compteur et brouillons de départ
  uv run scripts/done.py inbox                  # à la fin : 0 si fini, 1 sinon, avec ce qui bloque
  uv run scripts/done.py inbox --fixtures f.json   # hors ligne (format : voir tests/test_done.py)
  uv run scripts/done.py menage                 # après l'exécution d'un lot de /menage
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "socle")]
import instance  # noqa: E402
DONNEES = instance.racine()                       # les données de l'instance ; ROOT = le moteur
_spec = importlib.util.spec_from_file_location("tri", ROOT / "scripts/tri.py")
tri = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("tri", tri)
_spec.loader.exec_module(tri)

ID_FIL = re.compile(r"\b[0-9a-f]{16}\b")
LIGNE_FILE = re.compile(r"^\s*- \[([ ~x])\]")


# ─────────────────────────────── accès Gmail (lecture seule) ───────────────────────────────

class Lecture:
    """labels.get, threads.list, threads.get(metadata), drafts.list : rien d'autre."""

    def __init__(self, adresse: str, jeton: Path):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        if not jeton.exists():
            sys.exit(f"Jeton absent pour {adresse} ({jeton}) : faire start_google_auth d'abord.")
        creds = Credentials.from_authorized_user_file(str(jeton))
        if not creds.valid:
            creds.refresh(Request())                      # en mémoire seulement : le fichier n'est jamais réécrit
        self._u = build("gmail", "v1", credentials=creds, cache_discovery=False).users()
        profil = self._u.getProfile(userId="me").execute(num_retries=instance.REPRISES)
        if profil["emailAddress"].lower() != adresse.lower():
            sys.exit(f"Jeton de {profil['emailAddress']}, attendu {adresse} : refus (pas de compte implicite).")

    def compteur_inbox(self) -> dict:
        l = self._u.labels().get(userId="me", id="INBOX").execute(num_retries=instance.REPRISES)
        return {"threadsUnread": l.get("threadsUnread", 0), "threadsTotal": l.get("threadsTotal", 0)}

    def fils(self, q: str | None, libelles: list[str] | None, maximum: int = 500) -> list[dict]:
        ids, page = [], None
        while len(ids) < maximum:
            rep = self._u.threads().list(userId="me", q=q, labelIds=libelles, pageToken=page,
                                         maxResults=min(100, maximum - len(ids))).execute(num_retries=instance.REPRISES)
            ids += [t["id"] for t in rep.get("threads", [])]
            page = rep.get("nextPageToken")
            if not page:
                break
        return [self._u.threads().get(userId="me", id=i, format="metadata",
                                      metadataHeaders=tri.HEADERS).execute(num_retries=instance.REPRISES) for i in ids]

    def brouillons(self) -> list[str]:
        ids, page = [], None
        while True:
            rep = self._u.drafts().list(userId="me", pageToken=page, maxResults=500).execute(num_retries=instance.REPRISES)
            ids += [d["id"] for d in rep.get("drafts", [])]
            page = rep.get("nextPageToken")
            if not page:
                return ids


class Fixtures:
    """Même interface, lue dans un fichier : {inbox, non_lus, etoiles, attentes: {label: [fils]}, brouillons}."""

    def __init__(self, chemin: Path):
        self._d = json.loads(chemin.read_text(encoding="utf-8"))

    def compteur_inbox(self) -> dict:
        return self._d["inbox"]

    def fils(self, q: str | None, libelles: list[str] | None, maximum: int = 500) -> list[dict]:
        if q == "in:inbox is:unread":
            return self._d.get("non_lus", [])
        if q == "-in:inbox":
            return self._d.get("attentes", {}).get(libelles[0], [])
        return self._d.get("etoiles", [])

    def brouillons(self) -> list[str]:
        return self._d.get("brouillons", [])


# ─────────────────────────────── conditions ───────────────────────────────

@dataclass
class Bilan:
    blocages: list[str] = field(default_factory=list)
    reserves: list[str] = field(default_factory=list)
    chiffres: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.blocages


def lire_file(chemin: Path) -> dict[str, str]:
    """id de fil → état de sa ligne (' ', '~', 'x'). Une ligne ouverte l'emporte sur une ligne close."""
    etats: dict[str, str] = {}
    if not chemin.exists():
        return etats
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        m = LIGNE_FILE.match(ligne)
        if not m:
            continue
        for fid in ID_FIL.findall(ligne):
            if etats.get(fid) in (" ", "~"):
                continue
            etats[fid] = m.group(1)
    return etats


def _resume(t: dict) -> str:
    f = tri.fil_depuis_api(t)
    return f"{f.id} · {f.dernier.de} · {f.dernier.objet[:60]}" if f.messages else f.id


def lint_des_brouillons(racine: Path, ids: list[str], aujourd: date) -> list[str]:
    """Constats LINT : brouillon Gmail sans échange, ou échange relinté en échec (aucune écriture)."""
    sys.path[:0] = [str(ROOT / "socle")]                 # socle/lint.py importe socle/fiches.py
    import lint
    cfg, par_id = lint.charger(racine), {}
    for f in sorted(racine.glob("70-organisations/*/echanges/*.md")):
        fm, _ = lint.lire_echange(f)
        if fm.get("brouillon_gmail"):
            par_id[str(fm["brouillon_gmail"])] = f
    constats = []
    for i in ids:
        if i not in par_id:
            constats.append(f"LINT : brouillon {i} sans échange (aucune fiche `brouillon_gmail: {i}`)")
            continue
        r = lint.verifier(racine, par_id[i], cfg, aujourd)
        if r["echecs"]:
            constats.append(f"LINT : brouillon {i} · {par_id[i].relative_to(racine)} · " + ", ".join(r["lint"]))
    return constats


def verifier_inbox(g, cfg: dict, debut: dict | None, file_: dict[str, str], sans_lint: bool,
                   racine: Path = DONNEES, aujourd: date | None = None) -> Bilan:
    b = Bilan()
    etiq = cfg["etiquettes"]

    # NON_LUS
    c = g.compteur_inbox()
    b.chiffres["non_lus_apres"] = c["threadsUnread"]
    b.chiffres["non_lus_avant"] = debut["non_lus"] if debut else None
    non_lus = g.fils("in:inbox is:unread", None) if c["threadsUnread"] else []
    etoile = etiq.get("a_traiter")
    if etoile:
        a_l_utilisateur = [t for t in non_lus if etoile in tri.fil_depuis_api(t).libelles]
        manque = "sans ⭐"
    else:
        # boîte sans ⭐ (perso, 29/10) : un non-lu rangé dans une catégorie de la loi est la part de l'utilisateur
        categories = set(etiq.values())
        a_l_utilisateur = [t for t in non_lus if categories & set(tri.fil_depuis_api(t).libelles)]
        manque = "sans catégorie"
    non_tries = [t for t in non_lus if t not in a_l_utilisateur]
    b.chiffres["etoiles_non_lues"] = len(a_l_utilisateur)
    if non_tries:
        b.blocages.append(f"NON_LUS : {len(non_tries)} fil(s) non lu(s) en réception {manque} (pas triés)")
        b.blocages += [f"  {_resume(t)}" for t in non_tries]
    elif c["threadsUnread"] and not non_lus:
        b.blocages.append(f"NON_LUS : compteur à {c['threadsUnread']} mais aucun fil non lu listé : relancer")

    # ETOILES (boîte pro seulement : la perso n'a pas de file ⭐)
    etoiles = g.fils(None, [etoile]) if etoile else []
    b.chiffres["etoiles"] = len(etoiles)
    for t in etoiles:
        etat = file_.get(t["id"])
        if etat is None:
            b.blocages.append(f"ETOILES : ⭐ sans ligne dans journal/courrier/a-traiter.md · {_resume(t)}")
        elif etat == "x":
            b.blocages.append(f"ETOILES : ⭐ dont la ligne est close [x] · {_resume(t)}")

    # ATTENTES
    domaines = tri.domaines_connus(cfg)
    avales = 0
    for lid in sorted({etiq[a] for a in cfg.get("attente", {}).values()}):
        for t in g.fils("-in:inbox", [lid]):
            d = tri.decider(tri.fil_depuis_api(t), cfg, domaines)
            if d.regle.startswith(("R2bis-retour", "P3-rebond")):
                avales += 1
                quoi = "rebond" if d.regle == "P3-rebond" else "réponse revenue"
                b.blocages.append(f"ATTENTES : ⏳ avalé ({quoi} hors réception) · {_resume(t)}")
    b.chiffres["attentes_avalees"] = avales

    # LINT
    if debut is None:
        b.reserves.append("LINT : aucune passe ouverte (sans photo de début) : brouillons non relus ; une passe commence par `--debut`")
    else:
        nouveaux = sorted(set(g.brouillons()) - set(debut["brouillons"]))
        b.chiffres["brouillons"] = len(nouveaux)
        for msg in lint_des_brouillons(racine, nouveaux, aujourd or date.today()) if nouveaux else []:
            (b.reserves if sans_lint else b.blocages).append(msg + (" — accepté par --sans-lint" if sans_lint else ""))

    # chiffres du tri scripté pendant la passe
    if debut:
        b.chiffres["fils_par_script"] = compter_tri(DONNEES / "journal/courrier/tri-journal.jsonl", debut["quand"])
    return b


def compter_tri(journal: Path, depuis: str) -> int:
    if not journal.exists():
        return 0
    fils = set()
    for ligne in journal.read_text(encoding="utf-8").splitlines():
        e = json.loads(ligne)
        if e["quand"] >= depuis:
            fils.add(e["fil"])
    return len(fils)


# ─────────────────────────────── done menage (fichiers seuls) ───────────────────────────────

def charger_menage():
    spec = importlib.util.spec_from_file_location("menage", ROOT / "scripts/menage.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("menage", mod)
    spec.loader.exec_module(mod)
    return mod


def verifier_menage(lot_valide: dict | None, decisions: dict, ex, journal: list[dict]) -> Bilan:
    """`ex` : menage.Exclusions sans destinataires (lecture de in:sent = Gmail, revue par l'exécuteur)."""
    b = Bilan()
    if not lot_valide or not lot_valide.get("cles") or lot_valide.get("lot") is None:
        b.blocages.append("LOT : aucun lot validé dans journal/menage-lot-valide.json")
        return b
    numero, cles = lot_valide["lot"], [c.lower() for c in lot_valide["cles"]]
    dec = {k.lower(): v for k, v in decisions.items()}
    b.chiffres["lot"], b.chiffres["expediteurs"] = numero, len(cles)

    gestes = {}
    for c in cles:
        d = dec.get(c)
        if not d or d.get("lot") != numero:
            b.blocages.append(f"DECISIONS : {c} absent des décisions du lot {numero} dans config/expediteurs.yml")
            continue
        gestes[c] = d["action"]
        if d["action"] == "garder":
            continue
        adresse = "x" + c[1:] if c.startswith("*@") else c
        raison = ex.raison(adresse, None)
        if raison:
            b.blocages.append(f"EXCLUS : {c} ({d['action']}) est exclu d'office : {raison}")
    b.chiffres["garder"] = sum(1 for a in gestes.values() if a == "garder")

    du_lot = [e for e in journal if e.get("cle", "").lower() in cles]
    b.chiffres["ranges"] = sum(len(e["messages"]) for e in du_lot if e["geste"] == "etiqueter")
    b.chiffres["corbeille"] = sum(len(e["messages"]) for e in du_lot if e["geste"] == "corbeille")
    desin = [e for e in du_lot if e["geste"] == "desinscription"]
    ratees = [e for e in desin if not (isinstance(e.get("statut"), int) and 200 <= e["statut"] < 300)]
    b.chiffres["desinscriptions"] = f"{len(desin) - len(ratees)}/{len(desin)}"
    b.chiffres["liens_a_cliquer"] = len(ratees)
    b.reserves += [f"désinscription à faire par {instance.prenom()} : {e['cle']} ({e.get('statut')})" for e in ratees]
    touches = {e["cle"].lower() for e in du_lot}
    sans_geste = sorted(c for c, a in gestes.items() if a != "garder" and c not in touches)
    if sans_geste:
        b.reserves.append(f"sans geste au journal (aucun message au moment d'agir ?) : {', '.join(sans_geste)}")
    b.reserves.append(f"« {instance.prenom()} lui a écrit » et catégorie de tri non revus ici (Gmail) : revus par l'exécuteur")
    return b


def ligne_journal_menage(b: Bilan, compte: str, quand: datetime) -> str:
    c = b.chiffres
    etat = "OK" if b.ok else f"BLOQUÉ ({len(b.blocages)})"
    parts = [f"lot {c.get('lot', '?')}", f"{c.get('expediteurs', 0)} expéditeurs (garder {c.get('garder', 0)})",
             f"rangés {c.get('ranges', 0)}", f"corbeille {c.get('corbeille', 0)}",
             f"désinscriptions {c.get('desinscriptions', '0/0')}", f"liens laissés à {instance.prenom()} {c.get('liens_a_cliquer', 0)}"]
    reserve = f" · réserves : {'; '.join(b.reserves)}" if b.reserves else ""
    return f"| {quand:%Y-%m-%d %H:%M} | menage ({compte}) | {etat} | {' · '.join(parts)}{reserve} |"


def main_menage(a, cfg: dict) -> int:
    import yaml
    menage = charger_menage()
    men = yaml.safe_load(a.expediteurs.read_text(encoding="utf-8")) or {}
    ex = menage.charger_exclusions(men, cfg, set())
    lot = json.loads(a.lot_valide.read_text(encoding="utf-8")) if a.lot_valide.exists() else None
    journal = ([json.loads(l) for l in a.journal_menage.read_text(encoding="utf-8").splitlines() if l.strip()]
               if a.journal_menage.exists() else [])
    b = verifier_menage(lot, men.get("decisions") or {}, ex, journal)
    ligne = ligne_journal_menage(b, men.get("compte", cfg["compte"]), datetime.now(timezone.utc).astimezone())
    ecrire_journal(a.journal, ligne)
    if a.json:
        print(json.dumps({"ok": b.ok, "blocages": b.blocages, "reserves": b.reserves, "chiffres": b.chiffres},
                         ensure_ascii=False, indent=1))
    else:
        print(("✅ menage fini" if b.ok else "⛔ menage pas fini") + f" · {ligne}")
        for x in b.blocages + [f"réserve : {r}" for r in b.reserves]:
            print(x)
    return 0 if b.ok else 1


# ─────────────────────────────── journal et CLI ───────────────────────────────

def ligne_journal(b: Bilan, compte: str, quand: datetime) -> str:
    c = b.chiffres
    avant = "?" if c.get("non_lus_avant") is None else c["non_lus_avant"]
    parts = [f"non lus {avant} → {c['non_lus_apres']} (dont ⭐ à {instance.prenom()} {c.get('etoiles_non_lues', 0)})",
             f"⭐ {c.get('etoiles', 0)}",
             f"⏳ avalés {c.get('attentes_avalees', 0)}", f"brouillons {c.get('brouillons', '?')}",
             f"par script {c.get('fils_par_script', '?')}"]
    etat = "OK" if b.ok else f"BLOQUÉ ({len([x for x in b.blocages if not x.startswith('  ')])})"
    reserve = f" · réserves : {'; '.join(b.reserves)}" if b.reserves else ""
    return f"| {quand:%Y-%m-%d %H:%M} | inbox ({compte}) | {etat} | {' · '.join(parts)}{reserve} |"


def _ajouter_ligne(chemin: Path, ligne: str) -> None:
    """Ajoute `ligne` en fin de journal, sauf si c'est déjà la dernière : `done` relancé dans la même minute (même
    passe, même résultat) n'écrit pas de doublon. Une même ligne plus loin dans le journal reste écrite."""
    if chemin.exists():
        lignes = [x for x in chemin.read_text(encoding="utf-8").splitlines() if x.strip()]
        if lignes and lignes[-1] == ligne:
            return
    with chemin.open("a", encoding="utf-8") as f:
        f.write(ligne + "\n")


def ecrire_journal(chemin: Path, ligne: str) -> None:
    if not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text("# Journal des commandes (`done`)\n\n| Quand | Commande | Résultat | Chiffres |\n"
                          "|---|---|---|---|\n", encoding="utf-8")
    _ajouter_ligne(chemin, ligne)


def main_matin(a) -> int:
    racine = a.racine.resolve()
    sp = importlib.util.spec_from_file_location("brief", ROOT / "socle/brief.py")
    brief = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(brief)
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    data = brief.lire_brief(racine)
    etat = json.loads((racine / "suivi/etat.json").read_text(encoding="utf-8"))
    blocages = brief.verifier(data, aujourd, etat)
    quand = datetime.now().astimezone()
    etat_txt = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    chiffres = "—"
    if data and not blocages:
        al = data["alertes"]
        n_al = sum(len(b.get("alertes", [])) for b in al["gmail"].values()) + len(al["echeances"])
        replis = [f"agenda {q}" for q, b in data["agenda"].items() if q not in ("feries", "local") and "repli" in b]
        replis += [f"alertes {c}" for c, b in al["gmail"].items() if "repli" in b]
        chiffres = (f"priorités {'·'.join(data['priorites'])} | alertes {n_al} | relances {len(data['relances']['dues'])} | "
                    f"replis {', '.join(replis) or 'aucun'}")
        ecrire_journal_routine(racine / "journal/routine.md", f"| MATIN | {quand:%Y-%m-%d %H:%M} | {chiffres} |")
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | matin | {etat_txt} | {chiffres if not blocages else '; '.join(blocages)} |")
    print(("✅ matin fini · " + chiffres) if not blocages else "⛔ matin pas fini")
    for x in blocages:
        print(x)
    return 0 if not blocages else 1


def charger_jobs():
    sp = importlib.util.spec_from_file_location("jobs", ROOT / "socle/jobs.py")
    jobs = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(jobs)
    return jobs


def reperes_carte(racine: Path) -> list[str]:
    """Les repères (emoji de tête de ligne) de la carte « j'y vais ? », lus dans le bloc de templates/fiche-offre.md."""
    gabarit = racine / "templates/fiche-offre.md"
    if not gabarit.exists():                      # le gabarit du moteur, quand l'instance n'a pas le sien
        gabarit = Path(__file__).resolve().parents[1] / "templates/fiche-offre.md"
    t = gabarit.read_text(encoding="utf-8")
    bloc = re.search(r"(?s)## Le format\s*```\s*(.*?)```", t).group(1)
    return [l.split()[0] for l in bloc.splitlines()
            if l.strip() and not l.lstrip().startswith(("###", "•", "…")) and not l.split()[0][0].isalnum()]


def verifier_jobs(racine: Path, aujourd: date, gmails: dict | None) -> Bilan:
    """`done jobs` (spec migration/05-jobs.md §7) : chaque offre de chaque alerte lue a sa ligne dans vues.md, aucune
    alerte marquée lue avant d'être complète, chaque alerte complète marquée lue, chaque GO a sa carte."""
    jobs, b = charger_jobs(), Bilan()
    passe = jobs.lire_passe(racine)
    if not passe or passe.get("date") != aujourd.isoformat():
        b.blocages.append(f"PASSE      aucune recherche des offres (/opportunity) du {aujourd:%d/%m/%Y} ({jobs.PASSE} absent ou d'un autre jour)")
        return b
    cand = racine / jobs.CANDIDATES
    if not cand.exists() or f"{aujourd:%d/%m/%Y}" not in cand.read_text(encoding="utf-8").split("\n", 1)[0]:
        b.blocages.append(f"CANDIDATES {jobs.CANDIDATES} absent ou d'un autre jour")
    sans = [c for c, o in passe["offres"].items() if o["statut"] == "a_lire" and "verdict" not in o]
    if sans:
        b.blocages.append(f"VERDICTS   {len(sans)} candidate(s) sans verdict de radar (étape ③ non jouée) : {', '.join(sans[:5])}")
    texte_vues = (racine / jobs.VUES).read_text(encoding="utf-8") if (racine / jobs.VUES).exists() else ""
    vues = jobs.cles_dans(texte_vues)
    for m in passe["mails"]:
        if m["format"] == "inconnu":
            b.reserves.append(f"format inconnu {m['id']} ({m['de']})")
            continue
        if m["format"] == "collective_recap" and not jobs.recap_lu(passe, m):
            b.reserves.append(f"récapitulatif {m['id']} non lu (session)")
            continue
        manque = [c for c in m["cles"] if not jobs.cle_inscrite(c, passe["offres"].get(c), vues, texte_vues)]
        lu = None if gmails is None else "UNREAD" not in gmails[m["compte"]].libelles(m["id"])
        if manque:
            b.blocages.append(f"VUES       alerte {m['id']} : {len(manque)} offre(s) sans ligne dans vues.md ({', '.join(manque[:3])})")
            if lu and not m["lu_avant"]:
                b.blocages.append(f"LU         alerte {m['id']} marquée lue alors que {len(manque)} offre(s) manquent")
        elif lu is False:
            b.blocages.append(f"NON_LU     alerte {m['id']} complète mais encore non lue (`{instance.commande()} jobs --verdicts … --apply`)")
    reperes = reperes_carte(racine)
    sel = racine / jobs.SELECTION
    texte_sel = sel.read_text(encoding="utf-8") if sel.exists() else ""
    cartes = re.findall(r"(?ms)^### \d+\. .*?(?=^### |^## |\Z)", texte_sel)
    for c, o in passe["offres"].items():
        if o.get("verdict") in ("GO", "A_DISCUTER") and o.get("age") is not None:     # 19/11 : date connue de l'alerte
            carte = next((x for x in cartes if c in jobs.cles_dans(x)), "")
            date_ = next((l for l in carte.splitlines() if l.startswith("🗓️")), "")
            if carte and re.search(r"(?i)non précisée|inconnue", date_):
                b.blocages.append(f"DATE       {c} ({o['entreprise']}) : l'alerte la date d'il y a {o['age']} j, la carte dit « {date_[:60]} »")
        if o.get("verdict") != "GO":
            continue
        carte = next((x for x in cartes if c in jobs.cles_dans(x)), None)
        if carte is None:
            b.blocages.append(f"CARTE      GO {c} ({o['entreprise']}) sans carte « j'y vais ? » dans selection.md")
        elif (absents := [r for r in reperes if r not in carte]):
            b.blocages.append(f"CARTE      GO {c} : carte incomplète, manque {' '.join(absents)}")
    b.chiffres = jobs.compter(passe)
    return b


def main_jobs(a) -> int:
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    jobs = charger_jobs()
    if a.fixtures:
        gmails = {c: jobs.Fixture(m) for c, m in json.loads(a.fixtures.read_text(encoding="utf-8")).items()}
    else:
        cfg = jobs.lire_config(racine)
        gmails = {c: jobs.Gmail(s["adresse"]) for c, s in cfg["sources"].items()}
    b = verifier_jobs(racine, aujourd, gmails)
    quand = datetime.now().astimezone()
    c = b.chiffres
    chiffres = (f"alertes {c['mails']} · offres {c['offres']} · déjà vues {c['deja_vues']} · PASSE méca {c['passe_meca']} · "
                f"radar {c['a_lire']} · GO {c['go']} · à discuter {c['a_discuter']}") if c else "—"
    etat = "OK" if b.ok else f"BLOQUÉ ({len(b.blocages)})"
    reserve = f" · réserves : {'; '.join(b.reserves)}" if b.reserves else ""
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | jobs | {etat} | {chiffres if b.ok else '; '.join(b.blocages)}{reserve} |")
    if b.ok:
        ecrire_journal_routine(racine / "journal/routine.md", f"| JOBS | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ jobs fini · " + chiffres) if b.ok else "⛔ jobs pas fini")
    for x in b.blocages + [f"réserve : {r}" for r in b.reserves]:
        print(x)
    return 0 if b.ok else 1


def main_relance(a) -> int:
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    sp = importlib.util.spec_from_file_location("relance", ROOT / "socle/relance.py")
    relance = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(relance)
    blocages, reserves, c = relance.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | relance | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| RELANCE | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ relance fini · " + chiffres) if not blocages else "⛔ relance pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_demandes(a) -> int:
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("demandes", ROOT / "socle/demandes.py")
    dem = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(dem)
    blocages, reserves, c = dem.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | demandes | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| DEMANDES | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ demandes fini · " + chiffres) if not blocages else "⛔ demandes pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_soir(a) -> int:
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("soir", ROOT / "socle/soir.py")
    soir = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(soir)
    blocages, reserves, c = soir.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | soir | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| SOIR | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ soir fini · " + chiffres) if not blocages else "⛔ soir pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_hebdo(a) -> int:
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("hebdo", ROOT / "socle/hebdo.py")
    hebdo = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(hebdo)
    aujourd = date.fromisoformat(a.date) if a.date else hebdo.tracking.paris_today()
    blocages, reserves, c = hebdo.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | hebdo | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| HEBDO | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ hebdo fini · " + chiffres) if not blocages else "⛔ hebdo pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_veille(a) -> int:
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("veille", ROOT / "socle/veille.py")
    veille = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(veille)
    aujourd = date.fromisoformat(a.date) if a.date else veille.tracking.paris_today()
    blocages, reserves, c = veille.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | veille | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| VEILLE | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ veille fini · " + chiffres) if not blocages else "⛔ veille pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_editorial(a) -> int:
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("editorial", ROOT / "socle/editorial.py")
    ed = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(ed)
    aujourd = date.fromisoformat(a.date) if a.date else ed.tracking.paris_today()
    blocages, reserves, c = ed.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | editorial | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| EDITORIAL | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ editorial fini · " + chiffres) if not blocages else "⛔ editorial pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_module(a, nom: str, etiquette: str | None = None) -> int:
    """`done presse` / `done medias` (équipe média, 03/11/2026) : même contrat que editorial, module socle/<nom>.py."""
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location(nom, ROOT / f"socle/{nom}.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    nom = etiquette or nom                               # `done clean-ordinateur` : le module s'appelle ranger
    aujourd = date.fromisoformat(a.date) if a.date else mod.tracking.paris_today()
    if nom == "aligner" and a.cible:                     # `done aligner job` : un objectif à la fois
        try:
            blocages, reserves, c = mod.verifier(racine, aujourd, a.cible)
        except mod.Refus as e:
            print(f"⛔ {e}")
            return 1
        nom = f"aligner {a.cible}"
    else:
        blocages, reserves, c = mod.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | {nom} | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| {nom.upper()} | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print((f"✅ {nom} fini · " + chiffres) if not blocages else f"⛔ {nom} pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_create_opportunities(a) -> int:
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("prospection", ROOT / "socle/prospection.py")
    pr = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(pr)
    aujourd = date.fromisoformat(a.date) if a.date else pr.tracking.paris_today()
    blocages, reserves, c = pr.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | create-opportunities | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| CREATE-OPPORTUNITIES | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ create-opportunities fini · " + chiffres) if not blocages else "⛔ create-opportunities pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_interview(a) -> int:
    racine = a.racine.resolve()
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("interview", ROOT / "socle/interview.py")
    iv = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(iv)
    aujourd = date.fromisoformat(a.date) if a.date else iv.tracking.paris_today()
    blocages, reserves, c = iv.verifier(racine, aujourd)
    quand = datetime.now().astimezone()
    chiffres = " · ".join(f"{k} {v}" for k, v in c.items())
    reserve = f" · réserves : {'; '.join(reserves)}" if reserves else ""
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | interview | {etat} | {chiffres if not blocages else '; '.join(blocages)}{reserve} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| INTERVIEW | {quand:%Y-%m-%d %H:%M} | {chiffres}{reserve} |")
    print(("✅ interview fini · " + chiffres) if not blocages else "⛔ interview pas fini")
    for x in blocages + [f"réserve : {r}" for r in reserves]:
        print(x)
    return 0 if not blocages else 1


def main_opportunite(a) -> int:
    racine = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    if not a.cible:
        print("⛔ done opportunite <fiche> : chemin de l'opportunité manquant")
        return 1
    sys.path[:0] = [str(ROOT / "socle")]
    sp = importlib.util.spec_from_file_location("opportunite", ROOT / "socle/opportunite.py")
    opp = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(opp)
    blocages = opp.verifier(racine, a.cible, aujourd)
    quand = datetime.now().astimezone()
    etat = "OK" if not blocages else f"BLOQUÉ ({len(blocages)})"
    ecrire_journal(a.journal, f"| {quand:%Y-%m-%d %H:%M} | opportunite | {etat} | {a.cible if not blocages else '; '.join(blocages)} |")
    if not blocages:
        ecrire_journal_routine(racine / "journal/routine.md", f"| OPPORTUNITE | {quand:%Y-%m-%d %H:%M} | {a.cible} |")
    print(f"✅ opportunite fini · {a.cible}" if not blocages else "⛔ opportunite pas fini")
    for x in blocages:
        print(x)
    return 0 if not blocages else 1


def ecrire_journal_routine(chemin: Path, ligne: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    _ajouter_ligne(chemin, ligne)


def main(argv: list[str] | None = None) -> int:
    """La fin vérifiée, puis — à code 0 seulement — la question du bilan (25/11/2026) : toute commande qui va au bout
    demande « tout s'est bien passé ? ». Une commande pas finie ne la pose pas ; une photo de début non plus."""
    code = _main(argv)
    args = list(sys.argv[1:] if argv is None else argv)
    if code == 0 and args and "--debut" not in args and "--json" not in args:
        sys.path[:0] = [str(ROOT / "socle")]
        import bilan
        try:
            import instance
            cli = instance.cli()
        except Exception:
            cli = "python3 scripts/solo.py"
        if args[0] in COMMANDES:                         # 28/11 : le travail de la commande enregistré dans git (enregistrer.py)
            import enregistrer
            try:
                ligne = enregistrer.apres_commande(DONNEES, args[0])
            except Exception as e:                       # jamais une fin refusée pour ça : on le dit
                ligne = f"⚠️ enregistrement dans git impossible : {e}"
            if ligne:
                print(ligne)
        print(bilan.question(args[0], cli))
    return code


COMMANDES = ["inbox", "menage", "matin", "jobs", "relance", "opportunite", "demandes", "soir", "hebdo", "veille", "editorial",
             "create-opportunities", "interview", "presse", "medias", "aligner", "experts", "formation", "objectif", "outils",
             "video", "business-plan", "scan", "clean-ordinateur", "clean-bureau", "boussole", "promoter"]
PAR_MODULE = {"experts": "experts", "formation": "formation", "objectif": "objectif", "outils": "outils", "boussole": "boussole",
              "video": "video", "scan": "scan", "business-plan": "bp", "clean-ordinateur": "ranger", "clean-bureau": "ranger",
              "promoter": "promoter_fin"}


def main_perso(args: list[str]) -> int:
    """`done <nom>` pour un skill ou une commande PERSONNELS (inscrits dans config/perso.yml) — 27/11/2026, contribution C-005 :
    « aucune commande ne finit à moitié » valait pour le moteur seul, un skill personnel ne pouvait pas déclarer sa fin.
    Fin VÉRIFIÉE si le dossier du skill porte un `fin.py` (lancé depuis l'instance : code 0 = fini, sinon ses dernières
    lignes disent ce qui manque) ; sinon fin DÉCLARÉE par `--resultat "…"` (le récapitulatif en une phrase), sans quoi
    rien n'est fini. Une ligne dans journal/commandes.md dans les deux cas."""
    import subprocess
    p = argparse.ArgumentParser(prog="done <nom personnel>")
    p.add_argument("nom")
    p.add_argument("--resultat", default="", help="ce qui est fini, en une phrase (sans fin.py)")
    p.add_argument("--racine", type=Path, default=DONNEES)
    p.add_argument("--journal", type=Path)
    a = p.parse_args(args)
    racine = a.racine.resolve()
    journal = a.journal or racine / "journal/commandes.md"
    sys.path[:0] = [str(ROOT / "socle")]
    import perso
    try:
        entree = next((e for e in perso.lire(racine)
                       if Path(str(e["chemin"]).rstrip("/")).stem == a.nom or Path(str(e["chemin"]).rstrip("/")).name == a.nom), None)
    except perso.Refus as e:
        print(f"⛔ {e}")
        return 2
    if entree is None:
        print(f"⛔ « {a.nom} » n'est ni une commande de solo ({', '.join(COMMANDES)}) ni un skill ou une commande inscrits "
              f"dans {perso.REGISTRE} (`perso inscrire`).")
        return 2
    fin = racine / str(entree["chemin"]).rstrip("/") / "fin.py"
    if entree.get("type") == "skill" and fin.is_file():
        try:
            r = subprocess.run([sys.executable, str(fin)], cwd=racine, capture_output=True, text=True, timeout=600)
            sortie = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
            ok, detail = r.returncode == 0, " · ".join(sortie[-3:]) or f"fin.py : code {r.returncode}"
        except subprocess.TimeoutExpired:
            ok, detail = False, "fin.py n'a pas répondu en 10 min"
        genre = "fin vérifiée (fin.py)"
    elif a.resultat.strip():
        try:                                             # séance d'essai du 05/12 (6) : un chemin de fichier gardé comme résultat
            dit = " ".join(instance.texte_dit(a.resultat, "--resultat").split())
        except OSError as e:
            print(f"⛔ rien n'est écrit : {e}")
            return 2
        ok, detail, genre = True, dit.replace("|", "/"), "fin déclarée"
    else:
        print(f"⛔ {a.nom} pas fini — dis ce qui est fini : `done {a.nom} --resultat \"…\"` (le récapitulatif en une phrase), "
              f"ou pose un fin.py dans le dossier du skill pour une fin vérifiée.")
        return 1
    quand = datetime.now().astimezone()
    ecrire_journal(journal, f"| {quand:%Y-%m-%d %H:%M} | {a.nom} (perso) | {'OK' if ok else 'BLOQUÉ'} | {genre} : {detail} |")
    print(f"✅ {a.nom} fini · {genre} · {detail}" if ok else f"⛔ {a.nom} pas fini · {detail}")
    return 0 if ok else 1


def _main(argv: list[str] | None = None) -> int:
    brut = list(sys.argv[1:] if argv is None else argv)
    if brut and not brut[0].startswith("-") and brut[0] not in COMMANDES:
        return main_perso(brut)
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("commande", choices=COMMANDES)
    p.add_argument("cible", nargs="?", help="opportunite : chemin de la fiche · aligner : l'objectif (tous sinon)")
    p.add_argument("--debut", action="store_true", help="photo de début de passe, rien n'est vérifié")
    p.add_argument("--config", type=Path, default=DONNEES / "config/tri.yml")
    p.add_argument("--file", type=Path, default=DONNEES / "journal/courrier/a-traiter.md")
    p.add_argument("--photo", type=Path, help="défaut : journal/courrier/done-inbox-<compte>.json (gitignoré)")
    p.add_argument("--journal", type=Path, default=DONNEES / "journal/commandes.md")
    p.add_argument("--fixtures", type=Path)
    p.add_argument("--jeton", type=Path)
    p.add_argument("--sans-lint", action="store_true", help="accepter des brouillons non lintés (réserve journalisée)")
    p.add_argument("--racine", type=Path, default=DONNEES, help="où lire les échanges et la config du lint (tests)")
    p.add_argument("--date", help="date de référence du lint AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--expediteurs", type=Path, default=DONNEES / "config/expediteurs.yml", help="menage")
    p.add_argument("--lot-valide", type=Path, default=DONNEES / "journal/menage-lot-valide.json", help="menage")
    p.add_argument("--journal-menage", type=Path, default=DONNEES / "journal/courrier/menage-journal.jsonl", help="menage")
    a = p.parse_args(argv)

    if a.commande == "matin":
        return main_matin(a)
    if a.commande == "jobs":
        return main_jobs(a)
    if a.commande == "relance":
        return main_relance(a)
    if a.commande == "opportunite":
        return main_opportunite(a)
    if a.commande == "demandes":
        return main_demandes(a)
    if a.commande in PAR_MODULE:                         # commande → socle/<module>.py ; l'étiquette du journal reste la commande
        m = PAR_MODULE[a.commande]
        return main_module(a, m, a.commande if m in ("ranger", "promoter_fin") else None)
    if a.commande == "soir":
        return main_soir(a)
    if a.commande == "hebdo":
        return main_hebdo(a)
    if a.commande == "veille":
        return main_veille(a)
    if a.commande == "editorial":
        return main_editorial(a)
    if a.commande == "create-opportunities":
        return main_create_opportunities(a)
    if a.commande == "interview":
        return main_interview(a)
    if a.commande in ("presse", "medias", "aligner"):
        return main_module(a, a.commande)
    cfg = tri.charger_config(a.config)
    if a.commande == "menage":
        return main_menage(a, cfg)
    photo = a.photo or DONNEES / "journal/courrier" / f"done-inbox-{cfg['compte']}.json"
    g = Fixtures(a.fixtures) if a.fixtures else Lecture(cfg["adresse"], a.jeton or tri.jeton_par_defaut(cfg))
    maintenant = datetime.now(timezone.utc)

    if a.debut:
        c = g.compteur_inbox()
        photo.parent.mkdir(parents=True, exist_ok=True)
        photo.write_text(json.dumps({"quand": maintenant.isoformat(timespec="seconds"), "non_lus": c["threadsUnread"],
                                     "brouillons": g.brouillons()}), encoding="utf-8")
        print(f"Début de passe ({cfg['compte']}) : {c['threadsUnread']} non lus sur {c['threadsTotal']} en réception.")
        lots = tri.conseil_lots(min(c["threadsTotal"], 200), c["threadsTotal"], 200)   # C-071 C : le défaut de tri.py
        if lots:
            print(lots)
        return 0

    debut = json.loads(photo.read_text(encoding="utf-8")) if photo.exists() else None
    b = verifier_inbox(g, cfg, debut, lire_file(a.file), a.sans_lint, a.racine.resolve(),
                       date.fromisoformat(a.date) if a.date else None)
    ecrire_journal(a.journal, ligne_journal(b, cfg["compte"], maintenant.astimezone()))
    if a.json:
        print(json.dumps({"ok": b.ok, "blocages": b.blocages, "reserves": b.reserves, "chiffres": b.chiffres},
                         ensure_ascii=False, indent=1))
    else:
        print(("✅ inbox fini" if b.ok else "⛔ inbox pas fini") + f" · {ligne_journal(b, cfg['compte'], maintenant.astimezone())}")
        for x in b.blocages + [f"réserve : {r}" for r in b.reserves]:
            print(x)
    if b.ok and photo.exists():
        photo.unlink()                                   # la passe est close : la photo suivante repart de zéro
    return 0 if b.ok else 1


if __name__ == "__main__":
    sys.exit(main())
