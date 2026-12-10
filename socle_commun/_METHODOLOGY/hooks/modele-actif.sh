#!/usr/bin/env bash
# modele-actif.sh — quel modèle a répondu en dernier dans cette session, et ce tour a-t-il commité ?
#
# Usage : modele-actif.sh <transcript.jsonl>
# Sortie : UNE ligne `modele=<famille> commit=<0|1>` — famille ∈ fable | opus | sonnet | haiku | inconnu.
#
# POURQUOI (2026-10-06) : la règle « session en Fable et partie critique commitée → propose /model opus »
# (SHERPA.md, 03/10) n'était tenue par rien — aucun hook ne connaissait le modèle actif. Or il se LIT :
# chaque ligne `type=="assistant"` du transcript porte `.message.model` (claude-fable-5-1,
# claude-opus-5-5…), celui qui a réellement répondu — y compris quand le garde-fou de Fable a rebasculé
# la session en silence (20_CHOIX §7b). Même lecture du transcript que permission-mode-gate.sh.
#
# Le « tour » = tout ce qui suit le dernier message HUMAIN (un `user` dont le contenu n'est pas un
# tool_result). `commit=1` si un appel Bash de ce tour lance `git … commit` (hors --dry-run).
# Le fil des sous-agents (`isSidechain`) est ignoré : c'est le modèle de la session qui compte.
# Fail-open : fichier absent ou illisible → `modele=inconnu commit=0`.
set -u
T="${1:-}"
if [ -z "$T" ] || [ ! -r "$T" ] || ! command -v jq >/dev/null 2>&1; then echo "modele=inconnu commit=0"; exit 0; fi

# ── Branche CODEX (2026-10-09, lot 3 du chantier « harnais agnostique ») ─────────────────────────
# Le transcript Codex est un ROLLOUT (format mesuré sur codex-cli 0.154.0, `hooks/transcript-format.sh`) :
# le tour humain = `event_msg` de type `user_message` · le modèle ET l'effort = le dernier `turn_context`
# · un appel shell = `response_item` de type `custom_tool_call` dont l'`input` porte `exec_command({cmd:…})`.
# Sortie : `modele=<nom brut Codex> effort=<effort> commit=<0|1>` — le nom brut, jamais une famille
# devinée : la traduction en rang vit dans harness/rangs.tsv (lot 5), remplie par mesure.
# ⚠️ `commit=1` dit qu'un `git commit` a été APPELÉ, pas qu'il a réussi — même limite que la branche
# Claude ci-dessous (défaut P2 du journal) : aucune forme de sortie d'un commit raté n'a été mesurée
# sous Codex, on ne l'invente pas. La preuve d'un commit réussi reste `git` lui-même (relais, lot 6).
# La branche Claude ci-dessous est INCHANGÉE à l'octet (oracle du lot 1).
. "$(dirname "$0")/transcript-format.sh" 2>/dev/null || true
if [ "$(tf_format "$T" 2>/dev/null || echo inconnu)" = codex ]; then
  tail -n 4000 "$T" 2>/dev/null | jq -rc '
    if .type == "event_msg" and .payload.type == "user_message" then "H"
    elif .type == "turn_context" then "M " + (.payload.model // "") + " " + (.payload.effort // "")
    elif .type == "response_item" and .payload.type == "custom_tool_call" then
      "C " + ((.payload.input // "") | tostring | gsub("\n"; " "))
    else empty end' 2>/dev/null \
  | awk '
    /^H$/ { commit = 0; next }
    /^M / { split(substr($0, 3), mm, " "); if (mm[1] != "") { modele = mm[1]; effort = mm[2] } next }
    /^C / { if ($0 ~ /git( +-C +[^ ]+)? +commit/ && $0 !~ /--dry-run/) commit = 1; next }
    END { printf "modele=%s effort=%s commit=%d\n", (modele == "" ? "inconnu" : modele), (effort == "" ? "inconnu" : effort), commit + 0 }'
  exit 0
fi

# Les 4000 dernières lignes suffisent : un tour plus long que ça n'existe pas, et un transcript de
# plusieurs Mo ne doit pas ralentir chaque fin de réponse.
tail -n 4000 "$T" 2>/dev/null | jq -rc '
  select(.isSidechain != true)
  | if .type == "user" then
      (if (.message.content | type) == "string" then "H"
       elif ([.message.content[]? | select(.type == "tool_result")] | length) > 0 then empty
       else "H" end)
    elif .type == "assistant" then
      ("M " + (.message.model // "")),
      (.message.content[]? | select(.type == "tool_use" and .name == "Bash") | "C " + ((.input.command // "") | gsub("\n"; " ")))
    else empty end' 2>/dev/null \
| awk '
  /^H$/ { commit = 0; next }
  /^M / { m = substr($0, 3); if (m != "" && m !~ /synthetic/) modele = m; next }
  /^C / { if ($0 ~ /git( +-C +[^ ]+)? +commit/ && $0 !~ /--dry-run/) commit = 1; next }
  END {
    f = "inconnu"
    if (modele ~ /fable/) f = "fable"; else if (modele ~ /opus/) f = "opus"
    else if (modele ~ /sonnet/) f = "sonnet"; else if (modele ~ /haiku/) f = "haiku"
    printf "modele=%s commit=%d\n", f, commit + 0
  }'
