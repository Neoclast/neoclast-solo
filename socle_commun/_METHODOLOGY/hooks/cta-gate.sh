#!/usr/bin/env bash
# cta-gate.sh — hook Claude Code `Stop` : « jamais de fin de réponse sans call-to-actions ».
#
# POURQUOI (demande Brieg 2026-08-29) : quand une action se termine — ticket clôturé, bug
# corrigé, décision prise, carte blanche rendue, mission finie, tests passés — le fondateur devait
# régulièrement écrire « on fait quoi maintenant ? » ou « pas compris ! ». Trois causes :
# aucune action proposée · des actions sans reco donc non décidables · une fin de réponse mal
# structurée donc illisible. Le réflexe Sherpa décrit déjà le rendu attendu, mais il est
# ADVISORY — or mesuré chez nous, ce qui BLOQUE se ferme à 100 %, ce qui INFORME à 25 %
# (cf. _LEARNING/GOVERNANCE.md). Une règle en prose ne tiendrait pas. D'où ce gate.
#
# CE QU'IL FAIT : à la fin de chaque tour, il lit le dernier message de Claude et exige :
#   1️⃣ un bloc 🥾 avec ≥2 options            (forme longue OU forme courte inline)
#   2️⃣ une ligne 💡 Reco                     (forme longue)
#   3️⃣ un footer 💬 / ❓ « explique N »       (forme longue)
#   4️⃣ les deux échelles : importance 🚨🔴🟡🟢 ET effort ⚡🔧   (forme longue)
#   5️⃣ une ligne 📖 Légende + son ⚑           (dès qu'un glyphe d'importance apparaît)
#   6️⃣ un bloc 🧾 SOLDE + 📊 chiffre + 🛑 borne (dès qu'un artefact suivi NEUF apparaît)
#   7️⃣ un 🔧 collé à l'un des 8 jetons          (dès qu'un 🔧 est revendiqué — §6bis)
#   8️⃣ la phrase « ✅ Tu peux clear … »          (dès qu'un rendu 🪧 CAIRN non-RAS ferme le tour — §6ter)
#   9️⃣ le libellé de CHAQUE lettre               (dès qu'un choix lettré A/B est posé — §6quater)
#   🔟 le mode d'emploi ⌨️ · 🔤 · ⏭              (dès qu'une commande `! …` est tendue au fondateur — §0bis)
#      + 📬 le résultat relu (tour ouvert par un `!` du fondateur) · 🚧 le refus cité est un refus mesuré — §0ter
#   ⓫ un réveil armé dans le transcript       (dès qu'un `🥾 RAS` promet un retour — §0quater ; survit à RAS)
#   ⓭ jamais un `🥾 RAS` qui attend le fondateur      (« j'attends ta réponse » = 🥾 SHERPA — §0quater bis ; survit à RAS)
#   ⓮ `⏳ EN COURS` en dernière ligne          (dès qu'une tâche de fond tourne ; jamais sans elle — §0quater bis)
#   ⓯ un RÉCAP / CHEMINS / GO ECHO en options  (numérotées + 💡 Reco, la grammaire Sherpa — §3ter)
#   ⓰ un geste rendu à l'utilisateur est préparé  (🤖 Déjà fait · 👀 Tu dois voir — §0quater, profil socle seul)
#   → TROIS FINS TYPÉES (2026-11-06) : 🥾 SHERPA = au fondateur · ⏳ EN COURS = à moi · 🥾 RAS = à personne.
#
# 5️⃣ et 6️⃣ répondent à deux douleurs jumelles du même jour : les glyphes de priorité étaient
# utilisés sans jamais être légendés (et leur FINALITÉ — vider les 🚨 puis les 🔴 rend la phase
# livrable — n'était écrite nulle part) ; et rien ne prouvait qu'un ticket engendré par le
# travail ne nous emmenait pas dans un tunnel sans fin. La prose rassurante ne prouve rien :
# 6️⃣ exige un SOLDE CHIFFRÉ et une BORNE NOMMÉE. Le gate ne juge pas si la justification est
# BONNE — il ne sait pas faire — il garantit qu'elle est présente, chiffrée et bornée.
#
# DÉCLENCHEUR VOLONTAIREMENT LARGE — l'inverse de validation-gate.sh, et c'est assumé : le fondateur a
# écrit « à la fin de TOUTES tes réponses ». Ce qui rend ça vivable n'est pas un déclencheur
# plus étroit, c'est que la FORME COURTE suffit (une ligne : `🥾 1️⃣ … · 2️⃣ … · 3️⃣ …`), plus une
# liste FERMÉE et TYPÉE d'échappatoires. Si le gate se révèle pénible, on rétrécit SUR RATÉS
# MESURÉS (mouchard `.debug`), jamais par anticipation.
#
# ÉCHAPPATOIRES (sans elles le gate deviendrait du bruit, et un gate bruyant se débranche) :
#   • `🥾 RAS — {raison}`  → tour d'attente, pleine action, pur conversationnel. Dispense de
#     1️⃣→9️⃣, PAS du 🔟 (un tour qui tend une commande appelle une suite — cf. §0bis). Le cas RAS
#     « en pleine action » de SHERPA.md est un ÉTAT, pas un texte : un shell ne peut pas
#     l'inférer, il lui faut un marqueur TYPÉ. (Cas réel : le tour « deux agents tournent, je
#     reprends dès qu'ils rendent » — légitime, et bloqué sans cette sortie.)
#   • `🎥 EN DIRECT`       → tour d'exécution du MODE C de /demo (Claude joue la démo dans le
#     Chrome du fondateur). Sortie GLOBALE et non entrée dans $HOLDERS : une narration en direct
#     doit échapper AUSSI aux reçus 5️⃣/6️⃣, sinon un 🟡 dans un pas bloque la démo sous les
#     yeux du fondateur. Détail du raisonnement au point de code, §0.
#   • mode plan            → jamais de blocage.
#   • un autre réflexe tient le sol (Echo, Mod, Cairn, Cap, Vera, Flow, /demo, /clore-session,
#     carte de mission) → Sherpa passe APRÈS eux, jamais par-dessus, jamais en double.
#     ⚠️ On matche l'EN-TÊTE COMPLET, jamais l'emoji nu : 🧭 est partagé par Vera ET Cap, et une
#     exemption sur glyphe seul serait un bypass grep-able qui pourrirait le gate en silence.
#   • anti-boucle          → 1 blocage consécutif, fusible de session à 6.
#     Un gate qui peut coincer la session est PIRE que pas de gate.
#
# ⚠️ PORTÉE DES ÉCHAPPATOIRES — les exemptions « un autre réflexe tient le sol » dispensent des
# reçus 1️⃣–4️⃣ SEULEMENT. Les reçus 5️⃣ à 🔟 ont leurs propres déclencheurs et s'appliquent
# quand même : une carte de clôture qui affiche des 🚨🔴 doit sa légende, un rapport de
# mission qui a créé des tickets doit son solde, et un rendu 🪧 Cairn doit sa phrase de
# feu vert — c'est même là que ça compte le plus.
#
# Câblage : bloc `Stop` de `cta-hooks.settings.json`, fusionné dans ~/.claude/settings.json
# (global : le fondateur jongle entre projets, le gate doit mordre partout sans recâblage). Posé par
# install.sh. C'est le 2ᵉ hook `Stop` — il coexiste avec validation-gate.sh, chacun s'exécute.
# Référence : .neoclast/_METHODOLOGY/agents/SHERPA.md · CLAUDE_HOME.md §réflexe Sherpa.
#
# Codes de sortie : 0 = tour autorisé · 2 = tour refusé (raison sur stderr + JSON stdout).

. "$(dirname "${BASH_SOURCE[0]}")/retrait-moteur.sh" 2>/dev/null || true   # moteur dans le projet : une installation machine se retire (24/10)
set -uo pipefail

CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
STATE_DIR="$CONFIG_DIR/cache/cta-gate"
MAX_CONSEC=1        # blocages CONSÉCUTIFS : au pire 1 tour perdu, jamais de wedge
MAX_SESSION=6       # fusible cumulé : au-delà, le gate est mal calibré, il se tait

# --- 0. Entrée -------------------------------------------------------------------
INPUT="$(cat 2>/dev/null || true)"

