#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo experts` — le relais d'expert : ce qu'un projet ne peut pas trancher sans avocat, DPO ou expert-comptable.

Un projet dépose ici chaque question qui demande un œil d'expert — qu'elle BLOQUE un épic ou qu'une décision ait été
prise EN ATTENDANT pour faire fonctionner l'application. L'assistant les conserve, sans date limite, jusqu'au jour où
l'utilisateur a un expert ; il lui prépare alors UN dossier, suit les réponses et les rapporte au projet d'origine.
Contrat du format : `socle_commun/_METHODOLOGY/socle/EXPERT.md` (commun à la méthode et à neoclast-solo).

  ① solo experts depose --file q.yml     le projet dépose (ou met à jour) ses questions ; un refus n'écrit rien
  ② solo experts                         le registre : par expert, ce qui bloque d'abord ; sans LLM
  ③ solo experts dossier <expert>        un dossier par expert (refusé tant qu'aucun expert n'est choisi)
  ④ l'utilisateur relit et envoie        l'assistant n'envoie jamais
  ⑤ solo experts --issues f.yml          envoyee · reponse (lève la question) · rapportee (dite au projet)
  ⑥ solo done experts                    refuse une question mal formée, une réponse jamais rapportée au projet
     solo experts raccorder <projet>     écrit `<projet>/.claude/neoclast-assistant` : le projet sait où déposer

Formats : `--aide-depot`, `--aide-issues`. Aucun envoi : l'utilisateur envoie.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import frontmatter  # noqa: E402
import tracking  # noqa: E402

DOSSIER = "experts"
EXPERTS = {"avocat": "Avocat", "dpo": "DPO (délégué à la protection des données)", "expert-comptable": "Expert-comptable"}
# L'ordre EST la priorité d'affichage : ce qui arrête le projet d'abord.
ETATS = {"bloque_dessin": "🚨 bloque la conception", "bloque_prod": "🔴 bloque la mise en ligne",
         "provisoire": "🟡 accepté en attendant", "leve": "✅ levée"}
OUVERTS = ("bloque_dessin", "bloque_prod", "provisoire")
VERDICTS = ("tient", "a_reprendre")
ISSUES = ("envoyee", "reponse", "rapportee")
CHAMPS = ("projet", "ref", "expert", "etat", "epic", "question", "decision_provisoire", "si_reponse_differente",
          "bloque", "references", "source")
AIDE_DEPOT = """Fichier YAML : une liste, une entrée par question (contrat socle/EXPERT.md).

- projet: boutique                 # identifiant du projet qui dépose
  ref: Q-RGPD-01                   # l'identifiant de la question DANS le projet (stable : redéposer met à jour)
  expert: dpo                      # avocat · dpo · expert-comptable
  etat: provisoire                 # bloque_dessin · bloque_prod · provisoire
  epic: EPIC-PAIEMENT              # facultatif : l'épic ou le ticket d'origine
  question: "Peut-on garder les paniers abandonnés 13 mois ?"
  contexte: "3 lignes : ce que fait l'application, pour qui, avec quelles données"
  decision_provisoire: "13 mois, purge automatique"      # requis si provisoire : ce qui a été fait en attendant
  si_reponse_differente: "réduire la durée = une migration et un message aux clients"   # requis si provisoire
  bloque: "T934 (relances de panier)"                    # requis si bloque_* : ce qui attend la réponse
  references: ["QUESTIONS.md § Q-RGPD-01", "docs/AVIS_LEX_2026-10-12.md"]
  source: Lex                      # facultatif : l'agent ou la personne qui a soulevé la question
"""
AIDE_ISSUES = """Fichier YAML : une liste, une entrée par question (identifiant « projet--ref », lu sur l'écran).

- id: boutique--q-rgpd-01
  issue: envoyee                   # le dossier est parti : date et preuve obligatoires
  date: 2026-11-20
  preuve: "fil Gmail 1a18… (SENT)"
  capitalise: "2026-11-20 → plume/…"   # facultatif (C-069 H) : ce que /envoye ② a capitalisé du texte envoyé

- id: boutique--q-rgpd-01
  issue: reponse                   # l'expert a répondu : la question est levée
  date: 2026-11-28
  reponse: "13 mois acceptables si le client est informé à la création du panier"
  verdict: tient                   # tient (la décision prise en attendant reste) · a_reprendre (le projet doit changer)

- id: boutique--q-rgpd-01
  issue: rapportee                 # la réponse a été écrite dans le projet d'origine (son QUESTIONS.md)
  preuve: "boutique QUESTIONS.md § Q-RGPD-01, commit a1b2c3d"
"""


