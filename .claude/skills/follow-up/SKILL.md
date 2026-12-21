---
name: follow-up
description: "Les échéances dues du pipeline : chaque ligne reçoit une issue (relancer · attendre · clore · bloquer), écrite par la CLI, relances rédigées par plume en brouillon, fin vérifiée (aucune échéance dépassée). N'envoie jamais."
argument-hint: "[vide = passe du jour]"
---

# Skill : /follow-up

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> **Phase 5 de la migration** (spec `migration/05-relance.md`, validée par l'utilisateur le 29/10/2026 : « 1 » = A sur Q1 à Q5).
> Fini quand **aucune échéance n'est dépassée**. `/morning-routine` la propose quand des relances
> sont dues (ligne 🔁 → /follow-up).

## Ce qui fait foi (rien n'est recopié ici)
- **Les lignes dues** : `fiches.relances` (le calcul de `_vues/relances-du-jour.md`) — opportunités ouvertes à
  échéance ≤ aujourd'hui. Périmètre (Q1 A) : le pipeline seulement ; les revues d'`etat.json` restent à `/morning-routine`.
- **Les délais** : `config/relances.yml` (offre +10 j, organisme J+7 et une seule relance, relance-2 à +7, puis clore).
- **Les blocages** : `etat.json` (une action `bloquee` n'est jamais relancée : les décisions
  `DEC-…` actives). Les organismes contactés bloqués sont affichés, jamais relancés.

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py relance` : le tableau des lignes dues, avec l'âge, les reports et l'issue proposée
   par la règle. Rien d'autre n'est lu par la session, hors `fonds pour` au geste 3. Une ligne marquée « ⚠️ relance d'avant la migration sans
   fiche » : lire ce fichier et le passer en échange (`fiche new echange`, `statut: envoye`) avant toute relance.
2. **L'utilisateur tranche par lots de 5** (Q5 A : les héritées « Fixer l'échéance » comprises). Pour chaque ligne, une
   question courte avec la proposition en premier : `relancer` · `attendre <date> <raison>` · `clore <étape> <raison>`
   · `bloquer <ACT-…> <date> <raison>`. Jamais de date ni de raison inventée : c'est l'utilisateur qui la donne, la session
   la reformule au plus court.
3. **Les relances du lot** (Q4 A) : avant plume, pour chaque ligne `relancer` : `python3 scripts/solo.py fonds pour
   "<organisation> <sujet> relance"`, puis `fonds rouvrir <repère>` sur chaque passage repris ; plume reçoit les
   repères, et un fait sans repère rouvert ne s'écrit pas (S56). Puis un seul passage de **`plume`** pour toutes les lignes `relancer` : un échange
   `relance-N` `brouillon` par la CLI (`fiche new echange … opportunite=[[…]]`), et pour un canal `email_*` le
   brouillon Gmail dans le fil (`brouillon_gmail`) puis `solo lint`. Plateforme ou formulaire : le texte à l'écran,
   l'utilisateur le colle.
   **Piège Collective** (vérifié le 29/10 sur trois candidatures) : « Discuter avec le recruteur » reste
   `disabled` tant que le recruteur n'a pas ouvert la discussion. Avant de proposer une relance « message Collective »,
   lire l'état du bouton et le suivi de la candidature dans Chrome connecté (lecture seule) ; grisé → e-mail à un
   contact vérifié, LinkedIn, ou attendre.
4. Le fichier d'issues (`solo relance --aide-issues`) dans `journal/courrier/relance-issues.yml`, puis
   `python3 scripts/solo.py relance --issues journal/courrier/relance-issues.yml`. Un refus n'écrit rien : on
   corrige l'entrée et on relance. Un deuxième « attendre » sans fait nouveau est refusé (Q2 A) : relancer, clore, ou
   `--assume <fiche>` **seulement si l'utilisateur l'a dit**. Puis `python3 scripts/solo.py index`.
5. `python3 scripts/solo.py done relance` : code 0 obligatoire avant de rendre l'écran.

## L'écran (8 lignes au plus)
```
🔁 RELANCE — {date}
📋 DUES      {n} · {h} héritées « Fixer l'échéance »
⛔ BLOQUÉES  {n} organismes ({action}) — jamais relancés avant
✉️ RELANCER  {n} → brouillons prêts, à toi d'envoyer puis /sent
⏳ ATTENDRE  {n} (dont {a} assumés)
🗃️ CLORE     {n}
💡 Reco : {la relance la plus ancienne d'abord}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses options : 1️⃣ envoyer les brouillons puis /sent · 2️⃣ lot suivant ·
3️⃣ rien de plus aujourd'hui.

## Ce qui ne se fait jamais
- Envoyer : l'utilisateur envoie, toujours ; « envoyé » → `/sent`.
- Relancer une fiche bloquée, ou un organisme avant l'offre de formations.
- Éditer une fiche ou `etat.json` à la main pour faire passer `done relance`, ou repousser une échéance sans issue écrite.
- Clore sans raison, ni marquer une opportunité gagnée/acceptée sans son mot.
