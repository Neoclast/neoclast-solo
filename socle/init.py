#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo init <dossier> --reponses r.yml [--plan]` — créer une instance neuve depuis les réponses de `/installer`.
`solo init <instance> --ajouter m1,m2 [--plan]` — activer un module sur une instance existante, sans réinstaller.
`solo init <instance> --maj-reglages [--plan]` — poser les réglages du socle commun sur une instance existante.

Déterministe : les mêmes réponses donnent le même squelette (le test de réversibilité en dépend). Le questionnaire est
posé par `/installer`, qui passe les réponses sur l'entrée standard (`--reponses -`) ; ce script ne pose aucune question.
- refuse un dossier non vide, un dossier dans le moteur, un module sans son prérequis ; `--plan` n'écrit rien ;
- installe seulement les commandes, agents et skills des modules actifs (`modules.yml`), un lien par fichier ;
- écrit `config/instance.yml`, `config/comptes.yml` (module email), `.claude/settings.json` (verrous du moteur et
  garde Sherpa du socle commun), `.claude/neoclast-profil` (= socle), le lien `socle_commun`,
  `CLAUDE.md`, `00-boussole/priorites.md`, `suivi/etat.json` vide et ses vues, le dossier du protagoniste ;
- garde toutes les réponses mot pour mot dans `00-boussole/reponses-installation.yml` (rien ne se perd).
Aucun envoi, aucun compte créé, aucun accès réseau.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import sys

import yaml

MOTEUR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MOTEUR / "socle"))
import codex  # noqa: E402
import connecteur_google  # noqa: E402
from courrier_branchement import branchement_courrier  # noqa: E402
import droits, enregistrer, maj_custom, modules  # noqa: E402  (enregistrer : la première sauvegarde, 05/12)
import gabarit as gabarit_md  # noqa: E402  (le module ; `gabarit` local = le modèle de réglages)
import instance  # noqa: E402
from scan import zones_ecriture, zones_rangement  # noqa: E402,F401  (lues aussi par codex.py)
import tracking  # noqa: E402

LIENS_SCRIPTS = ("solo.py", "done.py", "tri.py", "menage.py", "menage_executer.py", "connecteur_google.py", "hooks")
AIDE_REPONSES = """Réponses YAML de /installer (« je passe » = clé absente), sur l'entrée standard (`--reponses -`), jamais dans le moteur :

assistant: Ada                          # Q1
protagoniste: {prenom: Lou, nom: Martin}  # Q2 (dossier facultatif : 10-<prénom> par défaut)
cli: ada                                # nom de la commande (minuscules) ; « solo » reste le moteur
outil: claude                           # Q0 : claude · codex · les-deux (absent = claude)
raison: "…"                             # Q3, mot pour mot
modules: [pipeline, catalogue, marketing, media, veille, admin, ventures, video]   # 19/12 : jobs → pipeline
travail: plusieurs                      # Q4
recherche: "…"                          # Q5 (module jobs)
jobs:                                   # Q5 bis (module jobs) : fraîcheur et canaux ; absent = 3 j / 7 j, aucun canal
  fraicheur: {a_saisir: 3, max: 7}      # ⚡ « à saisir » jusqu'à 3 j ; au-delà de 7 j, jamais montrée (conseil)
  canaux: [linkedin-alertes, indeed-alertes, {cle: wttj-site, quand: jour}]   # pris dans CATALOGUE_CANAUX
offre: "…"                              # Q6 (module catalogue)
comptes: {pro: lou@exemple.fr, perso: lou.m@exemple.fr}   # Q8 (modules email et pipeline : d'où partent les brouillons)
signature: "Conseil en organisation · ada-conseil.fr"   # facultatif : ajouté après « Prénom Nom »
veille: "…"                             # Q9
ventures: "…"                           # Q10
amorce: {reponse: "…", public: recruteur-rh}   # Q3 bis (module discours, pour tous) : ses mots, et le persona choisi
famille: "…"                            # Q11, retirée le 19/12 : ignorée
admin: "…"                              # Q12
cap:                                    # Q13 : ce qui compte pour lui en ce moment (00-boussole/cap.md, /boussole ensuite)
  projets:                              # ses projets, dans son ordre ; ses mots dans `description` ; `rythme: "…"` = quand et combien de temps, ses mots
    - {id: atelier, nom: "Mon atelier", contexte: professionnel, description: "…"}   # contexte : personnel · professionnel · artistique
  passages:                             # facultatif : ce qui passe devant (un jour, jusqu'à une date)
    - {projet: atelier, portee: jusqu_au, date: 2026-12-06, pourquoi: "…"}
priorites: [projets, retours_offres, {cle: cash, titre: "Clients bloqués"}]   # Q13 bis, facultatif : l'ordre des familles du matin (modules.yml § priorites)
"""


class Refus(ValueError):
    pass


# Les canaux connus de solo (19/11/2026) : `mail` = ses alertes, lues par `solo jobs` ; `web` = le site, ouvert par radar.
CATALOGUE_CANAUX = {
    "linkedin-alertes": ("LinkedIn, alertes mail", "mail", "jour"),
    "indeed-alertes": ("Indeed, alertes mail", "mail", "jour"),
    "collective-alertes": ("Collective, briefs et récapitulatifs mail", "mail", "jour"),
    "linkedin-site": ("LinkedIn Jobs", "web", "vendredi"),
    "indeed-site": ("Indeed", "web", "vendredi"),
    "wttj-site": ("Welcome to the Jungle", "web", "vendredi"),
    "collective-site": ("Collective, mes opportunités et recherche", "web", "vendredi"),
    "malt-site": ("Malt, messages et missions entrantes", "web", "vendredi"),
    "freework-site": ("Free-Work", "web", "vendredi"),
    "francetravail-site": ("France Travail", "web", "vendredi"),
    "googlejobs-site": ("Google for Jobs, offres rassemblées par Google", "web", "vendredi"),   # 04/12 : ses alertes mail, jamais essayées
}


def bloc_jobs(rep: dict | None) -> tuple[int, int, list[dict]]:
    """Q5 bis : les seuils de fraîcheur et les canaux choisis dans le catalogue (refus d'un canal inconnu)."""
    j = (rep or {}).get("jobs") or {}
    f = j.get("fraicheur") or {}
    a_saisir, maxi = int(f.get("a_saisir", 3)), int(f.get("max", 7))
    if not 0 < a_saisir <= maxi:
        raise Refus(f"jobs.fraicheur : « à saisir » ({a_saisir} j) doit être entre 1 et le maximum ({maxi} j)")
    canaux = []
    for c in j.get("canaux") or []:
        c = {"cle": c} if isinstance(c, str) else dict(c)
        if c.get("cle") not in CATALOGUE_CANAUX:
            raise Refus(f"jobs.canaux : canal {c.get('cle')!r} inconnu (catalogue : {', '.join(CATALOGUE_CANAUX)})")
        nom, acces, quand = CATALOGUE_CANAUX[c["cle"]]
        if c.get("quand", quand) not in ("jour", "vendredi"):
            raise Refus(f"jobs.canaux : {c['cle']} quand={c.get('quand')!r} (jour ou vendredi)")
        canaux.append({"cle": c["cle"], "nom": nom, "acces": acces, "quand": c.get("quand", quand)})
    return a_saisir, maxi, canaux


