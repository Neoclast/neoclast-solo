#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Lint des brouillons : les règles mécaniques de plume, vérifiées avant tout brouillon Gmail (migration Phase 4).

Spec : `migration/01-lint-brouillon.md` (15 critères, décisions du 28/10/2026). Listes fermées : `config/lint.yml` ;
comptes, signatures et robots : `config/comptes.yml` ; chiffres validés : `<dossier du protagoniste>/faits.md` et `40-catalogue/*.md`.

- `<fichier>`            un échange (frontmatter + corps). Le message est le premier bloc ``` du corps s'il y en a un,
                         sinon le corps sous son titre ; une ligne `Objet : …` en tête du message en est l'objet.
                         Sans frontmatter (échanges d'avant la migration), les critères qui en ont besoin sont
                         rendus « non vérifiés », jamais « ok ».
- `--profil`             auto (défaut, depuis `type_echange`, `canal` et l'opportunité liée) ou un profil imposé.
- `--json`               sortie machine.
- `--sans-ecrire`        n’écrit pas le champ `lint` (écrit seulement sur un échange `brouillon`, par `fiches.modifier`).

Code 0 = aucun critère bloquant en échec ; 1 sinon ; 2 = message introuvable (échange d'avant la migration, non linté). Le lint lit, il n'écrit jamais dans les sources de vérité.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fiches  # noqa: E402
import instance  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PROFILS = ("prospection", "candidature", "relance", "reponse", "proposition", "remerciement", "refus", "linkedin")
MOIS = {m: i for i, m in enumerate(("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                    "septembre", "octobre", "novembre", "décembre"), 1)}
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
NOMBRES = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
           "quinze": 15, "vingt": 20}
NUM = r"\d{1,3}(?:[   ]\d{3})*(?:,\d+)?|\d+(?:,\d+)?"
SALUTATION = re.compile(r"^(bonjour|bonsoir|madame|monsieur|cher|chère|hello|salut)\b", re.I)
CLOTURE = re.compile(r"^(bien (à vous|cordialement)|cordialement|(très )?belle (journée|soirée|fin)|bonne (journée|soirée)|"
                     r"merci encore|excellente|à (très )?bientôt|dans l'attente|au plaisir|sportivement)", re.I)
BLOQUANT, AVERT = "bloquant", "avertissement"


# ─────────────────────────────── lecture ───────────────────────────────

def charger(root: Path) -> dict:
    lire = lambda f: yaml.safe_load((root / f).read_text(encoding="utf-8"))
    cfg = {"lint": lire("config/lint.yml"), "comptes": lire("config/comptes.yml")}
    valides = set()
    faits = (root / instance.dossier(root) / "faits.md").read_text(encoding="utf-8").split("## À confirmer")[0]
    for ligne in faits.splitlines():
        if ligne.startswith("| ") and not ligne.startswith(("| Chiffre", "|---")):
            valides |= {c[:2] for c in chiffres(ligne.split("|")[1], cfg["lint"])}
    for p in sorted((root / "40-catalogue").glob("*.md")):
        valides |= {c[:2] for c in chiffres(p.read_text(encoding="utf-8"), cfg["lint"])}
    cfg["valides"] = valides
    return cfg


def lire_echange(chemin: Path) -> tuple[dict, str]:
    try:
        return fiches.lire(chemin)
    except fiches.Refus:
        return {}, chemin.read_text(encoding="utf-8")


def extraire_message(corps: str) -> tuple[str, str | None, str]:
    """(message, objet lu dans le message, préambule) : premier bloc ``` sinon le corps sous son titre."""
    m = re.search(r"^```[^\n]*\n(.*?)^```", corps, re.M | re.S)
    if m:
        message, preambule = m.group(1), corps[:m.start()]
    else:
        lignes = corps.splitlines()
        debut = next((i + 1 for i, l in enumerate(lignes) if re.match(r"^#{2,} .*\b(texte|message|corps)\b", l, re.I)), 0)
        fin = next((i for i in range(max(debut, 1), len(lignes)) if re.match(r"^#{1,6} ", lignes[i])), len(lignes))
        pleines = [i for i in range(debut, fin) if lignes[i].strip() and not lignes[i].startswith(("# ", "> "))]
        debut = next((i for i in pleines[:5] if SALUTATION.match(lignes[i].strip())), debut)   # notes avant le « Bonjour »
        preambule = "\n".join(lignes[:debut])
        message = "\n".join(l for l in lignes[debut:fin] if not l.startswith(("# ", "> ")))
    objet = None
    lignes = message.strip("\n").splitlines()
    if lignes and (o := re.match(r"^objet\s*:\s*(.+)$", lignes[0].strip(), re.I)):
        objet, message = o.group(1).strip(), "\n".join(lignes[1:])
    return message.strip("\n"), objet, preambule


def decouper(message: str) -> dict:
    """Salutation, lignes de texte, formule de fin, signature (lignes non vides)."""
    lignes = [l.strip() for l in message.splitlines() if l.strip()]
    sal = lignes.pop(0) if lignes and SALUTATION.match(lignes[0]) and len(lignes[0]) < 60 else None
    fin, signature = len(lignes), []
    p = re.escape(instance.prenom())
    debuts = [i for i, l in enumerate(lignes) if re.match(rf"^{p}\b(?![@.])", l, re.I) and len(l) < 120 and i >= len(lignes) - 6]
    if debuts:                                     # la signature commence au premier prénom d'un bloc de fin
        k = debuts[-1]
        while k > 0 and re.match(rf"^{p}\b", lignes[k - 1], re.I) and len(lignes[k - 1]) < 120:
            k -= 1
        bout = k
        while bout < len(lignes) and len(lignes[bout]) < 90 and not re.match(r"^(capitalis|envoy|relev|note)", lignes[bout], re.I):
            bout += 1
        fin, signature = k, lignes[k:bout]         # ce qui suit la signature (notes de suivi) n'est pas le message
    cloture = None
    if fin > 0 and len(lignes[fin - 1]) < 60 and (CLOTURE.match(lignes[fin - 1]) or lignes[fin - 1].endswith(",")):
        fin -= 1
        cloture = lignes[fin]
    texte = [l for l in lignes[:fin] if not l.startswith(">")]
    return {"salutation": sal, "texte": texte, "cloture": cloture, "signature": signature}


def phrases(texte: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.!?])\s+|\n", texte) if p.strip()]


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


# ─────────────────────────────── chiffres et dates ───────────────────────────────

def _nombre(s: str) -> float:
    s = s.lower()
    return float(NOMBRES[s]) if s in NOMBRES else float(re.sub(r"[   ]", "", s).replace(",", "."))


def chiffres(texte: str, lint: dict) -> list[tuple[str, float, str]]:
    """(genre, valeur, extrait) : montants (€, k€, M€), %, durées en ans ou mois, effectifs, « depuis AAAA »."""
    out = []
    for m in re.finditer(rf"({NUM})\s?(k€|K€|M€|€|%)", texte):
        v = _nombre(m.group(1)) * {"k€": 1e3, "K€": 1e3, "M€": 1e6}.get(m.group(2), 1)
        out.append(("pct" if m.group(2) == "%" else "eur", v, m.group(0)))
    mots = "|".join(NOMBRES)
    for m in re.finditer(rf"(?<![\w,])({NUM}|{mots})\s+(ans?|mois)\b", texte, re.I):
        out.append(("an" if m.group(2).lower().startswith("an") else "mois", _nombre(m.group(1)), m.group(0)))
    eff = lint.get("effectifs") or {}
    if eff:
        for m in re.finditer(rf"(?<![\w,])({NUM}|{mots})\s+({'|'.join(map(re.escape, eff))})\b", texte, re.I):
            out.append((eff[m.group(2).lower()], _nombre(m.group(1)), m.group(0)))
    for m in re.finditer(r"\bdepuis (?:\w+ )?((?:19|20)\d{2})\b", texte):
        out.append(("depuis", float(m.group(1)), m.group(0)))
    return out


def _date(a: int, m: int, j: int) -> date | None:
    try:
        return date(a, m, j)
    except ValueError:
        return None


def dates(texte: str, aujourd: date) -> list[tuple[date, int, str]]:
    """Dates complètes (jour et mois), ou jour de semaine + numéro ; jamais un jour ou un numéro seul."""
    out = []

    def annee(m: int, j: int, a: str | None) -> int:
        if a:
            return int(a) if len(a) == 4 else 2000 + int(a)
        d = _date(aujourd.year, m, j)
        if d and d - aujourd > timedelta(days=180):
            return aujourd.year - 1
        return aujourd.year + 1 if d and aujourd - d > timedelta(days=180) else aujourd.year   # le 20/12, « le 5/01 »

    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", texte):
        j, mo = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and (d := _date(annee(mo, j, m.group(3)), mo, j)):
            out.append((d, m.start(), m.group(0)))
    for m in re.finditer(rf"\b(\d{{1,2}})(?:er)?\s+({'|'.join(MOIS)})(?:\s+(\d{{4}}))?", texte, re.I):
        mo, j = MOIS[m.group(2).lower()], int(m.group(1))
        if d := _date(annee(mo, j, m.group(3)), mo, j):
            out.append((d, m.start(), m.group(0)))
    for m in re.finditer(rf"\b({'|'.join(JOURS)})\s+(\d{{1,2}})(?:er)?\b(?!\s*(?:{'|'.join(MOIS)}|/|h\b))", texte, re.I):
        jour, j = JOURS.index(m.group(1).lower()), int(m.group(2))
        cands = [d for k in (-1, 0, 1) if (d := _date(aujourd.year + (aujourd.month + k - 1) // 12,
                                                      (aujourd.month + k - 1) % 12 + 1, j)) and d.weekday() == jour]
        if cands:
            out.append((min(cands, key=lambda d: abs((d - aujourd).days)), m.start(), m.group(0)))
    return out


def _reference(texte: str, debut: int, lint: dict) -> bool:
    avant = texte[max(0, debut - 30):debut].lower()
    return any(r in avant for r in lint.get("references_passe", []))


# ─────────────────────────────── contexte ───────────────────────────────

def organisation(root: Path, chemin: Path) -> dict:
    try:
        rel = chemin.resolve().relative_to(root.resolve())
    except ValueError:
        return {}
    if len(rel.parts) < 2 or rel.parts[0] != "70-organisations" or not (f := root / rel.parts[0] / rel.parts[1] / "_fiche.md").is_file():
        return {}
    return lire_echange(f)[0] | {"slug": rel.parts[1]}


def adresse(root: Path, valeur) -> str | None:
    if not valeur:
        return None
    if (m := fiches.LIEN.search(str(valeur))) and (p := root / "80-personnes" / f"{m.group(1)}.md").is_file():
        return lire_echange(p)[0].get("email")
    return str(valeur) if "@" in str(valeur) else None


def reponse_promise(fm: dict, chemin: Path) -> bool:
    """Relance d'une réponse promise (décision a de l'utilisateur, 02/11/2026) : la même opportunité a déjà un remerciement,
    donc un rendez-vous a eu lieu et l'interlocuteur doit revenir. Elle se rappelle sans créneau (ton-de-voix)."""
    opp = fm.get("opportunite")
    if not opp or not str(fm.get("type_echange", "")).startswith("relance"):
        return False
    for f in chemin.parent.glob("*.md"):
        if f != chemin:
            autre = lire_echange(f)[0]
            if autre.get("type_echange") == "remerciement" and autre.get("opportunite") == opp:
                return True
    return False


