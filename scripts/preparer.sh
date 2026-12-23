#!/usr/bin/env bash
# Prépare la machine pour solo, une fois (F2 du premier contact, 02/12/2026) : pose `uv`, puis Python 3.12 et PyYAML
# par `uv` (et `jq` s'il manque), sans toucher au Python du système. Un Mac neuf n'a ni l'un ni l'autre ; le moteur passe par
# `uv run --python 3.12` pour tout ce qui lit des fiches.
#
#   bash scripts/preparer.sh             prépare (télécharge uv depuis astral.sh s'il manque)
#   bash scripts/preparer.sh --verifier  dit seulement ce qui manque ; n'écrit rien, ne télécharge rien (code 1 s'il manque)
#
# Jamais `python3` avant que `uv` soit là : sur un Mac sans les outils pour développeurs d'Apple, `/usr/bin/python3`
# ouvre une fenêtre d'installation au lieu de répondre.
set -u -o pipefail                  # un curl en échec ne passe pas inaperçu derrière `| sh`
MOTEUR="$(cd "$(dirname "$0")/.." && pwd)"
PATH_RECU="$PATH"                    # celui du terminal : sert à dire s'il faut en ouvrir un nouveau
PATH="$PATH:$HOME/.local/bin"       # là où uv et jq se posent, sans droits d'administrateur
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

poser() {                            # comment poser un outil du système ICI ; toujours proposé, jamais lancé d'office
  if [ "$(uname -s)" = "Darwin" ]; then echo "brew install $1"; else echo "sudo apt install -y $1"; fi
}

poser_jq() {                         # jq se pose tout seul (essais du 22/12 : le proposer en pleine installation embrouillait) :
  # le programme officiel, une version fixée, empreinte vérifiée, dans ~/.local/bin ; ni sudo ni Homebrew. Un échec
  # ne bloque rien : le bilan dit alors ce qui manque.
  command -v jq >/dev/null 2>&1 && return 0
  local nom somme t lu
  case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)               nom=jq-linux-amd64; somme=b1c22172dd303f3be49e935aa56aa48a8b7a46e0bc838b4997d3bb451495870f ;;
    Linux-aarch64|Linux-arm64)  nom=jq-linux-arm64; somme=8b85c817833814ddca00a144c33705546355afccf0cf39b188f3cdb48b852309 ;;
    Darwin-x86_64)              nom=jq-macos-amd64; somme=e94b266e3c26690550006abe63152b782280f4e14374accdf04cbde844f00bc0 ;;
    Darwin-arm64)               nom=jq-macos-arm64; somme=2d75340ba57a4b4b4c8708a21c2dc8e958a48aaa8bba13b27f77f6e4c0eca07e ;;
    *) return 1 ;;
  esac
  command -v curl >/dev/null 2>&1 || return 1
  t="$(mktemp -d)" || return 1
  curl -fsSL "https://github.com/jqlang/jq/releases/download/jq-1.8.2/$nom" -o "$t/jq" 2>/dev/null || { rm -rf "$t"; return 1; }
  if command -v sha256sum >/dev/null 2>&1; then lu="$(sha256sum "$t/jq" | cut -d' ' -f1)"
  else lu="$(shasum -a 256 "$t/jq" 2>/dev/null | cut -d' ' -f1)"; fi
  [ "$lu" = "$somme" ] || { rm -rf "$t"; return 1; }
  mkdir -p "$HOME/.local/bin" && chmod +x "$t/jq" && mv "$t/jq" "$HOME/.local/bin/jq"
  local r=$?
  rm -rf "$t"
  hash -r
  return $r
}

outils_la() {                        # git, jq et (hors macOS) la base des fuseaux horaires
  command -v git >/dev/null 2>&1 && command -v jq >/dev/null 2>&1 || return 1
  [ "$(uname -s)" = "Darwin" ] || [ -e "${SOLO_ZONEINFO:-/usr/share/zoneinfo}/Europe/Paris" ]
}

bilan() {                            # un seul bilan, quatre lignes séparées (premier essai sur PC, 22/12/2026) :
  # « machine prête » ne parlait que de uv et de Python ; le diagnostic suivant annonçait une garde inactive (jq).
  echo "🧰 Bilan — ce qui est là, ce qui manque, et ce que ça change :"
  echo "   ① le moteur         ✅ uv et Python 3.12"
  local manque=""
  command -v git >/dev/null 2>&1 || manque="$manque
      ⚠️ git absent : ton assistant marche, mais ton travail n'est pas sauvegardé (aucun retour en arrière) — avec ton accord : $(poser git)"
  command -v jq >/dev/null 2>&1 || manque="$manque
      ⚠️ jq absent : sous Codex, ton assistant ne peut pas être créé ; sous Claude Code, la garde de fin de réponse reste muette — rien à taper : bash $MOTEUR/scripts/preparer.sh le pose tout seul"
  if [ "$(uname -s)" != "Darwin" ] && [ ! -e "${SOLO_ZONEINFO:-/usr/share/zoneinfo}/Europe/Paris" ]; then manque="$manque
      ⚠️ fuseaux horaires absents (tzdata) : les dates et les échéances de ton assistant tomberont en erreur — avec ton accord : $(poser tzdata)"; fi
  if [ -z "$manque" ]; then echo "   ② les outils        ✅ git et jq"; else echo "   ② les outils        à compléter :$manque"; fi
  echo "   ③ ton application   ➖ non vérifiable d'ici : la confiance du dossier et les gardes se constatent à l'ouverture de ton assistant"
  echo "   ④ premier usage     ➖ pas encore joué : il sera vérifié avec toi, sur ton premier travail"
}

suite() {                            # le bon mot selon l'outil installé : `codex` et $installer, ou `claude` et /installer
  local c=0 x=0
  command -v claude >/dev/null 2>&1 && c=1
  command -v codex >/dev/null 2>&1 && x=1
  if [ "$x" = 1 ] && [ "$c" = 0 ]; then echo "cd $MOTEUR && codex, et tape \$installer"
  elif [ "$x" = 1 ] || [ "$c" = 0 ]; then echo "cd $MOTEUR, puis claude et /installer — ou codex et \$installer"
  else echo "cd $MOTEUR && claude, et tape /installer"; fi
}
RESTE="   (ton assistant a lancé ce script pour toi ? Reste dans la conversation : il continue, tu n'as rien à taper.)"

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
  if outils_la; then
    echo "✅ machine prête : uv ($UV) et Python 3.12"
  else
    echo "🟡 le moteur est prêt (uv et Python 3.12), il reste des outils à compléter : lis le bilan"
  fi
  bilan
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

poser_jq                            # sans bruit : rien à décider pour lui

if outils_la; then echo "✅ machine prête."
else echo "🟡 le moteur est prêt, il reste des outils à compléter : lis le bilan."; fi
bilan
case ":$PATH_RECU:" in
  *":$(dirname "$UV"):"*) ;;
  *) echo "👉 ouvre un NOUVEAU terminal (celui-ci ne voit pas encore uv), puis : $(suite)" ; echo "$RESTE" ; exit 0 ;;
esac
echo "👉 ensuite : $(suite)"
echo "$RESTE"
