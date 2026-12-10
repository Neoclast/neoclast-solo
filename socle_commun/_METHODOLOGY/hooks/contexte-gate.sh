#!/usr/bin/env bash
# contexte-gate.sh — à la clôture d'un ticket, un contexte devenu trop lourd se signale UNE fois.
#
# POURQUOI (chantier « conso tokens », mesure du 2026-10-14 — `conso-tokens.sh`) : chaque appel
# RELIT tout le contexte. Sur le parc, du 01 au 14/10, le contexte médian par appel valait 377k et
# 68 % des tokens relus venaient d'appels au-delà de 400k. Le meilleur moment pour repartir d'une
# session légère, c'est la clôture d'un ticket : rien n'est en vol, NEXT_SESSION peut tout porter.
# Simulation (pas une promesse) : clear au 1er commit après 350k → −35 % de volume relu.
#
# Ce que ça REMPLACE (GO Brieg 2026-10-14, plan « conso tokens » — arbitrage 1 = A) : Cairn ne
# proposait jamais un clear sur la seule longueur de conversation (« proposé trop tôt »). Ici ce
# n'est pas une impression : c'est un SEUIL MESURÉ dans le transcript, au SEUL moment sûr (ticket
# clos), et UNE seule fois par dépassement — une ligne, pas un rendu 🪧 complet.
#
# RELANCE VOULUE (une par dépassement) : le protocole de clôture de ticket ne rafraîchit pas
# NEXT_SESSION ; un simple message non bloquant ne pourrait donc pas garantir un clear sûr.
#
# Usage : hook Stop (stdin JSON de Claude Code). Seuil : celui du PROFIL de travail du projet (`profil-travail.sh seuil`,
# lot 2a du 14/10 : Qualité 350k · Équilibré 350k, le défaut · Économe 180k ; Qualité et Équilibré à 400k du
# 30/10 au 16/11, puis 450k, décision du fondateur) ; CONTEXTE_SEUIL le force toujours.
# Abaissé de 350k à 250k le 14/10 (GO du fondateur) : la mesure par levier (`conso-tokens.sh --par-outil`, 07-14/10)
# attribue ~57 % du relu à la conversation qui s'allonge ; 250k est alors le seuil du profil Équilibré, choisi par défaut.
# Relevé à 350k le 19/10 (projet-a-services-C-001, décision du fondateur) : à 250k, chaque séance redémarrait à 85-95k pour
# ~60k de travail utile, et la répétition P0 du 19/10 cleare après presque chaque commande. Le clear se prend en fin
# de lot ; le seuil en est le plafond. Bilan `/usage` du 21/10 : il ne pourra rien attribuer au 350k (jours mêlés).
# Plafond dur seuil + 150k depuis le 19/10 (bloquant 7 de la répétition P0) : le rappel tombe une fois même sans clôture.
# EXIT 0 = rien à dire · 2 = le rappel (stderr) — une fois, puis réarmé sous le seuil.
#
# --harness=codex (PROJET_C C-024, 20/10 — décision du fondateur : « une règle Codex unique ») : sous Codex, la
# compaction automatique frappe EN PLEIN TOUR entre 314k et 428k (28 compactions mesurées, fenêtre 475k) — un rappel à
# 350k/500k n'y sonnerait presque jamais. Sous Codex : seuil = min(profil, 430k), plafond = min(profil + 150k, 445k),
# pour TOUS les modèles et TOUS les profils (Économe : 180k / 330k) — la fenêtre 258k de gpt-6-astra et gpt-6-luna
# n'a pas de cas à part (le rappel n'y sonne pas, dit dans le verdict). État sous CODEX_HOME. Clôture = un commit
# RÉUSSI depuis le début du tour (`.depart` posé par super-harness.sh … contexte, même preuve que
# modele-bascule-gate.sh) — jamais modele-actif.sh, qui lirait des Mo de rollout. Sans l'option : chemin Claude inchangé.
. "$(dirname "${BASH_SOURCE[0]}")/retrait-moteur.sh" 2>/dev/null || true   # moteur dans le projet : une installation machine se retire (24/10)
set -uo pipefail
HARNAIS=claude; [ "${1:-}" = "--harness=codex" ] && { HARNAIS=codex; shift; }
if [ "$HARNAIS" = codex ]; then CONFIG_DIR="${CODEX_HOME:-$HOME/.codex}"; else CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"; fi
STATE_DIR="$CONFIG_DIR/cache/contexte-gate"
ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v jq >/dev/null 2>&1 || exit 0
. "$ICI/transcript-format.sh" 2>/dev/null || exit 0   # tf_contexte : la mesure, par format (C-024, 20/10)

