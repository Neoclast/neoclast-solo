#!/usr/bin/env bash
# codex-pointeurs.sh — la partie GÉNÉRIQUE de l'adaptateur Codex, commune à la méthode et à un produit compagnon
# (18/11/2026, chantier « site ↔ produits », lot 1 É1 : un seul adaptateur, décision du fondateur).
#
# Ce qu'il fait : écrire, pour Codex, des POINTEURS — une commande devient une skill (SKILL.md), une fiche d'agent un
# rôle (.toml), un gate une entrée de hooks.json. Il ne sait rien de l'endroit où il écrit ni de la marque : tout
# arrive en arguments. Les mesures sur lesquelles il repose (format des skills, des agents, de hooks.json, approbation
# positionnelle des hooks) sont consignées dans _METHODOLOGY/harness/harness-codex.sh, son premier appelant.
#
# Deux usages :
#   • sourcé (harness-codex.sh)     : les fonctions cxp_* ;
#   • exécuté (moteur un produit compagnon) : bash codex-pointeurs.sh <skill|agent|hook-present|hook-ajoute> …
#     (même contrat, une sortie standard ; besoin : bash, et jq pour les hooks — déjà exigés par les gates).
#
# ⚠️ Une sortie de ce fichier change → les skills et agents générés changent partout, et une commande de hook
# changée périme l'approbation que Codex a enregistrée pour elle (clé positionnelle + empreinte). Le banc octet
# (avant/après, chantier 2026-11-18) est la preuve à rejouer.

# cxp_frontmatter <fichier> <clé> — la valeur (une ligne) d'une clé du bloc --- de tête ; vide sinon.
cxp_frontmatter() {
  awk -v k="$2" 'NR == 1 && $0 != "---" { exit } NR == 1 { next } /^---$/ { exit }
    index($0, k ":") == 1 { v = substr($0, length(k) + 2); sub(/^[[:space:]]+/, "", v)
                            gsub(/^"|"$/, "", v); print v; exit }' "$1"
}
# cxp_chaine <texte> — une chaîne entre guillemets, valide en TOML comme en YAML (\ et " échappés).
cxp_chaine() { printf '"%s"' "$(printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"; }

# cxp_poser <cible> <contenu> <marque> — n'écrit que si la cible est absente ou porte la marque. Dit ce qu'il a fait :
# « ecrit », « a-jour » ou « pas-a-nous » (fichier présent sans la marque : on n'y touche pas).
cxp_poser() {
  local cible="$1" contenu="$2" marque="$3"
  if [ -e "$cible" ] && ! grep -qF "$marque" "$cible" 2>/dev/null; then echo "pas-a-nous"; return; fi
  if [ -f "$cible" ] && [ "$(cat "$cible")" = "$contenu" ]; then echo "a-jour"; return; fi
  mkdir -p "$(dirname "$cible")"
  printf '%s\n' "$contenu" > "$cible"
  echo "ecrit"
}

# cxp_preambule <table d'équivalences, telle que l'agent la lira> — le préambule de TOUT pointeur : les recettes et
# les fiches servent les deux harnais et nomment parfois un outil propre à Claude Code ; la traduction pointe la table.
cxp_preambule() {
  printf "Ce fichier sert les deux harnais de la méthode. Tu tournes sous **Codex** : là où il nomme un outil propre à\n"
  printf "Claude Code (AskUserQuestion, Monitor, mode plan, claude-in-chrome, \`~/.claude/…\`, \`.claude/hooks/…\`,\n"
  printf "\`/model fable|opus|sonnet\`, \`/clear\`…), applique la ligne correspondante de\n"
  printf "\`%s\` ; s'il n'y en a pas, dis-le au lieu d'improviser.\n" "$1"
  printf "Une commande \`/nom\` citée se lance ici par \`\$nom\` (la skill du même nom)."
}

# cxp_skill <commande .md> <marque> <commande telle que l'agent la lira> <table d'équivalences lue> — une skill-pointeur.
cxp_skill() {
  local f="$1" marque="$2" lue="$3" equiv="$4" nom
  nom="$(basename "$f" .md)"
  printf -- '---\nname: %s\ndescription: %s\n---\n' "$(cxp_chaine "$nom")" "$(cxp_chaine "$(cxp_frontmatter "$f" description)")"
  printf '<!-- %s — ne pas éditer : la vérité est %s -->\n\n' "$marque" "$lue"
  printf '# /%s\n\n' "$nom"
  printf "Cette compétence exécute la commande NeoClast \`/%s\`. Sa définition complète est le fichier\n" "$nom"
  printf "\`%s\` : lis-le intégralement, puis exécute-le à la lettre.\n" "$lue"
  printf "Là où il écrit \`\$ARGUMENTS\`, mets ce que l'utilisateur a écrit après le nom de la commande.\n\n"
  cxp_preambule "$equiv"
}

