#!/usr/bin/env bash
# verifications.sh — les VÉRIFICATIONS COMMUNES d'une pull request (demande de fusion) sur ce dépôt.
#
# POURQUOI (11/12/2026) : chaque personne qui a le droit d'écrire ici fusionne elle-même sa pull request dès que ces
# vérifications sont vertes, sans approbation obligatoire. Elles tournent sur GitHub (.github/workflows/verifications.yml),
# identiques pour tous. Les mêmes contrôles que sur la méthode, adaptés à ce produit :
#
#   etiquettes  imprime les étiquettes de la pull request, une par ligne (le détail part sur la sortie d'erreur) :
#               « design » (les pages et gabarits que l'assistant produit) et « socle commun » (un fichier sous
#               socle_commun/ — il vient de la méthode : une telle pull request se refait sur neoclast-product-builder-ia).
#               Elles signalent, elles ne bloquent rien.
#   noms        la garde des NOMS PRIVÉS : aucune ligne ajoutée, aucun chemin, aucun message de commit de la pull
#               request ne porte un nom de la liste (casse ignorée). La liste vient de la variable NOMS_PRIVES (le
#               secret chiffré du dépôt). Liste absente ou vide ⇒ ÉCHEC. Un nom trouvé n'est JAMAIS réécrit dans le
#               journal (ce dépôt est public) : seulement le fichier, la ligne et son numéro dans la liste.
#   retard      AVERTIT (jamais rouge) si la branche n'a pas la dernière version de la base ; l'arrêt se fait à la
#               reprise dans la source.
#   tout        etiquettes, noms et retard ; code 1 si noms rougit. Les tests du moteur sont une étape du workflow.
#
# Usage : bash .github/verifications.sh <etiquettes|noms|retard|tout> --base <réf> [--head <réf>]
#         (depuis la racine du dépôt). EXIT 0 vert · 1 rouge · 2 usage.
# Banc : .github/verifications.test.sh. La garde des noms et l'avertissement sont ceux de la méthode, recopiés tels
# quels (dette notée : une seule source pour les deux, à poser quand un troisième dépôt en aura besoin).
set -uo pipefail

# ── Les chemins du DESIGN (étiquette « design »). Un motif finit par « * » = un préfixe ; sinon, le chemin exact.
DESIGN=(
  "templates/*"
)
SOCLE="socle_commun/"

usage() { echo "Usage : bash .github/verifications.sh <etiquettes|noms|retard|tout> --base <réf> [--head <réf>]" >&2; exit 2; }
CMD="${1:-}"; [ -n "$CMD" ] || usage; shift
REF_BASE=""; HEAD_REF="HEAD"
while [ $# -gt 0 ]; do
  case "$1" in
    --base) [ $# -ge 2 ] || usage; REF_BASE="$2"; shift 2 ;;
    --base=*) REF_BASE="${1#--base=}"; shift ;;
    --head) [ $# -ge 2 ] || usage; HEAD_REF="$2"; shift 2 ;;
    --head=*) HEAD_REF="${1#--head=}"; shift ;;
    *) usage ;;
  esac
done
[ -n "$REF_BASE" ] || usage
case "$CMD" in etiquettes|noms|retard|tout) ;; *) usage ;; esac

RACINE="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "❌ pas dans un dépôt git." >&2; exit 2; }
cd "$RACINE" || exit 2
GITC=(git -c core.quotePath=false)
MB="$("${GITC[@]}" merge-base "$REF_BASE" "$HEAD_REF" 2>/dev/null)" || {
  echo "❌ base « $REF_BASE » ou tête « $HEAD_REF » introuvable (fetch-depth: 0 sur GitHub ?)." >&2; exit 2; }
TOUCHES="$("${GITC[@]}" diff --name-only --no-renames "$MB" "$HEAD_REF")" || { echo "❌ git diff a échoué." >&2; exit 2; }

correspond() { # correspond <chemin> <motif> → 0 si le motif (exact, préfixe « …* » ou glob) couvre le chemin
  case "$2" in
    *\**\**|*\*?*) case "$1" in $2) return 0 ;; esac ;;
    *\*) case "$1" in "${2%\*}"*) return 0 ;; esac ;;
    *) [ "$1" = "$2" ] && return 0 ;;
  esac
  return 1
}

touche_design() {
  printf '%s\n' "$TOUCHES" | while IFS= read -r f; do
    [ -n "$f" ] || continue
    for m in "${DESIGN[@]}"; do correspond "$f" "$m" && { echo "$f"; break; }; done
  done
}

# ═══ etiquettes ═══════════════════════════════════════════════════════════════════════════════════════════════════
etiquettes() {
  local d s
  d="$(touche_design)"; s="$(grep -E "^${SOCLE}" <<< "$TOUCHES" || true)"
  if [ -n "$d" ]; then
    echo "design"
    echo "🏷️  design — $(printf '%s\n' "$d" | grep -c .) fichier(s) du design : l'avis de la référente design se demande (jamais obligatoire)" >&2
    printf '%s\n' "$d" | sed 's/^/     /' >&2
  fi
  if [ -n "$s" ]; then
    echo "socle commun"
    echo "🏷️  socle commun — $(printf '%s\n' "$s" | grep -c .) fichier(s) : le socle vient de la méthode, cette modification ne sera pas reprise ici — refais-la sur neoclast-product-builder-ia" >&2
    printf '%s\n' "$s" | sed 's/^/     /' >&2
  fi
  [ -n "$d$s" ] || echo "🏷️  aucune étiquette : ni design, ni socle commun" >&2
  return 0
}

