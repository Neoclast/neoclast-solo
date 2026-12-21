---
name: interview
description: "L'interview de l'utilisateur qui nourrit son ADN : 5 questions tirées des trous mesurés (propositions en attente de GO, chiffres à valider, fichiers à relire, lots de la Phase 6), réponses mot pour mot, propositions AVANT → APRÈS appliquées sur son seul « appliquer », fin vérifiée."
argument-hint: "[vide = les 5 premières candidates] · lot <id>"
---

# Skill : /interview

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> **Phase 5 de la migration** (spec `migration/05-interview.md`, validée par l'utilisateur le 31/10/2026 : « 1 » = A sur
> Q1-Q5). C'est « l'entretien » du contrat (« 10 min de questions, fiches 10-<prénom>/ mises à jour ») ;
> la préparation d'un appel de recruteur est ailleurs (`/rendez-vous entretien`, décision du 31/10). Fini quand **chaque question a sa réponse mot pour mot (ou « je
> passe ») et chaque proposition son issue**. **Une fois par semaine**, proposée par `/weekly-routine` le vendredi, ou à la
> demande. Sert aussi les lots de la Phase 6 (`/interview lot <id>`). Cible : 10 minutes, moins de 15k tokens.

## Ce qui fait foi (rien n'est recopié ici)
- **L'ADN** : `10-<prénom>/manifeste/manifeste.md` — tout descend de lui ; `snippets.md` (LONGUE et COURTE, toujours les
  deux), `postures/`, `faits.md` (chiffres sourcés), `plume/ton-de-voix.md`.
- **Les trous** : `python3 scripts/solo.py interview` (inbox et convictions en attente, chiffres de textes envoyés
  refusés par le lint, fichiers sans commit depuis 60 jours, lots de `config/interview.yml`).
- **Les séances** : `10-<prénom>/entretiens/<jour>.md`, puis `<jour>-2.md`, `<jour>-3.md`… (plusieurs séances par jour depuis le 02/11/2026), écrites par la CLI seule.

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py interview` : les candidates, classées (en attente de GO d'abord).
2. **Poser 5 questions, une à la fois** (le réflexe Flow : verbatim, jamais une promesse non dite). Une relance courte
   si la réponse est floue (« un exemple ? »). « Je passe » est une réponse.
3. **Proposer**, pour chaque réponse utile : AVANT → APRÈS, dans la cible exacte (manifeste, snippets en version
   longue **et** courte, posture, faits avec leur source, fiche de venture). Garde-fous de `CLAUDE.md` (positionnement,
   discrétion).
4. **L'utilisateur tranche une fois** : `appliquer` · `refuser` · `plus_tard <date>`. Rien d'autre ne s'écrit.
5. Le fichier (`solo interview --aide-issues`) dans `journal/interview-<jour>.yml`, puis
   `python3 scripts/solo.py interview --issues journal/interview-<jour>.yml` (un refus n'écrit rien), puis
   `python3 scripts/solo.py done interview` : code 0 obligatoire. Une proposition appliquée sur l'ADN déclenche la
   sync des vitrines concernées (règle 2 de `CLAUDE.md`), proposée en Sherpa.

## L'écran de fin (4 lignes au plus)
```
🎙️ INTERVIEW — {JJ/MM}
💬 RÉPONSES   {n} · passées {n}
🧬 ADN        {appliquées : cible · …} · refusées {n} · plus tard {n, date}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Ce qui ne se fait jamais
- Reformuler une réponse de l'utilisateur dans la séance : elle est gardée mot pour mot.
- Écrire dans l'ADN, `faits.md` ou une vitrine sans son « appliquer ».
- Modifier une version longue sans sa courte (ou l'inverse).
- Éditer `10-<prénom>/entretiens/` à la main pour faire passer `done interview`.
