#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo formation` — une formation sur un sujet, à tout niveau, rattachée à un projet ou à une offre (18/11/2026).

Le patron vient d'une pratique réelle (un programme de progression écrit à la main, un mini-test lié à une offre) :
un point de départ mesuré, un objectif daté, des notions expliquées toujours dans le même ordre (terme → mécanisme →
analogie → outil → nuance), un exercice sur les données de l'apprenant, des questions sans notes, et un journal de
séances. Son défaut constaté — le journal jamais rempli — est traité ici : une formation ne se déclare pas acquise sans
séance notée ni exercice au résultat réel, et `/morning-routine` rappelle une séance due.

  ① solo formation nouvelle <sujet> --niveau … --objectif "…" [--echeance AAAA-MM-JJ] [--projet X | --offre <fiche>]
  ② (la session écrit le programme, les fiches et l'exercice dans le dossier créé)
  ③ solo formation seance <slug> --score N --acquis "…" [--a-revoir "…"] [--type quiz|exercice|test]
  ④ solo formation acquise <slug> --preuve "…"     refusé sans séance notée ni exercice au résultat réel
  ⑤ solo formation                                 les formations, la séance due ; `--resume` : une ligne pour /morning-routine
     solo done formation                           refuse une formation acquise sans preuve, un dossier incomplet

Les questions (20/11/2026) — QCM, questions ouvertes, re-test :
  solo formation questions <slug>                  valide la banque `questions.yml` et le cours `cours.yml` (FS-4 : la
                                                   théorie d'une notion, exemples tirés de tes projets) ; leur bilan
  solo formation jouer <slug> [--n 10] [--mode qcm|ouvertes|mixte] [--oral] [--terminal]
                                                   ouvre une séance : la page locale (navigateur), ou `--terminal` :
                                                   les questions sans leurs réponses, à poser dans la conversation
  solo formation jouer <slug> --lien [--seance S]  la séance en page à publier en lien privé (sous Claude Code, d'abord :
                                                   la page locale y est refusée) ; `--seance` reprend une séance ouverte
  solo formation lien <slug> --url <adresse>       garde son lien : les séances suivantes s'y republient
  solo formation recevoir <slug> --seance S --depuis <fichier.json>   les réponses envoyées depuis la page, rangées
                                                   d'un coup, puis la séance close si rien n'attend une note
  solo formation repondre <slug> --seance S --question Q --reponse "…" [--oral]     (mode --terminal) corrige un QCM,
                                                   range une réponse ouverte mot pour mot
  solo formation noter <slug>                      les réponses ouvertes à noter ; `--reponse R --score N --retour "…"`
  solo formation clore <slug> --seance S           le score de la séance, sa ligne au journal
  solo formation maitrise <slug>                   notion par notion : acquise, en cours, à revoir, due
  solo formation garder <slug> --reponse R         « elle me ressemble » : copiée mot pour mot dans plume/exemples/
  solo formation comprehension <slug>              (FS-5) les encadrés du cours « pas compris » / « pas sûr » et les
                                                   demandes de reformulation : ce que la session réécrit d'abord
  solo formation bases                             la formation native « Les bases de ton assistant » : fichier .md,
                                                   les neuf notions de base (18 QCM) ; déjà là : complétée
  solo formation cadence <slug> --cadence …        son rythme : deux-par-jour · chaque-jour · tous-les-2-jours ·
                                                   chaque-semaine · a-la-demande (ajustable quand il veut)
  solo formation jouer <slug> --notion "…"         seulement cette notion : apprise au moment où on la rencontre
  solo formation tableau                           le tableau de bord (`_vues/formations.html`), régénéré
  solo formation oublier <slug> [--reponse R | --comprehension] [--oui]   efface une réponse, ton ressenti, ou toute la
                                                   formation ; sans `--oui`, montre seulement ce qui partirait
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import formation_fiche  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402
from formation_fiche import (  # noqa: E402,F401  (ré-exportés : video, done et les tests lisent `formation.<nom>`)
    CADENCES, DOSSIER, FORMATS, MODELES, NIVEAUX, OBJECTIFS, RESSOURCES, RESULTAT_VIDE, SEANCE_DUE, STATUTS, TYPES_SEANCE, Refus,
    acquise, cadence, ecran, etat, exercices_faits, formations, lire, nouvelle, rendre, resume, seance, seances, slug)
from formation_fiche import verifier as _verifier_fiche  # noqa: E402
import formation_banque as banque  # noqa: E402


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done formation` : les formations (fiche), puis leurs questions — une banque écrite mais invalide bloque ; une
    réponse ouverte sans note, une séance jamais close sont des réserves."""
    blocages, reserves, chiffres = _verifier_fiche(racine, aujourd)
    notees = 0
    for _, _, d in formations(racine):
        p = d / banque.BANQUE
        if not p.is_file() or not (d / banque.REPONSES).is_file() and "questions: []" in p.read_text(encoding="utf-8"):
            continue                                                             # pas de banque, ou le gabarit encore vide
        try:
            qs = banque.banque(d)
            rs = banque.reponses(d)
        except Refus as e:
            blocages.append(f"QUESTIONS  {d.name} : {e}")
            continue
        try:
            if banque.cours(d, qs) is None:
                reserves.append(f"{d.name} : pas encore de cours ({banque.COURS}) — la séance s'ouvre sur les questions")
        except Refus as e:
            blocages.append(f"COURS      {d.name} : {e}")
        notees += sum(r.get("score") is not None for r in rs)
        if n := sum(r.get("score") is None for r in rs):
            reserves.append(f"{d.name} : {n} réponse(s) ouverte(s) à noter (`formation noter {d.name}`)")
        for sid in banque.seances_ouvertes(d):
            if any(r["seance"] == sid for r in rs) and all(r.get("score") is not None for r in rs if r["seance"] == sid):
                reserves.append(f"{d.name} : séance {sid} à clore (`formation clore {d.name} --seance {sid}`)")
    return blocages, reserves, chiffres | {"reponses_notees": notees}


def _sortie(a, donnees, texte: str) -> int:
    print(json.dumps(donnees, ensure_ascii=False, indent=1) if a.json else texte)
    return 0


def _slug(a) -> str:
    if not a.cible:
        raise Refus(f"{a.action} attend la formation (son dossier dans {DOSSIER}/)")
    return a.cible


def _cli_nouvelle(a, racine, aujourd) -> int:
    if not a.cible or not a.niveau:
        raise Refus("nouvelle attend le sujet et --niveau (decouverte · guide · autonome)")
    d = nouvelle(racine, a.cible, a.niveau, a.objectif or "", aujourd, a.echeance, a.projet, a.offre,
                 a.objectif_type, a.format)
    print(f"✅ {d.relative_to(racine)} créée : programme (README), fiche de notions, exercice et journal à écrire avec {instance.prenom()}")
    return 0


BASES = {"sujet": "Les bases de ton assistant", "niveau": "decouverte", "type": "mise-a-niveau", "format": "qcm",
         "objectif": "Expliquer en deux minutes, sans notes, ce que sont le focus, une commande, un skill, un module, un agent, "
                     "un sub-agent, un hook, ce qui est natif ou à toi, et un fichier .md"}


def completer_bases(d: Path) -> tuple[list[str], list[str]]:
    """(notions ajoutées, questions ajoutées) : les bases d'une instance d'avant reçoivent les notions natives qui lui
    manquent (21/12/2026 : six notions → neuf). On AJOUTE au bout de ses deux fichiers, ligne pour ligne ; rien de ce
    qu'elle porte n'est réécrit ni retiré (ses exemples à elle, son historique, « le point de reprise »)."""
    import formation_bases
    return formation_bases.completer(d, MODELES / "bases")


def _cli_bases(a, racine, aujourd) -> int:
    """La formation native aux bases de l'assistant (04/12/2026) : la même pour tous, cours et 12 questions à choix
    déjà écrits ; la session y ajoute un exemple tiré de la journée de l'utilisateur, notion par notion."""
    deja = racine / DOSSIER / slug(BASES["sujet"])
    if (deja / "README.md").is_file():
        notions, ids = completer_bases(deja)
        qs = banque.banque(deja)
        banque.cours(deja, qs)                                  # refuse un ensemble devenu invalide
        print(f"✅ {deja.relative_to(racine)} : {len(notions)} notion(s) ajoutée(s) ({', '.join(notions)}), {len(ids)} question(s)"
              if notions or ids else f"✅ {deja.relative_to(racine)} : déjà à jour, rien à ajouter")
        return 0
    d = nouvelle(racine, BASES["sujet"], BASES["niveau"], BASES["objectif"], aujourd, None, None, None,
                 BASES["type"], BASES["format"], modele="bases")
    if a.cadence:
        cadence(racine, d.name, a.cadence, aujourd)
    qs = banque.banque(d)
    print(f"✅ {d.relative_to(racine)} créée : cours natif ({len(banque.cours(d, qs))} notions) et {len(qs)} questions à choix déjà "
          f"écrits. À faire avec {instance.prenom()} : un exemple tiré de sa journée par notion (`exemples_en_plus`), puis "
          f"`formation questions {d.name}` et `formation jouer {d.name} --mode qcm`")
    return 0


def _cli_cadence(a, racine, aujourd) -> int:
    if not a.cadence:
        raise Refus(f"cadence attend --cadence ({' · '.join(CADENCES)})")
    cadence(racine, _slug(a), a.cadence, aujourd)
    print(f"✅ rythme de {a.cible} : {a.cadence}" + (" (jamais proposée : à sa demande)" if CADENCES[a.cadence] is None else ""))
    return 0


def _cli_seance(a, racine, aujourd) -> int:
    if not a.cible or a.score is None:
        raise Refus("seance attend la formation et --score")
    n = seance(racine, a.cible, a.score, a.acquis or "", aujourd, a.a_revoir, a.type)
    print(f"✅ séance notée ({n} au journal)")
    return 0


def _cli_acquise(a, racine, aujourd) -> int:
    nom = _slug(a)
    ecrits = acquise(racine, nom, a.preuve or "", aujourd)
    print("✅ acquise : " + ", ".join(ecrits))
    d = racine / DOSSIER / nom
    if (d / banque.BANQUE).is_file():                 # l'écriture est faite : un défaut de la banque n'est qu'un avertissement
        try:
            faibles = [m["notion"] for m in banque.maitrise(d, banque.loi(racine), aujourd) if m["etat"] != "acquise"]
        except Refus as e:
            print(f"⚠️ maîtrise par notion non lue ({e})")
        else:
            if faibles:
                print("⚠️ notions pas encore acquises aux questions : " + ", ".join(faibles) + " (un re-test : `formation jouer`)")
    print(f"💡 à proposer à {instance.prenom()} : une ligne dans {instance.dossier(racine)}/faits.md (ce qu'il sait faire, la preuve, la date). Rien n'y est écrit sans son accord.")
    return 0


def _cli_questions(a, racine, aujourd) -> int:
    d = banque.dossier(racine, _slug(a))
    qs = banque.banque(d)
    b = banque.bilan_banque(qs)
    c = banque.cours(d, qs)
    b["cours"] = None if c is None else {"notions": len(c), "exemples": sum(len(x["exemples"]) for x in c.values()),
                                         "existe": sum(e["cas"] == "existe" for x in c.values() for e in x["exemples"]),
                                         "projets": sorted({e["projet"] for x in c.values() for e in x["exemples"]})}
    ligne_cours = (f"\n⚠️ pas encore de cours ({banque.COURS}) : la séance s'ouvrira sur les questions" if c is None else
                   f"\n✅ cours valide : {b['cours']['notions']} notions, {b['cours']['exemples']} exemples "
                   f"({b['cours']['existe']} qui existent déjà, les autres qui pourraient servir) · projets : "
                   + " · ".join(b["cours"]["projets"]))
    return _sortie(a, b, f"✅ banque valide : {b['questions']} questions ({b['qcm']} QCM, {b['ouvertes']} ouvertes), "
                         f"{len(b['notions'])} notions, {b['avec_source']} tirées d'un fichier à toi\n   notions : "
                         + " · ".join(b["notions"]) + ligne_cours)


def _ou(projet: str) -> str:
    return "Dans ta vie" if projet.strip().lower() == "ta vie" else f"Dans {projet}"


def _cli_jouer(a, racine, aujourd) -> int:
    nom = _slug(a)
    d = banque.dossier(racine, nom)
    fm, _ = lire(d / "README.md")
    mode = a.mode or fm.get("format") or "mixte"
    oral = a.oral or (fm.get("objectif_type") == "entretien" and not a.ecrit)
    if a.notion and a.notion not in (connues := sorted({q["notion"] for q in banque.banque(d)})):
        raise Refus(f"notion {a.notion!r} inconnue ({' · '.join(connues)})")
    if a.lien and a.seance:                       # la séance déjà ouverte (port local refusé) passe en page, sans doublon
        o = banque.seances_ouvertes(d).get(a.seance)
        if not o:
            raise Refus(f"séance {a.seance!r} inconnue ou déjà close")
        o = o | {"formation": nom}
    else:
        o = banque.ouvrir(racine, nom, aujourd, a.n, mode, oral, a.graine, a.notion)
    if a.lien:
        import formation_page
        f = formation_page.page_lien(racine, nom, o, instance.lire(racine / "config/instance.yml")["assistant"])
        deja = formation_page.lien_publie(racine, nom)
        regles = json.dumps(formation_page.DB_REGLES, ensure_ascii=False)
        code = _sortie(a, o | {"page": str(f.relative_to(racine)), "lien": deja},
                       f"🎓 séance {o['seance']} — {len(o['questions'])} questions, en page à publier en lien privé : "
                       f"{f.relative_to(racine)}\n→ " + (f"republie-la à son lien, qui ne change pas : {deja}" if deja else
                       f"publie-la avec ton outil de pages (artefact), déclare sa base {regles}, donne le lien, puis "
                       f"`{instance.cli()} formation lien {nom} <adresse>`")
                       + f"\n→ quand il dit « c'est envoyé » : lis la base de la page, document `reponses/{o['seance']}`, "
                       f"écris-le tel quel dans un fichier de travail, puis "
                       f"`{instance.cli()} formation recevoir {nom} --seance {o['seance']} --depuis <fichier>`")
    elif a.terminal:
        toutes = banque.banque(d)
        qs = {q["id"]: q for q in toutes}
        c = banque.cours(d, toutes) or {}
        o["questions"] = [banque.publique(qs[i]) for i in o["questions"]]
        o["cours"] = {q["notion"]: c[q["notion"]] for q in o["questions"] if q["notion"] in c} or None
        lignes = [f"🎓 séance {o['seance']} — {len(o['questions'])} questions ({mode}{', à l’oral' if oral else ''}). "
                  + ("Le cours d'une notion d'abord, puis ses questions, une à la fois, sans notes." if c else
                     f"Une à la fois, sans notes. (Pas encore de cours : {banque.COURS} à écrire.)")]
        vues = set()
        for i, q in enumerate(o["questions"], 1):
            if q["notion"] in c and q["notion"] not in vues:
                vues.add(q["notion"])
                x = c[q["notion"]]
                lignes.append(f"\n📖 cours — {q['notion']}\n   {x['definition']}")
                lignes += [f"   • {_ou(e['projet'])} ({'ça existe déjà' if e['cas'] == 'existe' else 'ça pourrait servir'}) : "
                           f"{e['texte']}" + (f" [{e['fichier']}]" if e.get("fichier") else "") for e in x["exemples"]]
                lignes += [f"   * {mot} : {glose}" for mot, glose in (x.get("glossaire") or {}).items()]
                for k, titre in (("analogie", "Pour te le représenter"), ("mecanisme", "Comment ça marche"),
                                 ("nuance", "Ce que ça change pour toi")):
                    if x.get(k):
                        lignes.append(f"   {titre} : {x[k]}")
            lignes.append(f"\n{i}. [{q['id']} · {q['notion']}] {q['enonce']}" + (f"\n   (d'après {q['source']})" if q.get("source") else ""))
            lignes += [f"   {j}) {c}" for j, c in enumerate(q.get("choix") or [], 1)]
        code = _sortie(a, o, "\n".join(lignes))
    else:
        import formation_page
        try:
            code = formation_page.servir(racine, nom, o, aujourd, ouvrir=not a.sans_ouvrir)
        except OSError as e:                      # séance d'essai du 06/12 : port refusé par le bac à sable de Claude Code
            print(f"⛔ la page de ton ordinateur ne peut pas s'ouvrir d'ici ({e.strerror or e}). La séance {o['seance']} "
                  f"reste ouverte, rien n'est perdu.\n→ la même séance en lien privé, à cliquer : "
                  f"`{instance.cli()} formation jouer {nom} --lien --seance {o['seance']}`\n"
                  f"→ sans outil de pages seulement : `--terminal` (dans la conversation)")
            return 3
    if not a.json and (ligne := formation_fiche.invite_cadence(racine)):   # le rythme, demandé une fois (04/12)
        print(ligne)
    return code


def _cli_repondre(a, racine, aujourd) -> int:
    if not (a.seance and a.question) or a.reponse is None:
        raise Refus("repondre attend --seance, --question et --reponse")
    r = banque.repondre(racine, _slug(a), a.seance, a.question, a.reponse, aujourd, "oral" if a.oral else "ecrit")
    if "juste" in r:
        texte = ("✅ juste" if r["juste"] else f"❌ la bonne réponse : {r['bonne']}") + f" — {r['explication']}"
    else:
        texte = f"📝 rangée mot pour mot ({r['reponse']}), à noter. Les points attendus : " + " · ".join(map(str, r["attendu"]))
    return _sortie(a, r, texte)


def _cli_lien(a, racine, aujourd) -> int:
    import formation_page
    nom = _slug(a)
    formation_page.garder_lien(racine, nom, a.url or "", aujourd)
    print(f"✅ lien gardé ({banque.dossier(racine, nom).relative_to(racine)}/{formation_page.LIEN}) : les prochaines "
          f"séances de « {nom} » se republient à cette même adresse\n→ {a.url}")
    return 0


def _cli_recevoir(a, racine, aujourd) -> int:
    """Les réponses envoyées depuis la page en lien (`reponses/<séance>` de sa base), rangées d'un coup, puis la séance
    close si rien n'attend une note. Une seule commande : la séance du 06/12 rangeait réponse par réponse, en boucle."""
    nom = _slug(a)
    if not (a.seance and a.depuis):
        raise Refus("recevoir attend --seance et --depuis <fichier> (le document `reponses/<séance>` de la page, tel quel)")
    if not a.depuis.is_file() or a.depuis.stat().st_size > 256_000:
        raise Refus("--depuis : un fichier JSON de 256 Ko au plus")
    try:
        doc = json.loads(a.depuis.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Refus(f"--depuis : JSON illisible ({e})")
    doc = doc.get("data", doc) if isinstance(doc, dict) else doc
    if not isinstance(doc, dict) or not isinstance(doc.get("reponses"), list):
        raise Refus("--depuis : un objet {seance, reponses: [{question, reponse}]}")
    if doc.get("seance") not in (None, a.seance):
        raise Refus(f"--depuis : ces réponses sont celles de la séance {doc.get('seance')!r}, pas de {a.seance!r}")
    d = banque.dossier(racine, nom)
    o = banque.seances_ouvertes(d).get(a.seance)
    if not o:
        raise Refus(f"séance {a.seance!r} inconnue ou déjà close")
    deja = {r["question"] for r in banque.reponses(d) if r["seance"] == a.seance}
    lignes, faites = [], 0
    for x in doc["reponses"]:
        if not isinstance(x, dict) or x.get("question") not in o["questions"]:
            raise Refus(f"--depuis : {x!r} n'est pas une question de la séance {a.seance}")
        if x["question"] in deja or x.get("reponse") in (None, ""):
            continue
        r = banque.repondre(racine, nom, a.seance, x["question"], str(x["reponse"]), aujourd, "ecrit")
        faites += 1
        lignes.append(f"{'✅' if r.get('juste') else '❌' if 'juste' in r else '📝'} {x['question']} · {r.get('notion', '')}"
                      + ("" if r.get("juste") or "juste" not in r else f" — la bonne réponse : {r['bonne']}")
                      + (f" — {r['explication']}" if r.get("explication") else ""))
    attente = sum(r.get("score") is None for r in banque.reponses(d) if r["seance"] == a.seance)
    if attente:
        lignes.append(f"📝 {attente} réponse(s) ouverte(s) à noter : `formation noter {nom}`, puis `formation clore {nom} --seance {a.seance}`")
        return _sortie(a, {"rangees": faites, "a_noter": attente}, "\n".join(lignes))
    r = banque.cloturer(racine, nom, a.seance, aujourd)
    lignes.append(f"✅ séance {r['seance']} : {r['score']}/100 sur {r['reponses']} réponses"
                  + (f" · acquis : {', '.join(r['acquis'])}" if r["acquis"] else "")
                  + (f" · à revoir : {', '.join(r['a_revoir'])}" if r["a_revoir"] else ""))
    return _sortie(a, {"rangees": faites} | r, "\n".join(lignes))


def _cli_noter(a, racine, aujourd) -> int:
    nom = _slug(a)
    if a.reponse is None:
        att = banque.en_attente(banque.dossier(racine, nom))
        texte = "\n\n".join(f"📝 {x['reponse']} [{x['notion']} · {x['mode']}] {x['enonce']}\n   attendu : " + " · ".join(map(str, x["attendu"]))
                              + f"\n   sa réponse : {x['texte']}" for x in att) or "Aucune réponse ouverte à noter."
        return _sortie(a, att, texte)
    if a.score is None:
        raise Refus("noter attend --score (sur 100) et --retour")
    banque.noter(racine, nom, a.reponse, a.score, a.retour or "", aujourd)
    print(f"✅ {a.reponse} notée {a.score}/100")
    return 0


def _cli_clore(a, racine, aujourd) -> int:
    if not a.seance:
        raise Refus("clore attend --seance")
    r = banque.cloturer(racine, _slug(a), a.seance, aujourd)
    return _sortie(a, r, f"✅ séance {r['seance']} : {r['score']}/100 sur {r['reponses']} réponses"
                         + (f" · {r['passees']} passée(s), comptée(s) comme non réussie(s)" if r.get("passees") else "")
                         + (f" · acquis : {', '.join(r['acquis'])}" if r["acquis"] else "")
                         + (f" · à revoir : {', '.join(r['a_revoir'])}" if r["a_revoir"] else "")
                         + ("" if r["au_journal"] else " · formation déjà acquise : re-test rangé, journal des séances inchangé"))


ETATS = {"acquise": "✅ acquise", "en_cours": "🟡 en cours", "a_revoir": "🔴 à revoir", "neuve": "⚪ jamais vue"}


def _cli_maitrise(a, racine, aujourd) -> int:
    m = banque.maitrise(banque.dossier(racine, _slug(a)), banque.loi(racine), aujourd)
    lignes = ["| Notion | Ton ressenti | Aux questions | Moyenne | Réponses | Dernière fois | À revoir le |",
              "|---|---|---|---|---|---|---|"]
    lignes += [f"| {x['notion']} | {RESSENTIS.get(x['ressenti'], '—')} | {ETATS[x['etat']]}{' · ⏳ due' if x['due'] else ''} | "
               f"{x['taux'] if x['taux'] is not None else '—'} | "
               f"{x['reponses']} | {x['derniere'] or '—'} | {x['prochaine'] or '—'} |" for x in m]
    return _sortie(a, m, "\n".join(lignes))


RESSENTIS = {"a_l_aise": "✓ à l'aise", "presque": "? presque", "pas_encore": "✗ pas encore"}   # les icônes de la page
BLOCS_DITS = {"definition": "la définition", "analogie": "l'image", "mecanisme": "comment ça marche",
              "nuance": "ce que ça change pour toi", "exemples": "les exemples"}


def _cli_comprehension(a, racine, aujourd) -> int:
    """FS-5 : ce que l'assistant reprend avant la séance suivante — les encadrés qui ont résisté, les demandes que la
    page n'a pas pu servir. Personnel : rien ne sort de l'instance."""
    d = banque.dossier(racine, _slug(a))
    x = banque.a_reecrire(d)
    dit = {"pas_compris": "pas compris", "pas_sur": "pas sûr"}
    lignes = ([f"✏️ {len(x)} encadré(s) à reprendre dans {banque.COURS} (reformuler, ou un autre exemple de ses projets) :"]
              + [f"   · {e['notion']} — {BLOCS_DITS.get(e['bloc'], e['bloc'].replace('exemple-', 'exemple '))} : "
                 f"{dit.get(e['pourquoi'], e['pourquoi'])}" for e in x]) if x else (
        ["✅ rien à reprendre : tout ce que tu as jugé est compris"] if banque.comprehension(d) else
        ["⚪ aucun ressenti encore : aucun encadré du cours n'a été jugé (✓ ? ✗ sur la page de séance)"])
    return _sortie(a, x, "\n".join(lignes))


def _cli_garder(a, racine, aujourd) -> int:
    if a.reponse is None:
        raise Refus("garder attend --reponse (son identifiant, donné par `formation noter` ou la page)")
    p = banque.garder(racine, _slug(a), a.reponse, aujourd)
    print(f"✅ gardée mot pour mot : {p.relative_to(racine)}\n💡 l'agent greffier peut en tirer une règle de style à PROPOSER "
          f"(ton de voix à l'écrit, expression à l'oral) ; rien ne s'écrit dans ces deux fichiers sans l'accord de {instance.prenom()}.")
    return 0


def _cli_oublier(a, racine, aujourd) -> int:
    if a.comprehension:
        if a.reponse is not None:
            raise Refus("--comprehension efface tout le ressenti de la formation ; il ne se combine pas avec --reponse "
                        "(une réponse s'efface seule, sans --comprehension)")
        b = banque.oublier_comprehension(racine, _slug(a), a.oui)
        if not b["efface"]:
            print(f"⚠️ rien n'est effacé encore. Partiraient : tout ton ressenti de {b['formation']} "
                  f"({b['lignes']} ligne(s) : compris · pas sûr · pas compris, demandes de reformulation). Tes réponses "
                  "restent.\n   Pour effacer : la même commande avec --oui." if b["lignes"] else
                  f"✅ aucun ressenti enregistré pour {b['formation']}.")
            return 0
        import formation_page
        formation_page.tableau(racine, aujourd)
        print(f"✅ effacé : ton ressenti de {b['formation']} — {b['lignes']} ligne(s) ; tableau de bord régénéré. Tes "
              "réponses restent. Si ton instance est suivie par git, les anciennes versions restent dans son historique : "
              "solo ne le réécrit pas.")
        return 0
    b = banque.oublier(racine, _slug(a), a.reponse, a.oui)
    quoi = f"la réponse {b['reponse']}" if b["reponse"] else f"toute la formation ({b['dossier']}/)"
    detail = f"{b['lignes']} ligne(s) du journal des réponses" + (f", {len(b['copies'])} copie(s) gardée(s) : " + ", ".join(b["copies"]) if b["copies"] else "")
    if not b["efface"]:
        print(f"⚠️ rien n'est effacé encore. Partiraient : {quoi} — {detail}.\n   Pour effacer : la même commande avec --oui "
              f"(sans retour possible ; l'historique git de l'instance, s'il existe, en garde une trace).")
        return 0
    print(f"✅ effacé : {quoi} — {detail}.\n   Le tableau se met à jour au prochain `formation tableau`. "
          f"Si l'instance est versionnée par git, son historique garde une trace des versions d'avant.")
    return 0


def _cli_tableau(a, racine, aujourd) -> int:
    import formation_page
    p = formation_page.tableau(racine, aujourd)
    print(f"✅ tableau de bord : {p.relative_to(racine)}")
    if not a.sans_ouvrir:
        ouvert, phrase = formation_page.montrer(p.as_uri())
        if not ouvert:
            print(phrase)
    return 0


ACTIONS = {"nouvelle": _cli_nouvelle, "bases": _cli_bases, "cadence": _cli_cadence, "seance": _cli_seance, "acquise": _cli_acquise, "questions": _cli_questions,
           "jouer": _cli_jouer, "repondre": _cli_repondre, "recevoir": _cli_recevoir, "lien": _cli_lien, "noter": _cli_noter, "clore": _cli_clore,
           "maitrise": _cli_maitrise, "garder": _cli_garder, "tableau": _cli_tableau, "oublier": _cli_oublier,
           "comprehension": _cli_comprehension}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=list(ACTIONS))
    p.add_argument("cible", nargs="?", help="nouvelle : le sujet · les autres : le dossier de la formation")
    p.add_argument("--niveau", choices=list(NIVEAUX))
    p.add_argument("--objectif")
    p.add_argument("--objectif-type", choices=list(OBJECTIFS), help="entretien · maitrise · mise-a-niveau")
    p.add_argument("--format", choices=list(FORMATS), help="qcm · ouvertes · mixte")
    p.add_argument("--echeance")
    p.add_argument("--projet")
    p.add_argument("--offre", help="chemin d'une fiche opportunité (70-organisations/…)")
    p.add_argument("--score", type=int)
    p.add_argument("--acquis")
    p.add_argument("--a-revoir", default="")
    p.add_argument("--type", default="quiz", choices=list(TYPES_SEANCE))
    p.add_argument("--preuve")
    p.add_argument("--n", type=int, help="jouer : nombre de questions (sinon la loi)")
    p.add_argument("--mode", choices=list(banque.MODES_TIRAGE), help="jouer : sinon le format de la formation, sinon mixte")
    p.add_argument("--oral", action="store_true", help="réponses dictées à voix haute (défaut d'un objectif entretien)")
    p.add_argument("--ecrit", action="store_true", help="jouer : réponses écrites, même pour un objectif entretien")
    p.add_argument("--terminal", action="store_true", help="jouer : sans navigateur, les questions dans la conversation")
    p.add_argument("--lien", action="store_true", help="jouer : la séance en page à publier en lien privé (outil de pages du harnais)")
    p.add_argument("--url", help="lien : l'adresse que l'outil de pages a rendue")
    p.add_argument("--depuis", type=Path, help="recevoir : le document `reponses/<séance>` de la page en lien, en JSON")
    p.add_argument("--sans-ouvrir", action="store_true", help="jouer, tableau : ne pas ouvrir le navigateur (tests)")
    p.add_argument("--notion", help="jouer : seulement les questions de cette notion (apprise au moment où on la rencontre)")
    p.add_argument("--cadence", choices=list(CADENCES), help="bases, cadence : le rythme choisi par l'utilisateur")
    p.add_argument("--graine", type=int, help="jouer : tirage reproductible (tests)")
    p.add_argument("--seance")
    p.add_argument("--question")
    p.add_argument("--reponse")
    p.add_argument("--retour")
    p.add_argument("--comprehension", action="store_true", help="oublier : seulement ton ressenti (compris · pas sûr…)")
    p.add_argument("--oui", action="store_true", help="oublier : effacer pour de bon (sans : montrer ce qui partirait)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--resume", action="store_true")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    try:
        try:
            aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
        except ValueError:
            raise Refus(f"--date {a.date!r} : une date AAAA-MM-JJ")
        if a.action:
            return ACTIONS[a.action](a, racine, aujourd)
    except (Refus, tracking.Invalid, OSError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    lignes = etat(racine, aujourd)
    print(json.dumps(lignes, ensure_ascii=False, indent=1) if a.json else resume(lignes) if a.resume else ecran(lignes, aujourd), end="" if a.resume else "")
    if a.resume and resume(lignes):
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
