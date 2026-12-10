---
description: Je bloque avec l'assistant (pas compris, on tourne en rond, perdu, trop long) — on règle le problème ensemble d'abord, puis un rapport comparable remonte au mainteneur, sur ton accord
argument-hint: "[1-5, ou le problème en quelques mots]"
---

# Commande : /problem
# La sortie de secours : régler le blocage d'abord, le raconter ensuite

> **Pourquoi elle existe** (14/11/2026). Quand l'utilisateur ne comprend plus l'assistant, il le dit avec ses
> mots, pas avec le nom d'une commande. Cette commande lui donne **une seule porte**, six choix numérotés en langage
> courant (cinq problèmes et « autre »), précédés d'une phrase qui dit quoi faire. Elle **règle le blocage avec
> lui**. Ensuite seulement, elle dépose un **rapport comparable** pour que le
> mainteneur repère ce qui revient d'un utilisateur à l'autre et d'un produit à l'autre.
>
> **Socle commun** : ce fichier est recopié tel quel par chaque produit qui charge le socle (`socle/MANIFESTE`).
> Il ne renvoie donc à **aucun fichier propre à un produit**. Une retouche ici monte la version du socle.
>
> **Budget** : elle ne déloge aucune commande, parce qu'elle remplit une case vide. Le pied `💬` du bloc Sherpa
> exige une sortie de secours (`socle/SHERPA-FORMAT.md` §3), et un produit qui n'en avait pas en a désormais une.

## Déclenchement

- **Tu tapes `/problem`**, avec ou sans argument.
- Ou tu la choisis dans le pied `💬` d'un bloc Sherpa (`🆘 /problem`).
- L'assistant ne la propose pas sur une phrase de ton message : un produit peut déjà répondre à ces mots par son
  propre réflexe, et deux propositions sur les mêmes mots, c'est un interrogatoire.

## ÉTAPE 1 — Quel problème ?

