---
description: "La porte unique de la prospection. Sans argument : la recherche du jour, un côté puis l'autre (les offres, puis les organismes), et une seule carte à cocher. Avec une annonce ou un message : une opportunité, de l'entrée à la fin vérifiée (offre ou client qui écrit). Tri par le skill scoring, « j'y vais » avant tout dossier, Atout monte le dossier jusqu'au bouton que l'utilisateur clique. Fini quand il y a une fiche, une réponse et une prochaine action datée."
argument-hint: "[vide = la recherche du jour] · j'y vais <numéro ou lettre> · organismes [idees|chercher|ecrire|relances|bilan] · <url, texte de l'annonce ou du message client, ou chemin de fiche> · realisations"
---

# Commande : /opportunity

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> **Phase 5 de la migration** (spec `migration/05-opportunite.md`, validée par l'utilisateur le 30/10/2026 : « 1 » = A sur Q1
> à Q5). Contrat : **une fiche, une réponse, une prochaine action
> datée**, vérifié par `solo done opportunite <fiche>`.
> **Pourquoi « trier d'abord » (11/09/2026)** : une heure perdue sur une offre choisie sur son titre, suspendue
> et hors profil. **Pourquoi « j'y vais » avant tout dossier (18/09)** : 2 dossiers complets sur 2 abandonnés après coup.

## Ce qui fait foi (rien n'est recopié ici)
- **Le tri** : skill `scoring` (`.claude/skills/scoring/SKILL.md`), qui lit `00-boussole/criteres.md` ; la carte :
  `00-boussole/fiche-offre.md` (absentes : `python3 scripts/solo.py criteres` les pose, P3 du 02/12).
- **Le dossier** : agent `atout` (annonce archivée, Adéquation v2, réalisations, formulaire dans Chrome jusqu'au bouton
  exclu, **le CV déposé par lui** — jamais demandé à l'utilisateur ; les pièges de chaque plateforme touchée,
  `config/pieges/<plateforme>.md`, chargés à la demande).
- **Les fiches** : la CLI seule (`python3 scripts/solo.py fiche new|set`), jamais un frontmatter tapé.

## `organismes` : le vivier et les candidatures ouvertes
`/opportunity organismes …` (jusqu'au 21/12/2026 la commande `/create-opportunities`) : suivre
`.claude/skills/prospecting/organismes.md`, rien d'autre de cette page.

## Sans argument : la recherche du jour (mode économe)
Décision de l'utilisateur fondateur (21/12/2026) : une seule porte pour chercher des clients, des missions ou un emploi.
**Un seul agent à la fois, un côté puis l'autre, jamais deux en parallèle** ; la collecte est faite par script, sans IA ;
un seul tri, une seule grille (skill `scoring`) ; **un côté sans cible ne part pas**, et on le dit en une ligne.
1. **Le côté « répondre »** (offres, missions, emploi) — seulement si `config/jobs.yml` existe : suivre
   `.claude/skills/prospecting/recherche-offres.md` (script, `radar` en mode recherche, l'essai à blanc du geste 4).
   Les récapitulatifs « à lire connecté » de son geste 2 ne se jouent pas ici : ils se disent sous la carte, avec les
   alertes au format inconnu. Aussitôt l'essai à blanc fait, lance `python3 scripts/solo.py pistes` (le point 3).
   **L'inscription réelle (`--apply`) attend son oui tant que cette carte affiche 🔒** (ses trois premières
   fois) : on continue alors sans `--apply` ni `done jobs`, et la carte le dit. Sans 🔒 : `--apply`, puis `done jobs` ;
   un `done jobs` en échec se dit dans la carte, résumé en trois lignes au plus, et n'empêche pas la suite.
2. **Le côté « aller vers »** (clients, organismes) — seulement s'il a dit ce qu'il propose
   (`40-catalogue/intervention.md`). **Aucune recherche nouvelle ici, rien de rédigé** : chercher des organismes reste
   à `/opportunity organismes`. Ses pistes du jour sont choisies par le script du point 3, jamais par toi.
3. **Une seule carte, deux blocs** : `python3 scripts/solo.py pistes` la calcule, la garde
   (`journal/veille-offres/carte-du-jour.json`) et l'affiche — les **offres** avec leurs numéros (ceux de
   `journal/veille-offres/selection.md`), les **organismes** en lettres (à contacter, une phrase vraie, pas encore de
   candidature préparée ; sa zone d'abord, puis la fiche la plus ancienne ; `par_jour` au plus). Tu rends :
   - le bloc **offres** en tableau, numéros du script gardés — colonnes N° · Offre · Publiée · Note · Ce qui coince ;
     une annonce jamais lue s'écrit « non notée » en Note et « annonce non lue » dans ce qui coince ;
   - le bloc **organismes** tel que le script l'écrit, avec sa ligne ✉️ s'il y en a une ; ils ne sont pas notés ;
   - dessous, deux lignes au plus : où en est l'inscription des offres, et ce qui reste à voir (récapitulatifs non
     lus, alertes au format inconnu). La ligne « (pour toi, pas pour lui) » du script ne se montre pas.
   Il coche. Aucun dossier, aucun message rédigé avant son « j'y vais ».
