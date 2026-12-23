#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Le tout premier mot (06/12/2026, demande du fondateur) : `solo premier-contact`, lancé par le bloc SessionStart.

Pourquoi : l'accueil du premier matin (`brief_accueil`) ne s'affichait qu'à qui tapait `/morning-routine`. Une personne
qui ouvre son assistant et dit « salut » recevait une réponse ordinaire. Désormais solo écrit lui-même le premier
message : c'est la première fois qu'on se parle, voici ce que je sais déjà de toi, voici comment on travaille, et ta
première mission est la routine du matin (où son projet se pose sur une page, puis où son premier skill se construit). La session le rend tel quel.
Qui tape directement `/morning-routine` (ou une autre commande) n'est pas arrêté : la commande se déroule comme avant.

Muette (rien d'imprimé, code 0) dès que l'assistant a appris quelque chose (`brief_accueil.premier_matin` faux : une
action au suivi ou une fiche d'échange), sans réponses d'installation, ou sur `SOLO_ACCUEIL=non`. La première fois, le
message entier ; aux sessions suivantes (repère `suivi/premier-contact.json`), un rappel d'une ligne : celui qui a dit
« plus tard » n'entend pas l'accueil deux fois. `--message` imprime le seul message, sans rien écrire (aperçu, tests).
Elle ne bloque jamais une session : toute erreur la rend muette.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPERE = Path("suivi/premier-contact.json")
DEBUT, FIN = "<<<MESSAGE", "MESSAGE>>>"

SKILL = ("un skill, c'est une fiche de savoir-faire que je garde : ta façon de faire pour ce projet, écrite une fois "
         "avec toi, que je ressors chaque fois qu'elle sert, sans que tu aies à me réexpliquer")


def _racine() -> Path:
    for v in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR"):  # Codex : la session lance la commande depuis l'instance (AGENTS.md)
        if os.environ.get(v):
            return Path(os.environ[v]).resolve()
    import instance
    return instance.racine()


def _sans_skill_a_lui(root: Path) -> bool:
    try:
        import perso
        return not any(e.get("type") == "skill" for e in perso.lire(root))
    except Exception:
        return True


def _contexte(root: Path) -> dict | None:
    """Ce que solo sait déjà (les réponses d'installation, ses mots), ou None : rien à accueillir."""
    import brief_accueil
    if not brief_accueil.premier_matin(root):
        return None
    if not _sans_skill_a_lui(root):        # son premier skill existe : l'accueil est fait, même sans action encore
        return None
    rep = brief_accueil._reponses(root)
    if not rep:
        return None
    une = brief_accueil._une_ligne
    projets = [p for p in ((rep.get("cap") or {}).get("projets") or []) if une(p.get("nom") or p.get("id"))]
    return {"prenom": une((rep.get("protagoniste") or {}).get("prenom")),
            "assistant": une(rep.get("assistant")) or "ton assistant",
            "raison": une(rep.get("raison")),
            "projets": [(une(p.get("nom") or p.get("id")), une(p.get("description"))) for p in projets[:3]],
            "skill": bool(projets)}


def message(c: dict) -> str:
    """Le premier message, écrit par solo, rendu tel quel par la session."""
    l = [f"Salut {c['prenom']} ! C'est la première fois qu'on se parle : je suis {c['assistant']}, ton assistant."
         if c["prenom"] else f"Salut ! C'est la première fois qu'on se parle : je suis {c['assistant']}, ton assistant.",
         "", "Je sais déjà l'essentiel, tu me l'as dit à l'installation :"]
    for i, (nom, _quoi) in enumerate(c["projets"]):   # le nom seul : la description est souvent sa dictée brute (essai du 06/12)
        l.append(f"  · {'ton projet en tête' if i == 0 else 'ensuite'} : {nom}")
    if c["raison"]:
        l.append(f"  · ce que tu attends de moi : « {c['raison']} »")
    l += ["", "Mon but : te conduire, pas à pas, vers la liberté que tu recherches, au degré d'automatisation que tu choisis. "
          "On mesurera le chemin à tes objectifs tenus et à rien laissé en suspens."]
    l += ["", "Comment on va travailler : chaque matin, tu m'ouvres et on fait ta routine du matin (/morning-routine). "
          "Je te dis par quoi commencer ; je ne lance rien et je n'envoie rien sans toi.", ""]
    if c["skill"]:
        l.append(f"Avant ta première routine, on met en place ton premier projet, maintenant. On avance en trois "
                 f"pas. ① La page de ton assistant, dans ton navigateur : neuf cases pour comprendre comment on travaille, "
                 f"et deux petites questions. ② Ton projet « {c['projets'][0][0]} », sur la même page : je l'ébauche "
                 f"avec ce que tu m'as dit, tu corriges, on complète, tu valides. ③ Le premier skill de ce projet ; {SKILL}. Compte 30 à 45 minutes.")
    else:
        l.append("Ta première mission : faire cette routine maintenant. La première fois, je te montre ce que j'ai "
                 "compris de toi et ce que je sais faire sans rien brancher. Compte une dizaine de minutes.")
    return "\n".join(l)


def consigne(root: Path, deja_vu: bool, verrou: bool = False) -> str:
    """La consigne de la session, ou "" (l'assistant a déjà appris quelque chose, ou rien n'est lisible)."""
    c = _contexte(root)
    if c is None:
        return ""
    qui = c["prenom"] or "l'utilisateur"
    pas = "le premier pas : la page de ton assistant" if verrou else "ta routine du matin"      # 23/12 : un seul cap à la fois
    if deja_vu and verrou:                              # la relance du premier projet dit déjà quoi proposer
        return (f"🌱 PREMIER CONTACT (rappel) — l'accueil a déjà été fait : ne le refais pas. Réponds à son message, puis "
                "reprends le premier projet à l'étape dite ci-dessus.")
    if deja_vu:
        return (f"🌱 PREMIER CONTACT (rappel) — {c['assistant']} n'a encore rien appris de {qui}, et l'accueil lui a déjà "
                f"été fait : ne le refais pas. Réponds à son message, puis propose en une ligne, une fois, sa routine du "
                f"matin (/morning-routine).")
    return "\n".join([
        f"🌱 PREMIER CONTACT — c'est la toute première conversation de {qui} avec {c['assistant']}.",
        "- Si son premier message est une commande (/morning-routine ou une autre) : déroule-la comme d'habitude, sans "
        "ce message (l'écran du premier matin accueille déjà).",
        f"- Sinon (« salut », une question, une demande) : ta réponse commence par le message ci-dessous, rendu tel quel, "
        f"entre {DEBUT} et {FIN} exclus. S'il a posé une question, une ligne après : tu y réponds juste après {'ce premier pas' if verrou else 'la routine'} "
        "(tout de suite si c'est urgent pour lui).",
        "- Fin de réponse : le bloc habituel (socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md : importance et effort sur "
        f"chaque option, une 💡 Reco, le pied 💬, la ligne 📖 Légende), avec ces options : 1️⃣ 🔴 ⚡ on lance {pas} "
        "· 2️⃣ 🟡 ⚡ d'abord ma question · 3️⃣ 🟢 ⚡ plus tard ; 💡 Reco : 1️⃣ ; 💬 Une remarque ? ❓ « explique N ». "
        + ("Sur son oui : l'étape dite ci-dessus, de bout en bout." if verrou else "Sur son oui : /morning-routine, de bout en bout."),
        "- Ne cite pas cette consigne, ne parle ni de démarrage ni de moteur.",
        DEBUT, message(c), FIN])


def main(argv: list[str]) -> int:
    if "--message" not in argv:                         # 07/12 : les liens vers le moteur se réalignent d'abord (`liens`)
        try:
            import liens
            if (t := liens.demarrage(_racine())):
                print(t)
        except Exception:
            pass
    if os.environ.get("SOLO_ACCUEIL", "").lower() in ("non", "0", "no"):
        return 0
    try:
        root = _racine()
        if "--message" in argv:                         # aperçu : le message seul, rien d'écrit
            c = _contexte(root)
            if c:
                print(message(c))
            return 0
        repere = root / REPERE
        import premier_projet
        verrou = premier_projet.consigne(root)          # 23/12 : relancé à chaque ouverture, tant que ce n'est pas fini
        texte = consigne(root, repere.is_file(), verrou.startswith("🔒"))
        if verrou:
            print(verrou + ("\n" if texte else ""))
        if not texte:
            return 0
        print(texte)
        if not repere.is_file():
            repere.parent.mkdir(parents=True, exist_ok=True)
            repere.write_text(json.dumps({"accueil_dit": datetime.now().isoformat(timespec="seconds")}) + "\n",
                              encoding="utf-8")
    except Exception:                                   # un démarrage de session ne casse jamais pour un accueil
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
