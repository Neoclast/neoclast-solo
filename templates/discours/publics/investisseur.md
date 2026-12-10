---
type: public
statut: actif
resume: 'La personne qui met de l''argent contre une part : elle cherche un marché, une traction et une équipe capables de multiplier la mise.'
cree: '2026-11-21'
maj: '2026-11-21'
nom: Investisseur (business angel, fonds)
strategie: investisseurs
durees:
  courte: 30 secondes, deux phrases
  moyenne: 2 minutes, un paragraphe
  longue: 5 minutes, une page
questions:
- cle: probleme-payeur
  question: Qui a le problème, et qui paie pour qu'il soit réglé ?
  change: angle
  pour:
  - rendez-vous
  - presse
  repondu_si:
  - champ:utilisateurs
- cle: traction
  question: Quelle traction mesurée as-tu aujourd'hui (clients, revenus, usage), et sur quelle période ?
  change: preuves
  pour:
  - rendez-vous
  repondu_si:
  - fait:^(traction|ca|clients|utilisateurs)
- cle: marche
  question: Quelle est la taille du marché visé, et d'où vient ce chiffre ?
  change: preuves
  pour:
  - rendez-vous
  repondu_si:
  - fait:^marche
- cle: besoin-financement
  question: Combien cherches-tu, et quel jalon cet argent permet-il d'atteindre ?
  change: angle
  pour:
  - rendez-vous
  repondu_si:
  - fait:^(besoin|levee)
---
# Investisseur (business angel, fonds)

> Un rôle, jamais une personne nommée. Une question n'est posée que si sa réponse manque et qu'elle change l'angle ou les preuves (`change`). Remplaçable : un fichier de même nom dans `60-strategie/discours/publics/` de l'instance prime.

## Ce qu'il veut entendre
- le problème et qui paie pour le régler
- la traction mesurée (clients, revenus, croissance) avec sa période
- pourquoi cette équipe gagne
- le montant cherché et le jalon qu'il permet d'atteindre

## Ce qui le fait décrocher
- une vision sans chiffre
- un marché « énorme » non sourcé
- la technique avant le problème
- un besoin de financement flou

## Son vocabulaire
marché, traction, récurrence, coût d'acquisition, jalons, dilution

## Les preuves qu'il attend
des chiffres de traction datés, une taille de marché sourcée, le montant et l'usage des fonds
