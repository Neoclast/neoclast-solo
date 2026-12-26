#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo infra` — le registre des comptes et des services de l'utilisateur, lu avant d'agir (C-036, 09/12/2026).

L'utilisateur fondateur : « Tu dois connaître parfaitement mon infrastructure globale […] pour toujours savoir
exactement où on en est, plutôt que de te poser des questions » ; « je ne veux plus jamais voir d'hésitation » ;
« ne jamais s'éparpiller et que les datas soient toujours au bon endroit ». Constat : l'assistant a proposé d'ouvrir un
compte d'envoi d'e-mails que l'utilisateur avait déjà, partagé par ses autres produits ; l'information existait, dans
la déclaration d'un autre projet, mais rien ne la rassemblait.

Chaque fait vit à un seul endroit. Le projet fait foi sur sa technique (sa déclaration, `INFRA.md`) : le registre
n'en garde que le chemin. Le registre fait foi sur ce qu'aucun projet ne sait : le compte, son titulaire, sa
facturation, son offre, son contrat de données, ses échéances, qui le partage. Les valeurs secrètes vivent dans le
gestionnaire de secrets, jamais ici : une valeur qui ressemble à une clé est refusée, et rien n'est écrit.

Aucun fait deviné : chaque ligne porte sa source, la date du relevé et sa certitude. Un trou (titulaire, offre,
contrat de données) devient une question fermée, posée une fois, puis sa réponse s'écrit.

  solo infra                        le registre : chaque compte, ses projets, les questions à poser, ce qui approche
  solo infra pour <service|projet>  avant toute proposition : ce qui existe déjà (« ton compte existe, au nom de… »)
  solo infra --dit <fichier.yml>    écrit ce que l'utilisateur a dit ou montré (`--aide`) ; un refus n'écrit rien
  solo infra scan [<dossier> …]     ce que ses projets déclarent, en lecture seule (infra_scan.py)

Le matin (lot F, 10/12/2026) : `au_matin` donne au bloc ③ du brief les échéances proches du registre et, pour chaque
alerte reçue, le compte qu'elle concerne. L'expéditeur d'une alerte reste dans `config/alertes.yml`, le compte dans le
registre : le lien se lit dans le champ `alertes` d'un compte, ou se propose quand le nom de l'outil est celui du
service (« proposé », jamais un fait).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import tracking  # noqa: E402

CONFIG = Path("config/infrastructure.yml")
ID = re.compile(r"[a-z0-9][a-z0-9-]{1,40}")
TEXTES = ("service", "sert_a", "compte", "titulaire", "representant", "facturation", "offre", "region", "hors_regle", "source",
          "session")
CHAMPS = {*TEXTES, "contrat_donnees", "acces", "alertes", "echeances", "projets", "vu_le", "certitude", "branchement"}
# C-082 A (20/12/2026) : le branchement le plus simple qui existe, choisi une fois par service ; le navigateur en dernier.
BRANCHEMENTS = {"connecteur": "① connecteur officiel", "cli": "② ligne de commande officielle",
                "cle": "③ clé d'API à droits minimaux, dans le coffre de secrets", "navigateur": "④ navigateur"}
CERTITUDES = {"vu": "vu dans sa console", "declare": "déclaré, non vu", "a_confirmer": "à confirmer"}
RANG = {"a_confirmer": 0, "declare": 1, "vu": 2}
CONTRATS = {"signe": "signé et rangé", "a_ranger": "signé, à télécharger et ranger", "absent": "aucun contrat relevé",
            "sans_objet": "sans objet (aucune donnée personnelle)"}
