---
name: cahier-des-charges
description: "Mener l'utilisateur, depuis le canevas de son produit numérique, jusqu'à un beau cahier des charges prêt pour NeoClast Product Builder IA : six blocs (les parcours, les priorités, les règles du métier et leur pourquoi, « À creuser plus tard » trié, ce que ça remplace, l'effet mesuré), une question à la fois, ta proposition d'abord, « je passe » toujours possible ; un contrôle de fin qui nomme ce qui manque ; le cahier des charges écrit une seule fois, sur son oui ; puis l'alignement du canevas joué d'office. Dès qu'il veut construire un site, une application ou une plateforme et qu'il a dit oui au Product Builder IA (skill `modules`, § Cadrer avant de passer), ou qu'il dit « fais-moi le cahier des charges ». N'écrit rien sans son oui."
---

# Le cahier des charges, depuis le canevas

> L'utilisateur fondateur, 07/12/2026 : « il faut vraiment que tu sois proactif et que tu saches me solliciter […] que
> tu apprennes à m'utiliser pour finaliser un beau cahier des charges » ; « toujours que tu me proposes, que ça m'ouvre
> l'esprit et que derrière, je me dise "Ah oui, c'est ça que tu attends de moi." » ; « très très bien conçu, très
> facile et très intuitif pour chaque utilisateur ». Le 08/12, impératif : « lorsqu'on a terminé un cahier des
> charges, la première chose que doit faire la méthode, c'est s'assurer que […] la canvas […] soit parfaitement
> alignée au cahier des charges […] Je ne dois pas avoir à te dire maintenant tu alignes les deux ».
> Joué d'abord sur un vrai projet (08/12, 4 h, 22 questions) : ce skill en garde ce qui a marché et corrige ce qui a gêné.

Le moteur garde tout, tu mènes : `python3 scripts/<cli>.py cahier …` (aide : `cahier --help`). Il ne pose aucune
question ; c'est toi qui demandes, une à la fois, dans le cadre du skill `canevas` (ce qui est noté en une ligne
au-dessus, la question seule entre deux traits, « Pourquoi je te le demande » en une phrase, **ce que tu attends de
lui** dit en clair, ta proposition d'abord, des lettres pour une liste, `🥾 1️⃣ … · 2️⃣ avec tes mots · 3️⃣ je passe`).
Jamais de jargon de méthode à l'écran : « indispensable », pas « Must » (le cahier des charges écrit, lui, porte les
deux, pour le Product Builder IA).

## 0. Le canevas d'abord, toujours, et le bon
- **Pas de canevas → le skill `canevas` d'abord.** Jamais de cahier des charges sans lui.
- **Le canevas du produit, pas celui de l'offre.** Si son canevas décrit ce qu'il vend (ses ateliers, son
  accompagnement) et non le produit numérique à construire, demande d'abord : « lequel, ton produit numérique ? »,
  puis son propre canevas (skill `canevas`), rattaché au même projet.
- **Un canevas de skill n'est pas un nouveau projet** : si tu dois en montrer un, dis-le avant (« ce canevas est
  celui de l'outil, pas un second projet »), sinon il croit qu'on repart de zéro.
