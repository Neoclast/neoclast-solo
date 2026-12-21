---
description: "Des vidéos courtes pour tes réseaux, du sujet au MP4, même si tu n'en as jamais fait : un sujet tiré de ce que tu as déjà publié ou de tes offres, un script de 15 secondes découpé en scènes (l'accroche d'abord), les outils choisis sur une carte comparée — la première vidéo sans compte ni dépense — et une leçon à chaque vidéo. Ne publie jamais."
argument-hint: "[vide = tes vidéos · nouvelle · <slug> pour reprendre]"
---

# Commande : /video

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. La loi est `config/video.yml` ;
> chaque vidéo vit dans `videos/<slug>/` (la fiche `video.md`, le script `manifest.json`). L'agent est `clap`.

## Le déroulé
1. **Où on en est** : `python3 scripts/<cli>.py video` — les vidéos par état. Une vidéo en cours se reprend (geste 3
   ou 4), on n'en ouvre pas une autre par-dessus sans le dire.
2. **Le sujet** : `clap` lit `video brief` et propose trois sujets (source, accroche, pourquoi ça tient en 15 s).
   L'utilisateur en choisit un → `video nouvelle <slug> --titre "…" --canal <canal> --source <fichier>`.
3. **Les outils** : la skill `outillage` — `outils liste --pour video`. L'utilisateur choisit selon son intention ;
   au niveau découverte, la reco est ce qui est local et gratuit, sans compte — et cette voie reste ouverte à tous les
   niveaux (voix du système ou ta propre voix, rendu sur la machine) : un service externe n'est jamais obligatoire.
4. **Le script** : `clap` écrit `videos/<slug>/manifest.json`, `video valider <slug>` doit répondre ✅, puis il le
   montre scène par scène avec la leçon de chaque choix. Sur la validation de l'utilisateur seulement :
   `video --issues f.yml` avec `script_valide` (format : `video --aide-issues`).
4 bis. **La voix** (niveau `guide` seulement) : la carte `outils choisir voix`, puis
   `video voix <slug> --fournisseur systeme|enregistrement|elevenlabs [--fichier ton-enregistrement]`. La voix doit tenir
   dans la vidéo (`video valider` le dit, sinon allonger les scènes) ; un fournisseur qui donne l'horodatage
   (ElevenLabs) ajoute les sous-titres mot à mot. Un service externe : sa fiche relevée par la veille, puis
   `video voix <slug> --fournisseur elevenlabs` rend **le coût estimé et ce qui part chez lui** (le texte, où c'est
   hébergé, conservé, s'il entraîne ses modèles) sans rien envoyer ; sur l'accord de l'utilisateur sur ce montant :
   la même commande avec `--accord <montant>`. La clé dans `.env.local` à la racine de l'instance (ignoré par git, `chmod 600`) ou dans l'environnement (Doppler en option), jamais dans une fiche ni dans `config/` (`outils compte ouvrir`). Cloner sa voix confie un
   échantillon vocal au fournisseur ; la voix d'un tiers, seulement avec son accord écrit. Chaque voix se mesure seule.
4 ter. **Les visuels** (niveau `autonome` seulement) : `clap` ajoute un `visuel: {prompt: "…"}` aux scènes qui le méritent
   (ce que l'image montre, sans texte dans l'image), puis `video visuels <slug>` donne **le coût estimé** (images ×
   prix relevé, avec sa date) et ce qui part chez le fournisseur, et ne génère rien. Sur l'accord de l'utilisateur sur
   ce montant seulement : `video visuels <slug> --accord <montant>` — refusé si l'estimation a changé depuis (la
   redire). La clé `FAL_KEY` dans `.env.local` à la racine de l'instance (ignoré par git, `chmod 600`) ou dans l'environnement (Doppler en option), jamais dans une fiche ni dans `config/`. Un coût inconnu se relève d'abord par la veille.
5. **Le rendu** : `python3 scripts/<cli>.py video rendu <slug>`. La première fois, il refuse et dit ce qu'il faut
   télécharger (Remotion et un navigateur sans interface, quelques centaines de Mo, dans `rendu-video/`) : l'annoncer
   à l'utilisateur, et sur son accord seulement relancer avec `--installer`. Sans Node.js 20.19 ou plus, dire où
   l'installer (nodejs.org, version LTS) et s'arrêter là. Le MP4 est `videos/<slug>/video.mp4` : l'utilisateur le regarde.
6. **La leçon** (l'initiation) : la première vidéo a ouvert la formation « vidéo » (`formations/video/`, niveau
   découverte), dont elle est l'exercice. `clap` pose cinq questions sans notes sur ce que la vidéo a demandé (pourquoi
   l'accroche d'abord, pourquoi des scènes courtes…), puis `formation seance video --type exercice --score <sur 100>
   --acquis "…" [--a-revoir "…"]`, et une ligne « Ce que j'ai appris » dans la fiche de la vidéo. **Monter de niveau** :
   `video niveau` dit ce qui manque ; sur la décision de l'utilisateur, `video niveau guide` (puis `autonome`), refusé
   sans une séance notée 60/100 ou plus et une vidéo rendue au niveau actuel. Les vidéos suivantes prennent ce niveau.
7. **La fin vérifiée** : `python3 scripts/<cli>.py done video` (refuse une fiche fausse, un script validé dont le
   manifest ne passe plus, une vidéo rendue sans son MP4 ; un brouillon sans script est une réserve), puis
   `done formation` si une séance a été notée.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Après la publication
Quand l'utilisateur a publié **lui-même**, il donne la date et le lien : `video --issues` avec `publiee`. Rien d'autre
ne passe une vidéo à « publiée ».
- **La performance** : deux jours après, puis chaque semaine, l'utilisateur relève sur la plateforme les vues, la
  rétention (% vu en moyenne) et les commentaires → `video --issues` avec `mesure`. `video perf` rend le tableau, les
  séries, et l'accroche qui retient le mieux : `clap` en tire **une** leçon pour la vidéo suivante. Jamais un chiffre
  que l'utilisateur n'a pas relevé.
- **Les séries** (niveau `autonome`) : une vidéo qui a marché devient un modèle —
  `video serie <nom> --modele <slug> --titres "…" "…"` reprend son rythme (rôles, durées, format, couleurs) pour chaque
  sujet ; `clap` écrit le texte de chacune.

## Garde-fous
- **Ne publie jamais**, ne programme rien, n'ouvre aucun compte : l'utilisateur publie.
- Un outil externe ne sert qu'après sa carte (`/outillage`) ; une clé d'API vit dans `.env.local` à la racine de l'instance (ignoré par git, `chmod 600`) ou dans l'environnement (Doppler en option), jamais dans une fiche ni dans `config/`.
- Aucun tiers identifiable (nom, visage, voix) dans un script ou un prompt sans son accord ; aucune donnée d'un tiers
  envoyée à un fournisseur.
- Le script part d'une preuve vécue ; aucun client nommé, aucun chiffre inventé.