ATTENDUS = ("titulaire", "offre", "contrat_donnees")         # un trou = une question fermée, posée une fois
EFFACABLES = CHAMPS - {"service", "source", "certitude", "vu_le"}   # `champ: null` efface (retour de pose du 09/12)
BIENTOT, REVOIR_APRES = 30, 180                              # jours : une échéance qui approche · un relevé à refaire
AU_MATIN = 10                                                # jours : une échéance du registre paraît au matin (comme `des_j`)
ALERTES = Path("config/alertes.yml")
TAILLE_MAX, LONGUEUR_MAX = 256_000, 300
# « Jamais un secret, jamais un mot de passe : seulement des faits et où les trouver. » Les formes connues d'une clé,
# puis toute suite de 40 caractères et plus mêlant lettres et chiffres (un identifiant de compte est plus court).
# Trois préfixes s'écrivent en classe d'un caractère (wh[s]ec_, -{5}BEGIN, AK[I]A) : même motif, mais la garde d'export
# (G2, jetons de secret) refuse leur forme en clair dans un fichier publié.
SECRET = re.compile(r"(?:sk|pk|rk)_(?:live|test)_|wh[s]ec_|-{5}BEGIN|eyJ[\w-]{20,}|gh[pousr]_\w{20,}|xox[abp]-|AK[I]A[0-9A-Z]{16}"
                    r"|AIza[\w-]{20,}|\bre_[A-Za-z0-9]{20,}|\bdp\.(?:st|pt|ct)\.|://[^/\s:@]+:[^/\s@]+@"
                    r"|(?:mot de passe|password|passwd)\s*[:=]"
                    r"|(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{40,}(?![\w-])", re.I)
AIDE = """Fichier YAML : ce que l'utilisateur a dit ou montré, jamais deviné. Jamais une clé ni un mot de passe.

titulaire_attendu: "Ma société"        # facultatif : sa règle, « tout compte qui facture porte ce nom »
dossiers: ["~/Projets/atelier"]        # facultatif : les projets que `infra scan` relit (ceux qu'il a désignés)
comptes:
  envoi-emails:                        # un nom court, en minuscules et tirets
    service: "Le service d'envoi"      # obligatoire à la création
    sert_a: "l'envoi des e-mails"
    compte: "équipe « atelier »"       # l'identifiant non secret : ce qu'on voit en haut de la console
    titulaire: "Ma société"            # l'entité (la raison sociale), jamais la personne
    representant: "moi, le gérant"     # facultatif : la personne qui le représente (jamais un écart à la règle)
    facturation: "Ma société, numéro de TVA renseigné"
    offre: "payante, 20 € par mois"
    contrat_donnees: {etat: a_ranger, ou: "Réglages › Documents"}   # signe · a_ranger · absent · sans_objet
    region: "Francfort"
    acces: ["moi"]
    branchement: {par: cli, ou: "sa ligne de commande officielle"}   # connecteur · cli · cle · navigateur (C-082)
    session: "le profil pro du navigateur, compte de l'atelier"       # facultatif : quelle fenêtre, quel compte
    alertes: ["Le service d'envoi"]    # facultatif : les outils de config/alertes.yml qui parlent de ce compte
    echeances: [{quoi: "la clé d'API expire", le: 2026-12-14}]
    projets: [{projet: "atelier", sous: "le domaine d'envoi", source: "~/Projets/atelier/INFRA.md"}]
    hors_regle: "c'est le compte de mon client"   # seulement si sa règle ne s'y applique pas, et pourquoi
    source: "sa console, sur capture d'écran"     # obligatoire à chaque écriture
    certitude: vu                      # vu · declare · a_confirmer
demandes: [{compte: envoi-emails, champ: titulaire}]   # une question posée, sans réponse encore : jamais reposée
questions: [{projet: "atelier", question: "quelle organisation, quelle région, quel coffre de secrets ?"}]   # sur un projet
repondues: ["quelle organisation, quelle région, quel coffre de secrets ?"]   # une question réglée : elle s'éteint
retirer: [ancien-compte]               # un compte fermé
# un champ faux s'efface sans retirer le compte : `titulaire: null` (avec sa source) ; l'ancienne valeur est gardée
# dans `effaces` (champ, valait, le, source). service, source, certitude et vu_le ne s'effacent pas.
"""


class Refus(ValueError):
    pass