- **Relever l'existant avant de proposer** : son site, ses pages, ses documents, un cahier des charges déjà écrit.
  Ne propose jamais de créer ce qui existe déjà (08/12 : une page d'installation proposée existait).
- `cahier ouvrir <canevas> [--vers ~/NeoClast/<nom-court>]` ouvre le journal. Un `CDC.md` déjà là : ses rubriques
  deviennent **tes propositions à corriger**, jamais des questions reposées à zéro ; ses faits techniques sont gardés
  tels quels (rubrique K), jamais demandés.

## 1. L'annonce, une fois
Six blocs, une question par bloc, ta proposition d'abord ; « environ une heure, davantage si tu enrichis en route,
et c'est voulu » ; rien n'est écrit dans son cahier des charges avant la fin, sur son oui ; la page montre l'avancée
(`cahier page <canevas> --lien`, publiée en lien privé, son adresse gardée par `cahier lien <canevas> <adresse>`,
puis republiée au même lien après chaque réponse, même après un `/clear` : « recharge-la »).

## 2. Chaque réponse
- **Elle commence par le repère** que rend le moteur (`cahier etat`, ou la sortie de `noter`) :
  « 📍 bloc N sur 6 : … · reste : … ». Toujours, même après une digression.
- **Une décision qui touche le canevas : le canevas d'abord** (`canevas poser`, sa page republiée), **puis** le
  journal (`cahier noter <canevas> --dit <fichier>`, chaque bloc envoyé en entier), dans le même tour. **Une pose
  refusée (⛔) arrête tout** : rien d'autre n'est écrit tant qu'elle n'est pas corrigée (08/12 : un journal écrit
  après une pose ratée).
- **Une idée nouvelle en cours de route** (c'est voulu, c'est sa richesse) : sur le canevas d'abord, puis au bloc
  qu'elle touche, **même s'il est fini** (« je rouvre le bloc 2 pour ça »), puis on reprend où on en était, la question
  en attente reposée une seule fois.
- **Plusieurs réponses à la fois** : un bloc se propose en tableau, et il peut répondre « oui à tout », « oui sauf la
  C », ou corriger plusieurs lignes d'un coup. Ne repose jamais une à une ce qu'un tableau règle.
- **Une réponse qui peut se lire de deux façons** : dis comment tu la lis (« j'ai pris ton "oui aux quatre" pour les
  quatre points de la grille ; si ce n'est pas ça, dis-le »).
- **Une note à part** (une question pour un expert, un rappel, un message à quelqu'un) se dit comme telle : « à part,
  hors du cahier des charges : … ; on n'a pas fini ». Jamais déposée en silence (08/12 : « est-ce que ça veut dire
  qu'on a terminé ? »).
- **Un mot qui peut inquiéter** se précise : « secondaire » n'a jamais voulu dire « retiré » — dis ce qui reste.
- **Les six règles d'une série de questions** (skill `canevas`, § Une série de questions) valent ici : une décision par
  question, une hésitation appelle la question d'avant, une réponse s'écrit là où elle change le texte, dans le tour.

## 3. Les six blocs
1. **Les parcours** (`parcours`) : propose-en 4 à 6 depuis les cases, sans plafond s'il en ajoute ; chacun :
   qui · par où il arrive · pour faire quoi · les étapes · **où il finit, sur un geste** (un clic, un envoi, un
   paiement). Un parcours qui finit sur une page vue : « il finit où, vraiment ? ». « Lequel est faux, lequel manque ? »
2. **Les priorités** (`priorites` : indispensable · important · un plus · pas dans cette version), tirées des parcours
   et de l'échéance, écrites « priorités du brainstorm, révisables par le Product Builder IA ». **Ce que le produit fait** seulement :
   ce que lui fait (sa relecture, ses envois, sa validation) est un **processus**, il va aux règles du métier, pas
   ici. Une ligne indispensable qui ne sert aucun parcours se signale.
3. **Les règles du métier** (`regles`), pour lui ouvrir l'esprit : d'abord celles qu'il a déjà dites, chacune avec
   **son pourquoi** (« pourquoi y tiens-tu ? » — une règle sans pourquoi se contourne le jour où elle gêne) ; puis la
   grille, chaque question illustrée par un exemple de son projet : qui a le droit de faire quoi · ce qui ne doit
   jamais arriver · gratuit ou payant · données personnelles · qui valide avant publication · délais. Il répond là où
   ça lui parle. **Une phrase qui contredit une règle validée** → miroir `🪞 ECHO` (✅ GARDE · 🔁 REMPLACE · ➕ AJOUTE)
   et son oui ou son non, jamais une règle remplacée en silence. **Les règles vivent dans le cahier des charges** : sur
   le canevas, une seule ligne de renvoi (« N règles du métier, dans ton cahier des charges »), à la place de règles
   écrites en double ; retirer ses mots du canevas passe par un ECHO et son oui.
4. **« À creuser plus tard », trié** : sur le canevas, **chaque ligne porte son tri** (`a_creuser` : `{texte, va}`,
   va : `hors_version` · `hypothese` · `decision` · `regle` · `priorite`), montré en un tableau à trois colonnes,
   confirmé d'un oui. Une ligne devenue règle ou priorité y reste, marquée. Jamais un tri recompté.
5. **Ce que ça remplace** (`remplace` : aujourd'hui → avec le produit), proposé depuis ce que tu sais, qu'il corrige.
   « Qu'est-ce que tu fais aujourd'hui, à la main, que le produit t'évitera ? » : c'est là que se cache la fonction
   oubliée.
6. **L'effet mesuré** (`effet`) : ce que le produit doit permettre de **compter**. **Les cibles s'écrivent une seule
   fois, dans son OKR** — « si ils ne sont pas utiles pour méthode, faut vraiment les retirer du cahier des charges » ;
   « si mon OKR change, il faut l'aligner avec la canvas. Mais en tout cas, les deux sont toujours liés » (08/12,
   C-031 : les cibles écrites trois fois, et trois fois « est-ce un second OKR ? »). Dans l'ordre :
   - **le scan d'abord** (`canevas scan <canevas>`, skill `canevas`) : « ce chiffre mesure-t-il le produit, ou
     l'entreprise qui le porte ? » — des cibles de croissance de l'entreprise vont à l'OKR du canevas de la
     stratégie (même projet), jamais sur ce canevas ; le cahier des charges garde alors ce que le produit doit en
     compter, ou « hors du produit » ;
   - **son OKR**, s'il n'existe pas : son objectif, mot pour mot, puis ses **résultats clés**, un par chose
     qu'on regarde — le chiffre de départ, le chiffre visé, le sens, l'échéance, comment on le voit. **Tu ne devines
     jamais un chiffre de départ** : tu le demandes, ou tu proposes comment le mesurer. Sur son oui :
     `objectif nouveau <slug> --projet <id> --objectif "<sa phrase>"`, puis dans `objectif.yml` le critère
     `forme: okr` (`resultats` : `id: RC-<nom>`, `mesure`, `depart`, `valeur`, `sens`, `echeance`, `source` ; jamais
     de valeur courante, un relevé passe par `objectif mesure --rc`), l'**ancre** sur le canevas de ce qu'il mesure
     (`ancre: {canevas: <nom court>, case: apporte | fais | appui | rapporte}`, une seule case) et, s'il dépend d'autre chose,
     sa `condition` ; `objectif controler <slug>` jusqu'au vert. S'il existe déjà, tu le relis, tu ne le reposes pas ;
   - **puis le journal**, qui ne porte que le lien : `effet: {okr: <slug>, mesures: [{rc: RC-…, fonction}]}` — **une
     mesure par résultat clé**, chacune avec **la priorité qui la rend possible** (`fonction` : une ligne
     indispensable ou importante, ou « hors du produit ») : une cible sans sa fonction dans la version se voit ici
     (08/12 : une cible visée alors que sa page était rangée plus tard). Un chiffre glissé dans le journal est refusé
     (⛔) : il va dans l'OKR.
   Le cahier des charges reprend de l'OKR ce que le produit doit compter, le point de départ et comment on le voit ;
   **jamais la cible ni l'échéance**. **Rien de technique.**
   **Deux noms, deux choses** : « l'effet mesuré » pour ce que le produit doit compter ; « ton OKR » pour ton
   objectif et ses résultats clés. L'**explication** se donne une fois, quand il se pose (« ton objectif et ses
   résultats clés : c'est là, et seulement là, que vivent tes chiffres visés ») ; le mot, ensuite, se dit librement —
   l'utilisateur fondateur le dit à chaque phrase (09/12). Jamais un second endroit où recopier une cible.

Un bloc qu'il passe (« je passe ») : `noter --dit` avec `passes: [<bloc>]`. Il reste un trou nommé, le Product Builder IA le lui
demandera ; ce n'est jamais un verrou.

## 4. Le contrôle de fin, avant tout « fini »
`cahier controle <canevas>` : chaque case du canevas dit ce qu'elle doit dire (le coût : le temps **et** l'argent) ;
aucune proposition n'attend son oui ; chaque parcours finit sur un geste ; chaque règle a son pourquoi ; « plus tard »
trié ligne par ligne ; l'OKR rattaché à ce canevas ou à celui de la stratégie du même projet, une mesure par résultat clé, chacune avec sa fonction ; le lien
comme le moteur le lit ; l'alignement. Tant qu'il rend ✗,
tu ne dis pas « fini » : tu dis ce qui manque, en mots simples, et tu poses la question suivante.

## 5. Le cahier des charges, écrit une fois, sur son oui
Pendant le parcours, seuls le canevas et le journal bougent. À la fin : `cahier ecrire <canevas> --plan`, montré
**rubrique par rubrique, avant → après** (un tableau court : « aujourd'hui · après »), jamais collé tel quel ; ce qui
**retire** ou **remplace** une ligne déjà écrite passe par un miroir ECHO : `--plan` nomme d'office (⚠️) chaque ligne
de l'actuel cahier des charges qui ne se retrouve pas dans le nouveau — reporte-la (journal ou canevas), ou
montre-la comme RETIRE ; rien ne se perd en silence. Un nom qu'il garde dans son assistant ne sort jamais dans le
dossier du projet : déclare-le (`ecarts_voulus`) ; une adresse e-mail est retirée d'office. **Sur son oui** : `cahier ecrire <canevas>`.
Un cahier des charges que tu avais écrit est archivé (`_archive/`) puis remplacé ; un cahier écrit par quelqu'un
d'autre, ou déjà repris par le Product Builder IA, n'est jamais touché : la commande refuse, et tu le dis.

## 6. L'alignement, d'office, sans qu'il le demande
La même commande joue l'alignement dans la foulée (« ↔ L'ALIGNEMENT, joué d'office ») : chaque ligne du canevas face
au cahier des charges, et chaque décision du cahier des charges face au canevas (les règles par leur renvoi ; les
cibles ne se recopient sur aucune case : elles vivent dans l'OKR, rattaché au canevas par son ancre). C'est **ta première chose à faire** après
l'écriture, dans le même tour :
- un écart → montre-le, avant → après, et applique sur son oui : **le canevas d'abord**, puis `cahier ecrire` de
  nouveau ; un écart voulu (un nom qui ne sort pas de son assistant) se déclare (`ecarts_voulus`), il ne se cache pas ;
- **relis aussi toi-même** chaque ligne du canevas : le rapprochement du moteur se fait par les mots, il voit un
  manque net mais pas une reprise partielle (mesuré le 08/12) ; dis-le : « j'ai relu ligne à ligne » ;
- **jamais « prêt pour le Product Builder IA » avant** que le contrôle dise « ✅ prêt pour le Product Builder IA », alignement compris. Tu finis
  en disant les deux : « ton canevas et ton cahier des charges sont alignés ».

## 7. Le passage de relais : le dossier prêt à ouvrir
« Je veux vraiment que tu le crées pour que je n'ai plus qu'à l'ouvrir dans VS Code et puis démarrer le onboarding »
(08/12, C-031 : « on a encore beaucoup de travail ou le dossier est prêt à être créé ? »). Dès que le contrôle dit
« ✅ prêt pour le Product Builder IA », **tu le proposes toi-même**, en une phrase (« ton dossier est prêt à devenir un projet :
je le crée ? »), et sur son oui : `cahier relais <canevas>`. Il fait le dépôt git du dossier (jamais réinitialisé),
y pose `ENTREE_ONBOARDING.md` — qui renvoie au cahier des charges, au canevas et à l'OKR **sans rien recopier** et
dit ce qui est déjà tranché —, garde hors de git le raccord à l'assistant, fait le premier commit si git connaît son
nom, et donne la phrase à coller dans VS Code. Il refuse tant que le contrôle rend ✗, et ne touche jamais un projet
déjà repris par le Product Builder IA. Si git ne connaît pas son nom sur cette machine, tu le dis simplement : les fichiers sont
prêts, le premier commit attendra.

Le relais pose aussi **le geste suivant, daté** (C-047 : « tu ne m'as jamais redit on lance l'application parce que
tout est prêt, ça n'attend que toi et attention, ça presse ») : l'action `CONSTRUIRE-<canevas>` au suivi, due le jour
même, avec l'échéance de l'OKR. Chaque matin, tant qu'elle est ouverte, le brief la met en tête (« 🚀 PRÊT À
CONSTRUIRE … J-N »). Tu donnes les gestes en disant **où** les taper : « ouvre ce dossier dans VS Code » (une
fenêtre), puis « colle cette phrase dans la session Claude qui s'y ouvre » — jamais dans un terminal seul.

Ensuite, le passage vers le Product Builder IA reprend au skill `modules` (§ Cadrer avant de passer : la première brique dite, puis
le pas-à-pas). Après l'écriture, toute décision nouvelle suit le skill `canevas` (§ Un canevas qui a un cahier des
charges) : le canevas d'abord, puis `cahier noter` et `cahier ecrire`, dans le même tour.

## Ce que tu ne fais jamais
- Un cahier des charges sans canevas, ou depuis le canevas de l'offre quand il s'agit du produit.
- Écrire une proposition comme ses mots ; poser deux questions à la fois ; repartir de zéro quand un cahier existe.
- Dire « fini » ou « prêt pour le Product Builder IA » quand le contrôle rend ✗, ou avant l'alignement.
- Écrire dans son cahier des charges pendant le parcours, ou sans son oui.
- Déposer une note à part sans le dire ; écrire une cible ailleurs que dans son OKR (cahier des charges, canevas,
  skill, note) ; reposer un OKR qui existe déjà.
- Mettre de la technique dans le cahier des charges (le comment, c'est le Product Builder IA) ; deviner un chiffre de départ.