# Mouchard (opt-in) : `touch ~/.claude/cache/cta-gate/.debug` fait journaliser chaque
# invocation avec son stdin BRUT. Sert à prouver que le hook est réellement invoqué (un hook
# mal câblé est muet, pas bruyant) et à RELIRE sur données les tours qui n'auraient pas dû
# être bloqués, pour rétrécir les déclencheurs sur des ratés réels.
if [ -f "$STATE_DIR/.debug" ]; then
  { printf '=== %s ===\n%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$INPUT"; } \
    >> "$STATE_DIR/debug.log" 2>/dev/null || true
fi

[ -z "$INPUT" ] && exit 0

# Sans jq on ne sait pas lire l'entrée : on ne bloque JAMAIS sur un outil manquant.
if ! command -v jq >/dev/null 2>&1; then
  echo "cta-gate: jq absent — gate inactif (pas de blocage)." >&2
  exit 0
fi

MSG="$(printf '%s' "$INPUT"    | jq -r '.last_assistant_message // ""' 2>/dev/null || true)"
MODE="$(printf '%s' "$INPUT"   | jq -r '.permission_mode // ""'        2>/dev/null || true)"
ACTIVE="$(printf '%s' "$INPUT" | jq -r '.stop_hook_active // false'    2>/dev/null || true)"
SESSION="$(printf '%s' "$INPUT"| jq -r '.session_id // "unknown"'      2>/dev/null || true)"
PROJ="$(printf '%s' "$INPUT"   | jq -r '.cwd // ""'                    2>/dev/null || true)"
[ -z "$PROJ" ] && PROJ="$(pwd)"

[ -z "$MSG" ] && exit 0

# --- Questions évitables — EN OBSERVATION (2026-12-24, 16 §6sexies « l'épic de bout en bout ») ----------------------
# Entre l'accord sur le cadrage et le rapport, la session ne demande aucune décision. Ce détecteur ne bloque RIEN :
# il NOTE, dans `.git/neoclast/questions-evitables.log` (jamais un fichier du projet), chaque fin de réponse qui rend
# la main sur des options alors qu'un épic cadré a encore un ticket à faire — sauf les quatre rendez-vous prévus
# (cadrage, appel, rapport, démo) et l'enchaînement annoncé. Le compte nourrit le rapport d'épic ; il ne deviendra
# bloquant que sur décision, à la revue des essais. Une lecture qui échoue se tait.
observer_question() {
  local fin fiches f tok ouvert="" dir
  grep -qE '^🥾' <<< "$MSG" || return 0
  grep -qE '^🥾 RAS' <<< "$MSG" && return 0
  grep -qF '1️⃣' <<< "$MSG" || return 0
  fin="$(printf '%s\n' "$MSG" | grep -v '^[[:space:]]*$' | tail -1)"
  case "$fin" in '⏳'*|'⏩'*) return 0 ;; esac
  grep -qE "🛎️ APPEL|🧭 CADRAGE D'ÉPIC|📋 RAPPORT D'ÉPIC|^🎬|🔑 Compte" <<< "$MSG" && return 0
  dir="$(git -C "$PROJ" rev-parse --git-dir 2>/dev/null)" || return 0
  case "$dir" in /*) : ;; *) dir="$PROJ/$dir" ;; esac
  fiches="$(grep -rlE '^\*\*Bout en bout :\*\* accord du .*[0-9]' --include='*.md' "$PROJ/specs" "$PROJ/docs/epics" 2>/dev/null | grep -v '/_archive/' | head -20)"
  [ -n "$fiches" ] || return 0
  while IFS= read -r f; do
    tok="$(basename "$f" .md | grep -oE '^EPIC[-_][0-9A-Za-z][0-9A-Za-z_-]*')"
    [ -n "$tok" ] || tok="$(grep -m1 -oE '\*\*EPIC ID\*\*[^E]*EPIC[-_][0-9A-Za-z_-]+' "$f" 2>/dev/null | grep -oE 'EPIC[-_][0-9A-Za-z_-]+$')"
    [ -n "$tok" ] || continue
    if [ -n "$(find "$(dirname "$f")" -maxdepth 1 -type f \( -name 'TODO_P*' -o -name 'WIP_P*' \) 2>/dev/null | head -1)" ] \
       || [ -n "$(grep -rlE "^epic:[[:space:]]*${tok}([^0-9A-Za-z_-]|\$)" --include='TODO_P*.md' --include='WIP_P*.md' "$PROJ/specs" 2>/dev/null | head -1)" ]; then
      ouvert="$ouvert $tok"
    fi
  done <<< "$fiches"
  [ -n "$ouvert" ] || return 0
  mkdir -p "$dir/neoclast" 2>/dev/null || return 0
  printf '%s\t%s\t%s\t%s\n' "$(date '+%Y-%m-%d %H:%M')" "$SESSION" "${ouvert# }" \
    "$(printf '%s\n' "$MSG" | grep -m1 -F '1️⃣' | cut -c1-160)" >> "$dir/neoclast/questions-evitables.log" 2>/dev/null
  return 0
}
[ "$ACTIVE" = "true" ] || observer_question 2>/dev/null || true

# --- Profil (socle commun méthode ↔ un produit compagnon, GO du fondateur 13/11) ------------------
# `methode` (défaut) : tous les reçus. `socle` : seulement le format Sherpa commun (_METHODOLOGY/socle/SHERPA-FORMAT.md)
# — les reçus propres à la méthode de dev (🔟 commande tendue/📬/🎯, ⓬ lot, ⓯ RÉCAP, 6️⃣ solde, 6⁰ 🎯/🛤️/📋) sont
# CALCULÉS comme avant puis écartés : aucune variable ne manque plus bas (set -u), une seule source pour les deux.
# Profil lu dans <racine du projet>/.claude/neoclast-profil, ou NEOCLAST_PROFIL. Jetons 🔧 : <racine>/.claude/neoclast-jetons
# (un radical par ligne) remplace la liste fermée par défaut. Nom dans les refus : NEOCLAST_UTILISATEUR (socle).
PROJ_RACINE="$(git -C "$PROJ" rev-parse --show-toplevel 2>/dev/null || printf '%s' "$PROJ")"
PROFIL="${NEOCLAST_PROFIL:-$(tr -d '[:space:]' 2>/dev/null < "$PROJ_RACINE/.claude/neoclast-profil")}"
[ "$PROFIL" = socle ] || PROFIL=methode

# Le session_id sert de NOM DE FICHIER : on le neutralise (un `/` créerait un sous-dossier,
# un `..` sortirait du cache). Le gate ne doit jamais écrire ailleurs que dans son STATE_DIR.
SESSION="$(printf '%s' "$SESSION" | tr -c 'A-Za-z0-9._-' '_')"
[ -z "$SESSION" ] && SESSION="unknown"

# --- Sorties GLOBALES (elles dispensent des SIX reçus) ---------------------------
# Anti-boucle NATIF. `stop_hook_active` est mis à true par Claude Code quand le tour courant
# est DÉJÀ une relance provoquée par un hook `Stop` — c'est le mécanisme documenté pour ne pas
# boucler. Il double nos compteurs, et surtout il couvre le cas qu'eux ne couvrent pas : si
# $STATE_DIR devient non inscriptible (droits, disque plein), COUNT relit 0 à chaque tour et
# le gate bloquerait INDÉFINIMENT. Un gate qui peut coincer une session est pire que pas de
# gate — donc on relâche ici, avant tout le reste. (Champ observé au mouchard, 2026-08-29.)
if [ "$ACTIVE" = "true" ]; then
  exit 0
fi

# Mode plan : un plan n'est pas une fin d'action.
# (Valeur observée au mouchard hors plan : `auto`. On liste les variantes connues du mode plan.)
case "$MODE" in
  plan|plan_mode|planMode) exit 0 ;;
esac

# `🥾 RAS` dit quelque chose de plus fort que les exemptions « un autre réflexe tient le sol » :
# il dit que CE TOUR N'APPELLE AUCUNE SUITE (pleine action, attente d'un résultat, pur
# conversationnel). C'est donc une sortie GLOBALE, pas une exemption partielle — sinon un tour
# d'attente qui mentionne un 🔴 en prose, ou qui tourne dans un projet où traîne un TODO_ non
# soldé, serait bloqué sans aucune échappatoire. Or `🥾 RAS` est documenté partout (SHERPA.md,
# CLAUDE_HOME.md, 16_CASCADE §1octies) comme « l'unique sortie » : le code doit tenir cette
# promesse pour les SIX reçus, pas pour quatre.
# ⚠️ TOLÉRANCE AU GRAS (2026-08-29) — même correctif que validation-gate.sh : un
#   `🥾 **RAS** — …` était refusé parce que le motif exigeait `RAS` COLLÉ au 🥾,
#   alors que le gras est toléré sur les autres reçus. Un gate strict sur la FORME
#   d'une échappatoire transforme une sortie légitime en blocage inexplicable.
#
# ⚠️ UNE EXCEPTION, ET UNE SEULE (2026-09-17) — le reçu 🔟. `🥾 RAS` dit « ce tour n'appelle
#   aucune suite » ; un tour qui TEND UNE COMMANDE au fondateur en appelle une, et c'est lui qui la
#   joue. Mesuré : tous ces tours se ferment par `🥾 RAS — j'attends le résultat de ta commande`.
#   Laissé derrière cette sortie, le 🔟 ne mordrait JAMAIS sur le cas qui l'a motivé. Il est donc
#   calculé AVANT, et il lui survit : RAS dispense de 1️⃣→9️⃣, pas du mode d'emploi d'une commande.

# --- 0bis. Reçu 🔟 — jamais de commande tendue à nu (Brieg 2026-09-17) -------------
# Mesuré le jour même, sur une session de projet : « Colle cette commande telle quelle » suivi de
# `! supabase migration repair --linked --status reverted 2026… (46 nombres)`. Le fondateur : « je les
# copie colle sans savoir ce que je fais et j'en copie d'autres ensuite sans savoir ce que le
# résultat précédent a accompli […] je vois plein de chiffres, je ne comprends même pas à quoi ça
# correspond ». La promesse de la méthode est l'inverse : on comprend par EXPOSITION RÉPÉTÉE à des
# explications courtes. Une commande nue n'expose à rien.
#
# Grammaire (étroite, assumée) :
#   • une COMMANDE TENDUE = une ligne qui COMMENCE par `! ` suivi d'un mot de commande. Elle vit
#     presque toujours DANS un bloc ``` — donc, à l'inverse des reçus 7️⃣ et 9️⃣, on REGARDE dans
#     les blocs. Citations (`>`) et tableaux restent hors champ : cité ≠ utilisé.
#   • le MODE D'EMPLOI = l'en-tête `⌨️ À TOI` (le but — en-tête complet, jamais l'emoji nu) ·
#     autant de lignes `🔤` que de commandes (le sens du nom, des options, des valeurs) · un `⏭`
#     (attendu / anormal / ce qui suit). Un marqueur par plainte du fondateur, pas un de plus.
#   • pas de classe de caractères multi-octets, pas de quantificateur sur `⌨️` (VS16) : locale C.
# Écartés par construction : `!important`, `![image](…)`, `!= null`, « Bravo ! », `if ! grep`, une
# commande citée en ligne dans une phrase. Faux positif assumé : un rapport qui RE-CITE dans un
# bloc une commande `!` passée — parade : l'écrire sans le `!` de tête. Coût borné à 1 tour.
BANG_N="$(printf '%s\n' "$MSG" | awk '
    /^[[:space:]]*>/         { next }
    /^[[:space:]]*\|/        { next }
    /^[[:space:]]*(```|~~~)/ { next }
    /^[[:space:]]*`?![[:space:]]+[A-Za-z.\/~][A-Za-z0-9_.\/~-]*([[:space:]]|`|$)/ { n++ }
    END { print n+0 }' 2>/dev/null || echo 0)"
case "$BANG_N" in ''|*[!0-9]*) BANG_N=0 ;; esac
MISS10=""
if [ "$BANG_N" -gt 0 ]; then
  LECT_N="$(printf '%s\n' "$MSG" | grep -c '🔤' || true)"
  case "$LECT_N" in ''|*[!0-9]*) LECT_N=0 ;; esac
  TROUS=""
  grep -qE '⌨.*À TOI' <<< "$MSG" || TROUS="$TROUS · pas d'en-tête « ⌨️ À TOI — {but} »"
  [ "$LECT_N" -lt "$BANG_N" ]              && TROUS="$TROUS · $BANG_N commande(s), $LECT_N lecture(s) 🔤"
  grep -q '⏭' <<< "$MSG"         || TROUS="$TROUS · pas de ⏭ (attendu / anormal / ensuite)"
  # 2026-10-03 — le fondateur sur son téléphone (Remote Control) ne peut PAS coller un `!`, et rien dans le
  # transcript ne dit s'il est sur mobile (tout est `entrypoint: cli`). Chaque commande tendue porte donc
  # la voie mobile : une piste de travail qui continue SANS elle, ou un arrêt MOTIVÉ (ce qu'elle débloque).
  # 2026-10-14 — la piste dite EN CLAIR (« je mets la commande de côté, rien d'autre ne dépend de toi »)
  # vaut la flèche : refusée pour la seule forme, elle coûtait un tour sans rien apprendre au fondateur.
  grep -qE '→|⛔|de côté.{12,}' <<< "$(grep -E '📱 Sur mobile' <<< "$MSG")" \
    || TROUS="$TROUS · pas de « 📱 Sur mobile : je mets de côté → {piste} » ni « 📱 Sur mobile : ⛔ on n ira pas plus loin — {ce qu elle débloque} »"
  if [ -n "$TROUS" ]; then
    MISS10="
  🔟 ⌨️ Commande tendue à nu —${TROUS# ·}.
     Le fondateur colle sans savoir ce qu il fait, ni ce que la commande précédente a accompli.
     Gabarit (agents/SHERPA.md § « jamais de commande tendue à nu ») — UNE commande par tour :
       ⌨️ À TOI — {but} · 🚧 {refus du mode auto [motif] | secret | login} · réversible : oui/non
       ! {commande}
       🔤 \`{verbe}\` = {sens du nom} · \`{option}\` = {sens} · {ce que SONT les valeurs}
       ⏭ ✅ attendu : … · ❌ … → colle-moi l erreur · ensuite : {ce que j en fais}
       📱 Sur mobile : je mets de côté → on continue sur {piste concrète}
          ou : 📱 Sur mobile : ⛔ on n ira pas plus loin — elle débloque {X} ; sans elle {ce qui ralentit}
     Et d abord : est-ce vraiment hors de ta main ? Le défaut est d exécuter toi-même, annoncé
     par « 🎯 JE LANCE — {but} » + 🔤, puis « 📬 RÉSULTAT ». Tu CITES une commande passée sans
     la tendre ? Écris-la sans le « ! » de tête."
  fi
fi

# --- 0ter. Reçu 🔟, volets 📬 et 🚧 — ce que le TRANSCRIPT prouve (Brieg 2026-09-17, lot 2) ---
# Le message seul ne dit pas tout. Deux faits ne se lisent que dans le transcript de la session,
# dont le chemin arrive sur stdin (`transcript_path`, avec `prompt_id` = le `promptId` du tour) :
#
#   📬 LE RÉSULTAT RELU. Une commande `!` du fondateur OUVRE un tour : deux entrées `user` de contenu
#      texte, `<bash-input>…` puis `<bash-stdout>…`, sous le même promptId (vérifié 6/6 le 17/09).
#      La réponse à CE tour doit porter `📬` — « j'en copie d'autres ensuite sans savoir ce que le
#      résultat précédent a accompli ». Coût assumé : un `! pwd` spontané demande aussi sa ligne 📬.
#
#   🚧 LE REFUS CITÉ EST UN REFUS MESURÉ. Le jeton `mesure` était auto-certifiant : le reçu 7️⃣
#      vérifie le mot, jamais le fait. Sur la ligne `🚧` d'une commande tendue, un motif cité entre
#      crochets (`[Production Deploy]`) doit exister tel quel dans le transcript, là où le
#      classifieur l'a écrit : `Reason: [Production Deploy]`. Portée SESSION, pas tour : mesuré,
#      4 passations légitimes sur 6 suivaient un refus antérieur de la même session, et re-tenter à
#      chaque commande irait contre le refus lui-même (« let the user decide »).
#      Hors champ : blocs collés, `code en ligne`, citations, tableaux (un gabarit qu'on MONTRE
#      porte `[motif]`), et tout crochet en minuscule ou suivi de `(` (lien Markdown).
#
# FAIL-OPEN, partout : pas de `transcript_path`, fichier illisible, `prompt_id` absent → aucun
# des deux volets ne se prononce. Une dépendance neuve ne doit jamais coincer une session.
TRANSCRIPT="$(printf '%s' "$INPUT" | jq -r '.transcript_path // ""' 2>/dev/null || true)"
PROMPT_ID="$(printf '%s' "$INPUT"  | jq -r '.prompt_id // ""'       2>/dev/null || true)"
# Quel harnais parle, et quel format a son transcript ? (2026-10-09, lot 3 du chantier « harnais
# agnostique » — `hooks/transcript-format.sh`). Sous Codex le transcript est un ROLLOUT : les deux volets
# qui lisent le format Claude (📬, 🚧) y sont NON OBSERVABLES — ils se taisent, ils n'accusent pas. Un
# transcript qu'on ne sait pas lire n'est jamais une preuve. La branche Claude reste inchangée à l'octet.
. "$(dirname "$0")/transcript-format.sh" 2>/dev/null || true
HARNAIS="$(tf_harnais "$INPUT" 2>/dev/null || echo claude)"
TF="$(tf_format "$TRANSCRIPT" 2>/dev/null || echo inconnu)"
if [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
  if [ -n "$PROMPT_ID" ]; then
    OUVERTURE="$(grep -F "\"$PROMPT_ID\"" "$TRANSCRIPT" 2>/dev/null | head -1 \
      | jq -r 'select(.type=="user") | .message.content | if type=="string" then .[0:12] else "" end' 2>/dev/null || true)"
    case "$OUVERTURE" in
      "<bash-input>"*)
        if ! grep -q '📬' <<< "$MSG"; then
          MISS10="$MISS10
  🔟 📬 Résultat non relu — ce tour s ouvre sur une commande « ! » que le fondateur vient de jouer, et ta
     réponse ne dit pas ce qu elle a ACCOMPLI. Il enchaîne les commandes sans savoir ce que la
     précédente a fait. Ajoute UNE ligne :
       📬 RÉSULTAT — {ce que ça a accompli} · {le chiffre clé lu dans la sortie} · ⏭ {suite}"
        fi ;;
    esac
  fi
  MOTIFS=""
  # `Reason: [Motif]` est un artefact du classifieur de Claude Code : dans un rollout Codex il n'existe pas,
  # un motif cité y est NON OBSERVABLE (EQUIVALENCES.md) — on ne le vérifie pas, on ne l'accuse pas.
  { [ "$TF" = codex ] || [ "$HARNAIS" = codex ]; } || MOTIFS="$(printf '%s\n' "$MSG" | awk '
      /^[[:space:]]*```/ { fence = 1 - fence; next }
      fence             { next }
      /^[[:space:]]*\|/ { next }
      /^[[:space:]]*>/  { next }
      /🚧/ { l = $0; gsub(/`[^`]*`/, "", l); print l }' \
    | grep -oE '\[[A-Z][A-Za-z -]+\]\(?' | grep -v '($' | sort -u || true)"
  if [ -n "$MOTIFS" ]; then
    FANTOMES=""
    while IFS= read -r M; do
      [ -z "$M" ] && continue
      grep -qF "Reason: $M" "$TRANSCRIPT" 2>/dev/null || FANTOMES="$FANTOMES $M"
    done <<EOF
$MOTIFS
EOF
    if [ -n "$FANTOMES" ]; then
      MISS10="$MISS10
  🔟 🚧 Refus cité, jamais mesuré — tu invoques$FANTOMES, mais le transcript de cette session ne
     porte aucun « Reason:$FANTOMES ». Le classifieur n est pas stable d un tour à l autre : un
     refus SUPPOSÉ est un 🔧 de confort. TENTE la commande toi-même (🎯 JE LANCE — {but} + 🔤) ;
     ne la tends au fondateur qu après le refus réel, en citant SON motif exact."
    fi
  fi
fi

# 🚧 SANS MOTIF NI JETON = REFUS ANTICIPÉ (Brieg 2026-10-01). Le volet ci-dessus ne contrôle que les
# motifs `[…]` : une ligne « 🚧 la garde refuse la prod » passait sans rien citer. Mesuré dans un
# projet du parc : des scripts dont l'en-tête disait « LANCÉ PAR BRIEG (`!`) » étaient tendus PAR
# HABITUDE, jamais tentés — le fondateur les collait « en confiance » sans comprendre, et en Remote Control
# sur mobile il ne pouvait pas les coller du tout. Une commande tendue n'a que 3 raisons d'être :
# un refus MESURÉ (motif `[…]`, vérifié ci-dessus), un SECRET à saisir, une CONNEXION à faire.
# Ne dépend pas du transcript : se lit dans le message seul, donc jamais fail-open.
if grep -qE '⌨️[[:space:]]*[*_]*[[:space:]]*(À|A) TOI' <<< "$MSG"; then
  SANS_MOTIF="$(printf '%s\n' "$MSG" | awk '
      /^[[:space:]]*```/ { fence = 1 - fence; next }
      fence             { next }
      /^[[:space:]]*\|/ { next }
      /^[[:space:]]*>/  { next }
      /🚧/ { l = $0; gsub(/`[^`]*`/, "", l); print l }' \
    | grep -vE '\[[A-Z][A-Za-z -]+\]' \
    | grep -viE 'secret|mot de passe|login|connexion|identifiant|2FA|OTP' | head -1 || true)"
  if [ -n "$SANS_MOTIF" ]; then
    MISS10="$MISS10
  🔟 🚧 Refus anticipé — tu tends une commande sans refus mesuré (aucun motif [Production Deploy]…)
     ni secret ni connexion à saisir. Le fondateur colle alors « en confiance » ce qu il ne comprend pas,
     et ne le peut pas du tout depuis son téléphone. LANCE-la toi-même (🎯 JE LANCE — {but} + 🔤) :
     staging et lectures passent seuls ; une écriture prod lui demande UN tap Oui/Non (règle ask).
     Ne la tends qu après un refus réel, en citant son motif : 🚧 refus du mode auto [Motif]."
  fi
fi

# 🎯 DIT OÙ IL FRAPPE (Brieg 2026-10-01) — « tu me diras bien […] si mon action joue sur la PROD ou en
# STAGING ». Depuis que l'écriture prod passe par UN tap Oui/Non (ask étroit), ce tap n'a de sens que si
# la ligne juste au-dessus nomme l'environnement. Chaque `🎯 JE LANCE` porte donc un mot de la liste
# FERMÉE, en capitales : PROD (vrais clients) · STAGING (copie de répétition) · LOCAL (ton ordi) ·
# EXTERNE (GitHub, Doppler, publication). Hors bloc de code, tableau et citation (un gabarit montré).
SANS_ENV="$(printf '%s\n' "$MSG" | awk '
    /^[[:space:]]*```/ { fence = 1 - fence; next }
    fence             { next }
    /^[[:space:]]*\|/ { next }
    /^[[:space:]]*>/  { next }
    /^[[:space:]*_#]*🎯[[:space:]*_]*JE LANCE/ { print }' \
  | grep -vE '(^|[^A-Za-z])(PROD|STAGING|LOCAL|EXTERNE)([^A-Za-z]|$)' | head -1 || true)"
if [ -n "$SANS_ENV" ]; then
  MISS10="$MISS10
  🔟 🎯 Où ça frappe ? — ta ligne « 🎯 JE LANCE » ne nomme pas l environnement. Le fondateur doit savoir,
     surtout avant un tap Oui/Non, si son geste touche la vraie app. Un mot, en capitales :
       🎯 JE LANCE — PROD · {but}      (vrais clients, vraies données — le seul cas avec un tap)
       🎯 JE LANCE — STAGING · {but}   (copie de répétition en ligne)
       🎯 JE LANCE — LOCAL · {but}     (son ordinateur, rien ne part en ligne)
       🎯 JE LANCE — EXTERNE · {but}   (GitHub, Doppler, publication…)"
fi
[ "$PROFIL" = socle ] && MISS10=""   # profil socle : le mode d'emploi des commandes tendues est propre à la méthode

# --- 0quater. Reçu ⓰ — un geste ne se rend à l'utilisateur qu'après avoir été préparé (26/12/2026, socle 1.12.0) ---
# Mesuré dans une instance d'assistant : une clé d'accès à renouveler, quatre étapes rendues d'un bloc (« Ouvre… »,
# « Crée… », « Colle… »), la première sans lien, alors que l'assistant savait ouvrir les pages lui-même. L'utilisateur :
# « tu ne peux pas faire ça toi même!!! […] je veux bien valider à ta place mais je ne veux pas faire les choses ».
# La règle existait depuis le 20/12, en prose : elle n'a pas joué. Contrat : socle/SHERPA-FORMAT.md § 6 bis.
# Profil socle SEULEMENT : la méthode de dev tend des commandes sous son reçu 🔟, et ses séances d'atelier
# donnent à l'utilisateur des phrases à coller ailleurs, qui ne sont pas des gestes d'écran.
# Grammaire (étroite, assumée) : un GESTE RENDU = l'en-tête `⌨️ À TOI` (ou « À toi »), ou au moins DEUX lignes
# numérotées « 1. », « 2) » qui commencent par un verbe d'écran. Verbes sans accent (locale C), tu et vous.
# Hors champ : blocs ```, citations, tableaux. Le reçu demande deux marqueurs, rien de plus : `🤖` (ce qui est déjà
# fait, ou pourquoi rien) et `👀` / « Tu dois voir ». Il ne juge ni le lien ni le nombre d'étapes : la prose le dit.
MISS16=""
if [ "$PROFIL" = socle ]; then
  GESTES_N="$(printf '%s\n' "$MSG" | awk '
      /^[[:space:]]*(```|~~~)/ { fence = 1 - fence; next }
      fence                    { next }
      /^[[:space:]]*>/         { next }
      /^[[:space:]]*\|/        { next }
      /^[[:space:]]*[0-9]+[.)][[:space:]]+[*_]*(Ouvre|Ouvrez|Clique|Cliquez|Connecte-toi|Connectez-vous|Colle|Collez|Copie|Copiez|Saisis|Saisissez|Coche|Cochez|Installe|Installez|Va sur|Allez sur|Rends-toi sur|Rendez-vous sur)([^A-Za-z]|$)/ { n++ }
      END { print n+0 }' 2>/dev/null || echo 0)"
  case "$GESTES_N" in ''|*[!0-9]*) GESTES_N=0 ;; esac
  HORS_BLOC="$(printf '%s\n' "$MSG" | awk '
      /^[[:space:]]*(```|~~~)/ { fence = 1 - fence; next }
      fence                    { next }
      /^[[:space:]]*>/         { next }
      { print }' 2>/dev/null)"
  RENDU=""
  grep -qE '⌨.*(À|A) (TOI|toi)' <<< "$HORS_BLOC" && RENDU="yes"
  [ "$GESTES_N" -ge 2 ] && RENDU="yes"
  if [ -n "$RENDU" ]; then
    TROUS=""
    grep -q '🤖' <<< "$HORS_BLOC" || TROUS="$TROUS · pas de ligne « 🤖 Déjà fait : … »"
    grep -qE '👀|[Tt]u dois voir|[Vv]ous devez voir' <<< "$HORS_BLOC" || TROUS="$TROUS · pas de « 👀 Tu dois voir : … »"
    if [ -n "$TROUS" ]; then
      MISS16="
  ⓰ Geste rendu sans préparation —${TROUS# ·}.
     Le fondateur ne doit pas refaire à la main ce que tu sais faire. AVANT de lui rendre un geste : ouvre toi-même les
     pages, lis l état, prépare jusqu au dernier champ ; il ne garde que la connexion, un secret et son oui.
     Tu as déjà son accord : fais-le MAINTENANT. Sinon demande UN oui pour le geste entier (« je m en occupe, oui ? »)
     au lieu de lui rendre les étapes. Ce qui lui revient vraiment se rend ainsi (socle/SHERPA-FORMAT.md § 6 bis) :
       ⌨️ À TOI — {le but, dans ses mots}
       🤖 Déjà fait : {ce que j ai ouvert, lu, préparé} — ou « rien, parce que {pas de navigateur · refus · secret} »
       {un geste, avec son lien direct ou « l onglet est ouvert chez toi »}
       👀 Tu dois voir : {ce qui prouve que c est fait} — puis je reprends : {ce que je fais ensuite}"
    fi
  fi
fi

# fond_en_cours — nombre de tâches de fond lancées depuis < 1 h et pas encore notifiées (Bash en arrière-plan,
# Monitor, agent, workflow). Extraite le 2026-10-23 du reçu ⓫ pour servir aussi au tour d'ATTENTE (§3bis).
# `fond_en_cours vercel` (2026-11-20) : seulement les commandes Bash de fond qui appellent `vercel`.
fond_en_cours() {
  local NOW; NOW="$(date -u +%s)"
  jq -r '
        def ep: (sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601? // 0);
        if .type == "assistant" then
          (.timestamp // "" | ep) as $t
          | .message.content[]? | select(.type == "tool_use")
          # 2026-11-20 : un déploiement Vercel s annonce 🚀 (le fondateur : « la dernière étape avant la prod ») — on marque
          # chaque commande Bash ou Monitor qui appelle vercel ; `fond_en_cours vercel` ne compte que celles-là.
          | ( (select((.name | IN("Bash","Monitor")) and ((if .name == "Bash" then (.input.command // "") else (.input | tostring) end) | test("(^|[^A-Za-z0-9_./-])vercel(\\s|$)")) and ((.input | tostring) | test("vercel\\s+dev\\b") | not)) | "C \(.id)"),
            ( .
          # 2026-11-14 : un agent lancé AU PREMIER PLAN (`run_in_background: false`) rend son rapport dans son
          # tool_result, sans notification — le compter faisait réclamer un ⏳ fantôme pendant une heure (mesuré
          # dans une instance de produit compagnon, /problem 3 : l assistant s en justifiait devant l utilisatrice).
          | select(((.name | IN("Agent","Task")) and (.input.run_in_background? == false)) | not)
          | select((.name | IN("Monitor","Agent","Task","Workflow","SendMessage"))
                   or (.name == "Bash" and (.input.run_in_background == true)
                       # 2026-11-06 : un serveur de dev en arrière-plan (/demo ÉTAPE 1) n est pas une attente ;
                       # 2026-11-27 : la veille de la boîte de l atelier non plus (armée toute la session, elle réveille seule)
                       and ((.input.command // "") | test("((npm|pnpm|yarn|bun|npx)( run)? (dev|start|preview|serve)\\b)|next (dev|start)|(^|[ /])vite( |$)|supabase start|vercel dev|http\\.server|astro dev|(^| )serve( |$)|boite\\.sh veille") | not)))
          | "L \(.id) \($t) \(.name)" ),
            # 2026-11-27 : la commande de fond qui n est pas une attente est aussi marquée X — sinon son tool_result
            # (`backgroundTaskId`, côté user) la recomptait « en cours » (mesuré : la veille de la boîte, 1er armement réel).
            ( select(.name == "Bash" and (.input.run_in_background == true)
                     and ((.input.command // "") | test("((npm|pnpm|yarn|bun|npx)( run)? (dev|start|preview|serve)\\b)|next (dev|start)|(^|[ /])vite( |$)|supabase start|vercel dev|http\\.server|astro dev|(^| )serve( |$)|boite\\.sh veille")))
              | "X \(.id)" ) )
        elif .type == "user" then
          (.timestamp // "" | ep) as $t
          # 2026-11-06 (3ᵉ faux positif ⓮, même session que le reçu) : une commande passée d office en arrière-plan
          # rend sa sortie PARTIELLE avant la phrase « moved to the background » — l ancrage en tête la manquait.
          # Le signal sûr est STRUCTURÉ : `toolUseResult.backgroundTaskId` (une lecture de fichier ne peut pas l imiter).
          | ( (select((.toolUseResult | type) == "object" and ((.toolUseResult.backgroundTaskId? // "") != ""))
               | .message.content[]? | select(.type? == "tool_result") | "L \(.tool_use_id) \($t) Bash"),
              # 2026-11-25 (3-4 faux ⓮ le 24/11) : un agent lancé SANS `run_in_background` peut tourner au premier plan
              # (web-fetch, par définition) — son rapport arrive dans le tool_result, `toolUseResult.status` vaut
              # « completed » (jamais « async_launched »), et aucune notification ne suit. Signal structuré : il solde.
              (select((.toolUseResult | type) == "object" and ((.toolUseResult.agentId? // "") != "")
                      and ((.toolUseResult.status? // "") != "async_launched"))
               | .message.content[]? | select(.type? == "tool_result") | "N \(.tool_use_id)"),
              # 2026-11-14 : une tâche arrêtée par `TaskStop` ne reçoit AUCUNE notification — elle restait comptée
              # « en cours » une heure et réclamait un ⏳ fantôme. Mesuré (transcripts projet-perso) : le lancement annonce
              # l identifiant (`agentId` d un agent, `backgroundTaskId` d une commande), le TaskStop réussi le rend
              # dans `toolUseResult.task_id` avec « Successfully stopped task ». T relie l identifiant à l appel, S le solde.
              # 2026-12-25 (5 faux ⓮ dans une vague de sécurisation) : un agent RELANCÉ par SendMessage se suit par
              # l identifiant de cet appel — sa notification le porte (95 sur 95 mesurées). Un message qui ne relance
              # personne (autre session, agent encore au travail, échec) n est pas une tâche : Q l efface.
              (select((.toolUseResult | type) == "object" and (.toolUseResult | has("success"))
                      and ((.toolUseResult.resumedAgentId? // "") == ""))
               | .message.content[]? | select(.type? == "tool_result") | "Q \(.tool_use_id)"),
              (select((.toolUseResult | type) == "object")
               | .toolUseResult as $r
               | if (($r.message? // "") | tostring | startswith("Successfully stopped task")) then
                   "S \($r.task_id // "")"
                 else
                   ($r.agentId? // $r.resumedAgentId? // $r.backgroundTaskId? // $r.taskId? // "") as $k
                   | select($k != "")
                   | .message.content[]? | select(.type? == "tool_result") | "T \(.tool_use_id) \($k)"
                 end),
              ((.message.content? // "")
          | if type == "array" then
              # commande passée en arrière-plan d office (délai de 120 s dépassé) = réveil armé
              .[] | select(.type? == "tool_result")
              # 2026-11-06 : ANCRÉ en tête du résultat — une lecture de fichier qui CITE la phrase (le code de ce gate,
              # son banc) n est pas une commande passée en arrière-plan (faux positif mesuré dans cette session).
              | select((.content | if type == "array" then (.[0].text? // "") else tostring end)
                       | test("^Command (did not complete within (its )?[0-9]+s timeout and was moved to the background|was moved to the background|running in background)"))
              | "L \(.tool_use_id) \($t) Bash"
            else
              select(type == "string")
              | select(test("<task-notification>"))
          | select(test("<status>running</status>") | not)
              | "N " + ([scan("<tool-use-id>(toolu_[A-Za-z0-9]+)</tool-use-id>")[]] | join(" "))
            end) )
        elif .type == "attachment" and (.attachment.type? == "critical_system_reminder") and (.attachment.finishedAgents? == true) then
          # 2026-12-20 (faux ⓮ mesuré dans une instance de produit) : l agent de fond a fini et l assistant l a LU dans
          # son tour (rappel `finishedAgents`, son `<task-id>` = l agentId) ; la copie `user` de la notification n arrive
          # qu après le reçu. Une notification seulement en file (queue-operation) reste, elle, une tâche en vol (26/09).
          (.attachment.content? // "") | tostring
          | [scan("<task-id>([A-Za-z0-9_-]+)</task-id>")[]] | .[] | "S \(.)"
        elif .type == "attachment" and (.attachment.type? == "queued_command") then
          # 2026-11-06 : une notification arrivée PENDANT un tour est livrée ainsi (mesuré dans la session qui a posé ⓮).
          (.attachment.prompt? // "") | tostring
          | select(test("<task-notification>")) | select(test("<status>running</status>") | not)
          | "N " + ([scan("<tool-use-id>(toolu_[A-Za-z0-9]+)</tool-use-id>")[]] | join(" "))
        else empty
        end' "$TRANSCRIPT" 2>/dev/null \
      | awk -v now="$NOW" -v mode="${1:-}" '
          $1 == "C" { vc[$2] = 1; next }
          $1 == "X" { ex[$2] = 1; next }
          $1 == "L" && $4 == "SendMessage" { sm[$2] = 1; lt[$2] = $3; next }
          $1 == "Q" { if ($2 in sm) delete lt[$2]; next }
          $1 == "L" { lt[$2] = $3; next }
          $1 == "T" { tid[$3] = $2; next }
          $1 == "S" { if ($2 in tid) delete lt[tid[$2]]; next }
          $1 == "N" { for (i = 2; i <= NF; i++) delete lt[$i] }
          END {
            n = 0
            for (k in lt) if (!(k in ex) && now - lt[k] < 3600 && (mode != "vercel" || (k in vc))) n++
            print n
          }' 2>/dev/null || echo ""
}

# --- 0quater. Reçu ⓫ — un `🥾 RAS` qui promet un retour montre son réveil (Brieg 2026-10-01) ---
# Mesuré sur une session de projet : `🥾 RAS — la surveillance des 4 sites tourne, je te préviens
# dès qu'ils sont verts`, puis le fondateur relance lui-même 4 minutes après le vert : « c'est bon sur
# vercel ? ». Il le vivait « assez souvent ». Mesure du parc sur 30 jours : 2 173 tours RAS, dont
# ~200 promettaient une suite (j'attends le Ready, le tick du cron, le rapport de Sar…) alors
# qu'AUCUNE tâche de fond ne tournait. Or Claude ne se réveille QUE sur une notification de tâche
# de fond (Bash `run_in_background`, Monitor, Agent, Workflow) ou un message du fondateur : un RAS
# d'attente sans réveil armé est une promesse que personne ne tiendra, sauf le fondateur en relançant.
#
# Grammaire :
#   • `🥾 RAS ⏰ {mécanisme} · ≤ {N} min — {ce que j'attends}` → retour PROMIS, à prouver ;
#   • la ligne RAS parle d'attente (attends · préviens · reviens · surveille · dès que…) SANS que
#     la balle soit chez le fondateur (ton/ta/toi/tu/vous · GO · choix · réponse · décision · modèle actif ·
#     une phrase « citée » · une commande `! …`) ni chez un autre réflexe (« a la main ») →
#     retour promis aussi, ⏰ ou pas — on juge le FAIT, pas l'emoji ;
#   • « j'attends ta réponse / ta commande », « rien en attente », « aucune action attendue » (Codex 16/11)
#     → rien n'est promis, passe.
# Preuve (transcript de la session) : au moins une tâche de fond lancée il y a < 60 min et dont
# aucune `<task-notification>` terminale n'est encore arrivée (comparaison par `<tool-use-id>`,
# format mesuré : 5 831 completed · 887 failed · 84 killed). Un `SendMessage` (agent relancé)
# compte comme réveil tant que SA notification n'est pas arrivée (par identifiant, 2026-12-25). Deux faits mesurés au rejeu du parc :
#   • une commande qui dépasse 120 s est passée en arrière-plan D'OFFICE (« moved to the
#     background » dans son tool_result) : c'est un réveil armé, sans `run_in_background` ;
#   • une notification seulement MISE EN FILE (`queue-operation`) n'a pas encore été livrée : elle
#     réveillera Claude. Seule la livraison (entrée `user`) solde la tâche. `ScheduleWakeup` ne compte pas :
# il ne vaut qu'en mode /loop.
# FAIL-OPEN : pas de transcript lisible → le reçu ne se prononce pas.
# Limite assumée : le gate prouve qu'un réveil EXISTE, pas qu'il est RAPIDE (le cas Vercel avait
# bien un Bash de fond, mais qui ne parlait qu'au bout de tout) — ça, c'est la doctrine de
# surveillance de agents/SHERPA.md § « Réveil armé ».
MISS11=""
RAS_L="$(printf '%s\n' "$MSG" | grep -E '🥾[[:space:]]*[*_]*[[:space:]]*RAS' | tail -1 || true)"
# Un tour qui TEND une commande `!` (BANG_N, §0bis) attend le fondateur par construction : la balle est
# chez lui, même si la ligne RAS ne le dit pas (cas réel du 02/09 : « j'attends le Ready » après
# lui avoir tendu le déploiement). Le reçu 🔟 juge ce tour-là, pas le ⓫.
# Repli mesuré au rejeu du parc : `! PROJET_A_PROD_POOLER=1 bash …` échappe à BANG_N (le `=` n'est pas un
# caractère de nom de commande) ; l'en-tête `⌨️ À TOI` ou toute ligne `! …` suffit donc ici.
TEND="$BANG_N"
if grep -qE '⌨.*(À|A) TOI' <<< "$MSG" ||
   grep -qE '^[[:space:]]*`?![[:space:]]+[^[:space:]]' <<< "$MSG"; then TEND=1; fi
if [ -n "$RAS_L" ] && [ "$TEND" -eq 0 ] && [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
  PROMET="no"
  case "$RAS_L" in *⏰*) PROMET="yes" ;; esac
  if [ "$PROMET" = "no" ] \
     && grep -qiE 'attend|attente|préviens|previens|reviens|reprends|surveill|dès qu|des qu|tourne' <<< "$RAS_L" \
     && ! grep -qiE "(^|[^[:alpha:]])(ton|ta|tes|toi|tu|te|vous|dites|rien|aucun|aucune|GO|VALIDE|choix|réponse|décision)([^[:alpha:]]|$)|(^|[^[:alpha:]])t'|modèle actif|ont la main|a la main|tient le sol|«|\`!" <<< "$RAS_L"; then
    PROMET="yes"
  fi
  if [ "$PROMET" = "yes" ]; then
    NOW="$(date -u +%s)"
    # Sous Codex il n'existe AUCUN réveil de fond (ni Monitor, ni agent qui notifie, ni Bash en arrière-plan
    # qui parle) : une promesse de retour y est TOUJOURS sans réveil — on ne parse pas un rollout pour le
    # savoir, on le sait. Blocage légitime, message Codex (ci-dessous).
    # ⚠️ La branche Codex ne s'ouvre que sur un Codex POSITIVEMENT détecté ; TOUT le reste suit le chemin d'origine,
    # inchangé. (Corrigé le 2026-10-09 avant activation : la 1ʳᵉ version ouvrait un fail-open sur un transcript
    # « de format inconnu » — or 265 transcripts Claude réels sur 266 commencent par `mode`, `last-prompt`,
    # `queue-operation` ou `ai-title`, pas par `user` : le reçu ⓫ ne mordait plus sous Claude. L'oracle ne le
    # voyait pas — ses transcripts commençaient tous par `user` ; il porte désormais ce cas.)
    if [ "$HARNAIS" = codex ]; then EN_COURS=0
    else
    EN_COURS="$(fond_en_cours)"
    fi
    case "$EN_COURS" in
      ''|*[!0-9]*) ;;                       # lecture ratée → fail-open
      0) if [ "$HARNAIS" = codex ]; then MISS11="
  ⓫ ⏰ Promesse de retour impossible à tenir — sous Codex aucune tâche de fond ne te réveille : ni
     Monitor, ni agent qui notifie, ni commande en arrière-plan qui parle. Ta ligne RAS dit que tu
     reviendras ; personne ne te relancera, sauf le fondateur. UNE sortie honnête :
       • rends la main par un 🥾 SHERPA (la balle est chez le fondateur)
       (et si quelque chose doit être attendu, dis-lui QUOI relancer et QUAND — jamais ⏰)"; else MISS11="
  ⓫ ⏰ Promesse de retour sans réveil armé — ta ligne RAS dit que tu reviendras, mais aucune tâche
     de fond ne tourne (ni Bash en arrière-plan, ni Monitor, ni agent). Tu ne te réveilles QUE sur
     une notification ou un message du fondateur : sans réveil, c est lui qui devra te relancer.
     Deux sorties honnêtes :
       • ARME un réveil, puis, en dernière ligne : ⏳ EN COURS — {ce qui tourne} · ≤ {N} min · rien à faire de ton côté
         (Monitor qui émet une ligne par changement d état et finit par FIN/TIMEOUT — SHERPA.md)
       • ou rends la main par un 🥾 SHERPA (la balle est chez le fondateur)"; fi ;;
    esac
  fi
fi

# --- 0quater bis. Reçus ⓭ et ⓮ — QUI A LA MAIN ? Trois fins typées (décision Brieg 2026-11-06) ---------------
# Mesuré le 06/11 sur app-fondateur : `🥾 RAS — j'attends ton « invité »` fermait un tour qui posait une question à
# le fondateur en prose — « RAS » (rien à signaler) disait l'inverse de ce qu'il fallait faire. Et un tour d'attente (§3bis,
# lot A du 23/10) se taisait : le fondateur pouvait choisir une option sans voir qu'un agent tournait encore. Le fondateur : « je
# demande ce que je dois faire car parfois je ne sais pas vraiment si tu attends une action de moi ou pas ». Chaque
# réponse finit donc sur UN signal :
#   • `🥾 SHERPA` (ou la forme courte `🥾 1️⃣ …`) → À TOI : toute question ou décision adressée au fondateur ;
#   • `⏳ EN COURS — {ce qui tourne} · ~{durée} · …` → À MOI : une tâche de fond tourne, il n'a rien à faire ;
#     TOUJOURS la dernière ligne, même sous une liste 🥾 (« attends mon retour avant de choisir ») ;
#   • `🥾 RAS — {raison}` → PERSONNE n'attend rien (conversation pure).
# ⓭ : une ligne RAS qui met la balle chez le fondateur (« j'attends ta réponse », « à toi ») est refusée — sauf si le tour
#     TEND une commande (`⌨️ À TOI` est alors le signal, reçu 🔟). Lu dans le message seul : vaut sous Codex aussi.
# ⓮ : une tâche de fond tourne (fond_en_cours, transcript Claude) → l'en-tête `⏳ EN COURS` est dû, en dernier, et
#     s'il suit des options il dit d'attendre avant de choisir (« choisir ») ; un `⏳ EN COURS` sans aucune tâche qui
#     tourne est une promesse que personne ne tiendra (même raisonnement que le ⓫) ; sous Codex, il n'existe aucun
#     réveil de fond : un `⏳ EN COURS` en fin de tour y est toujours faux.
# Les deux SURVIVENT à `🥾 RAS` (comme 🔟, ⓫, ⓬). Faux positif écarté : un serveur de dev lancé en arrière-plan n'est
# pas une attente (fond_en_cours l'ignore) — sinon chaque tour d'une démo devrait son ⏳ pendant une heure.
MISS13=""
BALLE_BRIEG="(attends|attente)[^.—]{0,30}[[:space:]](ta|ton|tes|votre|vos|tu)([^[:alpha:]]|$)|(^|[^[:alpha:]])(à|a)[[:space:]]+toi([^[:alpha:]]|$)|ta réponse|ta décision|ton (go|GO|choix|feu|retour|accord)"
if [ -n "$RAS_L" ] && [ "$TEND" -eq 0 ] && grep -qiE "$BALLE_BRIEG" <<< "$RAS_L"; then
  MISS13="
  ⓭ 🥾 RAS qui attend le fondateur — ta ligne « $(printf '%s' "$RAS_L" | cut -c1-70) » lui rend la main, or RAS veut dire
     « rien à signaler » : il ne sait plus s il doit agir. Quand c est À LUI, la fin est un 🥾 SHERPA :
       🥾 1️⃣ {ce qu il fait, en langage simple} — {pourquoi} · 2️⃣ {autre choix}     (forme courte)
       ou la forme longue (🥾 SHERPA — et maintenant ? · options · 💡 Reco · 💬)
     RAS reste pour un tour où PERSONNE n attend rien ; ⏳ EN COURS pour un tour où c est TOI qui travailles."
fi

MISS14=""
# La ligne ⏳ OUVRE la ligne (gras toléré) : une puce ou une phrase qui CITE « `⏳ EN COURS` » n'est pas le signal.
WAIT_L="$(printf '%s\n' "$MSG" | awk '/^[[:space:]]*```/ { f = 1 - f; next } f { next } /^[[:space:]*_>]*(⏳|🚀)[[:space:]*_]*EN COURS/' | tail -1 || true)"
if [ -n "$WAIT_L" ] && { [ "$HARNAIS" = codex ] || [ "$TF" = codex ]; }; then
  MISS14="
  ⓮ ⏳ EN COURS impossible sous Codex — aucune tâche de fond ne t y réveille : ta réponse dit que tu travailles
     encore, mais le tour s arrête et personne ne te relancera, sauf le fondateur. Finis le travail dans le tour, ou rends
     la main par un 🥾 SHERPA qui dit QUOI relancer et QUAND."
elif [ "$HARNAIS" != codex ] && [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
  N_FOND14="$(fond_en_cours)"
  case "$N_FOND14" in
    ''|*[!0-9]*) ;;                                  # lecture ratée → fail-open
    0) [ -n "$WAIT_L" ] && MISS14="
  ⓮ ⏳ EN COURS sans rien qui tourne — aucune tâche de fond (Bash en arrière-plan, Monitor, agent, workflow) n est
     en vol : personne ne te réveillera, le fondateur attendrait pour rien. Lance la tâche en arrière-plan (puis ⏳), ou
     finis le tour par un 🥾 SHERPA (à lui) ou un 🥾 RAS (rien n est attendu)." ;;
    *)
      if [ -z "$WAIT_L" ]; then
        MISS14="
  ⓮ ⏳ Tâche en cours non dite — $N_FOND14 tâche(s) de fond tourne(nt) encore, et ta réponse ne le montre pas : le fondateur
     peut choisir une option sans savoir que tu attends un résultat. Termine par UNE ligne, en DERNIER :
       ⏳ EN COURS — {ce qui tourne : agents Rex et Val, passe des bancs…} · ~{durée} · rien à faire de ton côté,
          attends mon retour avant de choisir"
      else
        NUM_W="$(printf '%s\n' "$MSG" | grep -nE '^[[:space:]*_>]*(⏳|🚀)[[:space:]*_]*EN COURS' | tail -1 | cut -d: -f1)"
        NUM_O="$(printf '%s\n' "$MSG" | grep -nE "🥾|^[[:space:]]*(1️⃣|2️⃣|3️⃣|4️⃣|5️⃣|6️⃣|7️⃣|8️⃣|9️⃣)" | tail -1 | cut -d: -f1)"
        if [ -n "$NUM_O" ] && [ "$NUM_O" -gt "${NUM_W:-0}" ]; then
          MISS14="
  ⓮ ⏳ pas en dernier — ta ligne ⏳ EN COURS est AU-DESSUS des options : le fondateur lit la fin d abord et choisit sans
     voir qu un résultat est attendu. Déplace-la en toute dernière ligne."
        elif [ -n "$NUM_O" ] && ! grep -qi 'choisi' <<< "$WAIT_L"; then
          MISS14="
  ⓮ ⏳ sous des options — tu affiches des choix pendant qu une tâche tourne : dis-lui de ne pas choisir tout de suite.
       ⏳ EN COURS — {ce qui tourne} · ~{durée} · attends mon retour avant de choisir"
        fi
      fi ;;
  esac
  # 2026-11-20 — 🚀 : un déploiement Vercel (preview, staging ou prod) en vol s annonce par une fusée, jamais par le
  # sablier (le fondateur : « une icône fusée plutôt que le sablier pour montrer que c est la dernière étape avant la prod »).
  # Une fusée sans déploiement Vercel en vol est refusée : le signal ne garde son sens que s il ne ment jamais.
  if [ -z "$MISS14" ] && [ -n "$WAIT_L" ]; then
    N_VERCEL14="$(fond_en_cours vercel)"
    case "$N_VERCEL14" in
      ''|*[!0-9]*) ;;
      0) grep -q '🚀' <<< "$WAIT_L" && MISS14="
  ⓮ 🚀 sans déploiement Vercel — la fusée est réservée à un déploiement Vercel en vol (dernière étape avant la prod) ;
     aucune commande vercel ne tourne. Pour une autre tâche de fond : ⏳ EN COURS — {ce qui tourne} · ~{durée}" ;;
      *) grep -q '🚀' <<< "$WAIT_L" || MISS14="
  ⓮ 🚀 déploiement Vercel → fusée — une commande vercel tourne en fond : c est la dernière étape avant la prod, elle
     s annonce par une fusée, pas par le sablier. Remplace ta dernière ligne par :
       🚀 EN COURS — déploiement Vercel {site · preview/staging/prod} · ~{durée} · rien à faire de ton côté" ;;
    esac
  fi
fi

# --- 0quinquies. Reçu ⓬ — un lot ne naît que d'un MOT TAPÉ (décision Brieg 2026-10-28) ---------------------
# Mesuré sur PROJET_D (EPIC-RDV-PARCOURS) et projet-a-services (EPIC-27) en octobre 2026 : des lots de tickets sont nés sur un
# « 1 » répondu à une option libellée « VALIDE TOUS », sans qu'aucun message ne dise l'effet du lot sur la prochaine
# chose utilisable. Décision 1 du fondateur : un chiffre ne crée JAMAIS un lot ni un épic ; seuls les mots tapés comptent
# (`VALIDE TOUS`, `VALIDE T###`, `INTÉGRER`).
# 2026-10-30 (le fondateur, « chiffre partout, récap obligatoire ») : trop de copier-coller pour valider. Le défaut du 28/10
# n'était pas le chiffre, c'était l'accord donné SANS VOIR ce que le lot crée. Désormais un chiffre, « go reco » ou une
# réponse cliquée vaut accord **s'il répond à un message qui portait le 🧾 RÉCAP** ; sans récap, le refus demeure.
# Trois volets, tous calculés AVANT la sortie `🥾 RAS` et qui lui
# SURVIVENT (comme le 🔟) — 80 des 142 messages Codex capturés portaient un RAS, et les deux tunnels étaient sous Codex :
#   (a) une ligne d'option NUMÉROTÉE qui porte « VALIDE TOUS » / « INTÉGRER » SANS 🧾 RÉCAP complet (🎯 compris) dans
#       le même message → refus (cité ≠ utilisé : blocs, citations, tableaux, `code`, « … » ignorés) ;
#   (b) un message qui DEMANDE le mot (ligne « → … VALIDE TOUS », « tape / réponds / écris … VALIDE TOUS ») sans
#       `🧾 RÉCAP` et sans `🎯` → refus : on ne demande pas d'accord sans montrer le résultat, le périmètre, les
#       conséquences et l'effet sur la distance (gabarit `16_CASCADE_AGENTIQUE.md §6bis`) ;
#   (c) ≥ 2 tickets neufs ou un `EPIC-*.md` neuf alors que le dernier accord du fondateur (tapé OU cliqué) ne porte pas
#       le mot ET ne répond pas à un message qui montrait le 🧾 RÉCAP → refus.
#       ⚠️ Un hook Stop passe APRÈS l'écriture : il ne peut pas l'empêcher, seulement la rattraper. « Sans rien
#       écrire » est tenu par la prose (Sherpa, Sar, build-tickets) ; ce volet dit honnêtement ce qui a été écrit et
#       demande de l'annoncer, sans jamais rien supprimer lui-même. Une réponse CLIQUÉE (AskUserQuestion) vaut un
#       chiffre : elle compte si elle répond à un récap. Un récap montré APRÈS l'accord (même tour) ne compte pas.
#       Transcript illisible → volet non observé, jamais une faute.
#       Dispensé sous /mission EN COURS (AUTO_GO, récap au journal de mission).
# Détection des créations : arbre de travail + commits faits DEPUIS LE TOUR PRÉCÉDENT (mémoire de HEAD par session).
# Sans elle, un lot commité dans le tour échappait au gate (cause probable du 🧾 SOLDE absent sur projet-a le 27/10).
# Limites assumées : 1ᵉʳ tour d'une session = arbre de travail seul (fichiers nommés par la session) ; après un rebase/changement de branche
# (ancien HEAD non ancêtre) = arbre de travail seul ; des commits d'une session parallèle dans le même dépôt
# peuvent être pris pour ceux du tour (le registre `.lots` ne les réclame qu'une fois).
MISS12=""
TOUR_ART=""
if git -C "$PROJ" rev-parse --git-dir >/dev/null 2>&1; then
  H_NOW="$(git -C "$PROJ" rev-parse HEAD 2>/dev/null || true)"
  H_OLD="$(cat "$STATE_DIR/$SESSION.head" 2>/dev/null || true)"
  WT_ART="$(git -C "$PROJ" status --porcelain -uall 2>/dev/null \
    | awk '{ st=substr($0,1,2); path=substr($0,4);
             if (st=="??" || st ~ /A/ || st ~ /R/) { sub(/^.* -> /,"",path); print path } }')"
  CM_ART=""
  if [ -n "$H_OLD" ] && [ -n "$H_NOW" ] && [ "$H_OLD" != "$H_NOW" ] \
     && git -C "$PROJ" merge-base --is-ancestor "$H_OLD" "$H_NOW" 2>/dev/null; then
    CM_ART="$(git -C "$PROJ" diff --name-status -M "$H_OLD" "$H_NOW" 2>/dev/null \
      | awk -F'\t' '$1=="A"{print $2} $1 ~ /^R/{print $3}')"
  fi
  mkdir -p "$STATE_DIR" 2>/dev/null
  [ -n "$H_NOW" ] && printf '%s\n' "$H_NOW" > "$STATE_DIR/$SESSION.head" 2>/dev/null
  # 2026-10-29 : un artefact non suivi plus ANCIEN que l'ouverture de la session n'est pas le sien. Mesuré : une
  # session en lecture seule (cwd projet-a-services) s'est vu réclamer dix TODO_ déposés par la session parallèle de
  # le fondateur. L'ouverture = premier horodatage du transcript (même champ `timestamp` sous Claude et sous Codex) ;
  # sans transcript lisible, tout l'arbre est retenu (comportement d'avant, fail-closed pour la détection).
  DEBUT_SESSION=""
  if [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
    DEBUT_SESSION="$(head -n 20 "$TRANSCRIPT" 2>/dev/null | grep -o '"timestamp":"[0-9T:.-]*Z"' | head -1 \
      | cut -d'"' -f4 | sed 's/\.[0-9]*Z$/Z/')"
    DEBUT_SESSION="$(jq -rn --arg t "$DEBUT_SESSION" '($t | try fromdate catch empty)' 2>/dev/null || true)"
  fi
  if [ -n "$DEBUT_SESSION" ] && [ -n "$WT_ART" ]; then
    WT_ART="$(printf '%s\n' "$WT_ART" | while IFS= read -r p; do
      [ -z "$p" ] && continue
      m="$(stat -c %Y "$PROJ/$p" 2>/dev/null || stat -f %m "$PROJ/$p" 2>/dev/null || echo 0)"
      [ "${m:-0}" -ge "$DEBUT_SESSION" ] && printf '%s\n' "$p"
    done)"
  fi
  # 2026-10-29 (relevé Codex) : un fichier non suivi apparu APRÈS l'ouverture peut encore venir d'une session
  # parallèle. On ne retient que ceux dont le nom figure dans les APPELS D'OUTILS de cette session (Claude `tool_use`,
  # Codex `function_call` / `custom_tool_call`) — les sorties d'outils (un `git status` qui liste les fichiers d'une
  # autre session) ne comptent pas. Limite assumée : un nom calculé par un script n'y figure pas ; s'il est commité dans
  # le tour, CM_ART le rattrape. Sans transcript lisible : arbre entier retenu (fail-closed, comme ci-dessus).
  if [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ] && [ -n "$WT_ART" ]; then
    APPELS="$(grep -E '"type":"(tool_use|function_call|custom_tool_call)"' "$TRANSCRIPT" 2>/dev/null || true)"
    WT_ART="$(printf '%s\n' "$WT_ART" | while IFS= read -r p; do
      [ -z "$p" ] && continue
      grep -qF -- "${p##*/}" <<< "$APPELS" && printf '%s\n' "$p"
    done)"
  fi
  TOUR_ART="$(printf '%s\n%s\n' "$WT_ART" "$CM_ART" | grep -v '^$' | grep -v '/_archive/' | sort -u || true)"
