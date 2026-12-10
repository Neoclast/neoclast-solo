---
type: public
statut: actif
resume: 'Le décideur qui pourrait acheter : il veut un résultat pour son entreprise, un risque faible et un prix clair.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Dirigeant client
strategie: commerciale
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: probleme-client
  question: Quel problème de tes clients règles-tu, dit avec leurs mots ?
  change: angle
  pour:
  - rendez-vous
  - candidature
  repondu_si:
  - champ:utilisateurs
- cle: resultat-client
  question: Quel résultat chiffré as-tu obtenu chez un client, et sur quelle période ?
  change: preuves
  pour:
  - rendez-vous
  repondu_si:
  - fait:^(client|resultat)
- cle: offre
  question: Quelle offre proposes-tu, à quel prix, et quelle est la première étape ?
  change: angle
  pour:
  - rendez-vous
  repondu_si:
  - champ:catalogue_servi
---
# Dirigeant client

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- son problème, dit avec ses mots
- le résultat obtenu chez un client comparable
- l'offre et ce qu'elle coûte
- la prochaine étape, simple

## Ce qui le fait décrocher
- parler de toi avant de parler de lui
- une offre floue
- aucune preuve chez un client comparable

## Son vocabulaire
les mots de son secteur ; gain, délai, risque

## Les preuves qu'il attend
un résultat client chiffré et daté (le rôle du client ; son nom seulement avec accord), le catalogue
