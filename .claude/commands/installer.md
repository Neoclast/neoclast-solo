---
description: "Créer un assistant neuf : le questionnaire (une question à la fois, « je passe » toujours possible), les réponses relues par l'utilisateur, puis `solo init` qui installe seulement les modules choisis, verrous compris, et un premier /morning-routine. N'envoie rien, ne crée aucun compte."
argument-hint: "<dossier de la nouvelle instance, vide ou absent>"
---

# Commande : /installer

> Se lance depuis le moteur (`neoclast-solo`) ; elle n'est jamais copiée dans une instance. Questionnaire validé le
> 04/11/2026 (`modules.yml` dit ce que chaque réponse active). Rien n'est écrit avant le « c'est bon » de l'utilisateur.

## Le déroulé
0. **Repérer, retrouver, vérifier** — avant toute question, et sans rien lui faire taper (premier essai sur PC,
   22/12/2026 : l'utilisateur a dû dire lui-même que son moteur était dans Ubuntu, et demander « je le tape
   directement dans cette conversation ? »). Solo s'adapte à sa machine, jamais l'inverse.
   - **Repérer où tu tournes**, par des commandes que tu lances toi-même : le système (`uname -s` ; sous Windows,
     `wsl.exe -l -q` dit s'il y a un Ubuntu), l'application (Claude Code, Codex au terminal, l'application de bureau,
     un panneau d'éditeur) et **où s'exécutent tes commandes** (Windows, Ubuntu sous WSL, macOS). Tu ne demandes que
     ce que tu n'as pas pu lire.
   - **Retrouver avant de créer.** Le moteur (`neoclast-solo`) et un assistant déjà installé se cherchent dans le
     dossier personnel de **chaque** système présent : sous Windows, aussi dans Ubuntu
     (`wsl.exe -e bash -lc 'ls -d ~/neoclast-solo ~/*/config/instance.yml 2>/dev/null'`). Un même raccourci (`~`)
     désigne deux dossiers différents de part et d'autre. Tu dis lequel des trois cas tu constates, jamais un autre :
     **absent** (cherché dans tous les systèmes, rien), **accès refusé** (le bac à sable t'a empêché de regarder : tu
     demandes l'accès, tu ne conclus pas « absent »), **non vérifié** (tu n'as pas pu regarder là : tu le dis). Un
     assistant déjà là se **reprend** (tu le proposes) avant toute création ; plusieurs trouvés → tu les montres, il
     choisit. Jamais de doublon, jamais de réinstallation sans son oui.
   - **Vérifier** : `bash scripts/preparer.sh --verifier` (n'écrit rien), dans le système où vit le moteur. Il rend
     **un seul bilan, quatre lignes** : ① le moteur · ② les outils (git, jq, fuseaux horaires), chacun avec ce que
     son absence change (`jq` manque ? n'en parle pas comme d'une décision : `preparer.sh` le pose tout seul) · ③ son application (jamais dite prête d'ici) · ④ le premier usage (pas encore joué). Tu le
     lui redis en une phrase par ligne, sans rien enjoliver : un outil absent se dit **dès ce bilan**, avec son
     effet, et son installation ne part qu'avec son accord (une commande système, c'est lui qui dit oui). ❌ sur ① (ni
     `uv` ni Python 3.12 : sans eux, `solo init` ne part pas) → tu dis en une phrase ce que fait le script (il
     télécharge `uv` depuis astral.sh, son site officiel, puis Python 3.12 rangé à part : le Python de sa machine
     n'est pas touché) et **tu le lances toi-même** s'il est d'accord (`bash scripts/preparer.sh`) ; seulement si ton
     application te le refuse, tu le lui donnes à lancer (sous Claude Code : `! bash scripts/preparer.sh`). Si le
     script dit d'ouvrir un nouveau terminal, essaie d'abord de continuer ici en appelant `uv` par son chemin
     (`~/.local/bin/uv`) ; ne le fais changer de fenêtre que si cela échoue, et dis pourquoi.

   **Sous Windows : Ubuntu, puis l'application, dans cet ordre** (deux installations réelles le 22/12 : ce qui a le plus
   gêné, c'est une application réglée à moitié sur Ubuntu). Solo vit dans Ubuntu ; tu l'amènes là naturellement, un
   geste à la fois, en vérifiant chacun :
   ① **Ubuntu.** `wsl.exe -l -v` le montre en version 2 → rien à dire de plus que « Ubuntu est là ». Absent → tu
   expliques en une phrase (« Ubuntu est un petit système qui vit dans ton Windows ; ton assistant y sera chez lui,
   tes fichiers Windows ne bougent pas »), puis son geste : ouvrir PowerShell **en administrateur** (clic droit sur
   Démarrer, « Terminal (administrateur) ») et taper `wsl --install -d Ubuntu`. Windows peut demander de redémarrer ;
   au retour, Ubuntu demande un nom et un mot de passe, **qu'il choisit et tape lui-même** (rien ne s'affiche pendant
   qu'il tape le mot de passe, c'est normal). Version 1 → `wsl.exe --set-version Ubuntu 2`, sur son oui.
   ② **Comment il se voit l'utiliser**, une question, dans son cadre : « 1️⃣ dans l'application de bureau (conseillé :
   une fenêtre, comme une messagerie) · 2️⃣ dans un terminal (tout au clavier) · 3️⃣ je ne sais pas ». « Je ne sais
   pas » vaut l'application. Il pourra changer : c'est le même dossier. Au terminal, Codex s'installe **dans** Ubuntu
   (`curl -fsSL https://chatgpt.com/codex/install.sh | sh`, dit avant d'être lancé) et l'étape ③ ne sert pas.
   ③ **Régler l'application sur Ubuntu** (Codex sous Windows) : elle a **deux** menus déroulants, qui ne font pas la
   même chose. Dans les paramètres (Ctrl + ,) : **« Agent environment »** (où l'assistant travaille) → « Windows
   Subsystem for Linux » : **c'est lui qui compte** ; **« Integrated terminal shell »** (le terminal affiché dans
   l'application) → « WSL » : pour que les deux regardent au même endroit. Le premier ne prend effet qu'**après
   avoir fermé et rouvert l'application**. Les libellés peuvent être traduits : tu les décris par leur rôle, et tu lui
   demandes ce qu'il lit. Au retour, **tu vérifies toi-même** : `uname -s` doit répondre `Linux` ; `Windows`, `MINGW`
   ou une erreur → le premier menu n'a pas pris, on ne va pas plus loin avant.
   ④ **Ouvrir un dossier d'Ubuntu dans l'application** : Ctrl + O, puis coller dans la barre du haut
   `\\wsl.localhost\Ubuntu\home\<son nom Ubuntu>\<dossier>` (ou `\\wsl$\…`). Tu lui donnes l'adresse complète, déjà
   remplie (`wslpath -w <dossier>` la rend).
   Un réglage déjà bon ne se raconte pas : tu le constates et tu passes.

   **Une intervention humaine à la fois** (règle de toute l'installation, 22/12). Ce que tu peux faire ou vérifier
   toi-même, tu le fais avant de demander quoi que ce soit. Quand son geste est vraiment nécessaire, tu donnes **une
   seule action**, avec quatre choses : **où** (répondre dans cette conversation · cliquer dans l'application ·
   taper dans un terminal, et lequel), **quoi** exactement, **ce que ça fait**, **ce qu'il doit voir** ensuite. Un
   changement de fenêtre a une raison que tu as vérifiée, et tu la dis. Les réglages de confort attendent la fin.
   Jamais de capture d'écran demandée : un libellé qu'il voit à l'écran, ou oui / non, suffit. Après chaque geste,
   tu vérifies toi-même le résultat avant de passer à la suite.

   **Les mots, pour qu'il sache où sont ses affaires** (22/12 : « créer un projet Codex » a été compris comme un
   transfert de ses travaux chez un fournisseur). Tu dis « **ouvrir le dossier existant** », jamais « créer un
   projet ». Tu distingues quatre choses, chacune d'une phrase quand elle arrive : **le moteur** (`neoclast-solo`,
   les outils, que personne ne modifie) · **son dossier** (son assistant et ses documents, sur son ordinateur, qui
   y restent) · **l'application** (Claude Code ou Codex : la fenêtre où il parle) · **le fournisseur du modèle**
   (Anthropic ou OpenAI : ce qu'il écrit et les fichiers que tu lis pour répondre lui sont envoyés le temps de la
   requête ; le reste de son dossier ne part pas). Des fichiers sur son ordinateur ne veulent dire ni « hors
   ligne » ni « le modèle apprend de moi » : tu ne promets aucun des deux. Tout dossier que l'installation va créer
   est **annoncé avant** d'être créé, avec ce à quoi il sert.
1. **Le dossier** : `$ARGUMENTS` (sinon le demander). Il doit être vide ou absent : `solo init` refuse sinon.
2. **Le questionnaire**, une question à la fois ; « je passe » laisse la clé absente.
   **Le questionnaire écoute** (séance d'essai du 04/12/2026 ; l'utilisateur testeur : « je trouve ça dommage que tu
   ne t'adaptes pas […] à ce que je t'ai dit plus haut »). La liste ci-dessous dit ce qu'il faut **savoir** à la fin,
   pas un texte à réciter. Sept règles, pour chaque installation :
   - **Dire le but d'abord**, en une phrase, avant la première question : « Cette installation sert à apprendre ton
     assistant pas à pas, en commençant par ta priorité n° 1 ; tes autres projets viendront ensuite, un par un, dans
     ton ordre. » La redire après la question 13, avec ses projets nommés, puis **une dernière fois à la fin**, après
     « ton assistant existe » : **une seule chose d'abord** (l'utilisateur testeur, 04/12 : « se focus sur le point le
     plus important à régler dans l'immédiat […] le reste […] se fera au fil, une fois que cette première étape sera
     totalement maîtrisée ») — « on commence par <sa priorité n° 1>, et rien d'autre ; les autres actions, commandes et
     objectifs viendront au fil, quand celle-ci sera bien en main. »
   - **Relire avant de demander.** Avant chaque question, relire tout ce qu'il a déjà dit. La réponse y est → ne pas
     reposer la question : la reformuler pour confirmation (« tu m'as dit… je note X, c'est juste ? »). Elle y est à
     moitié → ne demander que ce qui manque. Une réponse peut servir plusieurs clés (son statut dit à la question 3 bis
     remplit la 4).
   - **Ses mots priment sur la liste.** Chaque liste de choix finit par « autre : dis-le avec tes mots ». Une réponse
     hors liste s'écrit telle quelle quand la clé accepte un texte (`travail`, `raison`, `description`, `rythme`) ; sinon
     la session dit ce qui s'en rapproche et pourquoi, et il choisit.
   - **Creuser ce qui sert sa priorité n° 1, et seulement elle.** Une réponse qui révèle une activité régulière (des
     séances, des cours, des permanences, un marché) appelle deux relances courtes : « combien de temps par semaine ? »
     et « quels jours, à quelle heure ? » → `rythme` du projet, mot pour mot (`cap.projets[].rythme`). Ce qu'il dit de
     sa façon de travailler sur ce projet (ses étapes, ses outils, à qui il écrit) va dans sa `description`, mot pour
     mot : rien de ce qu'il a dit ne doit dépendre d'un geste fait « à la main après ». **Y compris ce qu'il a dit plus
     tôt** (séance d'essai du 06/12/2026 : l'étude de cas en groupe, dite à la question 3 bis, n'était que dans sa
     présentation ; il a dû demander « est-ce que tu as pris en compte […] ? ») : avant d'écrire le cap, relire ses
     réponses 3 et 3 bis, et ce qui parle de sa priorité n° 1 (une échéance, un travail à rendre, un groupe, un
     livrable) entre aussi dans sa `description`, mot pour mot. Après « comment t'y prends-tu
     aujourd'hui ? », trois relances courtes, chacune dans son cadre, seulement si sa réponse ne l'a pas déjà dit
     (séance du 05/12, deux demandes de l'utilisateur testeur) : **sa veille** (« suis-tu des personnes, des comptes
     ou des sites pour trouver des idées ? ») ; **ce qu'on lui impose** (« quelqu'un te donne-t-il des documents à
     suivre : un employeur, un client, un club, une fédération, un organisme ? ») ; **qui crée** (« tu préfères
     créer toi-même, ou que ton assistant te propose ? »), en disant franchement : il sait proposer (des idées, un
     plan, un brouillon) à partir de ce que tu lui donnes, et chaque proposition passe par ton regard avant de servir.
   - **Dire franchement ce que le moteur ne porte pas**, pendant les questions, sans rien promettre « à la main » :
     quand sa priorité n° 1 est une activité qu'aucun module ne porte, la session le dit et annonce l'étape 4 bis
     (son premier savoir-faire à lui, créé après l'installation, sur son oui).
   - **Parler sa langue, du début à la fin** (l'utilisateur testeur : « tu parles un jargon un peu trop architecture
     de l'assistant […] tout ce que veut l'utilisateur, c'est créer son assistant »). À l'écran, jamais un nom de
     dossier, de fichier, de module ni de commande interne : « tes entraînements », pas le nom du dossier ; « ton
     pitch », pas le nom du module. Seule exception : ce qu'il devra taper lui-même. Cela vaut pour le récapitulatif
     (« plus tard : ta recherche d'emploi, tes papiers », pas une liste de modules) et pour les accès de l'étape 5 bis.
   - **Numéroter comme il les entend** : à l'écran, les questions se comptent 1, 2, 3… dans l'ordre où elles sont
     posées ; les numéros ci-dessous sont des repères pour la session, jamais affichés. Une confirmation ou une
     question reposée garde le numéro de sa question (séance du 05/12 : 25 numéros affichés, dont 6 confirmations).
     **Chaque question dans son
     cadre** (l'utilisateur testeur, 04/12 : « que les questions soient mieux séparées afin que je puisse plus
     facilement m'y retrouver ») : ce qu'on a noté de la réponse précédente tient en une ligne, au-dessus ; puis la
     question seule, entre deux traits, et en dessous une phrase « pourquoi je te le demande » ; ses choix
     n'apparaissent **qu'une fois** : trois au plus, en keycaps sur la ligne de fin `🥾 1️⃣ … · 2️⃣ …` ; au-delà
     de trois, la liste vit **dans le cadre**, **en lettres** (`**A** — …`), et la fin devient `🥾 1️⃣ une lettre de la
     liste · 2️⃣ avec tes mots · 3️⃣ « je passe »` (jamais des numéros dans la liste : « 3 » se lisait comme la liste
     ou comme « je passe », séance d'essai du 07/12 : « qu'on parte sur des lettres dans ces propositions », « ce petit P entouré, je ne sais absolument pas quoi en faire »). Pendant le questionnaire, ni second bloc de choix, ni légende, ni pied de commentaires : le cadre en
     tient lieu, et une seule question par cadre (une question qui en pose plusieurs se coupe en deux cadres). La fin
     de la commande, elle, reste en forme longue (`socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).
     ```
     C'est noté : Claude Code.

     ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
     Question 2 — Comment veux-tu appeler ton assistant ?
     ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
     C'est le nom que tu lui donneras au quotidien : un mot court, facile à écrire.

     🥾 1️⃣ Son nom, avec tes mots · 2️⃣ « je passe »
     ```
   **La priorité principale d'abord** (lot D du premier contact, 02/12/2026 ; l'utilisateur testeur : « au niveau de
   l'onboarding, c'est toujours parler uniquement de sa principale priorité. Et le reste, expliquer que ça pourra venir
   après »). L'ordre : les questions 0 à 3 bis, puis la **13** (sa priorité n° 1 d'abord, puis le reste dans son
   ordre), puis **seulement** celles de 4 à 12 qui servent sa priorité n° 1 :

   | Sa priorité n° 1 | Questions posées ensuite |
   |---|---|
   | trouver un emploi ou des missions | 4, 5, 8 |
   | trouver des clients, vendre une offre | 4, 6, 8 |
   | se faire connaître | 4, 7 |
   | un projet à lui (venture, dépôt de code) | 4, 10 |
   | autre, ou « je ne sais pas » | 4, 8 |

   Les autres ne se posent pas. La session le dit en une phrase : « Le reste (réseaux, vidéo, papiers…)
   viendra quand tu voudras : dis-le simplement à ton assistant. » Le skill `modules` l'activera ce jour-là. Le premier
   jour n'installe que ce qui sert sa priorité n° 1.
   0. « Avec quel outil vas-tu parler à ton assistant : Claude Code, Codex (l'outil de ChatGPT), ou les deux ? » →
      `outil: claude | codex | les-deux` ; « je ne sais pas » = `les-deux` (le plus réversible : rien n'est perdu
      en changeant d'outil). Sous Codex, l'instance reçoit `AGENTS.md`, ses skills (`.agents/skills/`), ses agents et
      ses gardes (`.codex/`), posés par l'adaptateur Codex commun à la méthode.
   1. « Comment veux-tu appeler ton assistant ? » → `assistant` (et `cli` : le même nom en minuscules, sans espace)
   2. « Comment t'appelles-tu ? » → `protagoniste: {prenom, nom}`
   3. « En une phrase : qu'attends-tu de ton assistant ? » → `raison`, **mot pour mot**. Proposer des choix pour
      l'aider à dire son premier objectif (trouver un emploi ou des missions · trouver des clients · se faire
      connaître · avancer un projet à moi · m'organiser dans une activité que j'ai déjà · autre), puis il complète avec
      ses mots : c'est sa phrase qui est écrite, le choix sert à orienter la suite.
   3 bis. Dite naturellement, dans la suite de la conversation : « En deux phrases, qu'est-ce que tu fais, et à qui
      aimerais-tu le raconter en premier ? » → `amorce: {reponse: <mot pour mot>, public: <persona ou liste>}`. Plusieurs
      publics se gardent tous (F7, 02/12), dans son ordre : le premier ouvre le pitch, les autres attendent. Le persona est
      celui qui colle à sa réponse parmi ceux du moteur (`ls templates/discours/publics/` : `ami` · `famille` · `enfant` ·
      `pair` (un collègue, quelqu'un du même métier ou de la même structure) · `institution` (une fédération, un
      comité, une collectivité) · `eleves` (ses élèves, ses stagiaires, les inscrits à ses cours) · `communaute` (ceux
      qui le suivent : lecteurs, abonnés à sa lettre) · `recruteur-rh` · `pro-tech` · `client-dirigeant` · `organisme-formation` ·
      `investisseur` · `banquier` · `journaliste`), dit en retour pour qu'il le corrige ; ne montrer que ceux qui
      peuvent le concerner. **Ses publics déjà dits ne se redemandent pas** (séance d'essai du 05/12/2026 : « je t'ai bien
      dit que c'était pour mes élèves de 2e année et […] pour publier sur mon blog ») : s'il les a nommés plus haut, aucune
      liste ; la session les reprend dans ses mots, dans son ordre, dit le profil qui leur correspond, et il corrige. La
      réponse est rangée, citable, dans
      `60-strategie/discours/reponses.md`, et le premier `/morning-routine` propose le pitch COURT (`/pitch`, pour tous).
   4. **Posée dans le cadre de sa priorité n° 1, sa réponse gardée sans la discuter** (séance d'essai du 06/12/2026 :
      priorité = une formation, la question reçue comme hors sujet : « c'est pas intéressant par rapport à la
      formation […] ça va te servir à rien dans l'immédiat »). La question reste posée (04/12 : « c'est aussi une étape
      très importante de voir qu'un assistant te pose quelques questions sur toi ») ; son cadre dit pourquoi elle sert
      sa priorité (« pour que je ne te propose rien qui tombe sur tes heures de travail pendant ta formation »), et une
      réponse « pas important pour l'instant » s'écrit telle quelle, sans relance.
      « Tu travailles comment aujourd'hui ? » salarié · freelance · entrepreneur · plusieurs · sans emploi, en
      recherche · autre, avec ses mots → `travail` (`salarie` · `freelance` · `entrepreneur` · `plusieurs`, sinon sa phrase telle quelle) ; active
      `pipeline` dès qu'il cherche des clients, des missions ou un emploi (19/12 : la prospection, un seul parcours
      pour les trois, servi par deux agents ; le catalogue vient avec). **Depuis le 21/12 la prospection est posée
      chez tous** (`/opportunity`) : noter `pipeline` dans les réponses dit qu'il a une cible — le catalogue vient
      avec, et son matin peut proposer le sortant du jour. Sans cible, elle ne lance rien et le dit.
   5. « Cherches-tu un emploi ou des missions ? » (contrat, plancher, lieu, télétravail) → `recherche` ; oui =
      `pipeline` et la veille des offres (`config/jobs.yml`, écrite pour qui cherche seulement) ; l'alignement est là
      pour tous (`/align job` : CV et plateformes tenus alignés sur l'ADN). Puis, si oui, deux questions
      courtes → `jobs:` (`solo init --aide-reponses`) :
      - **la fraîcheur** : « Jusqu'à combien de jours après sa publication veux-tu encore répondre à une offre ? » —
        conseil à dire : être réactif, car les premières candidatures sont celles qu'on lit ; **3 jours** marqués
        ⚡ « à saisir » en tête, **7 jours** au plus (au-delà, l'offre n'est jamais montrée : on n'est jamais submergé) ;
      - **les canaux** : « Où cherches-tu ? » — montrer le catalogue (`CATALOGUE_CANAUX` de `socle/init.py` :
        LinkedIn, Indeed, Collective en alertes mail ; LinkedIn, Indeed, Welcome to the Jungle, Collective, Malt,
        Free-Work, France Travail, Google for Jobs en site) ; chaque canal choisi sera sondé à chaque veille due (alertes chaque jour,
        sites le vendredi sauf « chaque jour » demandé), ou nommé avec sa raison.
   6. « Vends-tu une offre (atelier, mission, produit) ? » (formats et prix) → `offre` ; oui = `pipeline`
      (le catalogue vient avec) et `marketing` ; le discours et l'alignement sont là pour tous (`/align clients`,
      `/align offre`)
   7. « Parles-tu déjà de ton travail sur les réseaux pros (LinkedIn, Instagram, X), ou veux-tu t'y mettre ? » → oui =
      `marketing` (`/editorial`, sans offre à vendre). La presse (`media`) ne se propose que s'il a déjà son activité à
      lui et le demande (F8, 02/12 : les réseaux pros d'abord, l'attaché de presse plus tard).
   7 bis. « Veux-tu te mettre à la vidéo (des formats courts pour tes réseaux), même sans jamais en avoir fait ? » →
      oui = `video` (`/video` : du sujet au MP4, en apprenant ; la première vidéo sans compte ni dépense). La condition
      de licence du moteur de rendu se lit, datée, sur la carte `outils choisir rendu` : la montrer si l'entreprise
      compte plusieurs personnes.
   8. « Quelles boîtes mail ton assistant doit-il lire ? » (lecture et brouillons seulement, jamais d'envoi) →
      `comptes: {pro: …, perso: …}` ; le courrier (`email`) est là pour tous depuis le 19/12 : sans boîte dite, il
      attend son branchement. Une seule boîte suffit, et une adresse ne sert qu'une
      boîte (G1, refusé par `init`). Chaque adresse se relit avec lui, lettre à lettre, avant le récapitulatif (G3 :
      une faute de frappe enverrait tout ailleurs).
   9. « Quelles newsletters ou sources veux-tu suivre, et pour quelle cible ? » → `veille` ; oui = module `digest`
   10. « As-tu des projets à toi (ventures, dépôts de code) ? » → `ventures` ; oui = `ventures` et `admin`
       (le relais d'expert : ce que tes projets ne peuvent pas trancher sans avocat, DPO ou expert-comptable, `/experts`)
   11. (retirée le 19/12 : famille n'est plus un module ; le dossier `famille/` existe pour tous, privé, et une
       ancienne réponse `famille` est ignorée sans refus)
   12. « Veux-tu que ton assistant tienne tes papiers, pro et perso ? Où les ranges-tu ? » → `admin` ; oui = module `admin`
   13. **Jamais sautée** (répétition sous Codex du 22/12 : la session l'avait oubliée, ses autres projets
       n'existaient nulle part). « Qu'est-ce qui compte pour toi en ce moment ? » — ses projets, dans son ordre, **avec ses mots** → `cap.projets`
       (`id`, `nom`, `contexte` : personnel · professionnel · artistique, demandé, jamais deviné et **obligatoire** : sans
       lui `solo init` refuse, on repose donc la question plutôt que d'accepter « je passe », `description` mot pour
       mot, `rythme` s'il y revient à jours fixes). S'il dit qu'une
       chose passe devant un jour ou jusqu'à une date → `cap.passages`. C'est le focus de son assistant : il le
       reverra et le changera par `/focus-board`. Il peut passer : « je passe » = aucun projet, il le dira plus tard.
       **On ne lui demande pas de classer ses outils ni ses skills.**
   13 bis. Seulement s'il a une recherche d'emploi, une prospection ou du courrier : « Le matin, par quoi veux-tu
       commencer ? » — **une seule chose d'abord** (séance d'essai du 05/12/2026 : « pourquoi tu me proposes 3 actions
       […] sachant que pour le moment, je t'ai parlé uniquement de l'avancée des traductions ») : ne proposer que les
       priorités qui répondent à ce qu'il a dit (`modules.yml` § `priorites`) ; s'il n'a nommé que son projet, la
       question devient une confirmation (« le matin, je commence par <sa priorité n° 1>, et rien d'autre : c'est
       juste ? »), et les autres familles se disent en une ligne (« le reste s'ajoutera quand tu le demanderas »), jamais
       en liste à valider → `priorites` (absent : l'avancée de ses projets d'abord).
3. **Le récapitulatif** : les réponses telles qu'elles seront écrites, les modules installés aujourd'hui (ceux de sa
   priorité n° 1) puis, sous « plus tard, à ta demande », ceux que ses réponses ouvriraient, et ce qu'ils installent
   (`python3 scripts/solo.py init <dossier> --reponses - --plan`, les réponses dans un heredoc). L'utilisateur
   corrige ou dit « c'est bon ».
4. **L'installation** : les réponses (forme : `solo init --aide-reponses`, plus `remarques: ["…"]` s'il a fait une
   remarque sur le déroulé, mot pour mot — § Garde-fous) passent sur l'entrée standard, **sans
   aucun fichier** : `python3 scripts/solo.py init <dossier> --reponses - <<'EOF'` … `EOF`. L'instance en garde la
   copie mot pour mot ; un fichier de réponses rangé dans le moteur est refusé (séance d'essai du 04/12/2026 : il y
   restait, avec une adresse). Un refus n'écrit rien, on corrige la réponse.
4 bis. **Son premier skill à lui, en deux temps, son projet d'abord** (séance d'essai du 04/12/2026 ; lot 1 du chantier canevas). Il ne
   s'écrit plus pendant l'installation : il naît au **premier lancement** de son assistant, avant le premier matin,
   fini à 90 %, par le skill natif `canevas` (la page « Maîtriser mon assistant » et deux petites questions, puis son projet déjà ébauché, sa proposition de valeur
   en canevas, ses trous comblés par questions ou propositions, son objectif, le schéma, puis le skill, son inscription
   et les félicitations). L'accueil du premier matin l'annonce de lui-même tant que sa priorité n° 1 n'a pas son skill.
   Ici, **seulement l'esquisse**, au récapitulatif (étape 3) : deux lignes sur sa priorité n° 1, dans ses mots — ce que
   j'ai compris · ce qui manque encore (les trous que le premier lancement comblera). Rien n'est écrit hors de ses
   réponses. Puis une phrase : « Au premier lancement de <assistant>, avant ton premier matin, on avance en
   trois pas : ① la page de ton assistant, dans ton navigateur, pour comprendre comment on travaille, et deux petites
   questions ; ② ton projet, <sa priorité>, que j'aurai déjà ébauché avec ce que tu viens de me dire : tu corriges, on
   complète, tu valides ; ③ le premier savoir-faire de ce projet, qu'on écrit ensemble. » **Plus ses réponses sont
   riches ici, plus la première vue de son projet sera juste** : garde ses mots entiers dans `description` et `raison`.
   Puis **trois phrases pour la suite**, sans cours : un skill est un simple fichier de texte que son assistant
   relit, comme tout ce qu'il rangera pour lui ; quand une conversation deviendra longue, l'assistant proposera un
   « point de reprise » pour repartir à neuf sans rien perdre ; il apprendra son assistant au fil de l'usage, une notion
   à la fois, au moment où il la rencontre (la formation « Les bases de ton assistant » est posée d'office à l'étape 5). Ces trois phrases se disent à la fin
   de l'installation. Skill et point de reprise sont les deux seuls mots techniques de ce jour-là : construire,
   apprendre, puis mener — un pas à la fois.
5. **La fin vérifiée** : `python3 scripts/<cli>.py formation bases` (l'auto-formation, d'office : rien à demander),
   (la première sauvegarde est faite par `solo init` lui-même : rien à taper, aucun nombre de fichiers à dire),
   `python3 scripts/<cli>.py prechauffer` (le cache de `uv` dans
   l'instance : sans lui, le premier `/morning-routine` bute sur le bac à sable, G5 du 02/12), `python3 scripts/<cli>.py check`
   (code 0), puis l'utilisateur
   ouvre une session dans le dossier et lance `/morning-routine` (sous Codex : `$morning-routine`).
   **Sous Codex** (`outil: codex` ou `les-deux`) — une intervention à la fois, dans cet ordre (22/12) :
   ① **toi d'abord** : lance toi-même `python3 scripts/<cli>.py prechauffer` dans le dossier de l'assistant (il
   télécharge ses bibliothèques : demande l'accord réseau dans la conversation), puis `check`. Seulement si le bac à
   sable refuse, tu le donnes comme **un** geste au terminal, hors de Codex, en disant pourquoi (sans lui, chaque
   commande du moteur demandera une validation).
   ② **son seul geste indispensable** : ouvrir le dossier **existant** de son assistant dans Codex (rien n'est copié)
   et répondre **oui** quand Codex demande si le dossier est sûr (sans ce oui, `.codex/` est ignoré : ni agents, ni
   gardes). Tu lui dis où cliquer, et ce qu'il doit voir : le nom de son dossier en haut de la fenêtre.
   **Son premier travail se fait dans une conversation ouverte dans son dossier** : ici, tu es chez le moteur, les
   consignes de son assistant ne sont pas chargées (22/12 : le skill proposé sans le canevas). S'il préfère continuer
   ici, tu lis d'abord `<son dossier>/AGENTS.md` puis `<son dossier>/.claude/skills/canevas/SKILL.md` (§ 0) et tu les
   suis : sa page ouverte, son projet, puis seulement le skill.
   ③ **plus tard, sans urgence** : `/hooks` au terminal, une fois, pour approuver les gardes de fin de réponse (le
   panneau d'éditeur et l'application n'ont pas `/hooks`). Les savoir-faire marchent sans ; tu ne dis jamais les
   gardes « actives » tant qu'une fin de réponse n'a pas été reprise par elles (`doctor` le dit : « non vérifiable
   d'ici »).
   Tu ne lui tends **jamais** un bloc à coller qui ouvre un dossier au modèle sans l'avoir demandé dans la
   conversation, avertissement compris (« ce dossier sera lu par le fournisseur du modèle ») : pas de oui, pas de
   bloc. Un savoir-faire écrit n'est dit « visible » qu'après l'avoir constaté (`doctor`) ; si `perso inscrire`
   répond « PAS ENCORE VISIBLE SOUS CODEX », tu donnes le geste unique qu'il indique (`perso miroir`).
   **Le test de reprise** (fin de l'installation, sous Claude Code comme sous Codex) : dans une conversation
   **neuve** ouverte dans son dossier, l'assistant doit retrouver son nom, sa priorité n° 1 et la dernière décision
   enregistrée, et dire dans quel fichier il l'a lue. Tu lui proposes de le jouer ; s'il échoue, tu donnes la
   reprise précise (quel dossier ouvrir, quelle phrase dire), jamais « réinstalle ».
   Les connexions (Gmail, agenda) passeront par lui, le jour où l'utilisateur demandera le branchement.
   **Le courrier ne se branche pas à l'installation** (module email ; F3 du premier contact, 02/12/2026 : clés
   Google et « utilisateurs tests » étaient trop lourds pour un premier jour). La session dit une seule phrase :
   « Ta boîte mail se branchera quand tu le voudras : dis-moi « branche ma boîte », je te guiderai pas à pas. »
   Le branchement guidé (création de la clé Google, clés dans `.env.local`, testeurs, connexion, libellés, tri à
   blanc) est écrit dans le `CLAUDE.md` (ou `AGENTS.md`) de l'instance, § Courrier ; il ne se joue jamais ici sans
   la demande de l'utilisateur.
5 bis. **Le périmètre du fonds** (« sur quoi je m'appuie ») : l'assistant naît **sans aucune source autorisée**. La
   session propose, un par un, les dossiers de travail des modules choisis qui existent (`60-strategie/discours`,
   `60-strategie/contenus`, `40-catalogue`…) ; pour chacun, un fichier `--issues` (geste `autoriser`, usage `pro` ; son
   format : `python3 scripts/<cli>.py fonds --aide-issues` ; il s'écrit dans l'instance, sous `journal/`, et se joue par
   `python3 scripts/<cli>.py fonds --issues <fichier>`) joué
   d'abord en `issue: refuser` pour montrer AVANT → APRÈS, puis en `issue: appliquer` **sur le oui** de l'utilisateur.
   **Avant le oui**, la session dit en une phrase que ce dossier pourra être lu et envoyé au fournisseur du modèle
   (Anthropic sous Claude, OpenAI sous Codex) pendant les sessions. Un dossier de personnes tierces (`80-personnes`,
   `70-organisations`, `journal/courrier`, `demandes`) demande un second oui, écrit `tiers: oui` dans le fichier.
   Jamais un dossier privé (`famille`, `compta`, `experts`) ; « je passe » laisse le périmètre fermé.
   **Dit simplement** (séance d'essai du 04/12/2026 ; l'utilisateur testeur, devant des noms de dossiers et des droits
   d'accès : « est-ce que j'ai oublié de faire quelque chose ? […] peut-être que j'arriverai pas à le réouvrir
   derrière ») : la session ne traite aujourd'hui **que** ce qui sert sa priorité n° 1.
   **L'espace de sa priorité n° 1 s'ouvre d'office, sans question** (séance d'essai du 06/12/2026, trois tours sur la
   question : « pourquoi tu me poses cette question ? Il est tout à fait logique que tu puisses relire ce qu'on fait
   […] elle devrait directement être prise en compte naturellement par l'assistant » ; GO du fondateur, ➖ RETIRE) :
   le dossier de travail de ce qu'ils vont créer ensemble pour sa priorité (`formations` pour une formation, sinon
   celui du module qui la porte) est autorisé directement (`issue: appliquer`, sans `refuser` d'abord), puis **dit en
   une information**, dans ses mots, jamais en question : « Je relirai ce que nous rangerons ensemble pour <sa
   priorité> : tes cours, tes notes, tes exercices. Ce que je relis part chez <le fournisseur du modèle> le temps de te
   répondre, comme tout ce que tu m'écris. Et rien n'est définitif : tu pourras me dire à tout moment “arrête de lire ça”. » Ce qui reste
   **gardé** : l'information sur le fournisseur du modèle, le droit de dire « arrête » à tout moment. Tous les autres
   dossiers, un dossier de personnes tierces et un dossier privé suivent la règle ci-dessus (un oui, un second oui,
   jamais) ; il n'a rien à anticiper, ils se demanderont le jour où ils servent.
5 ter. **Ses projets déjà en cours** (C-036, 09/12/2026 : « demander si j'ai déjà des projets qui sont en cours sur
   lesquels […] notre assistant issu de Solo doit être au courant ») — une seule question fermée, après la fin
   vérifiée : « As-tu déjà des projets en cours (un site, une application) dont je dois connaître les comptes et les
   services ? » **Non** ou « je passe » : rien, et rien n'est redemandé. **Oui** : il désigne leurs dossiers, puis
   `/outillage compte` § 2 à 4 (le scan en lecture seule, un seul écran « voilà ce que j'ai vu », les trous en questions fermées
   groupées, rien d'écrit avant son oui) : son registre naît complet dès le premier jour.
6. **Le courrier** (module email), seulement si l'utilisateur a demandé le branchement et que ses boîtes sont connectées : `python3 scripts/<cli>.py libelles` relève les
   libellés de chaque boîte (lecture seule) et liste ceux qui manquent (classification standard, `config/libelles.yml`).
   La session montre cette liste exacte, boîte par boîte ; **sur le « oui » de l'utilisateur**, elle crée ces libellés
   par le connecteur Gmail (création seulement, jamais de suppression ni de renommage), puis
   `python3 scripts/<cli>.py libelles --ecrire` écrit les identifiants partout d'un coup (rien si un seul manque).
   Avant cela, le tri, la recherche des offres (`/opportunity`) et `/digest` refusent de tourner, et le disent.
   **Puis le tri à blanc**, jamais `/inbox` d'abord : `python3 scripts/solo.py tri` (rien n'est déplacé),
   que l'utilisateur lit fil par fil. Les scripts qui joignent Gmail (`libelles`, `tri.py`, `done.py`) ne passent pas
   le relais réseau du bac à sable : la session tente une fois, puis donne la commande exacte que l'utilisateur lance
   avec `!` ; exclure un script du bac à sable reste son choix, jamais un préalable proposé en premier.

## Ajouter un module plus tard (sans réinstaller)
Quand l'utilisateur veut un module de plus (« j'ai besoin de chercher des missions », « aide-moi à aligner mes CV ») :
1. Poser **seulement** les questions de ce module (ex. Q5 pour `jobs`), une à la fois, « je passe » possible.
2. `python3 scripts/<cli>.py init . --ajouter <module> --plan` : montrer ce qui sera posé, et ce qui est **gardé**
   (un fichier déjà là n'est jamais remplacé : l'instance prime).
3. Sur son « oui » : la même commande sans `--plan` ; deux fois = une fois (idempotent). Puis `check`, et une nouvelle
   session pour que les commandes et agents ajoutés soient lus.
Refusé sans rien écrire : module inconnu, prérequis absent (ex. `veille` sans `email`), comptes manquants.

## Garde-fous
- Aucune réponse inventée ni complétée : une question passée reste vide.
- Les verrous (`.claude/settings.json`, `scripts/hooks/`) viennent du moteur ; on ne les retire jamais.
- Aucun compte créé, aucun mail envoyé, aucun accès donné à la place de l'utilisateur.
- **Le moteur ne se modifie pas pendant une installation** (séance d'essai du 04/12/2026 : sur une remarque de
  l'utilisateur, la session avait réécrit ce déroulé). Ce dossier est le même pour tous ; aucune écriture n'y entre,
  ni commande, ni gabarit, ni fichier de travail. Une remarque sur le déroulé se note dans ses mots, se dit (« je le
  garde pour l'améliorer ») et **s'écrit dans les réponses, mot pour mot** : `remarques: ["…", "…"]` (séance d'essai du
  05/12/2026 : deux remarques promises « depuis ton assistant » n'étaient écrites nulle part). L'accueil du premier
  matin les rappelle ; elles partent au mainteneur, sur son oui, par `/contribute` ; ce qui lui est propre va dans **son** assistant
  une fois créé (sa description de projet, son premier skill).
- **Aucune capacité annoncée sans avoir été essayée** (même séance : un envoi par messagerie « avec ton accord »
  promis, jamais essayé). Cela vise un branchement, un envoi, un outil extérieur : ce qu'aucun module ne porte se dit
  tel quel, « pas encore essayé : je le note, on le regardera ensemble quand ton assistant sera là » ; jamais « c'est
  possible ». Proposer, rédiger, mettre en forme à partir de ce qu'il donne n'en fait pas partie : l'assistant sait le
  faire, et le dit, avec la relecture par l'utilisateur (séance du 05/12 : « il faut que ce soit très clair sur le
  fait que tu peux me faire mes exercices […] avec un regard humain »).