fi

# (a) et (b) — sur le TEXTE du message, hors citations
MSG_UTIL="$(printf '%s\n' "$MSG" | awk '
    /^[[:space:]]*```/ { fence = 1 - fence; next }
    fence             { next }
    /^[[:space:]]*\|/ { next }
    /^[[:space:]]*>/  { next }
    { l = $0; gsub(/`[^`]*`/, "", l); gsub(/«[^»]*»/, "", l); gsub(/"[^"]*"/, "", l); print l }')"
OPT_MOT="$(printf '%s\n' "$MSG_UTIL" \
  | grep -E '^[[:space:]]*[-*•]?[[:space:]]*[*_]*([0-9]️⃣|[0-9]+[.)][[:space:]])' \
  | grep -iE 'VALI[DT]E[[:space:]]+TOUS|INT[ÉE]GRER' | head -1 || true)"
RECAP_COMPLET="no"
grep -q '🧾' <<< "$MSG" && grep -q 'RÉCAP' <<< "$MSG" && grep -q '🎯' <<< "$MSG" && RECAP_COMPLET="yes"
if [ -n "$OPT_MOT" ] && [ "$RECAP_COMPLET" = "no" ]; then
  MISS12="$MISS12
  ⓬ Option numérotée qui crée — « $(printf '%s' "$OPT_MOT" | sed 's/^[[:space:]]*//' | cut -c1-80) »
     sans montrer ce qu'elle crée. Un chiffre ne vaut accord que s'il répond au 🧾 RÉCAP (décision Brieg 2026-10-30) :
     présente le 🧾 RÉCAP AVANT CRÉATION (🎯 distance comprise) dans ce même message, puis l'option.
     (gabarit : 16_CASCADE_AGENTIQUE.md §6bis)"