def charger_modules() -> dict:
    return yaml.safe_load((MOTEUR / "modules.yml").read_text(encoding="utf-8"))


def modules_actifs(choisis: list[str], table: dict, prerequis: bool = True) -> list[str]:
    choisis = modules.normaliser(choisis, table)              # 19/12 : un ancien nom (jobs, famille) se lit au nouveau
    inconnus = [m for m in choisis if m not in table["modules"]]
    if inconnus:
        raise Refus(f"module(s) inconnu(s) : {', '.join(inconnus)} (connus : {', '.join(table['modules'])})")
    actifs = [m for m, d in table["modules"].items() if d.get("toujours") or m in choisis or set(d.get("vient_avec") or ()) & set(choisis)]
    for m in actifs if prerequis else []:
        manque = [r for r in table["modules"][m].get("requiert") or [] if r not in actifs]
        if manque:
            raise Refus(f"module {m} : requiert {', '.join(manque)}")
    return actifs


def mcp_json(cible: Path) -> str:
    """`.mcp.json` d'une instance (Claude Code) : le connecteur Gmail lancé par `scripts/connecteur_google.py`, qui lit
    ses clés dans `.env.local` (25/11/2026). Le gabarit garde la commande du serveur lisible ; l'instance y est écrite."""
    texte = (MOTEUR / "templates/mcp.json").read_text(encoding="utf-8")
    return texte.replace("<instance>", json.dumps(str(Path(cible).expanduser().resolve()))[1:-1])


def _maj_connecteur(cible: Path, gardes: list[str]) -> list[tuple]:
    """--maj-reglages, module email sous Claude Code : `.mcp.json` passe au lanceur. L'entrée `workspace-mcp` posée par
    le moteur avant le 25/11 (uvx direct) est remplacée ; les autres serveurs de l'instance restent ; une entrée d'une
    autre forme est celle de l'utilisateur, gardée et listée. Un bloc `env` qui porte encore les clés Google dans
    `.claude/settings.local.json` est signalé : seuls les NOMS y sont regardés, jamais une valeur, et rien n'est déplacé."""
    ops: list[tuple] = []
    voulue = json.loads(mcp_json(cible))["mcpServers"]["workspace-mcp"]
    p = cible / ".mcp.json"
    if not p.is_file():
        ops.append(("fichier", ".mcp.json", mcp_json(cible)))
    else:
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise Refus(f".mcp.json illisible ({e}) : rien n'est écrit")
        serveurs = m.setdefault("mcpServers", {})
        actuelle = serveurs.get("workspace-mcp")
        if actuelle != voulue:
            if actuelle is None or connecteur_google.entree_du_moteur(actuelle):
                serveurs["workspace-mcp"] = voulue          # absente, ancienne forme du moteur, ou instance déplacée
                ops.append(("remplacer", ".mcp.json", json.dumps(m, ensure_ascii=False, indent=2) + "\n"))
            else:
                gardes.append(".mcp.json (entrée workspace-mcp d'une autre forme : la tienne, gardée ; le moteur lance "
                              "désormais le connecteur par scripts/connecteur_google.py)")
    local = cible / ".claude/settings.local.json"
    if local.is_file():
        try:
            env = (json.loads(local.read_text(encoding="utf-8")) or {}).get("env") or {}
        except ValueError:
            env = {}
        restes = [n for n in connecteur_google.CLES if n in env]
        if restes:
            gardes.append(".claude/settings.local.json (bloc env : " + ", ".join(restes) + " — déplace-les dans `.env.local` "
                          "à la racine de l'instance, `chmod 600 .env.local`, puis retire-les du bloc env et relance la session)")
    return ops


def _relatif(lien: Path, cible: Path) -> str:
    return os.path.relpath(cible, lien.parent)


