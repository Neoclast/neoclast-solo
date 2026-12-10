---
type: public
statut: actif
resume: 'Une école ou un centre de formation qui cherche un intervenant : il veut savoir ce que ses apprenants sauront faire, sous quel format, et si tu tiens un groupe.'
cree: '2026-11-28'
maj: '2026-11-28'
nom: École, centre de formation
strategie: null
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: apprenants-sauront
  question: À la fin de ton intervention, qu'est-ce que les apprenants sauront faire qu'ils ne savaient pas faire avant ?
  change: angle
  pour:
  - proposition
  - rendez-vous
  repondu_si: []
- cle: format-propose
  question: Quel format proposes-tu (durée, nombre de séances, taille du groupe, sur place ou à distance) ?
  change: angle
  pour:
  - proposition
  repondu_si: []
- cle: deja-transmis
  question: As-tu déjà transmis ce savoir à un groupe, et qu'est-ce qui le montre (où, quand, combien de personnes) ?
  change: preuves
  pour:
  - proposition
  - rendez-vous
  repondu_si:
  - fait:^(formation|intervention|atelier)
---
# École, centre de formation

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- ce que les apprenants sauront faire à la fin, dit simplement
- le format : durée, rythme, taille du groupe
- comment ça s'insère dans son programme et son calendrier
- la prochaine étape : un échange, un plan de séance, une date

## Ce qui le fait décrocher
- parler de ton parcours avant de parler de ses apprenants
- une promesse sans format ni durée
- une expérience d'enseignement affirmée sans rien qui la montre

## Son vocabulaire
apprenants, promotion, module, séance, objectifs pédagogiques, évaluation, référentiel, intervenant

## Les preuves qu'il attend
une intervention déjà donnée (où, quand, combien de personnes), un support ou un plan de séance, un retour d'apprenants ; à défaut, ce que tu pratiques toi-même et que tu proposes de transmettre — dit comme une proposition, pas comme un acquis