Aucun des deux côtés n'a de cible : ne rien lancer, dire ce qui manque et proposer de le poser (sa recherche : question 5
de l'installation ; son offre : `/opportunity organismes idees`).
Fermeture : un seul bloc Sherpa en forme longue pour la porte entière (§ 3 du contrat
`socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`) — 1️⃣ j'y vais {numéro ou lettre de la reco : un GO lu et
marqué ⚡ d'abord, sinon un GO, sinon l'organisme A ; jamais une offre que `radar` déconseille} · 2️⃣ une autre piste · 3️⃣ rien aujourd'hui · et, si 🔒, « oui, inscris les offres ».

### Le mode rapide (seulement si `python3 scripts/solo.py mode` répond « rapide », et jamais sous Codex)
Le mode rapide, c'est **un agent par domaine, en fond** : il se joue le matin (`/morning-routine`, « Le matin en
fond »), où la prospection est un domaine parmi d'autres. Jamais posé à l'installation, activé à sa demande.
Dans cette porte lancée seule, il ne change qu'une chose ; tout ce qui précède reste vrai — la collecte par script, un
seul tri, une seule carte, rien de rédigé avant son « j'y vais », un côté sans cible ne part pas :
- **Deux sub-agents lancés dans le même message** (en parallèle), chacun seulement si son côté a une cible :
  `radar` en mode recherche (les gestes 1 à 4 de `recherche-offres.md`) ; `passeur` qui **cherche de nouveaux
  organismes** (`.claude/skills/prospecting/organismes.md`, mode `chercher`, son segment le moins fourni, dans le
  rythme de son réglage) — en économe ce côté ne cherche rien. Tu attends les deux, puis tu lances
  `python3 scripts/solo.py pistes` : la carte reste unique et calculée. Une seule mesure (21/12) : peu de temps
  gagné, nettement plus de consommation — dis-le-lui ainsi, sans chiffre, avant de l'activer pour cela seul.
- **Jamais un sub-agent par piste retenue** (« j'y vais 1, 3 et B ») : les dossiers et les candidatures se préparent
  l'un après l'autre, par le même agent. Mesuré le 21/12 sur trois candidatures ouvertes : en parallèle, aucun gain de
  temps et bien plus de consommation, chaque agent relisant sa voix et ses règles.
Un sub-agent qui échoue ne bloque pas l'autre : tu le dis en une ligne dans la carte, et ce côté se rejoue en
économe. Dis en tête de la carte : « mode rapide ».

**`/opportunity j'y vais <numéro ou lettre>`** : `python3 scripts/solo.py pistes jy-vais <numéro ou lettre>` dit quoi faire.
Un **numéro** = une offre (`jobs jy-vais <n>`, puis le déroulé ci-dessous au temps 3 ; une annonce jamais lue se lit
d'abord). Une **lettre** = un organisme de la carte du jour : sa candidature ouverte, et elle seule, en brouillon, que
l'utilisateur envoie. Une lettre d'un autre jour est refusée : on relance `pistes`.

## Avec une annonce ou un message : le déroulé — six temps
1. **Entrée** — une URL ou une annonce collée (offre), un **chemin venu de la recherche du jour** (`solo jobs jy-vais N` : le tri
   est fait, organisation et opportunité existent, on reprend au temps 3), ou le **message d'un client** (un mail, une
   mise en relation : Q1 A, posture `entrepreneur`, source `inbound` ou `reseau`).
2. **Tri** — skill `scoring` : GO / PASSE / À DISCUTER, carte « j'y vais ? ». PASSE = une ligne dans
   `journal/veille-offres/vues.md`, fin. GO : l'annonce est archivée mot pour mot dans `journal/veille-offres/annonces/`,
   puis **on attend le « j'y vais »** de l'utilisateur.
3. **« J'y vais »** — `atout` : organisation (si absente), opportunité (étape d'avant candidature selon la posture),
   annonce déplacée dans `annexes/<opportunité>/annonce.md`, action `ACT-POST-<SLUG>-<AAAAMMJJ>` datée, tableau
   `## Adéquation` (`fiche set --ajout`), dont la colonne preuve part du **pitch** : `python3 scripts/solo.py
   promoter pour moi recruteur-rh --type candidature --occasion <annonce>` (`client-dirigeant` pour un client) ;
   absent ou ⚠️ à relire → sources habituelles et la ligne `consigne`, jamais une preuve changée comme validée.
   Un client : organisation, opportunité (`etape=lead` ou `qualifie`), action datée ; ni annonce ni Adéquation.
