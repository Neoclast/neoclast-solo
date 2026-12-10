# transcript-format.sh — quel harnais parle, et quel format a son transcript ? (SOURCÉ, jamais exécuté seul)
#
# POURQUOI (2026-10-09, lot 3 du chantier « harnais agnostique ») : trois gates lisent le transcript de la
# session (`transcript_path` du stdin). Sous Claude Code c'est un JSONL `type ∈ user·assistant·summary`,
# `message.content[]`. Sous Codex c'est un ROLLOUT `~/.codex/sessions/…/rollout-*.jsonl`,
# `type ∈ session_meta·turn_context·event_msg·response_item·token_usage_record…`, `payload` imbriqué.
# Un `jq` écrit pour l'un ne trouve RIEN dans l'autre — et « rien trouvé » se lisait comme « rien n'est
# armé » : faux blocage mesuré (80 des 142 messages Codex capturés portaient un `🥾 RAS`).
#
# Règle : un transcript ABSENT, ILLISIBLE ou d'un format INCONNU n'est JAMAIS une preuve — ni de
# conformité, ni de faute. Chaque appelant traite `inconnu` comme « je ne peux pas observer ».
# Le parsing est isolé PAR FORMAT (et daté : formes mesurées sur claude 2.1.295 et codex-cli 0.154.0,
# 2026-10-09) ; une version qui change le format rend `inconnu`, elle ne fait pas mentir un gate.
#
# API (toutes fail-open, exit 0 toujours, jq requis) :
#   tf_format  <chemin>      → claude | codex | inconnu      (lit la 1ʳᵉ ligne JSON du fichier)
#   tf_harnais <stdin json>  → claude | codex                (quel harnais a envoyé ce payload)
#   tf_modele  <stdin json>  → le `.model` du payload, vide sinon (Codex le porte à chaque hook ; Claude non)
#   tf_contexte <chemin>     → « <tokens> [<fenêtre>] » : la taille du contexte au DERNIER appel du fil principal ;
#                              RIEN = mesure indisponible (jamais 0) — C-024, 20/10

tf_format() { # tf_format <chemin>
  local f="${1:-}" t
  [ -n "$f" ] && [ -r "$f" ] && command -v jq >/dev/null 2>&1 || { echo inconnu; return 0; }
  t="$(head -1 "$f" 2>/dev/null | jq -r '.type // ""' 2>/dev/null || true)"
  case "$t" in
    # Mesuré le 2026-10-09 sur 266 transcripts Claude réels : la 1ʳᵉ ligne est `mode` (199), `last-prompt` (56),
    # `queue-operation` (8), `ai-title` (2), `assistant` (1) — rarement `user`. Liste ouverte : un type Claude neuf
    # rend `inconnu`, et les gates gardent alors leur chemin d'ORIGINE (jamais un fail-open « Codex »).
    user|assistant|summary|system|mode|last-prompt|queue-operation|ai-title|file-history-snapshot|permission-mode) echo claude ;;
    session_meta|turn_context|event_msg|response_item) echo codex ;;
    *) echo inconnu ;;
  esac
}

# Discriminant : le CHEMIN du transcript d'abord (un rollout Codex vit sous `…/sessions/…/rollout-*.jsonl`,
# forme mesurée sur 142 payloads) ; à défaut, la SIGNATURE du payload Codex mesurée (`turn_id` + `model`
# présents, `prompt_id` absent — Claude Code n'envoie pas `model`). Au moindre doute : claude (le harnais
# de référence, celui que l'oracle protège).
tf_harnais() { # tf_harnais <stdin json>
  local in="${1:-}"
  [ -n "$in" ] && command -v jq >/dev/null 2>&1 || { echo claude; return 0; }
  printf '%s' "$in" | jq -e '
      ((.transcript_path // "") | test("/sessions/.*rollout-[^/]*\\.jsonl$"))
      or (has("turn_id") and has("model") and (has("prompt_id") | not))' >/dev/null 2>&1 \
    && echo codex || echo claude
}

tf_modele() { # tf_modele <stdin json>
  printf '%s' "${1:-}" | jq -r '.model // ""' 2>/dev/null || true
}

# POURQUOI (PROJET_C C-024, 20/10) : le rappel de contexte lisait `.message.usage` (Claude) et ne trouvait RIEN
# dans un rollout Codex — sous Codex, le fondateur faisait ses points de reprise à la main. Formes MESURÉES le 20/10 (codex-cli
# 0.162, rollouts d'octobre) : un relevé est `event_msg` / `payload.type = token_count` ; `info.last_token_usage.
# input_tokens` INCLUT déjà le cache (171980 ≥ 169088 en cache : ne jamais re-sommer) ; `total_token_usage` est le cumul
# de la session (44 M), jamais lu ; la 1ʳᵉ ligne dit le fil (`thread_source` user · subagent · guardian_review) ; une
# compaction s'écrit `compacted` → un relevé à 0 → `context_compacted`, puis le contexte repart (46712). Les rollouts
# atteignent 968 Mo : 200 lignes de queue suffisent (20 lignes au plus entre deux relevés, mesuré).
# Claude (et un format inconnu) : le calcul d'origine de contexte-gate.sh, recopié à l'octet.
tf_contexte() { # tf_contexte <chemin>
  local f="${1:-}"
  [ -n "$f" ] && [ -r "$f" ] && command -v jq >/dev/null 2>&1 || return 0
  if [ "$(tf_format "$f")" = codex ]; then
    [ "$(head -1 "$f" 2>/dev/null | jq -r '.payload.thread_source // ""' 2>/dev/null)" = user ] || return 0
    tail -n 200 "$f" 2>/dev/null | grep -F -e '"token_count"' -e '"context_compacted"' -e '"compacted"' \
      | jq -r 'if .type == "compacted" or (.type == "event_msg" and .payload.type == "context_compacted") then "R"
               elif .type == "event_msg" and .payload.type == "token_count" and .payload.info != null
                 then "\(.payload.info.last_token_usage.input_tokens // 0) \(.payload.info.model_context_window // "")"
               else empty end' 2>/dev/null \
      | awk '$1 == "R" { v = ""; next } ($1 + 0) > 0 { v = $0; next } { v = "" } END { if (v != "") print v }'
    return 0
  fi
  tail -n 600 "$f" 2>/dev/null | jq -rc 'select(.type == "assistant" and (.isSidechain | not) and .message.usage)
  | .message.usage | ((.input_tokens // 0) + (.cache_read_input_tokens // 0) + (.cache_creation_input_tokens // 0))' 2>/dev/null | tail -1
}
