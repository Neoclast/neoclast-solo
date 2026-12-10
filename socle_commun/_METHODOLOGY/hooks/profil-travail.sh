#!/usr/bin/env bash
# profil-travail.sh — le profil de travail d'un projet (commande /profil, chantier « profils de travail », lot 2a, 2026-10-14).
#
# POURQUOI : `/usage` du 14/10 — 96 % de la semaine consommés un mardi, 89 % de l'usage à plus de 150k de contexte.
# le fondateur a choisi (14/10) trois profils, Équilibré par défaut. Plan : docs/chantiers/2026-10-14-profils-de-travail.md.
# Le lot 2a réglait DEUX choses : le seuil de clear proposé (lu ici par contexte-gate.sh et modele-bascule-gate.sh)
# et la règle de modèle rappelée à Claude. Sécurisation proportionnelle : lot 2b (sous-commande securisation) ; démo groupée : lot 2c (demo, depuis).
#   qualite    450k · doctrine de modèle actuelle (20_CHOIX §4bis)
#   equilibre  450k · Fable seulement sur un ⛔ moteur de calcul ou paiement            (DÉFAUT)
#   econome    180k · Opus par défaut, Sonnet en session dédiée, Fable seulement sur GO du fondateur
# Équilibré relevé de 250k à 350k le 19/10 (projet-a-services-C-001, décision du fondateur : 250k, posé le 14/10, faisait
# redémarrer chaque séance à 85-95k pour ~60k de travail utile ; le clear se prend en fin de lot, le seuil en est le
# plafond). Qualité et Équilibré ont désormais le même seuil — ils diffèrent par le modèle, la sécurisation, la démo.
# Relevé de 350k à 400k le 30/10 (décision du fondateur : « Repousse le point reprise à 400k tokens »). Économe inchangé.
# Relevé de 400k à 450k le 16/11 (décision du fondateur : « ce seuil doit être fixé à 450k que ce soit sur claude ou sur
# codex » ; sous Codex, 430k — voir contexte-gate.sh). Économe inchangé.
#
# Usage :
#   profil-travail.sh qualite|equilibre|econome [--global] [--projet=<rép>]
#        sans option : le profil du PROJET, rangé à la racine git du dossier → <racine>/.claude/profil-travail
#        --global    : le défaut de la machine → ${CLAUDE_CONFIG_DIR:-~/.claude}/.profil-travail
#   profil-travail.sh herite [--global] [--projet=<rép>]   retire le choix (le projet suit alors le global, le global le défaut)
#   profil-travail.sh etat [rép]    une ligne lisible : profil, d'où il vient, seuil effectif
#   profil-travail.sh seuil [rép]   le seuil en tokens, pour les gates. Priorité : CONTEXTE_SEUIL > projet > global > 450000
#   profil-travail.sh securisation [rép]   « complete » ou « proportionnelle » — lu par /securiser-epic ÉTAPE 1bis (lot 2b).
#                                   Proportionnelle seulement pour Équilibré ou Économe CHOISIS ; Qualité et « aucun
#                                   profil choisi » → complète (décision Brieg 14/10 : réduire la vague d'un projet reste un
#                                   choix explicite).
#          … [rép] --carnet <EPIC>.debt.md   (22/11/2026, PROJET_C-C-033, GO du fondateur) : aucun profil choisi ET le
#                                   DERNIER bloc « 🔒 SÉCURISÉ — AAAA-MM-JJ » du carnet dit « vague : complète » →
#                                   « proportionnelle+sen » (re-sécurisation : le détecteur, plus Sen). Le 1ᵉʳ passage reste
#                                   complet, Qualité aussi, et la vague complète de fin de phase reste due. Carnet absent,
#                                   illisible, sans 🔒 ou dernier 🔒 proportionnel → « complete » (le doute vaut complet).
#   profil-travail.sh demo [rép]    « unitaire », « groupee » ou « groupee-sans-chrome » — lu par validation-gate.sh (reçu ⑤),
#                                   cadence.sh et /demo (lot 2c). Groupée seulement pour Équilibré ou Économe CHOISIS ;
#                                   Qualité et « aucun profil choisi » → unitaire (une démo par épic, à LIVRÉ).
#   profil-travail.sh depuis [rép]  la COUPURE de la file « à démontrer » (epoch) : seuls les épics devenus LIVRÉ après elle
#                                   entrent dans le lot ; le stock d'avant reste au tableau des épics. Rien si la démo n'est
#                                   pas groupée. Écrite UNE fois quand la démo devient groupée (fichier demo-groupee-depuis,
#                                   au même niveau que le profil), gardée d'Équilibré à Économe, retirée par qualite/herite.
#   profil-travail.sh contexte      hook UserPromptSubmit : un profil CHOISI (projet ou global) → une ligne injectée ;
#                                   rien de choisi → silence (le défaut ne coûte aucun token)
# La racine du projet est celle de git, jamais le dossier courant brut : le `cwd` d'un hook suit les `cd` de la session.
# Hors dépôt git, seul le niveau global compte. Contenu illisible ou inconnu → niveau suivant (fail-open : 450k).
#
# PALIER P0 (chantier palier P0, 2026-10-18 — `32_ENVIRONNEMENTS_ET_PALIERS.md` Règle 2) : un POC n'a pas de LIVRÉ à
# grouper — chaque épic se termine au jalon 🎨 MAQUETTE VALIDÉE, démontré au dernier écran. À P0, `demo` rend donc
# `unitaire` QUEL QUE SOIT le profil, `depuis` se tait (pas de file « à démontrer »), et `etat` / `contexte` le disent.
# Le palier se lit par `palier.sh` (le seul lecteur de la méthode) ; illisible ou non déclaré → P1, rien ne change.
[ "${1:-}" != contexte ] || . "$(dirname "${BASH_SOURCE[0]}")/retrait-moteur.sh" 2>/dev/null || true   # appelé en hook : retrait dans un projet moteur (24/10)
set -u
CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
DRAPEAU="$CONFIG_DIR/.profil-travail"

