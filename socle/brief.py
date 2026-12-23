#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pyyaml>=6",
#   "google-api-python-client>=2.100",
#   "pysocks>=1.7",
#   "google-auth>=2.20",
# ]
# ///
"""Le brief du matin : `solo brief` (migration Phase 5, spec `migration/05-matin.md`, GO du 28/10).

Calcule sans LLM les quatre blocs de `/morning-routine` et écrit `_vues/brief-du-jour.md` (vue générée : données en
frontmatter, écran et détail dans le corps). La session ne fait qu'un passage de jugement : elle choisit les
3 priorités parmi les candidates (`--priorites`), jamais en dehors, et peut réécrire la reco (`--reco`).

- ① agenda    : Google Agenda pro (+ fériés) et perso (= famille), aujourd'hui et demain jusqu'à midi, en lecture
                seule par les jetons de workspace-mcp ; sans portée agenda → `(repli)`, jamais « rien » ;
                plus les dates locales (réunions des fiches, `journal/courrier/perso-a-faire.md`).
- ② candidates: rangées par `00-boussole/priorites.md` (`ordre:`), au plus 8 ; une action bloquée n'en est jamais une,
                l'action qui la débloque, si. Les ROUTINES DUES (veille des offres, passe de chaque boîte de
                `config/comptes.yml`, sortant) s'y ajoutent hors plafond : jamais coupées (19/11 : la veille, rang 4,
                tombait sous le plafond chaque matin ; 6 jours sans /jobs, 53 alertes non lues).
                Chaque routine n'existe que si son module est actif (28/11) : la veille avec `jobs`, les boîtes avec
                `email`, le sortant avec `pipeline`. Sans boîte ni prospection, le matin n'en parle pas ; sans rien
                de planifié, il le dit et demande ce qui compte (tests/test_matin.py lit les mots affichés).
- ③ alertes   : `config/alertes.yml` (critique, incident) sur les fils des dernières 24 h des deux boîtes, lignes 🔐
                ouvertes de la file, échéances datées dès J-`des_j`.
- ④ relances  : `fiches.relances` (même calcul que `_vues/relances-du-jour.md`) dues, et à venir ≤ J+3 ; les
                actions bloquées en une ligne 🔒.

Lecture seule partout : aucun appel Gmail ni Agenda qui écrit (vérifié par tests/test_brief.py).

Usage :
  python3 scripts/solo.py brief                          # calcule et écrit la vue
  python3 scripts/solo.py brief --priorites ID1,ID2,ID3  # le choix de la session (+ --reco "…")
  python3 scripts/solo.py brief --fixtures f.json --date 2026-10-29   # hors ligne (tests)
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import boussole, brief_accueil, connecteur_google  # noqa: E401,E402  (premier matin F4, phrase du courrier F3)
import cloture, construire, echeance as echeance_m, fiches, fils_attente, infra, instance, retours, tracking  # noqa: E401,E402  (C-034, C-036 F, C-066)

VUE = Path("_vues/brief-du-jour.md")
FERIES = "fr.french#holiday@group.v.calendar.google.com"
PORTEE_AGENDA = ("https://www.googleapis.com/auth/calendar.readonly", "https://www.googleapis.com/auth/calendar")
MAX_CANDIDATES = 8
PAR_RANG = 3            # sans plafond par rang, le rang 1 prend 7 des 8 places (mesuré le 28/10) : l'ordre 1→4 devient « rang 1 seul »
LIGNE_FILE = re.compile(r"^- \[ \] #(\d+) · (.*)$")
GLYPHES = ("💰", "📨", "🧾", "🔐", "⚙️", "🤝")
JJMM = re.compile(r"\b(\d{1,2})/(\d{1,2})\b")


class Refus(ValueError):
    pass


# ─────────────────────────────── sources externes (lecture seule) ───────────────────────────────

class Google:
    """Deux lectures et rien d'autre : threads.list/get(metadata) et events.list."""

    def __init__(self, adresse: str, jeton: Path):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        self.creds = Credentials.from_authorized_user_file(str(jeton))
        if not self.creds.valid:
            self.creds.refresh(Request())                 # en mémoire seulement : le fichier n'est jamais réécrit
        self.adresse = adresse

    def agenda_permis(self) -> bool:
        return any(p in (self.creds.scopes or []) for p in PORTEE_AGENDA)

    def fils_24h(self, maximum: int = 200) -> list[dict]:
        from googleapiclient.discovery import build
        t = build("gmail", "v1", credentials=self.creds, cache_discovery=False).users().threads()
        ids = [x["id"] for x in t.list(userId="me", q="newer_than:1d", maxResults=maximum).execute(num_retries=instance.REPRISES).get("threads", [])]
        return [t.get(userId="me", id=i, format="metadata", metadataHeaders=["From", "Subject", "Date"]).execute(num_retries=instance.REPRISES)
                for i in ids]

    def evenements(self, calendrier: str, debut: datetime, fin: datetime) -> list[dict]:
        from googleapiclient.discovery import build
        e = build("calendar", "v3", credentials=self.creds, cache_discovery=False).events()
        rep = e.list(calendarId=calendrier, timeMin=debut.isoformat(), timeMax=fin.isoformat(),
                     singleEvents=True, orderBy="startTime", maxResults=50).execute(num_retries=instance.REPRISES)
        return rep.get("items", [])


def _evt(e: dict) -> dict:
    d = e.get("start", {})
    return {"debut": d.get("dateTime", d.get("date", ""))[:16].replace("T", " "), "titre": e.get("summary") or "(sans titre)"}


def sources_live(root: Path, aujourd: date) -> dict:
    """Même forme que les fixtures : {agenda: {pro, famille, feries}, gmail: {pro, perso}, erreurs: {…}}."""
    comptes = comptes_instance(root)
    quoi_de = {compte: quoi for quoi, compte in agendas(root)}
    tz = datetime.now().astimezone().tzinfo
    debut = datetime.combine(aujourd, time(0), tz)
    fin = datetime.combine(aujourd + timedelta(days=1), time(12), tz)
    src = {"agenda": {}, "gmail": {}, "erreurs": {}}
    for compte in boites_suivies(root):
        quoi = quoi_de.get(compte)
        adresse = (comptes[compte] or {}).get("adresse") or ""
        jeton = Path.home() / ".google_workspace_mcp/credentials" / f"{adresse}.json"
        if not jeton.exists():
            src["erreurs"][compte] = connecteur_google.sans_jeton(root, adresse)
            continue
        try:
            g = Google(adresse, jeton)
            src["gmail"][compte] = fils_attente.relire(g, root, compte, src)   # + chaque fil en attente (C-048)
            if quoi is None:                              # une boîte de plus : son courrier est lu, pas son agenda
                continue
            if g.agenda_permis():
                src["agenda"][quoi] = [_evt(e) for e in g.evenements("primary", debut, fin)]
                if quoi == agendas(root)[0][0]:
                    src["agenda"]["feries"] = [_evt(e) for e in g.evenements(FERIES, debut, fin)]
            else:
                src["erreurs"][f"agenda_{quoi}"] = "autorisation agenda absente (Q1 A : nouvelle autorisation à faire)"
        except Exception as x:                            # une source en panne = un repli dit, jamais un zéro
            src["erreurs"][compte] = f"{type(x).__name__} : {str(x)[:120]}"
    return src


