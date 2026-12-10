# Contrat commun — la question pour expert (socle 1.4.0, 18/11/2026)

> Commun à la méthode et à un produit compagnon. Un projet rencontre des questions qu'aucun agent ne tranche : elles
> demandent un **avocat**, un **DPO** ou un **expert-comptable**. Certaines **bloquent** un épic ; d'autres ont reçu
> une décision **en attendant**, pour que l'application fonctionne. Les deux se perdent si elles restent dispersées
> (un `QUESTIONS.md`, un avis, une colonne de statut). Ce contrat leur donne une seule forme, et une destination.

## La forme (une entrée par question)

| Champ | Requis | Ce qu'il dit |
|---|---|---|
| `projet` | oui | l'identifiant du projet |
| `ref` | oui | l'identifiant de la question **dans le projet** (`Q-RGPD-01`) ; stable : redéposer met à jour |
| `expert` | oui | `avocat` · `dpo` · `expert-comptable` |
| `etat` | oui | `bloque_dessin` (on ne peut pas concevoir) · `bloque_prod` (on construit, on ne met pas en ligne) · `provisoire` (une décision a été prise en attendant) |
| `question` | oui | la question, telle qu'on la poserait à l'expert, avec ses lectures possibles |
| `contexte` | oui | trois lignes : ce que fait l'application, pour qui, avec quelles données |
| `decision_provisoire` | si `provisoire` | ce qui a été fait en attendant (l'option la plus réversible) |
| `si_reponse_differente` | si `provisoire` | ce que ça coûterait de changer si l'expert répond autrement |
| `bloque` | si `bloque_*` | ce qui attend la réponse : épic, ticket, mise en ligne |
| `epic` · `references` · `source` | non | l'épic d'origine · les fichiers et décisions à lire · l'agent qui l'a soulevée |

Une question sans son état n'est pas déposable : « à voir avec un avocat » ne dit ni ce qui est arrêté, ni ce qui a été
accepté. Aucun agent ne répond à la place de l'expert ; aucune question n'est close faute d'expert.

## Où elle vit

1. **Dans le projet**, toujours : son `QUESTIONS.md` (la question, son état, la décision prise). C'est la source.
2. **Chez l'assistant de l'utilisateur**, si le projet en déclare un : le fichier `.claude/neoclast-assistant` porte le
   chemin de l'instance de l'assistant personnel (écrit par `experts raccorder <projet>` depuis l'assistant). La session dépose
   alors la question, dans le même tour où elle l'écrit dans le projet :

   ```sh
   A="$(cat .claude/neoclast-assistant)"; A="${A/#\~/$HOME}"
   SOLO_DONNEES="$A" python3 "$A/scripts/solo.py" experts depose --file <fichier.yml>
   ```
   Le fichier est une liste d'entrées au format ci-dessus (`experts --aide-depot` le rappelle). Un refus n'écrit rien
   et dit pourquoi : on corrige l'entrée. L'assistant conserve la question jusqu'à ce que l'utilisateur ait un expert,
   prépare le dossier, suit la réponse.
3. **Sans assistant déclaré**, rien ne sort du projet : la question reste dans `QUESTIONS.md`, et le rendu le dit en
   une ligne (« aucun assistant déclaré : cette question n'est suivie que dans ce projet »).

## Le retour

Quand l'expert a répondu, l'assistant rend un bloc par question : la réponse, et un verdict — **la décision prise en
attendant tient**, ou **elle est à reprendre**. Ce bloc s'écrit dans le `QUESTIONS.md` du projet ; une décision à
reprendre rouvre du travail (ticket, dette), et un blocage levé le dit à l'épic qu'il arrêtait.
