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

<!-- La même tâche jouée sur la version publiée, puis sur ta branche installée dans un assistant d'essai :
     python3 scripts/solo.py maj-moteur <archive de ta branche>   (voir CONTRIBUTING.md, « Essayer ta branche ») -->