# ─────────────────────────────── lectures locales ───────────────────────────────

def _lire(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def lire_file(root: Path) -> list[dict]:
    out = []
    for ligne in _lire(root / "journal/courrier/a-traiter.md").splitlines():
        m = LIGNE_FILE.match(ligne.strip())
        if m:                                             # le glyphe : le premier segment qui en est un (« 💰? » compris)
            segs = [x.strip() for x in m[2].split(" · ")]
            g = next((x.rstrip("?") for x in segs if x.rstrip("?") in GLYPHES), "?")
            out.append({"n": int(m[1]), "glyphe": g, "incertain": f"{g}?" in segs, "texte": m[2]})
    return out


def _qui_veut(texte: str) -> str:
    qui = re.search(r"Qui : ([^·]+)", texte)
    veut = re.search(r"Veut : ([^·]+)", texte)
    return " — ".join(x[1].strip() for x in (qui, veut) if x) or texte[:80]


def derniere_passe(root: Path, compte: str) -> str | None:
    """Date-heure de la dernière passe : journal du courrier (ligne PASSE) ou journal des commandes (`done inbox`)."""
    vus = []
    journal = "journal.md" if compte == "pro" else f"journal-{compte}.md"
    for ligne in _lire(root / "journal/courrier" / journal).splitlines():
        c = [x.strip() for x in ligne.split("|")]
        if len(c) > 2 and c[1] == "PASSE":
            vus.append(c[2][:16])
    for ligne in _lire(root / "journal/commandes.md").splitlines():
        c = [x.strip() for x in ligne.split("|")]
        if len(c) > 3 and c[2].startswith(f"inbox ({compte})") and c[3] == "OK":
            vus.append(c[1][:16])
    return max(vus) if vus else None


def dernier_sortant(root: Path) -> str | None:
    dates = [c[2] for c in ([x.strip() for x in l.split("|")] for l in _lire(root / "journal/routine.md").splitlines())
             if len(c) > 2 and c[1] == "SORTANT" and fiches.DATE.match(c[2][:10])]
    return max(dates)[:10] if dates else None


def matin_du_jour(root: Path, aujourd: date) -> str | None:
    for ligne in reversed(_lire(root / "journal/routine.md").splitlines()):
        c = [x.strip() for x in ligne.split("|")]
        if len(c) > 2 and c[1] == "MATIN" and c[2].startswith(aujourd.isoformat()):
            return c[2][11:16]
    return None


def comptes_instance(root: Path) -> dict:
    """Toutes les boîtes déclarées à l'installation (`config/comptes.yml`), pas seulement « pro » et « perso »."""
    p = root / "config/comptes.yml"
    return ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("comptes") or {}) if p.exists() else {}


def modules_instance(root: Path) -> set[str] | None:
    """Les modules actifs (`config/instance.yml` § modules). None quand l'instance ne le dit pas (née avant `init`) :
    tout est alors supposé actif, comme avant le 28/11."""
    import modules                                        # une seule lecture des modules actifs (28/11, W6)
    try:
        actifs = modules.actifs(root)
    except (OSError, ValueError, yaml.YAMLError):
        return None
    return set(actifs) or None


def avec(root: Path, module: str) -> bool:
    m = modules_instance(root)
    return m is None or module in m


def boites_suivies(root: Path) -> list[str]:
    """Les boîtes dont le matin lit le courrier (28/11/2026) : « pro » et « perso » quand elles existent (comme
    avant), sinon celles que l'instance déclare ; aucune sans module courrier ou sans boîte. Le matin ne parle jamais
    d'une boîte que l'utilisateur n'a pas."""
    if not avec(root, "email"):
        return []
    declarees = list(comptes_instance(root))
    return [c for c in ("pro", "perso") if c in declarees] or declarees


def agendas(root: Path) -> list[tuple[str, str]]:
    """(nom affiché, boîte) : l'agenda de la boîte pro, et celui de la boîte perso sous le nom « famille »."""
    suivies = boites_suivies(root)
    out = [(("famille" if c == "perso" else c), c) for c in suivies if c in ("pro", "perso")]
    return out or [(c, c) for c in suivies[:1]]


def routines_dues(root: Path, aujourd: date, sortant: str | None) -> list[dict]:
    """Le socle du jour : ce qui se fait chaque jour et ne tombe jamais sous le plafond des candidates.
    Une boîte est due quand sa dernière passe n'est pas d'aujourd'hui (module courrier seulement) ; la veille, quand
    la sélection n'est pas du jour (module jobs seulement) ; le sortant, après 2 jours sans contact sortant (module
    de prospection seulement : 28/11, un auteur sans prospection se voyait recommander le sortant chaque matin)."""
    out = []
    if (root / "config/jobs.yml").is_file() and not veille_du_jour(root, aujourd) and connecteur_google.branchee(root):   # F12
        out.append({"id": "VEILLE", "titre": "veille des offres du jour", "commande": "/opportunity",
                    "source": "journal/veille-offres/selection.md"})
    for compte, c in (comptes_instance(root) if avec(root, "email") and connecteur_google.branchee(root) else {}).items():
        der = derniere_passe(root, compte)
        if der is None or der[:10] < aujourd.isoformat():
            out.append({"id": f"BOITE-{str(compte).upper()}", "titre": f"passe de la boîte {compte} (dernière : {der[:10] if der else 'jamais'})",
                        "commande": (c or {}).get("commande") or f"/inbox --compte {compte}", "source": "config/comptes.yml"})
    if avec(root, "pipeline") and brief_accueil.sortant_voulu(root) and (sortant is None or (aujourd - date.fromisoformat(sortant)).days >= 2):
        out.append({"id": "SORTANT", "titre": f"le sortant du jour (dernier : {sortant or 'jamais'})", "commande": None,
                    "source": "journal/routine.md"})
    out += retours.routine(root, aujourd) if avec(root, "marketing") else []      # C-034 : un rythme quotidien choisi
    return out


def veille_du_jour(root: Path, aujourd: date) -> bool:
    premiere = _lire(root / "journal/veille-offres/selection.md").splitlines()[:1]
    return bool(premiere) and aujourd.strftime("%d/%m/%Y") in premiere[0]