class Refus(Exception):
    pass


def slug(texte: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(texte).lower()).strip("-")
    if not s:
        raise Refus(f"identifiant vide après nettoyage : {texte!r}")
    return s


def ident(projet: str, ref: str) -> str:
    return f"{slug(projet)}--{slug(ref)}"


def chemin(racine: Path, qid: str) -> Path:
    return racine / DOSSIER / "questions" / f"{qid}.md"


def lire(p: Path) -> tuple[dict, str]:
    try:
        return frontmatter.lire(p)
    except frontmatter.Illisible as e:
        raise Refus(str(e))


rendre = frontmatter.rendre


def questions(racine: Path) -> list[tuple[dict, str, Path]]:
    d = racine / DOSSIER / "questions"
    out = []
    for p in sorted(d.glob("*.md")) if d.is_dir() else []:
        fm, corps = lire(p)
        out.append((fm, corps, p))
    return out


def experts_choisis(racine: Path) -> dict:
    p = racine / "config/experts.yml"
    if not p.is_file():
        return {}
    brut = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("experts") or {}
    return {k: v for k, v in brut.items() if k in EXPERTS and isinstance(v, dict) and str(v.get("nom") or "").strip()}


def erreurs(fm: dict, corps: str = "x") -> list[str]:
    out = []
    for k in ("projet", "ref", "expert", "etat", "question"):
        if not str(fm.get(k) or "").strip():
            out.append(f"`{k}` requis")
    if fm.get("expert") and fm["expert"] not in EXPERTS:
        out.append(f"expert {fm['expert']!r} inconnu ({' · '.join(EXPERTS)})")
    e = fm.get("etat")
    if e and e not in ETATS:
        out.append(f"etat {e!r} inconnu ({' · '.join(ETATS)})")
    if e == "provisoire":
        out += [f"`{k}` requis quand une décision a été prise en attendant" for k in ("decision_provisoire", "si_reponse_differente")
                if not str(fm.get(k) or "").strip()]
    if e in ("bloque_dessin", "bloque_prod") and not str(fm.get("bloque") or "").strip():
        out.append("`bloque` requis : ce qui attend la réponse (épic, ticket, mise en ligne)")
    if e == "leve" and (not str(fm.get("reponse") or "").strip() or fm.get("verdict") not in VERDICTS):
        out.append("levée sans `reponse` ni `verdict` (tient · a_reprendre)")
    if not corps.strip():
        out.append("contexte requis (le corps de la note)")
    return out


# ─────────────────────────────── ① le dépôt ───────────────────────────────