racine() { git -C "${1:-.}" rev-parse --show-toplevel 2>/dev/null; }
lire() { local p; p="$(awk 'NR == 1 { print $1; exit }' "$1" 2>/dev/null)"
  case "$p" in qualite|equilibre|econome) echo "$p" ;; esac; }
resoudre() { # resoudre <rép> → « profil|source|fichier »
  local r p; r="$(racine "${1:-.}")"
  if [ -n "$r" ]; then p="$(lire "$r/.claude/profil-travail")"; [ -n "$p" ] && { echo "$p|projet|$r/.claude/profil-travail"; return; }; fi
  p="$(lire "$DRAPEAU")"; [ -n "$p" ] && { echo "$p|global|$DRAPEAU"; return; }
  echo "equilibre|defaut|"
}
seuil_du() { case "$1" in qualite) echo 450000 ;; econome) echo 180000 ;; *) echo 450000 ;; esac; }
force() { case "${CONTEXTE_SEUIL:-}" in ''|*[!0-9]*) return 1 ;; *) echo "$CONTEXTE_SEUIL" ;; esac; }
seuil() { force || seuil_du "$(resoudre "${1:-.}" | cut -d'|' -f1)"; }
nom() { case "$1" in qualite) echo "QUALITÉ" ;; econome) echo "ÉCONOME" ;; *) echo "ÉQUILIBRÉ" ;; esac; }
modele() { case "$1" in
  qualite) echo "doctrine actuelle, Fable = budget rare (fondation, moteur, paiement, calculs critiques, long-horizon)" ;;
  econome) echo "Opus par défaut · Sonnet pour une session ENTIÈRE de travail mécanique ouverte après un clear (liste fermée 20_CHOIX §2) · Fable seulement sur GO du fondateur" ;;
  *)       echo "Opus par défaut · Fable seulement sur un ⛔ moteur de calcul ou paiement · Sonnet sur la liste fermée (20_CHOIX §2)" ;;
esac; }
securisation_du() { case "$1" in qualite) echo complete ;; *) echo proportionnelle ;; esac; }
securisation_lisible() { case "$1" in
  qualite) echo "vague complète" ;;
  econome) echo "proportionnelle (surface-sensible.sh), proposée en fin de bloc ou dès qu'un ⛔ est touché ; vague complète en fin de phase" ;;
  *)       echo "proportionnelle (surface-sensible.sh) ; vague complète en fin de phase" ;;
esac; }
demo_du() { case "$1" in qualite) echo unitaire ;; econome) echo groupee-sans-chrome ;; *) echo groupee ;; esac; }
demo_lisible() { case "$1" in
  unitaire) echo "une démo par épic, à LIVRÉ" ;;
  groupee-sans-chrome) echo "groupée sans Chrome (script headless + fiche visuelle, Chrome à ta demande) : file « à démontrer » (roadmap-board.sh --file-demo), lot dû à 3 épics ou 3 j, ou à la clôture" ;;
  *) echo "groupée : file « à démontrer » (roadmap-board.sh --file-demo), une démo C par lot, due à 3 épics ou 3 j, ou à la clôture" ;;
