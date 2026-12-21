---
name: scoring
description: Trier une offre ou une opportunité sur la grille fermée de l'utilisateur (GO / PASSE / À DISCUTER), l'ordonner avec l'ordre de passage et rendre la carte « j'y vais ? ». Une seule façon de trier, partagée par radar (la recherche du jour), atout et /opportunity. Ne rédige rien, ne crée aucune fiche.
---

# Scoring : un tri, une seule façon de le faire

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> Skill de la Phase 5 (spec `migration/05-opportunite.md`, Q2 A du 30/10/2026). Il remplace les deux procédures de tri
> qui vivaient dans `atout.md` et `radar.md`. **La grille elle-même n'est écrite qu'à un endroit** :
> [`00-boussole/criteres.md`](../../../00-boussole/criteres.md). Tu la lis à chaque tri, jamais de mémoire.

## Ce que tu lis
- **L'annonce complète** (texte de la page, « … plus » déplié), jamais le titre ni l'extrait d'un mail. Seule exception :
  un titre hors sujet (assistant comptable, masseur, alternance) = PASSE « hors sujet au titre », sans ouvrir l'annonce,
  et jamais un GO de cette façon.
- `00-boussole/criteres.md` : les **8 lignes du tri**, le bloc « pour lire la grille sans hésiter », **l'ordre de passage**.
  **Absents** (premier tri d'une instance neuve) : `python3 scripts/solo.py criteres` les pose à partir des réponses
  d'installation, mot pour mot ; une ligne « à préciser » donne À DISCUTER. On ne trie jamais sans grille (P3, 02/12).
- Pour une opportunité **client** (un client qui écrit, une mise en relation : source `inbound` ou `reseau`), la grille
  se lit sur ce que le client a écrit ; une ligne que le message ne renseigne pas = À DISCUTER, jamais PASSE.

## Le verdict
Une ligne PASSE → **PASSE**. Sinon une ligne À DISCUTER → **À DISCUTER**. Sinon → **GO**.
Tu ne pondères pas, tu n'ajoutes pas de critère. Si la grille te semble fausse, tu le dis sur une ligne à part et tu
tries quand même avec elle. Chaque verdict porte **la ligne de la grille** qui l'a décidé.
Rappels qui coûtent cher : CDI sous le plancher de `00-boussole/criteres.md` = PASSE · salaire CDI non affiché = À DISCUTER · offre publiée
depuis plus de `fraicheur.max_jours` jours (`config/jobs.yml`, fixé à l'installation ; 7 par défaut) = PASSE (sauf exception assumée par l'utilisateur, tracée dans la fiche). Une règle propre à l'utilisateur
(« tel outil exigé au cœur = PASSE ») vit dans **sa ligne de l'inventaire des compétences**, jamais ici (16/12, C-057).

**Le test « les yeux fermés »** (16/12, C-057 d11, C-058) : les exigences centrales d'une offre passent face à son
inventaire, `python3 scripts/solo.py inventaire face "<exigence>" "<exigence>" …` — tient (maîtrisé, pratiqué) · PASSE
(pas encore, pas mon métier) · À DISCUTER (absente ou non validée : propose la ligne, `inventaire proposer`, jamais
validée sans son oui). Lis aussi la règle de la ligne. **Ses vitrines (CV, profils) ne se lisent jamais pour trier** :
un écart qu'il a choisi vit dans `ecarts-vitrine.md` ; avant un entretien, signale celui qui peut être questionné.
**L'ordre de ses contrats** se lit dans le focus (`boussole arbre`, le champ `contrats` du métier ou de son savoir).

## L'ordre
Les survivants (GO, puis À DISCUTER) se classent avec le § « L'ordre de passage » : lexicographique (contrat → argent →
fraîcheur → accès direct → lieu → terrain), sans jamais additionner. Chaque survivant porte son rang et la ligne qui l'a
départagé. Une offre PASSE ne se rattrape jamais par l'ordre.

## La note sur 10 (19/11/2026) — pour chaque GO et chaque À DISCUTER
Elle mesure l'accord entre **ses CV et expériences gardés dans l'instance** et l'annonce. Tu les lis dans les sources de
preuve d'Atout (`.claude/agents/atout.md` § « Chaque preuve dit d'où elle vient »), jamais de mémoire.
- **Barème** : 9-10 chaque exigence de l'annonce a sa preuve · 7-8 un écart mineur · 5-6 un écart qui se discute ·
  4 ou moins plusieurs écarts (une offre ainsi notée qui reste GO le dit dans « ce qui coince »).
- **Toujours justifiée** : ce qui colle (avec la source), ce qui manque. Jamais une note seule.
- **La formation** : si un écart se comble en se formant, dis laquelle, combien de temps, et de combien la note
  monterait (« +2 : formation Make, 2 jours ») ; sinon « aucune formation ne la change ».
- **Elle informe sans reclasser** : le verdict reste celui de la grille, le rang celui de l'ordre de passage. Elle sert
  à choisir entre des GO, pas à en créer ou en retirer.

## Ce que tu rends
- **PASSE** : la raison courte (la ligne), pour une ligne de `journal/veille-offres/vues.md` (écrite par le script de
  la recherche du jour, ou par l'appelant hors d'elle). Aucune fiche.
- **GO / À DISCUTER** : la **carte « j'y vais ? »** au format exact de [`00-boussole/fiche-offre.md`](../../../00-boussole/fiche-offre.md),
  puis `➡️ J'y vais ?`. Pour un À DISCUTER : la question, son enjeu, ce que change chaque réponse, ta recommandation.
- **Rien d'autre** : pas de fiche, pas de dossier, pas de texte de candidature avant le « j'y vais » de l'utilisateur
  (décision du 18/09/2026).