4. **Dossier** — `atout` : 1 à 3 réalisations de `10-<prénom>/assets/realisations/`, la matière sourcée dans
   `annexes/<opportunité>/materiaux-reponses.md`, le formulaire rempli dans Chrome et relu, **jusqu'au bouton exclu**.
5. **Réponse** — l'échange relié à l'opportunité : `candidature` (offre) ou `proposition` (client), en `brouillon`
   (`fiche new echange … opportunite="[[…]]" --corps`), lint pour un e-mail ; **l'utilisateur clique et envoie**, son « envoyé »
   appelle **`/sent`**. S'il diffère sa réponse (Q4 A) :
   `python3 scripts/solo.py opportunite differer <fiche> --raison "<ses mots>"` — la relance la rappellera.
   **L'offre ne prend plus de candidatures** (C-084 B) : `python3 scripts/solo.py opportunite fermee <fiche> --raison
   "<ce que dit la page>"` — l'étape se clôt (perdu, ou refusée côté emploi), plus rien n'est attendu (ni annonce, ni
   réponse) ; l'action liée se ferme, l'organisme reste au vivier.
6. **Fin** — `python3 scripts/solo.py done opportunite <fiche>` : code 0 obligatoire. Il refuse une opportunité sans
   action vivante ni échéance, une offre sans `annonce.md` ou sans Adéquation, une fiche sans réponse (échange relié ou
   « réponse différée »), un brouillon e-mail au lint en échec. Puis `solo index`.

Après l'envoi : `/rendez-vous entretien liste`, et `/rendez-vous entretien <organisation>` dès qu'un recruteur ou un client propose un échange.

**`/opportunity realisations`** : l'état de la bibliothèque `10-<prénom>/assets/realisations/` (publié, en attente,
captures à produire).

## Ce qui ne se fait jamais
- Cliquer « Postuler », « Envoyer », « Publier » ou « Sauvegarder » : c'est l'utilisateur.
- Inventer un chiffre, une date, un niveau de compétence ; montrer un nom de client, ou ce que les règles
  de publication de `10-<prénom>/assets/realisations/README.md` interdisent.
- Rédiger avant le verdict du tri ; créer une fiche d'opportunité avant le « j'y vais » (une fiche d'organisme trouvée par
  `passeur` n'est pas une candidature : elle se crée à la recherche).
- Éditer un frontmatter à la main, saisir `statut=` sur une opportunité, éditer `_vues/`.
- Écrire une « réponse différée » sans la raison de l'utilisateur.

## Quand la proposer
Dès que l'utilisateur colle une annonce, dit « on postule », « regarde cette mission », qu'un client lui écrit, ou qu'une offre
arrive par `/inbox`, ou qu'il dit « cherche-moi du travail », « quoi de neuf dans les offres ». Une ligne : `/opportunity` + ce qu'elle produit + l'agent réveillé (Atout, avec Plume,
Vitra ou Dix au besoin).
