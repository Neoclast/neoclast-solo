#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Le premier projet, verrouillé (23/12/2026, le fondateur : « verrouiller ce tout premier projet que l'on met en place
dans l'onboarding et d'y greffer ce skill impérativement »). Trois étapes, dans cet ordre, mesurées sur le disque :

  1 · comprendre : la page de son assistant (la matrice « Maîtriser mon assistant »), puis deux petites questions ;
  2 · son projet : une première vue remplie avec ce qu'il a dit à l'installation, tous les trous comblés, le premier
      skill déjà visible dans « Ce que je fais » mais en attente (`execute: skill:a-creer`), puis sa validation ;
  3 · le skill : écrit ensemble, inscrit AVEC le canevas du projet ; la ligne en attente prend alors son nom.
Ensuite : la première vraie routine du matin, et la proposition d'un deuxième skill tiré de ce qu'il a dit.

    solo premier-projet                      où on en est, et le prochain geste
    solo premier-projet quiz                 les deux questions, à poser une à une
    solo premier-projet compris <A|B|C> <A|B|C>   ses deux réponses : chaque erreur s'explique ; ferme l'étape 1
    solo premier-projet valider              ferme l'étape 2 sur son oui ; refuse tant qu'il reste un trou
    solo premier-projet reprendre            ouvre le parcours sur un assistant qui a déjà commencé autrement
    solo premier-projet taire                sur SA demande explicite seulement : plus de relance, plus de verrou

Le parcours se rappelle à chaque ouverture de session (`premier_contact`) tant qu'il n'est pas fini : l'assistant relance,
il n'attend pas. Il ne concerne pas un assistant installé avant et déjà au travail. Le projet choisi est écrit au
premier passage et ne change plus : un autre projet passé en tête ne fait pas recommencer.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPERE = Path("suivi/premier-projet.json")
DEPUIS = "2026-12-22"                                    # un skill à lui écrit avant : il a déjà sa façon de faire
A_CREER = "skill:a-creer"
ETAPES = {1: "comprendre la page de ton assistant", 2: "ton projet sur sa page", 3: "le premier skill de ce projet"}
QUIZ = [("Sur la page d'un projet, dans quelle case verras-tu le skill qu'on va créer ensemble ?",
         {"A": "Ce que j'apporte", "B": "Ce que je fais", "C": "Avec qui"}, "B",
         "un skill, c'est une activité que ton assistant sait faire : il est dans « Ce que je fais » (Key activities)"),
        ("Et les documents dont ce skill se sert, ou qu'il va produire ?",
         {"A": "Ce sur quoi je m'appuie", "B": "Ce que ça me coûte", "C": "Le lien"}, "A",
         "tes documents sont ses ressources : ils sont dans « Ce sur quoi je m'appuie » (Key resources)")]


class Refus(ValueError):
    pass