# --taille [dossier] — LECTURE SEULE, hors hook (lot 1 du chantier profils, 2026-10-14) : la taille du
# contexte de la session COURANTE (`CLAUDE_CODE_SESSION_ID`), à défaut de la plus récente du projet, ex.
# « 183k ». Sert à `/securiser-epic` ÉTAPE 00 : au-delà de 150k, la vague se lance en séance neuve (Cairn
# d'abord). Rien si aucun transcript. Mesuré le 14/10 : « la plus récente » seule lisait le transcript
# vide d'un `claude -p "/usage"` lancé juste avant (une session parallèle ferait pareil).
# Sous Codex (C-024, 20/10) : `CODEX_THREAD_ID` (présent dans les commandes shell du fil principal, mesuré) désigne le
# rollout EXACT ; jamais de repli vers un transcript Claude — mesuré le 20/10 : l'étape 00 lancée sous Codex lisait le
# dernier transcript Claude du projet (444k la veille, une coquille vide ce jour-là). Rien de lisible ⇒ stdout vide,
# « mesure indisponible » sur stderr, rc 1 : l'étape 00 ne compte jamais une absence comme 0.
if [ "${1:-}" = "--taille" ]; then
  J=""; QUI="aucun transcript de session pour ce projet"
  if [ -z "${CLAUDE_CODE_SESSION_ID:-}" ] && [ -n "${CODEX_THREAD_ID:-}" ]; then
    J="$(ls -t "${CODEX_HOME:-$HOME/.codex}"/sessions/*/*/*/rollout-*-"$CODEX_THREAD_ID".jsonl 2>/dev/null | head -1)"
    QUI="aucun relevé lisible dans le rollout du fil Codex $CODEX_THREAD_ID (pas encore d'appel, ou compaction à l'instant)"
  else
    J="$(ls "$CONFIG_DIR"/projects/*/"${CLAUDE_CODE_SESSION_ID:-_}".jsonl 2>/dev/null | head -1)"
    if [ -z "$J" ]; then  # « . » ou un sous-dossier : résoudre le chemin avant de l'encoder
      ABS="$(cd "${2:-.}" 2>/dev/null && pwd -P || printf '%s' "${2:-.}")"
      J="$(ls -t "$CONFIG_DIR/projects/$(printf '%s' "$ABS" | sed 's#[^A-Za-z0-9]#-#g')"/*.jsonl 2>/dev/null | head -1)"
    fi
  fi
  V=""; [ -n "$J" ] && V="$(tf_contexte "$J" | awk 'NF { printf "%dk\n", $1 / 1000 }')"
  [ -n "$V" ] && { echo "$V"; exit 0; }
  echo "mesure indisponible — $QUI" >&2
  exit 1
fi

INPUT="$(cat 2>/dev/null || true)"; [ -n "$INPUT" ] || exit 0
champ() { printf '%s' "$INPUT" | jq -r "$1 // empty" 2>/dev/null; }
[ "$(champ '.stop_hook_active')" = "true" ] && exit 0
TRANSCRIPT="$(champ '.transcript_path')"; [ -r "$TRANSCRIPT" ] || exit 0
MSG="$(champ '.last_assistant_message')"
CWD="$(champ '.cwd')"
SESSION="$(champ '.session_id' | tr -c 'A-Za-z0-9._-' '_')"; [ -n "$SESSION" ] || SESSION="inconnue"
# 28/11/2026 (_INCIDENTS/CAS.md famille 4, règle du fondateur du 10/11) : des sessions d'agents inactives depuis plus de
# 24 h qui pèsent ≥ 10 % de la mémoire du Mac — dit UNE fois par session, au premier tour (sessions-ouvertes.sh).
# Ici plutôt qu'un hook neuf : sous Codex, une déclaration nouvelle demanderait une réapprobation /hooks à chacun.
SO_MARQUE="$STATE_DIR/sessions-ouvertes/$SESSION"
if [ "${SESSIONS_OUVERTES:-1}" != 0 ] && [ ! -f "$SO_MARQUE" ] && mkdir -p "${SO_MARQUE%/*}" 2>/dev/null; then
  : > "$SO_MARQUE"
  SO="$(bash "$ICI/sessions-ouvertes.sh" 2>/dev/null)"; SO_RC=$?
  if [ "$SO_RC" = 1 ] && [ -n "$SO" ]; then printf '%s\n' "$SO" >&2; exit 2; fi
