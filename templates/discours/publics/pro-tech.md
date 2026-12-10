---
type: public
statut: actif
resume: 'La personne qui juge la solidité technique : le problème difficile, les choix faits, ce qui marche en vrai.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Professionnel de la tech (CTO, développeur, architecte)
strategie: tech
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: probleme-dur
  question: Quel est le problème technique le plus difficile que tu as résolu sur ce sujet ?
  change: angle
  pour:
  - interview
  - rendez-vous
  repondu_si: []
- cle: choix-architecture
  question: Quel choix d'architecture as-tu fait, quelle alternative as-tu écartée, et pourquoi ?
  change: angle
  pour:
  - interview
  - rendez-vous
  repondu_si:
  - champ:sources_de_verite
- cle: mesure-prod
  question: Quelle mesure montre que ça marche en vrai (usage, performance, fiabilité), et sur quelle période ?
  change: preuves
  pour:
  - interview
  - rendez-vous
  repondu_si:
  - fait:^(prod|perf|usage)
---
# Professionnel de la tech (CTO, développeur, architecte)

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- le problème technique difficile, précisément
- les choix d'architecture et leur raison
- ce qui tourne en production, mesuré
- ce que tu as appris ou abandonné

## Ce qui le fait décrocher
- les mots à la mode sans détail
- une démo promise sans preuve
- cacher les limites
- le discours commercial

## Son vocabulaire
précis et sobre : contraintes, compromis, mesures

## Les preuves qu'il attend
une mesure de production, un dépôt ou une démo montrable, un choix documenté
