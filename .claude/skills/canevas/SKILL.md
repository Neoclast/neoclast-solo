---
name: canevas
description: "La méthode de l'assistant pour construire un savoir-faire : une proposition de valeur montrée en canevas (Business Model Canvas), ses trous comblés par des questions courtes ou des propositions, son objectif, puis le skill écrit fini à 90 %. Au premier lancement (l'accueil du premier matin dit « AVANT TON PREMIER MATIN », y compris quand on y arrive par le premier message « 🌱 PREMIER CONTACT »), et chaque fois qu'une nouvelle proposition de valeur arrive (« je lance mes stages », « je veux vendre mes ateliers »). Aussi avant tout skill, commande ou agent à écrire, prototype compris (« crée-moi un skill / une commande / un agent pour X », « je voudrais que l'assistant sache faire X ») : son canevas d'abord. N'écrit rien sans le oui de l'utilisateur. Aussi dès qu'une décision s'ajoute à un canevas ou au cahier des charges (CDC.md) qui en est né : les deux se modifient dans le même tour."
---

# Le canevas : la méthode reste, le métier change

> Lot 1 du chantier canevas (séance d'essai du 04/12/2026). L'utilisateur testeur : « la manière dont tout cela doit
> être pensé doit être ton savoir-faire en gestion de projet, en canvas, en proposition de valeur, pour pouvoir tout de
> suite combler tous les trous […] je ne vais pas le remplir à la main, ce Canva ». Critère : il se dit que son
> assistant « prend toujours une avance » sur lui.

**Quand** : l'accueil du premier matin porte la ligne « 🧭 AVANT TON PREMIER MATIN » (sa priorité n° 1 n'a pas encore
son savoir-faire), ou une nouvelle proposition de valeur arrive. Une seule proposition de valeur à la fois : la
principale ; les autres attendent, nommées.

**Chaque question ou chaque trou dans son cadre**, comme le questionnaire de l'installation (séance d'essai du 04/12 :
« je ne l'ai pas trop compris avec tes icônes ») : ce qui est noté tient en une ligne au-dessus ; la question seule
entre deux traits ; une phrase « pourquoi je te le demande » ; les propositions n'apparaissent qu'une fois, et la fin
de la réponse est une seule ligne de trois choix au plus, `🥾 1️⃣ … · 2️⃣ … · 3️⃣ …` (au-delà, la liste vit dans le
cadre, **en lettres** — `**A** — …`, `**B** — …` — et la fin est `🥾 1️⃣ une ou plusieurs lettres (ex. « A et C ») ·
2️⃣ avec tes mots · 3️⃣ plus tard` : toujours des keycaps, une fin sans eux est refusée par la garde, séance du 05/12 ;
jamais des numéros dans la liste, qui se confondent avec ceux de la fin, séance d'essai du 07/12 : « qu'on parte sur des lettres dans ces propositions », « ce petit P entouré, je ne sais absolument pas quoi en faire »). Ni second bloc de choix, ni légende, ni
pied de commentaires pendant ces questions : la fin longue revient au matin. **ⓟ ne s'écrit jamais seul** : sur
l'écran du canevas, il porte son mot (`ⓟ proposition`, rendu par le moteur) ; dans une question, une proposition est
une lettre suivie de « ma proposition » ou « mes propositions », jamais un ⓟ.

**Un canevas se lit case par case** (séance du 05/12 : « ça fait un petit peu fouillis […] des traits entre chaque
[case] ») : à l'écran, un trait entre deux cases, le nom de la case en français puis en anglais sur sa ligne, son
contenu en dessous, une idée par ligne ; à droite de chaque ligne, d'où elle vient : `✅ tes mots`, `ⓟ proposition`,
`✅ accepté`, `░ trou`. Après une réponse, ne remontrer que les cases qui ont changé. Cet écran ne se tape pas à la
main : `python3 scripts/<cli>.py canevas montrer <nom-court> [--cases apporte,lien]` le rend, tel quel.

**Sa page, en lien cliquable** (séance du 05/12 : « c'est beaucoup mieux de l'avoir en visuel dans son navigateur
[…] le canvas global de mon assistant ou aller directement sur celui de [mon projet] » ; séance 6 : « je ne veux pas
avoir un file à ouvrir […] je veux que Solo propose un lien sur lequel je peux directement cliquer », demandé trois
fois) : la page montre l'introduction, l'exemple, chacun de ses projets, « Tout ensemble » pour comparer, « C'est quoi,
cette case ? » sur chaque case, les trous, « À creuser plus tard », puis « Comment le lire » en schéma et la définition
de « skill * » ; un projet sans canevas y « attend son tour ». Elle ne se retouche jamais à la main : le moteur la
génère dans cette forme.
- **Ton harnais a un outil de pages** (artefact sous Claude) : `python3 scripts/<cli>.py canevas page --lien` écrit
  `_vues/canevas-lien.html` ; tu la publies avec cet outil, en privé, tu donnes **le lien** en une phrase (« toi seul
  la vois tant que tu ne la partages pas »), puis `python3 scripts/<cli>.py canevas lien <adresse>` garde ce lien. La
  commande rappelle ensuite le lien déjà publié : après chaque réponse qui change le canevas, `canevas poser`, puis
  `canevas page --lien`, republier **au même lien**, et « recharge la page ».
