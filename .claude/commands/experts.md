---
description: "Le relais d'expert : les questions que tes projets ne peuvent pas trancher sans avocat, DPO ou expert-comptable — celles qui bloquent un épic comme celles acceptées en attendant. Conservées tant que tu n'as pas d'expert, puis un dossier par expert à relire, les réponses suivies et rapportées au projet. N'envoie jamais."
argument-hint: "[vide = le registre · dossier <avocat|dpo|expert-comptable> · raccorder <projet>]"
---

# Commande : /experts

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le format d'une question est le
> contrat commun `socle_commun/_METHODOLOGY/socle/EXPERT.md` : un projet construit avec la méthode dépose ici ce que
> ses agents (Lex, Sim) marquent « nécessite un expert ». Rien n'est jamais jeté faute d'expert : c'est le rôle du relais.

## Le déroulé
1. **Le registre** : `python3 scripts/<cli>.py experts` — par expert, ce qui bloque d'abord (🚨 conception · 🔴 mise en
   ligne · 🟡 accepté en attendant). Le montrer tel quel, avec la `📖 Légende`.
2. **Aucun expert choisi** pour une famille de questions : le dire en une ligne (« N questions attendent un avocat,
   conservées »), proposer de noter un expert dans `config/experts.yml` quand l'utilisateur en aura un, et s'arrêter
   là. Ne jamais répondre à la place de l'expert, ne jamais clore une question « faute de mieux ».
   Si l'utilisateur demande de l'aide pour en trouver un : dire le type d'expert qu'il faut pour ces questions-là
   (données personnelles → DPO ou avocat en droit du numérique ; contrats, CGV → avocat ; TVA, facturation, statut →
   expert-comptable), les questions à lui poser au premier contact (périmètre, délai, prix d'une consultation sur
   dossier écrit), et rien de plus : aucun nom inventé.
3. **Un expert existe** : `python3 scripts/<cli>.py experts dossier <expert>` écrit UN dossier (`experts/dossiers/`),
   toutes questions de tous les projets, numérotées, chacune avec ce qui a été fait en attendant et ce que la réponse
   changerait. L'utilisateur le relit. Sur son accord, `plume` rédige le message d'accompagnement en brouillon (module
   email) ; sinon le dossier se joint à la main. **L'utilisateur envoie.**
4. **Après l'envoi** : `experts --issues f.yml` avec `envoyee` (date, preuve).
5. **À la réponse** : pour chaque question, `reponse` avec les mots de l'expert et un `verdict` — `tient` (la décision
   prise en attendant reste) ou `a_reprendre` (le projet doit changer). Le verdict se lit dans la réponse ; au moindre
   doute, demander à l'utilisateur, jamais trancher. La CLI écrit `experts/retours/<projet>.md`.
6. **Le retour au projet** : montrer à l'utilisateur le bloc rendu par `python3 scripts/<cli>.py experts retour
   <projet>` (le dossier `experts/` ne se lit pas en direct) ; sur son accord, l'écrire
   dans le `QUESTIONS.md` du projet d'origine (ou le lui donner à coller dans la session du projet), puis `rapportee`
   avec la preuve. Une réponse `a_reprendre` se dit en tête : c'est un travail à rouvrir dans le projet.
7. **La fin vérifiée** : `python3 scripts/<cli>.py done experts` (refuse une question mal formée, une réponse jamais
   rapportée ; des questions conservées faute d'expert ne bloquent pas).

## Brancher un projet
`python3 scripts/<cli>.py experts raccorder <dossier du projet>` écrit `<projet>/.claude/neoclast-assistant`. Dès lors,
la méthode du projet dépose ses questions ici (`experts depose --file`, format : `experts --aide-depot`). Une question
redéposée avec la même référence est mise à jour, jamais dupliquée.

## Garde-fous
- L'assistant ne donne pas d'avis juridique, fiscal ou comptable : il range, il prépare, il suit.
- Aucun envoi, aucun expert contacté à la place de l'utilisateur.
- Une question levée ne se rouvre pas : un nouveau point prend une nouvelle référence.
