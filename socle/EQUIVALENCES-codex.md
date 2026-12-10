# Sous Codex : ce qui remplace un outil de Claude Code

> Lu par chaque skill et chaque agent d'une instance sous Codex (`socle/EQUIVALENCES-codex.md`, depuis la racine de
> l'instance). Les commandes et les fiches de neoclast-solo servent les deux outils ; là où elles nomment un outil propre
> à Claude Code, applique la ligne ci-dessous. S'il n'y en a pas, dis-le à l'utilisateur au lieu d'improviser.
> Pendant de `_METHODOLOGY/harness/EQUIVALENCES.md` de la méthode, réduit à ce que solo emploie (18/11/2026).

| Écrit dans une commande ou une fiche | Sous Codex |
|---|---|
| `CLAUDE.md` (les règles de l'instance) | `AGENTS.md` à la racine de l'instance : mêmes règles. Dans une instance « les deux », les deux fichiers existent et disent la même chose |
| `/commande` | `$commande` (la skill du même nom, dans `.agents/skills/`) |
| un agent (`.claude/agents/<nom>.md`, « délègue à plume », un sous-agent) | le rôle Codex du même nom (`.codex/agents/<nom>.toml`) ; s'il n'est pas chargé (dossier pas de confiance), lis la fiche `.claude/agents/<nom>.md` et joue le rôle toi-même, en le disant |
| `.claude/skills/<nom>/` | `.agents/skills/<nom>/` (le même dossier, lié) |
| `.claude/settings.json` : verrous, permissions, bac à sable | `.codex/config.toml` (bac à sable `workspace-write`, serveur Gmail) et `.codex/hooks.json` (gardes de fin de réponse). L'envoi de mail est coupé DANS le serveur Gmail : aucun réglage ne le rallume |
| `.env.local` (les clés Google du connecteur, lues par `scripts/connecteur_google.py`) | le même `.env.local` : `.codex/config.toml` lance le serveur par le même lanceur, qui lit `GOOGLE_OAUTH_CLIENT_ID` et `GOOGLE_OAUTH_CLIENT_SECRET` et les donne à ce seul processus. Rien à exporter dans le terminal ; jamais écrites dans un fichier suivi par git |
| le connecteur Gmail de claude.ai (`mcp__claude_ai_Gmail__…`) | absent sous Codex : le serveur `workspace-mcp` (outils `…gmail…`) fait la même chose, brouillons seulement |
| `WebSearch`, `WebFetch` | la recherche web de Codex si elle est activée ; sinon, dis que tu ne peux pas lire la page et demande-la à l'utilisateur |
| `claude-in-chrome` (son navigateur) | pas d'équivalent garanti : demande à l'utilisateur de faire le geste dans son navigateur, et ne clique jamais à sa place sur un bouton d'envoi ou de publication |
| `/model …` | `/model` de Codex (le choix reste à l'utilisateur) |
| `! commande` (l'utilisateur lance lui-même) | identique : `!` dans le terminal de Codex |
| la garde de fin de réponse (`cta-gate.sh`) et le rappel de reprise (`contexte-gate.sh`) | les mêmes scripts, branchés dans `.codex/hooks.json` ; ils ne jouent qu'une fois le dossier de confiance et les hooks approuvés dans `/hooks` (terminal). Le contrat de fin (`socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`) s'applique dans tous les cas |
