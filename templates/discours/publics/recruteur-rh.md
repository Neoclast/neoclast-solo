---
type: public
statut: actif
resume: 'La personne qui trie les candidatures et mène le premier appel : elle vérifie l''adéquation au poste et le risque.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Recruteur, chargé RH
strategie: job-mission
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: poste-vise
  question: En une phrase, quel poste ou quelle mission vises-tu, et pour y apporter quoi ?
  change: angle
  pour:
  - candidature
  - interview
  repondu_si:
  - occasion
- cle: resultat-phare
  question: Quel résultat obtenu par toi, avec un chiffre et une période, montre le mieux que tu sais faire ce poste ?
  change: preuves
  pour:
  - candidature
  - interview
  repondu_si:
  - fait:.
- cle: pourquoi-maintenant
  question: Pourquoi ce type de poste maintenant, dans ton parcours ?
  change: angle
  pour:
  - candidature
  - interview
  repondu_si:
  - passage:<dossier>/plume/exemples/reponses-formulaires.md#pourquoi-ce-poste
- cle: point-a-defendre
  question: Quel point de ton parcours un recruteur risque-t-il de questionner, et que réponds-tu ?
  change: angle
  pour:
  - interview
  repondu_si: []
---
# Recruteur, chargé RH

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- le lien direct entre ton parcours et le poste, dit en une phrase
- un résultat concret, daté, que tu as obtenu toi-même
- pourquoi ce poste, pourquoi maintenant
- ce qui rend ta candidature simple à défendre auprès du manager

## Ce qui le fait décrocher
- un parcours raconté dans l'ordre chronologique
- le jargon technique sans traduction
- un chiffre qu'on ne peut pas relier à toi
- une réponse qui ne dit pas oui ou non à la question posée

## Son vocabulaire
les mots du métier visé, résultats, équipe, autonomie ; jamais un acronyme sans le mot

## Les preuves qu'il attend
un résultat chiffré avec sa période, une réalisation montrable, une référence (un rôle, jamais un nom sans accord)
