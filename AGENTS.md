# neoclast-solo — le moteur

Ce dossier est le **moteur** d'un assistant personnel (neoclast-solo), pas un assistant : il ne porte aucune donnée.
Sous Codex, une commande `/nom` se lance par `$nom`, et un outil propre à Claude Code nommé par une commande se traduit
par `socle/EQUIVALENCES-codex.md`.

- **Créer un assistant** : `$installer <dossier>` — le questionnaire (une question à la fois), puis `solo init`, qui
  pose l'instance dans un dossier à part (jamais dans le moteur). Rien n'est envoyé, aucun compte n'est créé.
- **Vérifier le moteur** : `python3 scripts/solo.py doctor`.
- Le moteur ne s'édite pas pour un utilisateur : ses noms vivent dans l'instance (`config/instance.yml`).
- Chaque fin de réponse suit `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md` (qui a la main, options en keycaps
  `1️⃣ 2️⃣`, une `💡 Reco`) ; pendant le questionnaire de `$installer`, le cadre de chaque question en tient lieu.
