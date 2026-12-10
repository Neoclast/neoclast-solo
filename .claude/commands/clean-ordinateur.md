---
description: "Faire le ménage de l'ordinateur : montrer d'abord la carte du disque (où est le poids, zone par zone), laisser l'utilisateur choisir ses chantiers, puis ranger le bureau et les dossiers ligne par ligne, mesurer les caches des dépôts de code, ou compter la photothèque et ranger ses captures dans un album de tri — rien ne bouge sans son oui, rien n'est supprimé par l'assistant, tout déplacement s'annule. À lancer quand il dit « fais le ménage de mon ordinateur », « fais le ménage de mon bureau », « range mon ordinateur », « mon bureau est en bazar », « trie mes téléchargements », « j'ai besoin de place », même s'il ne connaît pas le nom de la commande ; ou seulement la photographie de ses dossiers, sans rien ranger (`scan` : « scanne mon ordinateur », « qu'est-ce qui traîne sur mon ordi », « est-ce que mes dossiers sont bien rangés »). L'assistant ne supprime jamais et ne convertit jamais un fichier."
argument-hint: "[scan [fichiers] | annuler]"
---

# Commande : /clean-ordinateur

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Les dossiers rangés, les fichiers
> protégés, la carte et le dossier de mise de côté sont dans `config/rangement.yml`. « Fais le ménage de mon bureau » la lance aussi (10/12/2026 : l'ancien alias du
> bureau et la photographie seule, `scan`, sont devenus des parties de cette commande).

**Pourquoi (règle de base du 25/11/2026, élargie le 26/11).** Un ordinateur encombré coûte de l'attention chaque
jour, et un ménage fait à la va-vite fait perdre un fichier qui comptait. Le bureau n'est qu'une partie de
l'ordinateur : on mesure d'abord, l'utilisateur choisit ensuite. Rien ne bouge sans un oui donné ligne par ligne,
l'assistant ne supprime rien, et chaque déplacement se défait.

## Si c'est la première fois

`journal/rangement/gestes.jsonl` n'existe pas encore : l'utilisateur découvre la commande. Avant de commencer, lui
dire en cinq lignes comment ça va se passer :
1. je mesure ton ordinateur sans rien toucher et je te montre la carte : où est le poids, zone par zone ;
2. tu choisis les chantiers : le bureau et les dossiers, les dépôts de code, la photothèque, ou plusieurs ;
3. pour les dossiers, je te montre ce qui ne semble pas à sa place et où ce serait mieux ; tu acceptes ou tu refuses
   ligne par ligne, et ce que tu refuses, je ne te le repropose plus ;
4. je déplace seulement ce que tu as accepté — jamais de suppression : ce qui pourrait partir va dans un dossier
   « À vérifier avant suppression », que tu vides toi-même ;
5. tes fichiers protégés ne bougent jamais, et un mot (« annule ») remet tout comme avant.
Puis lui demander s'il y a des fichiers ou des dossiers à ne jamais toucher, et les écrire dans
`config/rangement.yml` § `proteges` avant le premier scan.

## À chaque passage : le plan d'abord

