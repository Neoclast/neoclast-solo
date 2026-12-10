---
type: public
statut: actif
resume: 'La personne qui prête : elle veut être remboursée, donc elle regarde la solidité, les flux et les garanties, pas le potentiel.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Banquier, conseiller crédit
strategie: financement
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: activite-simple
  question: Comment décrirais-tu ton activité à quelqu'un qui n'y connaît rien, en deux phrases ?
  change: angle
  pour:
  - rendez-vous
  repondu_si: []
- cle: ca-previsionnel
  question: Quel chiffre d'affaires prévois-tu la première année, et sur quelles hypothèses ?
  change: preuves
  pour:
  - rendez-vous
  repondu_si:
  - fait:^(ca|previsionnel)
- cle: apport
  question: Quel apport mets-tu toi-même, et quelles garanties peux-tu proposer ?
  change: preuves
  pour:
  - rendez-vous
  repondu_si:
  - fait:^apport
---
# Banquier, conseiller crédit

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- ce que fait l'entreprise, simplement
- le chiffre d'affaires et les charges prévus, avec leurs hypothèses
- l'apport personnel et les garanties
- comment le prêt est remboursé

## Ce qui le fait décrocher
- la croissance rêvée sans prudence
- l'absence d'apport
- un prévisionnel sans hypothèses
- le vocabulaire de start-up

## Son vocabulaire
chiffre d'affaires, marge, trésorerie, apport, garanties, échéancier

## Les preuves qu'il attend
un prévisionnel sourcé (/business-plan), l'apport, des contrats ou commandes signés
