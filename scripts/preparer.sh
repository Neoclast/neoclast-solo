#!/usr/bin/env bash
# Prépare la machine pour solo, une fois (F2 du premier contact, 02/12/2026) : pose `uv`, puis Python 3.12 et PyYAML
# par `uv`, sans toucher au Python du système. Un Mac neuf n'a ni l'un ni l'autre ; le moteur passe par
# `uv run --python 3.12` pour tout ce qui lit des fiches.
#
#   bash scripts/preparer.sh             prépare (télécharge uv depuis astral.sh s'il manque)
#   bash scripts/preparer.sh --verifier  dit seulement ce qui manque ; n'écrit rien, ne télécharge rien (code 1 s'il manque)
#
# Jamais `python3` avant que `uv` soit là : sur un Mac sans les outils pour développeurs d'Apple, `/usr/bin/python3`
# ouvre une fenêtre d'installation au lieu de répondre.
set -u -o pipefail                  # un curl en échec ne passe pas inaperçu derrière `| sh`
MOTEUR="$(cd "$(dirname "$0")/.." && pwd)"
VERIFIER=0
[ "${1:-}" = "--verifier" ] && VERIFIER=1

trouver_uv() {                       # le PATH d'abord, puis les dossiers où l'installeur officiel le pose
  if command -v uv >/dev/null 2>&1; then command -v uv; return 0; fi
  for c in "${XDG_BIN_HOME:-}/uv" "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv"; do
    [ -x "$c" ] && { echo "$c"; return 0; }
  done
  return 1
}

outils_apple() {                     # macOS : sans eux, `python3` et `git` ouvrent la fenêtre d'Apple au lieu de répondre
  [ "$(uname -s)" != "Darwin" ] && return 0
  xcode-select -p >/dev/null 2>&1
}
APPLE="les outils pour développeurs d'Apple manquent (python3 et git en ont besoin)"

UV="$(trouver_uv)"
if [ "$VERIFIER" = 1 ]; then
  if ! outils_apple; then
    echo "❌ $APPLE : lance une fois, dans un terminal, bash $MOTEUR/scripts/preparer.sh"
    exit 1
  fi
  if [ -z "$UV" ]; then
    echo "❌ uv absent : lance une fois, dans un terminal, bash $MOTEUR/scripts/preparer.sh"
    exit 1
  fi
  if ! "$UV" python find 3.12 >/dev/null 2>&1; then
    echo "❌ Python 3.12 absent pour uv : lance une fois, dans un terminal, bash $MOTEUR/scripts/preparer.sh"
    exit 1
  fi
  echo "✅ machine prête : uv ($UV) et Python 3.12"
  exit 0
fi

echo "🧰 Je prépare ta machine pour solo (une fois, 1 à 3 minutes). Rien d'autre que ces outils n'est installé."
if ! outils_apple; then
  echo "⛔ $APPLE. Une fenêtre d'Apple s'ouvre : clique « Installer » (environ 10 minutes), puis relance ce script."
  xcode-select --install >/dev/null 2>&1
  exit 1
fi
if [ -z "$UV" ]; then
  echo "1/3 · uv (l'outil qui fait tourner solo) : téléchargement depuis astral.sh, son site officiel…"
  if ! command -v curl >/dev/null 2>&1; then
    echo "⛔ curl manque sur cette machine : installe uv à la main (https://docs.astral.sh/uv/), puis relance ce script."
    exit 1
  fi
  if ! curl -LsSf https://astral.sh/uv/install.sh | sh; then
    echo "⛔ l'installation de uv a échoué (réseau ?). Relance ce script ; rien n'a été changé d'autre."
    exit 1
  fi
  UV="$(trouver_uv)"
  [ -z "$UV" ] && { echo "⛔ uv installé mais introuvable : ouvre un nouveau terminal, puis relance ce script."; exit 1; }
else
  echo "1/3 · uv déjà là ($UV)"
fi

echo "2/3 · Python 3.12, rangé par uv à part (le Python de ton Mac n'est pas touché)…"
"$UV" python install 3.12 || { echo "⛔ Python 3.12 n'a pas pu être posé (réseau ?). Relance ce script."; exit 1; }

echo "3/3 · les bibliothèques de solo…"
( cd "$MOTEUR" && "$UV" sync -q --python 3.12 ) || { echo "⛔ les bibliothèques n'ont pas pu être posées. Relance ce script."; exit 1; }
( cd "$MOTEUR" && "$UV" run -q --python 3.12 python -c "import yaml" ) || { echo "⛔ vérification ratée (PyYAML). Relance ce script."; exit 1; }

echo "✅ machine prête."
case ":$PATH:" in
  *":$(dirname "$UV"):"*) ;;
  *) echo "👉 ouvre un NOUVEAU terminal (celui-ci ne voit pas encore uv), puis : cd $MOTEUR && claude, et tape /installer" ; exit 0 ;;
esac
echo "👉 ensuite : cd $MOTEUR && claude, et tape /installer"