fi
DEMANDE_MOT="$(printf '%s\n' "$MSG_UTIL" | grep -iE 'VALI[DT]E[[:space:]]+TOUS|INT[ÉE]GRER' \
  | grep -iE '(^[[:space:]]*→|(^|[^[:alpha:]])(tape|réponds|reponds|écris|ecris)([^[:alpha:]]|$))' | head -1 || true)"
if [ -n "$DEMANDE_MOT" ] && { ! grep -q '🧾' <<< "$MSG" || ! grep -q 'RÉCAP' <<< "$MSG" \
     || ! grep -q '🎯' <<< "$MSG"; }; then
  MISS12="$MISS12
  ⓬ Tu demandes le mot qui crée sans montrer ce qu'il crée. Avant « VALIDE TOUS », le fondateur doit voir :
     🧾 RÉCAP AVANT CRÉATION — {lot n de EPIC-…}
     Résultat attendu : {ce que l'utilisateur pourra faire — ou « rien de visible : fondation pour … »}
     Périmètre : {n tickets créés · n amendés}
     Conséquences : {ce qui attend · règles métier touchées ou non · ⛔ concernés}
     🎯 Distance à « {prochain résultat utilisable} » : {n} → {m} tickets      (bash cadence.sh --distance)"
fi

# (c) — un lot ou un épic est apparu : quel mot le fondateur a-t-il TAPÉ ?
REG_LOTS="$STATE_DIR/$SESSION.lots"
NEUFS_T="$(printf '%s\n' "$TOUR_ART" | grep -E '/(TODO|BACKLOG)_P[0-9]+_T[^/]*\.md$' | grep -vE '\.(bugs|warnings)\.' || true)"
NEUFS_E="$(printf '%s\n' "$TOUR_ART" | grep -E '/EPIC-[^/]*\.md$' | grep -v '\.debt\.md$' || true)"
# 2026-12-24 — DISPENSE « épic cadré de bout en bout » (16 §6sexies). Un ticket né en route ne demande plus de récap
#   quand TROIS faits se lisent sur le disque — jamais sur ce que dit le message :
#     1. il déclare son épic (`epic: EPIC-X`) et la fiche de cet épic porte `**Bout en bout :** accord du <date>` ;
#     2. son champ `origin:` nomme l'étape ou la protection qui échouerait sans lui (`PARC-…`, tout identifiant de parcours suivi de « étape », ou une flèche `→`) —
#        c'est le test d'arrêt, écrit ; `origin: demande` n'en est pas un ;
#     3. le budget d'ajouts de la ligne (`budget : <n>`) n'est pas dépassé par les tickets de cet épic nés ainsi.
#   Mesuré (un projet du parc, 21-22/12) : 13 récaps validés d'un mot en deux jours, tous sur la reco. Le lot INITIAL,
#   lui, naît sur le `🧭 CADRAGE D'ÉPIC`, qui vaut récap (voir la suite d'événements plus bas).
ticket_cadre() { # ticket_cadre <chemin absolu> → 0 si les trois faits sont vrais
  local f="$1" tete tok org fiche ligne bud n
  [ -f "$f" ] || return 1
  tete="$(head -15 "$f" 2>/dev/null)"
  tok="$(printf '%s\n' "$tete" | grep -m1 -iE '^epic:' | grep -oE 'EPIC[-_][0-9A-Za-z][0-9A-Za-z_-]*' | head -1)"
  [ -n "$tok" ] || return 1
  org="$(printf '%s\n' "$tete" | grep -m1 -iE '^origine?:' | sed -E 's/^[A-Za-z]+:[[:space:]]*//')"
  # Le lot du cadrage et un lot de suite naissent sur un accord, pas sur cette dispense — et ne mangent pas le budget
  # (2026-12-25 : six tickets du cadrage citaient leur étape, le budget de 2 était débordé avant le premier ajout).
  grep -qiE '^suite|cadrage' <<< "$org" && return 1
  # 2026-12-26 : l'identifiant d'un parcours n'est pas toujours `PARC-…` (un épic réel nommait les siens `AGENT-1`) :
  # tout identifiant en majuscules suivi de « étape » vaut étape nommée.
  grep -qE 'PARC-|→|[A-Z][A-Z0-9]*-[A-Z0-9][A-Z0-9-]*[`*]*[[:space:]]+(é|e)tape' <<< "$org" || return 1
  fiche="$(find "$(dirname "$f")" -maxdepth 1 -type f -name "${tok}*.md" ! -name '*.debt.md' 2>/dev/null | head -1)"
  [ -z "$fiche" ] && [ -f "$(dirname "$0")/epic-name.sh" ] && fiche="$(bash "$(dirname "$0")/epic-name.sh" --spec "$tok" --projet "$PROJ" 2>/dev/null | head -1)"
  [ -n "$fiche" ] && [ -f "$fiche" ] || { [ -n "$fiche" ] && [ -f "$PROJ/$fiche" ] && fiche="$PROJ/$fiche"; } || return 1
  ligne="$(grep -m1 -E '^\*\*Bout en bout :\*\* accord du .*[0-9]' "$fiche" 2>/dev/null)"
  [ -n "$ligne" ] || return 1
  bud="$(printf '%s' "$ligne" | grep -oE 'budget[[:space:]]*:[[:space:]]*[0-9]+' | grep -oE '[0-9]+' | head -1)"
  [ -n "$bud" ] || return 1
  n="$(grep -rlE "^epic:[[:space:]]*${tok}([^0-9A-Za-z_-]|\$)" --include='*_P*_*.md' "$PROJ/specs" 2>/dev/null \
       | while IFS= read -r g; do o_g="$(head -15 "$g" | grep -m1 -E '^[Oo]rigine?:.*(PARC-|→|[A-Z][A-Z0-9]*-[A-Z0-9][A-Z0-9-]*[`*]*[[:space:]]+(é|e)tape)')"; [ -n "$o_g" ] && ! grep -qiE '^origine?:[[:space:]]*suite|cadrage' <<< "$o_g" && echo 1; done | grep -c . || true)"
  [ "${n:-0}" -le "$bud" ]
}
if [ -n "$NEUFS_T" ]; then
  GARDES=""
  while IFS= read -r t12; do
    [ -z "$t12" ] && continue
    if ticket_cadre "$PROJ/$t12"; then printf '%s\n' "$t12" >> "$REG_LOTS" 2>/dev/null; else GARDES="$GARDES$t12
"; fi
  done <<< "$NEUFS_T"
  NEUFS_T="$(printf '%s' "$GARDES" | grep -v '^$' || true)"
fi
DEJA="$(sort -u "$REG_LOTS" 2>/dev/null || true)"
[ -n "$DEJA" ] && { NEUFS_T="$(printf '%s\n' "$NEUFS_T" | grep -vxF "$DEJA" || true)"; NEUFS_E="$(printf '%s\n' "$NEUFS_E" | grep -vxF "$DEJA" || true)"; }
N_T="$(printf '%s\n' "$NEUFS_T" | grep -c . || true)"; N_E="$(printf '%s\n' "$NEUFS_E" | grep -c . || true)"
case "$N_T" in ''|*[!0-9]*) N_T=0 ;; esac; case "$N_E" in ''|*[!0-9]*) N_E=0 ;; esac
if [ "$N_T" -ge 2 ] || [ "$N_E" -ge 1 ]; then
  printf '%s\n%s\n' "$NEUFS_T" "$NEUFS_E" | grep -v '^$' >> "$REG_LOTS" 2>/dev/null   # réclamé UNE fois
  MISSION_EC="no"; [ -f "$PROJ/MISSION.md" ] && grep -qi 'EN COURS' "$PROJ/MISSION.md" 2>/dev/null && MISSION_EC="yes"
  TAPE="?"
  if [ "$MISSION_EC" = "no" ] && [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
    case "$TF" in
      claude) DERNIER_U="$(jq -c 'select(.type == "user") | .message.content
                 | if type == "string" then . else ([.[]? | select(.type? == "text") | .text] | join("\n")) end' \
                 "$TRANSCRIPT" 2>/dev/null | grep -v '^""$' | grep -v '^"<' | tail -1 | jq -r '.' 2>/dev/null || true)" ;;
      codex)  DERNIER_U="$(jq -c 'select(.type == "event_msg" and .payload.type? == "user_message") | .payload.message' \
                 "$TRANSCRIPT" 2>/dev/null | grep -v '^""$' | grep -v '^"<' | tail -1 | jq -r '.' 2>/dev/null || true)" ;;
      *)      DERNIER_U="" ;;
    esac
    # 2026-10-30 : le dernier ACCORD (U = message tapé · A = réponse cliquée) répondait-il à un 🧾 RÉCAP (K) ?
    # Suite d'événements dans l'ordre du transcript ; K compte seulement s'il précède l'accord, depuis l'accord d'avant.
    case "$TF" in
      claude) SEQ="$(jq -r 'if .type == "user" then (.message.content
                 | if type == "string" then (if (. == "" or startswith("<")) then empty else "U" end)
                   else ( if ([.[]? | select(.type? == "text") | .text | select(. != "" and (startswith("<") | not))] | length) > 0 then "U"
                          elif ([.[]? | select(.type? == "tool_result") | (.content | tostring) | select(test("answered"; "i"))] | length) > 0 then "A"
                          else empty end ) end)
               elif .type == "assistant" then
                 (if ([.message.content[]? | select(.type? == "text") | .text | select((contains("🧾") and contains("RÉCAP")) or (contains("🧭") and contains("CADRAGE D")))] | length) > 0 then "K" else empty end)
               else empty end' "$TRANSCRIPT" 2>/dev/null || true)" ;;
      codex)  SEQ="$(jq -r 'if .type == "event_msg" and .payload.type? == "user_message" then
                 ((.payload.message // "") as $m | if ($m | startswith("<send_user_message_question_reply>")) then "A"
                   elif ($m == "" or ($m | startswith("<"))) then empty else "U" end)
               elif .type == "event_msg" and .payload.type? == "agent_message" then
                 (if ((.payload.message // "") | ((contains("🧾") and contains("RÉCAP")) or (contains("🧭") and contains("CADRAGE D")))) then "K" else empty end)
               else empty end' "$TRANSCRIPT" 2>/dev/null || true)" ;;
      *)      SEQ="" ;;
    esac
    RECAP_REPONDU="$(printf '%s\n' "$SEQ" | awk '$0=="K"{k=1} $0=="U"||$0=="A"{last=k; k=0} END{print (last ? "oui" : "non")}')"
    if [ "$TF" = claude ] || [ "$TF" = codex ]; then
      if grep -qiE 'VALI[DT]E[[:space:]]+(TOUS|(P[0-9]+_)?T[0-9])|INT[ÉE]GRER' <<< "$DERNIER_U" \
         || [ "$RECAP_REPONDU" = "oui" ]; then TAPE="oui"; else TAPE="non"; fi
    fi
  fi
  if [ "$TAPE" = "non" ]; then
    MISS12="$MISS12
  ⓬ Lot créé sans accord sur un récap — ce tour a fait naître :
$(printf '%s\n%s\n' "$NEUFS_T" "$NEUFS_E" | grep -v '^$' | head -8 | sed 's/^/       • /')
     et le dernier accord du fondateur (« $(printf '%s' "$DERNIER_U" | tr '\n' ' ' | cut -c1-60) ») ne répondait à aucun
     🧾 RÉCAP. Un chiffre, « go reco » ou un clic vaut accord seulement après le récap (décision Brieg 2026-10-30).
     Le gate passe APRÈS l'écriture : il ne supprime rien. Dis-le au fondateur en clair, montre le 🧾 RÉCAP de ce qui
     existe maintenant, et propose : 1️⃣ garder · 2️⃣ ANNULER (tu retires les seuls fichiers/commit de ce tour) ·
     3️⃣ MODIFIER."
  fi
fi
[ "$PROFIL" = socle ] && MISS12=""   # profil socle : pas de lots ni d'épics

ONLY10="no"
# 2026-11-06 : un tour d'attente qui finit sur `⏳ EN COURS` sans aucune liste 🥾 n'appelle, lui non plus, aucune suite
# du fondateur — même sortie globale que RAS (les reçus 🔟 à ⓮ lui survivent).
SORTIE_ATTENTE=""
if [ -n "$WAIT_L" ] && ! grep -q '🥾' <<< "$MSG"; then SORTIE_ATTENTE="yes"; fi
if [ -n "$RAS_L" ] || [ -n "$SORTIE_ATTENTE" ]; then
  [ -z "$MISS10$MISS11$MISS12$MISS13$MISS14$MISS16" ] && exit 0
  ONLY10="yes"
fi
MISS10="$MISS10$MISS11$MISS13$MISS14$MISS16"

# MODE C de /demo (2026-08-30) — « je joue la démo dans ton Chrome, tu regardes ». Chaque
# tour d'exécution est un pas de la démo, annoncé `🎥 EN DIRECT — étape n/N`. C'est le cas
# `🥾 RAS` canonique de Sherpa (« en pleine action ») : le tour n'appelle aucune suite, la
# suite c'est le pas suivant.
#
# ⚠️ SORTIE GLOBALE, PAS UNE ENTRÉE DANS $HOLDERS — et c'est tout l'enjeu. $HOLDERS
#   n'exempte que les reçus 1️⃣→4️⃣ (cf. §PORTÉE en en-tête) ; 5️⃣ (📖 Légende) et 6️⃣
#   (🧾 SOLDE) s'appliquent quand même. Mis dans $HOLDERS, ce marqueur n'aurait donc rien
#   acheté contre les deux seuls reçus qui mordent réellement pendant une narration :
#     • un simple `🟡 le bouton met 3 s à répondre` dans un pas → blocage sur 5️⃣ EN PLEIN
#       DIRECT, pendant que le fondateur regarde son navigateur ;
#     • un ticket créé au pas 3 → `NEW_ART` non vide dès le pas 4, donc réclamation du
#       🧾 SOLDE plusieurs tours AVANT le compte-rendu qui doit le porter.
#   S'y ajoutait l'effet de compteur : cette alternance blocage/relâche (MAX_CONSEC=1)
#   consomme le fusible MAX_SESSION, qui aurait sauté avant le compte-rendu final — donc
#   pile sur le tour où la liste Sherpa complète est EXIGÉE par la doctrine.
#
# Le compte-rendu final (`🏁 DÉMO JOUÉE`) n'est, lui, PAS exempté : c'est une fin d'action,
# il DOIT porter sa liste 🥾 avec sa 📖 Légende et son 🧾 SOLDE.
if grep -qiE '🎥[[:space:]]*[*_]*[[:space:]]*EN DIRECT' <<< "$MSG"; then
  exit 0
fi

# --- 1. Notation des options (décision Brieg 2026-08-29) --------------------------
# `①②③` est rendu comme un GLYPHE TEXTE : à la taille de la police, chiffre minuscule qui
# n'est pas lisible de façon fiable. `1️⃣` est rendu comme un
# EMOJI : grand, coloré, lisible à toute taille. Notation canonique des gabarits = keycap ;
# le gate reste TOLÉRANT aux quatre formes pour qu'aucun vieux gabarit ne casse.
#
# Alternatives LITTÉRALES, pas une plage : chaque motif est une suite d'octets UTF-8 fixe,
# donc le match fonctionne même sous locale C — contrairement à `[①-⑩]`, dont le comportement
# dépend de LC_ALL. C'est un durcissement de portabilité (Mac / PC / WSL), pas du cosmétique.
# ⚠️ Ne PAS écrire `[0-9]️?⃣` : un quantificateur portant sur un caractère multi-octets (VS16)
# n'est pas fiable d'un grep à l'autre.
KEYCAP='1️⃣|2️⃣|3️⃣|4️⃣|5️⃣|6️⃣|7️⃣|8️⃣|9️⃣'
LEGACY='①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩'
OPT="($KEYCAP|$LEGACY|[1-9][.)]|\\[[1-9]\\])"

# --- 2. Comptage des options ------------------------------------------------------
# Forme longue : options ancrées en DÉBUT DE LIGNE, comptées seulement dans la QUEUE du
# message (à partir du 1er 🥾) — sinon une liste numérotée traînant ailleurs dans la réponse
# validerait un bloc Sherpa vide.
TAIL="$(printf '%s\n' "$MSG" | awk '/🥾/{f=1} f')"
STEPS_LONG="$(printf '%s\n' "$TAIL" | grep -cE "^[[:space:]]*$OPT[[:space:]]" || true)"
[ -z "$STEPS_LONG" ] && STEPS_LONG=0

# Forme courte : 1️⃣ 2️⃣ 3️⃣ INLINE sur une ligne 🥾. On prend le MAXIMUM sur toutes les lignes
# portant un 🥾 — pas la première : un message peut mentionner 🥾 en prose (« j'ajoute le bloc
# 🥾 ») avant de rendre le vrai bloc plus bas, et prendre la première ligne bloquerait alors
# un rendu parfaitement conforme.
STEPS_SHORT=0
while IFS= read -r L; do
  [ -z "$L" ] && continue
  C="$(printf '%s' "$L" | grep -oE "$KEYCAP|$LEGACY" | wc -l | tr -d ' ')"
  [ -z "$C" ] && C=0
  [ "$C" -gt "$STEPS_SHORT" ] && STEPS_SHORT="$C"
done <<EOF
$(printf '%s\n' "$MSG" | grep '🥾' || true)
EOF

# Forme HYBRIDE (raté réel du 2026-10-14) : `🥾 1️⃣ …` puis `2️⃣ …` à la ligne. STEPS_LONG ignore
# la ligne 🥾 (elle ne commence pas par une option) et STEPS_SHORT ne regarde qu'elle : 1 + 1 ne
# faisait jamais 2, et une liste lisible était refusée pour sa mise en page.
STEPS_HYB="$(printf '%s\n' "$TAIL" | head -1 | grep -oE "$KEYCAP|$LEGACY" | wc -l | tr -d ' ')"
STEPS_HYB=$(( ${STEPS_HYB:-0} + STEPS_LONG ))
[ "$STEPS_HYB" -gt "$STEPS_SHORT" ] && STEPS_SHORT="$STEPS_HYB"

# Forme longue dès qu'il y a ≥2 options ancrées ; sinon forme courte (SHERPA.md : la forme
# courte n'a PAS de footer, donc seul le reçu 1️⃣ s'y applique).
if [ "$STEPS_LONG" -ge 2 ]; then FORME="longue"; else FORME="courte"; fi

MISSING=""

# --- 3. Un autre réflexe tient-il le sol ? ---------------------------------------
# Ces rendus SONT des fins d'action structurées et décidables : la carte de clôture finit sur
# `→ GO CLÔTURE · ON FAIT ENSEMBLE · STOP`, la carte de mission sur son équivalent, le bloc
# /demo EST le call-to-action (et il a déjà son propre gate). Les doubler d'un bloc 🥾
# violerait la règle propre de Sherpa (« jamais en double ») — et un gate qui contredit la
# méthodologie qu'il sert est un gate qu'on débranche.
HELD="no"
HOLDERS='🪞[[:space:]]*ECHO'
HOLDERS="$HOLDERS"'|🎚️.*MODÈLE'
HOLDERS="$HOLDERS"'|🪧[[:space:]*_]*CAIRN'   # le gras toléré (07/12)
HOLDERS="$HOLDERS"'|🧭[[:space:]]*CARTE D.AUTONOMIE'
HOLDERS="$HOLDERS"'|🧭[[:space:]]*RÉCONCILIATION'
HOLDERS="$HOLDERS"'|(🔥|🌊)[[:space:]]*FLOW'   # 🔥 depuis le 30/11 (C-012) ; 🌊 reste lu dans les anciens textes
HOLDERS="$HOLDERS"'|🔍[[:space:]*_]*VALIDATION'
HOLDERS="$HOLDERS"'|🧹[[:space:]*_]*CARTE DE CLÔTURE'
HOLDERS="$HOLDERS"'|🚀[[:space:]*_]*CARTE DE MISSION'
# 2026-10-30 (le fondateur) : une décision déjà affichée en fin de réponse — le 🧾 RÉCAP (accord de lot) ou les 🛤️ CHEMINS
# (choix de route) — EST la liste de choix ; un 🥾 derrière la doublerait.
HOLDERS="$HOLDERS"'|🧾[[:space:]*_]*RÉCAP'
HOLDERS="$HOLDERS"'|🛤️[[:space:]*_]*CHEMINS'

grep -qE "$HOLDERS" <<< "$MSG" && HELD="yes"

# Le RAPPORT DE MISSION, lui, n'est PAS exempté — régime allégé. Le fondateur a nommé « mission
# terminée » comme un de ses cas de douleur. Le gabarit porte bien sa liste de fin
# (🔧🅰 CE QUI T'ATTEND, effort + porteur affichés) mais PAS de 💡 Reco — exactement ce qu'il
# réclame, et au pire moment : après plusieurs sessions, quand il a le moins de contexte.
RAPPORT="no"
grep -qE '🚀[[:space:]*_]*RAPPORT DE MISSION' <<< "$MSG" && { RAPPORT="yes"; HELD="yes"; }
# Même régime pour le RAPPORT BRIEG de Cap (2026-10-14) : 16 §6bis dit que son bloc 🎯 EST la liste
# Sherpa de la fin de batch et interdit d'en ajouter une seconde. Exiger un 🥾 ici forçait le doublon
# que la doctrine interdit (mesuré à l'audit conso). La 💡 Reco reste due ; 5️⃣ s'applique toujours.
grep -qE '📋[[:space:]*_]*RAPPORT BRIEG' <<< "$MSG" && { RAPPORT="yes"; HELD="yes"; }

# --- 3ter. Reçu ⓯ — une décision affichée parle la grammaire Sherpa (décision Brieg 2026-11-06) ---------------
# Le 🧾 RÉCAP, les 🛤️ CHEMINS et le GO binaire d'🪞 ECHO tiennent lieu de liste (pas de 🥾 en double) — mais chacun
# avait SON visuel (« → VALIDE TOUS · MODIFIER · STOP », « oui / non »…), et le fondateur ne reconnaissait plus un tour qui
# l'attend. Le fondateur (06/11) : « que la décision que tu me proposes soit présentée de la même manière visuelle que sherpa
# le fait ». Exigé : au moins une option numérotée (keycap 1️⃣ de préférence ; `1.` toléré comme partout) + une 💡.
# ECHO n'appelle une décision que si RETIRE ou REMPLACE n'est pas « rien » (sinon il informe, et la session avance).
MISS15=""
if [ "$RAPPORT" = "no" ]; then
  DECIDE=""
  grep -qE '🧾[[:space:]*_]*RÉCAP|🛤️[[:space:]*_]*CHEMINS' <<< "$MSG" && DECIDE="yes"
  if grep -qE '🪞[[:space:]]*ECHO' <<< "$MSG" \
     && [ -n "$(grep -E 'JE RETIRE|JE REMPLACE' <<< "$MSG" | grep -viE ':[[:space:]*_]*rien')" ]; then
    DECIDE="yes"
  fi
  if [ -n "$DECIDE" ]; then
    N_DEC="$(printf '%s\n' "$MSG" | grep -cE "^[[:space:]]*($KEYCAP|$LEGACY|[1-9][.)])" || true)"
    case "$N_DEC" in ''|*[!0-9]*) N_DEC=0 ;; esac
    if [ "$N_DEC" -lt 1 ] || ! grep -q '💡' <<< "$MSG"; then
      MISS15="
  ⓯ Décision hors grammaire Sherpa — ton 🧾 RÉCAP / 🛤️ CHEMINS / GO 🪞 ECHO attend le fondateur, mais pas sous la forme
     qu il reconnaît d un coup d œil. Termine-le par des options numérotées et une reco :
       1️⃣ {VALIDE TOUS | chemin 1 | GO} — {ce qui se passe alors}
       2️⃣ {MODIFIER | chemin 2 | NON} — {ce qui se passe alors}
       💡 Reco : {N} — {raison en une ligne}"
    fi
  fi
fi
[ "$PROFIL" = socle ] && MISS15=""   # profil socle : RÉCAP / CHEMINS / ECHO sont des rendus de la méthode

# --- 3bis. Tour d'ATTENTE — aucune liste exigée (lot A « Sherpa plus léger », Brieg 2026-10-23) ---
# 2026-11-06 : plus MUET — le reçu ⓮ (§0quater bis) exige alors la ligne `⏳ EN COURS`, en dernier. Ce bloc garde
# seulement la dispense de liste 🥾, pour que le refus accuse le bon manque (le ⏳), pas « aucune liste de choix ».
# Mesuré sur 7 jours : 71 relances sur 188 étaient « aucune liste de choix » sur des tours qui ATTENDENT
# un résultat de fond (passe de bancs, migration, agent). Le tour n'appelle aucune suite : la suite,
# c'est la notification. Exiger un `🥾 RAS` là ne coûtait qu'une réponse de plus. Seulement si une tâche
# de fond tourne VRAIMENT (même lecture que le reçu ⓫) — un tour qui s'arrête sans rien attendre doit
# toujours sa liste. Sous Codex aucune tâche de fond ne réveille : inchangé.
if [ "$HELD" = "no" ] && [ "$HARNAIS" != codex ] && [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ] \
   && ! grep -q '🥾' <<< "$MSG"; then
  N_FOND="$(fond_en_cours)"
  case "$N_FOND" in ''|*[!0-9]*|0) ;; *) HELD="yes" ;; esac