def preparer_depot(racine: Path, entrees: list[dict], aujourd: date) -> dict[Path, str]:
    """Tout contrôler avant d'écrire. Redéposer la même (projet, ref) met à jour, sans effacer un envoi ni une réponse."""
    if not isinstance(entrees, list) or not entrees:
        raise Refus("une liste de questions est attendue (`--aide-depot`)")
    j, textes, vus = aujourd.isoformat(), {}, set()
    for e in entrees:
        if not isinstance(e, dict):
            raise Refus("chaque entrée est un bloc clé: valeur (`--aide-depot`)")
        inconnus = set(e) - set(CHAMPS) - {"contexte"}
        if inconnus:
            raise Refus(f"{e.get('ref') or '?'} : champ(s) inconnu(s) : {', '.join(sorted(inconnus))}")
        qid = ident(e.get("projet") or "", e.get("ref") or "") if e.get("projet") and e.get("ref") else "?"
        if e.get("etat") == "leve":
            raise Refus(f"{qid} : une question ne se dépose pas déjà levée (c'est la réponse de l'expert qui la lève)")
        contexte = str(e.get("contexte") or "").strip()
        fm = {"type": "question_expert", "id": qid, **{k: e[k] for k in CHAMPS if e.get(k) not in (None, "", [])},
              "depose": j, "maj": j}
        err = erreurs(fm, contexte)
        if err:
            raise Refus(f"{qid} : " + " · ".join(err))
        if qid in vus:
            raise Refus(f"{qid} : deux entrées pour la même question")
        vus.add(qid)
        p = chemin(racine, qid)
        if p.is_file():
            ancien, _ = lire(p)
            if ancien.get("etat") == "leve":
                raise Refus(f"{qid} : déjà levée le {ancien.get('repondu')} ; une nouvelle question prend une nouvelle `ref`")
            fm["depose"] = ancien.get("depose", j)
            fm |= {k: ancien[k] for k in ("envoye", "preuve_envoi", "dossier", "capitalise") if ancien.get(k)}
        textes[p] = rendre(fm, f"## Contexte\n\n{contexte}\n")
    return textes


def deposer(racine: Path, entrees: list[dict], aujourd: date) -> list[str]:
    with tracking.writer(racine):
        textes = preparer_depot(racine, entrees, aujourd)
        for p, t in textes.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            tracking.atomic_write(p, t)
    return sorted(p.stem for p in textes)


# ─────────────────────────────── ② le registre ───────────────────────────────

def registre(racine: Path, aujourd: date) -> dict:
    choisis = experts_choisis(racine)
    lignes = []
    for fm, _, p in questions(racine):
        d = date.fromisoformat(str(fm.get("depose"))) if fm.get("depose") else None
        lignes.append({"id": fm.get("id") or p.stem, "projet": fm.get("projet"), "ref": fm.get("ref"), "expert": fm.get("expert"),
                       "etat": fm.get("etat"), "epic": fm.get("epic"), "bloque": fm.get("bloque"), "question": fm.get("question"),
                       "age": (aujourd - d).days if d else None, "envoye": fm.get("envoye"), "verdict": fm.get("verdict"),
                       "rapporte": fm.get("rapporte"), "erreurs": erreurs(fm, "x")})
    rang = {e: i for i, e in enumerate(ETATS)}
    lignes.sort(key=lambda x: (rang.get(x["etat"], 9), str(x["projet"]), str(x["ref"])))
    ouvertes = [x for x in lignes if x["etat"] in OUVERTS]
    return {"experts": {k: v.get("nom") for k, v in choisis.items()}, "lignes": lignes,
            "ouvertes": len(ouvertes), "bloquantes": sum(x["etat"] != "provisoire" for x in ouvertes),
            "sans_expert": sorted({x["expert"] for x in ouvertes if x["expert"] not in choisis}),
            "a_envoyer": sum(1 for x in ouvertes if x["expert"] in choisis and not x["envoye"]),
            "a_rapporter": sum(1 for x in lignes if x["etat"] == "leve" and not x["rapporte"])}


def resume(r: dict) -> str:
    if not r["lignes"]:
        return "⚖️ experts : aucune question en attente d'un expert"
    morceaux = [f"{r['ouvertes']} question(s) attendent un expert, dont {r['bloquantes']} qui bloquent un projet"]
    if r["sans_expert"]:
        morceaux.append("aucun " + " ni ".join(r["sans_expert"]) + " choisi : conservées")
    if r["a_envoyer"]:
        morceaux.append(f"{r['a_envoyer']} à envoyer")
    if r["a_rapporter"]:
        morceaux.append(f"{r['a_rapporter']} réponse(s) à rapporter au projet")
    return "⚖️ experts : " + " · ".join(morceaux)


