---
description: "Tout ce qui sert un objectif (job, clients, offre) : CV, plateformes et supports vérifiés contre l'ADN par script, la carte d'abord, une décision par ligne (valider · modifier · rien), exécution jusqu'au bout selon le mode choisi, preuves écrites par la CLI, fin vérifiée. Ne publie et n'envoie jamais."
argument-hint: "<objectif> (job · clients · offre ; vide = la liste des objectifs)"
---

# Commande : /aligner

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Module `alignement` (`modules.yml`).
> Fini quand **chaque élément de l'objectif est aligné, gelé, ou tranché avec sa preuve** (`solo done aligner`, code 0).

## Ce qui fait foi (rien n'est recopié ici)
- **Le registre** : `config/objectifs.yml` — pour chaque objectif, son discours, les sources de l'ADN qu'il suit et ses
  éléments (CV, plateformes, supports), avec leur source texte, leur PDF, leur lien, leur angle, leur registre, leurs
  CV déposés et leur gel éventuel. Modèle commenté : `templates/config/objectifs.yml` du moteur.
- **Les revues** : `suivi/alignement.json`, écrit par `solo aligner --issues` seulement.
- **L'ADN et le discours** : les fichiers que le registre nomme. Une proposition qui touche l'ADN passe par **Vera**,
  jamais d'écriture dans le manifeste sans le GO de l'utilisateur.

## Le déroulé — cinq gestes
1. `python3 scripts/<cli>.py aligner <objectif>` : la carte calculée (✅ aligné · ⚠️ à revoir · 🆕 jamais aligné ·
   🔨 décidé sans preuve · ⏸ gelé · ⛔ source introuvable), avec le pourquoi de chaque état (ADN, discours ou source
   modifiés depuis la revue, PDF plus ancien que sa source, CV en ligne plus ancien que le PDF). Écrit
   `_vues/alignement-<objectif>.md`.
2. **La carte présentée à l'utilisateur**, par lots de 8 au plus : `élément · état · ce qui change en une ligne ·
   pourquoi (règle ou date de l'ADN)`. La colonne « ce qui change » est écrite par la session **après lecture de la
   source** (le texte de l'élément, le discours, l'ADN ; pour un CV, l'angle demandé), jamais devinée depuis le titre.
   Un élément ✅ ou ⏸ tient en une ligne sans proposition. Un élément 🆕 au premier passage : lire, puis proposer
   `valider` (il est juste tel quel, preuve = relu) ou `modifier`.
   Premier passage sur un objectif vide : la session propose les éléments qu'elle trouve (fichiers de l'instance,
   documents du Drive en lecture seule) ; l'utilisateur coche, la session les ajoute au registre sur son accord.
3. **L'utilisateur tranche par ligne** : `valider` · `modifier <consigne>` · `rien <raison>`, puis choisit le **mode** :
   - **A. carte blanche jusqu'au bout** : la session modifie, enregistre et relit en ligne ;
   - **B. la session prépare tout, l'utilisateur clique chaque « Enregistrer »**.
   Les décisions sont écrites tout de suite (`--issues`, sans preuve : état 🔨), pour qu'un clear ne les perde pas.
4. **Exécution**, élément par élément, dans cet ordre, chacun avec sa preuve :
   sources texte (Edit) → documents modifiables (Chrome ; dans un Google Doc, « Rechercher et remplacer » seulement,
   jamais tout sélectionner) → PDF (export, nombre de pages relu) → plateformes (import, CV par défaut, anciens
   supprimés seulement si l'utilisateur l'a validé) → relecture en ligne après rechargement.
   Agents : **dix** sur chaque CV touché, **vitra** sur un support visuel, **greffier** sur toute retouche de
   l'utilisateur. Un élément `acces: geste` : la session dit le geste exact, l'utilisateur le fait, puis la preuve.
   **Avant de commencer, la session annonce d'un bloc les gestes de l'utilisateur** (mesuré le 10/11/2026 : trois
   découverts en route) : chaque plateforme dont la session a expiré (identifiant à saisir : jamais par la session),
   chaque import de fichier (le bouton « Parcourir » ouvre la fenêtre du système, hors de portée de Chrome), chaque
   site que l'extension n'a pas le droit de lire, chaque suppression que le contrôle d'autorisations refuse. Elle ouvre
   un onglet par plateforme sur la bonne page, l'utilisateur fait ses gestes pendant qu'elle avance sur le reste, puis
   elle relit en ligne. Un geste fait mais illisible pour la session s'écrit « sur sa parole » dans la preuve.
   Puis le même fichier d'issues, avec la `preuve` de chaque ligne exécutée et `cv_depose` pour chaque plateforme où
   un CV a été importé (`solo aligner --aide-issues`) :
   `python3 scripts/<cli>.py aligner <objectif> --issues journal/actions/aligner-<objectif>-issues.yml`.
   Un refus n'écrit rien : on corrige l'entrée et on rejoue.
5. `python3 scripts/<cli>.py done aligner <objectif>` : code 0 obligatoire avant de rendre l'écran. Chaque objectif se
   ferme à son rythme (en ouvrir un nouveau ne rouvre pas celui qui est fini) ; sans objectif, tous sont contrôlés.

## L'écran (8 lignes au plus)
```
🧭 ALIGNER — {objectif} · {date}
📋 CARTE     {n} éléments · ✅ {a} · ⚠️ {r} · 🆕 {j} · ⏸ {g}
✍️ TRANCHÉS  valider {v} · modifier {m} · rien {x}
🔨 EXÉCUTÉS  {e} avec preuve · mode {A|B}
👆 À TOI     {gestes restants : connexion, fichier, Enregistrer en mode B}
💡 Reco : {l'élément le plus visible d'abord}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Ce qui ne se fait jamais
- Publier, envoyer, créer un compte, saisir un mot de passe : l'utilisateur seul.
- Modifier un élément gelé, ou l'ADN sans GO.
- Supprimer un fichier ou un ancien CV que l'utilisateur n'a pas validé.
- Éditer `suivi/alignement.json` ou la vue à la main pour faire passer `done aligner`, ou écrire une preuve sans
  l'avoir constatée.