def deduire_profil(fm: dict, chemin: Path, org: dict, lint: dict) -> str:
    if fm.get("canal") == "linkedin":
        return "linkedin"
    t = fm.get("type_echange") or (re.search(r"_([a-z-]+?)(?:-\d)?\.md$", chemin.name) or [None, None])[1]
    if t in (None, "candidature"):
        if fm:
            return "candidature" if fm.get("opportunite") else "prospection"
        return "prospection" if org.get("pipeline") == "intervention" else "candidature"   # sans frontmatter
    return (lint.get("type_echange") or {}).get(t) or {"relance": "relance"}.get(t, "reponse")


# ─────────────────────────────── les critères ───────────────────────────────

def verifier(root: Path, chemin: Path, cfg: dict, aujourd: date, profil: str = "auto") -> dict:
    lint, comptes = cfg["lint"], cfg["comptes"]
    fm, corps = lire_echange(chemin)
    message, objet_msg, preambule = extraire_message(corps)
    org = organisation(root, chemin)
    if profil == "auto":
        profil = deduire_profil(fm, chemin, org, lint)
    d = decouper(message)
    if not d["salutation"] and (not fm or fm.get("canal") in ("plateforme", "formulaire")):   # formulaire, notes
        return {"fichier": str(chemin), "profil": profil, "statut": None, "lint": "non_linte", "echecs": [],
                "avertissements": [], "non_verifies": ["message introuvable (ni frontmatter ni salutation)"]}
    texte = "\n".join(d["texte"])
    plein = "\n".join(filter(None, [d["salutation"], texte, d["cloture"]]))   # tout sauf la signature
    objet = fm.get("objet") or objet_msg or (re.search(r"^[-*\s]*objet\s*:\s*(.+?)\.?$", preambule, re.I | re.M) or [None, None])[1]
    expediteur = fm.get("expediteur") or (re.search(r"\bde\s*:\s*\**\s*([\w.+-]+@[\w.-]+)", preambule, re.I) or [None, None])[1]
    destinataire = adresse(root, fm.get("destinataire")) or (re.search(r"\bà\s*:\s*\**\s*([\w.+-]+@[\w.-]+)", preambule, re.I) or [None, None])[1]
    canal = fm.get("canal") or ("email" if expediteur else None)
    email = bool(canal and canal.startswith("email"))
    echecs, avert, non_verifies = [], [], []

    def ko(critere, ou, raison, attendu, sev=BLOQUANT):
        cible = echecs if sev == BLOQUANT else avert
        if any(e["critere"] == critere and e["raison"] == raison for e in cible):
            return
        cible.append({"critere": critere, "ligne": ou, "raison": raison, "attendu": attendu})

    def ligne_de(extrait: str) -> str:
        for i, l in enumerate(message.splitlines(), 1):
            if extrait in l:
                return f"ligne {i}"
        return "corps"

    # 1 EXPEDITEUR
    if canal is None:
        non_verifies.append("EXPEDITEUR")
    elif email:
        tous = {a for c in comptes["comptes"].values() for a in c["envoyer_en_tant_que"]}
        froid = comptes["expediteur"]["a_froid"]
        if not expediteur:
            ko("EXPEDITEUR", "frontmatter", "expéditeur absent", "une adresse de config/comptes.yml")
        elif expediteur not in tous:
            ko("EXPEDITEUR", "frontmatter", f"« {expediteur} » n'est pas un compte de {instance.prenom()}", "une adresse de config/comptes.yml")
        elif profil == "prospection" and expediteur != froid:
            ko("EXPEDITEUR", "frontmatter", f"mail à froid depuis « {expediteur} »", f"envoi depuis {froid} (règle du 14/10)")
        non_verifies.append("EXPEDITEUR (adresse qui a reçu le fil)")

    # 2 DESTINATAIRE
    robots = list(comptes.get("robots") or []) + list(lint.get("robots") or [])
    if not destinataire and not fm.get("destinataire"):
        (ko if fm else lambda *a, **k: non_verifies.append("DESTINATAIRE"))("DESTINATAIRE", "frontmatter", "destinataire absent", "une personne ou une adresse")
    elif destinataire and any(fnmatch.fnmatch(destinataire.lower(), r) for r in robots):
        ko("DESTINATAIRE", "frontmatter", f"« {destinataire} » est un robot", "une adresse humaine (config/comptes.yml § robots)")
    if profil in ("reponse", "remerciement", "relance"):
        non_verifies.append("DESTINATAIRE (tous les participants du fil)")

    # 3 BUILD_LEARN_LEAD
    blb = lint["build_learn_lead"]
    if profil in blb["profils"] and org.get("categorie") not in blb["sauf_categories"]:
        manque = [m for m in ("BUILD", "LEARN", "LEAD") if not re.search(rf"\b{m}\b", sans_accents(texte), re.I)]
        if manque:
            ko("BUILD_LEARN_LEAD", "corps", f"« {', '.join(manque)} » absent",
               "la proposition fait entendre BUILD, LEARN, LEAD (règle du 19/10/2026)")

    # 4 DATE_PERIMEE · 5 ETAPE_DATEE
    futur = False
    for dt, pos, extrait in dates(plein, aujourd):
        if dt < aujourd and not _reference(plein, pos, lint):
            ko("DATE_PERIMEE", ligne_de(extrait), f"« {extrait} » est passée",
               "retirer la date ou la référencer (« notre échange du … »)")
        elif dt >= aujourd:
            futur = True
    if not futur:
        for m in re.finditer(rf"\b({'|'.join(JOURS)})\b|\bsemaine (prochaine|du)\b|\bdemain\b|\bà \d{{1,2}} ?h(\d{{2}})?\b", plein, re.I):
            if not _reference(plein, m.start(), lint) and not re.search(r"\bde\s*$", plein[max(0, m.start() - 4):m.start()]):
                futur = True
                break
    if not futur:   # décision B du 28/10 : un appel proposé en question vaut étape (critère 2 : « un créneau proposé, un appel »)
        mots = "|".join(map(re.escape, lint.get("etape_appel", [])))
        futur = bool(mots) and any(p.rstrip().endswith("?") and re.search(rf"\b(?:{mots})", p, re.I) for p in phrases(plein))
    if not futur and profil not in ("refus", "linkedin"):
        sev = BLOQUANT if profil in ("prospection", "relance") and not reponse_promise(fm, chemin) else AVERT
        ko("ETAPE_DATEE", "corps", "aucune date future, aucun créneau ni appel proposé", "un créneau, un appel proposé (« Auriez-vous 30 minutes ? ») ou un envoi daté (critère 2 de plume)", sev)

    # 6 LONGUEUR
    seuil = lint["profils"][profil]
    if "caracteres" in seuil:
        if len(message) > seuil["caracteres"]:
            ko("LONGUEUR", "corps", f"{len(message)} caractères", f"≤ {seuil['caracteres']} caractères ({profil})")
    elif len(d["texte"]) > seuil["lignes"]:
        ko("LONGUEUR", "corps", f"{len(d['texte'])} lignes de texte", f"≤ {seuil['lignes']} lignes ({profil})", seuil.get("severite", BLOQUANT))

    # 7 OBJET
    if profil in ("prospection", "candidature") and canal != "plateforme":
        if not email:
            non_verifies.append("OBJET")
        elif not objet:
            ko("OBJET", "frontmatter", "objet absent", "un objet qui dit le bénéfice, ~60 caractères")
        else:
            if len(objet) > lint["objet"]["max"]:
                ko("OBJET", "objet", f"{len(objet)} caractères", f"≤ {lint['objet']['max']} (cible 60)")
            for t in lint["objet"]["interdits"]:
                if t.lower() in objet.lower():
                    ko("OBJET", "objet", f"« {t} » dans l'objet", "un objet sans ce terme")
            if re.search(r"[«»\"“”]", objet):
                ko("OBJET", "objet", "guillemets dans l'objet", "un objet sans guillemets")

    # 8 VOCABULAIRE_INTERDIT (tout le message hors signature)
    dom = (expediteur or "").rsplit("@", 1)[-1]
    for regle in lint["interdits"]:
        if regle.get("si_expediteur") and dom not in regle["si_expediteur"]:
            continue
        for ph in phrases(plein):
            for m in re.finditer(regle["motif"], ph, re.I):
                if profil in regle.get("profils_phrase", PROFILS) and any(t.lower() in ph.lower() for t in regle.get("phrases_tolerees", [])):
                    continue
                if profil in regle.get("profils_tolere", []) and regle.get("tolere_si") == "creneau" and (
                        dates(ph, aujourd) or re.search(rf"\b(créneau|dates?|{'|'.join(JOURS)}|\d{{1,2}} ?h)\b", ph, re.I)):
                    continue
                ko("VOCABULAIRE_INTERDIT", ligne_de(m.group(0)), f"« {m.group(0)[:60]} » : {regle['raison']}", "reformuler (config/lint.yml)")
    for client in lint.get("clients") or []:
        if re.search(rf"\b{re.escape(client)}\b", plein, re.I):
            ko("VOCABULAIRE_INTERDIT", ligne_de(client), f"nom de client « {client} »", "jamais un nom de client")

    # 9 CHIFFRE_NON_VALIDE
    for genre, v, extrait in chiffres(plein, lint):
        if (genre, v) not in cfg["valides"]:
            ko("CHIFFRE_NON_VALIDE", ligne_de(extrait.strip()), f"« {extrait.strip()} » absent des faits validés",
               f"un chiffre de {instance.dossier()}/faits.md ou de 40-catalogue/ (sinon : ne pas l'écrire)")

    # 10 PRIX_PRESENT
    prix = any(g == "eur" for g, _, _ in chiffres(plein, lint)) or "suite payante" in plein.lower()
    if profil == "prospection" and not prix:
        ko("PRIX_PRESENT", "corps", "aucun prix ni « suite payante »", "le prix du catalogue dès le premier message (critère 3 de plume)")
    elif profil == "candidature" and canal == "plateforme" and prix:
        ko("PRIX_PRESENT", "corps", "un prix dans une candidature de plateforme", "aucun prix : « se négocie de vive voix »")
    elif profil == "remerciement" and prix and fm.get("prix_autorise") is not True:
        ko("PRIX_PRESENT", "corps", f"un prix sans accord de {instance.prenom()}", "retirer le prix, ou `prix_autorise: true` sur son accord")

    # 11 OBJECTIF_UNIQUE
    if profil == "refus" and plein.count("?") > 1:
        ko("OBJECTIF_UNIQUE", "corps", f"{plein.count('?')} questions", "une seule question", AVERT)
    elif sum(plein.lower().count(x) for x in lint.get("demandes", [])) > 2:
        ko("OBJECTIF_UNIQUE", "corps", "plus de deux demandes explicites", "un seul objectif ? (jugement de plume)", AVERT)

    # 12 DONNEES_SENSIBLES
    for nom, motif in lint["motifs_sensibles"].items():
        if m := re.search(motif, message, re.I):
            ko("DONNEES_SENSIBLES", ligne_de(m.group(0)), f"{nom} : « {m.group(0)[:40]} »", "jamais dans un mail (interdit dur)")
    if m := re.search(lint["telephone"], plein):
        ko("DONNEES_SENSIBLES", ligne_de(m.group(0)), f"téléphone hors signature « {m.group(0)} »", "le numéro vit dans la signature seule")

    # 13 SIGNATURE
    if email:
        sig = " · ".join(d["signature"])
        attendues = comptes["signatures"]
        if coupe := re.search(r"\b([\w-]+) · (com|fr|co)\b", sig):   # piège gmail.url_rewrite : domaine en deux morceaux
            sig = sig.replace(coupe.group(0), f"{coupe.group(1)}.{coupe.group(2)}")
            ko("SIGNATURE", "fin", f"« {coupe.group(0)} » écrit en deux morceaux (piège gmail.url_rewrite)",
               "retaper le lien avant l'envoi ; à lever si le MCP ne réécrit plus les liens", AVERT)
        if not sig:
            ko("SIGNATURE", "fin", "signature absente", "une signature de config/comptes.yml § signatures")
        elif not any(all(part in sig for part in s.split(" · ")) for s in attendues.values()):
            manque = min(([p for p in s.split(" · ") if p not in sig] for s in attendues.values()), key=len)
            ko("SIGNATURE", "fin", f"« {', '.join(manque)} » absent ou altéré", "une signature de config/comptes.yml, liens en clair")
    elif canal is None:
        non_verifies.append("SIGNATURE")

    # 14 PREMIERE_PERSONNE
    p, n = re.escape(instance.prenom()), re.escape(instance.nom()) or r"(?!)"
    if m := re.search(rf"\b{p}(?: {n})? (?!(?:{n}|le|la|les|de|du|des|et|à|au)\b)[a-zàâçéèêëîïôûù]+", texte):
        ko("PREMIERE_PERSONNE", ligne_de(m.group(0)), f"« {m.group(0)} »", "à la première personne", AVERT)

    # 15 OUVERTURE
    if profil == "prospection" and d["texte"] and re.match(r"^(je\b|j['’]|moi\b)", d["texte"][0], re.I):
        ko("OUVERTURE", "ligne 1", f"ouvre sur « {d['texte'][0][:30]}… »", "l'ouverture dit ce que l'autre gagne", AVERT)

    return {"fichier": str(chemin), "profil": profil, "statut": fm.get("statut"), "lint": "ok" if not echecs else
            sorted({e["critere"] for e in echecs}), "echecs": echecs, "avertissements": avert, "non_verifies": non_verifies}