def _jjmm(texte: str, aujourd: date) -> list[date]:
    out = []
    for j, m in JJMM.findall(texte):
        try:
            d = date(aujourd.year, int(m), int(j))
        except ValueError:
            continue
        out.append(d)
    return out


def dates_locales(root: Path, aujourd: date, tout: list) -> list[dict]:
    jours = {aujourd, aujourd + timedelta(days=1)}
    out = []
    for ligne in _lire(root / "journal/courrier/perso-a-faire.md").splitlines():
        if ligne.startswith("- [ ]") and any(d in jours for d in _jjmm(ligne, aujourd)):
            out.append({"quand": min(d for d in _jjmm(ligne, aujourd) if d in jours).isoformat(),
                        "titre": ligne[6:].strip()[:100], "source": "perso-a-faire"})
    for rel, fm in tout:
        if fm.get("type") == "reunion" and fm.get("statut") == "prevue" and str(fm.get("date") or "")[:10] in {d.isoformat() for d in jours}:
            out.append({"quand": str(fm["date"]), "titre": fm.get("objet") or fm.get("resume"), "source": rel})
    return sorted(out, key=lambda x: x["quand"])


def preparations_manquantes(root: Path, tout: list) -> list[dict]:
    reunions = {(str(Path(r).parent.parent), str(f.get("opportunite") or "").strip("[]"))
                for r, f in tout if f.get("type") == "reunion"}
    out = []
    for rel, fm in tout:
        if fm.get("type") != "opportunite" or fm.get("statut") != "ouverte" or fm.get("etape") not in ("entretien", "negociation"):
            continue
        org, stem = str(Path(rel).parent), Path(rel).stem
        if (org, stem) in reunions or (root / org / "annexes" / stem / "fiche-entretien.md").exists():
            continue
        out.append({"id": stem, "titre": f"préparer l'entretien : {fm.get('resume')}", "source": rel})
    return out


# ─────────────────────────────── les quatre blocs ───────────────────────────────

def _bloquees(etat: dict) -> dict[str, list[str]]:
    return {a["id"]: tracking.unresolved(a, etat) for a in etat["actions"]
            if a["status"] not in tracking.TERMINAL and (a["status"] == "bloquee" or tracking.unresolved(a, etat))}


def demain_du_soir(root: Path, aujourd: date) -> dict | None:
    """La ligne « demain, d'abord » du dernier `/evening-routine` (jusqu'à 4 jours avant : un vendredi vaut pour le lundi)."""
    for k in range(1, 5):
        p = root / "journal/soir" / f"{(aujourd - timedelta(days=k)).isoformat()}.md"
        if p.is_file():
            texte = str(fiches.lire(p)[0].get("demain") or "").strip()
            return {"texte": texte, "source": str(p.relative_to(root))} if texte else None
    return None


def echeance(a: dict, aujourd: date) -> tuple[int, str, str] | None:
    """(jours restants, mots, date) pour une action dont l'échéance est datée : `due.date`, ou `due.text` quand c'est
    une date (les jalons de /okr l'écrivent ainsi) ; None pour une échéance en mots ou absente."""
    due = a.get("due") or {}
    brut = str(due.get("date") or due.get("text") or "")[:10]
    if not fiches.DATE.match(brut):
        return None
    try:
        d = date.fromisoformat(brut)
    except ValueError:
        return None
    reste = (d - aujourd).days
    mots = (f"en retard de {-reste} j" if reste < 0 else "échéance aujourd'hui" if reste == 0 else "échéance demain"
            if reste == 1 else f"échéance {JOURS[d.weekday()]} {d.day}/{d.month} (J-{reste})")
    return reste, mots, d.isoformat()


def cap_du_moment(root: Path, maintenant: datetime) -> list[dict]:
    """Les projets du cap dans l'ordre qui vaut à cet instant (socle/boussole.py) ; [] sans cap. Un cap illisible
    arrête le matin : un ordre ne se devine pas."""
    try:
        cap = boussole.lire_cap(root)
        if cap is None:
            return []
        boussole.valider(cap)
    except boussole.Refus as e:
        raise Refus(f"00-boussole/cap.md : {e}")
    return boussole.ordre_projets(cap, maintenant)


def _formations_dues(root: Path, aujourd: date, ajoute) -> None:
    """La séance due de chaque formation en cours devient une candidate (28/11 : elle n'était qu'une ligne sous
    l'écran). Les jalons de /okr, eux, sont déjà des actions du suivi : ils remontent par leur revue et, datés,
    par leur échéance. Le matin ne tombe jamais pour une formation illisible."""
    if (root / "formations").is_dir():
        try:
            import formation
            for x in formation.etat(root, aujourd):
                if x.get("statut") == "en_cours" and (x.get("due") or x.get("planning_illisible")):
                    ajoute("formation_due", {"id": f"FORM-{x.get('slug') or x['sujet']}", "priorite": 50, "date": "",
                                             "titre": x["matin"], "source": "formations"})
        except Exception:
            pass


