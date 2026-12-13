<!--
Modèle commun de pull request (demande de fusion) — le même pour chaque contributeur, et lisible par son assistant.
Remplis chaque champ en une ou deux lignes. Une case cochée porte TOUJOURS sa ligne de preuve.
Les vérifications communes (noms privés, étiquettes, tests du moteur) tournent toutes seules : quand elles sont
vertes, l'auteur fusionne lui-même, par « Create a merge commit ». Aucune approbation n'est obligatoire.
-->

## Ce que ça change

<!-- Une phrase, du point de vue de la personne qui utilise son assistant. -->

- **Version de départ** : <!-- la dernière version publiée quand la branche a été créée (ex. v0.1.1-bêta) ; ramenée à la dernière avant de fusionner -->
- **Touche le socle commun ?** <!-- non · oui : alors cette pull request se refait sur neoclast-product-builder-ia (le socle en vient) -->

## La grille commune

- [ ] **Plus simple** — moins d'étapes, de commandes ou de lignes pour l'utilisateur
  - Preuve : <!-- avant → après, compté -->
- [ ] **Utile au profil designer**
  - Comment :
- [ ] **Utile au profil non designer** (l'entrepreneur qui veut un parcours simple et carré)
  - Comment :
- [ ] **Aucune décision ni idée oubliée** — ce qui existait est repris, ou son retrait est dit
  - Renvoi :
- [ ] **Aucune surprise** — tout changement de comportement est annoncé
  - Annoncé où :
- [ ] **Tests joués**
  - Lesquels : <!-- la suite du moteur, et le témoin négatif (ce qui doit rougir rougit) -->

## Avis demandé à… (facultatif)

<!-- Jamais obligatoire. Sur le design, on demande l'avis de la référente design. Sinon : « personne ». -->

## L'essai

<!-- La même tâche jouée sur `main`, puis sur ta branche : l'assistant d'essai lit ses commandes dans ton clone et suit
     sa branche (le skill « essai » de l'atelier le fait pour toi ; voir CONTRIBUTING.md, étape 2) -->

- **Commit essayé** : <!-- l'identifiant court du commit joué sur ta branche : la tête de la branche fusionnée, sinon rejouer l'essai -->
- **Résultats joints** : <!-- le RESULTATS.md de l'essai (skill « essai », ATELIER.md § 11, dans neoclast-atelier), collé ici ou en commentaire -->