Même quand ce n'est pas la première fois (essai grandeur nature du 27/11 : le plan ne jouait qu'au premier passage),
commencer par trois lignes : ce que tu vas mesurer, ce que l'utilisateur aura à décider, et ce qui ne bougera jamais
sans son oui. Finir par le récapitulatif du résultat : ce qui a été fait, la place gagnée (et où elle l'est vraiment),
ce qui reste.

## Le déroulé

1. **La carte d'abord** : `python3 scripts/solo.py scan --carte`. Montrer le tableau tel quel (zone · poids · ce que
   c'est · chantier), la place libre, et dire ce qui n'a pas pu être mesuré : une zone « non mesurable ici » n'est
   pas vide, le système en refuse la lecture ; indiquer où l'utilisateur lit sa taille. Ne jamais demander « quel
   dossier ? » avant d'avoir montré la carte.
2. **Le choix des chantiers** : proposer ceux que la carte justifie, les plus lourds d'abord, avec ta recommandation.
   - *bureau et dossiers* → étapes 3 à 8 ;
   - *dépôts de code* → la section « Le chantier dépôts de code » ;
   - *photothèque* → la section « Le chantier photothèque » ;
   - une zone « à expliquer » : demander pourquoi elle est là, comme pour un dossier du scan, et garder sa réponse avec
     `python3 scripts/solo.py scan --raison <zone> "<ses mots>"` (pour la zone « fichiers à la racine » :
     `scan --raison "fichiers à la racine" "<ses mots>"`) ; la carte suivante la dit « expliqué », la question ne revient plus ;
   - une zone qui n'a pas encore de chantier (musique, données des applications) : le dire, ne rien y faire.
   L'utilisateur peut en choisir plusieurs, ou aucun.
3. **Scanner** : dérouler « Le scan » ci-dessous (étapes 1 à 7), sans sa fermeture. Le bilan et les
   verdicts servent de base ; on ne range pas ce qu'on n'a pas compris.
4. **Préparer les lignes de l'assistant**, s'il y en a, dans un fichier :
   ```json
   {"lignes": [
     {"de": "/chemin/fichier", "vers": "/chemin/dossier-existant", "pourquoi": "…"},
     {"de": "/chemin/copie.pdf", "cote": true, "pourquoi": "doublon exact", "doublon_de": "/chemin/original.pdf"},
     {"de": "/chemin/installeur.dmg", "cote": true, "pourquoi": "installeur d'une application déjà installée"}]}
   ```
   - `vers` : un dossier **qui existe déjà**. Un nouveau dossier se décide avec l'utilisateur, qui le crée ou le
     demande ; on ne l'invente pas dans son dos.
   - `cote` : ce qui pourrait être supprimé (doublon exact, installeur, fichier temporaire). Pour un doublon,
     `doublon_de` nomme l'exemplaire **gardé** : celui du dossier le mieux aligné. Le script vérifie qu'ils sont
     identiques, au plan puis au moment de déplacer.
   - Un fichier dont tu ne sais pas pourquoi il est là ne va dans aucune ligne : tu demandes.
5. `python3 scripts/solo.py ranger --plan [--depuis <fichier>]` : le lot, numéroté. Les lignes écartées le sont avec
   leur raison (fichier protégé, destination absente, déjà en place…) : les dire, ne pas les contourner.
6. **Montrer le lot** tel que le script le rend, avec le total mis de côté. Demander ce qu'il accepte : tout, des
   numéros, rien. Pour chaque ligne refusée, sa raison en quelques mots.
7. Enregistrer sa réponse, et seulement sa réponse :
   - `python3 scripts/solo.py ranger --valider <n,n,…|tout>` ;
   - `python3 scripts/solo.py ranger --laisser <n,n,…> --pourquoi "<ses mots>"` — la ligne ne reviendra plus.
8. `python3 scripts/solo.py ranger --executer` : déplace les lignes validées. Dire ce qui a bougé, ce qui n'a pas pu
   (et pourquoi), et où est la mise de côté.
9. **Avant de finir, redire ce qui reste** : les chantiers de la carte que l'utilisateur n'a pas ouverts, avec leur
   poids. Il ne doit jamais croire que l'ordinateur est rangé quand un seul chantier l'a été.
10. `python3 scripts/solo.py done clean-ordinateur` : code 0 obligatoire avant de rendre l'écran. Il refuse si la
    carte n'a pas été montrée aujourd'hui, tant qu'une ligne proposée n'a pas d'issue, ou qu'une ligne validée n'est
    pas exécutée.

## Le chantier dépôts de code

Un outil de développement garde, dans le dossier du projet, le résultat de son travail pour aller plus vite la fois
suivante : c'est un cache. Il se refait seul à partir du code ; il ne contient ni le code, ni le travail en cours.
Personne ne décide sous la peur (26/11/2026 : « afin qu'ils prennent leur décision sans peur et en comprenant
parfaitement que supprimer les vieux fichiers n'a plus le moindre impact sur le travail du repo, que ce soit sur l'app
ou en local ») : on fait comprendre, puis on propose par petites étapes.

1. `python3 scripts/solo.py scan --depots`. Si l'écran dit qu'il ne voit pas les applications en marche (le bac à sable
   de l'assistant les cache), le dire **dès la première phrase** et donner **la ligne de l'écran**, telle quelle : elle
   commence par le dossier de l'assistant, donc elle marche depuis n'importe quel Terminal (le Finder → Applications →
   Utilitaires → Terminal, celui de son éditeur, ou celui d'un autre projet) ; le dire. Quand il dit « c'est lancé » :
   `python3 scripts/solo.py scan --depots --relire` — tu lis toi-même le résultat, il n'a **rien à recopier ici**. Une
   trace de plus de 2 heures est refusée : la ligne est à relancer. Ne rien proposer d'ici là.
   **Toute ligne à coller s'accompagne de sa phrase `↳`**, imprimée juste en dessous par l'écran (ce qu'elle fait, ce
   qu'elle ne touche pas, comment la défaire) : tu la reprends **telle quelle, sous la ligne**, jamais plus haut, jamais
   réécrite (30/11 : « faut que tu me dise sous la commande ce qu'elle est censé faire »). La ligne seule dans son bloc,
   rien entre la ligne et sa phrase, et un message court : une ligne perdue au milieu d'un long message ne se voit pas.
2. **La garantie d'abord**, en une phrase, telle que l'écran la donne : au pire, le premier lancement suivant est plus
   lent ; le code, le travail non commité et l'application en ligne ne sont jamais touchés ; et rien n'est effacé :
   chaque dossier va à la Corbeille, d'où il se remet tant qu'elle n'est pas vidée. Puis **ce que coûte
   « plus lent », en chiffres** : le tableau mesuré de l'écran (combien de secondes de plus, une seule fois, et quand
   la vitesse revient), la ligne de chaque outil présent, et l'invitation à relancer l'application après l'essai pour
   voir soi-même. Ne jamais inventer un chiffre que l'écran ne donne pas. Puis : ce n'est ni une
   erreur ni un risque, les outils ne font jamais ce ménage eux-mêmes, cela prend de la place sans ralentir
   l'ordinateur, c'est à refaire de temps en temps. Sans manque de place, ce n'est pas urgent : le dire.
3. **Faire comprendre, dépôt par dépôt**, avec le tableau de l'écran : chaque cache, son rôle en une phrase, son poids,
   son nombre de fichiers, depuis quand il s'accumule, son dernier usage ; pour un gros cache, sa répartition par mois
   et ses plus gros sous-dossiers. Dire « ton code est dans `src` et dans git, aucune de ces lignes n'y touche ».
   Les dates sont un **indice, jamais une preuve** : un outil peut resservir une vieille archive. Répondre à toutes ses
   questions avant de proposer quoi que ce soit.
4. **Proposer par étapes**, telles que l'écran les numérote : une ligne par cache, la première sur le plus petit comme
   essai, puis la suivante. Il peut s'arrêter à n'importe quelle étape. La commande complète reste disponible s'il la
   demande : c'est exactement la suite des lignes, sans le cache ⚠️ du jour.
5. **Un cache marqué ⚠️ (a servi aujourd'hui)** : le scan ne voit que les serveurs lancés, pas une session ou un
   éditeur ouverts. Il est en dernier, à part : demander si ce projet est ouvert ; si oui, son étape attend qu'il soit
   fermé.
6. **Chaque étape** : juste avant de donner sa ligne, `python3 scripts/solo.py scan --depots --avant <n>` (la photo git
   d'avant). L'utilisateur lance la ligne lui-même, dans son Terminal — tu ne la lances pas, même s'il te le demande :
   c'est la sécurité choisie le 26/11. Quand il dit « fait » : `python3 scripts/solo.py scan --depots --controle <n>`,
   toi-même — le dossier est parti, git ne voit rien de NÉ pendant l'étape (un fichier déjà modifié avant n'est pas une
   alerte ; un dossier refait aussitôt par un outil, né après la photo, non plus : le contrôle le dit). Un ⛔ : le dire
   tel quel, et s'arrêter là. Les numéros d'étape restent ceux du premier écran du jour, même après un scan relancé.
   L'utilisateur ne voit rien arriver dans la Corbeille ? Les dossiers dont le nom commence par un point y sont cachés
   par le Finder : Cmd + Maj + . les montre. Les dossiers « à part » et « laissés » ne sont dans aucune
   étape : dire pourquoi, ne pas les ajouter.
7. **La preuve que l'application se construit encore**, proposée après les étapes d'un dépôt (il peut dire non) :
   `python3 scripts/solo.py scan --depots --preuve <dépôt>` montre le script tel quel et la ligne à coller dans son
   Terminal ; un script qui touche une base ou déploie n'est **jamais** proposé (l'écran le dit). Quand il dit « c'est
   lancé » : `python3 scripts/solo.py scan --depots --preuve-lire <dépôt> --depuis <l'heure où tu as donné la ligne>`.
   Sans script de build : « non mesuré », jamais « ça marche ».
8. Puis `scan --carte` : la place réellement gagnée. Elle n'est libérée **qu'une fois la Corbeille vidée** — le dire,
   et que c'est à lui de la vider quand il veut, après avoir relancé ses applications.

Jamais : présenter la date comme une preuve, dire « aucun risque » sans dire le seul coût réel (un lancement plus
lent), changer une ligne de l'écran ou en ajouter une.

## Le chantier photothèque

Photos garde ses fichiers dans une bibliothèque que le système interdit de lire directement ; on passe par la porte
d'Apple (essai de faisabilité du 27/11/2026, sur 21 858 éléments). Rien n'est supprimé, fusionné ni modifié par
l'assistant : il compte, puis, si l'utilisateur le veut, il range ses captures dans un album où il les trie lui-même.

1. **Prévenir avant**, en quelques phrases : une petite application, « Photothèque de solo », va demander l'accès à
   Photos une seule fois (fenêtre du système : « Autoriser l'accès complet »). Pour compter, elle ne fait que lire.
   Dire aussi, avant qu'il le demande (essai du 28/11 : l'utilisateur a demandé si ses photos d'iCloud allaient
   arriver sur son ordinateur, et si ce travail sur Photos était dangereux) :
   - **iCloud** : seules les fiches des photos sont lues (date, taille, type) ; aucun original n'est téléchargé, rien
     n'arrive sur le disque ;
   - **l'accès demandé est en lecture et écriture** : l'écriture ne sert qu'à l'album de l'étape 4, sur son oui ;
     aucune photo n'est déplacée, modifiée ni supprimée ;
   - **l'album apparaît sur ses autres appareils** synchronisés par iCloud (iPhone, iPad), comme tout album ; le
     supprimer ne supprime aucune photo.
2. `python3 scripts/solo.py scan --photos` : l'écran des comptes, tel quel (éléments, captures, doublons probables et
   leur place, vidéos longues, par année). Si l'écran donne une ligne de Terminal (l'assistant ne peut pas ouvrir
   l'application d'ici), la donner telle quelle ; quand il dit « c'est lancé » : `scan --photos --relire`, rien à
   recopier. Si les outils d'Apple manquent, l'écran dit comment les installer : le dire, ne pas contourner.
3. **Les doublons** : dire qu'ils sont probables, pas prouvés, et l'envoyer vers l'album « Doublons » de Photos
   (barre latérale → Utilitaires), qui compare le contenu et fusionne d'un clic. C'est son geste.
4. **Les captures** : proposer de les ranger dans l'album « À trier — captures » ; un album n'est qu'un regroupement,
   aucune photo ne bouge. Sur son oui : `python3 scripts/solo.py scan --photos --album`. Comme pour les comptes, si
   l'écran donne une ligne de Terminal, la lui donner telle quelle puis `scan --photos --relire` — le prévenir dès
   l'étape 2 que l'album demandera peut-être la même chose, pour qu'il ne soit pas surpris.
   L'écran dit combien sont rangées et contrôle que le total de la photothèque n'a pas bougé ; un ⛔ : le dire tel
   quel, et s'arrêter là. Relancer plus tard n'ajoute que les nouvelles captures (l'écran dit alors l'album
   « retrouvé », créé lors d'un passage précédent). Si l'écran dit que le total a changé entre les comptes et l'album,
   c'est un geste fait dans Photos entre-temps (doublons fusionnés…), pas le rangement : le dire tel quel.
5. **À lui ensuite** : ouvrir l'album dans Photos et supprimer ce qui ne sert plus (Photos les garde 30 jours dans
   « Suppressions récentes ») ; supprimer l'album ne supprime aucune photo. La place n'est libérée qu'une fois
   « Suppressions récentes » vidé.

Jamais : supprimer, fusionner, masquer ou modifier une photo ; lire la bibliothèque autrement que par `scan --photos` ;
lancer `--album` sans son oui ou sans les comptes du jour.

**`/clean-ordinateur annuler`** (ou « annule », « remets tout ») : `python3 scripts/solo.py ranger --annuler` remet à
sa place tout ce que le dernier lot a déplacé, et dit ce qui n'a pas pu revenir.

## Ce qui ne se fait jamais

- Demander le périmètre avant d'avoir montré la carte, ou annoncer l'ordinateur rangé quand un chantier reste.
- Déplacer un fichier autrement que par `ranger --executer` : ni `mv`, ni `rm`, ni le Finder piloté.
- Supprimer, fusionner ou modifier une photo ; ranger les captures sans son oui.
- Supprimer quoi que ce soit, lancer une ligne de caches (même à la Corbeille), vider la mise de côté, vider la
  Corbeille : ce sont les gestes de l'utilisateur.
- Ajouter à la commande des caches un dossier que le script a laissé ou mis à part.
- Convertir un fichier, ou proposer de le faire, même pour gagner de la place.
- Valider à sa place : `--valider` n'enregistre que ce qu'il vient de dire, dans cette conversation.
- Éditer `journal/rangement/` ou `journal/scan/` à la main pour faire passer `done`.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), avec
seulement les options qui ont un sens pour **ce** passage (essai grandeur nature du 27/11) : 1️⃣ ouvrir un chantier de
la carte qui reste ; si le bureau et les dossiers ont été rangés : 2️⃣ voir la mise de côté avant de la vider toi-même
· 3️⃣ annuler ce rangement ; si des caches sont partis à la Corbeille : vider la Corbeille toi-même, après avoir
relancé tes applications ; si les captures ont été rangées : ouvrir l'album « À trier — captures » dans Photos pour les trier toi-même. Jamais « annuler » ni « la mise de côté » quand rien n'a été déplacé.

## Le scan : `/clean-ordinateur scan` (la photographie, sans rien ranger)

Seul (« scanne mon ordinateur ») ou à l'étape 3 du ménage. Sa fin vérifiée reste `done scan` quand il est joué seul ; dans le ménage, c'est `done clean-ordinateur` qui ferme. Les dossiers sondés, les fichiers protégés et les seuils sont dans
`config/rangement.yml`.

**Pourquoi (règle de base du 25/11/2026).** Un ordinateur en désordre coûte de l'attention chaque jour. L'assistant
y veille : il sait ce qu'il y a, il voit ce qui change, et il comprend pourquoi un fichier est là avant de proposer
quoi que ce soit. Ce qu'il ne comprend pas, il le demande ; ce qu'il apprend, il le garde en une ligne.

**Le partage.** Le script compte et garde ; toi, tu lis et tu comprends. Le % d'alignement n'est jamais écrit à la
main : tu rends tes jugements au script, qui calcule.

### Le déroulé

1. `python3 scripts/solo.py scan` : sonde les dossiers, écrit le bilan daté (`journal/scan/<jour>.json`) et la vue
   `_vues/scan.md`, et dit ce qui a changé depuis le scan précédent.
2. Si la sortie dit `PREMIERE_FOIS: oui`, expliquer d'abord en cinq lignes : ce que le scan regarde (les dossiers de
   `config/rangement.yml`), ce qu'il n'ouvre pas (les projets, les applications), qu'il ne déplace et ne supprime
   rien, que les fichiers protégés ne seront touchés par aucun geste, et que le bilan se compare au précédent.
   Demander alors, une fois : « y a-t-il des fichiers ou des dossiers que je ne dois jamais toucher ? » et les écrire
   dans `config/rangement.yml` § `proteges`.