def candidates(root: Path, aujourd: date, etat: dict, file_: list[dict], tout: list, sortant: str | None,
               routines: list[dict] | None = None, maintenant: datetime | None = None) -> list[dict]:
    ordre = (fiches.lire(root / "00-boussole/priorites.md")[0] or {}).get("ordre") or []
    if not ordre:
        raise Refus("00-boussole/priorites.md : bloc `ordre:` absent, le rang des candidates ne se devine pas")
    bloquees = _bloquees(etat)
    actives = {a["id"]: a for a in etat["actions"] if a["status"] not in tracking.TERMINAL}
    par_source: dict[str, list[dict]] = {}
    projets = cap_du_moment(root, maintenant or datetime.combine(aujourd, time(9)))
    rang_projet = {p["id"]: k for k, p in enumerate(projets)}     # le cap départage deux actions de la même famille

    def ajoute(source, c):
        par_source.setdefault(source, []).append(c)

    def rang_de(a: dict) -> int:
        return rang_projet.get(a.get("project_id"), len(rang_projet))

    for a in actives.values():
        rv = (a.get("review") or {}).get("date")
        if a["id"] not in bloquees and rv and date.fromisoformat(rv) <= aujourd:
            ajoute("etat_revue_due", {"id": a["id"], "titre": a["title"], "priorite": a.get("priority", 50), "date": rv,
                                      "source": "suivi/etat.json", "projet": rang_de(a), "projet_id": a.get("project_id")})
        ech = echeance(a, aujourd)
        if a["id"] not in bloquees and ech and ech[0] <= 7:       # une échéance remonte par sa date, sans être classée
            ajoute("etat_echeance", {"id": a["id"], "titre": f"{a['title']} — {ech[1]}", "priorite": a.get("priority", 50),
                                     "date": ech[2], "source": "suivi/etat.json", "projet": rang_de(a), "projet_id": a.get("project_id"),
                                     "reste": ech[0]})
    for bid, deps in sorted(bloquees.items()):
        for d in deps:
            if d in actives and d not in bloquees:
                ajoute("etat_debloque", {"id": d, "titre": f"{actives[d]['title']} (débloque {bid})",
                                         "priorite": actives[d].get("priority", 50), "projet": rang_de(actives[d]),
                                         "projet_id": actives[d].get("project_id"),
                                         "date": (actives[d].get("review") or {}).get("date") or "9999", "source": "suivi/etat.json"})
    for p in projets:                                             # un projet du cap sans action ouverte : jamais un vide
        if not boussole.prochain_geste(etat, p["id"]):
            ajoute("projet_sans_action", {"id": f"PROJET-{p['id']}", "titre": f"{p['nom']} — premier geste à dire",
                                          "priorite": 50, "date": "", "source": "00-boussole/cap.md",
                                          "projet": rang_projet[p["id"]], "projet_id": p["id"]})
    _formations_dues(root, aujourd, ajoute)
    for l in file_:
        ajoute(f"file_{l['glyphe']}", {"id": f"file#{l['n']}", "titre": _qui_veut(l["texte"]), "priorite": 50,
                                       "date": "", "source": "journal/courrier/a-traiter.md"})
    for c in preparations_manquantes(root, tout):
        ajoute("entretien_sans_preparation", {**c, "priorite": 0, "date": ""})
    if (root / "config/jobs.yml").is_file() and not veille_du_jour(root, aujourd) and connecteur_google.branchee(root):
        ajoute("veille_pas_faite", {"id": "VEILLE", "titre": "veille des offres du jour (/opportunity)", "priorite": 50, "date": "",
                                    "source": "journal/veille-offres/selection.md"})
    if avec(root, "pipeline") and brief_accueil.sortant_voulu(root) and (sortant is None or (aujourd - date.fromisoformat(sortant)).days >= 2):
        ajoute("sortant_2j", {"id": "SORTANT", "titre": f"le sortant du jour (dernier : {sortant or 'jamais'})", "priorite": 50,
                              "date": sortant or "", "source": "journal/routine.md"})
    out, vus = [], set()
    if (d := demain_du_soir(root, aujourd)):        # spec 05-soir Q4 A : « demain, d'abord » passe avant le calcul
        out.append({"rang": 0, "id": "DEMAIN", "titre": d["texte"], "source": d["source"]})
        vus.add("DEMAIN")
    for p in projets:                               # ce que l'utilisateur a fait passer devant (un jour, une matinée, jusqu'à une date)
        if p["raison"] is None:
            continue
        g = boussole.prochain_geste(etat, p["id"])
        c = {"rang": "cap", "id": g["id"] if g else f"PROJET-{p['id']}", "source": "00-boussole/cap.md", "projet_id": p["id"],
             "titre": f"{p['nom']} — {g['texte'] if g else 'premier geste à dire'}", "projet": p["nom"],
             "pourquoi": boussole.raison_en_mots(p["raison"])}
        if c["id"] not in vus:
            vus.add(c["id"])
            out.append(c)
    for c in sorted(par_source.get("etat_echeance", []), key=lambda c: (c["reste"], c["id"])):
        if c["reste"] <= 1 and c["id"] not in vus:  # à rendre demain, aujourd'hui, ou en retard : visible même derrière un jour réservé
            vus.add(c["id"])
            out.append({"rang": "échéance", "id": c["id"], "titre": c["titre"], "source": c["source"],
                        **({"projet_id": c["projet_id"]} if c.get("projet_id") else {})})
    lois = (boussole.table().get("priorites") or {})
    for r in sorted(ordre, key=lambda x: x["rang"]):
        # l'ordre et les titres sont ceux de l'utilisateur ; les sources d'une clé connue suivent aussi le moteur
        # (28/11 : une instance installée avant une source neuve la recevait jamais, ses sources étant recopiées)
        sources = list(dict.fromkeys([*(r.get("sources") or []), *((lois.get(r.get("cle")) or {}).get("sources") or [])]))
        groupe = [c for s in sources for c in par_source.get(s, [])]
        pris = 0
        # décision du 28/11 (sécurisation, option A) : la priorité d'abord ; l'ordre durable du cap ne départage
        # que deux actions de même priorité. Ce qu'il fait passer devant (un jour, une matinée, une date) est déjà sorti
        # plus haut, au rang `cap`. Une action urgente d'un projet second ne sort donc jamais de l'écran.
        for c in sorted(groupe, key=lambda c: (c["priorite"], c.get("projet", 0), c["date"] or "9999", c["id"])):
            if c["id"] not in vus and pris < PAR_RANG:
                pris += 1
                vus.add(c["id"])
                out.append({"rang": r["rang"], "id": c["id"], "titre": c["titre"], "source": c["source"],
                            **({"projet_id": c["projet_id"]} if c.get("projet_id") else {})})
    out = out[:MAX_CANDIDATES]
    pris = {c["id"] for c in out}
    out += [{"rang": "routine", "id": r["id"], "titre": r["titre"], "source": r["source"]}
            for r in routines or [] if r["id"] not in pris]          # hors plafond : une routine due n'est jamais coupée
    return out


def _de(thread: dict) -> tuple[str, str]:
    h = {x["name"].lower(): x["value"] for x in (thread.get("messages") or [{}])[0].get("payload", {}).get("headers", [])}
    m = re.search(r"<([^>]+)>", h.get("from", ""))
    return (m[1] if m else h.get("from", "")).strip().lower(), h.get("subject", "")


