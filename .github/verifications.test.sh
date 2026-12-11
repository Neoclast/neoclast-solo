#!/usr/bin/env bash
# verifications.test.sh — banc de verifications.sh (les vérifications communes d'une pull request de ce dépôt), joué
# dans un dépôt JETABLE avec des noms FICTIFS. Chaque refus a son témoin : un nom présent rougit et n'est jamais réécrit
# (ce dépôt est public), une liste absente rougit, un gabarit reçoit « design », un fichier sous socle_commun/ reçoit
# « socle commun », une branche en retard est AVERTIE (jamais rouge).
# Usage : bash .github/verifications.test.sh — EXIT 0 vert · 1 rouge.
set -uo pipefail
unset NOMS_PRIVES GITHUB_ACTIONS GITHUB_STEP_SUMMARY
V="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/verifications.sh"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
N=0; OK=0
att() { N=$((N + 1)); if [ "$2" = "$3" ]; then OK=$((OK + 1)); printf '  ✅ %s\n' "$1"
        else printf '  ❌ %s — attendu «%s», obtenu «%s»\n' "$1" "$2" "$3"; fi; }
a() { git -C "$R" "$@" >/dev/null 2>&1; }

R="$T/depot"; mkdir -p "$R/templates" "$R/socle_commun" "$R/scripts"
git -C "$R" init -q; a config user.email banc@example.invalid; a config user.name banc; a checkout -q -b main
echo '<p>page</p>' > "$R/templates/page.html"
echo '# format' > "$R/socle_commun/FORMAT.md"
echo 'print(1)' > "$R/scripts/outil.py"
echo '# dépôt fictif' > "$R/README.md"
a add -A; a commit -qm base
BASE="$(git -C "$R" rev-parse HEAD)"
branche() { a checkout -q main; a checkout -q -b "$1"; }
valide() { a add -A; a commit -qm "${1:-modif}"; }
joue() { SORTIE="$(cd "$R" && env "$@" 2>&1)"; CODE=$?; }
LISTE="$(printf '# noms fictifs du banc\nZorglub Industries\n\nÉlodie Fictive\n')"

echo "── noms privés"
branche nom; echo "Rencontre avec ZORGLUB industries mardi." >> "$R/README.md"; valide
joue NOMS_PRIVES="$LISTE" bash "$V" noms --base "$BASE"
att "nom présent (casse changée) → rouge (code 1)"                     1 "$CODE"
att "…le fichier et la ligne sont nommés, avec le numéro dans la liste" 1 "$(grep -c 'README.md:2 — nom privé n°1 de la liste' <<<"$SORTIE")"
att "…⭐ le nom n'est JAMAIS réécrit dans la sortie"                    0 "$(grep -ci 'zorglub' <<<"$SORTIE")"
branche message; echo "ligne neutre" >> "$R/README.md"; valide "note pour Élodie Fictive"
joue NOMS_PRIVES="$LISTE" bash "$V" noms --base "$BASE"
att "nom dans un message de commit → rouge (le n°2)"                   "1 1" "$CODE $(grep -c 'nom privé n°2' <<<"$SORTIE")"
branche chemin; echo x > "$R/scripts/zorglub industries.py"; valide
joue NOMS_PRIVES="$LISTE" bash "$V" noms --base "$BASE"
att "nom dans un chemin → rouge, chemin masqué"                         "1 0" "$CODE $(grep -ci 'zorglub' <<<"$SORTIE")"
branche propre; echo "Une ligne sans rien de privé." >> "$R/README.md"; valide
joue NOMS_PRIVES="$LISTE" bash "$V" noms --base "$BASE"
att "pull request propre → vert (code 0), et il dit ce qu'il a lu"    "0 1" "$CODE $(grep -c 'aucun des 2 nom(s)' <<<"$SORTIE")"
joue bash "$V" noms --base "$BASE"
att "⭐ liste ABSENTE → rouge, jamais un vert muet"                     "1 1" "$CODE $(grep -c 'ABSENTE' <<<"$SORTIE")"

echo "── étiquettes"
branche design; echo '<p>page v2</p>' > "$R/templates/page.html"; valide
att "un gabarit → « design », seule"                                    "design" "$(cd "$R" && bash "$V" etiquettes --base "$BASE" 2>/dev/null | paste -sd, -)"
branche socle; echo '# format v2' > "$R/socle_commun/FORMAT.md"; valide
joue bash "$V" etiquettes --base "$BASE"
att "un fichier sous socle_commun/ → « socle commun », et il renvoie vers la méthode" "socle commun 1" \
    "$(cd "$R" && bash "$V" etiquettes --base "$BASE" 2>/dev/null | paste -sd, -) $(grep -c 'refais-la sur neoclast-product-builder-ia' <<<"$SORTIE")"
a checkout -q propre
att "README seul → aucune étiquette (témoin)"                          "" "$(cd "$R" && bash "$V" etiquettes --base "$BASE" 2>/dev/null | paste -sd, -)"

echo "── branche en retard (avertissement, jamais rouge)"
branche ajour; echo "# a" >> "$R/README.md"; valide
joue bash "$V" retard --base main
att "à jour → code 0, aucun avertissement"                              "0 0" "$CODE $(grep -c 'Branche en retard' <<<"$SORTIE")"
branche enretard; echo "# b" >> "$R/README.md"; valide
a checkout -q main; echo "# publié" > "$R/PUBLIE.md"; valide "v9.9.9-bêta — essai"
joue GITHUB_ACTIONS=true bash "$V" retard --base main --head enretard
att "en retard → AVERTIT (code 0), annotation GitHub"                  "0 1 1" \
    "$CODE $(grep -c '^⚠️  Branche en retard : 1 commit' <<<"$SORTIE") $(grep -c '^::warning title=Branche en retard::' <<<"$SORTIE")"
joue NOMS_PRIVES="$LISTE" bash "$V" tout --base main --head enretard
att "« tout » ne rougit pas pour un retard seul"                       "0 1" "$CODE $(grep -c 'Branche en retard' <<<"$SORTIE")"

echo
echo "═══ $OK/$N scénarios verts ═══"
[ "$OK" -eq "$N" ]