def ecran(r: dict, aujourd: date) -> str:
    out = [f"⚖️ RELAIS D'EXPERT — {aujourd:%d/%m/%Y}", resume(r), ""]
    for k, lib in EXPERTS.items():
        nom = r["experts"].get(k)
        lignes = [x for x in r["lignes"] if x["expert"] == k and x["etat"] in OUVERTS]
        if not lignes and not nom:
            continue
        out.append(f"### {lib} — " + (nom if nom else "aucun choisi : les questions sont conservées (`config/experts.yml`)"))
        if lignes:
            out += ["| Question | Projet · épic | État | Bloque | Âge | Envoyée |", "|---|---|---|---|---|---|"]
            for x in lignes:
                out.append(f"| {x['id']} — {str(x['question'])[:70]} | {x['projet']} · {x['epic'] or '—'} | {ETATS.get(x['etat'], x['etat'])} | "
                           f"{x['bloque'] or '—'} | {x['age'] if x['age'] is not None else '?'} j | {x['envoye'] or '—'} |")
        out.append("")
    levees = [x for x in r["lignes"] if x["etat"] == "leve" and not x["rapporte"]]
    if levees:
        out.append("### Réponses à rapporter au projet d'origine")
        out += [f"- {x['id']} : {'la décision tient' if x['verdict'] == 'tient' else '⚠️ à reprendre dans le projet'}" for x in levees]
    mal = [x for x in r["lignes"] if x["erreurs"]]
    if mal:
        out.append("### ❌ Notes mal formées")
        out += [f"- {x['id']} : {' · '.join(x['erreurs'])}" for x in mal]
    return "\n".join(out).rstrip() + "\n"


# ─────────────────────────────── ③ le dossier ───────────────────────────────

def dossier(racine: Path, expert: str, aujourd: date, projet: str | None = None) -> tuple[Path, int]:
    if expert not in EXPERTS:
        raise Refus(f"expert {expert!r} inconnu ({' · '.join(EXPERTS)})")
    choisi = experts_choisis(racine).get(expert)
    if not choisi:
        raise Refus(f"aucun {expert} choisi (`config/experts.yml` § experts.{expert}.nom) : les questions restent conservées, rien n'est produit")
    retenues = [(fm, corps, p) for fm, corps, p in questions(racine)
                if fm.get("expert") == expert and fm.get("etat") in OUVERTS and not fm.get("envoye")
                and (projet is None or slug(fm.get("projet") or "") == slug(projet))]
    if not retenues:
        raise Refus(f"aucune question ouverte et non envoyée pour {expert}" + (f" (projet {projet})" if projet else ""))
    mal = [f"{fm.get('id')} : {' · '.join(e)}" for fm, corps, _ in retenues if (e := erreurs(fm, corps))]
    if mal:
        raise Refus("question(s) mal formée(s), dossier non produit : " + " ; ".join(mal))
    rang = {e: i for i, e in enumerate(ETATS)}
    retenues.sort(key=lambda x: (str(x[0]["projet"]), rang[x[0]["etat"]], str(x[0]["ref"])))
    rel = Path(DOSSIER) / "dossiers" / f"{aujourd.isoformat()}-{expert}{'-' + slug(projet) if projet else ''}.md"
    out = [f"# Dossier pour {choisi['nom']} ({EXPERTS[expert]}) — {aujourd:%d/%m/%Y}", "",
           f"> Préparé par {instance.assistant()} pour {instance.prenom()}. {len(retenues)} question(s). À relire avant tout envoi :",
           "> l'assistant n'envoie rien. Chaque question dit ce qui a été fait en attendant et ce que la réponse changerait.", ""]
    n, courant = 0, None
    for fm, corps, _ in retenues:
        if fm["projet"] != courant:
            courant = fm["projet"]
            out += [f"## Projet : {courant}", ""]
        n += 1
        out += [f"### {n}. {fm['question']}", "", f"- **Référence** : {fm['id']}" + (f" · {fm['epic']}" if fm.get("epic") else ""),
                f"- **Où nous en sommes** : {ETATS[fm['etat']]}" + (f" — {fm['bloque']}" if fm.get("bloque") else "")]
        if fm.get("decision_provisoire"):
            out.append(f"- **Ce que nous avons fait en attendant** : {fm['decision_provisoire']}")
        if fm.get("si_reponse_differente"):
            out.append(f"- **Ce que votre réponse changerait** : {fm['si_reponse_differente']}")
        out += ["", corps.replace("## Contexte\n", "**Contexte**\n").strip(), ""]
    with tracking.writer(racine):
        (racine / rel).parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(racine / rel, "\n".join(out).rstrip() + "\n")
        for fm, corps, p in retenues:
            fm |= {"dossier": str(rel), "maj": aujourd.isoformat()}
            tracking.atomic_write(p, rendre(fm, corps))
    return rel, n