def alertes(root: Path, aujourd: date, src: dict, file_: list[dict], maintenant: datetime) -> dict:
    cfg = yaml.safe_load((root / "config/alertes.yml").read_text(encoding="utf-8"))
    outils = [o for o in cfg.get("outils", []) if o.get("niveau") in ("critique", "incident")]
    bloc = {"gmail": {}, "file": [], "echeances": []}
    for compte in boites_suivies(root):
        fils = (src.get("gmail") or {}).get(compte)
        if fils is None:
            bloc["gmail"][compte] = {"repli": (src.get("erreurs") or {}).get(compte, "boîte non lue")}
            continue
        regles = [o for o in outils if o.get("boite") == compte]
        trouve = []
        for t in fils:
            de, objet = _de(t)
            for o in regles:
                motifs = o.get("de") if isinstance(o.get("de"), list) else None
                if motifs is None and o.get("de"):        # `a_relever` : pas d'expéditeur, pas de détection
                    continue
                if motifs and not any(fnmatch.fnmatch(de, m.lower()) for m in motifs):
                    continue
                if o.get("objet") and not re.search(o["objet"], objet):
                    continue
                if not motifs and not o.get("objet"):
                    continue
                trouve.append({"outil": o["outil"], "niveau": o["niveau"], "objet": objet[:90], "fil": t.get("id"),
                               "projets": o.get("projets")})
                break
        bloc["gmail"][compte] = {"lu_a": maintenant.strftime("%H:%M"), "fils_lus": len(fils), "regles": len(regles),
                                 "alertes": trouve}
    bloc["file"] = [{"n": l["n"], "titre": _qui_veut(l["texte"])} for l in file_ if l["glyphe"] == "🔐"]
    for e in cfg.get("echeances") or []:
        d = e["date"] if isinstance(e["date"], date) else date.fromisoformat(str(e["date"]))
        reste = (d - aujourd).days
        if reste <= e.get("des_j", 10) and not e.get("fait"):   # C-081 C : une échéance close (`fait:`) se tait
            bloc["echeances"].append({"quoi": e["quoi"], "date": d.isoformat(), "dans_j": reste, "projets": e.get("projets"),
                                      "source": e.get("source")})
    return bloc


def relances(root: Path, aujourd: date, etat: dict, tout: list) -> dict:
    par: dict[str, list] = {}
    for rel, fm in tout:
        par.setdefault(fm["type"], []).append((rel, fm))
    vivantes = fiches.actions_vivantes(root)
    j3 = (aujourd + timedelta(days=3)).isoformat()
    items = [{"le": d, "quoi": q, "fiche": rel, "dans_j": (date.fromisoformat(d[:10]) - aujourd).days}
             for d, q, rel, _ in sorted(fiches.relances(par, vivantes, j3))]
    bloquees = _bloquees(etat)
    # Une relance dont l'action est bloquée reste dans la ligne 🔒, jamais dans les dues ni à venir.
    fiches_bloquees = {a.get("fiche") for a in etat["actions"] if a["id"] in bloquees and a.get("fiche")}
    items = [i for i in items if i["fiche"] not in fiches_bloquees]
    return {"lu_a": datetime.now().strftime("%H:%M"),
            "dues": [i for i in items if i["dans_j"] <= 0], "a_venir": [i for i in items if i["dans_j"] > 0],
            "bloquees": [{"id": b, "attend": deps} for b, deps in sorted(bloquees.items())]}


def agenda(root: Path, aujourd: date, src: dict, tout: list, maintenant: datetime) -> dict:
    ag, err = src.get("agenda") or {}, src.get("erreurs") or {}
    bloc = {}
    for quoi, compte in agendas(root):
        if ag.get(quoi) is not None:
            bloc[quoi] = {"lu_a": maintenant.strftime("%H:%M"), "evenements": ag[quoi]}
        else:
            bloc[quoi] = {"repli": err.get(f"agenda_{quoi}") or err.get(compte) or "agenda non lu"}
    bloc["feries"] = ag.get("feries") or []
    bloc["local"] = dates_locales(root, aujourd, tout)
    return bloc


def boites(root: Path, aujourd: date, file_: list[dict], tout: list) -> dict:
    suivies = boites_suivies(root)
    pro, perso = derniere_passe(root, "pro"), derniere_passe(root, "perso")
    a_cap = len(fiches.controler(root).get("échange envoyé sans capitalisation", []))
    passes = {c: (pro if c == "pro" else perso if c == "perso" else derniere_passe(root, c))
              for c in (comptes_instance(root) if avec(root, "email") else {})}
    cash = sum(l["glyphe"] == "💰" for l in file_)
    du_jour = sum(bool(passes.get(c) and passes[c][:10] == aujourd.isoformat()) for c in suivies)
    manque = len(suivies) - du_jour + (cash != 0)         # une passe du jour par boîte suivie, et aucune ligne 💰 ouverte ;
                                                          # aucune boîte passée du jour : ❌, même s'il n'y en a qu'une
    brouillons = sum(1 for l in _lire(root / "journal/courrier/a-traiter.md").splitlines() if l.strip().startswith("- [~]"))
    return {"etoiles": len(file_), "brouillons_prets": brouillons, "passe_pro": pro, "passe_perso": perso, "passes": passes,
            "suivies": suivies, "a_capitaliser": a_cap,
            "proprete": "❌" if suivies and not du_jour else {0: "✅", 1: "⚠️"}.get(manque, "❌"),   # échelle d'état (socle commun) : jamais les couleurs d'importance
            "proprete_note": "âge des 💰 non mesuré (repli) : 0 ligne 💰 ouverte exigée"}


def contenu_du_jour(root: Path, aujourd: date) -> list[dict]:
    """Le créneau du jour du calendrier éditorial (/editorial, Q3 A) ; pas de calendrier = rien, sans erreur."""
    try:
        import editorial
        return editorial.du_jour(root, aujourd)
    except Exception as e:                                # calendrier illisible : dit, jamais un zéro muet
        return [{"illisible": f"calendrier éditorial illisible ({type(e).__name__})"}]


def calculer(root: Path, aujourd: date, src: dict, maintenant: datetime | None = None) -> dict:
    maintenant = maintenant or _maintenant()
    etat = tracking.read_json(root / "suivi/etat.json")
    erreurs_suivi = tracking.check(etat, root)
    tout = list(fiches.fiches(root))
    file_ = lire_file(root)
    sortant = dernier_sortant(root)
    st = tracking.status_report(etat, aujourd)
    b = boites(root, aujourd, file_, tout)
    routines = routines_dues(root, aujourd, sortant)
    data = {
        "type": "brief", "date": aujourd.isoformat(), "genere": maintenant.strftime("%Y-%m-%d %H:%M"),
        "deja_un_matin": matin_du_jour(root, aujourd),
        "agenda": agenda(root, aujourd, src, tout, maintenant),
        "candidates": candidates(root, aujourd, etat, file_, tout, sortant, routines, maintenant),
        "routines": routines,
        "priorites": [], "reco": None,
        "alertes": cloture.au_matin(root, aujourd, infra.au_matin(root, aujourd, alertes(root, aujourd, src, file_, maintenant))),
        "relances": relances(root, aujourd, etat, tout),
        "attente": {"revues_dues": st["revues_dues"], "liaisons_ouvertes": st["liaisons_ouvertes"],
                    "demandes_a_traiter": sum(l["status"] == "a_traiter" for l in etat["liaisons"]),
                    "decisions_actives": st["decisions_actives"], "suivi": "OK" if not erreurs_suivi else f"STOP ({len(erreurs_suivi)})"},
        "boites": b,
        "ordinateur": _ordinateur(root, aujourd),
        "brouillons": _brouillons(root, aujourd),
        "a_preparer": a_preparer(etat, aujourd, _sujets_promoter(root)),
        "a_lui": _a_lui(root, cap_du_moment(root, maintenant)),
        "contenu": contenu_du_jour(root, aujourd),
        "sortant": {"dernier": sortant, "jours": (aujourd - date.fromisoformat(sortant)).days if sortant else None,
                    "actif": avec(root, "pipeline") and brief_accueil.sortant_voulu(root)},   # F15
    }
    data["reco"] = construire.reco(data, etat, aujourd, fils_attente.reco(data, comptes_instance(root), etat, src, reco_par_defaut(data)))
    return data


