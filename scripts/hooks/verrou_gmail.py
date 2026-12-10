#!/usr/bin/env python3
"""Hook PreToolUse — verrou du MCP Gmail `workspace-mcp` (migration Phase 2, spec 01-hooks-et-done.md §1).

Branché sur le matcher `mcp__workspace-mcp__.*` (câblage dans .claude/settings.json à l'installation du serveur).
Refuse :
- tout outil d'envoi, de transfert, de suppression, de corbeille, de spam, de filtre, de désinscription ;
- tout outil qui écrit dans l'agenda (`manage_event`, `manage_out_of_office`, `manage_focus_time`, `create_calendar`) :
  l'agenda se lit (`list_calendars`, `get_events`, `query_freebusy`), il ne s'écrit jamais par Claude ;
- `manage_gmail_label` en `delete` ; toute pose de `TRASH` ou `SPAM` par les outils d'étiquettes ;
- toute pose de l'étoile native de Gmail (`STARRED`) : dans solo, ⭐ est l'étiquette `a_traiter` de config/tri.yml
  (C-022, 02/12/2026 : une session a posé l'étoile sur deux fils, à corriger à la main) ;
- un brouillon qui transfère (`forward_message_id`) ou dont `from_email` n'est pas une adresse d'envoi du compte ;
- tout appel sans `user_google_email`, ou avec une adresse absente de config/comptes.yml (pas de compte implicite).
La corbeille et les filtres de /menage passeront par une exception datée, écrite quand /menage existera.

Sous Codex (19/11/2026), le même verrou garde aussi le connecteur NATIF de Codex (`mcp__codex_apps__gmail_*`,
`mcp__codex_apps__google_calendar_*`) : mesuré ce jour-là, une session d'instance l'a utilisé 22 fois sans aucune
garde. Gmail : mêmes mots interdits, ni TRASH ni SPAM posés ; Agenda : lecture seule (search, list, read, get).
Ce connecteur ne nomme pas la boîte : pas de contrôle de compte pour lui.
Fail closed : une entrée illisible est refusée. Python 3.9 sans dépendance (lu par le python système).
"""
import json
import os
import re
import sys
from pathlib import Path

RACINE = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())   # les données de la session, jamais le moteur
PREFIXE = "mcp__workspace-mcp__"
PREFIXE_CODEX = "mcp__codex_apps__"
AGENDA_LECTURE = re.compile(r"^google_calendar_(search|list|read|get|batch_read|find|query)")
MOTS_INTERDITS = ("send", "reply", "forward", "delete", "trash", "spam", "filter", "unsubscribe",
                  # agenda en lecture seule (Phase 5, Q1 A du 28/10) : aucun événement créé, modifié, supprimé ni répondu
                  "manage_event", "manage_out_of_office", "manage_focus_time", "create_calendar", "rsvp")
LIBELLES_INTERDITS = {"TRASH", "SPAM"}
ETOILE = ("STARRED : l'étoile native de Gmail n'est pas la ⭐ de solo. La ⭐ est l'étiquette `a_traiter` de "
          "config/tri.yml (son id y est écrit) : pose celle-là. L'étoile Gmail, l'utilisateur la met lui-même s'il la veut.")


def comptes(chemin=RACINE / "config/comptes.yml"):
    """Lecture minimale sans PyYAML : {adresse du compte: adresses « envoyer en tant que » de CE compte}."""
    table, courant = {}, None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s{4}adresse:\s*([^\s#]+)", ligne)
        if m:
            courant = m.group(1).lower()
            table[courant] = set()
        m = re.match(r"^\s{4}envoyer_en_tant_que:\s*\[([^\]]*)\]", ligne)
        if m and courant:
            table[courant].update(a.strip().lower() for a in m.group(1).split(",") if a.strip())
    return table


def decider_codex(nom, args):
    """Le connecteur natif de Codex : rend None ou la raison du refus."""
    if nom.startswith("google_calendar_"):
        if AGENDA_LECTURE.match(nom):
            return None
        return f"{nom} est interdit : l'agenda se lit, il ne s'écrit jamais par l'assistant (ni créé, ni modifié, ni supprimé, ni répondu)."
    if not nom.startswith("gmail_"):
        return None
    if any(mot in nom for mot in MOTS_INTERDITS):
        return f"{nom} est interdit : rien ne s'envoie, ne se transfère, ne se supprime ni ne se filtre par l'assistant (l'utilisateur clique)."
    poses = {str(x).upper() for k in ("add_labels", "add_label_ids", "add_label_names") for x in (args.get(k) or [])}
    if poses & LIBELLES_INTERDITS:
        return f"pose de {sorted(poses & LIBELLES_INTERDITS)} interdite : ni corbeille ni spam hors /menage validé."
    if "STARRED" in poses:
        return ETOILE
    return None


def decider(entree, table):
    """Rend None (laisser passer) ou la raison du refus."""
    outil = entree.get("tool_name", "")
    if outil.startswith(PREFIXE_CODEX):
        return decider_codex(outil[len(PREFIXE_CODEX):], entree.get("tool_input") or {})
    if not outil.startswith(PREFIXE):
        return None
    nom = outil[len(PREFIXE):]
    args = entree.get("tool_input") or {}
    if any(mot in nom for mot in MOTS_INTERDITS):
        return f"{nom} est interdit : rien ne s'envoie, ne se transfère, ne se supprime ni ne se filtre par Claude (l'utilisateur clique)."
    courriel = str(args.get("user_google_email", "")).strip().lower()
    if not courriel:
        return f"{nom} sans user_google_email : pas de compte implicite, nommer la boîte (config/comptes.yml)."
    if courriel not in table:
        return f"{nom} sur {courriel} : boîte inconnue de config/comptes.yml."
    if nom == "manage_gmail_label" and str(args.get("action", "")).lower() == "delete":
        return "suppression de libellé interdite (GO de l'utilisateur sur ce geste précis, à la main)."
    if nom in ("modify_gmail_message_labels", "batch_modify_gmail_message_labels"):
        poses = {str(x).upper() for x in (args.get("add_label_ids") or [])}
        if poses & LIBELLES_INTERDITS:
            return f"pose de {sorted(poses & LIBELLES_INTERDITS)} interdite : ni corbeille ni spam hors /menage validé."
        if "STARRED" in poses:
            return ETOILE
    if nom == "draft_gmail_message":
        if args.get("forward_message_id"):
            return "brouillon de transfert interdit : on ne transfère pas un mail."
        de = str(args.get("from_email") or "").strip().lower()
        if de and de not in table[courriel]:
            return f"expéditeur {de} non autorisé pour {courriel} (config/comptes.yml § envoyer_en_tant_que)."
    return None


def main():
    try:
        entree = json.load(sys.stdin)
        natif = str(entree.get("tool_name", "")).startswith(PREFIXE_CODEX)   # sans compte nommé : la table est inutile
        raison = decider(entree, {} if natif else comptes())
    except Exception as e:  # fail closed
        raison = f"verrou Gmail illisible ({type(e).__name__}) : appel refusé par prudence."
    if raison:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": "VERROU_GMAIL · " + raison}},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