fi
# 28/11/2026 (chantier de la tour chez les utilisateurs, lot C) : une boîte noire de la tour d'un PRODUIT, jamais
# annoncée — dite une fois par incident (tour-incident-recent.sh, muet dans l'atelier). Après le rappel des sessions
# oubliées : quand les deux sont dus au même tour, celui-ci parle au tour suivant, aucun n'est perdu.
if [ "${TOUR_INCIDENTS:-1}" != 0 ] && [ -f "$ICI/tour-incident-recent.sh" ]; then   # absent d'un produit avant le lot E : muet
  TI="$(bash "$ICI/tour-incident-recent.sh" 2>/dev/null)"; TI_RC=$?
  if [ "$TI_RC" = 1 ] && [ -n "$TI" ]; then printf '%s\n' "$TI" >&2; exit 2; fi
fi
# Profil (socle commun, 13/11) : même lecture que cta-gate.sh. En `socle`, le rappel parle d'action, pas de ticket,
# et renvoie au contrat commun de reprise ; la mesure, le seuil et le plafond sont identiques.
_PR="$(git -C "${CWD:-.}" rev-parse --show-toplevel 2>/dev/null || printf '%s' "${CWD:-.}")"
PROFIL="${NEOCLAST_PROFIL:-$(tr -d '[:space:]' 2>/dev/null < "$_PR/.claude/neoclast-profil")}"; [ "$PROFIL" = socle ] || PROFIL=methode
# Seuil lu APRÈS le cwd : le profil se range à la racine git du projet (profil-travail.sh), 450k à défaut.
SEUIL="$(bash "$ICI/profil-travail.sh" seuil "${CWD:-.}" 2>/dev/null)"; case "$SEUIL" in ''|*[!0-9]*) SEUIL=450000 ;; esac
PLAFOND=$((SEUIL + 150000))   # PLAFOND DUR, voir plus bas — calculé sur le seuil du PROFIL, avant le plafonnement Codex
if [ "$HARNAIS" = codex ]; then   # C-024 : « le plus bas l'emporte », le profil ou la règle Codex
  # 300k/340k du 20/10 au 16/11 ; relevés à 430k/445k (option 2 du fondateur, 16/11) : sur les 40 dernières sessions
  # Codex (fenêtre 475k), la compaction automatique a frappé vers 447k — 450k n'y aurait plus jamais sonné.
  [ "$SEUIL" -gt 430000 ] && SEUIL=430000
  [ "$PLAFOND" -gt 445000 ] && PLAFOND=445000
fi

# Taille du contexte = le dernier appel du fil PRINCIPAL (un sous-agent a son propre contexte) — tf_contexte,
# transcript-format.sh (même calcul qu'avant pour Claude, recopié à l'octet). Rien = indisponible : on se tait.
read -r CTX _FEN <<<"$(tf_contexte "$TRANSCRIPT")"
case "${CTX:-}" in ''|*[!0-9]*) exit 0 ;; esac

MARQUE="$STATE_DIR/$SESSION"
# PLAFOND DUR (19/10, bloquant 7 de la répétition P0 — GO du fondateur, option A) : au-delà de seuil + 150k, le rappel
# tombe UNE fois même sans clôture de ticket. Mesuré : le T0 est passé de 246k à 491k en un seul tour et s'est
# clos à 555k ; un ticket qui s'étire ne doit pas porter tout ce contexte jusqu'au bout. Marque à part : au plus
# deux rappels par dépassement (la clôture, le plafond), puis réarmés ensemble sous le seuil.
if [ "$CTX" -lt "$SEUIL" ]; then rm -f "$MARQUE" "$MARQUE.plafond" 2>/dev/null; exit 0; fi   # sous le seuil (clear, compaction) : réarmé
AU_PLAFOND=0; [ "$CTX" -ge "$PLAFOND" ] && [ ! -f "$MARQUE.plafond" ] && AU_PLAFOND=1
[ -f "$MARQUE" ] && [ "$AU_PLAFOND" = 0 ] && exit 0                                    # un seul rappel par dépassement