def plat(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def lire(racine: Path) -> dict:
    f = racine / CONFIG
    if not f.is_file():
        return {"comptes": {}}
    try:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise Refus(f"{CONFIG} illisible ({type(e).__name__}) : rien n'en est déduit") from None
    if not isinstance(d, dict) or not isinstance(d.get("comptes") or {}, dict):
        raise Refus(f"{CONFIG} : un dictionnaire `comptes` attendu")
    d["comptes"] = {k: v for k, v in (d.get("comptes") or {}).items() if isinstance(v, dict)}
    return d


def _secret(v, ou: str) -> None:
    """Refuse toute valeur qui ressemble à une clé, à un jeton ou à un mot de passe, où qu'elle soit."""
    if isinstance(v, dict):
        for k, x in v.items():
            _secret(x, f"{ou}.{k}")
    elif isinstance(v, (list, tuple)):
        for x in v:
            _secret(x, ou)
    elif isinstance(v, str) and SECRET.search(v):
        raise Refus(f"{ou} ressemble à une clé ou à un mot de passe : le registre ne garde jamais un secret, seulement "
                    "où le trouver (le nom du coffre, jamais la valeur)")


def _texte(v, ou: str) -> str:
    if not isinstance(v, str) or not v.strip() or len(v) > LONGUEUR_MAX:
        raise Refus(f"{ou} : une phrase courte ({LONGUEUR_MAX} caractères au plus)")
    return " ".join(v.split())


def _jour(v, ou: str) -> date:
    try:
        return v if isinstance(v, date) else date.fromisoformat(str(v))
    except ValueError:
        raise Refus(f"{ou} : une date AAAA-MM-JJ") from None


def _champ(c: str, v, ou: str, aujourd: date):
    if c in TEXTES:
        return _texte(v, ou)
    if c == "certitude":
        if v not in CERTITUDES:
            raise Refus(f"{ou} : {' · '.join(CERTITUDES)}")
        return v
    if c == "vu_le":
        if (j := _jour(v, ou)) > aujourd:
            raise Refus(f"{ou} : un relevé n'est jamais daté plus tard qu'aujourd'hui")
        return j.isoformat()
    if c == "branchement":
        if not isinstance(v, dict) or v.get("par") not in BRANCHEMENTS or set(v) - {"par", "ou"}:
            raise Refus(f"{ou} : {{par: {' | '.join(BRANCHEMENTS)}, ou: \"lequel, ou où il vit\"}}")
        return {"par": v["par"]} | ({"ou": _texte(v["ou"], ou + ".ou")} if v.get("ou") else {})
    if c == "contrat_donnees":
        if not isinstance(v, dict) or v.get("etat") not in CONTRATS or set(v) - {"etat", "ou"}:
            raise Refus(f"{ou} : {{etat: {' | '.join(CONTRATS)}, ou: \"où il est rangé\"}}")
        return {"etat": v["etat"]} | ({"ou": _texte(v["ou"], ou + ".ou")} if v.get("ou") else {})
    if c in ("acces", "alertes"):
        if not isinstance(v, list) or not v:
            raise Refus(f"{ou} : " + ("la liste de ceux qui y ont accès" if c == "acces" else
                                      "la liste des outils de config/alertes.yml qui parlent de ce compte"))
        return [_texte(x, ou) for x in v]
    if c == "echeances":
        if not isinstance(v, list):
            raise Refus(f"{ou} : une liste {{quoi, le}}")
        out = []
        for e in v:
            if not isinstance(e, dict) or set(e) != {"quoi", "le"}:
                raise Refus(f"{ou} : {{quoi: \"…\", le: AAAA-MM-JJ}}")
            out.append({"quoi": _texte(e["quoi"], ou), "le": _jour(e["le"], ou).isoformat()})
        return sorted(out, key=lambda e: e["le"])
    if not isinstance(v, list):                              # projets : le projet fait foi, le registre pointe
        raise Refus(f"{ou} : une liste {{projet, sous, source}}")
    out = []
    for p in v:
        if not isinstance(p, dict) or "projet" not in p or set(p) - {"projet", "sous", "source"}:
            raise Refus(f"{ou} : {{projet: \"…\", sous: \"sous quel espace\", source: \"le chemin de sa déclaration\"}}")
        out.append({k: _texte(p[k], f"{ou}.{k}") for k in ("projet", "sous", "source") if p.get(k)})
    return out


def preparer(racine: Path, donnees, aujourd: date) -> dict:
    """Le registre après ce que l'utilisateur a dit ; lève `Refus` sans rien écrire."""
    if not isinstance(donnees, dict) or not donnees or set(donnees) - {"titulaire_attendu", "dossiers", "comptes", "demandes",
                                                                       "questions", "repondues", "retirer"}:
        raise Refus("--dit : {titulaire_attendu, dossiers, comptes, demandes, questions, repondues, retirer} (`infra --aide`)")
    _secret(donnees, "--dit")
    r = lire(racine)
    if "titulaire_attendu" in donnees:
        r["titulaire_attendu"] = _texte(donnees["titulaire_attendu"], "titulaire_attendu")
    if "dossiers" in donnees:
        if not isinstance(donnees["dossiers"], list) or len(donnees["dossiers"]) > 40:
            raise Refus("dossiers : la liste des dossiers de projets qu'il a désignés (40 au plus)")
        r["dossiers"] = [_texte(x, "dossiers") for x in donnees["dossiers"]]
    for ident, champs in (donnees.get("comptes") or {}).items():
        if not isinstance(ident, str) or not ID.fullmatch(ident):
            raise Refus(f"« {ident} » : un nom de compte court, en minuscules et tirets")
        if not isinstance(champs, dict) or set(champs) - CHAMPS:
            raise Refus(f"{ident} : champs inconnus {sorted(set(champs) - CHAMPS) if isinstance(champs, dict) else ''} "
                        "(`infra --aide`)")
        if "source" not in champs:
            raise Refus(f"{ident} : source, d'où vient ce que tu écris (sa console, la déclaration d'un projet, sa réponse)")
        c = dict(r["comptes"].get(ident) or {})
        avant = c.get("certitude")
        if not c and "service" not in champs:
            raise Refus(f"{ident} : service, le nom du service (un compte neuf au registre)")
        for k, v in champs.items():
            if v is None or v == "":                         # un titulaire faux s'efface sans retirer le compte, tracé
                if k not in EFFACABLES:
                    raise Refus(f"{ident}.{k} : ne s'efface pas (service et source font la ligne, certitude et vu_le la datent)")
                if k in c:
                    c.setdefault("effaces", []).append({"champ": k, "valait": c.pop(k), "le": aujourd.isoformat(),
                                                        "source": _texte(champs["source"], f"{ident}.source")})
                continue
            c[k] = _champ(k, v, f"{ident}.{k}", aujourd)
        c.setdefault("certitude", "declare")
        # retour du 10/12 : ses réponses écrites en `declare` faisaient redescendre six comptes vus en console. Une
        # certitude ne baisse jamais sans le dire : le compte garde la sienne, les champs dits sur parole sont nommés.
        faits = sorted(k for k, v in champs.items() if k not in ("source", "certitude", "vu_le") and v not in (None, ""))
        if avant in RANG and RANG[c["certitude"]] < RANG[avant] and faits:
            c["declares"] = sorted(set(c.get("declares") or []) | set(faits))
            c["certitude"] = avant
        elif c["certitude"] == "vu" and "certitude" in champs:
            c.pop("declares", None)                          # relu dans sa console : toute la ligne est vue
        c["vu_le"] = c["vu_le"] if "vu_le" in champs else aujourd.isoformat()
        if dem := {k: v for k, v in (c.get("demande") or {}).items() if not c.get(k)}:
            c["demande"] = dem                               # une réponse écrite éteint sa question
        else:
            c.pop("demande", None)
        r["comptes"][ident] = c
    for d in donnees.get("demandes") or []:
        if not isinstance(d, dict) or d.get("compte") not in r["comptes"] or d.get("champ") not in ATTENDUS:
            raise Refus(f"demandes : {{compte: <un compte du registre>, champ: {' | '.join(ATTENDUS)}}}")
        if not r["comptes"][d["compte"]].get(d["champ"]):
            r["comptes"][d["compte"]].setdefault("demande", {}).setdefault(d["champ"], aujourd.isoformat())
    # retour de pose du 09/12 : la question la plus utile portait sur un projet (« quelle organisation, quelle région,
    # quel coffre ? », dossier fermé à l'assistant) et n'avait pas de place
    qs = [q for q in (r.get("questions") or []) if isinstance(q, dict)]
    for q in donnees.get("questions") or []:
        if not isinstance(q, dict) or set(q) != {"projet", "question"}:
            raise Refus("questions : {projet: \"…\", question: \"…\"} (une question fermée sur un projet)")
        q = {"projet": _texte(q["projet"], "questions.projet"), "question": _texte(q["question"], "questions.question")}
        if not any(x.get("question") == q["question"] and x.get("projet") == q["projet"] for x in qs):
            qs.append(q | {"posee_le": aujourd.isoformat()})
    for texte in donnees.get("repondues") or []:
        if not any(x.get("question") == texte for x in qs):
            raise Refus(f"repondues : « {texte} » n'est pas une question ouverte (texte exact)")
        qs = [x for x in qs if x.get("question") != texte]
    if qs:
        r["questions"] = qs
    else:
        r.pop("questions", None)
    for ident in donnees.get("retirer") or []:
        if ident not in r["comptes"]:
            raise Refus(f"retirer : « {ident} » n'est pas au registre")
        del r["comptes"][ident]
    return r


def ecrire(racine: Path, r: dict) -> None:
    f = tracking.local(racine, str(CONFIG))
    f.parent.mkdir(parents=True, exist_ok=True)
    entete = ("# Le registre des comptes et des services : écrit par `infra --dit`, jamais à la main. Jamais un secret.\n"
              "# Le projet fait foi sur sa technique (sa déclaration) ; ce registre, sur le compte et son titulaire.\n")
    f.write_text(entete + yaml.safe_dump(r, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")


def _question(champ: str, c: dict, attendu: str | None) -> str:
    qui = f"{c.get('service', '?')}" + (f" ({c['compte']})" if c.get("compte") else "")
    return {"titulaire": f"le compte {qui} est-il au nom de {attendu or 'ta société'} ?",
            "offre": f"{qui} : ton offre est-elle gratuite ou payante ?",
            "contrat_donnees": f"{qui} reçoit-il des données de personnes (clients, inscrits) ? Si oui, son contrat de "
                               "données est-il rangé quelque part ?"}[champ]


def etat(racine: Path, aujourd: date) -> dict:
    """Le registre et ce qu'il appelle : questions à poser, écarts à sa règle, échéances proches, relevés à refaire."""
    r = lire(racine)
    attendu = r.get("titulaire_attendu")
    out = []
    for ident, c in r["comptes"].items():
        dem = c.get("demande") or {}
        trous = [{"champ": k, "question": _question(k, c, attendu), "posee_le": dem.get(k)} for k in ATTENDUS
                 if not c.get(k) and not (k == "titulaire" and c.get("hors_regle"))]   # hors de sa règle : rien à demander
        ecarts = [f"{k} « {c[k]} » ne porte pas « {attendu} »" for k in ("titulaire", "facturation")
                  if attendu and c.get(k) and not c.get("hors_regle") and plat(attendu) not in plat(c[k])]
        proches = [e for e in c.get("echeances") or [] if date.fromisoformat(e["le"]) <= aujourd + timedelta(days=BIENTOT)]
        vieux = date.fromisoformat(str(c.get("vu_le") or aujourd)) <= aujourd - timedelta(days=REVOIR_APRES)
        out.append(c | {"id": ident, "trous": trous, "ecarts": ecarts, "proches": proches, "a_revoir": vieux})
    libres = []                                              # lot F : une alerte que rien ne relie encore à un compte
    for o in _outils(racine):
        if not (t := _compte_de(r["comptes"], o)) or not t[2]:
            libres.append({"outil": o, "propose": t[0] if t else None})
    return {"date": aujourd.isoformat(), "titulaire_attendu": attendu, "dossiers": r.get("dossiers") or [], "comptes": out,
            "questions": [q for q in r.get("questions") or [] if isinstance(q, dict)], "alertes_sans_compte": libres}


def _outils(racine: Path) -> list[str]:
    """Les outils nommés par `config/alertes.yml` ; un fichier absent ou abîmé n'en donne aucun (le matin le dit déjà)."""
    try:
        cfg = yaml.safe_load((racine / ALERTES).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError, UnicodeDecodeError):
        return []
    outils = cfg.get("outils") if isinstance(cfg, dict) else None
    return [str(o["outil"]) for o in outils or [] if isinstance(o, dict) and o.get("outil")]


def _compte_de(comptes: dict, outil: str):
    """(id, compte, confirmé) : le compte que l'utilisateur a lié à cet outil (`alertes`), sinon le seul dont le service
    ou le nom court porte le nom de l'outil, proposé ; deux candidats ou aucun : None (jamais deviné)."""
    o = plat(outil)
    lies = [(i, c) for i, c in comptes.items() if o in {plat(x) for x in c.get("alertes") or []}]
    if len(lies) == 1:
        return (*lies[0], True)
    if lies:
        return None
    memes = [(i, c) for i, c in comptes.items() if o and o in (plat(c.get("service")), plat(i))]
    return (*memes[0], False) if len(memes) == 1 else None


def au_matin(racine: Path, aujourd: date, bloc: dict) -> dict:
    """Lot F de C-036 : le bloc ③ du matin (`brief.alertes`) reçoit les échéances du registre à J-10 et moins (en retard
    compris, tant qu'elles y sont), et chaque alerte reçue le compte qu'elle concerne. Le matin ne tombe jamais pour un
    registre abîmé : il le dit en une échéance du jour, sans rien en déduire."""
    try:
        comptes = lire(racine)["comptes"]
    except Refus as x:
        bloc["echeances"].append({"quoi": f"registre des comptes illisible ({x}) : `infra` le dit", "date": aujourd.isoformat(),
                                  "dans_j": 0, "projets": None, "source": str(CONFIG)})
        return bloc
    deja = {(plat(e["quoi"]), str(e["date"])) for e in bloc["echeances"]}
    for ident, c in comptes.items():
        for e in c.get("echeances") or []:
            try:
                le = date.fromisoformat(str(e["le"]))
            except (KeyError, TypeError, ValueError):
                continue
            quoi = f"{c.get('service') or ident} : {e.get('quoi', '?')}"
            dite = {(plat(quoi), le.isoformat()), (plat(e.get("quoi")), le.isoformat())} & deja   # déjà dans alertes.yml
            if (le - aujourd).days <= AU_MATIN and not dite:
                bloc["echeances"].append({"quoi": quoi, "date": le.isoformat(), "dans_j": (le - aujourd).days,
                                          "projets": [p["projet"] for p in c.get("projets") or [] if p.get("projet")] or None,
                                          "source": f"{CONFIG} [{ident}]"})
    bloc["echeances"].sort(key=lambda e: str(e["date"]))
    for b in bloc["gmail"].values():
        for a in b.get("alertes") or []:
            if trouve := _compte_de(comptes, a.get("outil") or ""):
                i, c, confirme = trouve
                a["compte"] = (f" → compte [{i}]" + (f", au nom de {c['titulaire']}" if c.get("titulaire") else ", ❓ titulaire")
                               + ("" if confirme else " (proposé : à confirmer, champ `alertes`)"))
    return bloc


def pour(e: dict, mots: str) -> list[dict]:
    """Les comptes qui répondent à un service ou à un projet : chaque mot de la demande se retrouve dans la ligne."""
    cherche = plat(mots).split()
    if not cherche:
        raise Refus("pour <le service ou le projet> : ce que tu t'apprêtes à proposer, en un ou deux mots")

    def foin(c: dict) -> str:
        return plat(" ".join([c["id"], *(str(c.get(k) or "") for k in ("service", "sert_a", "compte")),
                              *(f"{p.get('projet', '')} {p.get('sous', '')}" for p in c.get("projets") or [])]))
    return [c for c in e["comptes"] if all(m in foin(c) for m in cherche)]


def _ligne(c: dict) -> list[str]:
    contrat = c.get("contrat_donnees") or {}
    faits = [f"compte : {c['compte']}" if c.get("compte") else "",
             f"au nom de {c['titulaire']}" if c.get("titulaire") else "" if c.get("hors_regle") else "❓ titulaire à confirmer",
             f"représenté par {c['representant']}" if c.get("representant") else "",
             f"facturé à {c['facturation']}" if c.get("facturation") else "",
             c.get("offre") or "❓ offre à confirmer",
             "contrat de données : " + (CONTRATS[contrat["etat"]] + (f" ({contrat['ou']})" if contrat.get("ou") else "")
                                        if contrat else "❓ à confirmer"),
             c.get("region") or ""]
    o = [f"{c.get('service', '?')}" + (f" — {c['sert_a']}" if c.get("sert_a") else "") + f"  [{c['id']}]",
         "  " + " · ".join(x for x in faits if x)]
    if c.get("projets"):
        o.append("  projets : " + " · ".join(p["projet"] + (f" ({p['sous']})" if p.get("sous") else "") for p in c["projets"]))
    if c.get("hors_regle"):
        o.append(f"  hors de sa règle : {c['hors_regle']}")
    b = c.get("branchement")
    o.append(f"  branchement : {BRANCHEMENTS[b['par']]}" + (f" ({b['ou']})" if b.get("ou") else "")
             + (" — geste dans la session du projet ou une session sans courrier : le bac à sable qui lit les mails"
                " ne lit pas le coffre" if b["par"] == "cle" else "") if b else
             "  ❔ branchement à choisir, une fois : " + " · ".join(BRANCHEMENTS.values()))
    if c.get("session"):
        o.append(f"  session : {c['session']}")
    o.append(f"  {CERTITUDES.get(c.get('certitude'), '?')}"
             + (f" (sur parole : {', '.join(c['declares'])})" if c.get("declares") else "")
             + f", le {c.get('vu_le', '?')} ({c.get('source', 'source non dite')})"
             + (" — ⏳ relevé ancien, à refaire" if c["a_revoir"] else ""))
    o += [f"  ⚠️ écart à sa règle : {x}" for x in c["ecarts"]]
    o += [f"  ⏰ {x['quoi']} : le {x['le']}" for x in c["proches"]]
    if c.get("alertes"):
        o.append("  alertes reçues de : " + " · ".join(c["alertes"]))
    o += [f"  ❓ {'déjà posée le ' + t['posee_le'] + ', réponse attendue' if t['posee_le'] else 'à poser, une fois'} : "
          f"{t['question']}" for t in c["trous"]]
    return o


def ecran(e: dict) -> str:
    cs = e["comptes"]
    if not cs and not e.get("questions"):
        return ("🧩 COMPTES ET SERVICES — le registre est vide. Demande-lui s'il a des projets en cours dont tu dois être au "
                f"courant, puis `{instance.cli()} infra scan <leurs dossiers>` (lecture seule) ; sinon, un compte à la fois, "
                "avec `infra --dit` (`--aide`).")
    a_poser = sum(1 for c in cs for t in c["trous"] if not t["posee_le"])
    qs = e.get("questions") or []
    o = [f"🧩 COMPTES ET SERVICES — {len(cs)} compte(s) · {a_poser} question(s) à poser · "
         + (f"{len(qs)} question(s) sur tes projets · " if qs else "")
         + f"{sum(len(c['ecarts']) for c in cs)} écart(s) · {sum(len(c['proches']) for c in cs)} échéance(s) proche(s)"
         + (f" · sa règle : tout compte qui facture porte « {e['titulaire_attendu']} »" if e["titulaire_attendu"] else "")]
    for c in sorted(cs, key=lambda c: plat(c.get("service"))):
        o += ["", *_ligne(c)]
    if qs:
        o += ["", "Sur tes projets"] + [f"  ❓ {q['projet']} : {q['question']} (posée le {q.get('posee_le', '?')}, réponse attendue)" for q in qs]
    if a_poser:
        o += ["", *groupees(e)]
    if libres := e.get("alertes_sans_compte"):
        o += ["", f"🔗 {len(libres)} alerte(s) de config/alertes.yml sans compte au registre — confirme le lien (champ `alertes`) :"]
        o += [f"  · {x['outil']} → " + (f"proposé : [{x['propose']}]" if x["propose"] else "aucun compte ne porte ce nom : lequel ?")
              for x in libres]
    declares = [c["id"] + (f" ({', '.join(c['declares'])})" if c.get("declares") and c.get("certitude") != "declare" else "")
                for c in cs if c.get("certitude") == "declare" or c.get("declares")]
    if declares:
        o.append(f"\n👁️ {len(declares)} compte(s) à relire dans sa console (déclaré, ou un champ dit sur parole) : {', '.join(declares)}. Quand il ouvre la console "
                 "d'un service, relis la ligne avec lui et passe-la en `certitude: vu` (une lecture, pas une question).")
    return "\n".join(o)


ENTETES = {"titulaire": "Au nom de qui ?{regle}", "offre": "Gratuite ou payante ?",
           "contrat_donnees": "Reçoit-il des données de personnes ? Si oui, son contrat de données est-il rangé ?"}


def groupees(e: dict) -> list[str]:
    """Les ❓ à poser, regroupées par la commande (retour de pose du 09/12 : 30 lignes → 3 questions fermées, un « ok »
    a suffi) : une question par champ, une ligne par compte, la réponse proposée à écrire par la session."""
    regle = f" (sa règle : « {e['titulaire_attendu']} »)" if e.get("titulaire_attendu") else ""
    o = [f"❓ À POSER — en une seule fois, une question fermée par sujet ; sur chaque ligne, ta réponse proposée, déduite de "
         "ses fichiers et dite « proposée » (jamais un fait). Un « ok » les prend toutes ; ses réponses s'écrivent en "
         "`certitude: declare` (`infra --dit`) ; sans réponse, dans `demandes` : rien n'est reposé."]
    n = 0
    for champ in ATTENDUS:
        lignes = [c for c in sorted(e["comptes"], key=lambda c: plat(c.get("service")))
                  if any(t["champ"] == champ and not t["posee_le"] for t in c["trous"])]
        if lignes:
            n += 1
            o.append(f"  {n}. {ENTETES[champ].format(regle=regle)}")
            o += [f"     · {c.get('service', '?')}" + (f" ({c['compte']})" if c.get("compte") else "") + f" [{c['id']}] → proposé : …"
                  for c in lignes]
    return o


def ecran_pour(trouves: list[dict], mots: str) -> str:
    if not trouves:
        return (f"❓ Rien au registre pour « {mots} ». Ce n'est pas la preuve qu'aucun compte n'existe. Un service qu'il "
                "utilise déjà (une alerte reçue, un projet qui le nomme) : fais le geste de bout en bout sur son seul oui, "
                f"puis inscris-le (`{instance.cli()} infra --dit`) ; le registre ne retarde pas le geste. Avant de proposer "
                "d'en OUVRIR un seulement : demande-le-lui en une question fermée (« as-tu déjà un compte pour ça ? »), "
                f"puis écris sa réponse (`{instance.cli()} infra --dit`).")
    o = [f"✅ {len(trouves)} compte(s) déjà là pour « {mots} » — pars de l'existant, ne propose pas d'en ouvrir un :"]
    for c in trouves:
        o += ["", *_ligne(c)]
    return "\n".join(o)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["pour", "scan"])
    p.add_argument("mots", nargs="*")
    p.add_argument("--dit", type=Path, help="ce que l'utilisateur a dit ou montré (`--aide`)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aide", action="store_true")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    if a.aide:
        print(AIDE)
        return 0
    try:
        if a.action == "scan":
            import infra_scan
            return infra_scan.geste(racine, a.mots, aujourd, a.json)
        if a.dit:
            if not a.dit.is_file() or a.dit.stat().st_size > TAILLE_MAX:
                raise Refus("--dit <fichier> : un YAML qui existe")
            r = preparer(racine, yaml.safe_load(a.dit.read_text(encoding="utf-8")), aujourd)
            ecrire(racine, r)
            print(f"✅ registre écrit : {len(r['comptes'])} compte(s) ({CONFIG})")
            return 0
        e = etat(racine, aujourd)
        if a.action == "pour":
            t = pour(e, " ".join(a.mots))
            print(json.dumps(t, ensure_ascii=False, indent=1, default=str) if a.json else ecran_pour(t, " ".join(a.mots)))
            return 0
    except (Refus, yaml.YAMLError, tracking.Invalid, UnicodeDecodeError) as x:
        print(f"⛔ rien n'est écrit : {x}")
        return 1
    print(json.dumps(e, ensure_ascii=False, indent=1, default=str) if a.json else ecran(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
