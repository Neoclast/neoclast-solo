---
name: handoff
description: "Transmettre à un projet ce que l'assistant a vu (alerte d'un fournisseur, constat vérifié, demande reçue) : une note dans l'inbox du projet (`_INBOX/`), triée là-bas par Sar (ticket sur GO, rattachement ou sans suite), puis le suivi de son issue. N'écrit rien d'autre dans le projet."
argument-hint: "<venture> <note> · suivi"
---

# Skill : /handoff

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le dépôt de chaque projet est le
> champ `depot:` de `20-ventures/<venture>/_fiche.md`.

**Pourquoi (décision de l'utilisateur du 19/11/2026).** Un constat fait ici (une alerte de sécurité d'un fournisseur,
vérifiée sur la base) dormait dans les annexes de l'assistant : le projet concerné ne le voyait pas. Le projet a
désormais une inbox (`_INBOX/`), annoncée à l'ouverture de chacune de ses sessions ; c'est lui qui décide d'en faire un
ticket.

## Le déroulé
1. **La note** : un fichier de l'instance (souvent une annexe de la venture) qui dit, en phrases, ce qui a été vu, les
   preuves (liens, dates), **la limite du contrôle** (ce qui n'a pas été vérifié) et ce que le projet pourrait faire.
   Aucun secret (clé, mot de passe, jeton) : une note se lit dans le dépôt du projet.
2. Montrer à l'utilisateur le titre, le projet cible et le chemin de dépôt, puis attendre son accord (une note sort de
   l'instance).
3. `python3 scripts/solo.py transmettre <venture> <note.md> [--titre "…"]` : dépose
   `<dépôt>/_INBOX/<AAAAMMJJ>-<sujet>.md` (statut `📥 reçue`) et l'inscrit dans `journal/transmissions.md`. Un refus
   (venture inconnue, dépôt absent, note vide, fichier existant) se corrige, il ne se contourne pas.
4. Rattacher la note au suivi de l'instance (l'action existante, ou une revue datée) : « déposée dans <projet>, issue à
   relire par `transmettre --suivi` ».

**`/handoff suivi`** : `python3 scripts/solo.py transmettre --suivi` relit le statut de chaque note déposée
(`✅ ticket …`, `✅ rattachée à …`, `❌ sans suite — …`) et dit ce qui a changé ; un `✅` ou un `❌` ferme l'action de suivi.

## Ce qui ne se fait jamais
- Écrire dans le projet autre chose que la note (ni ticket, ni spec, ni code) : le projet trie, l'assistant transmet.
- Réécrire ou supprimer une note déposée, ou changer son statut : c'est le projet qui l'écrit.
- Transmettre sans l'accord de l'utilisateur.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses options : 1️⃣ ouvrir le projet pour le triage · 2️⃣ la suite du sujet en cours.