fi

# --- 4. Reçus 1️⃣ → 4️⃣ (la liste de choix elle-même) ------------------------------
if [ "$RAPPORT" = "yes" ]; then
  # Un rapport de 7 sections + UNE ligne de reco n'est pas une liste en double.
  if ! grep -q '💡' <<< "$MSG"; then
    MISSING="$MISSING
  2️⃣ 💡 Reco — le rapport de mission dit ce qui reste, pas PAR QUOI REPRENDRE. Ajoute :
     💡 Reco : {par quoi reprendre} — {raison en une ligne}"
  fi
elif [ "$HELD" = "no" ]; then
  if ! grep -q '🥾' <<< "$MSG"; then
    MISSING="$MISSING
  1️⃣ 🥾 — aucune liste de choix. Le fondateur ne doit jamais avoir à demander « et maintenant ? ».
     Forme longue : 🥾 SHERPA — et maintenant ? ({projet}) puis les options.
     Forme courte (micro-action) : 🥾 1️⃣ {choix} · 2️⃣ {choix} · 3️⃣ {choix}"
  elif [ "$STEPS_LONG" -lt 1 ] && [ "$STEPS_SHORT" -lt 1 ]; then
    # 2026-10-23 (lot A) : UNE option suffit — quand la suite est évidente, en inventer une seconde
    # était du remplissage (17 relances « liste trop maigre » sur 7 jours).
    MISSING="$MISSING
  1️⃣ Liste vide — le 🥾 ne porte aucune option. Une option = 1️⃣ {action en langage simple} — {pourquoi}."
  fi

  if [ "$FORME" = "longue" ]; then
    if ! grep -q '💡' <<< "$MSG"; then
      MISSING="$MISSING
  2️⃣ 💡 Reco — il manque ta recommandation. Une liste sans reco n'est pas décidable. Ajoute :
     💡 Reco : 1️⃣ d'abord ({raison}) — ou 2️⃣ si tu veux du rapide sans effort"
    fi
    # 2026-11-30 (C-012) : 💬 ouvre aussi une phrase qui explique le but d'un geste. Le pied se reconnaît donc à sa
    # ligne (💬 en tête, avec sa sortie de secours) ou à ❓ — jamais à un 💬 n'importe où dans la réponse.
    if ! grep -qE '❓|^💬.*(/oops|/problem|OUI · NON)' <<< "$MSG"; then
      MISSING="$MISSING
  3️⃣ 💬 Footer — il manque la sortie de secours (le « pas compris ! » du fondateur). Ajoute :
     💬 Feedback ? 🩹 /oops (erreur ou truc pas compris → ledger) · ❓ « explique N »"
    fi
    if ! grep -qE '🚨|🔴|🟡|🟢' <<< "$MSG"; then
      MISSING="$MISSING
  4️⃣ Échelle d'importance absente — chaque option porte 🚨 bloquant · 🔴 important ·
     🟡 utile · 🟢 optionnel. Sans elle, le fondateur ne sait pas par quoi commencer."
    fi
    if ! grep -qE '⚡|🔧' <<< "$MSG"; then
      MISSING="$MISSING
  4️⃣ Échelle d'effort absente — chaque option porte ⚡ (j'exécute, c'est le DÉFAUT), 🧪 (à
     mesurer d'abord) ou 🔧 {jeton} (hors de ma main — l'un des 8 : compte · paiement ·
     identité · dns · suppression · cgu · auth · mesure)."
    fi
  fi
