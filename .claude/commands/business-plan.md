---
description: "Le business plan d'un de tes projets, en onze parties — celui des dossiers de financement (réseaux d'accompagnement, prêt d'honneur, banque) — rempli avec toi depuis tes fiches, où chaque chiffre dit sa source : une preuve, un calcul du prévisionnel, ou une estimation assumée. Ne prétend rien, n'invente aucun chiffre."
argument-hint: "<projet> · vide = où en sont mes dossiers"
---

# Commande : /business-plan

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le plan : `templates/business-plan/
> dossier.md` (onze parties). Le script ouvre et vérifie (`socle/bp.py`) ; il ne calcule rien. Les tableaux financiers
> viennent de `previsionnel`, depuis les hypothèses du dossier.

## Sans argument
`python3 scripts/<cli>.py business-plan` : les dossiers, leurs parties vides, leurs chiffres sans source. Proposer la
partie la plus utile (celle que le prochain rendez-vous de financement regardera), jamais tout d'un coup.

## Un dossier
1. `python3 scripts/<cli>.py business-plan nouveau <projet>` (ou reprendre `business-plans/<projet>/dossier.md`).
2. **Une partie à la fois**, dans l'ordre que l'utilisateur choisit. Pour chacune : dire ce qu'elle attend, chercher
   la matière dans l'instance (fiche de la venture `20-ventures/`, catalogue `40-catalogue/`, cibles `50-cibles/`,
   discours `60-strategie/`, faits validés `<dossier>/faits.md`), montrer ce qui est trouvé et ce qui manque, puis
   rédiger AVEC l'utilisateur. Une information absente reste « — » et devient une question pour lui.
3. **Les chiffres** : chacun porte sa marque sur la même ligne — 📎 preuve datée avec sa source, 🧮 calcul du
   prévisionnel, \* estimation de l'utilisateur. Un chiffre retouché à la main perd son 📎 ou son 🧮 et devient \*.
   Jamais un chiffre inventé, jamais un 0 à la place d'un inconnu, jamais un verdict (« le marché est porteur ») sans
   ce qui le montre.
4. **Les tableaux financiers** (parties VIII et IX) : `python3 scripts/<cli>.py previsionnel nouveau <projet>` pose
   `business-plans/<projet>/hypotheses.yml` (gabarit commenté) ; on le remplit AVEC l'utilisateur, une valeur inconnue
   reste vide (jamais 0). `python3 scripts/<cli>.py previsionnel <projet>` écrit dans `previsionnel/` cinq tableaux CSV
   (hypothèses, trésorerie mensuelle, compte de résultat, bilan, plan de financement) et `synthese.md` (point mort,
   besoin de trésorerie) ; ils se recopient tels quels, marqués 🧮. Un tableau « partiel — N à compléter » se dit
   partiel dans le dossier ; les limites du calcul sont écrites en bas de la synthèse et se disent aussi. Pour un modèle de tableur complet, le modèle FISY (gratuit, fisy.fr) accepte ces hypothèses : la
   session dit où les saisir, elle ne redistribue aucun fichier tiers.
5. `python3 scripts/<cli>.py business-plan verifier <projet>` après chaque partie chiffrée.
6. **La fin vérifiée** : `python3 scripts/<cli>.py done business-plan` (refuse un chiffre sans source, un plan amputé).

## Garde-fous
- Ce que l'assistant ne touche jamais seul : le choix de la stratégie, les montants demandés, la décision de présenter
  le dossier. Il propose, l'utilisateur tranche.
- Les questions juridiques ou fiscales du dossier (statut, TVA, pacte d'associés) qui demandent un expert vont au
  relais d'expert (`/experts`), avec la décision prise en attendant.
