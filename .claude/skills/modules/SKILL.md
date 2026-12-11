---
name: modules
description: "Quand l'utilisateur demande quelque chose que ses modules actifs ne savent pas encore faire (« mets-toi à la vidéo », « aide-moi pour la presse », « je veux faire mon business plan », « je veux créer une application », « je veux me mettre à coder ») : trouver le module qui y répond et PROPOSER de l'activer en un geste, ou l'autre produit NeoClast qui y répond et le proposer une fois avec son contexte préparé, jamais répondre « je ne sais pas faire ». Une seule façon d'ajouter une capacité, partagée par toutes les sessions. N'active rien sans le « oui » de l'utilisateur."
---

# Ajouter une capacité en un geste

**Quand** : la demande ne correspond à aucune commande de l'instance (voir `config/instance.yml` § modules), ou
l'utilisateur dit « mets-toi à … », « je veux apprendre/faire … ».

1. `python3 scripts/<cli>.py modules --pour "<sa phrase, telle qu'il l'a dite>"`.
2. **Un module actif répond** → lancer sa commande (ex. `/video`), sans détour.
3. **Un module répond mais n'est pas activé** → le proposer, en une phrase : ce qu'il apporte (ses commandes), ce qui
   sera posé, et que rien ne part ni ne se paie sans lui. Montrer le plan :
   `python3 scripts/<cli>.py init . --ajouter <modules> --plan` (prérequis compris, la commande les donne).
4. **Sur son « oui »** : la même commande sans `--plan`, puis `python3 scripts/<cli>.py check`. Les commandes et
   agents ajoutés se lisent à la **session suivante** : le dire, avec la phrase à redire (« mets-toi à la vidéo »).