fi

# --- 5. Reçu 5️⃣ — la légende des priorités (décision Brieg 2026-08-29) ------------
# Exigée dès qu'un glyphe d'importance apparaît, MÊME sous une échappatoire : une réponse
# sans aucun de ces glyphes n'a rien à légender (exiger la légende là serait du bruit sans
# bénéfice pédagogique), mais dès qu'ils sont là, le fondateur doit pouvoir les lire sans les avoir
# mémorisés. Le ⚑ est la partie qu'il a demandée explicitement et qui manquait à SHERPA.md :
# les échelles y étaient DÉFINIES, mais leur FINALITÉ — ce que « tout au vert » débloque —
# n'était écrite nulle part.
#
# ⚠️ CARVE-OUT — deux réflexes utilisent 🟢🟡🔴 sur un AUTRE AXE que la priorité : la bannière
# Mod (« Reco Mod : 🟢 Opus · 🟡 Fable · 🔴 Fable » = quel modèle dépenser) et la carte Cap
# (« 🟢 carte blanche · 🟡 question · 🔴 on le fait ensemble » = degré d'autonomie). Mêmes
# glyphes, sémantique différente : leur coller la légende des PRIORITÉS induirait le fondateur en
# erreur au lieu de l'aider. Trouvé au banc, 2026-08-29.
AXE_AUTRE="no"
grep -qE '🎚️.*MODÈLE|🧭[[:space:]]*CARTE D.AUTONOMIE' <<< "$MSG" && AXE_AUTRE="yes"