3. `python3 scripts/solo.py scan --a-juger` : les dossiers sans verdict, avec leur échantillon, et les destinations
   possibles (les autres dossiers, avec leur raison d'être quand elle est connue).
4. **Juger, dossier par dossier**, les plus encombrés d'abord (la racine du bureau, les téléchargements), par lots
   de dix dossiers. Pour chaque fichier de l'échantillon, ouvrir ce qu'il faut pour savoir de quoi il parle : le
   début d'un texte, la première page d'un PDF, l'image elle-même ; un type qui ne s'ouvre pas se juge à son nom et à
   son type. Puis dire : de quoi parle ce dossier (`sujet`), combien de fichiers lus y ont leur place (`alignes` sur
   `juges`), et pour ceux qui ne l'ont pas, s'ils seraient mieux dans un dossier **qui existe déjà** (`ailleurs`).
   Un dossier de moins de fichiers que l'échantillon se lit en entier.
5. Écrire les jugements dans un fichier, puis `python3 scripts/solo.py scan --verdicts <fichier>` :
   ```json
   {"dossiers": {"/chemin/du/dossier": {"juges": 12, "alignes": 9, "sujet": "factures de l'année",
     "ailleurs": [{"fichier": "recette.txt", "vers": "/chemin/Cuisine", "pourquoi": "une recette, pas une facture"}]}}}
   ```
   Un refus se corrige dans le fichier, jamais dans le bilan.
6. **Montrer** le tableau de `_vues/scan.md` (dossier · fichiers · poids · alignement), ce qui a bougé depuis le
   scan précédent, les fichiers mieux placés ailleurs, les doublons exacts avec la place à récupérer. Dire « estimé »
   quand le dossier n'a pas été lu en entier.
7. **Demander pourquoi**, pour les dossiers de la liste « Pourquoi sont-ils là ? » : une liste, les plus gros
   d'abord, et un dossier parent avant ses enfants (sa raison vaut pour eux). Trois issues, aucune autre :
   - il répond → `python3 scripts/solo.py scan --raison "<dossier>" "<ses mots>"` ; la question ne revient plus ;
   - il veut y revenir → `python3 scripts/solo.py scan --reporter "<dossier>" <AAAA-MM-JJ> --pourquoi "…"` ; la
     question revient à cette date ;
   - il dit que ce dossier n'a pas d'importance → c'est une raison (« sans importance, à ne plus demander »), gardée
     comme telle.
   Une réponse qui apprend quelque chose de durable sur lui (un métier, une passion, un projet) : proposer de
   l'ajouter à ses faits (`<dossier>/faits.md`), sur son accord seulement.
   **Si la passe devient longue** (premier scan, beaucoup de dossiers) : le dire avant qu'il se lasse, avec le compte
   de ce qui reste, et proposer d'arrêter là. Sur son accord,
   `python3 scripts/solo.py scan --reporter-reste <AAAA-MM-JJ> --pourquoi "…"` : tout ce qui reste revient à cette
   date. Rien n'est abandonné, rien n'est laissé en plan.
8. `python3 scripts/solo.py done scan` : code 0 obligatoire avant de rendre l'écran. Il refuse tant qu'un dossier est
   sans verdict ou qu'une question n'a ni réponse ni date.

### Ce qui ne se fait jamais

- Supprimer, déplacer ou renommer un fichier depuis cette commande : le rangement passe par le ménage (`/clean-ordinateur`).
- Proposer de convertir un fichier dans un autre format, quel qu'il soit, même pour gagner de la place.
- Proposer quoi que ce soit sur un fichier protégé : le script le refuse.
- Écrire un % sans avoir lu, éditer `_vues/scan.md`, le bilan ou `suivi/rangement/dossiers.yml` à la main.
- Inventer une raison d'être à la place de l'utilisateur : `--raison` porte ses mots.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses
options : 1️⃣ ranger ce qui est mieux placé ailleurs (`/clean-ordinateur`, le ménage) · 2️⃣ voir un dossier en détail.