CLOS=0
if [ ! -f "$MARQUE" ] && [ "$HARNAIS" = codex ]; then
  # Sous Codex : HEAD a bougé depuis le début du tour et le reflog dit « commit » (modele-bascule-gate.sh:55-62).
  # Début du tour inconnu (pas de .depart) ⇒ clôture non observable ⇒ seul le plafond peut parler.
  DEPART="$(cat "$CONFIG_DIR/cache/modele-bascule/$SESSION.depart" 2>/dev/null)"
  if [ -n "$DEPART" ] && [ -n "$CWD" ] && [ "$(git -C "$CWD" rev-parse HEAD 2>/dev/null)" != "$DEPART" ] \
     && grep -q '^commit' <<< "$(git -C "$CWD" reflog -1 --format=%gs 2>/dev/null)"; then
    CLOS=1
    # Dépôt à tickets : un DONE_ doit naître dans les commits DU TOUR (départ..HEAD, qui doit descendre du départ).
    if grep -q '/DONE_' <<< "$(git -C "$CWD" ls-files 2>/dev/null)"; then   # <<< : un gros dépôt (13/11) prenait SIGPIPE
      git -C "$CWD" merge-base --is-ancestor "$DEPART" HEAD 2>/dev/null \
        && grep -qE '(^|/)DONE_' <<< "$(git -C "$CWD" log "$DEPART..HEAD" --name-status --format= 2>/dev/null)" || CLOS=0
    fi
  fi
elif [ ! -f "$MARQUE" ]; then
  # Un commit RÉUSSI dans ce tour — même lecture que modele-bascule-gate.sh.
  COMMIT="$(bash "$ICI/modele-actif.sh" "$TRANSCRIPT" 2>/dev/null | sed -n 's/.*commit=\([01]\).*/\1/p')"
  if [ "$COMMIT" = "1" ]; then
    CLOS=1
    # Clôture de ticket : dans un dépôt qui suit la nomenclature (des DONE_ existent), un commit DU TOUR doit
    # faire naître un DONE_. Ailleurs (GLOBAL, dépôt sans tickets), tout commit est une fin d'action.
    # Tous les commits du tour, pas seulement HEAD (B2, 19/10) : le T0 a fini par le DONE_ PUIS un correctif,
    # HEAD ne montrait que le correctif → aucun rappel à 555k. Début du tour = horodatage du dernier message
    # humain (même définition que modele-actif.sh), lu sur 4000 lignes : un tour de T0 dépasse les 600.
    # Sans horodatage (ancien transcript) → HEAD seul, comme avant.
    if [ -n "$CWD" ] && git -C "$CWD" rev-parse --git-dir >/dev/null 2>&1 \
       && grep -q '/DONE_' <<< "$(git -C "$CWD" ls-files 2>/dev/null)"; then
      DEBUT="$(tail -n 4000 "$TRANSCRIPT" 2>/dev/null | jq -r 'select(.isSidechain != true and .type == "user")
        | select((.message.content | type) == "string" or ([.message.content[]? | select(.type == "tool_result")] | length) == 0)
        | .timestamp // ""' 2>/dev/null | tail -1)"
      if [ -n "$DEBUT" ]; then
        grep -qE '(^|/)DONE_' <<< "$(git -C "$CWD" log --since="$DEBUT" --name-status --format= 2>/dev/null)" || CLOS=0
      else
        grep -qE '(^|/)DONE_' <<< "$(git -C "$CWD" show --name-status --format= HEAD 2>/dev/null)" || CLOS=0
      fi
    fi
  fi
fi
[ "$CLOS" = 1 ] || [ "$AU_PLAFOND" = 1 ] || exit 0

mkdir -p "$STATE_DIR" 2>/dev/null
[ "$CLOS" = 1 ] && : > "$MARQUE"
[ "$CTX" -ge "$PLAFOND" ] && : > "$MARQUE.plafond"   # une clôture au-delà du plafond vaut aussi le rappel de plafond
grep -q '🪧 contexte' <<< "$MSG" && exit 0   # déjà dit dans ce tour