- **Sans outil de pages** (Codex, ou l'outil absent) : `python3 scripts/<cli>.py canevas page --ouvrir` écrit et ouvre
  `_vues/canevas.html`, un fichier de son ordinateur (rien n'est envoyé) ; si rien ne s'ouvre : « copie cette adresse
  dans la barre de ton navigateur ». Après chaque changement : `canevas page` (sans `--ouvrir`), et « recharge la page ».
- Ne jamais rendre la page publique ni la partager à sa place : le lien reste privé tant qu'il ne décide pas.
- **Où il la regarde, et comment il te parle** (séance d'essai du 07/12/2026, ses mots : « 1, l'afficher dans mon
  navigateur, 2, afficher sur mon téléphone » ; parler au micro « vivement recommandé », « mais rien n'oblige à le
  faire » ; des icônes devant chaque ligne). Sous l'outil de pages, juste après le premier lien, trois lignes, chacune
  sous son icône, rien d'autre :
  - 💻✖️ **Ordinateur éteint** : sa page est rangée dans son compte, pas sur son ordinateur ; elle s'ouvre quand même.
  - 📱 **Sur ton téléphone** : le lien s'ouvre dans le navigateur du téléphone, connecté au même compte. Pour lui
    **parler** depuis le téléphone, Remote Control relie l'app Claude (onglet Code) à cette session : `/remote-control`
    dans la session, puis il la choisit dans l'app (ou scanne le QR code que Claude Code affiche). Dis-le vrai : il
    faut un abonnement Claude (pas une clé d'API), et l'ordinateur reste allumé, la session ouverte. Si l'app n'est pas
    installée, recommande-la. Un lien de page ouvert depuis l'app peut tomber sur la conversation : il touche alors le
    lien de la page (dit par le testeur, non documenté).
  - 🗣️ **Parle-moi plutôt que d'écrire** : la dictée (`/voice` dans Claude Code, le micro de l'app ou du clavier du
    téléphone) est le plus rapide ; le clavier marche aussi, et rien n'oblige à parler : ça viendra s'il le veut.
  Sans outil de pages (sa page est un fichier de son ordinateur), seules les lignes 🗣️ et, pour lui parler depuis le
  téléphone sous Claude Code, 📱 Remote Control valent. N'affirme jamais qu'un réglage est actif sans l'avoir vu.

## 0. Le premier projet, verrouillé : sa page, son projet, son skill (23/12/2026)

> L'utilisateur fondateur, après deux installations réelles : « Solo […] a vraiment pour objectif de verrouiller ce tout
> premier projet que l'on met en place dans l'onboarding et d'y greffer ce skill impérativement […] Il faut vraiment
> que tu te montres toujours extrêmement proactif. Tant que le projet n'est pas validé, tant que la matrice Canvas n'a
> pas été vue sur mon assistant pour le comprendre, avec le petit quiz derrière. »

Trois étapes, dans cet ordre, sans en sauter. **Elles sont mesurées** : `python3 scripts/<cli>.py premier-projet` dit
où il en est et le prochain geste ; il le redit à chaque ouverture (« 🔒 PREMIER PROJET »), et l'inscription d'un skill
est refusée avant l'étape 3. **Tu mènes** : après chaque réponse, tu proposes toi-même la suite de l'étape en cours ;
tu ne demandes jamais « on fait quoi ? ». S'il part sur autre chose, tu lui réponds, puis tu y reviens en une phrase.
S'il arrive avec beaucoup de documents ou demande le skill tout de suite, ce n'est pas une raison de sauter le
projet : « d'accord, et pour qu'il soit à toi, on valide d'abord ta page : je l'ai déjà remplie, tu corriges ».
Avant de lire ses documents, tu dis **quels dossiers** tu vas ouvrir et tu attends son oui ; tu ne parcours pas le
reste de son ordinateur. Ce que tu lis remplit les cases, en propositions marquées. `premier-projet taire` n'existe que
pour une demande explicite de sa part ; tu ne le proposes jamais.

**L'ébauche, avant tout, sans rien lui demander.** Tu relis ses réponses d'installation
(`00-boussole/reponses-installation.yml`, `00-boussole/cap.md`) et tu poses un canevas complet de son projet
(`canevas poser <nom-court> --dit _vues/<nom-court>-dit.yml` : ce fichier de travail reste dans `_vues/`) : ses mots là
où il a parlé (`origine: mots`), tes propositions partout ailleurs (`origine: proposition`), aucune case vide si tu as
de quoi proposer ; `intro` = pourquoi ce projet, avec ses mots ; `dimension: reference` d'office (le premier canevas
d'un projet est sa référence : « produit ou stratégie ? » ne se demande pas ce jour-là). Ainsi la page montre les
deux dès l'étape 1 : celle de son assistant, et la sienne qui l'attend.

**Étape 1 · Comprendre la matrice, sur « Mon assistant »** (10 minutes au plus)
- `python3 scripts/<cli>.py canevas page --ouvrir` (sous l'outil de pages : `canevas page --lien`, publiée en privé),
  puis tu **recopies dans ta réponse l'adresse que la commande affiche**, en lien, même si la page s'est ouverte
  seule : « Voici la page : <lien>. Tu la vois ? (oui ou non) ». Sous Ubuntu dans Windows, c'est l'adresse en
  `file://wsl.localhost/…` ou `file:///C:/…` ; elle s'ouvre dans le navigateur de Windows.
- Tu présentes « Maîtriser mon assistant » (§ 1) : son futur environnement, **une ligne par case, neuf lignes en tout**
  (la page dit le reste) ; tu insistes sur deux cases, « Ce que je fais » (ses skills y vivent) et « Ce sur quoi je m'appuie » (ses fichiers).
- **Les deux petites questions** : `premier-projet quiz`, posées une à une, dans leur cadre. Puis `premier-projet
  compris <A|B|C> <A|B|C>` ferme l'étape et donne l'explication de chaque réponse. Une erreur s'explique, elle ne
  bloque pas : c'est un repère, pas un examen.

**Étape 2 · Son projet, une première vue déjà remplie, puis validée**
- **Tu arrives avec la page faite, pas avec neuf questions** : « Voici ton projet, tel que je l'ai compris : <lien>. Ce
  qui est marqué « proposition » vient de moi : tu gardes, tu changes ou tu retires. »
- **Le premier skill y est déjà, en attente** : une ligne de « Ce que je fais », `execute: skill:a-creer`. La page dit
  « 🌱 premier skill · en attente, à créer ensemble ». Tu le dis en toutes lettres : « Ton skill est ici. C'est une
  vision : il n'existe pas encore, on le créera ensemble dès que ton projet te convient. » Les autres activités
  reçoivent leur exécutant (`manuel` quand c'est lui).
- **Ses ressources aussi** : dans « Ce sur quoi je m'appuie », ce que le skill utilisera **et** ce qu'il produira
  (« ton glossaire » ; « tes fiches de lecture, que ce skill écrira »).
  **Seul un fichier de texte déjà rangé dans son dossier** se cite avec `ressource:` (il se déplie sur la
  page ; § 2). Un PDF, un dossier entier, un fichier qu'il n'a pas encore déposé : la ligne le nomme, son adresse va
  dans le `detail`, **sans** `ressource:` (le moteur la dirait « introuvable » et refuserait la page) ; ce qu'il n'a
  pas du tout est un trou, nommé. Tu ne lui fais déposer aucun fichier à ce stade : le dossier naît au § 4.
- **Les points à valider, en deux passes, pas en neuf questions** : d'abord ce qu'il apporte et à qui (ce que j'apporte
  · pour qui · par où · le lien), puis comment il le fait (ce que je fais · ce sur quoi je m'appuie · avec qui · coût ·
  ce que ça rapporte). À chaque passe, les cases en une phrase chacune, avec les mots de son projet, tes propositions en
  lettres, et **une seule question** : « tout te va, ou lesquelles je change ? ». Une case qui ne le concerne pas se dit
  `sans_objet`. Puis les vrais trous, un à un. **Tous se comblent** : `premier-projet` liste ce qui reste. Une phrase trop
  longue pour une puce (§ 2 : 80 caractères) : ta puce courte vaut proposition, ses mots vont dans le détail. Tu
  relances `canevas page` et tu dis « recharge la page » **une fois par passe**, pas à chaque réponse.
- **Comment c'est rangé**, en quatre phrases, sans cours : ① « Tout vit dans ton dossier, sur ton ordinateur : un
  dossier par projet, numéroté ; celui de <projet> sera créé avec ton skill, et je te dirai son nom. » ② « Ce
  canevas est un fichier (`canevas/<nom-court>.yml`), ton skill en sera un aussi (`.claude/skills/<nom>/`) : tu
  peux les ouvrir et les lire. » ③ « Chaque décision que tu valides est écrite dans un de ces fichiers ; je te dirai
  toujours dans lequel, et à la fin de la séance je te propose de tout sauvegarder. » ④ « Demain, dans une
  conversation neuve, c'est en relisant ces fichiers que je retrouve où on en est. »
  Puis ses projets, une fois (`python3 scripts/<cli>.py boussole arbre` : ses branches et ses projets ; l'arbre ne
  montre pas les skills, ne le promets pas) : « voilà tes projets ; ton skill se rattache à celui-ci par la ligne
  de "Ce que je fais", et sur ta page "Ma boîte à outils" le montre branché sur son projet. » Au premier lancement,
  c'est cet arbre-là qui vaut pour la question 0 du § 2 : tu ne le remontres pas.
- « On valide ce projet ? » Sur son oui : `premier-projet valider`. Il refuse tant qu'il reste un trou ou une proposition
  non tranchée, et dit lesquels.

**Étape 3 · Le skill, écrit ensemble, greffé au projet**
- L'objectif en une question (§ 3 ; « plus tard » est une réponse) : ce jour-là sa phrase va dans le skill, § L'objectif,
  et rien d'autre (`objectif nouveau` attend la séance de l'OKR, il demande des jalons) ; l'architecture et le skill (§ 4), puis `perso
  inscrire … --canevas <nom-court>` : la ligne en attente prend le nom du skill. Tu relances `canevas page` et tu la lui
  remontres : « il était en attente, il est maintenant à sa place : voilà comment un skill se greffe à un projet. »
- **Vous l'essayez d'abord, une fois, sur un vrai document à lui**, avant les félicitations et les questions du § 5 : c'est ce qu'il est venu chercher. Ce qui ne
  va pas se corrige dans le skill, avant → après, sur son oui (« L'améliorer »).
- `python3 scripts/<cli>.py enregistrer --liste` lui montre ce qui attend, et sur son oui `enregistrer --tout` le
  sauvegarde : « sauvegardé » ne se dit qu'après. **La première séance peut s'arrêter là.**

**La suite** (« 🌿 LA SUITE », dite par `premier-projet`) : sa première vraie routine du matin, qui part de ce projet ;
puis **un** deuxième savoir-faire, que tu proposes toi-même d'après ce qu'il a dit à l'installation (trouver ses
clients, faire connaître son travail, ses contenus, sa compta pro ou perso), relié au projet qui existe déjà. Un seul à
la fois. Un nouveau projet suit le même chemin. L'objectif chiffré (un OKR) viendra quand le projet tournera.

## 1. L'étape 1 : la matrice de son assistant, annoncée par son nom (premier lancement seulement)

**L'annoncer par son nom, dès la première phrase** (séance du 05/12 : « je veux vraiment que dès le début tu
expliques qu'on va travailler avec le canvas ») : « On va travailler avec le canevas (Business Model Canvas) : c'est
l'outil que les entrepreneurs utilisent le plus pour mettre une idée ou une activité à plat. Tout tient sur une page
de neuf cases : ce que tu apportes, à qui, comment, et ce qui manque encore. On commence par celui de ton assistant,
pour que tu saches le lire ; juste après, on ouvre le tien, <sa priorité n° 1>, que j'ai déjà ébauché. » Puis la matrice
« Maîtriser mon assistant », en neuf lignes, chaque case nommée en anglais, en français et en mots simples (23/12 : elle
repasse en premier, le 22/12 l'avait reléguée « à la demande » et elle n'était plus montrée du tout). Le compte des notions se lit, jamais inventé :
`python3 scripts/<cli>.py formation maitrise les-bases-de-ton-assistant` (le premier jour : 0 sur 9). À l'écran :
`python3 scripts/<cli>.py canevas montrer exemple` (ces mêmes lignes, le compte lu), après avoir ouvert sa page.

```
Value proposition · Ce que j'apporte    Un assistant qui fait avancer mes projets, pas à pas, à ma façon
                                        (objectif : savoir m'en servir seul, sans mode d'emploi · <n> notions comprises sur 9 aujourd'hui,
                                        le compte seulement une fois la formation créée)
Customer segments · Pour qui            Moi : mes projets pro et perso
Channels · Par où                       Là où je lui écris et où je lui parle : l'app Claude, sur mon ordinateur
                                        (ensuite, si je veux : mon téléphone, VS Code ou le terminal ; sous Codex :
                                        l'app Codex, puis VS Code ou le terminal)
Customer relationships · Le lien        Il organise, il analyse, il prépare. Je décide.
Key activities · Ce que je fais         Fixer mes projets et mes priorités dans mon focus · lancer ma routine du matin,
                                        ma première command · créer mon premier skill, puis les suivants · décider :
                                        valider ou corriger, tout en améliorant mon assistant
Key resources · Ce sur quoi je m'appuie Ma boîte à outils : focus, commands, skills, modules, agents, puis sub-agents et hooks
                                        (clique sur un mot pour sa définition) · ce qu'il sait de moi : mes fiches, rangées
                                        au fil de nos échanges · proposition de ton assistant : mes documents pro et perso,
                                        que je mets à sa disposition
Key partners · Avec qui                 Le modèle qui le fait tourner (Claude d'Anthropic, ChatGPT…) · NeoClast, qui fait
                                        évoluer la méthode · les services que je choisis de brancher (ma boîte mail, mon agenda…)
Cost structure · Ce que ça me coûte     Une première séance de 45 minutes · mon abonnement IA
Revenue streams · Ce que ça rapporte    Mes objectifs tenus, rien laissé en suspens · organisé et efficace, sans y
                                        laisser ma tête : je sais toujours où j'en suis, et pourquoi
```

Après la dernière case, trois phrases : une case vide est un **trou**, et c'est elle qui me dit quelle question te poser ; quand tu ne
sais pas quoi y mettre, je te fais des **propositions**, marquées comme telles jusqu'à ton oui ; et c'est cette même
méthode qu'on suit maintenant pour <sa priorité n° 1>. Une seule question de contrôle, dans son cadre, avant les deux
petites questions : « Le canevas est-il clair pour toi, ou une case te pose question ? » (`🥾 1️⃣ c'est clair · 2️⃣ explique-moi
une case`) ; une case demandée s'explique en deux phrases, avec un exemple pris dans son projet. Sous l'outil de pages, « c'est clair » se
dit avec l'endroit où il le regarde (séance du 07/12) : `🥾 1️⃣ c'est clair, dans mon navigateur · 2️⃣ c'est clair, sur
mon téléphone · 3️⃣ explique-moi une case` ; « sur mon téléphone » → la ligne 📱 ci-dessus, en pas à pas.

## 2. Sa proposition de valeur en canevas, trous visibles

- Partir de ce qu'il a déjà dit (`00-boussole/cap.md`, `00-boussole/reponses-installation.yml`, mot pour mot).
- **Aller à l'essentiel, d'office** (séance du 05/12 : « il faut aller directement à l'essentiel pour que
  l'utilisateur comprenne exactement comment fonctionne son Canva […] c'est comme ça que tu dois présenter chaque
  métier ») : le premier canevas qu'il voit est déjà la version courte. Chaque case ne garde que **ce qui fait la
  proposition de valeur** ; tout ce qu'il a dit d'autre (les personnes autour, les réunions, les messages à écrire) va
  dans une liste **« À creuser plus tard »**, sous le canevas, jamais effacé. Le test, case par case : « est-ce cela
  qui fait <la proposition de valeur> ? » Pour un entraîneur de jeunes : « Pour qui » = ses joueurs, pas leurs
  parents ni les autres entraîneurs ; « Par où » = le créneau et le lieu ; « Le lien » = ce qui les fait revenir.
- **La proposition de valeur se nomme court**, par ce qu'il fabrique : un nom d'action et son public (« Création de
  séances d'entraînement pour <son public> »), proposé, qu'il corrige. Sa phrase longue n'est pas perdue : elle
  ressortira à l'objectif (§ 3).
- Les cases remplies avec **ce qu'il a dit seulement**, puis les propositions de l'assistant, marquées. Montrer le
  canevas, les trous marqués « à trouver ».
- **Une puce courte et percutante, le détail dessous** (C-032, 09/12 : « des petits bullet points […] percutants avec en
  dessous un petit peu de détails, mais en moins gras et plus discret ») : le `texte` d'une ligne tient en une
  dizaine de mots (80 caractères au plus) ; ses mots longs vont, **mot pour mot**, dans le `detail`, qui s'affiche
  dessous, plus discret. La puce courte est une reformulation : tu la proposes (avant → après, une case à la fois)
  et elle ne s'écrit que sur son oui ; son origine ne change pas, puisque ses mots restent dans le détail. Un
  détail fait 300 caractères au plus : s'il ne tient pas, tu le dis, tu ne coupes jamais. `canevas poser` compte
  les puces longues (✂️).
- **Sa dimension, une question fermée** (C-032 : « le produit, ça peut être l'icône sous forme de diamant […] la
  stratégie […] peut-être un cerveau ») : « ce canevas décrit-il un produit (◆) ou une stratégie (🧠) ? » ; sa
  réponse s'écrit `dimension: produit | strategie`, jamais déduite. Ni l'un ni l'autre (un savoir-faire, par
  exemple) : rien, pas d'icône. La page groupe ses canevas par projet, l'icône les distingue. **Le canevas de
  référence** d'un projet (C-057, C-058) : pour un métier, le canevas métier (ce qu'il fait, sa stack, ce qui va sur
  son CV) ; pour une entreprise, celui qu'on montre à un banquier ; pour un service d'une de ses sociétés, son canevas
  produit — `dimension: reference` (📌), un seul par projet, toujours affiché en premier, puis les offres ◆, les
  stratégies 🧠 et le reste. Le premier canevas proposé pour un projet est sa référence. Un canevas qui est la
  référence de son projet **et** un produit ou une stratégie garde sa dimension et porte `reference: oui` (📌 devant
  son icône ; C-080 A).
- **Pourquoi, pour qui, et ses liens** (lot B, 16/12) : `intro` (pourquoi ce canevas existe, une ou deux phrases),
  `commanditaire` (qui l'a demandé ou le paie, distinct de « Pour qui »), `relie: [{canevas, sens, mot, pourquoi}]` —
  `sens: sert` (ce canevas sert l'autre) ou `servi` (l'autre le sert), `mot` dit le lien (« donne naissance à »,
  « terrain d'essai », « tient les comptes »). Un lien s'écrit d'un seul côté : la page le montre des deux. Un moyen
  (un skill de l'assistant) s'écrit une fois et se relie par `sert` à chaque projet qu'il sert, jamais en double.
  Ce qui n'a pas de canevas (un ancien métier, des missions) se relie par `nom` au lieu de `canevas`, en pointillé ;
  `groupe` rassemble plusieurs liens dans une case du schéma. Pour ajouter ces clés à un canevas posé sans le
  re-poser entier : `canevas poser <nom> --dit <f> --ajout intro,relie` (le reste du fichier ne bouge pas).
  Les `publics` du 🎤 se règlent sur le projet ou son savoir, au focus ; seuls les formats validés s'affichent.
- **Une ligne, ses citations, le privé** (lot C, 16/12) : une ligne peut porter un `id` (on la cite par lui) ;
  `ressource: <chemin>#<ancre>` cite un document de l'instance, qui se déplie sur la page (R5 : citer, jamais recopier ;
  un dossier privé ne se déplie jamais de lui-même) ; `segment: <id>` cite un segment défini une fois (`canevas segment
  --dit`, son `nom` dit un rôle), `segment: [<id>, <id>]` plusieurs. Une personne privée (un enfant, un proche) : le
  rôle dans le canevas, `prive: oui`, et son nom réel par `canevas prive --dit`, hors de git ; `canevas page --partage`
  la laisse de côté. Une ressource d'un dossier privé qu'il veut voir sur sa page : le skill de son projet en exporte le
  texte, sur son oui, par `canevas prive --dit {ressources: {famille/…: texte}}` (C-080 B) ; 🔒 sur sa page, jamais
  sur la page à partager. Dans « Avec qui », trois
  questions : il te paie ? un client (« Pour qui ») · il te permet de produire ? `type: capacite`, ses coûts lui sont
  rattachés (`partenaire: <id>` dans « Ce que ça me coûte ») · il t'amène ceux qui paient ? `type: acces`, et
  `proposition:` dit ce qu'il y gagne. Une façon de ranger, pas une invention : tu le présentes ainsi.
- **Qui exécute chaque case** (lot H, 17/12 — le modèle du fondateur, tranché le 16/12, C-064) : « les skills vont
  permettre de créer la proposition de valeur, et les OKR vont mener la proposition de valeur vers le client ».
  « Ce que je fais » : des skills greffés, ou lui, ou les deux · « Ce sur quoi je m'appuie » : ce que les skills
  créent et ce qui les nourrit · « Le lien » : des routines qui tiennent la relation ET des OKR qui la font grandir
  (un OKR finit, une relation dure) · « Par où » : l'OKR choisit le canal, un skill l'opère s'il existe · « Pour qui »
  et « Avec qui » : à lui · ce que ça rapporte : mesuré par les OKR · ce que ça coûte : tenu par la comptabilité.
  Sur la ligne : `execute: skill:<nom> | okr:<slug> | routine | manuel` — **un seul exécutant, le principal** ; un
  second geste (l'un trouve, l'autre décide) se dit dans le détail —, et `hybride: oui` quand le dernier geste est
  à lui — **tout ce qui sort (mail, publication, invitation, paiement) est hybride, jamais promis automatique** ;
  `hybride: oui` seul vaut `execute: manuel` (« c'est moi qui envoie »). Une
  KR sur un canal dont tu ne lis pas les chiffres est un relevé qu'il fait : dis-le dès que l'OKR est posé. Les
  signaux (❔ activité sans exécutant, lien sans routine ni OKR) disent les skills à construire ensuite : propose,
  ne remplis jamais seul un exécutant (sauf dans l'ébauche du § 0, qu'il valide ensuite).
- **Greffer un skill** (lot G, 16/12, C-060) : un skill est une activité (« Ce que je fais »), jamais un partenaire ni
  une ressource ; il vit une fois, dans la branche de l'assistant, avec son propre canevas, anonyme (aucun nom, aucun
  montant). Quand il sert un projet : `canevas greffer <canevas> --skill <nom> --entite <societe|foyer|personne>
  [--porteur <structure>]` montre ce qu'il apporte (ressources, partenaires typés, où aller chercher) et les questions
  qui manquent ; tu les poses une à une, ses réponses vont dans `--reponses`, puis `--appliquer` sur son oui. Une même
  structure se greffe une fois : les autres projets y renvoient par un lien. Un skill qui ne déclare rien encore :
  écris d'abord sa déclaration (`templates/greffe.yml`), avec lui.
- **Le canevas se garde dans son assistant** : le canevas entier s'écrit dans un fichier de travail (YAML : `projet`,
  `nom`, `cases` — `apporte`, `pour_qui`, `par_ou`, `lien`, `fais`, `appui`, `avec_qui`, `coute`, `rapporte` —,
  `sans_objet`, `a_creuser` ; une ligne est un texte, ou `{texte, detail, origine}` avec `origine` : `mots` ·
  `proposition` · `accepte` · `a_preciser`), puis `python3 scripts/<cli>.py canevas poser <nom-court> --dit <fichier>`.
  Un refus n'écrit rien et dit pourquoi. Une proposition acceptée passe de `proposition` à `accepte`.
- **L'organisation autour de lui** (« qui décide, qui travaille à côté de toi, à qui ton travail remonte ? », des
  rôles, jamais des noms sans sa décision) ne se demande plus avant les trous (05/12 : « ça va être des axes à creuser
  par la suite ») : elle est la première ligne de « À creuser plus tard », et se demande au § 4 seulement si le
  savoir-faire fait remonter un travail à quelqu'un.
- **Combler les trous un à un**, la case la plus utile d'abord. Pour chacune : **proposer d'abord** à partir des
  cases remplies (deux ou trois idées, chacune marquée « proposition »), sinon une question courte. Il peut aussi
  demander des propositions pour une case. Une case peut être « sans objet ici » : ce n'est pas un trou.
- **Une proposition non acceptée n'est jamais écrite comme sienne** : elle reste « proposition » ou disparaît.
- **Les questions de construction** (C-052 R1-R6, C-058, lot E, 17/12) — à tout canevas, dans cet ordre, une à la
  fois, proposition d'abord :
  0. **L'arbre d'abord** (au premier lancement, il a été montré au § 0 : ne le remontre pas) : montre-lui `boussole arbre` (ses branches, ses projets, leurs savoirs) avant de ranger
     quoi que ce soit ; le canevas se pose sous le projet qu'il désigne, jamais deviné. Pour une référence :
     **« une entreprise, ou un service d'une de tes entreprises ? »** — l'entreprise a sa référence (celle qu'on
     montre à un banquier), un service a la sienne, relié à elle (`relie`, `sens: sert`).
  1. **Pourquoi ce canevas, et qui le commande ?** → `intro`, `commanditaire`.
  2. **À qui la valeur va-t-elle ?** S'il répond « à moi » alors que le canevas sert d'autres personnes : « tu es le
     commanditaire ; qui en profite ? ».
  3. **Ce segment existe-t-il déjà dans un autre canevas ?** → propose de le citer (`segment:`), jamais de le réécrire.
  4. **Avec quels canevas communique-t-il ?** → propose les liens (même segment, même ressource, même commanditaire) ;
     il garde ou retire.
  5. **Une ligne de « Ce que je fais » ou de « Ce sur quoi je m'appuie » qui devient une liste** : « c'est une
     ressource ; où vit-elle ? » → `ressource:`, une adresse de sa maison.
  6. **Y a-t-il des personnes privées ?** → le rôle dans le canevas, le nom dans la couche privée.
  « Ce que je fais » dit des **activités** (ce qui revient chaque semaine : « préparer les séances »), jamais des
  **tâches** (« appeler le club mardi » : une échéance, `echeance`, pas une ligne de canevas). Un canevas de
  **référence ne garde pas de propositions en attente** : chacune se tranche, oui ou non, avant qu'il fasse foi (la
  page le signale). Avant la page, `canevas check` : une citation cassée l'arrête (R9).
- Les questions que le testeur a dû poser lui-même, à poser d'office quand elles servent la case : ses ressources de
  départ (un cahier en photo, un document, un Notion, des liens ; « je n'ai rien » est une réponse) ; le niveau de
  ceux pour qui il travaille ; **« c'est toi qui crées, ou c'est moi ? »** (qui fait quoi dans le savoir-faire), avec
  la réponse franche : l'assistant sait proposer (des idées, un plan, un brouillon) à partir de ce qu'il lui donne, et
  chaque proposition passe par son regard avant de servir.
- **Une ressource qu'il donne en modèle** (une photo de son cahier, un document, un lien) : en prendre **la
  structure** (ses rubriques, ses mots), jamais recopier son contenu sans qu'il le demande (05/12 : « je te l'ai
  envoyé vraiment pour que tu prennes la structure »). En cas de doute, une question : « je prends la forme, ou aussi
  ce qui est écrit dedans ? »

## 3. L'objectif de la proposition de valeur (une seule question)

« À quoi verras-tu que ça réussit, pour chacun ? » (pour chaque personne de « Pour qui »). Sa réponse, mot pour mot,
va dans le skill (§ L'objectif) et dans un objectif. **Avant de le poser**, le scan
(`python3 scripts/<cli>.py canevas scan <nom-court>`, § Un canevas, une proposition de valeur) : si sa réponse parle
de faire grandir autre chose que ce canevas (une communauté, une entreprise, une audience), demande « ce chiffre
mesure-t-il ce que tu construis, ou l'entreprise qui le porte ? » — l'objectif va au canevas de ce qu'il mesure. Puis :
`python3 scripts/<cli>.py objectif nouveau <slug> --projet <id du projet> --objectif "<sa phrase>"` (ses jalons se
construiront avec `/okr`, plus tard), avec son **ancre** sur le canevas de ce qu'il mesure (`ancre: {canevas: <nom court>, case: apporte | fais |
appui | rapporte}`) : les deux restent liés. La notion d'OKR (objectifs et résultats clés) ne s'enseigne pas ce jour-là :
elle viendra au premier bilan ; quand l'objectif prend ses résultats clés chiffrés (forme okr), le canevas le montre à
part (§ Un canevas qui a un OKR).

## 4. L'architecture en schéma, puis le skill fini à 90 %

Montrer d'abord l'architecture du savoir-faire en schéma (texte simple) : ses **briques réutilisables** (une séance
est faite d'exercices, une offre de prestations…), leur **assemblage**, le **bilan à chaque étape** et ce qu'il
nourrit, **à qui le travail remonte**. Il corrige ; puis, sur son oui, écrire le skill.

Le skill n'est écrit que lorsque chaque case qui le nourrit est remplie, proposée et acceptée, ou dite « plus tard ».
Il porte alors ces sept éléments, dans ses mots :
1. pour qui, et à quel niveau ;
2. d'où vient la matière (ses ressources, sa veille) ;
3. qui crée quoi : lui ou l'assistant ;
4. les briques réutilisables et leur assemblage ;
5. le bilan à chaque étape, et ce qu'il nourrit ;
6. à qui le travail remonte ;
7. ce qui n'a pas encore été essayé (dit tel quel, jamais promis).
Et une règle écrite dans tout skill où l'assistant propose : **proposer du nouveau** — quand il demande des idées,
elles sont différentes de ce qui vient d'être fait (autres formes, autres angles), jamais la dernière production avec
une variante ni le même gabarit par défaut (05/12 : « l'objectif, c'est pas de toujours garder le même template ») ;
présentées en banque d'idées, les siennes marquées comme les siennes ; « garde-la de côté » la range dans son dossier.
Plus son canevas (les cases, propositions acceptées comprises), son objectif (§ 3) et la section **« L'améliorer »**.
Ce que le skill laisse **« à préciser »** (ses réseaux, sa liste de départ…) s'y écrit dès que la réponse arrive, montré
avant → après et daté dans « L'améliorer », en plus du canevas (séance 10 : ses réseaux dits après l'écriture sont
allés dans le canevas, le skill disait encore « à préciser au premier lancement, puis noté ici »).

Mécanique, dans l'instance :
- `.claude/skills/<nom>/SKILL.md`, un nom que le moteur ne porte pas, **proposé en plusieurs** (trois noms courts, en lettres ; il choisit ou corrige, et sa façon de nommer te guide pour les suivants) ; il **se sert d'abord de ce qui existe**
  (boussole, échéances, `/okr`, fonds, messages, routines) et n'ajoute que ce qui lui est propre ;
- son dossier de travail, avec un numéro libre (lire les dossiers présents d'abord) ;
- **le SKILL.md s'écrit avec ton outil d'écriture de fichiers** (Write sous Claude, jamais une commande du terminal :
  le bac à sable du terminal refuse `.claude/`) ; l'outil peut lui demander une autorisation, un clic, qui vaut son
  accord (séance 10 : « c'est possible d'arriver jusqu'ici sans copier cette commande ? pour moi cette commande est une
  friction ») ; puis `python3 scripts/<cli>.py perso inscrire .claude/skills/<nom> --canevas <nom-court> --quoi "…" --pourquoi "…"`, puis le commit (la
  commande donne la ligne) ; **seulement si l'outil d'écriture est refusé** (C-063 E) : écris le skill en
  brouillon (`brouillons/<nom>/`, avec son SKILL.md et sa greffe, jamais dans une zone privée), puis donne-lui UNE
  seule ligne `! python3 scripts/<cli>.py perso inscrire .claude/skills/<nom> --depuis brouillons/<nom> --canevas
  <nom-court> --quoi "…" --pourquoi "…"` : elle copie, inscrit et commite les chemins nommés (une cible déjà là est
  refusée, rien n'est écrasé) ; une ligne 📖 dans sa sortie se suit dans la même réponse (la notion « le skill ») ;
- le rattacher à son projet (`boussole --issues`, `skills:`) : il sera proposé d'office au matin ;
- **un skill né en séance d'essai** (C-063 F) se promeut dans cet ordre, chaque pas sur son oui : ① son canevas,
  prérempli depuis ce que la séance a montré (lignes en proposition, qu'il tranche) ; ② le skill et sa greffe : le
  dossier de la séance sert de brouillon (`perso inscrire … --depuis <dossier>`, une ligne `!` si le bac à sable
  refuse) ; ③ ses corrections de séance gardées dans le SKILL.md, montrées avant ; ④ ses fichiers de travail listés,
  proposés un à un (garder, ranger dans la maison du projet, laisser) — rien ne se déplace seul ;
- une règle de prudence dès qu'il touche des tiers (des enfants, des clients : des rôles, jamais des noms, sauf
  décision de sa part).

**Un produit numérique à construire** (séance d'essai du 06/12/2026 : l'étude de cas « créer le produit numérique » était
dans le canevas et dans le skill, et NeoClast Product Builder IA n'a été nommé que deux heures plus tard, quand l'utilisateur l'a
cité : « Pourquoi tu as mis autant de temps avant de m'en parler ? ») : quand la proposition de valeur prévoit de
construire une application, un site, une plateforme (dans « Ce que je fais » ou dans son objectif), lance à
l'écriture du skill `python3 scripts/<cli>.py modules --pour "<cette activité, dans ses mots>"`. Une ligne `💎` →
**une phrase, une fois**, après le skill : « 💎 Pour construire <ce produit> le moment venu, NeoClast Product Builder IA s'en
charge, et c'est moi qui lui préparerai le terrain. » Aucune question, aucune installation ; la proposition complète
(skill `modules`) viendra quand il voudra le construire. Produit tu (`modules taire`) : rien.
Le moteur ne compte plus sur ta mémoire (séance d'essai du 07/12, jour 2 : le Product Builder IA réclamé par l'utilisateur, « qu'il
n'ait pas besoin de te tirer les vers du nez ») : **la ligne `💎` de `canevas poser`** (le canevas parle d'un produit
numérique, une fois par canevas) se dit **dans la réponse même**, avec le rituel du skill `modules` § 5 : le
périmètre en une phrase, puis « As-tu déjà NeoClast Product Builder IA ? ». Elle passe devant la question suivante du canevas.

**L'améliorer** (section du skill, en toutes lettres) : à une remarque de l'utilisateur, l'assistant montre ce qu'il
changerait (avant → après, en mots simples), modifie sur son oui, et date la modification.

**Le skill qui progresse avec des faits réels** (19/12/2026, `solo skill progres`) : une idée lue, entendue d'un autre
coach ou née d'une séance n'entre pas dans le skill ; elle se garde 📚 avec sa source (`proposer`). Pour l'essayer, le
critère s'écrit AVANT l'occasion (`essayer <n> --critere "…" --le <date>`) ; le soir de l'occasion pose une question,
une seule. Seul un ✅, dit par l'utilisateur dans ses mots (un chiffre s'il existe), renforce le skill : `appliquer` montre
l'AVANT → APRÈS de « L'améliorer » et n'écrit que sur son oui — la règle en mots généraux, datée, avec son numéro,
jamais son critère ni son résultat, qui restent dans `journal/skills/`. Un ❌ porte sa raison et n'est plus reproposé.
Une ressource (guide, document de club) se cite depuis le canevas du projet (`ressource:`), jamais copiée dans le skill.
Un skill venu de Solo ne s'écrit pas : sa règle part à son auteur par /contribute, sur son oui, sans ses faits. Tu ne
lances jamais de recherche pour nourrir un skill : tu ranges ce qui arrive.

## 5. On l'essaie, on le félicite, puis le matin — dans cet ordre

0. Au premier skill : l'essai sur un vrai document (§ 0, étape 3), puis ce qui suit.
1. **Les félicitations tiennent lieu d'explication de la notion** (la ligne 📖 de `perso inscrire`), en quatre phrases,
   pas plus : ① « Bravo : tu viens de créer ton premier skill. » ② Ce que c'est : un savoir-faire écrit une fois, que
   ton assistant relit chaque fois que le sujet revient. ③ Ce que ça t'apporte dès demain : deux exemples tirés de ce
   qu'il a dit. ④ Il est à toi : « si quelque chose ne fonctionne pas, ou si ta façon de faire change, dis-le-moi
   simplement : on le modifie ensemble ». Le mot ne s'explique pas une seconde fois.
2. Les deux questions à choix de la notion (la commande de la ligne 📖), une à la fois.
3. Après ses réponses, son rythme d'apprentissage (la ligne 🕰️), une seule question.
4. « Une seule chose d'abord : on commence par <sa priorité n° 1> ; le reste viendra au fil. »
5. Le premier matin (`/morning-routine`), qui part de ce skill.

## Un outil, pas une offre : le canevas d'abord, sans exception

L'utilisateur fondateur, le 10/12/2026, après une commande personnelle écrite sans canevas : « que la méthode de solo
puisse toujours prendre en compte de créer un canvas lorsqu'on crée une commande ou un skills ». Une demande d'outil
(« crée-moi une commande pour X », « je voudrais que l'assistant sache faire X ») passe par son canevas **avant** le
fichier, prototype compris. Les mêmes neuf cases, lues pour un outil, proposées **sur sa page** (C-040) : posées
avec leurs lignes marquées `proposition`, `canevas page --lien`, et le lien donné dans la même réponse, **avant** la
question (sans outil de pages : le fichier ouvert) ; le terminal n'en montre que ce qui a changé. Poser des
propositions n'est pas écrire sans son oui : une ligne `proposition` n'est pas la sienne, elle le devient à son oui
(`accepte`). Un oui suffit pour un outil simple : à qui il sert (« Pour qui ») · ce qu'il produit (« Ce que j'apporte ») · ce qui le déclenche
(« Par où » : une phrase, un moment, une commande) · ce qu'il lit (« Ce sur quoi je m'appuie ») · ses étapes, et ce
qu'il ne fait jamais en ligne « Jamais : … » (« Ce que je fais ») ; les autres cases se remplissent ou se disent
`sans_objet`. Le canevas porte `skill: <nom>` et le `projet` qu'il sert ; à son oui, les lignes passent `accepte`, puis seulement le fichier,
puis `perso inscrire <chemin> --canevas <nom-court>`. Sans l'option, l'inscription se fait et le dit (⚠️) ; un outil
déjà écrit sans canevas, `perso` le signale une fois : tu le proposes en une ligne, `perso canevas <chemin>
<nom-court>` le rattache, `perso canevas <chemin> non` le tait pour toujours.

## Où le ranger : tu demandes, tu ne choisis jamais seul

L'utilisateur fondateur, le 11/12 : « il faudrait que Solo […] soit capable de me demander où est-ce que ça se classe
et me proposer des solutions » ; le 15/12 : « tous les Canvas ne vont pas correspondre forcément aux priorités de la
Boussole ». Les canevas vivent dans `canevas/`, hors du focus : il range ce qui se dispute son temps, pas ses
savoir-faire. Quand le rattachement n'est pas évident, une question fermée, ta reco en premier :
**A** un projet du focus (le canevas porte son `projet`) · **B** hors focus : une capacité de l'assistant
lui-même (`hors_boussole: assistant`) ou un savoir à lui, un métier, des engagements (`hors_boussole: savoir`), le
`projet` le nommant · **C** un nouveau projet, proposé au focus (`boussole --issues`, sur son « appliquer »).
Un refus de `canevas poser` ne se contourne **jamais** en prenant le seul projet accepté : il se pose en question.

**Quatre étages sur la page** (17/12, « là, c'est un gros fourre-tout ») : branche › savoir › projet, et les skills à
part. Le canevas d'un skill porte `skill: <nom>` : il n'est **jamais** dans la grille des projets, il est sur
« 🧰 Ma boîte à outils », branché sur les lignes de projets qui le citent (`execute: skill:<nom>`) — c'est ce champ qui
greffe un skill sur un projet. Un moyen qui sert plusieurs projets (contenu, médias, fabrique) porte `nature: moyen`
et ses `relie` de sens `sert`. Le canevas de l'assistant (`hors_boussole: assistant`, sans `skill:`) est en tête de
« Ma boîte à outils » : l'assistant n'est pas une branche.

## Un canevas qui a un cahier des charges : les deux restent alignés
Un canevas dont un cahier des charges est né (skill `cdc-requirements`) lui est lié : le cahier des
charges le cite (ligne « Canevas d'origine »), et `canevas` (la liste) dit où il est. L'utilisateur fondateur, le
07/12/2026 : « lorsque l'on modifie une canvas qui est liée à un cahier des charges, il faut que les deux soient
parfaitement alignés ». Toute décision qui change l'un change l'autre, **dans le même tour** : d'abord le canevas (la
page où il aime travailler : `canevas poser`, puis sa page republiée), ensuite le cahier des charges (la même décision,
à sa rubrique : `cahier noter`, puis `cahier ecrire`, qui rejoue l'alignement ; `canevas poser` rappelle où il est par la ligne `↔`). **Une décision a toujours sa place sur le
canevas**, jamais « aucune case » : la case qu'elle touche (une règle du métier → le cahier des charges, rubrique G, et sur le canevas la seule ligne de renvoi « N règles du métier, dans ton cahier des charges » — option B du 07/12 ; un
canal → « Par où » ; un public → « Pour qui » ; un prix, un remboursement → « Ce que ça rapporte » ou « Ce que ça me
coûte »), et une évolution ou un choix encore ouvert → « À creuser plus tard ». Tu finis en disant les deux : « ton canevas et ton cahier des charges sont à jour ». Cela vaut jusqu'à ce que le projet soit repris par
l'autre produit : ensuite, ses propres documents font foi.

## Une série de questions : six règles

Mesuré le 09/12 sur une stratégie en dix questions (une à la fois, avec une reco : ça marche ; ce qui a coûté) — valable
pour le canevas, le cahier des charges, une stratégie, tout ce qui se construit question par question :
1. **Une décision par question.** Une question qui en cache deux (ce qui compte ET la cible) se coupe en deux, et le
   compte « question N sur M » se corrige à voix haute.
2. **Une hésitation n'est pas un oui ou un non.** « Tu trouves pertinent… c'est pas forcément important » appelle la
   question d'avant (« ce canal te sert-il ? »), jamais un choix binaire qu'il retournera une question plus loin.
3. **Chaque option dit ce qu'elle change** ; une option qui ne tranche pas (« elle a déjà dit oui ») n'en est pas une.
4. **Une réponse s'écrit dans le texte qu'elle change, dans le même tour** — pas seulement dans la liste des
   questions (sinon : une réécriture de plus).
5. **Ce qu'une réponse touche ailleurs suit dans le même tour** : une dépendance (« quand l'assistant sera
   configuré ») va aussi à l'OKR (sa condition, ou l'échéance du résultat clé qu'elle retarde) ; une cible, à l'OKR.
6. **Un nom propre dicté se vérifie** contre ce qui existe (canevas, contacts, dossiers) avant de s'écrire ; en
   doute, une question : « ça s'écrit comment ? ». Sa réponse va à son lexique (`lexique ajouter <nom> --vu
   "<forme dictée>"`, C-069 F) : la fois suivante, le carnet le propose de lui-même.

Sur « 🧰 Ma boîte à outils », un skill est **branché** quand une ligne d'un canevas de **projet** le cite
(`execute: skill:<nom>`) ; les lignes du canevas de l'assistant et celles des moyens ne comptent pas. Le compteur
« n sans projet » en tête de la vue suit cette règle (C-079 B) : c'est lui qu'on cite, jamais un compte fait à la main.

**Ajouter à la page ce que le moteur n'affiche pas** (C-074 A) : une couche, `canevas/_couche.html`, que
`canevas page` joint seule (jamais à la page à partager). Elle ne crée aucune section : elle remplit les conteneurs
`#instance-apres-<section>` et suit `window.canevasAffiche` puis l'événement `canevas:affiche`. Un id repris de la
page, ou un script qui charge une ressource, est refusé.

## Avant un canevas neuf : le test du doublon

Avant de **proposer** un canevas qui n'existe pas (« un canevas au-dessus », « un canevas pour tout ça »), chaque
ligne candidate se cherche là où elle pourrait déjà vivre : ses autres canevas, son focus, ses branches. Tu montres
le tableau « ligne → où elle existe déjà » (ou « nulle part »). Quand la plupart vivent ailleurs, tu proposes de
**séparer ou de déplacer** (un canevas coupé en deux, une ligne qui change de canevas, sans en recopier aucune),
jamais d'en créer un de plus. Un canevas neuf ne se propose que pour des lignes qui ne vivent nulle part. Mesuré
sur une vraie instance (19/12/2026) : un canevas « au-dessus des branches » recommandé sans ce test ; le test a montré
chaque ligne déjà ailleurs, et la bonne réponse a été de séparer un canevas en deux.

## Un canevas, une proposition de valeur : le scan de division

Après une division, chaque canevas dit sa dimension (§ 2) : celui du produit ◆, celui de la stratégie qui le porte 🧠.


L'utilisateur fondateur (09/12) : « tu saches faire la différence entre deux canvas […] la scanner et dire si cette
canvas se suffit à elle-même ou s'il faut la diviser en plusieurs canvas » ; « [le produit], l'application, est une
ressource […] ou une channel. Et la stratégie, elle vise à atteindre les OKR » (le produit à construire et la
stratégie de l'entreprise qui le porte : deux canevas). Ce qu'on construit et ce qui le fait grandir sont **deux
canevas** : dans celui de la stratégie, le produit est une ressource (« Ce sur quoi je m'appuie ») ou un canal
(« Par où ») ; dans celui du produit, la stratégie n'apparaît pas. Un OKR s'attache au canevas de **ce qu'il
mesure** : des cibles de croissance de l'entreprise ne vont jamais sur le canevas d'un produit, ni dans son cahier
des charges.

`canevas scan <nom-court>` (n'écrit rien) rassemble ce qui se prouve — les OKR rattachés et ce qu'ils comptent, une
mesure que le cahier des charges dit « hors du produit » — et pose les cinq signaux en questions. **Trois moments** :
à la fin d'un canevas (§ 3, avant l'objectif) ; quand un canevas est proposé ou importé ; dès qu'un OKR ou un objectif
s'y attache. Un signal vrai : tu le dis en clair, avec l'avant → après (les lignes qui déménagent, le canevas qui naît
dans le même projet, les renvois entre les deux, l'ancre de l'OKR qui change par une trajectoire), et tu n'écris
qu'à son oui. Aucun : « ce canevas se suffit », en une phrase. Le but : sa vision d'ensemble — ses canevas forment
une carte, chacun nommant les autres.

## Un canevas qui a un OKR : un bloc à part, un lien qui s'ouvre
L'utilisateur fondateur, le 08/12/2026 (C-031) : « le but avec Neoclast, c'est à l'origine, c'est de lier les OKR à
la canvas […] si mon OKR change, il faut l'aligner avec la canvas. Mais en tout cas, les deux sont toujours liés » ;
« lorsque je clique sur OKR, on puisse avoir accès directement à un artefact avec les OKR et les différents sprints ».
Un OKR est un objectif de `/okr` de forme okr, **rattaché à une seule case** de son canevas (`ancre` : ce que
j'apporte · ce que je fais · ce sur quoi je m'appuie), comme dans NeoClast App. **Ses cibles ne vivent que là** :
jamais recopiées sur une case (ni « Ce que ça rapporte »), ni dans le cahier des charges, ni dans un skill. La page
du canevas le montre **à part** (« Ton OKR »), avec ses résultats clés et un lien qui s'ouvre sur sa page (ses
résultats clés, ses sprints, ses jalons) ; `canevas montrer` le dit aussi. Pour le lien privé : `objectif page <slug>
--lien`, publiée en lien privé, puis `objectif lien <slug> <adresse>` ; republie ensuite la page du canevas, qui y
renvoie. Un OKR qui change passe par `/okr` (une trajectoire, son oui) : le canevas le montre de lui-même, rien à
recopier. **Changer de case** (l'ancre) change le critère : une trajectoire, jamais en silence.
**Un OKR qui se joue en publiant** (posts, articles, lettres, quel que soit le réseau — C-034) appelle d'office la
boucle de retour des publications : tu la proposes au moment où l'OKR ou sa stratégie s'écrit (`/editorial retour`, son
rythme puis la voie de chaque canal), jamais une section « mesurer » qui compte les posts sans leurs chiffres.

## Ce que tu ne fais jamais
- Rattacher un objectif ou un OKR à un canevas sans le scan (`canevas scan`), ni des cibles de croissance de
  l'entreprise au canevas d'un produit (C-032).
- Écrire une cible d'OKR sur une case du canevas, ou un lien d'OKR en `detail` (il ne se clique pas) : le bloc à
  part s'en charge.
- Modifier un canevas sans son cahier des charges, ou l'inverse, quand les deux sont liés.
- Remplir une case avec ce qu'il n'a pas dit, ou écrire une proposition comme sienne sans son oui.
- Ouvrir une deuxième proposition de valeur avant que la première ait son savoir-faire.
- Faire un cours sur le canevas : il s'apprend en l'utilisant.
- Montrer un canevas pour décider (proposition de valeur, outil, prototype, rattrapage) sans le lien de sa page.
- Promettre une capacité jamais essayée (un envoi par messagerie, un branchement) : « pas encore essayé » se dit tel quel.
