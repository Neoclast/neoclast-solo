# La recherche des offres — le côté « répondre » de `/opportunity`

> Lue par `/opportunity` lancée sans argument, quand `config/jobs.yml` existe (une recherche d'emploi ou de missions
> est déclarée). Jusqu'au 21/12/2026 c'était la commande `/jobs` ; le script garde son nom (`solo jobs`, `done jobs`).
> Elle ne postule jamais.

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> Elle passe les alertes mail et, **depuis le 19/11/2026**, les **sites** :
> chaque canal de `config/jobs.yml` § `canaux` est dû selon son `quand` (alertes mail chaque jour, sites le vendredi
> par défaut), et `solo jobs --verdicts` refuse tant qu'un canal dû n'est ni « passé » ni « non passé : raison »
> (`/weekly-routine` ne passait en fait aucun site).

## Ce qui fait foi (rien n'est recopié ici)
- **La grille et l'ordre de passage** : `00-boussole/criteres.md`. **La carte** : `00-boussole/fiche-offre.md`. Absentes : `python3 scripts/solo.py criteres` les pose (P3, 02/12).
- **Les sources, les expéditeurs, les PASSE mécaniques** : `config/jobs.yml` (liste fermée des intitulés de
  développeur).
- **La fraîcheur et les canaux** : `config/jobs.yml` § `fraicheur` (⚡ « à saisir », maximum) et § `canaux`, fixés à
  l'installation (question 5). **La note sur 10** : skill `scoring`. **La date et la note** : lignes 🗓️ et 🎯 de la carte.
- **Le déjà-vu** : `journal/veille-offres/vues.md` et le champ `jobid` des fiches d'opportunité.

## Le déroulé — six gestes
1. `python3 scripts/solo.py jobs` : le script lit les alertes (les boîtes et leur libellé d'alertes : `config/jobs.yml` § `sources` ; `fenetre_jours` jours, lues ou non),
   extrait chaque offre, dédoublonne, applique les PASSE mécaniques et écrit `journal/veille-offres/candidates-du-jour.md`.
   La session ne lit **aucun** mail d'alerte elle-même.
   **Aucune boîte dite** (`sources:` vide, la prospection native ne demande plus d'adresse à l'installation) : la
   collecte des alertes est vide, on le dit en une ligne (« dis "branche ma boîte" pour que je lise tes alertes ») ;
   les canaux `web` dus restent passés par `radar`.
2. **Récapitulatifs Collective**, s'il y en a dans « Récapitulatifs… à lire connecté » : ouvrir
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
   **Le seul passage de jugement** : l'agent **`radar`, en mode recherche** (§ « Mode recherche » de `.claude/agents/radar.md`),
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
   la session pose ce libellé par le connecteur Gmail : la clé `cand_selection` de la boîte, dont l'identifiant est dans
   `config/tri.yml` (ou `config/tri-<boîte>.yml` pour une seconde boîte) — jamais écrit ici.
   Le script ne pose aucun libellé (verrou testé).
5. `python3 scripts/solo.py done jobs` : code 0 obligatoire avant de rendre l'écran (lancée par `/opportunity` sans
   argument : son point 1 dit quand `--apply` attend son oui, et ce qu'un échec change).
6. Rendre l'écran (8 lignes au plus) puis les cartes GO dans l'ordre de passage, et attendre l'utilisateur — **sauf
   lancée par `/opportunity` sans argument** : l'écran et les cartes se gardent pour sa carte commune, on passe au côté
   « aller vers » sans rendre la main, et le bloc de fermeture ci-dessous ne s'affiche pas (celui de la porte le remplace). Un tableau
   récapitulatif dans le chat a toujours les colonnes **Offre · Publiée · Note · Ce qui coince** : la date (⚡ si « à
   saisir ») et la note sur 10 ne disparaissent jamais du résumé (19/11).

**« j'y vais N »** : `python3 scripts/solo.py jobs jy-vais N` crée l'organisation (ou la retrouve) et
l'opportunité (`jobid`, étape `reperee` ou `qualifie`, échéance au lendemain), puis `solo index`, puis
`/opportunity <chemin rendu>` : il reprend à l'annonce archivée et crée l'action `ACT-POST-…` (sans elle, la fiche reste
« ouverte sans action » au `fiche check`). Un GO sans « j'y vais » reste une ligne de la sélection : aucune fiche.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses options : 1️⃣ j'y vais {n de la reco} · 2️⃣ une autre carte ·
3️⃣ rien aujourd'hui.

## Ce qui ne se fait jamais
- Postuler, cliquer un lien d'un mail d'alerte, toucher un réglage de profil ou d'alerte.
- Marquer lue une alerte à la main, ou une alerte au format inconnu : elle se signale (« à voir »).
- Écrire « 0 offre » pour un récapitulatif non lu : il est **non lu (session)**.
- Contourner une PASSE mécanique douteuse : elle se signale à l'utilisateur, la règle se change dans `config/jobs.yml`.