# cxp_agent <fiche .md> <name> <marque> <fiche telle que l'agent la lira> <table d'équivalences lue> [bloc modèle]
# — un rôle-pointeur. Le bloc modèle (lignes TOML déjà rendues : commentaire de rang, model, effort) est fourni par
# l'appelant, qui seul sait résoudre un rang contre les modèles du compte ; vide → Codex donne le modèle de la session.
cxp_agent() {
  local f="$1" nom="$2" marque="$3" lue="$4" equiv="$5" bloc="${6:-}" NOM
  NOM="$(basename "$f" .md)"
  printf '# %s — ne pas éditer : la vérité est %s\n' "$marque" "$lue"
  printf 'name = %s\n' "$(cxp_chaine "$nom")"
  printf 'description = %s\n' "$(cxp_chaine "$(cxp_frontmatter "$f" description)")"
  [ -z "$bloc" ] || printf '%s\n' "$bloc"
  printf 'developer_instructions = """\n'
  printf "Tu es %s. Ta fiche complète — identité, mission, règles, format de rendu — est le fichier\n" "$NOM"
  printf "%s. Lis-la intégralement AVANT toute action et applique-la à la\n" "$lue"
  printf "lettre : elle prime sur ces lignes. Si elle est introuvable, dis-le et arrête-toi.\n\n"
  cxp_preambule "$equiv"; printf '\n'
  printf '"""'
}

# cxp_hook_present <hooks.json> <événement> <commande> — vrai si cette commande est déjà déclarée pour cet événement.
cxp_hook_present() {
  [ -f "$1" ] && jq -e --arg e "$2" --arg c "$3" '[.hooks[$e][]?.hooks[]?.command] | index($c)' "$1" >/dev/null 2>&1
}
# cxp_hook_ajoute <hooks.json> <événement> <commande> <délai> [nom affiché] — le hooks.json avec la déclaration
# ajoutée EN FIN de groupe (l'approbation de Codex est positionnelle : on n'insère jamais plus haut), sur la sortie
# standard ; le fichier n'est pas touché (l'appelant sauvegarde puis remplace). Le nom affiché (statusMessage) entre
# dans l'empreinte d'approbation : ne le donner qu'à une déclaration neuve.
cxp_hook_ajoute() {
  local src="$1"; [ -f "$src" ] || src=/dev/null
  { [ "$src" = /dev/null ] && echo '{}' || cat "$src"; } |
    jq --arg e "$2" --arg c "$3" --argjson d "$4" --arg n "${5:-}" '.hooks //= {} | .hooks[$e] //= []
      | .hooks[$e] += [{"hooks":[{"type":"command","command":$c,"timeout":$d} + (if $n != "" then {"statusMessage":$n} else {} end)]}]'
}

# Exécuté (et non sourcé) : la même chose en sous-commandes, pour un appelant qui n'est pas bash.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  set -uo pipefail
  sc="${1:-}"; shift || true
  case "$sc" in
    skill)        [ $# -eq 4 ] || { echo "usage : $0 skill <commande.md> <marque> <commande lue> <équivalences lues>" >&2; exit 2; }
                  cxp_skill "$@"; echo ;;
    agent)        [ $# -ge 5 ] || { echo "usage : $0 agent <fiche.md> <name> <marque> <fiche lue> <équivalences lues> [bloc modèle]" >&2; exit 2; }
                  cxp_agent "$@"; echo ;;
    poser)        [ $# -eq 3 ] || { echo "usage : $0 poser <cible> <marque> <fichier du contenu>" >&2; exit 2; }
                  cxp_poser "$1" "$(cat "$3")" "$2" ;;
    hook-present) [ $# -eq 3 ] || { echo "usage : $0 hook-present <hooks.json> <événement> <commande>" >&2; exit 2; }
                  cxp_hook_present "$@" ;;
    hook-ajoute)  [ $# -ge 4 ] || { echo "usage : $0 hook-ajoute <hooks.json> <événement> <commande> <délai> [nom]" >&2; exit 2; }
                  command -v jq >/dev/null 2>&1 || { echo "jq absent" >&2; exit 3; }
                  cxp_hook_ajoute "$@" ;;
    *) echo "usage : $0 <skill|agent|poser|hook-present|hook-ajoute> …" >&2; exit 2 ;;
  esac
fi
