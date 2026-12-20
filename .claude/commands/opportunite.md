---
description: "Une opportunité, de l'entrée à la fin vérifiée : offre (annonce, plateforme, chemin venu de /jobs) ou client qui écrit. Tri par le skill scoring, « j'y vais » avant tout dossier, Atout monte le dossier jusqu'au bouton que l'utilisateur clique. Fini quand il y a une fiche, une réponse et une prochaine action datée."
argument-hint: "<url, texte de l'annonce ou du message client, ou chemin de fiche venu de /jobs> · realisations"
---

# Commande : /opportunite

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> **Phase 5 de la migration** (spec `migration/05-opportunite.md`, validée par l'utilisateur le 30/10/2026 : « 1 » = A sur Q1
> à Q5). Contrat : **une fiche, une réponse, une prochaine action
> datée**, vérifié par `solo done opportunite <fiche>`.
> **Pourquoi « trier d'abord » (11/09/2026)** : une heure perdue sur une offre choisie sur son titre, suspendue
> et hors profil. **Pourquoi « j'y vais » avant tout dossier (18/09)** : 2 dossiers complets sur 2 abandonnés après coup.

## Ce qui fait foi (rien n'est recopié ici)
- **Le tri** : skill `scoring` (`.claude/skills/scoring/SKILL.md`), qui lit `00-boussole/criteres.md` ; la carte :
  `00-boussole/fiche-offre.md` (absentes : `python3 scripts/solo.py criteres` les pose, P3 du 02/12).
- **Le dossier** : agent `atout` (annonce archivée, Adéquation v2, réalisations, formulaire dans Chrome jusqu'au bouton
  exclu, **le CV déposé par lui** — jamais demandé à l'utilisateur ; les pièges de chaque plateforme touchée,
  `config/pieges/<plateforme>.md`, chargés à la demande).
- **Les fiches** : la CLI seule (`python3 scripts/solo.py fiche new|set`), jamais un frontmatter tapé.

## Le déroulé — six temps
1. **Entrée** — une URL ou une annonce collée (offre), un **chemin venu de `/jobs`** (`solo jobs jy-vais N` : le tri
   est fait, organisation et opportunité existent, on reprend au temps 3), ou le **message d'un client** (un mail, une
   mise en relation : Q1 A, posture `entrepreneur`, source `inbound` ou `reseau`).
2. **Tri** — skill `scoring` : GO / PASSE / À DISCUTER, carte « j'y vais ? ». PASSE = une ligne dans
   `journal/veille-offres/vues.md`, fin. GO : l'annonce est archivée mot pour mot dans `journal/veille-offres/annonces/`,
   puis **on attend le « j'y vais »** de l'utilisateur.
3. **« J'y vais »** — `atout` : organisation (si absente), opportunité (étape d'avant candidature selon la posture),
   annonce déplacée dans `annexes/<opportunité>/annonce.md`, action `ACT-POST-<SLUG>-<AAAAMMJJ>` datée, tableau
   `## Adéquation` (`fiche set --ajout`), dont la colonne preuve part du **pitch** : `python3 scripts/solo.py
   promoter pour moi recruteur-rh --type candidature --occasion <annonce>` (`client-dirigeant` pour un client) ;
   absent ou ⚠️ à relire → sources habituelles et la ligne `consigne`, jamais une preuve changée comme validée.
   Un client : organisation, opportunité (`etape=lead` ou `qualifie`), action datée ; ni annonce ni Adéquation.
4. **Dossier** — `atout` : 1 à 3 réalisations de `10-<prénom>/assets/realisations/`, la matière sourcée dans
   `annexes/<opportunité>/materiaux-reponses.md`, le formulaire rempli dans Chrome et relu, **jusqu'au bouton exclu**.
5. **Réponse** — l'échange relié à l'opportunité : `candidature` (offre) ou `proposition` (client), en `brouillon`
   (`fiche new echange … opportunite="[[…]]" --corps`), lint pour un e-mail ; **l'utilisateur clique et envoie**, son « envoyé »
   appelle **`/envoye`**. S'il diffère sa réponse (Q4 A) :
   `python3 scripts/solo.py opportunite differer <fiche> --raison "<ses mots>"` — la relance la rappellera.
   **L'offre ne prend plus de candidatures** (C-084 B) : `python3 scripts/solo.py opportunite fermee <fiche> --raison
   "<ce que dit la page>"` — l'étape se clôt (perdu, ou refusée côté emploi), plus rien n'est attendu (ni annonce, ni
   réponse) ; l'action liée se ferme, l'organisme reste au vivier.
6. **Fin** — `python3 scripts/solo.py done opportunite <fiche>` : code 0 obligatoire. Il refuse une opportunité sans
   action vivante ni échéance, une offre sans `annonce.md` ou sans Adéquation, une fiche sans réponse (échange relié ou
   « réponse différée »), un brouillon e-mail au lint en échec. Puis `solo index`.

Après l'envoi : `/entretien liste`, et `/entretien <organisation>` dès qu'un recruteur ou un client propose un échange.

**`/opportunite realisations`** : l'état de la bibliothèque `10-<prénom>/assets/realisations/` (publié, en attente,
captures à produire).

## Ce qui ne se fait jamais
- Cliquer « Postuler », « Envoyer », « Publier » ou « Sauvegarder » : c'est l'utilisateur.
- Inventer un chiffre, une date, un niveau de compétence ; montrer un nom de client, ou ce que les règles
  de publication de `10-<prénom>/assets/realisations/README.md` interdisent.
- Rédiger avant le verdict du tri ; créer une fiche avant le « j'y vais ».
- Éditer un frontmatter à la main, saisir `statut=` sur une opportunité, éditer `_vues/`.
- Écrire une « réponse différée » sans la raison de l'utilisateur.

## Quand la proposer
Dès que l'utilisateur colle une annonce, dit « on postule », « regarde cette mission », qu'un client lui écrit, ou qu'une offre
arrive par `/inbox` ou `/jobs`. Une ligne : `/opportunite` + ce qu'elle produit + l'agent réveillé (Atout, avec Plume,
Vitra ou Dix au besoin).