def plan(rep: dict, cible: Path, jour: date | None = None) -> list[tuple]:
    """Les opérations, dans l'ordre : ('dossier', rel) · ('fichier', rel, texte) · ('lien', rel, cible absolue)."""
    jour = jour or date.today()
    table = charger_modules()
    assistant = str(rep.get("assistant") or "").strip()
    p = rep.get("protagoniste") or {}
    prenom, nom = str(p.get("prenom") or "").strip(), str(p.get("nom") or "").strip()
    cli = str(rep.get("cli") or "").strip()
    if not assistant or not prenom or not cli:
        raise Refus("assistant, protagoniste.prenom et cli sont requis (questions 1 et 2)")
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", cli) or cli == "solo":
        raise Refus(f"cli {cli!r} : minuscules, chiffres ou tirets, et pas « solo » (le moteur)")
    dossier = str(p.get("dossier") or instance.dossier_par_defaut(prenom)).rstrip("/")
    try:
        outil = codex.outil_de(rep)
    except ValueError as e:
        raise Refus(str(e))
    actifs = [m for m in modules_actifs(list(rep.get("modules") or []), table) if m != "veille" or {"pro", "perso"} <= set(rep.get("comptes") or {})]
    comptes = rep.get("comptes") or {}
    if "pipeline" in actifs and not comptes:          # le courrier, natif (19/12), demande ses comptes au branchement
        raise Refus("module pipeline : `comptes` attendus (question 8 : au moins l'adresse d'où partent les brouillons)")
    ops: list[tuple] = []
    fichier = lambda rel, t: ops.append(("fichier", rel, t))  # noqa: E731

    # instance et comptes
    fichier("config/instance.yml",
            f"# L'instance : qui est l'assistant, qui il sert, où vivent ses données. Écrit par `solo init` le {jour}\n"
            "# (questions 1 et 2 de /installer). Le moteur ne contient aucun de ces noms : il les lit ici.\n"
            f"version: 1\nassistant: {assistant}\nprotagoniste:\n  prenom: {prenom}\n" + (f"  nom: {nom}\n" if nom else "")
            + f"  dossier: {dossier}\ncli: {cli}\noutil: {outil}\n" + ("comptes: config/comptes.yml\n" if comptes else "")
            + f"modules: {', '.join(actifs)}\n")
    if comptes:
        lignes = [f"# Comptes mail de {prenom} — lus par /inbox, les verrous et le lint. Écrit par `solo init` le {jour}.",
                  "version: 1", "", "comptes:"]
        for cle, adresse in comptes.items():
            adresse = str(adresse).strip().lower()
            if (double := [str(a).strip().lower() for a in comptes.values()].count(adresse) > 1) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", adresse):
                raise Refus(f"comptes.{cle} : adresse {adresse!r} " + ("donnée pour deux boîtes : une seule boîte suffit (G1)" if double else "illisible"))
            lignes += [f"  {cle}:", f"    adresse: {adresse}",
                       f"    type: {'gmail' if adresse.endswith('@gmail.com') else 'workspace'}", "    alias: []",
                       f"    envoyer_en_tant_que: [{adresse}]",
                       *([f"    tri: config/{tri_de(cle, 'pro' if 'pro' in comptes else next(iter(comptes)))}"] if "email" in actifs else []),
                       f"    commande: /inbox {'pro' if cle == 'pro' else '--compte ' + cle}"]
        premiere = str(next(iter(comptes.values()))).strip().lower()
        signature = " · ".join(x for x in (f"{prenom} {nom}".strip(), str(rep.get("signature") or "").strip()) if x)
        lignes += ["", "expediteur:", "  regle_reponse: \"l'adresse qui a reçu le fil\"",
                   f"  a_froid: {str(comptes.get('pro') or premiere).strip().lower()}   # prospection et candidatures ouvertes",
                   "", "# Signatures (texte fixe, lint SIGNATURE ; liens en clair)", "signatures:",
                   f"  principale: {json.dumps(signature, ensure_ascii=False)}",
                   "", "# Adresses de test : un envoi vers elles ne prend ni suivi ni relance", "tests: []",
                   "", "# Robots : on ne leur écrit jamais (lint DESTINATAIRE)", "robots:",
                   "  - noreply@*", "  - no-reply@*", "  - no-reply-*@*", "  - mailer-daemon@*", "  - notifications@*"]
        fichier("config/comptes.yml", "\n".join(lignes) + "\n")

    # lois des modules (templates/config/)
    for m in actifs:
        for c in modules.configs(m, table, modules.cherche(rep)):   # jobs : pour qui cherche (19/12)
            fichier(f"config/{c}.yml", texte_loi(c, dossier, actifs, comptes, rep))

    # courrier : la classification standard dans chaque boîte (jetons <id:…> remplis par `solo libelles --ecrire`)
    if "email" in actifs and comptes:                  # 19/12 : natif ; sans boîte dite, rien à classer (le branchement)
        boites = {k: str(v).strip().lower() for k, v in comptes.items()}
        principale = "pro" if "pro" in boites else next(iter(boites))
        a_moi = "\n".join(f"  - {x}" for x in boites.values())
        mes_domaines = ", ".join(sorted({x.split("@")[1] for x in boites.values()} - {"gmail.com", "googlemail.com",
                                         "outlook.com", "outlook.fr", "hotmail.com", "hotmail.fr", "yahoo.fr", "icloud.com"}))
        fichier("config/libelles.yml", (MOTEUR / "templates/config/libelles.yml").read_text(encoding="utf-8"))
        if codex.avec_claude(outil) and connecteur_google.cles_posees(cible):   # F6 : inscrit au branchement guidé
            fichier(".mcp.json", mcp_json(cible))   # connecteur Gmail : envoi et filtres désactivés, clés par le lanceur
        gabarit = (MOTEUR / "templates/config/tri.yml").read_text(encoding="utf-8")
        for k, adr in boites.items():
            fichier(f"config/{tri_de(k, principale)}", gabarit.replace("<compte>", k).replace("<adresse>", adr)
                    .replace("<adresses>", a_moi))
        fichier("config/expediteurs.yml", (MOTEUR / "templates/config/expediteurs.yml").read_text(encoding="utf-8")
                .replace("<compte>", principale).replace("<mes_domaines>", mes_domaines))
    if "veille" in actifs:
        fichier("config/veille.yml", (MOTEUR / "templates/config/veille.yml").read_text(encoding="utf-8")
                .replace("<adresse:pro>", str(comptes["pro"]).lower()).replace("<adresse:perso>", str(comptes["perso"]).lower()))

    # dossiers des modules
    for m in actifs:
        for d in table["modules"][m].get("dossiers") or []:
            ops.append(("dossier", d.replace("<dossier>", dossier)))

    # moteur : scripts, commandes, agents, skills, verrous
    for s in LIENS_SCRIPTS:
        ops.append(("lien", f"scripts/{s}", MOTEUR / "scripts" / s))
    import lectures                                # l'alias exempté par le verrou : une seule source (contrat_solo)
    fichier(f"scripts/{cli}.py", lectures.contrat.alias(cli))
    ops.append(("lien", "socle", MOTEUR / "socle"))
    ops += reglages_socle()
    fichier(".claude/neoclast-remontee", REMONTEE)
    fichier("CONTRIBUTE.md", contribute_instance(cli))
    for m in actifs:
        d = table["modules"][m]
        for c in d.get("commandes") or []:
            ops.append(("lien", f".claude/commands/{c}.md", MOTEUR / ".claude/commands" / f"{c}.md"))
        for a in d.get("agents") or []:
            ops.append(("lien", f".claude/agents/{a}.md", MOTEUR / ".claude/agents" / f"{a}.md"))
        for k in d.get("skills") or []:
            ops.append(("lien", f".claude/skills/{k}", MOTEUR / ".claude/skills" / k))
    if codex.avec_claude(outil):
        fichier(".claude/settings.json", (MOTEUR / "templates/settings.json").read_text(encoding="utf-8"))
    if codex.avec_codex(outil):                        # 18/11/2026 : l'instance sous Codex, par l'adaptateur commun
        cmds = list(COMMANDES_SOCLE) + [c for m in actifs for c in table["modules"][m].get("commandes") or []]
        ops += codex.ops_instance(MOTEUR, list(dict.fromkeys(cmds)),
                                  [a for m in actifs for a in table["modules"][m].get("agents") or []],
                                  [k for m in actifs for k in table["modules"][m].get("skills") or []],
                                  "email" in actifs, cible)

    # CLAUDE.md / AGENTS.md, priorités, réponses
    raison = str(rep.get("raison") or "").strip() or "(à dire)"
    docs = gabarit_md.docs(outil)                                # rendus par gabarit, inscrits au registre (L1 : la mise à jour les suit)
    for d in docs:
        fichier(d, gabarit_md.rendre(MOTEUR, d, dict(assistant=assistant, prenom=prenom, date=jour.isoformat(), raison=raison,
                modules=", ".join(actifs), cli=cli, dossier=dossier, courrier=branchement_courrier(
                    cli, prenom, "claude" if d == "CLAUDE.md" else "codex") if "email" in actifs and comptes else "")))
    gabarit_md.registres_neufs(fichier, {o[1]: [t for _, t, _ in gabarit_md.blocs(o[2])] for o in ops if o[1] in docs})
    ordre = []
    for rang, x in enumerate(rep.get("priorites") or ["projets"], 1):
        cle = x.get("cle") if isinstance(x, dict) else x
        cat = table["priorites"].get(cle)
        if cat is None:
            raise Refus(f"priorité {cle!r} inconnue (connues : {', '.join(table['priorites'])})")
        if cat["module"] not in actifs:
            raise Refus(f"priorité {cle} : module {cat['module']} inactif")
        titre = (x.get("titre") if isinstance(x, dict) else None) or cat["titre"]
        ordre.append({"rang": rang, "cle": cle, "titre": titre, "sources": list(cat["sources"])})
    fm = {"type": "boussole", "resume": "L'ordre de passage du matin, lu par /routine-matin pour ranger les candidates",
          "cree": jour.isoformat(), "maj": jour.isoformat(), "source": "réponse à la question 13 de /installer"}
    corps = "\n".join(f"{o['rang']}. **{o['titre']}**" for o in ordre)
    fichier("00-boussole/priorites.md", "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False)
            + "ordre:\n" + "".join(f"  - {{rang: {o['rang']}, cle: {o['cle']}, titre: {json.dumps(o['titre'], ensure_ascii=False)}, "
                                   f"sources: [{', '.join(o['sources'])}]}}\n" for o in ordre)
            + f"---\n# L'ordre de passage du matin\n\nSes mots : *« {raison} »*.\n\n{corps}\n")
    fichier("00-boussole/reponses-installation.yml",
            f"# Les réponses de {prenom} au questionnaire de /installer ({jour}), mot pour mot.\n"
            + yaml.safe_dump(rep, allow_unicode=True, sort_keys=False))

    # le cap (28/11/2026) : ce qu'il a dit compter, tel qu'il l'a dit — la même forme que l'écriture de /boussole
    projets_suivi = []
    brut = rep.get("cap") or {}
    if brut.get("projets"):
        import boussole
        cap = {"projets": [], "cap": [], "historique": []}
        for p in brut["projets"]:
            if p.get("contexte") not in boussole.CONTEXTES:
                raise Refus(f"cap : projet {p.get('id')!r}, contexte attendu ({' · '.join(boussole.CONTEXTES)})")
            cap["projets"].append({k: p[k] for k in ("id", "nom", "description", "rythme", "famille", "sous") if p.get(k) is not None}
                                  | {"dit_le": jour.isoformat()})
            projets_suivi.append({"id": str(p.get("id")), "name": str(p.get("nom") or p.get("id")), "context": p["contexte"]})
            cap["historique"].append({"date": jour.isoformat(), "par": "installer", "quoi": f"nouveau projet : {p.get('nom') or p.get('id')}"})
        try:
            for e in brut.get("passages") or []:          # la même traduction que /boussole (28/11, S7)
                quoi = boussole.poser_passage(cap, e, datetime.combine(jour, datetime.min.time()), table)
                cap["historique"].append({"date": jour.isoformat(), "par": "installer", "quoi": quoi})
            boussole.valider(cap, table)
        except boussole.Refus as e:
            raise Refus(f"cap : {e}")
        [fichier(str(r), t) for r, t in (boussole.hist.ecritures(cible, [], cap.pop("historique")) | {"00-boussole/cap.md": boussole.rendre_cap(cap)}).items()]

    # le dossier du protagoniste
    fichier(f"{dossier}/manifeste/manifeste.md", f"# Manifeste de {prenom}\n\n> À écrire avec {prenom} (`/interview`).\n")
    fichier(f"{dossier}/manifeste/snippets.md", "# Snippets\n\n> Versions longue et courte, nées du manifeste.\n")
    fichier(f"{dossier}/plume/ton-de-voix.md", f"# Le ton de voix de {prenom}\n\n> Comment {prenom} parle ; test de cohérence.\n")
    fichier(f"{dossier}/plume/regles-propres.md", f"# Les règles propres de {prenom} pour écrire\n\n> Lues par Plume avant chaque message (et par Greffier avant de nommer une règle) ; elles priment sur ses règles générales, jamais sur ses interdits durs (aucun envoi,\n> aucun IBAN ni lien de paiement). Ce qui n'appartient qu'à {prenom} : son métier et les mots pour le dire, son récit,\n> ses prix, ses plateformes, ce que {prenom} met toujours dans une proposition.\n> Une règle ne s'écrit ici qu'avec son accord.\n")
    fichier(f"{dossier}/plume/expression-orale.md", f"# L'expression orale de {prenom}\n\n> Comment {prenom} parle à voix haute (entretien, vidéo, réunion) : ses tournures, son rythme, ce qu'il ne dit jamais.\n> Nourrie par ses réponses dictées qu'il a gardées (`/formation`) ; une règle ne s'y écrit qu'avec son accord.\n")
    fichier(f"{dossier}/faits.md", f"# Les faits validés de {prenom}\n\n| Chiffre | Source | Validé le |\n|---|---|---|\n\n## À confirmer\n")
    fichier(f"{dossier}/matiere/inbox.md", f"# Matière déposée par {prenom}\n")
    if str((am := rep.get("amorce") or {}).get("reponse") or "").strip():   # /promoter (21/11) : l'amorce, mot pour mot, citable
        brut = am["public"] if isinstance(am.get("public"), list) else str(am.get("public") or "ami").split(",")
        pubs = [str(x).strip() for x in brut if str(x).strip()] or ["ami"]
        if (pub := next((x for x in pubs if not (MOTEUR / "templates/discours/publics" / f"{x}.md").is_file()), None)):   # F7 : plusieurs publics
            raise Refus(f"amorce.public {pub!r} inconnu (personas : templates/discours/publics/)")
        fichier("60-strategie/discours/reponses.md",
                "# Réponses pour les pitchs — mot pour mot, datées (écrit par `solo promoter --issues`)\n\n"
                f"## {jour} — moi — amorce\n> question : En deux phrases, qu'est-ce que tu fais, et à qui aimerais-tu le "
                f"raconter en premier ?\npublic : {pubs[0]}\n" + (f"aussi : {', '.join(pubs[1:])}\n" if pubs[1:] else "") + f"\n{str(am['reponse']).strip()}\n")

    # suivi vide (ses vues sont calculées à l'application)
    fichier(tracking.STATE.as_posix(), tracking.json_text({
        "schema_version": 1, "revision": 1, "timezone": "Europe/Paris", "operator_id": cli,
        "execution_policy": "preparation_seule_utilisateur_envoie", "projects": projets_suivi, "actions": [], "liaisons": [],
        "decisions": [], "archives": [], "snapshots": []}))
    from formation_fiche import HORS_GIT
    from enregistrer import GITIGNORE as PIECES, PRIVE_HORS_GIT   # 28/11 pièces · 01/12 privé : jamais dans git
    fichier(".gitignore", ".DS_Store\n__pycache__/\n.env*\n.uv-cache/\n" + HORS_GIT + PIECES + PRIVE_HORS_GIT)
    return ops


