---
description: "Les alertes emploi des deux boîtes : collectées et dédoublonnées par script, PASSE mécaniques, radar ne juge que les candidates, alertes marquées lues seulement quand toutes leurs offres sont inscrites, fin vérifiée. Ne postule jamais."
argument-hint: "[vide = passe du jour] · j'y vais <n>"
---

# Commande : /jobs

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> **Phase 5 de la migration** (spec `migration/05-jobs.md`, validée par l'utilisateur le 29/10/2026 : « 1 » = A sur Q1 à Q5).
> **Depuis le 19/11/2026**, elle passe aussi les **sites** :
> chaque canal de `config/jobs.yml` § `canaux` est dû selon son `quand` (alertes mail chaque jour, sites le vendredi
> par défaut), et `solo jobs --verdicts` refuse tant qu'un canal dû n'est ni « passé » ni « non passé : raison »
> (`/hebdo` ne passait en fait aucun site).

## Ce qui fait foi (rien n'est recopié ici)
- **La grille et l'ordre de passage** : `00-boussole/criteres.md`. **La carte** : `00-boussole/fiche-offre.md`. Absentes : `python3 scripts/solo.py criteres` les pose (P3, 02/12).
- **Les sources, les expéditeurs, les PASSE mécaniques** : `config/jobs.yml` (liste fermée des intitulés de
  développeur, Q2 A).
- **La fraîcheur et les canaux** : `config/jobs.yml` § `fraicheur` (⚡ « à saisir », maximum) et § `canaux`, fixés à
  l'installation (question 5). **La note sur 10** : skill `scoring`. **La date et la note** : lignes 🗓️ et 🎯 de la carte.
- **Le déjà-vu** : `journal/veille-offres/vues.md` et le champ `jobid` des fiches d'opportunité.

## Le déroulé — six gestes
1. `python3 scripts/solo.py jobs` : le script lit les alertes (perso `P4.a`, pro `02/0`, 7 jours, lues ou non),
   extrait chaque offre, dédoublonne, applique les PASSE mécaniques et écrit `journal/veille-offres/candidates-du-jour.md`.
   La session ne lit **aucun** mail d'alerte elle-même.
2. **Récapitulatifs Collective** (Q3 A), s'il y en a dans « Récapitulatifs… à lire connecté » : ouvrir
   `app.collective.work/talent/projects-activity/opportunities/overview` dans le Chrome **connecté** de l'utilisateur, en
   lecture seule (aucun clic « Postuler », aucun réglage), et relever pour chaque offre `id` (slug public), titre,
   entreprise, lieu. Ces offres vont dans le bloc `session` des verdicts. Chrome fermé ou déconnecté : on n'insiste pas,
   le mail reste **non lu (session)** pour le tour suivant. **La page ne liste pas les offres du récapitulatif**
   (C-084 C) : relu, rien de nouveau — `"relu": "rien de nouveau : <ce que montre la page>"` dans son bloc `session`
   (sans `offres`), et le mail se ferme au lieu de revenir à chaque tour. **Une page qui s'ouvre sur la recherche** (l'adresse a
   redirigé) n'est pas un « non lu » : c'est une **adresse morte**, dite telle à l'utilisateur et notée dans
   `config/pieges/` avec la date, sinon le même faux « non lu » revient à chaque tour (C-022, 02/12).
3. **Avant radar** : `selection.md` est écrasé à chaque passe ; s'il n'est pas commité, le copier d'abord dans
   `journal/veille-offres/_archive/AAAA-MM-JJ-selection.md` (date de sa veille).
   **Le seul passage de jugement** : l'agent **`radar`, en mode /jobs** (§ « Mode /jobs » de `.claude/agents/radar.md`),
   reçoit `candidates-du-jour.md` (⚡ « à saisir » en tête, et le § « Canaux dus aujourd'hui ») et les offres relevées au
   geste 2 ; il passe les canaux `web` dus et note chaque GO et À DISCUTER sur 10. Il rend `journal/courrier/jobs-verdicts.json`
   (`solo jobs --aide-verdicts`) et écrit `journal/veille-offres/selection.md`, une carte complète par GO et par
   À DISCUTER. Il n'écrit pas `vues.md` et ne marque rien comme lu.
4. `python3 scripts/solo.py jobs --verdicts journal/courrier/jobs-verdicts.json` (dry-run : lignes et alertes à
   marquer lues, **montré à l'utilisateur aux 3 premiers tours** comme pour `tri.py`), puis la même commande avec `--apply` : inscrit chaque offre dans
   `vues.md`, puis marque lues **seulement** les alertes dont toutes les offres sont inscrites (journal d'annulation
   `journal/courrier/jobs-journal.jsonl`). Un refus (candidate sans verdict, verdict sans raison) se corrige dans les
   verdicts, puis on relance.
   **Étage `1 - Offres sélectionnées`** : l'écran liste `📨 ÉTAGE 1 {clé} → {compte} {id du mail}` pour chaque GO ;
   la session pose ce libellé par le MCP Gmail (perso `P4.b/1`, `Label_7986009856428164701` ; pro `02/1`, `Label_13`).
   Le script ne pose aucun libellé (verrou testé).
5. `python3 scripts/solo.py done jobs` : code 0 obligatoire avant de rendre l'écran.
6. Rendre l'écran (8 lignes au plus) puis les cartes GO dans l'ordre de passage, et attendre l'utilisateur. Un tableau
   récapitulatif dans le chat a toujours les colonnes **Offre · Publiée · Note · Ce qui coince** : la date (⚡ si « à
   saisir ») et la note sur 10 ne disparaissent jamais du résumé (19/11).

**« j'y vais N »** (Q1 A) : `python3 scripts/solo.py jobs jy-vais N` crée l'organisation (ou la retrouve) et
l'opportunité (`jobid`, étape `reperee` ou `qualifie`, échéance au lendemain), puis `solo index`, puis
`/opportunite <chemin rendu>` : il reprend à l'annonce archivée et crée l'action `ACT-POST-…` (sans elle, la fiche reste
« ouverte sans action » au `fiche check`). Un GO sans « j'y vais » reste une ligne de la sélection : aucune fiche.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses options : 1️⃣ j'y vais {n de la reco} · 2️⃣ une autre carte ·
3️⃣ rien aujourd'hui.

## Double fonctionnement (Q5 A) — 3 tours, à partir du 29/10/2026
Après le geste 5, une seconde passe de `radar` **dans son ancien mode** (collecte lui-même sur les mêmes alertes)
écrit sa sélection dans `journal/veille-offres/_double/selection-AAAA-MM-JJ.md`, **sans toucher `vues.md` ni
`selection.md`**. Puis `python3 scripts/solo.py jobs --comparer journal/veille-offres/_double/selection-AAAA-MM-JJ.md` :
un GO de l'ancienne veille écarté mécaniquement par `/jobs` (code 1) se note dans `migration/etat.md` et la règle
fautive se corrige dans `config/jobs.yml` avec l'utilisateur. Trois tours sans GO perdu → l'ancienne collecte de `radar`
part dans `_archive/` (⛔ l'utilisateur).

## Ce qui ne se fait jamais
- Postuler, cliquer un lien d'un mail d'alerte, toucher un réglage de profil ou d'alerte.
- Marquer lue une alerte à la main, ou une alerte au format inconnu : elle se signale (« à voir »).
- Écrire « 0 offre » pour un récapitulatif non lu : il est **non lu (session)**.
- Contourner une PASSE mécanique douteuse : elle se signale à l'utilisateur, la règle se change dans `config/jobs.yml`.