def _lire(racine: Path) -> dict:
    try:
        d = json.loads((racine / REPERE).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(racine: Path, d: dict) -> None:
    import tracking
    (racine / REPERE).parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(racine / REPERE, json.dumps(d, ensure_ascii=False, indent=1) + "\n")


def _skills(racine: Path) -> list[dict]:
    import perso
    return [e for e in perso.lire(racine) if e.get("type") == "skill"]


def _canevas(racine: Path, projet: str) -> dict | None:
    import canevas
    return next((c for c in canevas.poses(racine) if c.get("projet") == projet and not c.get("skill")), None)


def etat(racine: Path) -> dict | None:
    """{projet, nom, etape, canevas, repere} ; None : le parcours ne concerne pas cet assistant (ou il l'a fait taire).
    `etape` : 1, 2, 3, ou 4 (fini : place à la suite). Ne lit que le disque, n'écrit rien."""
    import brief_accueil
    import perso
    d = _lire(racine)
    if d.get("tu"):
        return None
    rep = brief_accueil._reponses(racine)
    projets = brief_accueil._projets(racine, rep)
    if not projets or not rep:
        return None
    skills = _skills(racine)
    if not d.get("repris") and (any(str(e.get("depuis") or "") < DEPUIS for e in skills)
                                or not d and not brief_accueil.premier_matin(racine)):
        return None                                      # déjà au travail à sa façon : jamais relancé d'office
    p = next((x for x in projets if x.get("id") == d.get("projet")), projets[0])
    ident = str(p.get("id") or "")
    c = _canevas(racine, ident)
    if not d.get("compris"):
        n = 1
    elif not d.get("valide") or c is None:
        n = 2
    elif not any(perso.canevas_de(racine, e) == c["id"] for e in skills):
        n = 3
    else:
        n = 4
    return {"projet": ident, "nom": " ".join(str(p.get("nom") or ident).split()), "etape": n, "canevas": c, "repere": d,
            "skills": skills}


def commencer(racine: Path) -> dict | None:
    """L'état, et le projet verrouillé au premier passage."""
    e = etat(racine)
    if e and not e["repere"].get("projet"):
        e["repere"] = {"projet": e["projet"], "commence": date.today().isoformat()} | e["repere"]
        _ecrire(racine, e["repere"])
    return e


def reste(racine: Path, c: dict | None) -> list[str]:
    """Ce qui manque au canevas du projet pour être validé, en clair."""
    import canevas
    if c is None:
        return ["son canevas n'est pas encore posé (`canevas poser <nom-court> --dit <fichier>`)"]
    noms = {k: fr for k, fr, *_ in canevas.CASES}
    lignes = [(k, x) for k, v in c["cases"].items() for x in v]
    o = [f"case vide : « {noms[k]} »" for k in canevas.trous(c)] + canevas.manques(c)
    o += [f"proposition à trancher, « {noms[k]} » : {x['texte']}" for k, x in lignes
          if x.get("origine") == "proposition" and x.get("execute") != A_CREER]
    o += [f"à préciser, « {noms[k]} » : {x['texte']}" for k, x in lignes if x.get("origine") == "a_preciser"]
    if not any(str(x.get("execute") or "").startswith("skill:") for x in c["cases"].get("fais") or []):
        o.append(f"le premier skill n'est pas visible dans « {noms['fais']} » (une ligne `execute: {A_CREER}`)")
    if not c.get("intro"):
        o.append("pourquoi ce projet, en une phrase, ses mots (`intro`)")
    if not c.get("dimension"):
        o.append("`dimension: reference` (le premier canevas d'un projet est sa référence : ne le lui demande pas)")
    if not c["cases"].get("appui") and "appui" in c.get("sans_objet", []):
        o.append(f"« {noms['appui']} » : ce que le skill utilisera ou produira")
    return o


def compris(racine: Path, reponses: list[str]) -> str:
    e = commencer(racine)
    if e is None or e["etape"] != 1:
        raise Refus("rien à fermer ici : l'étape 1 est déjà passée, ou le parcours ne concerne pas cet assistant")
    import canevas
    if not any((racine / v).is_file() for v in (canevas.VUE, canevas.VUE_LIEN)):
        raise Refus("il n'a pas encore vu la page de son assistant : `canevas page --ouvrir`, donne-lui le lien, puis les deux questions")
    r = [x.strip().upper() for x in reponses]
    if len(r) != len(QUIZ) or any(x not in q[1] for x, q in zip(r, QUIZ)):
        raise Refus("deux réponses, A, B ou C : `premier-projet compris <A|B|C> <A|B|C>`")
    dits = [f"{i}. " + ("✅ " if x == bon else f"Pas tout à fait (la bonne : {bon}) : ") + pourquoi
            for i, (x, (_, _, bon, pourquoi)) in enumerate(zip(r, QUIZ), 1)]
    _ecrire(racine, e["repere"] | {"compris": date.today().isoformat(), "reponses": r})
    return "\n".join(["À lui dire, avec tes mots :", *dits, "✅ étape 1 sur 3 fermée. Enchaîne tout de suite sur son projet.", "",
                      consigne(racine)])


def valider(racine: Path) -> str:
    e = commencer(racine)
    if e is None or e["etape"] != 2:
        raise Refus("rien à valider ici : " + ("d'abord l'étape 1 (sa page, les deux questions)" if e and e["etape"] == 1
                                               else "le projet l'est déjà, ou le parcours ne concerne pas cet assistant"))
    if (manque := reste(racine, e["canevas"])):
        raise Refus("le projet n'est pas encore validable :\n  - " + "\n  - ".join(manque)
                    + "\n  En deux passes, une seule question chacune (skill `canevas`, § 0) ; une case qui ne le concerne pas se dit `sans_objet`")
    _ecrire(racine, e["repere"] | {"valide": date.today().isoformat(), "canevas": e["canevas"]["id"]})
    return (f"✅ étape 2 sur 3 fermée : le projet « {e['nom']} » est validé.\n\n" + consigne(racine))


def refuser_skill(racine: Path, chemin: str, canevas: str | None) -> str:
    """Pourquoi ce skill ne peut pas encore s'inscrire ; "" sinon. Seulement tant que le premier projet n'a pas le sien."""
    if "/skills/" not in f"/{chemin.strip().rstrip('/')}":
        return ""
    e = etat(racine)
    if e is None or e["etape"] == 4 or any(str(x["chemin"]).rstrip("/") == chemin.strip().rstrip("/") for x in e["skills"]):
        return ""
    if e["etape"] < 3:
        return (f"le premier skill naît de son projet : étape {e['etape']} sur 3 d'abord ({ETAPES[e['etape']]}). "
                "`premier-projet` donne le prochain geste ; ton fichier reste où il est, il servira à l'étape 3")
    if canevas != e["canevas"]["id"]:
        return f"le premier skill se greffe à son projet : ajoute `--canevas {e['canevas']['id']}`"
    return ""


def greffer(racine: Path, nom: str, ident: str) -> bool:
    """La ligne en attente du canevas prend le nom du skill qui vient de naître. Vrai si une ligne a changé."""
    import canevas
    import yaml
    p = canevas.maison.fichiers(racine).get(ident)
    if p is None:
        return False
    brut, change = yaml.safe_load(p.read_text(encoding="utf-8")), False
    for x in (brut.get("cases") or {}).get("fais") or []:
        if isinstance(x, dict) and x.get("execute") == A_CREER:
            x["execute"], change = f"skill:{nom}", True
            if x.get("origine") == "proposition":
                x["origine"] = "accepte"
            break
    if change:
        canevas.poser(racine, ident, brut, date.today())
    return change


def ligne(racine: Path) -> str:
    """La ligne en tête du premier matin ; "" quand le parcours est fini ou ne concerne pas cet assistant."""
    e = etat(racine)
    if e is None or e["etape"] == 4:
        return ""
    quoi = {1: f"on regarde d'abord la page de ton assistant, puis ton projet « {e['nom']} » case par case, puis on construit "
               "ensemble le savoir-faire qui lui appartient",
            2: f"on finit ton projet « {e['nom']} » sur sa page, puis on construit ensemble le savoir-faire qui lui appartient",
            3: f"ton projet « {e['nom']} » est validé : on construit ensemble le savoir-faire qui l'attend dans « Ce que je fais »"}
    return f"🧭 AVANT TON PREMIER MATIN (30 à 45 min) · étape {e['etape']} sur 3 : {quoi[e['etape']]}"


def en_place(racine: Path) -> dict | None:
    """{nom, skill} quand le premier projet et son skill sont en place ; None sinon."""
    import perso
    e = etat(racine)
    if e is None or e["etape"] != 4:
        return None
    s = next(x for x in e["skills"] if perso.canevas_de(racine, x) == e["canevas"]["id"])
    return {"nom": e["nom"], "skill": Path(str(s["chemin"]).rstrip("/")).name}


def consigne(racine: Path) -> str:
    """Ce que la session fait maintenant, dit par solo à chaque ouverture ; "" : rien à relancer."""
    e = commencer(racine)
    if e is None:
        return ""
    import brief_accueil
    import instance
    cli, n = instance.cli(), e["etape"]
    if n == 4:
        if len(e["skills"]) > 1:
            return ""
        rep = brief_accueil._reponses(racine)
        une = brief_accueil._une_ligne
        autres = [une(p.get("nom") or p.get("id")) for p in brief_accueil._projets(racine, rep) if p.get("id") != e["projet"]]
        dits = [x for x in (f"ce qu'il attend de toi : « {une(rep['raison'])} »" if rep.get("raison") else "",
                            f"ses autres projets : {', '.join(autres[:4])}" if autres else "",
                            f"ce qu'il propose : « {une(rep['offre'])} »" if rep.get("offre") else "") if x]
        return "\n".join([
            f"🌿 LA SUITE — le premier projet (« {e['nom']} ») et son premier skill sont en place. Sois proactif, une chose à la fois :",
            f"- Dernière décision enregistrée : le projet validé{' le ' + e['repere']['valide'] if e['repere'].get('valide') else ''} ({REPERE}), son skill inscrit (config/perso.yml).",
            "- S'il n'a pas encore essayé ce skill sur un vrai document (`journal/commandes.md` le dit), c'est le premier geste à proposer.",
            "- Puis sa première vraie routine du matin (/morning-routine), qui part de ce projet et de ce skill.",
            "- Ensuite, propose UN deuxième savoir-faire (skill, commande ou agent), celui qui sert le plus ce projet ou ce qu'il a "
            "déjà dit : trouver ses clients ou faire connaître son travail, ses contenus, sa compta pro ou perso… Dis pourquoi "
            "celui-là, en une phrase ; un seul à la fois ; « plus tard » est une réponse.",
            *(["- Ce qu'il a dit à l'installation — " + " · ".join(dits)] if dits else []),
            f"- Un nouveau projet suit le même chemin : sa page, ses cases, puis son skill. Il ne veut plus de cette ligne : `{cli} premier-projet taire`."])
    tete = [f"🔒 PREMIER PROJET — étape {n} sur 3 : {ETAPES[n]} (projet : « {e['nom']} »).",
            "- C'est toi qui mènes : après avoir répondu à son message, tu proposes ce geste toi-même, à chaque réponse, tant que "
            "l'étape n'est pas fermée. Aucun skill avant l'étape 3 (l'inscription est refusée). Méthode : skill `canevas`, § 0."]
    if n > 1:
        tete.append(f"- Dernière décision enregistrée ({REPERE}) : " + (
            f"le projet validé le {e['repere']['valide']}" if n > 2 else f"la page de l'assistant comprise le {e['repere']['compris']}") + ".")
    if n == 1:
        return "\n".join(tete + [
            *([] if e["canevas"] else ["- D'abord, sans rien lui demander : pose la première vue de son projet (skill `canevas`, § 0, « L'ébauche »), pour "
                                       "que la page montre les deux : celle de l'assistant et la sienne."]),
            f"- Maintenant : `{cli} canevas page --ouvrir` (sous l'outil de pages : `--lien`), donne-lui LE LIEN, et fais-lui "
            "découvrir la page « Maîtriser mon assistant », ses neuf cases, en mots simples.",
            f"- Puis les deux petites questions (`{cli} premier-projet quiz`), une à une, et `{cli} premier-projet compris <A|B|C> <A|B|C>`."])
    if n == 2:
        manque = reste(racine, e["canevas"])
        return "\n".join(tete + [
            "- Maintenant : présente une PREMIÈRE VUE de son projet, déjà remplie avec ses réponses d'installation "
            "(`00-boussole/reponses-installation.yml`) : ses mots, et tes propositions marquées. Jamais une page vide, jamais neuf questions.",
            f"- Le premier skill y est déjà, dans « Ce que je fais », en attente (`execute: {A_CREER}`), avec ce qu'il utilisera ou "
            "produira dans « Ce sur quoi je m'appuie ». Dis-le : c'est une vision, on le créera ensemble après.",
            "- Reste : " + " ; ".join(manque[:6]) + (f" ; et {len(manque) - 6} autre(s)" if len(manque) > 6 else "") if manque else
            "- Tout est rempli : demande-lui « on valide ce projet ? ».",
            f"- Sur son oui : `{cli} premier-projet valider`."])
    return "\n".join(tete + [
        f"- Maintenant : écrivez ensemble le skill en attente dans « Ce que je fais » (skill `canevas`, §§ 3 et 4), puis "
        f"`{cli} perso inscrire .claude/skills/<nom> --canevas {e['canevas']['id']} --quoi \"…\" --pourquoi \"…\"` : il se greffe au projet.",
        "- Remontre alors sa page : la ligne porte le nom du skill. Puis essayez-le tout de suite, une fois, sur un vrai document à "
        "lui : c'est ce qu'il est venu chercher. La première séance peut s'arrêter là."])


def quiz() -> str:
    return "\n\n".join(f"{i}. {q}\n" + "\n".join(f"   {k} · {v}" for k, v in choix.items())
                       for i, (q, choix, *_) in enumerate(QUIZ, 1))


def main(argv: list[str]) -> int:
    import instance
    racine = Path(os.environ["SOLO_DONNEES"]).resolve() if os.environ.get("SOLO_DONNEES") else instance.racine()
    geste = argv[0] if argv else ""
    try:
        if geste == "quiz":
            print(quiz())
        elif geste == "compris":
            print(compris(racine, argv[1:]))
        elif geste == "valider":
            print(valider(racine))
        elif geste == "reprendre":
            d = {k: v for k, v in _lire(racine).items() if k != "tu"}
            _ecrire(racine, d | {"repris": True, "commence": d.get("commence") or date.today().isoformat()})
            print(consigne(racine) or "Rien à reprendre : aucun projet dit à l'installation (/focus-board).")
        elif geste == "taire":
            _ecrire(racine, _lire(racine) | {"tu": date.today().isoformat()})
            print("✅ c'est noté : plus de relance ni de verrou sur le premier projet (`premier-projet reprendre` pour y revenir)")
        elif not geste:
            print(consigne(racine) or "Rien en attente : le premier projet et son skill sont en place, ou ce parcours ne concerne pas cet assistant.")
        else:
            raise Refus("premier-projet : rien, quiz, compris, valider, reprendre ou taire")
    except Refus as x:
        print(f"⛔ {x}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