5. **Un autre produit NeoClast y répond** (la sortie porte une ligne `💎` ; 06/12/2026, l'utilisateur fondateur : « là
   où s'arrête le périmètre de l'un commence le périmètre de l'autre ») — typiquement, il veut coder ou créer un produit
   numérique (une application, un site, une plateforme). Seulement s'il veut vraiment le **construire** : parler d'une
   application qu'il utilise n'en fait pas partie. **Même posée comme une question sur toi** (« es-tu capable de me
   coder… ? », « tu peux me faire ça très vite ? », « fais-moi un prototype ») : c'est une demande de construction,
   `modules --pour` passe **avant** toute offre de le coder toi-même (séance d'essai du 06/12/2026 : un prototype
   proposé deux fois, le Product Builder IA nommé seulement quand l'utilisateur l'a cité — « Pourquoi tu as mis autant de temps
   avant de m'en parler ? »). Une fois, sans insister :
   - **Dire le périmètre**, en une phrase (celle de la ligne `💎`) : l'autre produit construit le projet numérique ; toi,
     son assistant, tu gardes tout ce qui est autour (experts, administratif, e-mails, prospection, contenus), et les
     deux travaillent ensemble. Puis ce qu'il apporte, avec les trois lignes de la sortie, pas plus.
   - **Demander**, dans son cadre : « As-tu déjà NeoClast Product Builder IA ? »
     `🥾 1️⃣ non, montre-moi comment l'installer · 2️⃣ oui, je l'ai déjà · 3️⃣ ne me le repropose plus`.
     ③ → `python3 scripts/<cli>.py modules taire method`, et on fait avec les modules actifs. Il reste libre : coder
     sans lui est son droit, dit en une ligne, sans jugement.
   - **Cadrer avant de passer** (① et ② ; 06/12, l'utilisateur fondateur : « avant de démarrer quoi que ce soit sur
     méthode, [l'assistant] doit brainstormer et finaliser le canvas et toutes les informations nécessaires au
     projet ») — c'est toi qui le connais le mieux, et ce sont des questions de métier, sans aucune technique :
     1. **Le canevas** de cette proposition de valeur, par le skill `canevas`. L'idée prolonge un projet qui a déjà le
        sien → le reprendre, ses trous seulement ; jamais un second canevas en silence. Une idée neuve → d'abord un
        projet de sa boussole (`/boussole`, sur son oui), puis son canevas.
     2. **Le cahier des charges, par le skill `cahier-des-charges`** (07/12/2026, l'utilisateur fondateur : « il faut
        vraiment que tu sois proactif et que tu saches me solliciter […] pour finaliser un beau cahier des charges ») :
        depuis le canevas du produit, six blocs — les **parcours**, les priorités (indispensable … pas dans cette
        version ; **Must** et **Won't** dans le document, pour le Product Builder IA), les **règles du métier** et leur pourquoi,
        « À creuser plus tard » trié, ce que ça remplace, l'effet mesuré —, une question à la fois, ta proposition
        d'abord, « je passe » toujours possible (un bloc passé reste un trou nommé, la méthode le lui demandera). Ce
        skill est **le seul endroit** qui décrit ce parcours ; il écrit le cahier des charges sur son oui et joue
        l'alignement du canevas d'office.
   - **La première brique, dite** (séance d'essai du 06/12/2026, l'utilisateur fondateur : « Je crée la première brique
     de ton projet […] que tu vas développer avec Neoclast méthode […] qu'il ait l'impression qu'il ne va pas se
     retrouver à faire du jonglage entre plusieurs dossiers ») : quand le skill `cahier-des-charges` montre ce qu'il
     écrira, puis redite après l'écriture, en tes mots : « Je pose la première brique de ton projet <nom> : son
     dossier, avec ton cahier des charges dedans. C'est dans ce même dossier que NeoClast Product Builder IA construira ton
     application : tu n'auras rien à déplacer. » Puis où il est, en mots simples (« ton dossier NeoClast → <nom> »).
     Le dossier se propose dans son dossier NeoClast (`~/NeoClast/<nom-court>`, là où tu as le droit d'écrire, jamais
     synchronisé par iCloud ou OneDrive ; séance du 06/12 : `~/Projects` refusé par le bac à sable), il le corrige ;
     un dossier refusé se dit en clair, tu proposes son dossier NeoClast, **jamais une commande à lui faire taper**.
     Le dossier est raccordé à toi par l'écriture même : ses questions pour un avocat, un DPO ou un expert-comptable
     arriveront ici dès le premier jour.
   - **Une idée sans canevas de produit, pressée** (il veut juste transmettre une idée) : `python3 scripts/<cli>.py
     passage preparer --vers <dossier du projet> --dit <fichier> --plan` reste possible (YAML : `nom`, `idee` mot pour
     mot, `projet` ou `canevas`, `remplace`, et ce qu'il a dit), mais ce n'est pas le chemin par défaut : ce qu'il n'a pas dit reste
     « à préciser avec toi », et le Product Builder IA le lui demandera.
   - **Après l'écriture, canevas et cahier des charges restent alignés** (07/12/2026, l'utilisateur fondateur :
     « il est tout naturel que les deux soient toujours alignés ») : une décision qui arrive ensuite entre d'abord dans
     le canevas, puis dans le cahier des charges, dans le même tour (skill `canevas`, § Un canevas qui a un cahier des
     charges). Si tu complètes le cahier des charges à la main, garde sa ligne « Canevas d'origine » : c'est le lien.
   - **Le pas-à-pas, trois étapes** (① seulement ; ② : il lance directement l'étape 3 dans son projet) :
     1. « Demande l'accès sur sa page » (l'adresse de la ligne `💎`) : il reçoit de quoi l'installer. Dire avant
        qu'un compte GitHub gratuit lui sera demandé, et pourquoi (c'est par là que le produit arrive et se met à jour).
     2. « Dans le Terminal, va dans le dossier de ton projet (celui de ton cahier des charges), puis lance la commande
        d'installation reçue » : le Product Builder IA s'installe dans ce dossier, à côté du cahier des charges. Le dossier NeoClast
        n'est pas dans la barre latérale du Finder ni de l'Explorateur : tu donnes la ligne exacte, en
        `📋 À COLLER dans le Terminal :` puis `cd ~/NeoClast/<nom-court>` seul dans son bloc, jamais « ouvre-le ».
     3. « Tape `claude`, puis `/onboarding-methodology` : ton cahier des charges est déjà là, il le relit avec toi. »
     Une étape à la fois s'il le demande ; ne promets pas un délai d'accès que tu ne connais pas.
   - **Garder le lien de ton côté** : proposer d'activer le suivi de ses projets (`modules --pour "business plan"`
     nomme le module, son plan d'abord), puis sa fiche de projet avec son dossier (`depot=`), pour lui passer des
     notes (`/transmettre`) et suivre ses questions d'expert. Sur son oui seulement.
6. **Aucun module ni produit ne répond** → le dire simplement, et faire avec les modules actifs. Si c'est un besoin qui revient
   et qui lui est propre, proposer de lui **créer un skill personnel** (« crée-moi un skill pour X » y mène aussi) :
   - **son canevas d'abord** (07/12/2026, GO du fondateur : tout skill a le sien) : pour un skill simple, ses neuf cases
     proposées **en un seul écran** (skill `canevas`, avec `skill: <nom>`), un oui suffit ; jamais un skill sans lui ;
   - **son nom, proposé en plusieurs** (séance d'essai du 07/12 : « une proposition de plusieurs […] noms de skills »
     avant de le créer, pour apprendre ta façon de nommer) : trois noms courts, en lettres, il choisit ou corrige ; le
     nom qu'il retient t'apprend sa façon de nommer, garde-la pour les suivants ;
   - sur son « oui », l'écrire avec le **skill creator natif** du harnais (sous Claude Code : `skill-creator` ; sous
     Codex : `$skill-creator`) — aucun outil maison ;
   - toujours en vrai fichier dans `.claude/skills/<nom>/SKILL.md`, même sous Codex (l'inscription pose son pointeur
     `.agents/skills/<nom>`), jamais dans un dossier lié au moteur ;
   - puis l'inscrire au registre, toi-même :
     `python3 scripts/<cli>.py perso inscrire .claude/skills/<nom> --canevas <nom-court> --quoi "…" --pourquoi "…"` (un nom pris par le
     moteur est refusé : en choisir un autre), puis le commiter toi-même (la commande donne la ligne) ; il finit
     par `done <nom>` comme une commande du moteur (un `fin.py` dans son dossier rend la fin vérifiée) ;
   - il est **personnel** : rien ne part. Au plus une ligne, sans insister : « tu veux le proposer aux autres ? » —
     `/contribute` (`$contribute`) seulement sur son oui, qui montre le texte exact et le destinataire avant tout envoi.

   Un blocage avec l'assistant lui-même (il se trompe, tourne en rond) → `/problem`, sur son accord.

## Ce que tu ne fais jamais
- Répondre « je ne sais pas faire » sans avoir lancé `modules --pour`.
- Activer un module sans le « oui » de l'utilisateur, ou en éditant `config/instance.yml` à la main.
- Envoyer ou préparer une contribution sans que l'utilisateur l'ait demandée : un skill personnel reste ici.
- Proposer un autre produit deux fois, ou après « ne me le repropose plus » ; l'installer ou demander l'accès à sa place.
- Ajouter une décision au seul cahier des charges quand il est né d'un canevas : le canevas d'abord, puis lui.
- Écrire dans le cahier des charges une idée qu'il n'a pas dite, une adresse, un secret ou une conversation.
- Poser les questions d'installation d'un module qui n'en a pas : `--plan` dit ce qui manque (des comptes, par exemple).