RIEN_DE_PLANIFIE = "rien n'est planifié pour aujourd'hui"


def reco_par_defaut(data: dict) -> str:
    """La reco ne nomme une boîte que si l'utilisateur en a une ; sans rien de planifié, elle le dit et demande ce
    qui compte (28/11 : « /inbox d'abord » s'affichait à une personne sans boîte)."""
    if not data["candidates"]:
        return "dis-moi ce qui compte pour toi (/focus-board) : une phrase suffit, je range le reste"
    devant = next((c for c in data["candidates"] if c["rang"] == "cap"), None)
    if devant:                                            # ce qu'il a fait passer devant passe aussi devant la boîte
        return f"{devant['projet']} d'abord — {devant['pourquoi']}"
    suivies = data["boites"].get("suivies", ["pro", "perso"])
    if "pro" in suivies:
        pro = data["boites"]["passe_pro"]
        if not pro or pro[:10] != data["date"]:
            return f"/inbox d'abord (dernière passe pro : {pro or 'jamais'}), puis la priorité 1"
        return "la priorité 1 d'abord (la passe pro du jour est faite)"
    for c in suivies:
        der = (data["boites"].get("passes") or {}).get(c)
        if not der or der[:10] != data["date"]:
            return f"/inbox --compte {c} d'abord (dernière passe {c} : {der or 'jamais'}), puis la priorité 1"
    return f"commencer par « {data['candidates'][0]['titre']} »"   # sans boîte à passer : l'action elle-même, nommée


def choisir(data: dict, ids: list[str], reco: str | None) -> dict:
    connus = {c["id"] for c in data["candidates"]}
    hors = [i for i in ids if i not in connus]
    if hors:
        raise Refus(f"priorité hors des candidates : {', '.join(hors)} (on choisit parmi elles, jamais en dehors)")
    attendu = min(3, len(connus))
    if not brief_accueil.assez(len(set(ids)), connus):
        raise Refus(f"{attendu} priorités distinctes attendues, {len(set(ids))} reçues")
    data["priorites"] = list(dict.fromkeys(ids))
    if reco:
        data["reco"] = reco
    return data


# ─────────────────────────────── rendu ───────────────────────────────

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _jour(d: date) -> str:
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def _agenda_txt(a: dict, d: date) -> str:
    morceaux = []
    for quoi, b in a.items():
        if quoi in ("feries", "local"):
            continue
        if "repli" in b:
            morceaux.append(f"{quoi} (repli) {b['repli']}")
            continue
        evts = [f"{'demain ' if e['debut'][:10] > d.isoformat() else ''}{e['debut'][11:16] or 'journée'} {e['titre']}"
                for e in b["evenements"]]
        morceaux.append(f"{quoi} : " + (" · ".join(evts) if evts else f"rien (lu à {b['lu_a']})"))
    morceaux += [f"férié : {e['titre']}" for e in a["feries"]]
    morceaux += [f"{e['quand'][-5:] if ' ' in e['quand'] else e['quand'][5:]} {e['titre']}" for e in a["local"]]
    return " · ".join(morceaux) or "aucun agenda connecté, aucune date notée"


def _a_lui(root: Path, projets: list[dict]) -> dict:
    """Les skills, commandes et agents personnels de l'utilisateur (son registre) : ceux qu'il a acceptés pour un
    projet, et ceux à proposer quand ils servent l'action. Le matin ne tombe jamais pour eux."""
    try:
        registre = boussole.perso_du_registre(root)
    except Exception:
        return {"par_projet": {}, "a_proposer": []}
    par_nom = {x["nom"]: x for x in registre}
    par_projet = {p["id"]: [par_nom[s] for s in p.get("skills") or [] if s in par_nom] for p in projets}
    lies = {x["nom"] for xs in par_projet.values() for x in xs}
    return {"par_projet": {k: v for k, v in par_projet.items() if v}, "a_proposer": [x for x in registre if x["nom"] not in lies],
            "cap": bool(projets)}


def _sujets_promoter(root: Path) -> set[str] | None:
    try:
        import promoter
        return set(promoter.sujets(root))
    except Exception:                                     # sans Promoter lisible, on ne nomme aucun sujet
        return None


def a_preparer(etat: dict, aujourd: date, sujets: set[str] | None = None) -> list[dict]:
    """Ce qui arrive aujourd'hui ou demain et porte sa propre consigne (un oral, un rendez-vous, une remise) : le matin
    la redonne mot pour mot et propose de s'y préparer depuis ce que /pitch sait déjà (28/11/2026)."""
    out = []
    for a in etat["actions"]:
        ech = echeance(a, aujourd)
        if a["status"] in tracking.TERMINAL or not ech or not 0 <= ech[0] <= 1 or not echeance_m.a_preparer(a):   # C-081 C
            continue
        out.append({"id": a["id"], "titre": a["title"], "quand": "aujourd'hui" if ech[0] == 0 else "demain",
                    "consigne": str(a["description"]).strip(),
                    # /pitch <projet> seulement pour un sujet qu'il connaît ; sinon /pitch seul (28/11, S8)
                    "projet": a.get("project_id") if sujets is not None and a.get("project_id") in sujets else None})
    return out


def _maintenant() -> datetime:
    """L'heure du matin, à l'horloge de Paris comme `tracking.paris_today` : « aujourd'hui » et « demain » ne changent
    pas selon le fuseau de la machine (sécurisation du 28/11/2026, W4)."""
    return datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None)


def _brouillons(root: Path, aujourd: date) -> str:
    try:
        import brouillon
        return brouillon.ligne_du_matin(root, aujourd)
    except Exception as e:                                # le matin ne tombe jamais pour un rappel, mais le dit (W2)
        return f"✍️ BROUILLONS  illisibles ({type(e).__name__}) — `brouillon` les liste"


def _ordinateur(root: Path, aujourd: date) -> dict:
    """Place libre et bureau chargé (config/rangement.yml § seuils) : deux mesures immédiates, jamais un scan."""
    try:
        import scan
        return scan.veille(root, aujourd)
    except Exception as e:                                # le matin ne tombe jamais pour une mesure de confort
        return {"actif": False, "alertes": [], "repli": f"{type(e).__name__}"}