esac; }
# La coupure vit au MÊME niveau que le profil qui la porte : un profil de projet a la sienne, le global la sienne.
coupure_de() { case "$1" in projet) echo "$(dirname "$2")/demo-groupee-depuis" ;; global) echo "$CONFIG_DIR/.demo-groupee-depuis" ;; esac; }
poser_coupure() { [ -s "$1" ] || printf '%s %s\n' "$(date +%s)" "$(date '+%Y-%m-%d %H:%M')" > "$1"; }
# est_p0 <rép> : vrai seulement si le projet DÉCLARE P0. palier.sh voisin (GLOBAL) ou celui de la méthode (copie de projet).
PALIER_SH="$(cd "$(dirname "$0")" 2>/dev/null && pwd)/palier.sh"; [ -f "$PALIER_SH" ] || PALIER_SH="${NEOCLAST:-.neoclast}/_METHODOLOGY/hooks/palier.sh"
est_p0() { [ -f "$PALIER_SH" ] && [ "$(bash "$PALIER_SH" "${1:-.}" --defaut P1 2>/dev/null)" = P0 ]; }
source_lisible() { case "$1" in projet) echo "choisi pour ce projet" ;; global) echo "défaut de la machine" ;; *) echo "défaut de la méthode" ;; esac; }

etat() {
  local p src f s; IFS='|' read -r p src f <<<"$(resoudre "${1:-.}")"; s="$(seuil "${1:-.}")"
  echo "⚖️ PROFIL $(nom "$p") — $(source_lisible "$src")${f:+ ($f)} · clear proposé à $((s / 1000))k · modèle : $(modele "$p") · /securiser-epic : $(securisation_lisible "$p")"
  force >/dev/null && echo "   ⚠️ CONTEXTE_SEUIL=$CONTEXTE_SEUIL passe avant le profil : le seuil vient de lui, pas de $(nom "$p")."
  [ "$src" = projet ] && [ -n "$(lire "$DRAPEAU")" ] && echo "   (défaut de la machine : $(nom "$(lire "$DRAPEAU")"))"
  [ "$src" = defaut ] && echo "   (seuil et règle de modèle d'Équilibré actifs — la règle est dans le chapeau, § Mod ; rappelée à chaque message seulement quand un profil est CHOISI)"
  [ "$src" = defaut ] && echo "   (/securiser-epic : vague COMPLÈTE tant qu'aucun profil n'est choisi — la proportionnelle se choisit : /profil equilibre)"
  if [ "$src" = defaut ]; then echo "   🎬 démo : $(demo_lisible unitaire) (aucun profil choisi — la démo groupée se choisit : /profil equilibre)"
  else echo "   🎬 démo : $(demo_lisible "$(demo_du "$p")")"; fi
  est_p0 "${1:-.}" && echo "   🎨 palier P0 : la démo est UNE PAR ÉPIC, au dernier écran (verdict 🎨 MAQUETTE VALIDÉE), quel que soit le profil — la ligne 🎬 ci-dessus reprend au passage P1"
  return 0
}

derniere_vague() { # derniere_vague <carnet> → « complete », « proportionnelle » ou rien : la vague du DERNIER bloc 🔒 daté
  [ -f "$1" ] || return 0
  awk '/^🔒 SÉCURISÉ — [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/ { v = "?"; next }
       v == "?" && /vague[[:space:]]*:[[:space:]]*compl/ { v = "complete" }
       v == "?" && /vague[[:space:]]*:[[:space:]]*proportion/ { v = "proportionnelle" }
       END { if (v == "complete" || v == "proportionnelle") print v }' "$1" 2>/dev/null
}

ACTION="${1:-etat}"; [ $# -gt 0 ] && shift
PORTEE=projet; DOSSIER="."; CARNET=""; prend_carnet=0
for a in "$@"; do
  if [ "$prend_carnet" = 1 ]; then CARNET="$a"; prend_carnet=0; continue; fi
  case "$a" in
  --carnet) prend_carnet=1 ;;
  --carnet=*) CARNET="${a#--carnet=}" ;;
  --global) PORTEE=global ;;
  --projet=*) DOSSIER="${a#--projet=}" ;;
  --projet) ;;
  *) DOSSIER="$a" ;;
esac; done

