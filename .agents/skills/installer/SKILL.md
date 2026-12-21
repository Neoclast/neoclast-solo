---
name: "installer"
description: "Créer un assistant neuf : le questionnaire (une question à la fois, « je passe » toujours possible), les réponses relues par l'utilisateur, puis `solo init` qui installe seulement les modules choisis, verrous compris, et un premier /morning-routine. N'envoie rien, ne crée aucun compte."
---
<!-- GÉNÉRÉ par solo init (neoclast-solo) pour Codex — ne pas éditer : la vérité est .claude/commands/installer.md -->

# /installer

Cette compétence exécute la commande NeoClast `/installer`. Sa définition complète est le fichier
`.claude/commands/installer.md` : lis-le intégralement, puis exécute-le à la lettre.
Là où il écrit `$ARGUMENTS`, mets ce que l'utilisateur a écrit après le nom de la commande.

Ce fichier sert les deux harnais de la méthode. Tu tournes sous **Codex** : là où il nomme un outil propre à
Claude Code (AskUserQuestion, Monitor, mode plan, claude-in-chrome, `~/.claude/…`, `.claude/hooks/…`,
`/model fable|opus|sonnet`, `/clear`…), applique la ligne correspondante de
`socle/EQUIVALENCES-codex.md` ; s'il n'y en a pas, dis-le au lieu d'improviser.
Une commande `/nom` citée se lance ici par `$nom` (la skill du même nom).
