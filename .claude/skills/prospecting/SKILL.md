---
name: prospecting
description: "Le parcours commun pour trouver du travail, quel qu'il soit — des clients, des missions ou un emploi : cibler, trouver, trier, approcher aligné sur l'ADN, relancer, rendez-vous ou entretien, conclure. Un seul parcours, deux agents qui s'en servent (côté clients et organismes : atout et passeur ; côté offres : radar, puis atout pour le dossier, souffleur pour l'entretien, dix pour le CV). Dit quelle étape est la suivante et quelle commande la porte ; ne rédige rien lui-même, ne crée aucune fiche."
---

# Prospection : un seul parcours pour les clients, les missions et l'emploi

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`.

> **Pourquoi un seul skill (décision du fondateur, 19/12/2026).** Trouver un client, une mission ou un emploi, c'est le
> même parcours ; seuls changent **le sens** (aller vers une organisation, ou répondre à une offre), **les sources**
> (organismes, réseau, boîte ; ou plateformes d'offres) et **ce qui part** (une proposition, un devis ; ou un CV, une
> lettre). Une règle améliorée ici sert les trois : « jamais deux endroits où trouver la même chose ».

## Les sept étapes, et qui les porte

| Étape | Clients, organismes (aller vers) | Offres, missions, emploi (répondre) |
|---|---|---|
| 1. Cibler | ses segments et son offre (`50-cibles`, `40-catalogue`) | sa recherche : contrat, plancher, lieu (`config/jobs.yml`, question 5) |
| 2. Trouver | `/opportunity organismes` (passeur : le vivier d'organismes), les messages qui arrivent (`/inbox`) | `/opportunity` sans argument (radar : les alertes et les plateformes ; `recherche-offres.md`) |
| 3. Trier | skill `scoring` : GO · PASSE · À DISCUTER, sur la grille de `00-boussole/criteres.md` | le même skill, la même grille |
| 4. Approcher | `/opportunity` (atout : le dossier, la proposition) ; plume écrit, l'utilisateur envoie | `/opportunity` (atout : le dossier, le formulaire jusqu'au bouton exclu) ; dix lit le CV avant l'envoi |
| 5. Prouver l'envoi | `/sent` | `/sent` |
| 6. Relancer | `/follow-up` (la date posée par `/sent`) | `/follow-up` |
| 7. Se voir, conclure | `/rendez-vous` (avant et après) | `/rendez-vous entretien` (souffleur), puis `/rendez-vous` après |

**La relance fait partie de la stratégie** (le fondateur, 20/12/2026 : « c'est pas relancer oui ou non, c'est relancer
dans quel cas, sur quel scénario, avec quel canal »). À l'étape 1, avec lui, ses règles s'écrivent dans la stratégie
active (`relances:` de `60-strategie/<slug>.md`), une par ligne : « emploi plateforme : point J+10 », « emploi
plateforme organisme_formation contact : relance J+7 », « clients linkedin : relance J+5 J+12 ». La règle la plus
précise gagne ; `/sent` la lit par `solo relance --canal`, pour la recherche d'emploi comme pour les leads. Jamais
une règle posée sans son oui.

**L'alignement** passe sous tout le parcours : ce qui présente l'utilisateur (CV, profils, supports, proposition) se
vérifie contre son ADN par `/align`, avant d'être montré. L'alignement est natif, pour tous.

## Ce que tu fais quand ce skill te sert
1. **Situe la demande** : quel sens (aller vers, ou répondre), et quelle étape. Une annonce collée = étape 3 côté
   offres ; « trouve-moi des écoles où intervenir » = étape 2 côté organismes ; « il ne m'a pas répondu » = étape 6.
2. **Passe à la commande de l'étape**, telle que le tableau la nomme. Tu ne refais jamais ici ce qu'une commande fait
   (le tri est au skill `scoring`, le dossier à atout, l'écriture à plume, la preuve à `/sent`).
3. **Une seule fiche par organisation** (`70-organisations/<slug>/`), quel que soit le sens : un client qui devient
   recruteur, ou un recruteur qui devient client, garde sa fiche et son historique.
4. **Rien ne part sans l'utilisateur** : aucun envoi, aucun bouton « postuler » ni « envoyer » cliqué par l'assistant.

## Ce que tu ne fais pas
- Pas de second tri, pas de seconde grille : il n'y en a qu'une (`scoring`).
- Pas de recherche d'offres pour qui ne cherche pas : la veille des offres n'existe que si `config/jobs.yml` est là
  (question 5, ou « je veux chercher un emploi » : `init . --ajouter jobs`).
- Pas de texte écrit ici : ce skill oriente, les agents et les commandes produisent.
