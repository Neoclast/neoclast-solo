# retrait-moteur.sh — SOURCÉ en tête des hooks qu'une installation MACHINE pose pour tout le HOME (chantier A, 24/10).
# Dans un projet qui porte son propre moteur (<projet>/.neoclast/.manifeste), ce sont les gates DE CE MOTEUR qui gardent
# le projet ; ceux d'une installation machine (GLOBAL chez le mainteneur, sous Claude Code ou Codex) les doubleraient —
# chaque refus deux fois, deux versions de la même règle. Ils se mettent donc en retrait : `exit 0`, muets.
# Un hook du moteur lui-même (sa racine EST ce .neoclast) ne se retire jamais. Ne fait jamais échouer son hook.
# Pas dans methode-ecriture-gate : celui de chaque installation garde SA méthode (GLOBAL n'est pas le moteur) — pas un doublon.
# Usage, en tête du hook :  . "$(dirname "${BASH_SOURCE[0]}")/retrait-moteur.sh" 2>/dev/null || true
_rm_racine="$(cd "$(dirname "${BASH_SOURCE[1]:-$0}")/../.." 2>/dev/null && pwd -P)"
_rm_proj="${CLAUDE_PROJECT_DIR:-}"
[ -n "$_rm_proj" ] || _rm_proj="$(git -C "$PWD" rev-parse --show-toplevel 2>/dev/null || printf '%s' "$PWD")"   # Codex : pas de variable
if [ -n "$_rm_racine" ] && [ -f "$_rm_proj/.neoclast/.manifeste" ]; then
  [ "$_rm_racine" = "$(cd "$_rm_proj/.neoclast" 2>/dev/null && pwd -P)" ] || exit 0
fi
# Socle commun (13/11) : dans une instance qui charge le socle (socle_commun/ + profil « socle »), un hook machine se
# retire SEULEMENT si l'instance branche sa propre copie de CE hook pour CE harnais — sous Claude Code
# (CLAUDE_PROJECT_DIR, hooks-socle.settings.json) — ou sous Codex quand l'instance l'y branche, de confiance et approuvé
# (18/11). Sinon, ou pour un hook que le socle ne porte pas (reprise-ligne,
# validation-gate…), la machine continue de garder : jamais un projet laissé sans garde. La garde machine lit d'ailleurs
# le profil du projet elle-même. Le dépôt d'un moteur (sans profil) reste gardé par la machine.
_rm_nom="$(basename "${BASH_SOURCE[1]:-$0}")"
# Sous Codex (18/11/2026, solo sous Codex) : l'instance branche sa copie dans .codex/hooks.json, mais Codex ne la joue
# que si le projet est DE CONFIANCE et le hook APPROUVÉ (/hooks) — deux faits qu'il écrit dans son config.toml. La
# machine ne se retire que si les deux y sont : sinon, elle continue de garder (jamais une instance laissée sans garde).
_rm_codex_branche() {
  local cfg="${CODEX_HOME:-$HOME/.codex}/config.toml" hj="$_rm_proj/.codex/hooks.json" p
  [ -f "$hj" ] && [ -f "$cfg" ] && grep -qF "socle_commun/_METHODOLOGY/hooks/$_rm_nom" "$hj" 2>/dev/null || return 1
  for p in "$_rm_proj" "$(cd "$_rm_proj" 2>/dev/null && pwd -P)"; do
    awk -v k="[projects.\"$p\"]" '{ l = $0; sub(/^[[:space:]]+/, "", l) } l == k { f = 1; next } l ~ /^\[/ { f = 0 }
      f && l ~ /^trust_level[[:space:]]*=[[:space:]]*"trusted"/ { ok = 1 } END { exit !ok }' "$cfg" 2>/dev/null || continue
    grep -qF "[hooks.state.\"$p/.codex/hooks.json:" "$cfg" 2>/dev/null && return 0
  done
  return 1
}
if [ -n "$_rm_racine" ] && [ -f "$_rm_proj/socle_commun/_METHODOLOGY/socle/MANIFESTE" ] \
   && [ -f "$_rm_proj/socle_commun/_METHODOLOGY/hooks/$_rm_nom" ] \
   && [ "$(tr -d '[:space:]' 2>/dev/null < "$_rm_proj/.claude/neoclast-profil")" = socle ] \
   && { [ -n "${CLAUDE_PROJECT_DIR:-}" ] || _rm_codex_branche; }; then
  [ "$_rm_racine" = "$(cd "$_rm_proj/socle_commun" 2>/dev/null && pwd -P)" ] || exit 0
fi
unset -f _rm_codex_branche
unset _rm_nom
unset _rm_racine _rm_proj