SAUTS = re.compile(r"[\r\n\v\f\x85\u2028\u2029]+")


def _sur_une_ligne(lignes: list[str]) -> str:
    """Chaque ligne de l'écran reste UNE ligne : un titre, une consigne, un « pourquoi » ou un objet venu de l'utilisateur
    ou d'un mail ne forge jamais une ligne qui ressemblerait au moteur (« 💡 Reco », « 🔐 ALERTES »), 28/11/2026."""
    return "\n".join(x if x.startswith(("## ", "\n## ")) else SAUTS.sub(" ", str(x)) for x in lignes)   # titres de section : tels quels


def ecran(data: dict) -> str:
    d = date.fromisoformat(data["date"])
    cand = {c["id"]: c for c in data["candidates"]}
    if data["priorites"]:
        prio = " · ".join(f"{i}. {cand[p]['titre'][:50]} ({p})" for i, p in enumerate(data["priorites"], 1))
    else:
        prio = (f"à choisir parmi {len(cand)} candidate{'s' if len(cand) > 1 else ''} (session)" if cand
                else RIEN_DE_PLANIFIE)
    al = data["alertes"]
    gm = []
    for compte, b in al["gmail"].items():
        if "repli" in b:
            gm.append(f"{compte} (repli) {b['repli']}")
        elif not b["regles"]:                             # aucune règle : rien n'a été cherché, ce n'est pas un zéro
            gm.append(f"{compte} : aucune règle d'alerte")
        else:
            gm.append(f"{compte} {len(b['alertes'])} sur {b['fils_lus']} fils, lu à {b['lu_a']}")
    ech = [f"{e['quoi']} {'J' + format(-e['dans_j'], '+d') if e['dans_j'] else 'aujourd’hui'}" for e in al["echeances"]]
    rl = data["relances"]
    bl = data["boites"]
    prospection = data["sortant"].get("actif", True)
    lignes = [f"☀️ MATIN — {_jour(d)}" + (f"     (déjà un matin à {data['deja_un_matin']})" if data["deja_un_matin"] else ""),
              f"📅 AGENDA      {_agenda_txt(data['agenda'], d)}",
              f"🎯 PRIORITÉS   {prio}",
              ]
    alerte = " · ".join(gm + ([f"datées : {' · '.join(ech)}"] if ech else []) + ([f"file 🔐 {len(al['file'])} ouverte(s)"] if al["file"] else []))
    if alerte:                                                # rien à surveiller (ni boîte, ni échéance de config) : pas de ligne
        lignes.append("🔐 ALERTES     " + alerte)
    if prospection or rl["dues"] or rl["a_venir"] or rl["bloquees"]:      # sans prospection ni relance : pas de ligne
        lignes.append(
              f"🔁 RELANCES    {len(rl['dues'])} dues" + (" → /follow-up" if rl["dues"] else "") + f" · {len(rl['a_venir'])} à J+3"
              + (f" · 🔒 {len(rl['bloquees'])} bloquées ({', '.join(b['id'] + ' ← ' + '/'.join(b['attend']) for b in rl['bloquees'][:2])}…)" if rl["bloquees"] else ""))
    lignes.append(
              f"⏳ EN ATTENTE  {len(data['attente']['revues_dues'])} revues dues · {data['attente']['liaisons_ouvertes']} liaisons ouvertes"
              + (f" · 📥 {data['attente']['demandes_a_traiter']} demande(s) à traiter → /demandes" if data['attente'].get('demandes_a_traiter') else "")
              + f" · suivi {data['attente']['suivi']}")
    if bl.get("passes") or "passes" not in bl:                # aucune boîte : aucune ligne 📬 (28/11)
        lignes.append(
              f"📬 BOÎTES      ⭐ {bl['etoiles']} · brouillons prêts {bl['brouillons_prets']} · {' · '.join(f"passe {c} {v or 'jamais'}" for c, v in (bl.get('passes') or {'pro': bl['passe_pro'], 'perso': bl['passe_perso']}).items())} · propreté {bl['proprete']} · 🧬 {bl['a_capitaliser']}")
    if (data.get("ordinateur") or {}).get("alertes"):         # rangement (25/11) : une ligne seulement quand ça presse
        lignes.append("🖥️ ORDINATEUR  " + " · ".join(data["ordinateur"]["alertes"]) + " → /clean-computer")
    for c in [c for c in data["candidates"] if c["rang"] == "cap"][:1]:
        lignes.insert(2, f"🧭 CAP         {c['projet']} — {c['pourquoi']}")
    construire.en_tete(data, lignes, fils_attente.en_tete)    # C-048 (5) réponse reçue · C-047 construction à lancer
    for x in data.get("a_preparer") or []:                     # sa consigne, mot pour mot, et la préparation proposée
        lignes.append(f"🎤 À PRÉPARER  {x['titre']} ({x['quand']}) : « {x['consigne'][:140]} » → s'y préparer avec /pitch"
                      + (f" {x['projet']}" if x.get("projet") else "") + " (version courte, à dire à voix haute)")
    al_ = data.get("a_lui") or {}
    cand_ = {c["id"]: c for c in data["candidates"]}
    tete = [cand_[p] for p in data.get("priorites") or [] if p in cand_] or data["candidates"]
    for c in [c for c in tete if c.get("projet_id")][:1]:    # son skill accepté pour ce projet : sous l'action en tête
        for x in al_.get("par_projet", {}).get(c.get("projet_id"), [])[:2]:
            lignes.append(f"🧩 À TOI       pour « {c['titre'][:40]} » : {x['nom']} — {x['quoi']}")
    if al_.get("a_proposer") and al_.get("cap"):              # proposé à qui se sert de la boussole (28/11 : sur une
        lignes.append("🧩 À TOI       à proposer s'il sert l'action : "
                      + " · ".join(f"{x['nom']} — {x['quoi']}" for x in al_["a_proposer"][:3]))
    if data.get("brouillons"):                                # un brouillon local qui attend un envoi (28/11)
        lignes.append(data["brouillons"])
    if data.get("routines"):
        lignes.append("🧭 ROUTINES    " + " · ".join(f"{r['commande'] or r['id'].lower()} ({r['titre']})" for r in data["routines"])
                      + " — dues aujourd'hui, à proposer dans la liste de fin")
    if data.get("contenu"):
        lignes.append("📝 CONTENU     " + " · ".join(e["illisible"] if e.get("illisible") else f"🔓 {e['action']}"
                                                     if e.get("action") else f"publier {e['contenu']}" for e in data["contenu"]))
    if prospection and (data["sortant"]["jours"] is None or data["sortant"]["jours"] >= 2):
        lignes.append(f"🤝 SORTANT     {data['sortant']['jours'] if data['sortant']['jours'] is not None else '?'} j sans sortant (dernier : {data['sortant']['dernier'] or 'jamais'})")
    lignes.append(f"💡 Reco : {data['reco']}")
    return _sur_une_ligne(lignes)