K=$((CTX / 1000)); S=$((SEUIL / 1000)); P=$((PLAFOND / 1000))
# Sous Codex, le même texte avec trois retouches (C-024) : le plafond n'est pas « seuil + 150k », clear = nouveau
# fil (pas /clear), et la compaction est nommée. Sous Claude : la sortie d'avant, à l'octet.
codex_txt() {
  if [ "$HARNAIS" = codex ]; then
    sed -e "s#plafond dur dépassé (seuil ${S}k + 150k)#plafond dur dépassé (${P}k sous Codex, avant la compaction automatique)#" \
        -e 's#^     (changement de modèle prévu ? /clear puis /model … — 20_CHOIX §4ter)\.$#     (sous Codex, clear = nouveau fil : /new au terminal, nouvelle conversation dans VS Code ; changement de modèle : nouveau fil puis /model — harness/codex-politique.md).#'
    echo "Sous Codex, la compaction automatique frappe en plein tour (314k à 428k mesurés, fenêtre 475k) : elle résume, elle ne remplace pas NEXT_SESSION.md."
  else cat; fi | socle_txt
}
socle_txt() {
  if [ "$PROFIL" = socle ]; then
    sed -e "s#un ticket vient d'être clos#une action vient d'être commitée#" \
        -e 's#sans clôture de ticket dans ce tour#sans fin d action dans ce tour#' \
        -e '/^(répétition P0 du 19\/10/d' -e '/changement de modèle prévu/d' \
        -e "s#^Chaque appel relit TOUT ce contexte ; un ticket qui s'étire ne doit pas le porter jusqu'au bout#Chaque appel relit TOUT ce contexte ; une longue action ne doit pas le porter jusqu'au bout.#" \
        -e "s#^Le ticket n'est pas clos#L'action n'est pas finie#" -e 's#(ticket en cours, #(action en cours, #' \
        -e 's#prochain ticket, décisions du jour#prochaine action, décisions du jour#' -e 's#Cairn allégé : ##' \
        -e "s#(la clôture du ticket peut encore en donner un, au moment sûr)#(la fin de l'action peut encore en donner un, au moment sûr)#" \
        -e 's#^Doctrine : agents/CAIRN.md § Seuil mesuré\.#Contrat commun : _METHODOLOGY/socle/REPRISE.md.#'
  else cat; fi
}
if [ "$CLOS" = 0 ]; then
  codex_txt >&2 <<EOF
🪧 Contexte à ${K}k tokens : plafond dur dépassé (seuil ${S}k + 150k), sans clôture de ticket dans ce tour.
Chaque appel relit TOUT ce contexte ; un ticket qui s'étire ne doit pas le porter jusqu'au bout
(répétition P0 du 19/10 : le T0 est passé de 246k à 491k en un seul tour, clos à 555k).
Le ticket n'est pas clos : ne coupe aucun geste en deux, mais dans CE tour :
  1. mets NEXT_SESSION.md à jour avec ce qui est EN VOL (ticket en cours, fichiers touchés non commités,
     prochaine étape exacte) — un commit d'abord si une étape est prête ;
  2. ajoute la ligne : 🪧 contexte ${K}k → NEXT_SESSION à jour · ✅ Tu peux clear
     (changement de modèle prévu ? /clear puis /model … — 20_CHOIX §4ter).
Un seul rappel de plafond : rien ne sera redemandé avant que le contexte repasse sous ${S}k
(la clôture du ticket peut encore en donner un, au moment sûr).
Doctrine : agents/CAIRN.md § Seuil mesuré.
EOF
  exit 2
fi
codex_txt >&2 <<EOF
🪧 Contexte à ${K}k tokens (seuil ${S}k) et un ticket vient d'être clos.
Chaque appel relit TOUT ce contexte : c'est le moment le moins cher pour repartir léger
(mesure du 14/10 : 68 % des tokens relus viennent des appels au-delà de 400k).
Dans CE tour :
  1. mets NEXT_SESSION.md à jour (Cairn allégé : où on en est, prochain ticket, décisions du jour) ;
  2. ajoute la ligne : 🪧 contexte ${K}k → NEXT_SESSION à jour · ✅ Tu peux clear
     (changement de modèle prévu ? /clear puis /model … — 20_CHOIX §4ter).
Un seul rappel : rien ne sera redemandé avant que le contexte repasse sous ${S}k.
Doctrine : agents/CAIRN.md § Seuil mesuré.
EOF
exit 2