def reglages_socle() -> list[tuple]:
    """Le socle commun méthode ↔ solo (13/11/2026 ; 1.1.0 le 14/11 : la commande /problem) : la copie de la méthode publiée (`socle_commun/`, liée au moteur,
    où le bloc Stop de `.claude/settings.json` appelle `cta-gate.sh` et `contexte-gate.sh`) et le profil `socle` (la
    garde n'applique que le contrat SHERPA-FORMAT.md). Aucun `.claude/neoclast-jetons` : les jetons 🔧 sont ceux de la
    méthode (décision du 13/11, à revoir au premier geste de solo qui n'entre dans aucun)."""
    return [("lien", "socle_commun", MOTEUR / "socle_commun"),
            ("fichier", ".claude/neoclast-profil", "socle\n")] + [
        ("lien", f".claude/commands/{c}.md", MOTEUR / ".claude/commands" / f"{c}.md") for c in COMMANDES_SOCLE]


# Les commandes du socle commun posées dans chaque instance : /problem (socle 1.1.0, 14/11/2026), /contribute (T7,
# 25/11/2026 : garder un savoir pour soi, ou le proposer — jamais envoyé sans l'accord sur le texte exact).
COMMANDES_SOCLE = ("problem", "contribute")


def contribute_instance(cli: str) -> str:
    """Le `CONTRIBUTE.md` de l'instance (lu par /contribute) : le savoir local va au registre perso, rien ne part seul."""
    return (MOTEUR / "templates/CONTRIBUTE.md").read_text(encoding="utf-8").replace("{cli}", cli)