# Palier P0 : la démo est unitaire et la file « à démontrer » n'existe pas, quel que soit le profil (en-tête).
[ "$ACTION" = demo ] && est_p0 "$DOSSIER" && { echo unitaire; exit 0; }
[ "$ACTION" = depuis ] && est_p0 "$DOSSIER" && exit 0

case "$ACTION" in
  qualite|equilibre|econome|herite)
    if [ "$PORTEE" = global ]; then cible="$DRAPEAU"; mkdir -p "$CONFIG_DIR"
    else
      r="$(racine "$DOSSIER")"
      [ -n "$r" ] || { echo "❌ « $DOSSIER » n'est pas dans un dépôt git : pas de projet où ranger le profil. Pour le défaut de la machine : /profil $ACTION --global" >&2; exit 2; }
      cible="$r/.claude/profil-travail"; mkdir -p "$r/.claude"
    fi
    if [ "$ACTION" = herite ]; then rm -f "$cible"
    else printf '%s %s\n' "$ACTION" "$(date '+%Y-%m-%d %H:%M')" > "$cible"; fi
    # La coupure de la file « à démontrer » : posée UNE fois quand la démo devient groupée, gardée d'Équilibré à Économe
    # (sinon changer de profil viderait la file), retirée quand la démo redevient unitaire à ce niveau.
    if [ "$PORTEE" = global ]; then coupe="$(coupure_de global "$cible")"; else coupe="$(coupure_de projet "$cible")"; fi
    case "$ACTION" in qualite|herite) rm -f "$coupe" ;; *) poser_coupure "$coupe" ;; esac
    etat "$DOSSIER" ;;
  etat)  etat "$DOSSIER" ;;
  seuil) seuil "$DOSSIER" ;;
  securisation) IFS='|' read -r p src f <<<"$(resoudre "$DOSSIER")"
    if [ "$src" != defaut ]; then securisation_du "$p"
    elif [ -n "$CARNET" ] && [ "$(derniere_vague "$CARNET")" = complete ]; then echo "proportionnelle+sen"
    else echo complete; fi ;;
  demo) IFS='|' read -r p src f <<<"$(resoudre "$DOSSIER")"
    if [ "$src" = defaut ]; then echo unitaire; else demo_du "$p"; fi ;;
  depuis) IFS='|' read -r p src f <<<"$(resoudre "$DOSSIER")"
    [ "$src" = defaut ] && exit 0
    [ "$(demo_du "$p")" = unitaire ] && exit 0
    coupe="$(coupure_de "$src" "$f")"
    # Absente ou illisible (profil choisi avant le lot 2c, fichier abîmé) : on la pose MAINTENANT. Jamais 0 : la file
    # avalerait tout le stock d'un coup (mesuré le 14/10 : 22 épics LIVRÉ non signés sur PROJET_D).
    e="$(awk 'NR == 1 { print $1; exit }' "$coupe" 2>/dev/null)"
    case "$e" in ''|*[!0-9]*) rm -f "$coupe"; poser_coupure "$coupe"; e="$(awk 'NR == 1 { print $1; exit }' "$coupe" 2>/dev/null)" ;; esac
    echo "$e" ;;
  contexte)
    command -v jq >/dev/null 2>&1 || exit 0
    IN="$(cat 2>/dev/null || true)"
    c="$(printf '%s' "$IN" | jq -r '.cwd // empty' 2>/dev/null)"
    IFS='|' read -r p src f <<<"$(resoudre "${c:-.}")"
    [ "$src" = defaut ] && exit 0
    ctx="⚖️ PROFIL $(nom "$p") ($(source_lisible "$src")) — clear proposé à $(($(seuil "${c:-.}") / 1000))k · modèle : $(modele "$p") · /securiser-epic : $(securisation_lisible "$p") · démo : $(demo_lisible "$(demo_du "$p")"). La bannière Mod suit ce profil ; l'exclusion dure de Sonnet et les invariants (tsc, témoin négatif, liste ⛔, ✅ VÉRIFIÉ au fondateur) ne bougent pas. Changer : /profil."
    est_p0 "${c:-.}" && ctx="$ctx Palier P0 : la démo est une par épic, au dernier écran (verdict 🎨 MAQUETTE VALIDÉE), quel que soit ce profil."
    jq -n --arg c "$ctx" '{hookSpecificOutput: {hookEventName: "UserPromptSubmit", additionalContext: $c}}' ;;
  *) echo "usage : profil-travail.sh qualite|equilibre|econome|herite [--global] [--projet=<rép>] | etat [rép] | seuil [rép] | securisation [rép] | demo [rép] | depuis [rép] | contexte" >&2; exit 2 ;;
esac