# ─────────────────────────────── ⑤ les issues ───────────────────────────────

def _req(e: dict, cle: str) -> str:
    v = str(e.get(cle) or "").strip()
    if not v:
        raise Refus(f"{e.get('id')} : {e.get('issue')} sans `{cle}`")
    return v


def _jour(e: dict, aujourd: date) -> str:
    d = str(e.get("date") or aujourd.isoformat())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) or date.fromisoformat(d) > aujourd:
        raise Refus(f"{e.get('id')} : date {d!r} illisible ou future")
    return d


def appliquer(racine: Path, issues: list[dict], aujourd: date) -> list[str]:
    with tracking.writer(racine):
        textes, retours = {}, {}
        for e in issues or []:
            qid, i = str(e.get("id") or ""), e.get("issue")
            p = chemin(racine, qid)
            if not qid or not p.is_file():
                raise Refus(f"{qid or '?'} : aucune question de ce nom dans {DOSSIER}/questions/")
            if i not in ISSUES:
                raise Refus(f"{qid} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
            fm, corps = textes[p] if p in textes else lire(p)
            if i == "envoyee":
                if fm.get("etat") == "leve":
                    raise Refus(f"{qid} : déjà levée")
                fm |= {"envoye": _jour(e, aujourd), "preuve_envoi": _req(e, "preuve")}
                if e.get("capitalise"):                   # C-069 H : la valeur du greffier (/envoye ②) a sa place
                    fm["capitalise"] = str(e["capitalise"])
            elif i == "reponse":
                if e.get("verdict") not in VERDICTS:
                    raise Refus(f"{qid} : reponse exige `verdict` ({' · '.join(VERDICTS)})")
                fm |= {"etat_avant": fm.get("etat"), "etat": "leve", "repondu": _jour(e, aujourd),
                       "reponse": _req(e, "reponse"), "verdict": e["verdict"]}
                suite = ("La décision prise en attendant tient : rien à changer." if e["verdict"] == "tient"
                         else "⚠️ La décision prise en attendant est à reprendre dans le projet.")
                retours.setdefault(slug(fm["projet"]), []).append(
                    f"### {fm['ref']} — réponse de l'expert ({EXPERTS[fm['expert']]}) du {fm['repondu']}\n\n"
                    f"- Question : {fm['question']}\n- Réponse : {fm['reponse']}\n- {suite}\n"
                    + (f"- Débloque : {fm['bloque']}\n" if fm.get("bloque") else ""))
            else:
                if fm.get("etat") != "leve":
                    raise Refus(f"{qid} : rien à rapporter, la question n'est pas levée")
                fm |= {"rapporte": aujourd.isoformat(), "preuve_rapport": _req(e, "preuve")}
            fm["maj"] = aujourd.isoformat()
            textes[p] = (fm, corps)
        for p, (fm, corps) in textes.items():
            tracking.atomic_write(p, rendre(fm, corps))
        for projet, blocs in retours.items():
            r = racine / DOSSIER / "retours" / f"{projet}.md"
            r.parent.mkdir(parents=True, exist_ok=True)
            avant = r.read_text(encoding="utf-8") if r.is_file() else f"# Réponses d'experts à rapporter au projet {projet}\n\n> À recopier dans le `QUESTIONS.md` du projet, puis `--issues rapportee`.\n\n"
            tracking.atomic_write(r, avant + "\n".join(blocs) + "\n")
    return sorted(p.stem for p in textes)


# ─────────────────────────────── ⑥ contrôle de fin ───────────────────────────────

def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done experts` : (blocages, réserves, chiffres). Des questions conservées faute d'expert ne bloquent jamais."""
    r = registre(racine, aujourd)
    blocages = [f"FORMAT     {x['id']} : {' · '.join(x['erreurs'])}" for x in r["lignes"] if x["erreurs"]]
    blocages += [f"RETOUR     {x['id']} : levée ({x['verdict']}) mais jamais rapportée au projet {x['projet']} (`--issues rapportee`)"
                 for x in r["lignes"] if x["etat"] == "leve" and not x["rapporte"]]
    reserves = []
    if r["sans_expert"]:
        reserves.append("conservées faute d'expert : " + ", ".join(r["sans_expert"]))
    if r["a_envoyer"]:
        reserves.append(f"{r['a_envoyer']} question(s) à envoyer à un expert déjà choisi (`experts dossier <expert>`)")
    return blocages, reserves, {"ouvertes": r["ouvertes"], "bloquantes": r["bloquantes"], "a_envoyer": r["a_envoyer"]}


def raccorder(racine: Path, projet: Path) -> Path:
    projet = projet.expanduser().resolve()
    if not projet.is_dir():
        raise Refus(f"{projet} n'est pas un dossier")
    if projet == racine or projet.is_relative_to(racine):
        raise Refus("un projet vit hors de l'instance de l'assistant")
    home = Path.home().resolve()
    lisible = "~/" + str(racine.relative_to(home)) if racine.is_relative_to(home) else str(racine)
    cible = projet / ".claude/neoclast-assistant"
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_text(f"{lisible}\n", encoding="utf-8")
    return cible


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["depose", "dossier", "raccorder", "retour"])
    p.add_argument("cible", nargs="?", help="dossier : l'expert · raccorder : le dossier du projet · retour : le projet")
    p.add_argument("--file", type=Path, help="depose : le fichier des questions (`--aide-depot`)")
    p.add_argument("--issues", type=Path, help="⑤ : fichier d'issues (`--aide-issues`)")
    p.add_argument("--projet", help="dossier : seulement ce projet")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--resume", action="store_true", help="une ligne, pour /routine-matin")
    p.add_argument("--aide-depot", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    if a.aide_depot or a.aide_issues:
        print(AIDE_DEPOT if a.aide_depot else AIDE_ISSUES)
        return 0
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.action == "depose":
            if not a.file:
                raise Refus("depose attend --file (`--aide-depot`)")
            faits = deposer(racine, yaml.safe_load(a.file.read_text(encoding="utf-8")), aujourd)
            print(f"✅ {len(faits)} question(s) conservée(s) par {instance.assistant()} : " + ", ".join(faits))
            print(resume(registre(racine, aujourd)))
            return 0
        if a.action == "dossier":
            rel, n = dossier(racine, a.cible or "", aujourd, a.projet)
            print(f"✅ dossier prêt : {rel} ({n} question(s)) — à relire ; l'envoi reste à {instance.prenom()}, puis `--issues envoyee`")
            return 0
        if a.action == "retour":                     # ⑥ : le bloc à montrer ; `experts/` ne se lit pas en direct (FB-6)
            r = racine / DOSSIER / "retours" / f"{slug(a.cible or '')}.md"
            if not a.cible or r.is_symlink() or not r.is_file():
                raise Refus(f"aucun retour pour « {a.cible or ''} »")
            print(r.read_text(encoding="utf-8"), end="")
            return 0
        if a.action == "raccorder":
            if not a.cible:
                raise Refus("raccorder attend le dossier du projet")
            print(f"✅ {raccorder(racine, Path(a.cible))} écrit : le projet sait où déposer ses questions d'expert")
            return 0
        if a.issues:
            faits = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or [], aujourd)
            print(f"✅ {len(faits)} question(s) mise(s) à jour ; puis `{instance.commande()} done experts`")
            return 0
    except (Refus, tracking.Invalid, OSError, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    r = registre(racine, aujourd)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str) if a.json else resume(r) if a.resume else ecran(r, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