# ─────────────────────────────── sortie ───────────────────────────────

def rendu(r: dict) -> str:
    tete = "NON LINTÉ" if r["lint"] == "non_linte" else "OK" if not r["echecs"] else f"ÉCHEC · {len(r['echecs'])} critère(s)"
    l = [f"{tete} · profil {r['profil']}"]
    l += [f"{e['critere']} · {e['ligne']} · {e['raison']} · {e['attendu']}" for e in r["echecs"]]
    l += [f"⚠️ {e['critere']} · {e['ligne']} · {e['raison']} · {e['attendu']}" for e in r["avertissements"]]
    if r["non_verifies"]:
        l.append("non vérifié : " + " · ".join(r["non_verifies"]))
    if r["echecs"]:
        l.append("→ retour à plume avec ces raisons ; aucun brouillon Gmail créé.")
    return "\n".join(l)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("fichier", type=Path)
    p.add_argument("--profil", default="auto", choices=("auto",) + PROFILS)
    p.add_argument("--json", action="store_true")
    p.add_argument("--sans-ecrire", action="store_true")
    p.add_argument("--root", type=Path, default=instance.racine())
    p.add_argument("--date", help="date de référence AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    root = a.root.resolve()
    chemin = a.fichier if a.fichier.is_absolute() else (Path.cwd() / a.fichier)
    if not chemin.is_file():
        print(f"STOP · {a.fichier} introuvable", file=sys.stderr)
        return 1
    aujourd = date.fromisoformat(a.date) if a.date else date.today()
    r = verifier(root, chemin, charger(root), aujourd, a.profil)
    if not a.sans_ecrire and r["statut"] == "brouillon":
        try:
            fiches.modifier(root, str(chemin.resolve().relative_to(root)), {"lint": r["lint"]}, aujourd.isoformat())
        except (fiches.Refus, ValueError) as e:
            print(f"⚠️ champ lint non écrit : {e}", file=sys.stderr)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else rendu(r))
    return 2 if r["lint"] == "non_linte" else 1 if r["echecs"] else 0


if __name__ == "__main__":
    sys.exit(main())
