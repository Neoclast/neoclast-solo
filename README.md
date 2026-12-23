# neoclast-solo

[![tests](https://github.com/Neoclast/neoclast-solo/actions/workflows/tests.yml/badge.svg)](https://github.com/Neoclast/neoclast-solo/actions/workflows/tests.yml)

**L'assistant qui te conduit, pas à pas, vers la liberté que tu recherches.** Il vit sur ton Mac et prend en main ton
quotidien de solopreneur (priorités, courrier, relances, veille, comptes et services) jusqu'où tu veux l'automatiser.
Rien ne part sans toi : aucun envoi, aucun compte créé à ta place.

L'équilibre se mesure à ce que tu réussis : tes objectifs tenus, rien laissé en suspens. Une grosse charge bien
maîtrisée en fait partie, si c'est ton choix.

## La promesse

> « Solo doit mener progressivement son utilisateur vers une autonomie la plus alignée possible sur le mode de vie
> pro/perso que s'est fixé son utilisateur, jusqu'où il souhaite automatiser son quotidien. Solo est l'assistant qui va
> le conduire progressivement vers la liberté qu'il recherche. »
> — le fondateur

> **Bêta.** Solo est fait d'abord pour **un Mac avec Claude Code**. Sur **un PC avec Ubuntu** (seul, ou dans Windows
> par WSL) **et Codex**, un premier essai réel a abouti le 22/12/2026 : l'installation et la première routine
> passent, le reste est peu rodé. Windows sans Ubuntu n'est pas pris en charge. Des choses vont casser : dis-le-nous
> (plus bas), c'est ce qui le fait avancer.

## Ce qu'il te faut avant

- Un Mac, ou un PC avec Ubuntu (seul, ou dans Windows par WSL ; s'il manque, l'installation t'aide à le poser).
- **Claude Code** installé, avec ton abonnement Claude (https://claude.com/claude-code) — ou **Codex**, avec ton
  abonnement ChatGPT (sur PC : voir « Installer sur un PC, avec Codex », plus bas).
- Environ trois quarts d'heure, dont une demi-heure de questions avec ton assistant (et 10 minutes de plus si ton
  Mac doit installer les outils d'Apple). Pas besoin de compte GitHub.

## Installer

Ouvre Claude Code (dans n'importe quel dossier), colle ce texte, et réponds « oui » quand il demande la permission de
lancer la commande :

```text
Installe NeoClast Solo sur mon Mac. Lance ce script tel quel, en une seule commande, puis dis-moi en mots simples ce
qu'il a affiché. S'il demande d'installer les outils d'Apple, attends que je te dise « c'est fait », puis relance
seulement : bash ~/neoclast-solo/scripts/preparer.sh

(
D=https://github.com/Neoclast/neoclast-solo; S="$HOME/neoclast-solo"
[ -e "$S" ] && { echo "⛔ $S existe déjà : je n'y touche pas."; exit 1; }
if xcode-select -p >/dev/null 2>&1 && command -v git >/dev/null; then
  git clone "$D.git" "$S" || exit 1
else
  T="$(mktemp -d)"
  curl -fsSL "$D/releases/latest/download/latest.json" -o "$T/latest.json" &&
  curl -fsSL "$D/releases/latest/download/neoclast-solo.tar.gz" -o "$T/solo.tar.gz" \
    || { echo "⛔ téléchargement impossible (réseau ?) : rien n'est installé."; exit 1; }
  A="$(sed -n 's/.*"sha256": *"\([0-9a-f]\{64\}\)".*/\1/p' "$T/latest.json")"
  [ -n "$A" ] && [ "$(shasum -a 256 "$T/solo.tar.gz" | cut -d' ' -f1)" = "$A" ] \
    || { echo "⛔ empreinte fausse : archive refusée, rien n'est installé."; exit 1; }
  tar -xzf "$T/solo.tar.gz" -C "$HOME" && rm -rf "$T" || exit 1
fi
bash "$S/scripts/preparer.sh"
)

Ensuite, dis-moi d'ouvrir un nouveau terminal et d'y taper : cd ~/neoclast-solo && claude
puis d'accepter la question de confiance du dossier, et de taper /installer.
```

Ce que fait ce texte :
1. **Il récupère solo** dans le dossier `neoclast-solo` de ton dossier personnel. Si ton Mac a déjà les outils
   d'Apple (avec `git`), il copie le dépôt ; sinon, il télécharge la dernière version et **vérifie son empreinte**
   avant de l'ouvrir (une archive abîmée ou modifiée est refusée).
2. **Il prépare ton Mac** (`scripts/preparer.sh`) : il pose `uv`, puis Python 3.12, rangés à part ; le Python de ton
   Mac n'est pas touché. Une fenêtre d'Apple peut s'ouvrir pour les « outils de développement » : clique
   « Installer » (environ 10 minutes), puis dis à Claude « c'est fait ».
3. **Il te dit d'ouvrir solo dans Claude Code** et de taper `/installer`. Claude Code ne peut pas lancer cette
   commande depuis la session où tu as collé le texte : elle n'existe que dans une session ouverte dans le dossier
   de solo. `/installer` te pose quelques questions, une à la fois (« je passe » est toujours possible), puis crée
   ton assistant dans son propre dossier.

### Installer sur un PC, avec Codex

Tu restes dans la fenêtre où tu es : ouvre Codex (l'application ou le terminal, dans n'importe quel dossier), colle
ce texte, et réponds « oui » quand il demande une permission. C'est Codex qui cherche, vérifie et installe ; il ne te
demande qu'une chose à la fois, en te disant où la faire.

```text
Installe NeoClast Solo sur mon ordinateur, sans rien me faire taper que tu puisses faire toi-même.

1. Regarde d'abord où tu tournes et dis-le-moi en une phrase : Windows, Ubuntu dans Windows (WSL) ou Linux. Côté
   Windows, vérifie s'il y a un Ubuntu (wsl.exe -l -q) : si oui, tout se passe DANS Ubuntu, par
   wsl.exe -e bash -lc '…'. S'il n'y en a pas, aide-moi à l'installer avant tout : explique-moi en une phrase ce
   qu'est Ubuntu, puis guide-moi (PowerShell en administrateur : wsl --install -d Ubuntu, un redémarrage peut-être,
   puis un nom et un mot de passe que je choisis et tape moi-même).
   Demande-moi si je veux parler à mon assistant dans l'application de bureau (conseillé) ou dans un terminal. Dans
   l'application, sous Windows, deux réglages sont à mettre sur WSL (Paramètres, Ctrl + ,) : « Agent environment »
   (où tu travailles, c'est celui qui compte) et « Integrated terminal shell » (le terminal affiché) ; puis je ferme
   et je rouvre l'application. Vérifie toi-même que tu es bien dans Ubuntu : uname -s doit répondre Linux.
2. Cherche si Solo est déjà là, dans Ubuntu : ls -d ~/neoclast-solo ~/*/config/instance.yml. Dis-moi lequel de ces
   trois cas tu constates, jamais un autre : « absent » (tu as regardé, rien), « accès refusé » (demande-moi
   l'accès, ne conclus pas « absent »), « déjà là » (propose-moi de le reprendre, ne crée rien en double).
3. S'il est absent, lance dans Ubuntu le script ci-dessous tel quel, en une seule commande, puis lis-moi son bilan
   en mots simples, ligne par ligne. Il pose seul ce qu'il peut (dont jq : ne m'en parle pas). S'il manque encore git
   ou les fuseaux horaires, dis-moi ce que ça change et demande-moi mon accord avant de les installer.
4. Ensuite, lis ~/neoclast-solo/.claude/commands/installer.md et déroule l'installation ici même, dans cette
   conversation, une question à la fois. Mes documents restent dans leur dossier, sur mon ordinateur.

Quand tu as besoin de moi, demande-moi une seule action, en me disant où la faire (répondre ici, cliquer dans
l'application, ou taper dans un terminal), ce qu'elle fait et ce que je dois voir. Ne me demande jamais de capture
d'écran : un mot que je vois à l'écran, ou oui / non, suffit.

(
D=https://github.com/Neoclast/neoclast-solo; S="$HOME/neoclast-solo"
[ -e "$S" ] && { echo "⛔ $S existe déjà : je n'y touche pas."; exit 1; }
T="$(mktemp -d)"
curl -fsSL "$D/releases/latest/download/latest.json" -o "$T/latest.json" &&
curl -fsSL "$D/releases/latest/download/neoclast-solo.tar.gz" -o "$T/solo.tar.gz" \
  || { echo "⛔ téléchargement impossible (réseau ?) : rien n'est installé."; exit 1; }
A="$(sed -n 's/.*"sha256": *"\([0-9a-f]\{64\}\)".*/\1/p' "$T/latest.json")"
[ -n "$A" ] && [ "$(sha256sum "$T/solo.tar.gz" | cut -d' ' -f1)" = "$A" ] \
  || { echo "⛔ empreinte fausse : archive refusée, rien n'est installé."; exit 1; }
tar -xzf "$T/solo.tar.gz" -C "$HOME" && rm -rf "$T" || exit 1
bash "$S/scripts/preparer.sh"
)
```

Ce que ce texte change par rapport au Mac : Codex **repère** d'abord où il tourne (sous Windows, ton dossier
personnel et celui d'Ubuntu sont deux dossiers différents), il **retrouve** une installation existante avant d'en
créer une, et il déroule l'installation **dans la même conversation**. À la fin, il te demandera un seul geste :
ouvrir le dossier de ton assistant dans Codex et répondre « oui » à la question de confiance. C'est là, dans cette
nouvelle conversation, que vous posez d'abord ton projet sur une page (le canevas), puis ton premier savoir-faire. Il ne faut pas de
compte GitHub. Si Codex n'est pas encore installé sur ton PC, installe-le d'abord depuis le site d'OpenAI.

Tu n'as pas Ubuntu ? Ce n'est pas un préalable : colle le texte, Codex te guide pour l'installer. S'il te fait fermer
l'application ou redémarrer, rouvre-la et recolle le même texte : il reprend là où vous en étiez.

⚠️ **N'utilise pas le bouton « Code → Download ZIP » de GitHub** : un ZIP perd les liens internes de solo, qui ne
marche plus ensuite. Le texte ci-dessus fait le bon téléchargement.

**Et GitHub ?** Pas besoin pour commencer. Plus tard, ton assistant te guidera pour créer un compte (gratuit) :
il sert à sauvegarder ton assistant et à demander l'accès au NeoClast Product Builder IA, l'outil pour créer tes applications.

## Un problème, une idée

Ouvre une **issue** sur ce dépôt (onglet « Issues ») : ce que tu faisais, ce qui s'est passé, ce que tu attendais.
Si tu n'as pas de compte GitHub : contact@neoclast.com. Dans solo, `/problem` prépare ce rapport avec toi.
Les contributions de code ne sont pas encore ouvertes : voir `CONTRIBUTING.md`.

## Pour aller plus loin

Ce qui suit décrit le moteur pour qui veut comprendre comment il marche ou le faire évoluer.

### Moteur et données
Le moteur ne contient le nom d'aucun utilisateur (seule la signature de son créateur y figure). Les données vivent dans un dossier à part, l'**instance**, qui porte
`config/instance.yml` (nom de l'assistant, prénom de l'utilisateur, nom de la commande) et `config/comptes.yml`.
Le moteur trouve l'instance par `$SOLO_DONNEES`, sinon en remontant depuis le dossier courant.

```sh
cd <instance> && python3 <neoclast-solo>/scripts/solo.py check
```

### Alignement : le moteur et la zone personnelle
Une instance suit son moteur : tout ce que solo sait faire arrive par la mise à jour, sans geste. Elle ne s'en écarte
que pour une consigne personnelle de son utilisateur que solo ne sait pas encore porter. Cet écart vit dans la **zone
personnelle** : de vrais fichiers aux endroits natifs du harnais (`.claude/skills/<nom>/`, `.claude/commands/<nom>.md`,
`.claude/agents/<nom>.md`), déclarés dans `config/perso.yml` (`solo perso inscrire`) ; la mise à jour n'y touche
jamais. Garder à soi une commande du moteur (avant qu'il la retire) : `solo perso detacher <commande>`, qui fait du
lien un vrai fichier et l'inscrit en un geste. Un écart hors de cette zone est une dérive : `doctor` la signale et propose de réaligner. À chaque mise à
jour, le moteur compare la zone personnelle à ses nouveautés et signale ce qui y ressemble. L'utilisateur choisit :
garder le sien (noté par `solo perso garder`, plus jamais redit), adopter celui de solo, ou proposer le sien à tous.

### État
Prototype extrait le 05/11/2026 d'une première instance. Le moteur porte les schémas des fiches (`schema/`) et les
gabarits (`templates/`), sans nom de personne : une instance peut remplacer un schéma, fichier par fichier, dans
son `schema/` (ou `migration/schema/`), et garder ses propres gabarits dans `templates/`.

### Créer une instance
Une fois par machine, dans un terminal : `bash scripts/preparer.sh` (pose `uv` depuis astral.sh, puis Python 3.12 et
PyYAML rangés par `uv`, sans toucher au Python du système ; `--verifier` dit seulement ce qui manque). Un Mac neuf n'a
ni l'un ni l'autre, et le moteur passe par `uv run --python 3.12`.

Sous Claude Code, ouvrir le moteur et lancer `/installer` : une question à la fois (« je passe » toujours
possible), les réponses relues, puis `solo init` installe seulement les modules choisis. Sans la commande :

```sh
python3 scripts/solo.py init --aide-reponses        # la forme des réponses attendues
python3 scripts/solo.py init <dossier> --reponses ~/r.yml --plan   # ce qui serait créé, rien d'écrit
python3 scripts/solo.py init <dossier> --reponses ~/r.yml          # ou `--reponses -` : sur l'entrée standard
# un fichier de réponses rangé dans le moteur est refusé (il y resterait, avec ses adresses)
cd <dossier> && git init && python3 scripts/<cli>.py check
```

**Sans git** (le prompt d'installation, branche « téléchargement ») : le moteur arrive en archive `.tar.gz`, jointe à
chaque release de ce dépôt sous un nom fixe (`releases/latest/download/neoclast-solo.tar.gz`, empreinte dans
`latest.json`). Sa mise à jour : `python3 scripts/solo.py maj-moteur <adresse ou fichier> [--sha256 <empreinte>]`
(`--plan` pour voir d'abord) — empreinte vérifiée, fichiers retouchés jamais écrasés, l'instance jamais touchée.
Un moteur cloné se met à jour par `git pull`.

Un module s'ajoute plus tard par `solo init <instance> --ajouter m1,m2`. Le dossier doit être neuf (ou vide) et hors
du moteur ; rien n'est envoyé, aucun compte n'est créé.

### Socle commun avec la méthode (neoclast-product-builder-ia)
La forme d'une fin de réponse (bloc 🥾 Sherpa) et du point de reprise vient de la méthode publiée (neoclast-product-builder-ia). Sa copie
est **livrée avec le moteur** dans `socle_commun/` : un moteur cloné seul depuis GitHub suffit, sans la méthode.
- **Pour l'utilisateur** : `solo init` lie l'instance à `socle_commun/`, pose `.claude/neoclast-profil` = `socle` et le
  bloc Stop de la garde Sherpa (`cta-gate.sh`, `contexte-gate.sh`) dans `.claude/settings.json`. Les jetons 🔧 sont
  ceux de la méthode (aucun `.claude/neoclast-jetons`). Une instance d'avant le 13/11/2026 les reçoit par
  `solo init <instance> --maj-reglages`. La garde a besoin de `bash` et de `jq`, que
  `scripts/preparer.sh` pose tout seul s'il manque ; sans `jq`, elle se tait.
- **`/problem`** (socle 1.1.0) : quand l'utilisateur bloque avec l'assistant, on règle le blocage, puis un rapport de
  forme fixe remonte sur son accord. Une instance neuve le dépose en issue sur `Neoclast/neoclast-solo`
  (`.claude/neoclast-remontee`, posé par `solo init` ; l'issue demande `gh` connecté et l'accès au dépôt, sinon le
  rapport s'affiche en texte à copier, avec un lien `mailto:contact@neoclast.com` prérempli). `--maj-reglages` livre la commande à une instance existante sans changer sa route.
- `solo doctor` dit si la copie est entière, si `jq` est là et si l'instance est branchée. Une copie qui manque se
  répare en mettant le moteur à jour (`git pull`).
- **Sous Codex aussi** (18/11/2026). La question 0 de `/installer` choisit l'outil : `claude`, `codex` ou `les-deux`
  (`outil:` dans `config/instance.yml` ; absent = `claude`). Sous Codex, l'instance reçoit `AGENTS.md`, une skill par
  commande (`.agents/skills/`, `$morning-routine` au lieu de `/morning-routine`), ses agents (`.codex/agents/`), ses gardes
  (`.codex/hooks.json`, déclarées par le socle) et `.codex/config.toml` (bac à sable, connecteur Gmail en brouillons
  seulement). Tout est écrit par l'adaptateur Codex commun à la méthode (`socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh`).
  Deux gestes de l'utilisateur, au terminal : dire **oui** à la confiance du dossier à la première ouverture de
  `codex`, puis approuver les hooks dans `/hooks`. Les outils de Claude Code nommés par une commande se traduisent par
  `socle/EQUIVALENCES-codex.md`. Le moteur lui-même s'ouvre sous Codex : `AGENTS.md`, et `$installer`.
- **Pour le mainteneur** : `socle_commun/` est posé à l'assemblage du moteur, jamais recopié à la main.
  `solo doctor --source <dossier>` (ou `$SOLO_METHODE`) compare en plus la copie à une méthode qui porte
  `_METHODOLOGY/socle/MANIFESTE` : ❌ en retard ou écart de contenu.

### Tests
`uv run python -m unittest discover -s tests` (PyYAML vient de `pyproject.toml` ; sans uv : `pip install pyyaml` puis
`python3 -m unittest discover -s tests`). Une instance fictive est créée dans un dossier temporaire.
Avant de publier, `SOLO_GARDE=<instance réelle> uv run python -m unittest discover -s tests` vérifie qu'aucun nom
propre de cette instance (fiches d'organisations, de personnes, de ventures) n'est entré dans le dépôt ; les noms sont lus
dans l'instance, jamais recopiés ici.

### Licence
MIT (`LICENSE`). Le contenu est libre, les noms ne le sont pas : `TRADEMARK.md`.

Créé par Brieg Monsant.