# ═══ noms ═════════════════════════════════════════════════════════════════════════════════════════════════════════
noms() {
  local liste n
  liste="$(printf '%s\n' "${NOMS_PRIVES:-}" | tr -d '\r' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//' | grep -v '^#' | grep -v '^$' || true)"
  n="$(printf '%s' "$liste" | grep -c . || true)"
  if [ "${n:-0}" -eq 0 ]; then
    echo "❌ noms privés — la liste est ABSENTE ou vide (variable NOMS_PRIVES, le secret du dépôt)."
    echo "   Une garde sans liste ne prouve rien : échec, jamais un passage silencieux."
    return 1
  fi
  local fautes
  # Lignes AJOUTÉES (avec leur numéro dans le nouveau fichier), chemins touchés, messages des commits de la PR.
  fautes="$( {
      "${GITC[@]}" diff --no-color --no-ext-diff --no-textconv -U0 --no-renames "$MB" "$HEAD_REF" | sed 's/^/D/'
      printf '%s\n' "$TOUCHES" | sed 's/^/P/'
      "${GITC[@]}" log --format='%x01%h %B' "$MB..$HEAD_REF" | awk '/^\001/{print "C" substr($0, 2); next} {print "c" $0}'
    } | NOMS_TSV="$liste" perl -CSDA -Mutf8 -ne '
      BEGIN { require Encode; no warnings; @n = grep { length } split /\n/, Encode::decode_utf8($ENV{NOMS_TSV});
              @l = map { lc } @n; $f = ""; $ln = 0; $sha = ""; }
      no warnings; chomp; my $t = substr($_, 0, 1); my $x = substr($_, 1);
      # Le lieu affiché (un chemin peut porter le nom) est MASQUÉ : aucun nom de la liste ne sort dans le journal.
      sub masque { my $s = shift; for my $i (0 .. $#n) { my $q = quotemeta $n[$i]; my $k = $i + 1; $s =~ s/$q/[nom n°$k]/gi } $s }
      sub cherche { my ($ou, $txt) = @_; my $b = lc $txt;
        for my $i (0 .. $#l) { if (index($b, $l[$i]) >= 0) { print "   ▸ " . masque($ou) . " — nom privé n°" . ($i + 1) . " de la liste\n" } } }
      if ($t eq "D") {
        if ($x =~ /^diff --git /) { $f = ""; $dans = 0; next }
        if (!$dans && $x =~ /^\+\+\+ (?:b\/)?(.*)$/) { $f = $1; next }
        if ($x =~ /^@@ -\S+ \+(\d+)/) { $ln = $1; $dans = 1; next }
        if ($dans && $x =~ /^\+(.*)$/s) { cherche("$f:$ln", $1); $ln++; next }
      } elsif ($t eq "P") { cherche("chemin $x", $x) }
      elsif ($t eq "C") { ($sha, my $m) = split / /, $x, 2; cherche("message du commit $sha", $m // "") }
      elsif ($t eq "c") { cherche("message du commit $sha", $x) }
    ' )" || {
    # Une lecture ratée (git, perl) n'est jamais prise pour une pull request propre.
    echo "❌ noms privés — la garde n'a pas pu lire la pull request (git ou perl en échec) : échec, jamais un vert muet."
    return 1
  }
  local lignes; lignes="$("${GITC[@]}" diff --no-color -U0 --no-renames "$MB" "$HEAD_REF" | grep -v '^+++ ' | grep -c '^+' || true)"
  if [ -n "$fautes" ]; then
    echo "❌ noms privés — trouvés dans la pull request (le nom n'est jamais réécrit ici ; la liste est le secret) :"
    printf '%s\n' "$fautes" | sort -u
    echo "   → retire-les (une ligne de commit compte aussi : réécris le message), puis repousse."
    return 1
  fi
  echo "✅ noms privés — aucun des $n nom(s) de la liste dans ${lignes:-0} ligne(s) ajoutée(s), $(printf '%s' "$TOUCHES" | grep -c . || true) chemin(s) et les messages de commit."
  return 0
}

retard() { # n'échoue jamais : un avertissement, l'arrêt se fait à la reprise dans la source
  if "${GITC[@]}" merge-base --is-ancestor "$REF_BASE" "$HEAD_REF" 2>/dev/null; then
    echo "✅ branche à jour de la base."
    return 0
  fi
  local k; k="$("${GITC[@]}" rev-list --count "$HEAD_REF..$REF_BASE" 2>/dev/null || echo "?")"
  local m="Branche en retard : $k commit(s) de la base qu'elle n'a pas. Ramène la dernière version (git merge origin/main), rejoue ton essai, puis fusionne — sinon la reprise dans la source arrêtera cette fusion (ATELIER.md de neoclast-atelier, « Avant de fusionner »)."
  echo "⚠️  $m"
  [ -z "${GITHUB_ACTIONS:-}" ] || echo "::warning title=Branche en retard::$m"
  [ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "⚠️ $m" >> "$GITHUB_STEP_SUMMARY"
  return 0
}


case "$CMD" in
  etiquettes) etiquettes ;;
  noms) noms ;;
  retard) retard ;;
  tout)
    rc=0
    echo "── étiquettes"; etiquettes
    echo "── noms privés"; noms || rc=1
    echo "── branche à jour ?"; retard
    exit "$rc" ;;
esac
