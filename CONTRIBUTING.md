# Contribuer à neoclast-solo

Merci de t'y intéresser. Solo est en **bêta** : voici ce qui est ouvert aujourd'hui.

## Les signalements : bienvenus

Un problème, une phrase de l'assistant qui t'a perdu, une idée : ouvre une **issue** sur ce dépôt, en trois lignes.

- **Ce que je faisais** : la commande ou la demande, et sur quelle machine (Mac, Claude Code ou Codex).
- **Ce qui s'est passé** : le message exact si tu l'as.
- **Ce que j'attendais.**

Ne colle jamais un mot de passe, une clé, ni le contenu de ton courrier ou de tes fiches. Sans compte GitHub :
contact@neoclast.com. Dans solo, `/problem` prépare ce rapport avec toi.

## Les pull requests : le chemin

Ce dépôt est **publié depuis un atelier** : chaque publication remplace son contenu. Une modification fusionnée ici
y revient donc par un seul chemin, le même pour chaque personne qui a le droit d'écrire sur ce dépôt (où travailler
sur ton ordinateur et comment rester à jour de chaque version : `ATELIER.md`, dans neoclast-atelier) :

1. **Une branche, un sujet.** Pars de la dernière version de `main`.
2. **Essaie ta branche comme une utilisatrice.** Demande à ton assistant « installe un assistant d'essai à côté de mon
   clone de solo » : il le crée dans `neoclast-atelier/essai-<sujet>/`, sans module, jamais dans ton assistant de tous
   les jours. L'assistant d'essai lit ses commandes dans ton clone : il suit la branche sur laquelle le clone se trouve.
   Joue la même tâche sur `main`, puis sur ta branche. Le skill « essai » de l'atelier fait tout cela pour toi, et
   joint les résultats au commit essayé (`ATELIER.md` § 11, dans neoclast-atelier).
3. **Une pull request** avec le modèle commun rempli (`.github/pull_request_template.md`) : la version de départ, ce
   qui change, l'essai avant et après.
4. **Les vérifications communes** tournent sur GitHub, identiques pour tous (job `verifications`) : les noms privés
   (aucun ne doit apparaître), les étiquettes `design` et `socle commun`, la branche à jour de `main` (un
   avertissement), et la suite des tests du moteur.
5. **Vertes, tu fusionnes toi-même**, par **« Create a merge commit »**. Avant : ramène la dernière version dans ta
   branche et rejoue ton essai. Aucune approbation n'est obligatoire ; sur le design, l'avis de la référente design se
   demande.
6. **La fusion est reprise dans la source** avant la version suivante. Un passage changé des deux côtés, une
   vérification rouge, ou une branche qui n'avait pas la dernière version de `main` : la reprise s'arrête, le
   mainteneur tranche.
7. **À la publication, un compte rendu** est posté sur ta pull request : pris à l'identique, ou le compromis et
   pourquoi, et le délai entre ta fusion et la publication.

**Le socle commun** (`socle_commun/`) vient de neoclast-product-builder-ia et serait remplacé au prochain assemblage : une
modification de ces fichiers se propose sur neoclast-product-builder-ia, jamais ici (la reprise la refuse).

Rien ne s'écrit à la main sur `main`, ni en ligne sur GitHub : une retouche directe bloque la publication suivante
tant qu'elle n'est pas reprise dans la source.

**Sans droit d'écriture** (depuis un fork) : ouvre une issue d'abord. Une pull request depuis un fork ne reçoit pas la
liste des noms privés : ses vérifications restent rouges. Retenue, elle est reprise dans une branche de ce dépôt par
un mainteneur, qui suit le chemin ci-dessus.

## Licence

En contribuant, tu acceptes que ta contribution soit sous la licence du dépôt (MIT, `LICENSE`). Les noms ne sont pas
libres : `TRADEMARK.md`.