# /problem (socle 1.1.0, 14/11/2026) dépose son rapport selon `.claude/neoclast-remontee` : une instance NEUVE remonte
# en issue sur le dépôt du moteur. Posé à la création seulement, jamais par --maj-reglages : une instance existante
# garde sa route (celle du mainteneur dépose dans la boîte de la méthode, décision du 14/11). La ligne `contact:`
# (choisie le 15/11 : l'adresse publique du projet) sert quand l'issue échoue : dépôt privé,
# `gh` absent → route D, le texte à copier porte alors un lien mailto prérempli.
REMONTEE = "github: Neoclast/neoclast-solo\ncontact: contact@neoclast.com\n"


def texte_loi(c: str, dossier: str, actifs: list[str], comptes: dict, rep: dict | None = None) -> str:
    """La loi d'un module (templates/config/<c>.yml), adaptée à l'instance : dossier, boîtes, libellé des médias,
    fraîcheur et canaux de la recherche (Q5 bis)."""
    texte = (MOTEUR / "templates/config" / f"{c}.yml").read_text(encoding="utf-8").replace("<dossier>", dossier)
    if c == "jobs":
        a_saisir, maxi, canaux = bloc_jobs(rep)
        texte = (texte.replace("  a_saisir_jours: 3\n", f"  a_saisir_jours: {a_saisir}\n")
                 .replace("  max_jours: 7\n", f"  max_jours: {maxi}\n")
                 .replace("canaux: []\n", "canaux:\n" + "".join(
                     f"  - {{cle: {x['cle']}, nom: \"{x['nom']}\", acces: {x['acces']}, quand: {x['quand']}}}\n" for x in canaux)
                          if canaux else "canaux: []\n"))
    if c == "jobs" and "email" in actifs:       # les alertes : le libellé 0 - Alertes de chaque boîte
        texte = texte.replace("sources: {}", "sources:\n" + "".join(
            f"  {k}:\n    adresse: {str(v).lower()}\n    libelle: \"<id:cand_alertes:{k}>\"\n" for k, v in comptes.items()))
    if c == "medias" and "email" in actifs:
        texte = texte.replace("etiquette_gmail: null", 'etiquette_gmail: "06 🤝 Réseau/📣 Médias"')
    return texte


# ─────────────────────── ajouter un module à une instance existante ───────────────────────

def plan_ajout(cible: Path, ajouts: list[str], prerequis: bool = True) -> tuple[list[tuple], list[str], list[str]]:
    """(opérations, modules réellement ajoutés, chemins gardés) pour `solo init <instance> --ajouter m1,m2`.

    Idempotent : un module déjà actif n'ajoute rien ; un fichier ou un lien déjà là n'est jamais remplacé (l'instance
    prime, il est seulement listé). Refuse sans rien écrire : instance absente, module inconnu, prérequis manquant,
    module qui exige des comptes que l'instance n'a pas."""
    cible = cible.expanduser().resolve()
    conf = cible / "config/instance.yml"
    if not conf.is_file():
        raise Refus(f"{cible} n'est pas une instance (config/instance.yml absent) : créer d'abord avec /installer")
    if cible == MOTEUR or cible.is_relative_to(MOTEUR):
        raise Refus(f"{cible} est dans le moteur : une instance vit à part")
    inst = yaml.safe_load(conf.read_text(encoding="utf-8")) or {}
    table = charger_modules()                                # 10/12 : un module sorti du moteur (demandes, infra) quitte la ligne
    brut = [m.strip() for m in str(inst.get("modules") or "").split(",") if m.strip()]
    deja = [m for m in modules.normaliser(brut, table) if m in table["modules"]]   # jobs → pipeline (19/12)
    nouveaux = [m for m in dict.fromkeys(ajouts) if m not in deja]
    actifs = modules_actifs(deja + nouveaux, table, prerequis)
    ajoutes = [m for m in actifs if m not in deja or m == "pipeline" and "jobs" in ajouts and not (cible / "config/jobs.yml").exists()]
    comptes = {}
    cpt = cible / "config/comptes.yml"
    if cpt.is_file():
        comptes = {k: v.get("adresse") for k, v in ((yaml.safe_load(cpt.read_text(encoding="utf-8")) or {})
                                                     .get("comptes") or {}).items()}
    for m in ("pipeline", "veille"):                 # email : natif (19/12), ses comptes viennent au branchement
        if m in ajoutes and not comptes:
            raise Refus(f"module {m} : l'instance n'a pas de config/comptes.yml (question 8 de /installer)")
    if not ajoutes and deja == brut:
        return [], [], []
    dossier = str((inst.get("protagoniste") or {}).get("dossier") or
                  instance.dossier_par_defaut(str((inst.get("protagoniste") or {}).get("prenom") or "")))
    ops: list[tuple] = []
    gardes: list[str] = []

    def poser(op: tuple) -> None:
        if os.path.lexists(cible / op[1]):
            if op[0] != "dossier" and not gabarit_md.meme(cible / op[1], op):   # C-080 C : le lien déjà juste se tait
                gardes.append(op[1])
            return
        ops.append(op)

    for m in ajoutes:
        d = table["modules"][m]
        for c in modules.configs(m, table, modules.cherche_instance(cible, ajouts)):
            poser(("fichier", f"config/{c}.yml", texte_loi(c, dossier, actifs, comptes)))
        for x in d.get("dossiers") or []:
            poser(("dossier", x.replace("<dossier>", dossier)))
        for c in d.get("commandes") or []:
            poser(("lien", f".claude/commands/{c}.md", MOTEUR / ".claude/commands" / f"{c}.md"))
        for a in d.get("agents") or []:
            poser(("lien", f".claude/agents/{a}.md", MOTEUR / ".claude/agents" / f"{a}.md"))
        for k in d.get("skills") or []:
            poser(("lien", f".claude/skills/{k}", MOTEUR / ".claude/skills" / k))
        if codex.avec_codex(codex.outil_de(inst)):     # l'instance sous Codex : les pointeurs du module ajouté
            for c in d.get("commandes") or []:
                poser(codex.skill(MOTEUR, c))
            for k in d.get("skills") or []:
                if k not in (d.get("commandes") or []):      # même règle que codex.ops_instance : la commande garde le nom
                    poser(("lien", f".agents/skills/{k}", MOTEUR / ".claude/skills" / k))
            for a in d.get("agents") or []:
                op = codex.agent(MOTEUR, a)
                if op:
                    poser(op)
    for doc in gabarit_md.DOCS:                                  # la ligne « Modules actifs » suit (20/11/2026)
        f = cible / doc
        if f.is_file() and not f.is_symlink() and (apres := gabarit_md.modules_actifs(avant := f.read_text(encoding="utf-8"), actifs)) != avant:
            ops.append(("remplacer", doc, apres))
    texte = conf.read_text(encoding="utf-8")
    ligne = f"modules: {', '.join(actifs)}"
    texte = re.sub(r"(?m)^modules:.*$", ligne, texte) if re.search(r"(?m)^modules:", texte) else texte.rstrip("\n") + f"\n{ligne}\n"
    ops.append(("remplacer", "config/instance.yml", texte))
    return ops, ajoutes, gardes