# 2026-10-23 (lot A « Sherpa plus léger ») : la légende s'affiche UNE fois par session. Le fondateur l'a lue
# plus haut ; la répéter sous chaque réponse était du poids (21 relances sur 7 jours). Lu dans le
# transcript Claude : un texte d'assistant porte déjà `📖 Légende` et son `⚑`. Sous Codex (rollout) ou
# transcript illisible : inchangé, la légende reste due.
LEGENDE_VUE="no"
if [ "$HARNAIS" != codex ] && [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
  LEGENDES="$(jq -r 'select(.type == "assistant") | .message.content[]? | select(.type? == "text") | .text' "$TRANSCRIPT" 2>/dev/null \
    | grep -F '📖 Légende' 2>/dev/null)"
  grep -qF '⚑' <<< "$LEGENDES" && LEGENDE_VUE="yes"
fi

if [ "$AXE_AUTRE" = "no" ] && [ "$LEGENDE_VUE" = "no" ] && grep -qE '🚨|🔴|🟡|🟢' <<< "$MSG"; then
  # 2026-12-08 : la légende, c'est la ligne « 📖 Légende » (gras toléré), pas n'importe quel 📖 — une ligne de sources
  # (« 📖 J'ai lu directement : … ») faisait croire la légende présente, et la garde réclamait sa « finalité ».
  if ! grep -qE '📖[[:space:]*_]*Légende' <<< "$MSG"; then
    MISSING="$MISSING
  5️⃣ 📖 Légende — tu utilises les glyphes de priorité sans les expliquer. Ajoute, en bas :
     📖 Légende — 🚨 bloque le reste (le faire en 1er libère les autres) · 🔴 fait avancer le
        projet · 🟡 améliore sans bloquer · 🟢 confort, peut attendre.
        ⚑ Zéro 🚨 et zéro 🔴 = la phase est livrable."
  elif ! grep -q '⚑' <<< "$MSG"; then
    MISSING="$MISSING
  5️⃣ ⚑ — la légende est là mais pas sa FINALITÉ. C'est justement ce que le fondateur veut intégrer.
     Termine la légende par : ⚑ Zéro 🚨 et zéro 🔴 = la phase est livrable."
  fi
fi

MISSING_AVANT6="$MISSING"   # profil socle : 6️⃣ et 6⁰ (tickets, épics) calculés puis écartés, voir plus bas
# --- 6. Reçu 6️⃣ — le solde anti-tunnel (décision Brieg 2026-08-29) ----------------
# Détection par l'ÉTAT DU DISQUE, pas par le texte : chercher « je crée un ticket » dans le
# message serait contournable et faux. On ne retient que les artefacts NEUFS (untracked `??`
# ou `A`jouté) — un TODO_ simplement modifié n'est pas un nouveau ticket, et un rename
# TODO_→WIP_/DONE_ est une progression, pas une création (WIP_/DONE_ ne sont pas dans le
# motif). Le registre `.artifacts` garantit qu'un artefact n'est réclamé QU'UNE FOIS : sans
# lui le gate rabâcherait le même ticket à chaque tour et se ferait débrancher.
LEDGER="$STATE_DIR/$SESSION.artifacts"
NEW_ART=""
if git -C "$PROJ" rev-parse --git-dir >/dev/null 2>&1; then
  # `-uall` est LOAD-BEARING : sans lui, git replie un dossier entièrement neuf en une seule
  # ligne `?? specs/` au lieu de lister les fichiers — et un ticket créé dans un dossier neuf
  # échapperait silencieusement à la détection (trouvé au banc, 2026-08-29).
  # 2026-10-28 : la source est TOUR_ART (§0quinquies) — arbre de travail + commits du tour. Avant, un lot
  # commité dans le même tour échappait au solde ; et un `EPIC-*.md` neuf n'était pas dans le motif.
  # 2026-10-29 : ancré sur `specs/` — une COPIE de ticket ailleurs (dossier d'export, pièces de relecture) n'est pas
  # une création (mesuré sur PROJET_D : 4 TODO_ + 1 EPIC-*.md copiés sous review-exports/…/specs/phases/ réclamés).
  CUR="$(printf '%s\n' "$TOUR_ART" \
    | grep -E '^specs/(.*/)?(TODO_|BACKLOG_|OPS_|REWORK_)[^/]*\.md$|^specs/.*\.(bugs|warnings)\.OPEN\.md$|^specs/(.*/)?EPIC-[^/]*\.md$' \
    | grep -v '\.debt\.md$' | sort -u || true)"
  if [ -n "$CUR" ]; then
    SEEN="$(sort -u "$LEDGER" 2>/dev/null || true)"
    NEW_ART="$(printf '%s\n' "$CUR" | grep -vxF "${SEEN:-$(printf '\001')}" || true)"
  fi
fi

SOLDE_OK="no"
if [ -n "$NEW_ART" ]; then
  if ! grep -qE '🧾' <<< "$MSG"; then
    MISSING="$MISSING
  6️⃣ 🧾 SOLDE — ce tour fait apparaître des artefacts neufs :
$(printf '%s\n' "$NEW_ART" | sed 's/^/       • /')
     le fondateur craint le tunnel sans fin, et de la prose rassurante ne prouve rien. Rends :
     🧾 SOLDE — pourquoi ces nouveaux tickets, et pourquoi ça s'arrête
     ➕ Créés : {T###} — {pourquoi, une ligne} → {ce que ça évite}
     ➖ Fermés ce tour : {T###, …}
     📊 Solde du périmètre : {n} ouverts → {n} ouverts ({±n})
     🛑 Borne : rattachés à {epic} · s'arrête à {critère fini et nommé}"
  else
    if ! grep -q '📊' <<< "$MSG"; then
      MISSING="$MISSING
  6️⃣ 📊 — le solde n'est pas CHIFFRÉ. C'est le chiffre qui prouve qu'on ne creuse pas un
     tunnel (le stock baisse — ou il monte, et tu le dis). Ajoute :
     📊 Solde du périmètre : {n} ouverts → {n} ouverts ({±n})"
    fi
    if ! grep -q '🛑' <<< "$MSG"; then
      MISSING="$MISSING
  6️⃣ 🛑 — le solde n'est pas BORNÉ. Sans borne, « ça s'arrête » n'est pas vérifiable. Ajoute :
     🛑 Borne : rattachés à {epic} · s'arrête à {critère FINI et NOMMÉ}
     (« prêt pour la prod » n'est pas un critère d'arrêt — cf. 16_CASCADE §6quinquies.)"
    fi
    grep -q '📊' <<< "$MSG" && grep -q '🛑' <<< "$MSG" && SOLDE_OK="yes"
  fi
else
  SOLDE_OK="yes"   # rien de neuf à solder
fi

# --- 6⁰. 🎯 distance, 🛤️ détour, 📋 tableau d'épic (chantier « exploration encadrée », décision Brieg 2026-10-28) ---
# Le gate ALIMENTE : il mesure (cadence.sh, lecture seule + mémoire dans .git) et met le chiffre dans sa relance.
# Il ne juge jamais si le récit est juste ; il garantit qu'il est là, chiffré, au bon moment.
#   • tickets neufs dans un épic qui déclare son « Prochain résultat utilisable » → `🎯` dû (l'effet sur la distance) ;
#     si la distance MONTE → `🛤️` dû (le bloc DÉTOUR « Nous visions… Nous découvrons… », 16 §6bis) ;
#   • un ticket passé DONE_ dans un épic qui déclare son « Lot initial » → `📋 ÉPIC` dû (tableau de bord de l'épic,
#     demande du fondateur du 28/10 : « il m'est souvent arriver de te demander où on en était »).
# Un épic qui ne déclare rien n'exige rien ici (Sar propose les lignes au premier contact — 25 Règle 3).
HK="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
epic_de() { # epic_de <chemin relatif d'un ticket> → chemin de l'EPIC-*.md de son dossier, s'il existe
  local d; d="$PROJ/$(dirname "$1")"
  find "$d" -maxdepth 1 -type f -name 'EPIC-*.md' 2>/dev/null | grep -v '\.debt\.md$' | head -1
}
if [ -n "$NEW_ART" ] && [ -f "$HK/cadence.sh" ]; then
  T1="$(printf '%s\n' "$NEW_ART" | grep -E '/(TODO|BACKLOG)_P[0-9]+_T[^/]*\.md$' | head -1 || true)"
  EPF=""; [ -n "$T1" ] && EPF="$(epic_de "$T1")"
  if [ -n "$EPF" ] && grep -q '^\*\*Prochain résultat utilisable :\*\*' "$EPF" 2>/dev/null; then
    MES="$(cd "$PROJ" && bash "$HK/cadence.sh" --distance --noter --machine "$(basename "$EPF" .md)" 2>/dev/null || true)"
    D_LIGNE="$(printf '%s\n' "$MES" | grep -v '^#MACHINE' | head -1)"
    if ! grep -q '🎯' <<< "$MSG"; then
      MISSING="$MISSING
  6️⃣ 🎯 — ces tickets changent la distance au prochain résultat utilisable de $(basename "$EPF" .md). Mesuré :
     $D_LIGNE
     Ajoute à ton solde : 🎯 Distance à « {résultat} » : {avant} → {après} tickets"
    fi
    if grep -q 'MONTE=1' <<< "$MES" && ! grep -q '🛤️' <<< "$MSG"; then
      MISSING="$MISSING
  6️⃣ 🛤️ — la distance MONTE ($D_LIGNE). C'est un détour : dis-le avant de continuer.
     🛤️ DÉTOUR — {épic}
     Nous visions : « {résultat} » — {n} tickets restaient.
     Nous découvrons : {le fait, en mots simples}.
     Cela ouvre : {le travail en plus} → {m} tickets avant {résultat} (+{m-n}).
     Puis les 🛤️ CHEMINS (16_CASCADE_AGENTIQUE.md §6bis) et ta reco motivée."
    fi
  fi
fi
REG_TAB="$STATE_DIR/$SESSION.tableaux"
DONES="$(printf '%s\n' "$TOUR_ART" | grep -E '/DONE_P[0-9]+_[TB][^/]*\.md$' | grep -vE '\.(bugs|warnings)\.' || true)"
[ -n "$DONES" ] && [ -s "$REG_TAB" ] && DONES="$(printf '%s\n' "$DONES" | grep -vxF "$(sort -u "$REG_TAB")" || true)"
if [ -n "$DONES" ] && [ -f "$HK/cadence.sh" ]; then
  printf '%s\n' "$DONES" >> "$REG_TAB" 2>/dev/null
  EPF="$(epic_de "$(printf '%s\n' "$DONES" | head -1)")"
  if [ -n "$EPF" ] && grep -q '^\*\*Lot initial :\*\*' "$EPF" 2>/dev/null && ! grep -q '📋 ÉPIC' <<< "$MSG"; then
    TAB="$(cd "$PROJ" && bash "$HK/cadence.sh" --tableau --noter "$(basename "$EPF" .md)" 2>/dev/null | sed 's/^/     /')"
    MISSING="$MISSING
  6️⃣ 📋 — un ticket de $(basename "$EPF" .md) vient de se fermer : le fondateur voit où en est l'épic sans le demander.
     Mets ce tableau en tête de ta liste (mesuré à l'instant, tu peux le recopier tel quel) :
$TAB"
  fi
fi

[ "$PROFIL" = socle ] && MISSING="$MISSING_AVANT6"

# --- 6bis. Reçu 7️⃣ — un 🔧 doit porter un JETON (décision Brieg 2026-09-08) --------
# le fondateur, mesuré : « tu ne prends jamais automatiquement en compte que tu as les autorisations
# MCP et/ou CLI pour Stripe, Resend, Supabase, Vercel […] je dois te le rappeler ». Les CLI
# sont authentifiés (supabase, vercel, stripe, gh) ; le chapeau affirmait pourtant un MCP
# Supabase qui n'existe pas, et la nomenclature définissait `OPS_` comme « non exécutable par
# Claude Code ». Le 🔧 était devenu la sortie de secours par défaut.
#
# Donc : le 🔧 cesse d'être une DESCRIPTION D'EFFORT pour devenir une REVENDICATION
# D'INCAPACITÉ — et une revendication doit être FALSIFIABLE. On n'exige pas « une raison »
# (« hors de ma main : c'est plus simple si tu le fais » passerait, et la frontière se
# rouvrirait) : on exige l'appartenance à la liste FERMÉE de 8 (agents/SHERPA.md).
#
# ⚠️ DES RADICAUX, PAS DES MOTS EXACTS. La formulation naturelle du fondateur est « suppression
# irréversible », pas « destruction » ; il écrira « payer » et « souscrire », pas « paiement ».
# Une liste de jetons qui combat la formulation naturelle est une liste qu'on contourne.
# `identit` évite aussi le piège de l'accent (`\b` sur un caractère accentué n'est pas fiable
# en grep BSD).
#
# ⚠️ ANTI-FAUX-POSITIF — la raison n°1 pour laquelle on débranche cette famille de gates.
# CLAUDE_HOME impose que la sortie de roadmap-board.sh soit COLLÉE, jamais recopiée : un 🔧
# dans un bloc de code, une ligne de tableau ou une citation est une PREUVE CITÉE, pas une
# revendication. On ne les inspecte pas. Le CODE EN LIGNE aussi (raté mesuré le 2026-09-14 :
# une réponse qui citait `🔧 action manuelle ({où})` comme la forme fautive a été bloquée —
# la mise en garde comptée comme la faute). Seul le span qui CONTIENT le 🔧 est retiré : un
# jeton en `code` collé à un 🔧 hors code (« 🔧 `identité` ») reste lu normalement.
#
# Faux négatif assumé : une ligne 🔧 parlant d'un « bug d'auth » passerait. L'erreur va dans le
# sens SÛR (le gate laisse passer). On rétrécit sur ratés mesurés, jamais par anticipation.
#
# ⚠️ LE JETON TOLÈRE SON HABILLAGE MARKDOWN (`identité`, **dns**, _auth_). Raté MESURÉ le
# 2026-09-08, le jour même de la livraison : le gate a bloqué son propre auteur sur la ligne
# « 🔧 `identité` — c'est un KYC », pourtant parfaitement conforme. Écrire un jeton en `code`
# est la façon NATURELLE de le faire en Markdown — c'est même comme ça qu'il est écrit dans la
# table de agents/SHERPA.md. Un gate qui refuse la forme qu'il enseigne se fait débrancher.
#
# ⚠️ LE JETON EST COLLÉ AU 🔧, pas cherché n'importe où sur la ligne. Trouvé au banc le
# 2026-09-08 : « Ouvrir le compte Resend — 🔧 hors de ma main : c'est plus simple si tu le
# fais » PASSAIT, parce que le radical `compte` apparaissait dans la PROSE. Un jeton libre sur
# la ligne ne prouve rien (`compte tenu`, `rendre compte`, `compteur`…) ; collé au glyphe, il
# EST la grammaire documentée : `🔧 {jeton} — {précision}`.
JETONS='compte|paie|payer|souscri|identit|dns|suppression|supprim|destruction|cgu|auth|mesur'
JETONS_LISTE="compte · paiement · identité · dns · suppression · cgu · auth · mesure"
# Liste propre à un produit (socle commun, 13/11) : un radical par ligne, # = commentaire. Le produit la décide, pas l'agent.
if [ -f "$PROJ_RACINE/.claude/neoclast-jetons" ]; then
  # Un radical = des lettres, sans métacaractère d'expression (sûr en locale C comme en UTF-8 : pas de classe accentuée).
  _J="$(grep -vE '^[[:space:]]*(#|$)' "$PROJ_RACINE/.claude/neoclast-jetons" 2>/dev/null | tr -d ' \t' | grep -vE '[][|()*+?.\\^${}/]' || true)"
  [ -n "$_J" ] && JETONS="$(printf '%s\n' "$_J" | paste -sd '|' -)" && JETONS_LISTE="$(printf '%s\n' "$_J" | paste -sd ' ' - | sed 's/ / · /g')"
fi
# Une LÉGENDE énumère la liste au lieu d'en instancier un membre (« 🔧 manuel (compte ·
# paiement · identité · dns · …) ») : ≥3 jetons sur la ligne = légende, pas revendication.
LEGENDE_JETONS="($JETONS).*($JETONS).*($JETONS)"
WRENCH_NU="$(printf '%s\n' "$MSG" | awk '
    /^[[:space:]]*```/ { fence = 1 - fence; next }   # bloc collé  → preuve, pas revendication
    fence             { next }
    /^[[:space:]]*\|/ { next }                       # ligne de tableau → idem
    /^[[:space:]]*>/  { next }                       # citation         → idem
    /^[[:space:]]*📖 Légende/ { next }               # la légende EXPLIQUE le glyphe, n en revendique aucun (07/12)
    { l = $0; gsub(/`[^`]*🔧[^`]*`/, "", l) }        # 🔧 en `code en ligne` → idem (14/09)
    l ~ /🔧/          { print l }
  ' | grep -vE "🔧[[:space:]]*[\`*_]*($JETONS)" | grep -vE "$LEGENDE_JETONS" || true)"

if [ -n "$WRENCH_NU" ]; then
  MISSING="$MISSING
  7️⃣ 🔧 sans jeton — tu revendiques une incapacité sans dire laquelle.$([ "$PROFIL" = methode ] && printf '%s' " Or les CLI sont
     authentifiés : Supabase, Vercel, Stripe, Resend, GitHub sont DANS TA MAIN.")
$(printf '%s\n' "$WRENCH_NU" | sed 's/^[[:space:]]*/       ▸ /' | head -3)
     → Soit c'est un ⚡ : tu l'exécutes, et tu l'annonces en une ligne avant.
     → Soit c'est l'un des jetons de la liste fermée, et tu l'écris : 🔧 {jeton} — {précision}
       $JETONS_LISTE$([ "$PROFIL" = methode ] && printf '%s' "
     Mesure avant de trancher : bash .neoclast/_METHODOLOGY/hooks/capabilities.sh")"
fi

# --- 6ter. Reçu 8️⃣ — un rendu 🪧 CAIRN ferme par « ✅ Tu peux clear » (décision Brieg 2026-09-14)
# le fondateur, mesuré : « assez souvent, je te demande si je peux clear car je ne sais pas si
# NEXT_SESSION est bien clean et prêt pour reprendre parfaitement une nouvelle session ».
# La doctrine « clear jamais retenu » (2026-09-03) était RÉACTIVE : elle disait quoi répondre
# QUAND il demande. Personne n'avait écrit qu'il ne doit jamais avoir à demander. Un rendu 🪧
# est exempté des reçus 1️⃣–4️⃣ (il tient le sol) — c'est précisément pourquoi il lui faut son
# propre reçu : sans lui, la seule fin de tour exemptée serait aussi la seule sans feu vert.
#
# ⚠️ CITÉ ≠ UTILISÉ, dans le sens SÛR : on exige une PRÉSENCE, on n'interdit rien — une
# réponse qui cite la phrase pour l'enseigner passe, et c'est voulu. `🪧 CAIRN — RAS` garde
# son texte (« clear sans filet nécessaire » dit déjà tout).
#
# SINCÉRITÉ : « NEXT_SESSION est propre » affirme un fichier écrit dans CE tour. S'il n'a pas
# bougé depuis 20 min dans le projet courant, la phrase est une promesse, pas un constat —
# refus. La variante « tout est inline » (🗃️ NON) n'affirme aucun fichier : pas de contrôle.
CAIRN_PLEIN="no"
# ⚠️ Pas de CLASSE de caractères multi-octets ici (`[—–-]`) : sous locale C (harnais Codex,
# `env -i`), une classe est un ensemble d'OCTETS et « — » (3 octets) ne matche plus — mesuré le
# 2026-09-14 par harness-portabilite.test.sh. Une alternation est bytewise-sûre.
if grep -qE '🪧[[:space:]*_]*CAIRN' <<< "$MSG" \
   && ! grep -qE '🪧[[:space:]*_]*CAIRN[[:space:]*_]*(—|–|-)[[:space:]]*RAS' <<< "$MSG"; then
  CAIRN_PLEIN="yes"
fi
if [ "$CAIRN_PLEIN" = "yes" ]; then
  if ! grep -qE '[Tt]u peux clear' <<< "$MSG"; then
    MISSING="$MISSING
  8️⃣ ✅ Tu peux clear — le rendu Cairn ne dit pas au fondateur qu'il peut partir ; il ne doit
     JAMAIS avoir à le demander. Une fois NEXT_SESSION.md écrit, ferme par :
     ✅ Tu peux clear — NEXT_SESSION est propre, à tout de suite.
     (🗃️ NON, rien sur disque : ✅ Tu peux clear — tout est inline, à tout de suite.)"
  elif grep -q 'NEXT_SESSION est propre' <<< "$MSG" \
       && [ -z "$(find "$PROJ" -maxdepth 1 -name 'NEXT_SESSION.md' -mmin -20 2>/dev/null)" ]; then
    MISSING="$MISSING
  8️⃣ ✅ Tu peux clear — la phrase affirme un NEXT_SESSION.md propre que ce tour n'a pas
     écrit (aucune modification depuis 20 min dans $PROJ). Écris-le d'abord, puis dis-le."
  fi
fi

# --- 6quater. Reçu 9️⃣ — une question LETTRÉE porte le libellé de chaque option (Brieg 2026-09-16)
# Mesuré le jour même : une session a rendu « Décision A/B — Playwright : CLAUDE.md:475 et :519 se
# contredisent » — et rien d'autre. Le fondateur : « arrives-tu à les trouver ? […] il arrive parfois que
# je sois dans cette situation ». Deux lettres sans libellé, c'est la « question sèche » que
# agents/SHERPA.md interdit (contexte · enjeu · conséquence de CHAQUE option · reco). La règle
# existait ; rien ne la mesurait. Ce reçu la mesure sur sa forme la plus nue : un choix lettré.
#
# Grammaire (étroite, assumée) :
#   • un CHOIX = sur une ligne portant un mot de décision (décision · tranche · choisis · réponds ·
#     choix · option), une paire de lettres `A/B`, `A ou B`, `entre A et B` (lettres A→D) ;
#   • un LIBELLÉ = une ligne qui COMMENCE par la lettre (`A — …`, `**B** : …`, `- A) …`, `option B →`).
#     Pas cherché n'importe où : « Décision A/B — Playwright » contient « B — » sans rien libeller.
#   • CITÉ ≠ UTILISÉ (doctrine du chapeau) : blocs collés, tableaux, citations, `code`, spans « … »
#     ne sont pas inspectés — une réponse qui RAPPORTE la question sèche d'une autre session n'est
#     pas fautive (raté anticipé sur la réponse même qui a motivé ce reçu).
# Faux négatif assumé : « ① ou ② » sans libellé passe (les ① ② mesurés étaient libellés). On
# rétrécit sur ratés mesurés.
CHOIX_LETTRE="$(printf '%s\n' "$MSG" | awk '
    /^[[:space:]]*```/ { fence = 1 - fence; next }
    fence             { next }
    /^[[:space:]]*\|/ { next }
    /^[[:space:]]*>/  { next }
    { l = $0; gsub(/`[^`]*`/, "", l); gsub(/«[^»]*»/, "", l); print l }
  ' | grep -iE '(décision|tranch|choisi|réponds|choix|option)' \
    | grep -oE '(\b[A-D]/[A-D]\b|\b[A-D] ou [A-D]\b|entre [A-D] et [A-D]\b)' | head -1 || true)"
if [ -n "$CHOIX_LETTRE" ]; then
  NUES=""
  MSG_HORS_CODE="$(printf '%s\n' "$MSG" | awk '
      /^[[:space:]]*```/ { fence = 1 - fence; next }
      fence { next }
      { print }')"
  for L in $(printf '%s' "$CHOIX_LETTRE" | grep -oE '\b[A-D]\b' | sort -u); do
    grep -qE "^[[:space:]]*([-*•]|[0-9]️⃣|[①②③④])?[[:space:]]*(option[[:space:]]+)?[*_]*${L}[*_]*[[:space:]]*(:|=|—|–|\)|→)" <<< "$MSG_HORS_CODE" \
      || NUES="$NUES $L"
  done
  if [ -n "$NUES" ]; then
    MISSING="$MISSING
  9️⃣ Question sèche — tu demandes de trancher « $CHOIX_LETTRE » sans dire ce que$NUES EST/SONT.
     Le fondateur ne doit jamais avoir à demander « c est quoi A ? ». Chaque option, sur SA ligne :
       A — {ce que c est} → {ce qui se passe si on la choisit}
       B — {ce que c est} → {conséquence}      💡 Reco : {A ou B}, parce que {raison}
     (agents/SHERPA.md § « jamais de question sèche » — mesuré le 2026-09-16)"
  fi
fi

# --- 7. Registre des artefacts soldés ---------------------------------------------
# Le solde se grave dès que le bloc 🧾 est COMPLET — pas seulement quand tout le reste du tour
# passe. Sinon un tour qui rend un solde impeccable mais rate le footer 3️⃣ ne solderait rien,
# et le même ticket serait re-réclamé au tour suivant : la promesse « un artefact n'est réclamé
# QU'UNE FOIS » (README, SHERPA.md) serait fausse. On ne fait pas une promesse que le code ne
# tient pas.
if [ "$SOLDE_OK" = "yes" ] && [ -n "${CUR:-}" ]; then
  mkdir -p "$STATE_DIR" 2>/dev/null
  { cat "$LEDGER" 2>/dev/null; printf '%s\n' "$CUR"; } | sort -u > "$LEDGER.tmp" 2>/dev/null \
    && mv "$LEDGER.tmp" "$LEDGER" 2>/dev/null
fi

# Arbitrage du reçu 🔟 (calculé au §0bis, avant la sortie `🥾 RAS`). Sous RAS, lui SEUL porte :
# les reçus 1️⃣→9️⃣ calculés plus haut sont dispensés, comme promis. Hors RAS, il s'ajoute aux autres.
if [ "$ONLY10" = "yes" ]; then MISSING="$MISS10$MISS12"; else MISSING="$MISSING$MISS10$MISS12$MISS15"; fi

if [ -z "$MISSING" ]; then
  # Tour conforme : on remet à zéro les blocages CONSÉCUTIFS. Le fusible de session, lui, ne
  # se remet jamais.
  rm -f "$STATE_DIR/$SESSION" 2>/dev/null
  exit 0
fi

# --- 8. État du projet — le gate ALIMENTE, il ne police pas ----------------------
# le fondateur veut que les commandes à fort impact soient proposées. On ne grep PAS la présence
# d'un token `/commande` : un grep vérifie la structure, jamais la pertinence, et il
# apprendrait juste à coller `/clore-session` en décoration à chaque fin de message. À la
# place, le hook FOURNIT l'état pour que la liste soit pertinente.
# ⚠️ `/demo` et `/build-tickets` ne sont JAMAIS suggérés : ce sont des commandes à AUTO-ENTRÉE,
# les proposer comme un bouton à taper contredit frontalement leur doctrine.
HINT=""
add_hint() { HINT="$HINT
     • $1"; }

[ -f "$PROJ/MISSION.md" ] && grep -qi 'EN COURS' "$PROJ/MISSION.md" 2>/dev/null \
  && add_hint "mission EN COURS → /mission (reprendre la vague)"
[ -f "$PROJ/.claude/.carte-blanche-active" ] \
  && add_hint "carte blanche active → /carte-blanche"
# Fraîcheur exigée (décision Brieg 2026-09-03) : un NEXT_SESSION.md périmé (cas mesurés au
# ledger : 5 semaines, 23 commits) re-suggérait /point-reprise à chaque blocage — c'est LA
# mécanique du « point-reprise proposé trop tôt ». -mtime -1 = modifié il y a moins de 24 h.
[ -n "$(find "$PROJ" -maxdepth 1 -name 'NEXT_SESSION.md' -mtime -1 2>/dev/null)" ] \
  && add_hint "NEXT_SESSION.md frais → /point-reprise · /clore-session"
[ -n "$(git -C "$PROJ" status --porcelain 2>/dev/null)" ] \
  && add_hint "arbre git sale → commit (GO COMMIT)"

N_BUGS="$(find "$PROJ" -maxdepth 6 -name '*.bugs.OPEN.md' -not -path '*/node_modules/*' 2>/dev/null | wc -l | tr -d ' ')"
[ "${N_BUGS:-0}" -gt 0 ] && add_hint "$N_BUGS sidecar(s) .bugs.OPEN → bloquant, à solder en premier"
N_TODO="$(find "$PROJ" -maxdepth 6 -name 'TODO_*.md' -not -path '*/node_modules/*' 2>/dev/null | wc -l | tr -d ' ')"
[ "${N_TODO:-0}" -gt 20 ] && add_hint "$N_TODO tickets TODO_ en stock → /triage-backlog"

[ -z "$HINT" ] && HINT="
     • (rien de notable détecté sur ce projet)"

# --- 9. Anti-boucle ---------------------------------------------------------------
# Deux compteurs, sémantiques DISTINCTES. Recopier le MAX_BLOCKS=2 + reset-au-succès de
# validation-gate serait un contresens ici : sur un déclencheur rare ça veut dire « 2 blocages
# par occasion » ; sur un gate qui mord à CHAQUE tour ça devient un nombre de blocages non
# borné sur la session. D'où : 1 consécutif (au pire 1 tour perdu, jamais de wedge) + un
# fusible cumulé qui signale un gate mal calibré au lieu de coincer la session.
mkdir -p "$STATE_DIR" 2>/dev/null
COUNT_FILE="$STATE_DIR/$SESSION"
TOTAL_FILE="$STATE_DIR/$SESSION.total"

# ⚠️ `! -name '.debug'` : le GC de validation-gate.sh efface le mouchard au bout d'un jour,
# alors qu'il est justement fait pour rester posé longtemps et collecter des ratés.
find "$STATE_DIR" -type f ! -name '.debug' -mtime +1 -delete 2>/dev/null

COUNT="$(cat "$COUNT_FILE" 2>/dev/null || echo 0)"
case "$COUNT" in ''|*[!0-9]*) COUNT=0 ;; esac
TOTAL="$(cat "$TOTAL_FILE" 2>/dev/null || echo 0)"
case "$TOTAL" in ''|*[!0-9]*) TOTAL=0 ;; esac

if [ "$COUNT" -ge "$MAX_CONSEC" ]; then
  echo "⚠️  cta-gate: $COUNT blocage(s) consécutif(s) — on laisse passer (anti-boucle)." >&2
  echo "   Reçus toujours manquants :$MISSING" >&2
  rm -f "$COUNT_FILE" 2>/dev/null
  exit 0
fi
if [ "$TOTAL" -ge "$MAX_SESSION" ]; then
  echo "⚠️  cta-gate: $TOTAL blocages sur la session — fusible, le gate se tait." >&2
  echo "   Signal : le gate est probablement mal calibré (cf. mouchard .debug)." >&2
  exit 0
fi

echo $((COUNT + 1)) > "$COUNT_FILE" 2>/dev/null
echo $((TOTAL + 1)) > "$TOTAL_FILE" 2>/dev/null

# --- 10. Blocage -------------------------------------------------------------------
# Ce qui BLOQUE réellement, c'est `exit 2` + la raison sur stderr. Le JSON stdout est
# conservé par symétrie avec validation-gate.sh (son `|| true` dit qu'il n'est pas
# load-bearing).
REASON="🥾 Fin de réponse sans call-to-actions — le fondateur ne doit JAMAIS avoir à demander
« on fait quoi maintenant ? » ni « pas compris ! ».
Il manque :$MISSING

Reprends la main : ferme ta réponse par le bloc Sherpa (agents/SHERPA.md §Format) — options
triées par importance (🚨🔴🟡🟢), effort affiché (⚡ je fais seul · 🔧 {jeton} si c'est l'un des 8 de la liste fermée),
une ligne 💡 Reco, un footer 💬, et la ligne 📖 Légende.

État détecté de ce projet — envisage :$HINT
   (mémo complet « je veux… → commande » : _METHODOLOGY/CARTE_DES_COMMANDES.md)

Une tâche de fond tourne ? Termine par ⏳ EN COURS — {ce qui tourne} · ~{durée} (en dernier).
Personne n attend rien (pur conversationnel) ? Écris à la place : 🥾 RAS — {raison}.
C est au fondateur de répondre ou d agir ? Alors un 🥾 SHERPA, jamais un RAS."

# Un gate qui accuse la mauvaise chose se décrédibilise : quand le 🔟 est le SEUL reçu manquant,
# le tour a peut-être une liste Sherpa parfaite (ou un `🥾 RAS` légitime) — on ne lui reproche
# pas une « fin de réponse sans call-to-actions », on lui dit ce qui manque vraiment.
if [ -n "$MISS10" ] && [ "$MISSING" = "$MISS10" ] && [ -z "$MISS11$MISS13$MISS14$MISS16" ]; then
  REASON="⌨️ Commande sans mode d emploi — le fondateur ne doit JAMAIS coller une commande sans savoir ce
qu elle fait, ni enchaîner sans savoir ce que la précédente a accompli.
Il manque :$MISSING

Le reste de ta réponse n est pas en cause (un « 🥾 RAS — j attends ta commande » reste valable) : corrige ce
qui est nommé ci-dessus, et ne tends qu UNE commande par tour."
fi
# Même souci d'accuser juste pour le ⓫ seul : le tour n'a pas tendu de commande, il a promis un
# retour qu'aucun réveil ne tiendra.
if [ -n "$MISS11" ] && [ "$MISSING" = "$MISS11" ]; then
  REASON="⏰ Promesse de retour non tenue — le fondateur ne doit JAMAIS avoir à te relancer
(« c est bon sur Vercel ? ») après un « je te préviens ».
Il manque :$MISSING"
fi

# 2026-12-26 — ⓰ seul : la fin de réponse n'est pas en cause, c'est le geste rendu qui n'a pas été préparé.
if [ -n "$MISS16" ] && [ "$MISSING" = "$MISS16" ]; then
  REASON="🤖 Geste rendu sans préparation — le fondateur ne doit JAMAIS faire à la main ce que tu sais faire à sa place.
Il manque :$MISSING

Le reste de ta réponse n est pas en cause : fais d abord ce qui est à ta portée, puis rends seulement ce qui reste."
fi

# 2026-11-06 — ⓭ ⓮ ⓯ seuls : le tour ne manque pas de liste, il dit mal QUI a la main.
if [ -n "$MISS13$MISS14$MISS15" ] && [ "$MISSING" = "$MISS13$MISS14" -o "$MISSING" = "$MISS15" -o "$MISSING" = "$MISS13$MISS14$MISS15" ]; then
  REASON="👉 Qui a la main ? — le fondateur doit savoir, en lisant la DERNIÈRE ligne, s il doit agir ou attendre.
Trois fins, une seule par réponse : 🥾 SHERPA (à lui) · ⏳ EN COURS (à toi, en dernier) · 🥾 RAS (personne).
Il manque :$MISSING"
fi

if [ -n "$MISS12" ] && [ "$MISSING" = "$MISS12" ]; then
  REASON="🧾 Création sans accord lisible — un lot ou un épic ne naît que d un mot TAPÉ par le fondateur,
après un récapitulatif qui dit ce qu il crée et ce que ça change pour le prochain résultat utilisable.
Il manque :$MISSING"
fi

# Profil socle : la queue du refus parle du contrat commun, pas de la méthode de dev ; le nom vient du produit.
if [ "$PROFIL" = socle ]; then
  QUI="${NEOCLAST_UTILISATEUR:-}"; [ -n "$QUI" ] || QUI="l’utilisateur"; QUI="${QUI//\//}"
  REASON="$(printf '%s' "$REASON" | awk '/^Reprends la main : ferme ta réponse par le bloc Sherpa/ { skip = 1 }
      skip && /^Une tâche de fond tourne/ { skip = 0; print "Reprends la main : ferme ta réponse par le bloc Sherpa (contrat commun : _METHODOLOGY/socle/SHERPA-FORMAT.md)\n— options triées par importance (🚨🔴🟡🟢), effort affiché (⚡ je fais seul · 🔧 {jeton} de la liste fermée),\nune ligne 💡 Reco, un footer 💬, et la ligne 📖 Légende.\nCorrige en silence : ne parle au fondateur ni de cette garde, ni de hook, ni de jeton ou de liste fermée.\nRéécris simplement ta fin de réponse, comme une première version (socle/SHERPA-FORMAT.md §7).\n" }
      !skip { print }' \
    | sed -e "s/au fondateur/à $QUI/g" -e "s/du fondateur/de $QUI/g" -e "s/[Ll]e fondateur/$QUI/g" -e "s/le fondateur/$QUI/g" \
          -e 's#🩹 /oops (erreur ou truc pas compris → ledger) · ##' \
          -e 's#⚑ Zéro 🚨 et zéro 🔴 = la phase est livrable\.#⚑ Zéro 🚨 et zéro 🔴 = rien d important n attend (ou la finalité propre au produit).#')"
fi

# 2026-11-19 — Sous Codex, le refus N'EST PAS caché : il revient dans la conversation comme un message
# « Hook feedback », affiché côté utilisateur (codex-rs/hooks/src/events/stop.rs, 0.170 : la raison devient
# l'invite de continuation). Le fondateur l'a lu dans une instance (« visuellement c'est très chiant »). Sous Codex, le
# refus tient donc en quelques lignes lisibles par l'humain : ce qui manque, et où lire la forme.
if [ "$HARNAIS" = codex ]; then
  if [ "$PROFIL" = socle ]; then CONTRAT="_METHODOLOGY/socle/SHERPA-FORMAT.md"; else CONTRAT="agents/SHERPA.md §Format"; fi
  REASON="↩︎ Fin à compléter — réécris seulement ta fin de réponse, sans commenter cette relance.$(
    printf '%s' "$MISSING" | awk '/^ ? ?[^ \t]/ && NF { sub(/^[ \t]+/, ""); sub(/\. .*/, "."); printf "\n• %s", $0 }')
Forme : $CONTRAT."
  [ "$PROFIL" = socle ] && REASON="$(printf '%s' "$REASON" | sed "s/le fondateur/$QUI/g")"
fi

printf '%s' "$REASON" >&2
jq -n --arg r "$REASON" '{
  hookSpecificOutput: {
    hookEventName: "Stop",
    permissionDecision: "deny",
    permissionDecisionReason: $r
  }
}' 2>/dev/null || true
exit 2
