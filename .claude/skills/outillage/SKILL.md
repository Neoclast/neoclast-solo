---
name: outillage
description: "Avant toute commande qui se sert d'un service externe à Claude ou Codex (voix de synthèse, générateur d'images, moteur de rendu, transcription…), montrer la carte 🧰 OUTILS — les outils comparés en accès, plan gratuit, limites, coût et date du relevé — et laisser l'utilisateur choisir selon son intention (s'initier, coût le plus bas, capitaliser). Une seule façon de proposer un outil, partagée par toutes les commandes. Ne crée aucun compte, n'achète rien, n'écrit aucune fiche. Aussi quand l'utilisateur demande ses outils ou ses comptes (« mes outils », « quel compte pour X », « quel outil pour la voix ») : le registre, la veille des relevés et le registre des comptes sont dans registre.md."
---

# Outillage : un outil externe ne s'utilise qu'après sa carte

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. La loi est `config/outils.yml` :
> thématiques, intentions, ordre de préférence, et ce que l'assistant sait de chaque outil, **daté**.

## Quand
Dès qu'une commande va faire appel à un service qui sort du LLM, **avant** de s'en servir : la première fois, et chaque
fois que la carte dit « à revoir ». Une commande qui ne sort pas du LLM n'affiche rien.

## Ce que tu fais
1. `python3 scripts/<cli>.py outils liste --pour <commande> --intention <intention>` — une carte par thématique dont la
   commande se sert. L'intention par défaut est `initier`.
2. **L'intention** : si l'utilisateur ne l'a pas dite, la lui demander en une phrase, avec ce que chaque réponse change :
   - `initier` : tester et apprendre, sans compte ni dépense si possible ;
   - `cout` : le moins cher, plans gratuits d'abord ;
   - `capitaliser` : le plus performant, pour en faire un savoir-faire durable.
   Puis relancer `outils choisir <thématique> --intention <intention>`.
3. **Montrer la carte telle quelle**, puis ta recommandation en une ligne : le premier outil, et pourquoi pour **cette**
   intention. Si un outil interne au LLM ou local fait le travail, il passe d'abord : on ne sort de son environnement
   que si ça apporte quelque chose qu'on peut nommer.
4. **Un relevé « ⚠️ à revoir »** ou une thématique sans outil : le dire, et proposer la veille (`/outillage`) avant tout
   compte ou achat. Tu peux continuer avec un outil local et gratuit déjà connu, jamais t'engager sur une information
   périmée.
5. L'utilisateur choisit. Tu continues la commande avec son choix.

## Un service déjà au registre : le geste d'infra
Quand le service est déjà le sien (`infra pour <service>` le trouve), pas de carte : le geste se fait de bout en bout,
selon la règle de ses consignes. Un service qu'il utilise déjà mais que le registre ne connaît pas (une alerte reçue, un
projet qui le nomme) suit la même règle : tu fais le geste, puis tu l'inscris (`infra --dit`) ; la question fermée
« as-tu déjà un compte ? » ne vaut qu'avant d'en **ouvrir** un. **Le branchement** se choisit une fois par service, le plus simple qui existe :
① connecteur officiel · ② ligne de commande officielle · ③ clé d'API à droits minimaux, dans le coffre de secrets ·
④ le navigateur en dernier recours ; il s'écrit au registre (`branchement: {par: connecteur|cli|cle|navigateur}`), avec
la session du navigateur s'il en a plusieurs (`session:` : quelle fenêtre, quel compte). Au premier usage du navigateur
dans une commande, la preuve de session se fait **sur la console visée elle-même** (la page d'un compte de messagerie
montre le premier compte du profil, pas le profil). Aucun fournisseur n'est nommé dans le moteur : les siens servent
d'exemples dans ses canevas.

## Ce que tu ne fais jamais
- Annoncer un prix, une limite ou un plan gratuit **de mémoire** : seulement ce que dit la carte, avec sa date ; le
  reste passe par la veille (Context7, puis la documentation officielle).
- Ouvrir ou fermer un compte, accepter des conditions, saisir une carte ou un mot de passe : tu prépares jusqu'au
  bouton, l'utilisateur clique.
- Écrire une fiche d'outil sans son accord (`outils noter` vient après son « oui », dans `/outillage`).
- Coller une clé d'API dans une fiche ou dans `config/` : une clé vit dans `.env.local` à la racine de l'instance (ignoré par git, `chmod 600`) ou dans l'environnement (Doppler en option), jamais dans une fiche ni dans `config/`.
- Lancer un appel payant ou un envoi de données sans avoir montré le coût et ce qui part, puis obtenu l'accord sur
  ce montant (`--accord <montant>`).

## Le registre, la veille, les comptes
Quand l'utilisateur demande ses outils ou ses comptes, ou tape `/outillage` (seul, `choisir <thématique>`, `pour
<commande>`, `compte`) : lis `registre.md`, à côté de ce fichier, et suis-le. C'était la commande `/outillage` jusqu'au
21/12/2026 ; la CLI garde son nom (`outils`, `infra`).