def appliquer_ajout(ops: list[tuple], cible: Path) -> None:
    """Écrit les ajouts ; `config/instance.yml` en dernier, pour qu'un échec ne déclare jamais un module à moitié posé."""
    cible = cible.expanduser().resolve()
    for op in sorted(ops, key=lambda o: o[0] == "remplacer"):
        chemin = cible / op[1]
        if op[0] in ("dossier", "retirer"):          # retirer : le lien mort ou le pointeur Codex d'une commande partie
            chemin.mkdir(parents=True, exist_ok=True) if op[0] == "dossier" else chemin.unlink()
            if op[0] == "retirer" and chemin.name == "SKILL.md" and not any(chemin.parent.iterdir()):
                chemin.parent.rmdir()                # le dossier du pointeur, vide, part avec lui (10/12)
            continue
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if op[0] == "lien":
            chemin.symlink_to(_relatif(chemin, Path(op[2])))
        else:
            chemin.write_text(op[2], encoding="utf-8")


# ─────────────────────── mettre les réglages du socle sur une instance existante ───────────────────────

def plan_maj_reglages(cible: Path) -> tuple[list[tuple], list[str]]:
    """(opérations, chemins gardés) pour `solo init <instance> --maj-reglages` : le lien `socle_commun`, le profil
    `socle`, le bloc Stop du socle dans `.claude/settings.json` (fusionné : les entrées de l'instance restent).
    Idempotent ; ce que l'instance a déjà est gardé et listé. Refus sans rien écrire : pas une instance, instance dans
    le moteur, `.claude/settings.json` illisible."""
    cible = cible.expanduser().resolve()
    if not (cible / "config/instance.yml").is_file():
        raise Refus(f"{cible} n'est pas une instance (config/instance.yml absent)")
    if cible == MOTEUR or cible.is_relative_to(MOTEUR):
        raise Refus(f"{cible} est dans le moteur : une instance vit à part")
    ops, gardes = [], []                             # (opérations, chemins gardés)
    for op in reglages_socle():
        if os.path.lexists(cible / op[1]):
            if op[0] == "fichier" and (cible / op[1]).read_text(encoding="utf-8") == op[2]:
                continue
            if op[0] == "lien" and (cible / op[1]).resolve() == Path(op[2]).resolve():
                continue
            gardes.append(op[1])
        else:
            ops.append(op)
    # Les skills des modules actifs (20/11/2026 : `modules`, la porte d'une capacité absente) : un lien manquant se pose,
    # un fichier ou un lien de l'instance reste. C'est par là qu'une instance existante reçoit une skill neuve du moteur.
    inst0 = yaml.safe_load((cible / "config/instance.yml").read_text(encoding="utf-8")) or {}
    table = charger_modules()
    deja_m = [m for m in modules.normaliser((x.strip() for x in str(inst0.get("modules") or "").split(",")), table) if m in table["modules"]]
    # 25/11/2026 (alignement) : aussi les commandes et les agents — tout ce que le moteur pose dans l'instance revient
    # par la mise à jour ; c'est le geste de réalignement que `doctor` propose après avoir écarté une dérive.
    for m in [m for m in table["modules"] if (m == "core" or m in deja_m) and codex.avec_claude(codex.outil_de(inst0))]:
        d = table["modules"][m]
        voulus = ([("lien", f".claude/skills/{k}", MOTEUR / ".claude/skills" / k) for k in d.get("skills") or []]
                  + [("lien", f".claude/commands/{c}.md", MOTEUR / ".claude/commands" / f"{c}.md") for c in d.get("commandes") or []]
                  + [("lien", f".claude/agents/{a}.md", MOTEUR / ".claude/agents" / f"{a}.md") for a in d.get("agents") or []])
        for op in voulus:
            if not os.path.lexists(cible / op[1]) and op not in ops:
                ops.append(op)
    for p in [*(cible / ".claude/commands").glob("*.md"), *(cible / ".agents/skills").glob("*")]:   # 02/12 : matin → routine-matin
        if p.is_symlink() and not p.exists() and p.resolve().is_relative_to(MOTEUR):        # lien mort vers le moteur : il part
            ops.append(("retirer", str(p.relative_to(cible)), None))
    # T7 (25/11/2026) : le CONTRIBUTE.md de l'instance, posé s'il manque ; celui que l'instance a déjà reste.
    if not os.path.lexists(cible / "CONTRIBUTE.md") and inst0.get("cli"):
        ops.append(("fichier", "CONTRIBUTE.md", contribute_instance(str(inst0["cli"]))))
    # Les scripts du moteur (25/11/2026 : `connecteur_google.py`) : un lien manquant se pose, ce que l'instance a reste.
    for s in LIENS_SCRIPTS:
        if not os.path.lexists(cible / "scripts" / s):
            ops.append(("lien", f"scripts/{s}", MOTEUR / "scripts" / s))
    if "email" in deja_m and codex.avec_claude(codex.outil_de(inst0)) and connecteur_google.cles_posees(cible):
        ops += _maj_connecteur(cible, gardes)
    socle = json.loads((MOTEUR / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").read_text(encoding="utf-8"))
    reglages = cible / ".claude/settings.json"
    if reglages.is_file():
        try:
            s = json.loads(reglages.read_text(encoding="utf-8"))
        except ValueError as e:
            raise Refus(f".claude/settings.json illisible ({e}) : rien n'est écrit")
    else:
        s = json.loads((MOTEUR / "templates/settings.json").read_text(encoding="utf-8"))
    stop = s.setdefault("hooks", {}).setdefault("Stop", [])
    deja = {h.get("command") for e in stop for h in e.get("hooks", [])}
    neufs = [e for e in socle["hooks"]["Stop"] if not all(h["command"] in deja for h in e["hooks"])]
    deja_socle = {h["command"] for e in socle["hooks"]["Stop"] for h in e["hooks"]}
    # Le témoin du moteur (15/11/2026) : une instance lit le moteur par des liens ; sur une machine où il n'est pas en
    # place, ils pendent et plus rien ne garde. Ce contrôle de démarrage vit dans les réglages de l'instance (jamais
    # derrière un lien) et le dit. Fusionné comme le bloc Stop : ce que l'instance a déjà reste.
    gabarit = json.loads((MOTEUR / "templates/settings.json").read_text(encoding="utf-8"))
    # Les gardes de fin propres au moteur (19/11/2026, `ras_attente.py`) : ajoutées APRÈS celles du socle.
    neufs += [e for e in gabarit["hooks"].get("Stop", [])
              if not all(h["command"] in deja | deja_socle for h in e["hooks"])]
    debut = s["hooks"].setdefault("SessionStart", [])
    deja_debut = {h.get("command") for e in debut for h in e.get("hooks", [])}
    neufs_debut = [e for e in gabarit["hooks"].get("SessionStart", []) if not all(h["command"] in deja_debut for h in e["hooks"])]
    if not debut and not neufs_debut:
        del s["hooks"]["SessionStart"]
    # Les verrous avant outil du gabarit (25/11/2026, `verrou_fichiers.py`) : fusionnés comme le reste, ce que
    # l'instance a déjà reste. Celui du courrier ne se pose que là où le gabarit de l'instance l'avait déjà mis.
    avant = s["hooks"].setdefault("PreToolUse", [])
    deja_avant = {h.get("command") for e in avant for h in e.get("hooks", [])}
    neufs_avant = [e for e in gabarit["hooks"].get("PreToolUse", [])
                   if "verrou_fichiers.py" in e["hooks"][0]["command"] and e["hooks"][0]["command"] not in deja_avant]
    if not avant and not neufs_avant:
        del s["hooks"]["PreToolUse"]
    # Le bac à sable écrit là où le rangement déplace, et le dossier des projets (B, 06/12) : ce qui manque s'ajoute, rien n'est ôté.
    ecrit = s.setdefault("sandbox", {}).setdefault("filesystem", {}).setdefault("allowWrite", [])
    neufs_ecrit = [z for z in (zones_ecriture(cible) if "rangement" in table["modules"] else [instance.DOSSIER_PROJETS]) if z not in ecrit]
    inst = yaml.safe_load((cible / "config/instance.yml").read_text(encoding="utf-8")) or {}
    outil = codex.outil_de(inst)
    if codex.avec_claude(outil) and (neufs or neufs_debut or neufs_avant or neufs_ecrit or not reglages.is_file()):
        stop.extend(neufs)
        debut.extend(neufs_debut)
        avant.extend(neufs_avant)
        ecrit.extend(neufs_ecrit)
        ops.append(("remplacer", ".claude/settings.json", json.dumps(s, ensure_ascii=False, indent=2) + "\n"))
    if codex.avec_codex(outil):
        ops += _maj_codex(cible, inst, gardes)
    # 25/11/2026 (rangement) : un module « pour tous » né après l'instance arrive par la mise à jour, sans geste —
    # ses commandes, sa config, ses dossiers, et la ligne des modules (même plan que `--ajouter`, sans rien nommer).
    # Les prérequis de modules DÉJÀ actifs ne sont pas rejugés ici : une instance qui vit avec un écart ancien (mesuré le
    # 25/11 : un module actif sans son prérequis) reçoit quand même sa mise à jour ; `--ajouter` reste strict.
    ops_m, ajoutes, gardes_m = plan_ajout(cible, [], prerequis=False)
    if ops_m:                                        # un module ajouté, ou un module sorti du moteur ôté de la ligne
        vus = {(o[0], o[1]) for o in ops}
        ops += [o for o in ops_m if (o[0], o[1]) not in vus]
        gardes += [g for g in gardes_m if g not in gardes]
    gabarit_md.ops_regles(cible, MOTEUR, gabarit_md.valeurs(inst), gabarit_md.docs(outil), ops, gardes)   # L1 : blocs manquants
    return ops, gardes


def _maj_codex(cible: Path, inst: dict, gardes: list[str]) -> list[tuple]:
    """--maj-reglages d'une instance sous Codex : les pointeurs manquants des modules actifs, les déclarations de hooks
    manquantes AJOUTÉES EN FIN (jamais réordonnées : l'approbation de Codex est positionnelle), la config si elle est
    absente ou à nous. Un fichier qui n'est pas à nous est gardé et listé."""
    table = charger_modules()
    actifs = [m for m in modules.normaliser((x.strip() for x in str(inst.get("modules") or "").split(",")), table) if m in table["modules"]]
    voulus = codex.ops_instance(MOTEUR, list(dict.fromkeys(list(COMMANDES_SOCLE) + [c for m in actifs for c in table["modules"][m].get("commandes") or []])),
                                [a for m in actifs for a in table["modules"][m].get("agents") or []],
                                [k for m in actifs for k in table["modules"][m].get("skills") or []], "email" in actifs, cible)
    import perso                                     # le perso a son miroir Codex ; détaché du moteur (`perso detacher`),
    miroir = codex.ops_perso(MOTEUR, cible, perso.lire(cible))   # il prend la place du pointeur du même nom (sinon va-et-vient)
    voulus = [op for op in voulus if op[1] not in {m[1] for m in miroir}] + miroir
    ops: list[tuple] = [("retirer", r, None) for r in codex.orphelins(MOTEUR, cible, COMMANDES_SOCLE, perso.lire(cible))]
    for op in voulus:
        chemin = cible / op[1]
        if op[1] == ".codex/hooks.json" and chemin.is_file():
            try:
                actuel = json.loads(chemin.read_text(encoding="utf-8"))
            except ValueError as e:
                raise Refus(f".codex/hooks.json illisible ({e}) : rien n'est écrit")
            deja = {(ev, h.get("command")) for ev, gs in (actuel.get("hooks") or {}).items() for g in gs for h in g.get("hooks", [])}
            for ev, gs in json.loads(op[2])["hooks"].items():
                for g in gs:
                    if not all((ev, h["command"]) in deja for h in g["hooks"]):
                        actuel.setdefault("hooks", {}).setdefault(ev, []).append(g)
            texte = json.dumps(actuel, ensure_ascii=False, indent=2) + "\n"
            if texte != chemin.read_text(encoding="utf-8") and json.loads(texte) != json.loads(chemin.read_text(encoding="utf-8")):
                ops.append(("remplacer", op[1], texte))
            continue
        if os.path.lexists(chemin):
            if op[0] == "fichier" and chemin.is_file() and codex.MARQUE in chemin.read_text(encoding="utf-8"):
                if chemin.read_text(encoding="utf-8") != op[2]:
                    ops.append(("remplacer", op[1], op[2]))
            elif not (op[0] == "lien" and chemin.resolve() == Path(op[2]).resolve()):
                gardes.append(op[1])
            continue
        ops.append(op)
    if not (cible / "AGENTS.md").exists():
        gardes.append("AGENTS.md (absent : il s'écrit à la création ; le reprendre de templates/AGENTS.md)")
    return ops


def tri_de(boite: str, principale: str) -> str:
    """Le fichier de tri d'une boîte : `tri.yml` pour la principale, `tri-<boîte>.yml` pour les autres."""
    return "tri.yml" if boite == principale else f"tri-{boite}.yml"


def verifier_cible(cible: Path) -> None:
    cible = cible.expanduser().resolve()
    if cible == MOTEUR or cible.is_relative_to(MOTEUR):
        raise Refus(f"{cible} est dans le moteur : une instance vit à part")
    if cible.exists() and (not cible.is_dir() or any(cible.iterdir())):
        raise Refus(f"{cible} existe et n'est pas vide : rien n'est écrit")


def appliquer(ops: list[tuple], cible: Path) -> None:
    """Tout se construit dans un dossier voisin, renommé en `cible` seulement si tout a réussi : jamais d'instance à moitié."""
    import shutil
    import tempfile
    verifier_cible(cible)
    cible = cible.expanduser().resolve()
    cible.parent.mkdir(parents=True, exist_ok=True)
    chantier = Path(tempfile.mkdtemp(prefix=f".{cible.name}-init-", dir=cible.parent))
    avant = os.environ.get("SOLO_DONNEES")
    try:
        for op in ops:
            chemin = chantier / op[1]
            if op[0] == "dossier":
                chemin.mkdir(parents=True, exist_ok=True)
                continue
            chemin.parent.mkdir(parents=True, exist_ok=True)
            if op[0] == "fichier":
                chemin.write_text(op[2], encoding="utf-8")
            else:                                     # lien relatif calculé depuis l'emplacement final
                chemin.symlink_to(_relatif(cible / op[1], Path(op[2])))
        os.environ["SOLO_DONNEES"] = str(chantier)    # les vues lisent les noms de la nouvelle instance
        tracking.render(chantier, tracking.read_json(chantier / tracking.STATE))
        if cible.exists():
            cible.rmdir()                             # vide (vérifié) : remplacé par le chantier
        chantier.rename(cible)
    except BaseException:
        shutil.rmtree(chantier, ignore_errors=True)
        raise
    finally:
        if avant is None:
            os.environ.pop("SOLO_DONNEES", None)
        else:
            os.environ["SOLO_DONNEES"] = avant


def rapport_perso(cible: Path, marquer: bool | None = None) -> str:
    """Le scan de la mise à jour (T6, 25/11/2026) : le perso de l'instance comparé aux commandes, skills et déclencheurs
    du moteur ; avec `marquer` (la mise à jour), ses entrées sans canevas, dites une fois (C-039). Muet s'il n'y a rien."""
    import perso  # PyYAML est déjà là (init en dépend)
    cible = cible.expanduser().resolve()
    inst = yaml.safe_load((cible / "config/instance.yml").read_text(encoding="utf-8")) or {}
    actifs = modules.normaliser(m.strip() for m in str(inst.get("modules") or "").split(",") if m.strip())
    cli = f"python3 scripts/{inst['cli']}.py" if inst.get("cli") else "solo"
    try:
        return perso.rapport(cible, actifs, cli) + ("" if marquer is None else perso.rattrapage(cible, None, marquer, cli))
    except perso.Refus as e:
        return f"⚠️ perso : {e} — le scan du perso n'a pas joué\n"


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="solo init", description=__doc__.splitlines()[0])
    a.add_argument("cible", type=Path, nargs="?")
    a.add_argument("--reponses", help="le fichier de réponses, ou « - » pour les lire sur l'entrée standard (le défaut de /installer)")
    a.add_argument("--plan", action="store_true", help="lister sans rien écrire")
    a.add_argument("--aide-reponses", action="store_true")
    a.add_argument("--ajouter", help="modules à ajouter à une instance existante (m1,m2), sans réinstaller")
    a.add_argument("--maj-reglages", action="store_true",
                   help="poser les réglages du socle commun (lien socle_commun, profil socle, garde Sherpa) sur une instance existante")
    x = a.parse_args(argv)
    if x.aide_reponses:
        print(AIDE_REPONSES)
        return 0
    if x.maj_reglages:
        if not x.cible:
            a.error("cible attendue : le dossier de l'instance")
        try:
            ops, gardes = plan_maj_reglages(x.cible)
        except Refus as e:
            print(f"❌ rien n'est écrit : {e}", file=sys.stderr)
            return 1
        for op in ops:
            print(f"{op[0]:9} {op[1]}" + (f" → {op[2]}" if op[0] == "lien" else ""))
        for g in gardes:
            print(gabarit_md.ligne_plan(g))
        if (code := droits.garde(ops, x.cible, "--maj-reglages", x.plan)): return code    # droits vérifiés avant d'écrire (01/12)
        print(instance.dossier_projets(x.cible, x.plan) + maj_custom.touche(x.cible, ops), end="")   # avant d'écrire (v0.1.8)
        if x.plan:
            print(f"— plan : {len(ops)} opération(s), rien n'est écrit")
        elif not ops:
            print("✅ réglages du socle déjà posés : rien à faire")
        else:
            appliquer_ajout(ops, x.cible)
            print(f"✅ réglages du socle posés ({len(ops)} opération(s)) ; ensuite : `doctor`, puis une nouvelle session "
                  "(la garde Stop est lue au démarrage)")
        print(rapport_perso(x.cible, not x.plan), end="")
        return 0
    if x.ajouter:
        if not x.cible:
            a.error("cible attendue : le dossier de l'instance")
        try:
            ops, ajoutes, gardes = plan_ajout(x.cible, [m.strip() for m in x.ajouter.split(",") if m.strip()])
        except (Refus, yaml.YAMLError) as e:
            print(f"⛔ rien n'est écrit : {e}", file=sys.stderr)
            return 1
        if not ajoutes:
            print("✅ rien à ajouter : module(s) déjà actif(s)")
            return 0
        for op in ops:
            print(f"{op[0]:9} {op[1]}" + (f" → {op[2]}" if op[0] == "lien" else ""))
        for g in gardes:
            print(f"gardé     {g} (déjà là : gardé ; `doctor` dit s'il est perso ou dérive)")
        if (code := droits.garde(ops, x.cible, f"--ajouter {x.ajouter}", x.plan)): return code
        if x.plan:
            print(f"— plan : {', '.join(ajoutes)} ; {len(ops)} opération(s), rien n'est écrit")
            return 0
        appliquer_ajout(ops, x.cible)
        print(f"✅ ajouté(s) : {', '.join(ajoutes)} ; ensuite : `check`, puis la commande du module "
              "(nouvelle session pour que les commandes et agents soient lus)")
        return 0
    if not x.cible or not x.reponses:
        a.error("cible et --reponses attendus (voir --aide-reponses)")
    try:
        rep = yaml.safe_load(droits.lire_reponses(x.reponses, MOTEUR, Refus)) or {}
        verifier_cible(x.cible)
        ops = plan(rep, x.cible)
        if x.plan:
            for op in ops:
                print(f"{op[0]:8} {op[1]}" + (f" → {op[2]}" if op[0] == "lien" else ""))
            print(instance.dossier_projets(x.cible, True) + f"— plan : {len(ops)} opération(s), rien n'est écrit")
            return 0
        appliquer(ops, x.cible)
        print(instance.dossier_projets(x.cible), end="")  # décision B du 06/12/2026 : le dossier des projets, hors bac à sable
    except (Refus, tracking.Invalid) as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 1
    outil = codex.outil_de(rep)
    if "veille" in (rep.get("modules") or []) and not (x.cible / "config/veille.yml").is_file():   # F1 (02/12) : jamais un refus
        print("📰 veille mise de côté : elle lit pour l'instant deux boîtes (pro et perso) ; avec une seconde, `--ajouter veille`")
    if (x.cible / "config/libelles.yml").is_file():
        print(f"📮 courrier : rien à brancher aujourd'hui. Quand tu voudras que ton assistant lise ta boîte, dis-lui "   # F3
              f"« {connecteur_google.PHRASE} » : il te guide pas à pas (détail : {'AGENTS.md' if outil == 'codex' else 'CLAUDE.md'} § Courrier)")
    if codex.avec_codex(outil):
        print("🔐 sous Codex, deux gestes au TERMINAL : lancer `codex` dans le dossier et répondre OUI à la confiance, "
              "puis `/hooks` et approuver les hooks de l'assistant (sans eux, la garde de fin de réponse ne joue pas)\n"
              f"⚡ sous Codex, une fois dans le dossier, HORS de Codex : python3 scripts/{rep['cli']}.py prechauffer "
              "(remplit le cache de uv de l'instance : sans lui, chaque commande demande une validation)")
    print(f"{enregistrer.premiere_sauvegarde(x.cible)}✅ instance créée : {x.cible} ({len(ops)} opération(s)) ; ensuite : cd {x.cible} && "
          f"python3 scripts/{rep['cli']}.py check, puis {'$routine-matin' if outil == 'codex' else '/routine-matin'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
