"""Le matin d'accueil (02/12/2026, premier contact mesuré : F4) — tant que l'assistant n'a encore rien appris.

Pourquoi : l'essai d'une installation neuve rendait au premier `/morning-routine` un écran de tableaux vides dans la langue
interne de l'outil (« jeton absent », « (repli) », « propreté ❌ », « sortant »). Une personne qui découvre son
assistant lit d'abord ce qu'il a compris d'elle, puis trois gestes qui marchent sans rien brancher.

« Rien appris » : aucune action au suivi et aucune fiche d'échange. Dès la première, l'écran habituel revient.
`SOLO_ACCUEIL=non` montre l'écran habituel tout de suite (qui le préfère ; les tests de cet écran).
Tout vient des réponses d'installation (`00-boussole/reponses-installation.yml`), ses mots tels quels.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connecteur_google  # noqa: E402
import tracking  # noqa: E402

REPONSES = Path("00-boussole/reponses-installation.yml")
TRAVAIL = {"salarie": "Salarié·e", "freelance": "Freelance", "entrepreneur": "Entrepreneur·e", "plusieurs": "Plusieurs activités"}


def premier_matin(root: Path) -> bool:
    """Vrai tant que le suivi n'a aucune action et qu'aucune fiche d'échange n'existe."""
    try:
        etat = json.loads((root / tracking.STATE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False                                    # un suivi illisible n'est pas un premier matin : l'écran habituel le dit
    if etat.get("actions"):
        return False
    return not any(p.is_file() for p in root.glob("*/*/echanges/*.md"))


def _une_ligne(x) -> str:
    """Un texte de l'utilisateur sur une seule ligne : un retour à la ligne n'y forge jamais une ligne de l'écran."""
    return " ".join(str(x or "").split())


