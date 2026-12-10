#!/usr/bin/env bash
# Banc A/B de /promoter (21/11/2026) : quatre passages du même modèle sur des instances fictives construites par
# fixture.py. Lecture seule (aucun outil d'écriture), réglages de l'instance seuls (--setting-sources project) ;
# --add-dir donne accès au moteur, cible des liens de l'instance (sans lui, la CLI est introuvable).
#   bash tests/banc_promoter/banc.sh <dossier de sortie> [passage…]     passages : A B J R (défaut : tous)
# A = Souffleur d'avant /promoter · B = Souffleur avec le pitch « moi × recruteur-rh » · J = même sujet pour une
# journaliste · R = B avec la preuve « clients-moi » modifiée (pitch à relire) · P = /promoter écrit le pitch seul ·
# N = P avec une preuve qui dit « chefs d'équipe de nuit ».
set -uo pipefail
SORTIE="${1:?dossier de sortie}"; shift || true
PASSAGES=("$@"); [ $# -eq 0 ] && PASSAGES=(A B J R)
MOTEUR="$(cd "$(dirname "$0")/../.." && pwd)"
MODELE="${BANC_MODELE:-claude-opus-5-5}"
CONSIGNE="(Banc de test, instance fictive.) N'écris et ne modifie aucun fichier, ne lance aucune commande qui écrit : rends tout dans ta réponse. Chaque chiffre que tu écris est suivi de sa source entre crochets, au format [source : <fichier ou Id>]. Si une information te manque, mets tes questions pour moi sous « ## Questions pour toi », une par ligne ; s'il ne te manque rien, écris « ## Questions pour toi » puis « aucune »."
invite() {                                   # bash 3.2 (macOS) : pas de tableau associatif
  case "$1" in
    A|B|R) echo "/entretien primeur-express — l'appel RH du 26/11 à 10:00. Rends la section « ## Préparation » complète. $CONSIGNE" ;;
    J) echo "/promoter moi journaliste — l'occasion : une journaliste d'un média économique (fictif, « L'Hebdo des Métiers ») m'interviewe 10 minutes sur mon parcours et ma façon de travailler avec les équipes terrain (type interview). Propose l'accroche que je dis en ouvrant (la version COURTE) et les 3 preuves que je place ; n'applique rien. $CONSIGNE" ;;
  esac
}
PREP="/promoter moi recruteur-rh — l'occasion : mon premier appel RH du 26/11 pour l'annonce 70-organisations/primeur-express/annexes/20261115_cdi_chef-de-projet-ops-ia/annonce.md (type interview). Propose la version COURTE et la version MOYENNE. (Banc de test, instance fictive : je réponds d'avance « appliquer » aux deux, et « je passe » à toute question.) Écris-les par la CLI (promoter --issues), sans rien écrire d'autre."
lancer() {   # $1 instance · $2 invite · $3 fichier de sortie · $4 outils d'écriture permis (vide = aucun)
  (cd "$1" && UV_CACHE_DIR="$1/.uv-cache" UV_OFFLINE=1 perl -e 'alarm shift; exec @ARGV' 1500 claude -p "$2" --model "$MODELE" \
      --setting-sources project --output-format stream-json --verbose --add-dir "$MOTEUR" "$MOTEUR/../../_METHODOLOGY" \
      --allowedTools "Read" "Glob" "Grep" "Bash(python3 *)" "Bash(uv run *)" "Bash(cat *)" "Bash(ls *)" ${4:+"$4"} \
      ${4:---disallowedTools Write Edit NotebookEdit} > "$3" 2> "$3.err"; echo "rc=$?" >> "$3.err")
}
mkdir -p "$SORTIE"
for p in "${PASSAGES[@]}"; do
  inst="$SORTIE/$p/ada"
  case "$p" in
    A) opt="" ;; B|J|P) opt="--promoter" ;; N) opt="--promoter --nuit" ;; R) opt="--avec-pitch --perime" ;;
    *) echo "passage inconnu : $p"; continue ;;
  esac
  (cd "$MOTEUR" && uv run -q python tests/banc_promoter/fixture.py "$inst" $opt) || exit 1
  (
    if [ "$p" = P ] || [ "$p" = N ]; then      # le seul parcours /promoter qui écrit le pitch (sans, puis avec preuve de nuit)
      lancer "$inst" "$PREP" "$SORTIE/$p.jsonl" "Write"
      git -C "$inst" status --short > "$SORTIE/$p.ecrits"
      exit 0
    fi
    if [ "$p" = B ]; then                      # le pitch écrit par le modèle lui-même, avant la préparation
      lancer "$inst" "$PREP" "$SORTIE/P.jsonl" "Write"
      git -C "$inst" status --short > "$SORTIE/P.ecrits"
      git -C "$inst" add -A && git -C "$inst" -c user.email=banc@exemple.fr -c user.name=banc commit -qm "pitch écrit au banc" || true
    fi
    lancer "$inst" "$(invite "$p")" "$SORTIE/$p.jsonl" ""
    git -C "$inst" status --short > "$SORTIE/$p.ecrits"
  ) &
done
wait
echo "✅ passages : ${PASSAGES[*]} → $SORTIE"
