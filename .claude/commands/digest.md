---
description: "La veille des deux boîtes, un digest par projet : fils listés, dédoublonnés et classés par script, kiosque ne lit que le nouveau, une réponse de l'utilisateur (alertes, inconnus, corbeille) écrite par la CLI, fin vérifiée. N'envoie jamais."
argument-hint: "[vide = depuis le dernier digest]"
---

# Commande : /digest

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> **Phase 5 de la migration** (spec `migration/05-veille.md`, validée par l'utilisateur le 31/10/2026 : « 1 » = A sur Q1-Q5).
> Fini quand il y a **un digest par projet** : une section par projet d'`etat.json` (« rien cette semaine » compris),
> chaque 🚨 tranchée, chaque expéditeur inconnu classé ou laissé, la corbeille répondue. **Hebdomadaire**, proposée par
> `/weekly-routine` le vendredi (ou à la demande). Cible : moins de
> 30k tokens, un seul passage de jugement (kiosque, Sonnet).

## Ce qui fait foi (rien n'est recopié ici)
- **Les thèmes, les boîtes, les expéditeurs** : `config/veille.yml` (écrit par la CLI sur ta réponse, jamais par kiosque).
- **Outil → projet, et ce qui est une alerte** : `config/alertes.yml`. Une alerte n'apparaît en veille que si elle
  **revient** (2 fois sur 35 jours) : les alertes du jour restent à la ligne 🔐 de `/morning-routine`. Qonto, comptes Google et
  codes ne sont jamais de la veille.
- **Le projet** : `suivi/etat.json`. Une alerte se traite **dans le dépôt du produit**, jamais ici : ce dépôt pointe.

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py veille` : collecte des deux boîtes (lecture seule) depuis le dernier digest (7 jours la
   première fois), écran de la passe, `journal/veille/passe-<jour>.json`.
2. **`kiosque`** lit la passe et écrit `journal/veille/lignes-<jour>.yml` (une entrée par fil). Puis
   `python3 scripts/solo.py veille --lignes journal/veille/lignes-<jour>.yml` → `90-veille/digests/<jour>.md`
   (un refus n'écrit rien : un fil oublié, une alerte sans « ce que ça change »).
3. **Présenter le digest à l'utilisateur** : 🚨 d'abord, 📅 à moins de 30 jours, puis projet par projet, puis les inconnus et
   la corbeille proposée. Une question : « lesquels veux-tu creuser ? » — pour chaque numéro : le lien lu dans la
   newsletter (**jamais cliqué**), une recherche web si utile, une entrée dans `10-<prénom>/matiere/interets-veille.md`
   (`🔎 À approfondir` ou `📌 À retenir`, date, source, lien, deux lignes).
4. **L'utilisateur répond une fois** : pour chaque 🚨, `action <projet> <revue>` (la CLI crée l'action, reliée au projet) ·
   `suivie <ACT-…>` · `bruit <raison>` ; pour chaque inconnu, un thème (et un projet s'il le veut) ou « laisser » ;
   la corbeille `oui` (avec ce qu'il garde) ou `non`. La session propose, jamais de projet ni de date deviné.
5. Le fichier (`solo veille --aide-issues`) dans `journal/veille/issues-<jour>.yml`, puis
   `python3 scripts/solo.py veille --issues journal/veille/issues-<jour>.yml`, puis
   `python3 scripts/solo.py done veille` : code 0 obligatoire avant de rendre l'écran.

## L'écran de fin (6 lignes au plus)
```
📰 VEILLE — fenêtre du {JJ/MM} au {JJ/MM} · {n} fils (pro {n} · perso {n})
🚨 ALERTES    {n} : {outil → issue}
📅 DATES      {la plus proche, < 30 j}
🗂️ PROJETS    {projet : n lignes · …} · rien cette semaine : {…}
➕ INCONNUS   {n classés · n laissés}
🗑️ CORBEILLE  {n fils perso | non}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Ce qui ne se fait jamais
- Cliquer un lien d'une newsletter, se désabonner, envoyer, étiqueter, supprimer définitivement.
- Mettre à la corbeille un fil hors de la liste figée du digest, ou sans le « oui » de l'utilisateur.
- Éditer `config/veille.yml`, `etat.json` ou un digest à la main pour faire passer `done veille`.
- Corriger une alerte ici : elle se traite dans le dépôt de son produit.
