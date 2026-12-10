---
type: public
statut: actif
resume: 'La personne qui cherche une histoire pour ses lecteurs : une actualité, un angle humain, un chiffre qui frappe ; jamais une publicité.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Journaliste
strategie: medias
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: actualite
  question: Qu'est-ce qui fait de ton projet une info maintenant (lancement, chiffre, événement) ?
  change: angle
  pour:
  - presse
  - interview
  repondu_si: []
- cle: histoire
  question: Quel moment ou quel déclic raconte le mieux pourquoi tu fais ça ?
  change: angle
  pour:
  - presse
  - interview
  repondu_si: []
- cle: chiffre-marquant
  question: Quel chiffre, sourcé et daté, résume l'impact du projet ?
  change: preuves
  pour:
  - presse
  - interview
  repondu_si:
  - fait:.
---
# Journaliste

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- pourquoi c'est une info maintenant
- une histoire humaine (qui, quel déclic)
- un chiffre marquant et sourcé
- ce que ça change pour ses lecteurs

## Ce qui le fait décrocher
- le ton commercial
- un communiqué sans actualité
- les superlatifs
- un chiffre sans source

## Son vocabulaire
les mots des lecteurs du média ; une image concrète plutôt qu'un concept

## Les preuves qu'il attend
un chiffre sourcé et daté, un témoignage (un rôle), une date d'actualité