def _reponses(root: Path) -> dict:
    try:
        return yaml.safe_load((root / REPONSES).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _projets(root: Path | None, rep: dict) -> list[dict]:
    """C-068 A6 : l'ordre calculé de la boussole (celui du matin) ; ses réponses d'installation en repli seulement."""
    import boussole
    return (boussole.premiers(root) if root is not None else []) or (rep.get("cap") or {}).get("projets") or []


def gestes(rep: dict, pitch: dict | None, root: Path | None = None) -> list[str]:
    """Trois gestes au plus, qui marchent sans boîte ni agenda branchés, dans l'ordre où ils servent."""
    mods = set(rep.get("modules") or [])
    out = []
    projets = _projets(root, rep)
    sert = "pipeline" in mods                           # 19/12 : qui cherche un poste ou des clients a la prospection      # le pitch sert tout de suite à qui cherche ou vend
    if projets and not sert:                            # séance d'essai du 04/12 : « pourquoi est-ce que je dois faire ce pitch »
        nom = _une_ligne(projets[0].get("nom") or projets[0].get("id"))
        out.append(f"Avancer sur « {nom} », ta priorité n° 1 : dis-moi par quoi tu veux commencer")
        if len(projets) > 1:
            out.append("Me dire ce que tu veux faire en premier sur tes autres projets, quand tu voudras")
        if pitch:
            out.append("Plus tard, quand un projet en aura besoin : ton pitch court, à dire en deux phrases (/pitch, 5 min)")
        return out[:3]
    if pitch:                                           # lot C (02/12) : la commande seule, jamais ses arguments internes
        out.append("Écrire ton pitch court, à dire en deux phrases (/pitch, 5 min)")
    if "pipeline" in mods and en_recherche(rep):        # F13 : qui cherche un poste commence par une offre, pas par des clients
        out.append("Me coller une offre qui te plaît (son lien ou son texte) : je te dis si elle te correspond (/opportunity, 10 min)")
        out.append("Me dire ce qui compte pour toi en ce moment, dans l'ordre (/focus-board)")
    if "pipeline" in mods:
        out.append("Lister avec toi tes premiers clients à contacter (/opportunity, 10 min)")
        out.append("Préparer ton premier message de prospection — c'est toi qui l'enverras")
    out.append("Me dire ce qui compte pour toi en ce moment, dans l'ordre (/focus-board)")
    return list(dict.fromkeys(out))[:3]


def assez(n: int, candidates) -> bool:
    """Trois priorités, ou toutes les candidates s'il y en a moins ; « le sortant du jour » ne s'impose jamais pour faire
    le compte (23/12 : au premier matin, il fallait choisir ce que la commande interdit de proposer)."""
    c = set(candidates)
    return min(3, len(c - {"SORTANT"})) <= n <= min(3, len(c)) and (n > 0 or not c)


def avant_le_matin(root: Path, rep: dict) -> str:
    """La ligne du premier lancement (lot 1 du canevas, 04/12/2026 ; en trois étapes depuis le 23/12) : tant que le
    premier projet n'a pas sa page validée et son savoir-faire greffé, il passe avant le matin (`premier_projet`)."""
    try:
        import premier_projet
        return premier_projet.ligne(root)
    except Exception:                                   # un registre illisible : l'écran habituel du premier matin
        return ""


def prospecte(rep: dict, root: Path) -> bool:
    """Depuis le 21/12/2026 la prospection est posée chez tous : ce qui dit qu'il prospecte n'est plus le module, mais
    une cible — il l'a choisie à l'installation, il cherche un poste ou des missions, il vend une offre, ou il a posé
    depuis sa recherche (`config/jobs.yml`) ou ce qu'il propose (`40-catalogue/intervention.md`)."""
    choisis = {str(m) for m in rep.get("modules") or []}
    return bool(choisis & {"pipeline", "jobs"} or en_recherche(rep) or rep.get("offre")
                or (root / "config/jobs.yml").is_file() or (root / "40-catalogue/intervention.md").is_file())


def sortant_voulu(root: Path) -> bool:
    """F15 (02/12, répétition du kit) : la prospection (`pipeline`) est installée comme prérequis de la recherche d'emploi.
    Le « sortant du jour » ne se propose à qui cherche un poste (sa réponse à la question 5, depuis que `jobs` a rejoint
    `pipeline` le 19/12) que s'il a mis `sortant` dans l'ordre de son matin ; sinon, rien ne change."""
    try:
        import boussole
        rep = yaml.safe_load((root / REPONSES).read_text(encoding="utf-8")) or {}
        if not prospecte(rep, root):                    # 21/12 : la prospection est native ; un côté sans cible ne part pas
            return False
        if not en_recherche(rep):
            return True
        return any(o.get("cle") == "sortant" for o in boussole.cles_du_matin(root))
    except Exception:                                   # un doute ne retire jamais une routine
        return True


def remarques(rep: dict) -> list[str]:
    """Séance d'essai du 05/12/2026 (6) : deux remarques faites pendant l'installation, promises « depuis ton assistant »,
    n'étaient écrites nulle part. Gardées mot pour mot dans les réponses (`remarques:`), elles reviennent ici, au premier
    matin, et partent au mainteneur seulement sur son oui (`/contribute`)."""
    brut = rep.get("remarques") or []
    dites = [_une_ligne(x) for x in ([brut] if isinstance(brut, str) else brut) if _une_ligne(x)]
    if not dites:
        return []
    return (["", f"📝 Tes remarques sur l'installation ({len(dites)}), gardées mot pour mot — elles partent au mainteneur "
             "seulement sur ton oui (/contribute, texte montré avant)"] + [f"  · « {x} »" for x in dites[:5]])


COURT = 110                          # caractères : une ligne d'écran


def _court(texte: str, n: int = COURT) -> str:
    """Une phrase courte tirée de sa dictée (séance d'essai du 06/12/2026 : l'écran recopiait une dizaine de lignes de
    transcription brute). Sa première phrase si elle tient, sinon coupée à un mot, avec « […] » : ses mots, jamais
    réécrits. La version entière reste dans ses réponses."""
    t = _une_ligne(texte)
    if len(t) <= n:
        return t
    for fin in (". ", " ! ", " ? "):
        i = t.find(fin)
        if 0 < i < n:
            return t[:i + 1].strip() + " […]"
    return t[:n].rsplit(" ", 1)[0].rstrip(",;: ") + " […]"


def _redit(quoi: str, deja: str) -> bool:
    """Une phrase courte déjà à l'écran : la même, ou le même long début (un mot court comme « Salarié » au début de
    sa description ne la fait jamais disparaître)."""
    a, b = quoi.removesuffix(" […]"), (deja or "").removesuffix(" […]")
    return a == b or (min(len(a), len(b)) >= 40 and (a.startswith(b) or b.startswith(a)))


def en_recherche(rep: dict) -> bool:
    """La question 5 (« Cherches-tu un emploi ou des missions ? ») a reçu autre chose qu'un non."""
    r = _une_ligne(rep.get("recherche")).lower()
    return bool(r) and r not in ("non", "no", "false", "…")


def accueil(root: Path) -> str:
    """L'écran d'accueil, ou "" si l'assistant a déjà appris quelque chose (l'écran habituel s'affiche alors)."""
    if not premier_matin(root):
        return ""
    rep = _reponses(root)
    if not rep:
        return ""
    try:
        import promoter
        pitch = promoter.amorce(root)
    except Exception:                                   # le pitch est un plus : son absence n'empêche pas l'accueil
        pitch = None
    prenom = _une_ligne((rep.get("protagoniste") or {}).get("prenom"))
    try:                                                # 23/12 : le lendemain, ce qu'ils ont construit la veille se dit d'abord
        import premier_projet
        fait = premier_projet.en_place(root)
    except Exception:
        fait = None
    l = [f"☀️ BONJOUR {prenom.upper()}".rstrip() + f" — " + ("ta première vraie routine du matin" if fait else f"premier matin avec {_une_ligne(rep.get('assistant')) or 'ton assistant'}"), "",
         "Ce que je sais de toi"]
    avant = avant_le_matin(root, rep)
    if avant:
        l[1:1] = [avant]
    statut = "En recherche d'un poste" if en_recherche(rep) else TRAVAIL.get(str(rep.get("travail") or ""), _court(rep.get("travail")))   # hors liste : sa phrase, telle quelle
    metier = " · ".join(x for x in (statut, _une_ligne(rep.get("offre"))) if x)
    if metier:
        l.append(f"  · {metier}")
    for p in ((rep.get("cap") or {}).get("projets") or [])[:3]:
        quoi = _court(p.get("description"))
        if quoi and _redit(quoi, metier):               # séance du 07/12 : sa phrase de la question 4 revenait deux fois
            quoi = ""
        l.append(f"  · {_une_ligne(p.get('nom') or p.get('id'))}" + (f" : {quoi}" if quoi else ""))
        if _une_ligne(p.get("rythme")):                 # séance du 07/12 : la dictée entière des questions 14 et 15
            l.append(f"    quand : {_court(p['rythme'])}")
    if _une_ligne(rep.get("raison")):
        l.append(f"  · Ce que tu attends de moi : « {_une_ligne(rep['raison'])} »")
    l += remarques(rep)
    l += ["", "Ce que je peux faire dès maintenant, sans rien brancher"]
    gs = gestes(rep, pitch, root)
    if fait:
        gs = [f"Avancer « {fait['nom']} » avec ton skill « {fait['skill']} » : donne-moi le prochain document, ou dis-moi l'étape",
              *[g for g in gs if "ta priorité n° 1" not in g]][:3]
    l += [f"  {i}. {x}" for i, x in enumerate(gs, 1)]
    if "email" in set(rep.get("modules") or []):
        l += ["", "Ce qui viendra quand tu le voudras",
              f"  · Ta boîte mail et ton agenda : je les lirai pour toi (branchement guidé, dis « {connecteur_google.PHRASE} »)."]
    if avant:                                           # le kit du 04/12 : le conseil contredisait l'annonce du canevas
        l += ["", "👉 Mon conseil : commence par le pas ci-dessus (🧭) ; les gestes viendront juste après, avec ton savoir-faire."]
        return "\n".join(l)
    l += ["", f"👉 Mon conseil : commence par 1. {'Un bon pitch sert à tout le reste.' if 'pitch court' in gs[0] and 'Plus tard' not in gs[0] else "C'est ta priorité : on apprend ton assistant avec elle." if 'priorité n° 1' in gs[0] else ''}".rstrip()]
    return "\n".join(l)


# Les lignes de l'écran habituel qui, un premier matin, ne disent que du vide dans la langue de l'outil : elles
# s'effacent sous l'accueil. Tout le reste (une alerte, un planning illisible, un rappel, une ligne d'un module) reste.
VIDES = (re.compile(r"^☀️ MATIN — "), re.compile(r"^(📅 AGENDA|🔐 ALERTES) .*\(repli\)"), re.compile(r"^🔁 RELANCES +0 dues · 0 à J\+3$"), re.compile(r"^⏳ EN ATTENTE +0 revues dues · 0 liaisons ouvertes · suivi OK$"),
         re.compile(r"^📬 BOÎTES .*jamais"), re.compile(r"^🧭 ROUTINES "), re.compile(r"^🤝 SORTANT .*jamais"), re.compile(r"^💡 Reco : /inbox"))


def _avec_remarques(root: Path, ecran: str) -> str:
    """Une remarque gardée qui attend d'être proposée (séance d'essai du 06/12/2026 ; séance 6 : des remarques promises,
    jamais revenues) : sa ligne entre juste avant la « 💡 Reco », chaque matin, tant qu'elle attend. Ici plutôt que dans
    `brief.py`, gelé en taille."""
    try:
        import remarque
        ligne = remarque.ligne_du_matin(root)
    except Exception:                                   # un rappel ne casse jamais le matin
        ligne = ""
    if not ligne:
        return ecran
    l = ecran.split("\n")
    i = next((k for k in range(len(l) - 1, -1, -1) if l[k].startswith("💡 Reco")), len(l))
    return "\n".join(l[:i] + [ligne] + l[i:])


def rendu(root: Path, ecran: str) -> str:
    """L'écran du matin : l'accueil en tête un premier matin, l'écran habituel débarrassé de ses lignes vides ; sinon tel quel."""
    ecran = _avec_remarques(root, ecran)
    tete = "" if os.environ.get("SOLO_ACCUEIL", "").lower() in ("non", "0", "no") else accueil(root)
    if not tete:
        return ecran
    reste = [x for x in ecran.splitlines() if not any(v.search(x) for v in VIDES)]
    return tete + ("\n\n" + "\n".join(reste) if any(x.strip() for x in reste) else "")
