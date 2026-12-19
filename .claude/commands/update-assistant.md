---
description: "Aligner ton assistant sur la version présente de son moteur : ce qui a changé, les règles nouvelles triées avec toi (déjà couverte, nouvelle, en conflit), posées sur ton oui, puis le diagnostic. À lancer quand le démarrage dit « 🔄 MISE À JOUR EN ATTENTE », ou après une mise à jour du moteur."
argument-hint: "[vide = tout aligner]"
---

# Commande : /update-assistant

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. L'utilisateur fondateur, le
> 07/12/2026 : « qu'à chaque fois qu'une nouvelle version a été mise en place, il me soit quasiment obligatoire de
> faire un update en priorité absolue pour tout mettre à jour ». Une mise à jour en attente passe avant la routine du
> matin ; « plus tard » reste une réponse.

Ce qui est mécanique est déjà fait : les liens vers les commandes, les agents, les skills et les scripts du moteur se
réalignent seuls au démarrage d'une session (la ligne « 🔄 MOTEUR MIS À JOUR » le dit). Cette commande traite le reste,
qui demande son avis : les règles de ses consignes et ses réglages.

## Le déroulé
- **Rassurer d'abord** (retour d'une instance, 17/12 : l'utilisateur n'a pas vu la mise à jour partir et a craint de
  perdre son idée) : s'il était sur une idée, dis en une phrase que la mise à jour passe d'abord, où l'idée attend
  (une ligne de ta note de reprise) et quand elle revient (juste après l'étape 6). À chaque étape, nomme la commande
  et son numéro (« /update-assistant, étape 2 sur 7 »).
0. **Un moteur installé depuis une archive** (sans compte GitHub : `solo doctor` dit « moteur installé depuis une
   archive ») : d'abord le moteur lui-même, depuis la dernière version publiée (son empreinte est vérifiée seule) :
   `python3 <moteur>/scripts/solo.py maj-moteur --plan`, montre-lui en une phrase ce qui change, puis la même
   commande sans `--plan` sur son oui. Un refus (pas de réseau, empreinte fausse, fichier du moteur retouché) : dis-le
   tel quel, rien n'a été écrit. À la fin, la ligne « 🌱 PROCHAINE MARCHE » qu'elle affiche : redis-la avec tes mots, une
   fois, sans insister. Puis l'étape 1. Un moteur cloné par git, lui, se met à jour par `git pull`.
1. **Voir, sans rien écrire** : `python3 scripts/<cli>.py init . --maj-reglages --plan`. Lis tout le plan : les lignes
   `lien`, `fichier`, `remplacer`, `retirer`, les lignes `règle`, les fichiers gardés, le bloc **🧩 TON CUSTOM FACE À
   CETTE MISE À JOUR**, et la fin sur ses skills personnels. Rien à poser (« rien à faire ») → dis-le en une phrase
   et passe à l'étape 1 bis.
1 bis. **La note de version** (le moteur la livre depuis la v0.1.10) : `python3 scripts/<cli>.py notes`. Une note
   affichée se suit dans l'ordre qu'elle donne, son préambule d'abord (commiter l'état en cours avant toute pose).
   Chaque point dit « Concerne ton instance si … » : vérifie ce signe chez lui ; absent → « rien à migrer » en une
   ligne ; présent → son AVANT → APRÈS, montré à l'étape 3 avec le reste, migré sur son oui. Un custom qu'il garde,
   meilleur ou différent, se propose aux autres par `/contribute`. Note jouée jusqu'au bout → `notes jouee
   <version>` ; jamais sur un « plus tard ». Aucune note et rien à poser → l'étape 6.
2. **Trier les règles annoncées en trois groupes**, face à ce que ses consignes disent déjà (`CLAUDE.md`, `AGENTS.md`) :
   - **déjà couverte à sa façon** : ses mots disent la même chose → on garde les siens, pas de doublon ;
   - **nouvelle** : rien chez lui n'en parle → à poser ;
   - **en conflit** : elle contredit une de ses règles → montrée, les deux textes côte à côte, il tranche.
3. **Montrer avant de poser** : en mots simples, ce qui change (réglages, fichiers) ; puis **ce que la mise à jour
   touche chez lui**, repris du bloc 🧩 (une ligne par fichier : ✅ rien de sien ne part, ou ⚠️ les lignes à lui qui
   partiraient, citées) — une ligne ⚠️ se tranche avec lui avant la pose (la garder dans ses consignes après coup, ou
   la laisser partir). Les lignes **🔗** du bloc disent qui cite quoi dans son custom (C-074 B) : avant de proposer
   d'archiver un fichier que le moteur remplace, regarde s'il est le seul lecteur d'un autre (`perso retirer` le
   refuse alors) ; une ligne ⚠️ « orphelin » se tranche avec lui ; puis un tableau des règles — une ligne par règle :
   son titre · son groupe · ce que tu proposes. Puis une seule question :
   `🥾 1️⃣ je pose tout comme proposé · 2️⃣ avec tes choix · 3️⃣ plus tard`.
4. **Poser, sur son oui** : la même commande sans `--plan`. Si elle répond qu'une opération est fermée en écriture
   (les réglages du harnais ne s'écrivent pas depuis une session), donne la ligne exacte qu'elle affiche, une seule
   fois, en `📋 À COLLER` (elle commence par `!`), attends qu'il l'ait lancée, puis reprends ici : jamais deux gestes.
5. **Finir le tri**, dans ses consignes :
   - retire les règles des groupes « déjà couverte » et « en conflit, refusée » que la pose vient d'ajouter : leur
     titre reste inscrit dans `config/regles-posees.yml`, elles ne reviendront pas ;
   - une commande que le moteur a renommée (la ligne « 🔄 MOTEUR MIS À JOUR » ou les lignes `retirer` la nomment) :
     cherche l'ancien nom dans ses textes (consignes, skills personnels, notes) et propose de le remplacer, liste à
     l'appui ; rien n'est renommé sans son oui ;
   - un skill personnel que le plan dit proche d'une commande du moteur : son choix (garder le sien, adopter celui du
     moteur, proposer le sien aux autres, ou **les deux, l'un nourrissant l'autre** : une ressemblance peut être une
     source, pas un doublon), avec la ligne que le plan donne ; jamais tranché à sa place.
6. **Le diagnostic** : `python3 scripts/<cli>.py doctor`. Tout est vert → « ton assistant est à jour », et ce qui a
   changé pour lui en une phrase. Une ligne ⚠️ → tu la traites, ou tu dis ce qui reste et pourquoi.
7. **Une nouvelle session** : les réglages se lisent au démarrage. Dis-lui de fermer cette session et d'en rouvrir
   une avant sa routine.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Ce que tu ne fais jamais
- Poser sans avoir montré, ou trancher un conflit de règles à sa place.
- Poser une mise à jour dont le bloc 🧩 dit qu'une ligne à lui partirait, sans son oui sur cette ligne.
- Remettre une règle qu'il a retirée exprès.
- Toucher à un de ses fichiers (un skill, une commande, une note à lui) pour le faire ressembler au moteur.
- Lui faire taper une commande que tu peux lancer toi-même : le seul geste à sa main est la ligne `!`, quand la pose
  est refusée.
