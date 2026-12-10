---
description: Garder un savoir pour toi, le proposer aux autres utilisateurs du produit, ou dire que quelque chose fonctionne mal — tu vois le texte exact et son destinataire avant tout envoi
argument-hint: "[ce que tu veux garder, partager ou signaler, en quelques mots]"
---

# Commande : /contribute
# Une seule porte pour enrichir le produit, quel que soit son métier

> **Pourquoi elle existe** (23/11/2026). Un utilisateur apprend des choses en travaillant avec l'assistant : un
> réglage qui marche pour lui, une règle qui aurait évité une erreur. Il doit pouvoir le garder pour lui, ou le
> proposer pour que le produit s'améliore pour tout le monde, sans connaître le nom d'une commande et sans geste
> manuel de plus. Le mainteneur, lui, doit recevoir des propositions déjà mises en forme, au bon endroit.
>
> **Socle commun** : ce fichier est recopié tel quel par chaque produit qui charge le socle. Il ne sait rien du métier.
> Le métier se lit dans le fichier `CONTRIBUTE.md` à la racine du projet, que chaque produit fournit.
>
> **Budget** : elle ne déloge aucune commande. Elle donne aux produits une porte qu'ils n'avaient pas ; `/problem`
> reste la porte d'un blocage avec l'assistant, et cette commande lui passe la main.

## Déclenchement

- Tu tapes `/contribute` (`$contribute` sous Codex), avec ou sans argument.
- Ou tu dis l'une des trois phrases, ou une phrase de même sens :
  - **« garde ça pour moi »** → entrée 1 ;
  - **« ça pourrait servir à d'autres »** → entrée 2 ;
  - **« quelque chose fonctionne mal »** → entrée 3.
- Sans argument ni phrase, l'assistant pose une seule question avec ces trois choix, en langage courant.

## ÉTAPE 0 — Lire le métier

Lire `CONTRIBUTE.md` à la racine du projet ; s'il n'y en a pas, celui de la méthode installée
(`<méthode>/_METHODOLOGY/CONTRIBUTE.md`, la méthode étant le dossier vers lequel pointe `.claude/commands/` du projet).
Il déclare quatre choses :

| Section | Ce qu'elle dit |
|---|---|
| `## Savoir local` | où et comment l'entrée 1 range un savoir personnel (commande, dossier) |
| `## Contribution utile` | la forme d'une contribution dans ce métier (son gabarit) |
| `## Toujours privé` | la liste de ce qui ne quitte jamais le projet |
| `## Exemple` | une contribution type, pour montrer la forme attendue |
| `## Déjà connu` | où chercher si le produit ou le savoir local dit déjà la même chose (commandes, dossiers) |

Sans aucun des deux, le dire en une ligne (« ce produit ne m'a pas dit ce qu'est une contribution utile dans son
métier ») et s'en tenir à la forme générique : un titre, le savoir en quelques phrases, le cas qui l'a fait naître.

## Entrée 1 — « garde ça pour moi »

Ranger le savoir comme `## Savoir local` l'indique, **dans le projet seulement**. Rien ne part, rien n'est montré à
personne. Dire où il est rangé et comment il ressortira (« la prochaine recherche sur ce besoin le rendra en
premier »). Proposer ensuite, en une ligne et sans insister : « Tu veux aussi le proposer aux autres ? » → entrée 2.

## Entrée 2 — « ça pourrait servir à d'autres »

1. **Rédiger** la contribution selon `## Contribution utile`, à partir de ce que la conversation sait déjà.
   L'utilisateur corrige ; il ne redit pas.