def detail(data: dict) -> str:
    out = ["## ② Candidates (rang · id · titre · source)\n"]
    out += [f"- {'**' if c['id'] in data['priorites'] else ''}{c['rang']} · `{c['id']}` · {c['titre']}{'**' if c['id'] in data['priorites'] else ''} · {c['source']}"
            for c in data["candidates"]] or ["- aucune"]
    out.append("\n## ③ Alertes\n")
    for compte, b in data["alertes"]["gmail"].items():
        if "repli" in b:
            out.append(f"- {compte} : (repli) {b['repli']}")
        else:
            out += [f"- {compte} · {a['niveau']} · {a['outil']}{a.get('compte', '')} · {a['objet']} · projet {a['projets']} — à traiter dans son dépôt"
                    for a in b["alertes"]] or ([f"- {compte} : aucune règle d'alerte dans config/alertes.yml (rien n'a été cherché)"]
                    if not b["regles"] else None) or [f"- {compte} : 0 alerte sur {b['fils_lus']} fils des dernières 24 h ({b['regles']} règles), lu à {b['lu_a']}"]
    out += [f"- échéance · {e['quoi']} · {e['date']} (J{-e['dans_j']:+d}) · {e['source']}" for e in data["alertes"]["echeances"]]
    out += [f"- file 🔐 #{l['n']} · {l['titre']}" for l in data["alertes"]["file"]]
    out.append("\n## ④ Relances\n")
    rl = data["relances"]
    out += [f"- dû {i['le']} · {i['quoi']} · {i['fiche']}" for i in rl["dues"]] or ["- aucune relance due"]
    out += [f"- à venir {i['le']} · {i['quoi']} · {i['fiche']}" for i in rl["a_venir"]]
    out += [f"- 🔒 {b['id']} attend {', '.join(b['attend'])}" for b in rl["bloquees"]]
    return _sur_une_ligne(out)


def rendre(data: dict) -> str:
    fm = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200)
    return (f"---\n{fm}---\n# Brief du matin\n\n> **VUE GÉNÉRÉE, ne pas éditer.** Outil : `{instance.cli()} brief`"
            f" (choix de la session : `--priorites`). Spec : `migration/05-matin.md`.\n\n```\n{ecran(data)}\n```\n\n{detail(data)}\n")


def lire_brief(root: Path) -> dict | None:
    p = root / VUE
    if not p.exists():
        return None
    return fiches.lire(p)[0]


# ─────────────────────────────── vérification (done matin) ───────────────────────────────

def verifier(data: dict | None, aujourd: date, etat: dict) -> list[str]:
    if data is None:
        return [f"{VUE} absent : lancer `{instance.commande()} brief`"]
    if str(data.get("date")) != aujourd.isoformat():
        return [f"{VUE} daté du {data.get('date')}, pas d'aujourd'hui : relancer `{instance.commande()} brief`"]
    bl = []
    for cle in ("agenda", "candidates", "alertes", "relances"):
        if cle not in data:
            bl.append(f"bloc {cle} absent")
    if bl:
        return bl
    for quoi, b in data["agenda"].items():
        if quoi in ("feries", "local"):
            continue
        if not b.get("lu_a") and not b.get("repli"):
            bl.append(f"agenda {quoi} : ni heure de lecture ni (repli)")
    for compte, b in (data["alertes"].get("gmail") or {}).items():
        if not b.get("lu_a") and not b.get("repli"):
            bl.append(f"alertes {compte} : ni heure de lecture ni (repli)")
    suivies = set((data.get("boites") or {}).get("suivies", ["pro", "perso"]))   # les boîtes de l'instance (28/11)
    if set(data["alertes"].get("gmail") or {}) != suivies:
        bl.append("alertes : chaque boîte suivie doit être lue ou en repli (" + (", ".join(sorted(suivies)) or "aucune") + ")")
    if not data["relances"].get("lu_a"):
        bl.append("relances : sans heure de calcul")
    ids = {c["id"] for c in data["candidates"]}
    attendu = min(3, len(ids))
    if not brief_accueil.assez(len(data.get("priorites") or []), ids):
        bl.append(f"{len(data.get('priorites') or [])} priorité(s) choisie(s), {attendu} attendue(s) : `{instance.commande()} brief --priorites`")
    bl += [f"priorité hors des candidates : {p}" for p in data.get("priorites") or [] if p not in ids]
    bloquees = _bloquees(etat)
    fiches_bloquees = {a.get("fiche") for a in etat["actions"] if a["id"] in bloquees and a.get("fiche")}
    bl += [f"relance comptée due alors que son action est bloquée : {i['fiche']}"
           for i in data["relances"].get("dues", []) if i["fiche"] in fiches_bloquees]
    bl += [f"candidate bloquée : {c['id']}" for c in data["candidates"] if c["id"] in bloquees]
    bl += [f"routine due absente des candidates : {r['id']}" for r in data.get("routines") or [] if r["id"] not in ids]
    return bl


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--heure", help="HH:MM (tests) : une matinée réservée s'efface à midi")
    p.add_argument("--fixtures", type=Path, help="sources externes lues dans un fichier : {agenda, gmail, erreurs}")
    p.add_argument("--priorites", help="ID1,ID2,ID3 : le choix de la session, parmi les candidates du brief du jour")
    p.add_argument("--reco")
    a = p.parse_args(argv)
    root = a.racine.resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.priorites:
            data = lire_brief(root)
            if not data or str(data.get("date")) != aujourd.isoformat():
                raise Refus(f"pas de brief du jour : lancer `{instance.commande()} brief` d'abord")
            data = choisir(data, [x.strip() for x in a.priorites.split(",") if x.strip()], a.reco)
        else:
            src = json.loads(a.fixtures.read_text(encoding="utf-8")) if a.fixtures else sources_live(root, aujourd)
            data = calculer(root, aujourd, src, datetime.combine(aujourd, time.fromisoformat(a.heure)) if a.heure else
                            datetime.combine(aujourd, _maintenant().time()) if a.date else None)
    except Refus as x:
        print(f"⛔ {x}")
        return 1
    (root / VUE).parent.mkdir(parents=True, exist_ok=True)
    (root / VUE).write_text(rendre(data), encoding="utf-8")
    print(brief_accueil.rendu(root, ecran(data)))
    if not data["priorites"] and data["candidates"]:
        print("\nCandidates :")
        for c in data["candidates"]:
            print(f"  {c['rang']} · {c['id']} · {c['titre'][:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