Avec un argument (`1` à `6`, ou une phrase qu'on rattache sans doute possible), on entre directement. Sinon, la
liste s'affiche, **toujours précédée de sa phrase d'explication**, chaque choix avec son numéro :

```
🆘 Choisis le numéro qui décrit le mieux ce qui coince : je reprends là où on bloque et je le règle avec toi,
   avec la solution qui va avec ce choix.
1️⃣ J'ai pas compris ce que tu me demandes de faire !
2️⃣ J'ai l'impression qu'on tourne en rond !
3️⃣ Je ne sais pas quoi faire maintenant !
4️⃣ Je ne comprends pas ce qu'on travaille actuellement !
5️⃣ C'est trop long !
6️⃣ Autre chose — dis-le avec tes mots
```

Rien d'autre dans ce message : ni analyse, ni rapport annoncé. Au 6️⃣, l'utilisateur dit ce qui coince avec ses mots ;
une réponse hors liste (sans numéro) compte comme un 6️⃣, gardée telle quelle.

## ÉTAPE 2 — Régler, avant tout rapport

On n'écrit **rien** tant que le blocage n'est pas levé. Le numéro choisi, l'assistant commence **toujours** par
nommer ce qui bloque, en une ligne tirée de la conversation (son dernier message, la commande ou l'étape en cours) :

```
🆘 Le contexte : <le message ou l'étape qui bloque, en une ligne>
```

puis il règle **ce contexte-là** avec le geste du numéro choisi — jamais un geste générique détaché de la
conversation :

| | Geste de l'assistant | Le geste est fait quand |
|---|---|---|
| 1️⃣ | Relire son propre dernier message, nommer ce qui était obscur (jargon, étape sautée, question sans contexte), puis réexpliquer **autrement**, en phrases courtes, avec un exemple. Ensuite, demander à l'utilisateur de redire en une phrase ce qu'il va faire. On recommence tant que ce n'est pas clair. | il reformule juste |
| 2️⃣ | Verdict **franc** : oui ou non, on tourne en rond. Les preuves viennent des faits de la session (mêmes essais répétés, objectif qui a glissé, résultat utilisable qui recule). Ensuite, deux routes et une reco : continuer tel quel (et pourquoi ça va aboutir) ou changer de route (laquelle, ce qu'on abandonne). Si le produit a un réflexe de détour, on s'en sert. | il choisit une route, **et** on a fait le premier pas de cette route |
| 3️⃣ | Un bloc Sherpa en **forme longue** (`socle/SHERPA-FORMAT.md` §3) : trois options au plus, triées, une reco. | il choisit |
| 4️⃣ | Dire ce qu'on fait **réellement** (l'objectif, l'étape en cours, ce qui reste), en cinq lignes au plus. Ensuite, dire franchement si c'est **utile** pour son but. Sinon, proposer d'arrêter ou de recadrer. | il dit qu'il voit |
| 5️⃣ | Le **chemin le plus court** vers un résultat utilisable : ce qu'on garde, ce qu'on **laisse tomber** (nommé), l'effort restant estimé honnêtement. Une reco. | il accepte un chemin |
| 6️⃣ | Redire sa phrase en une ligne pour vérifier qu'on l'a comprise. Si elle correspond à un des cas 1️⃣ à 5️⃣, le dire (« ça ressemble au 2️⃣ ») et appliquer son geste ; sinon, régler directement ce qu'il décrit, puis une reco. | il confirme la reformulation |

Le geste fait, l'assistant **demande**, toujours avec la même question fermée :

```
🆘 C'est débloqué ?
1️⃣ Oui, c'est clair maintenant
2️⃣ Pas encore
3️⃣ On arrête là
```

- **1️⃣** → l'ÉTAPE 3.
- **2️⃣** → on recommence l'ÉTAPE 2 **autrement** : un autre geste du même cas, ou le cas qui colle mieux. Jamais le
  même message reformulé.
- **3️⃣** → on s'arrête. L'ÉTAPE 3 se propose quand même, mais elle ne s'impose pas, et le rapport dit « non levé ».

Le blocage est levé **quand l'utilisateur répond 1️⃣**, jamais quand l'assistant le décide. Avoir choisi une route,
une option ou un chemin, ce n'est pas avoir répondu 1️⃣ : un choix n'est qu'un geste, la question vient après.

## ÉTAPE 3 — Le rapport, comparable d'un cas à l'autre

Une fois le blocage levé : `📋 Je prépare un court rapport pour que ce blocage n'arrive plus à personne. Tu relis
avant, rien ne part sans ton accord.` Le rapport a **toujours la même forme**, pour qu'on puisse en comparer cent :

```markdown
# <projet> C-<NNN> — problème <n> : <la situation, en une phrase générique>

- **Source** : /problem
- **Déposée** : AAAA-MM-JJ
- **Cibles** : <la commande ou l'étape en cours au moment du blocage, générique>
- **Type** : problème
- **Problème** : <n> — <libellé de l'ÉTAPE 1, mot pour mot> (6️⃣ : `6 — Autre : <ses mots, anonymisés>`)
- **Statut** : 📥 reçue

## Verdict de la méthode

_(vide tant que le rapport n'est pas étudié)_

## Contribution

| champ | FAITS (de la session) | HYPOTHÈSES (de l'assistant, dites comme telles) | RESSENTI (les mots de l'utilisateur, verbatim) |
|---|---|---|---|
| **ce qu'on faisait** | l'objectif, l'étape, la commande en cours | | |
| **le déclencheur** | le contexte nommé à l'ÉTAPE 2 (le message ou l'étape qui bloquait), résumé | ce qui l'a sans doute rendu bloquant | ce que l'utilisateur a dit |
| **ce qui a débloqué** | le geste de l'ÉTAPE 2 après lequel il a répondu 1️⃣, et après combien d'essais ; s'il a répondu 3️⃣ : « non levé — arrêté après <n> essai(s) » | | |
| **à éviter la prochaine fois** | | une règle générique, ou « aucune — à comparer » | |

**Durée du blocage** : <du message bloquant au déblocage, ou « non mesurable »> · **Produit** : <nom du produit>
```

- **Comparable** : la ligne `- **Problème** :` et le tableau ne changent jamais de forme. Un champ vide reste
  vide, et on dit ce que la session ne permet pas d'établir plutôt que de le deviner.
- **Sans coupable** : le rapport décrit un blocage, il ne juge ni l'utilisateur ni l'assistant.

## ÉTAPE 3 bis — La boîte noire de l'ordinateur, si la tour en a gardé une

Cette étape n'existe que si **les deux** sont là : le script `<méthode>/_METHODOLOGY/hooks/tour-extrait.sh` (posé avec
la tour de contrôle du produit) et une boîte noire encore à comprendre dans `~/.tour-de-controle/incidents/` (ligne
`**Statut :** NON ANALYSÉ` ou `À IDENTIFIER`). Sinon, on passe à l'ÉTAPE 4 sans rien dire.

1. **Demander**, une fois : `🛰️ La tour de contrôle a gardé la trace de ce qui s'est passé sur ton ordinateur le
   <date de la ligne Résumé>. Je la joins au rapport ? Tu verras le texte exact, caviardé : ni projet, ni chemins, ni
   commandes.` puis `1️⃣ oui · 2️⃣ non`. Sans réponse claire, c'est non.
2. **Oui** → `bash <méthode>/_METHODOLOGY/hooks/tour-extrait.sh <boîte>` ; sa sortie, **telle quelle**, devient la
   dernière section du rapport, `## Boîte noire (caviardée)`, dans un bloc de code. Jamais la boîte elle-même, jamais
   un extrait refait à la main : si le script échoue, rien n'est joint, et on le dit.
3. Quand le blocage **est** le gel (6️⃣ « l'ordinateur a gelé ou ralenti »), l'extrait sert aussi l'ÉTAPE 2 :
   l'assistant le lit avec l'utilisateur et dit en langage simple quel groupe de processus a grossi, et depuis quand.
   La tour observe, elle ne ferme jamais rien : l'assistant non plus.

## ÉTAPE 4 — Anonymiser, montrer, attendre l'accord

1. **Anonymiser**, sauf vers un dossier local du mainteneur (route A ci-dessous). Le rapport ne porte jamais :
   le nom du projet, d'un client ou d'une personne, une adresse, un identifiant, une URL de production, une donnée
   métier. Les termes du métier sont ramenés au générique. Un champ qui perd son sens une fois anonymisé est
   **retiré**, et on le dit.
2. **Montrer** le rapport tel qu'il partira, **avec son destinataire** (la route mesurée à l'ÉTAPE 5).
   Vers une issue (route B) d'un dépôt **public**, ou dont la visibilité n'a pas pu être lue, une ligne au-dessus du
   rapport : `🌍 Cette issue sera publique : tout le monde pourra la lire, même sans compte GitHub.`
3. **Attendre le GO** sur le contenu **et** le destinataire : `🥾 1️⃣ envoyer tel quel · 2️⃣ corriger <quoi> ·
   3️⃣ ne rien garder`. Un « non » ou un 3️⃣ ferme la commande **sans aucune trace** : ni fichier, ni brouillon.

## ÉTAPE 5 — Router, en MESURANT la route

La route se lit dans le réglage du produit **`.claude/neoclast-remontee`** (racine du projet,
`socle/SHERPA-FORMAT.md` §8) : au plus une ligne de route (`dossier:` ou `github:`), et au besoin une ligne
`contact: <adresse>`, lue seulement à la route D. La commande n'écrit jamais d'adresse ni de dépôt en dur.

| Réglage | Route |
|---|---|
| **A** — `dossier: <chemin>` | Un fichier `<chemin>/<projet>-C-<NNN>.md`. `<projet>` = le nom du dossier du projet ; `<NNN>` = le plus grand numéro de ce projet dans le dossier + 1, sur trois chiffres. On indexe et commite **ce seul fichier**, par son chemin explicite, si le dossier est suivi par git. |
| **B** — `github: <propriétaire/dépôt>` | `gh auth status` puis `gh repo view <propriétaire/dépôt> --json visibility`, joués (la visibilité sert à l'ÉTAPE 4). **Les deux passent** → `gh issue create --repo <propriétaire/dépôt> --label problème --title "[problème <n>] <la situation>" --body-file -`, puis on affiche l'URL de l'issue. **Un des deux échoue** → la route C, en disant pourquoi (« pas connecté à GitHub » ou « dépôt inaccessible d'ici »). |
| **C** — pas de réglage, mais la méthode installée porte une boîte de réception (`<méthode>/_INBOX/README.md` existe) | Comme A, dans cette boîte ; le numéro se compte aussi dans `_INBOX/traitees/` (fiches closes, numéro gardé). |
| **D** — aucun des trois | Le rapport en texte brut à copier, et, si le réglage porte une ligne `contact: <adresse>`, un lien `mailto:<adresse>` prérempli (objet = le titre du rapport, corps = le rapport). Sans cette ligne, on le dit : « le rapport est prêt, mais ce produit ne m'a pas donné d'adresse où l'envoyer ». |

Une étiquette `problème` absente du dépôt fait échouer `gh issue create` : on relance alors sans `--label`, et on
le dit. On n'envoie **jamais** d'e-mail directement, parce qu'une commande qui tente un envoi silencieux trompe
l'utilisateur.

## Invariants

- **Une liste expliquée.** Sans argument, la phrase d'explication puis les six choix numérotés, « Autre » compris.
- **Le contexte d'abord.** Après le choix, `🆘 Le contexte :` nomme ce qui bloque, et le geste règle ce contexte-là.
- **Régler d'abord.** Aucun rapport avant la réponse à `🆘 C'est débloqué ?` (1️⃣, ou 3️⃣ et le rapport dit « non levé »).
- **Aucun déblocage inventé.** Le champ « ce qui a débloqué » vient de cette réponse, jamais d'un choix de route.
- **Rien ne part sans GO.** Le rapport affiché est le rapport envoyé, à l'octet.
- **Une issue publique se dit publique**, avant le GO ; une visibilité illisible se traite comme publique.
- **Boîte noire : sur accord, par le script seul.** L'extrait de `tour-extrait.sh`, jamais la boîte, jamais à la main.
- **Une forme, toujours la même.** Ligne `Problème`, tableau à trois colonnes, pour comparer entre utilisateurs et
  entre produits.
- **La route se mesure** : réglage lu, `gh` joué. Jamais déclarée.
- **Autonome** : ce fichier ne cite que des fichiers du socle commun.

> Frontière : un blocage avec l'assistant → `/problem` · un défaut du produit à faire corriger → la commande de
> remontée du produit, s'il en a une · une correction à noter dans le carnet local → `/oops`, si le produit l'a.