2. **Chercher si c'est déjà connu** — l'assistant le fait seul, sans rien demander : lancer les recherches que
   `## Déjà connu` indique (à défaut, lire le fichier visé et chercher les termes clés dans le savoir du projet), puis
   **lire** ce qui ressort, pas seulement le compter. Verdict en une ligne, avec sa preuve :
   - **nouveau** — rien ne le dit encore ;
   - **complète** `<fichier>` — le sujet existe, ce point-là n'y est pas ;
   - **nuance** de `<fichier>:<ligne>` — le principe y est, la contribution le précise : un cas, un réglage, un dosage,
     une façon de juger que la phrase citée ne donne pas. Une nuance **vaut d'être envoyée** (reco 1️⃣) : le texte
     commence par « Nuance de … » et dit en une phrase ce qu'elle ajoute ;
   - **déjà dit** dans `<fichier>:<ligne>` — citer la phrase : rien de plus que ce qu'elle dit. Le dire franchement :
     « ça existe déjà, ici ». Le choix reste à l'utilisateur, mais la reco devient 3️⃣. S'il nomme ce que sa version
     ajoute, c'est une nuance.
   - **contredit** `<fichier>:<ligne>` — la contribution dit autre chose, ou mieux, que la phrase citée. Elle s'envoie,
     le texte le dit (« Contredit … : … »), et l'aperçu prévient : « le mainteneur l'ajoute d'abord à côté, il ne
     remplace l'existant qu'après un test comparatif ».
   Dans le doute entre « nuance » et « déjà dit », c'est une nuance : le mainteneur tranche par un test, pas l'aperçu.
   (Né du premier essai réel, 23/11 : une contribution présentée comme neuve était une nuance — un high shelf pour le
   haut du hi-hat — d'un principe que le savoir de l'artiste et l'exemple de `CONTRIBUTE.md` portaient déjà.)
3. **Retirer le privé** : tout ce que `## Toujours privé` liste, plus, dans tous les métiers, les noms de personnes,
   d'entreprises et de projets, les adresses, les montants réels, les identifiants, les URL de production. Les termes
   techniques du métier restent les vrais termes : ils ne sont pas privés. Un élément retiré est **remplacé par sa
   nature** (« un client », « un morceau en cours ») et **nommé dans la liste des retraits**, pour que l'utilisateur
   voie ce qui a été enlevé. Si le texte perd son sens sans l'élément, le dire et ne rien envoyer.
4. **Montrer** le texte exact tel qu'il partira, avec :
   - la ligne **Déjà connu ?** de l'étape 2 et sa preuve (jamais un fichier privé du projet cité dans le texte qui part) ;
   - la liste des retraits ;
   - **le destinataire**, mesuré à l'ÉTAPE 4 (jamais supposé) ;
   - ce qui se passe ensuite : « le mainteneur la lit, décide de l'intégrer ou non, et te répond par le même canal ».
5. **Attendre l'accord** : `🥾 1️⃣ envoyer tel quel · 2️⃣ corriger <quoi> · 3️⃣ ne pas envoyer`. Un 3️⃣ ferme la commande
   sans aucune trace. Rien ne part sans 1️⃣ ; le texte envoyé est le texte montré, à l'octet.

Type de la remontée : `contribution`. Titre : `[contribution] <le savoir, en quelques mots>`.

## Entrée 3 — « quelque chose fonctionne mal »

Passer la main à `/problem` (`commands/problem.md`), qui règle d'abord le blocage puis remonte un rapport comparable.
Ne pas rédiger de rapport ici.

## ÉTAPE 4 — Router, en mesurant la route

La route est celle de `/problem` (`commands/problem.md`, ÉTAPE 5), lue dans `.claude/neoclast-remontee` : mêmes
routes A · B · C · D, mêmes mesures (`gh auth status`, `gh repo view`), même refus d'envoyer un e-mail directement.
Deux différences seulement :

- l'étiquette et le titre : `--label contribution --title "[contribution] <…>"` ; une étiquette absente → relancer
  sans `--label`, et le dire ;
- dans un fichier de boîte de réception (routes A et C), les lignes `- **Source** : projet `<projet>` · /contribute` et
  `- **Type** : contribution`.

Le destinataire affiché à l'étape 3 de l'entrée 2 est le résultat de cette mesure : le dossier, le dépôt, ou
« pas d'accès d'ici : voici le texte et le lien e-mail prérempli ». Jamais « envoyé » quand rien n'est parti.

## Après l'envoi

Dire où la contribution est arrivée (chemin du fichier, URL de l'issue) ou ce qu'il reste à faire (cliquer le lien
e-mail). Le suivi appartient au mainteneur : c'est lui qui la relie aux contributions semblables, décide, et répond.

## Invariants

- **Rien ne part sans 1️⃣.** Le texte montré est le texte envoyé.
- **Le privé est retiré avant l'aperçu** et chaque retrait est nommé.
- **La route se mesure**, elle ne se déclare pas.
- **« Déjà connu ? » se cherche avant l'aperçu**, par l'assistant, sans geste de l'utilisateur.
- **Le métier vit dans `CONTRIBUTE.md`** ; ce fichier n'en sait rien.
- **Autonome** : ce fichier ne cite que des fichiers du socle commun.

> Frontière : un blocage avec l'assistant → `/problem` · un savoir à garder ou à partager → `/contribute`.
