#!/usr/bin/env python3
"""Hook PreToolUse — verrou d'envoi des navigateurs (migration Phase 4, spec 01-hooks-et-done.md §1, reporté de la Phase 2).

L'utilisateur clique toujours le bouton final. Branché sur les outils qui agissent dans une page (Chrome de l'utilisateur et
Playwright) ; refuse un clic, une touche, un champ ou un script dont la description ou la cible dit un envoi :
Envoyer, Send, Submit, Soumettre, Publier, Poster, Postuler, Apply, Candidater, Se connecter, Inviter, Confirmer
l'envoi (le nom de droit « Sending access » n'en est pas un, C-086 A).
Refuse aussi les raccourcis d'envoi (cmd/ctrl + Entrée) et tout `.submit()` ou `requestSubmit()` en script.

Ce qu'il lit : `action_summary` (Chrome, posé sur chaque clic, touche et saisie), `element` et `target` (Playwright),
le code des scripts. Limite : un clic Chrome sans `action_summary` n'est jugé que s'il est une touche ; il passe
avec une trace au journal. « Post » seul n'est pas un mot d'envoi (lire un post LinkedIn) ; « Envoyés » non plus.
Fail closed : une entrée illisible est refusée. Journal des refus : `journal/verrou-envoi.log`.
Python 3.9 sans dépendance (lu par le python système).
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

RACINE = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())   # les données de la session, jamais le moteur
JOURNAL = Path(os.environ.get("VERROU_ENVOI_JOURNAL") or RACINE / "journal/verrou-envoi.log")   # tests : ailleurs
ENVOI = re.compile(
    r"\b(envoy(?:er|ez)|envoie|envoi|send|sends|sending|submit|submits|soumettre|soumet|publier|publie|publish|poster|"
    r"postuler|apply|candidater|se connecter|connect|inviter|invite|invitation|confirmer l['’]envoi)\b", re.I)
RACCOURCI = re.compile(r"\b(cmd|ctrl|control|meta|controlormeta|command)\s*\+\s*(enter|return)\b", re.I)
SCRIPT_SOUMET = re.compile(r"\.(submit|requestSubmit)\s*\(", re.I)
SCRIPT_AGIT = re.compile(r"\.(click|press|dispatchEvent|tap)\s*\(", re.I)
CLICS_CHROME = {"left_click", "right_click", "double_click", "triple_click", "left_click_drag", "key", "type"}


def _texte(*morceaux):
    return " · ".join(str(m) for m in morceaux if m not in (None, ""))


def decider(outil, args):
    """Rend None (laisser passer) ou la raison du refus."""
    nom = outil.split("__")[-1]
    if outil.startswith("mcp__claude-in-chrome__"):
        if nom == "browser_batch":
            for i, item in enumerate(args.get("actions") or []):
                r = decider("mcp__claude-in-chrome__" + str(item.get("name", "")), item.get("input") or {})
                if r:
                    return f"action {i + 1} du lot : {r}"
            return None
        if nom == "computer":
            action = args.get("action")
            if action == "key" and RACCOURCI.search(str(args.get("text", ""))):
                return f"raccourci d'envoi « {args.get('text')} »"
            if action in CLICS_CHROME:
                return _juger(_texte(args.get("action_summary")))
            return None
        if nom == "form_input":
            return _juger(_texte(args.get("action_summary")))
        if nom == "javascript_tool":
            return _juger_script(str(args.get("text", "")))
        return None
    if outil.startswith("mcp__playwright__"):
        if nom == "browser_press_key":
            k = str(args.get("key", ""))
            return f"raccourci d'envoi « {k} »" if RACCOURCI.search(k) else None
        if nom in ("browser_click", "browser_hover", "browser_select_option", "browser_drag"):
            return _juger(_texte(args.get("element"), args.get("target"))) if nom != "browser_hover" else None
        if nom == "browser_type":
            return _juger(_texte(args.get("element"), args.get("target")))
        if nom == "browser_fill_form":
            for f in args.get("fields") or []:
                if r := _juger(_texte(f.get("element"), f.get("name"), f.get("target"))):
                    return r
            return None
        if nom == "browser_evaluate":
            return _juger_script(_texte(args.get("function"), args.get("element"), args.get("target")))
        if nom == "browser_run_code_unsafe":
            if args.get("filename"):
                return "script lu dans un fichier : contenu non vérifiable, refusé par prudence"
            return _juger_script(str(args.get("code", "")))
    return None


NEGATION = re.compile(r"(without|sans|not|ne pas|jamais)\s+$", re.I)


# C-086 A (20/12/2026, GO du fondateur) : le NOM d'un droit, choisi à la création d'une clé d'API (« Sending
# access »), n'est pas un geste d'envoi. Exception étroite : « sending access » seul ; « Send access », « Sending access
# request », « … link », « … invitation » restent des envois.
DROIT = re.compile(r"sending\s+access\b(?!\s+(request|link|invite|invitation)s?\b)", re.I)


def _juger(texte):
    for m in ENVOI.finditer(texte):
        if DROIT.match(texte, m.start()):
            continue
        if not NEGATION.search(texte[max(0, m.start() - 12):m.start()]):   # « without sending », « sans envoyer »
            return f"geste d'envoi « {m.group(0)} » dans « {texte[:120]} »"
    return None


def _juger_script(code):
    if SCRIPT_SOUMET.search(code):
        return "script qui soumet un formulaire"
    if SCRIPT_AGIT.search(code) and (m := ENVOI.search(code)):
        return f"script qui clique un élément d'envoi « {m.group(0)} »"
    return None


def journaliser(outil, raison):
    try:
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} · {outil} · {raison}\n")
    except OSError:
        pass


def main():
    outil = "?"
    try:
        entree = json.load(sys.stdin)
        outil = entree.get("tool_name", "")
        raison = decider(outil, entree.get("tool_input") or {})
    except Exception as e:  # fail closed
        raison = f"verrou d'envoi illisible ({type(e).__name__}) : geste refusé par prudence"
    if raison:
        journaliser(outil, raison)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": "VERROU_ENVOI · " + raison +
                                                 " · l'utilisateur clique toujours le bouton final."}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
