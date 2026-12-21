---
description: "Le calendrier de la semaine, par projet (buzz) : d'abord les chantiers de contenu qui débloquent des opportunités, puis 1 à 3 posts LinkedIn et 3 à 5 posts ou un fil sur X, chacun avec sa preuve vécue ; relevé par script, une réponse de l'utilisateur écrite par la CLI, fin vérifiée. Et la boucle de retour (`retours`) : ce que chaque publication a donné, relevé sans jamais deviner, une décision par publication, reliée à l'OKR. Ne publie jamais."
argument-hint: "[vide = la semaine visée : la suivante à partir du vendredi | x = la préparation du compte X | retour (ou retours) = le relevé et ce qui est dû]"
---

# Commande : /editorial

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> **Phase 5 de la migration** (spec `migration/05-editorial.md`, validée par l'utilisateur le 31/10/2026 : « 1 » = A sur
> Q1-Q5). Fini quand il y a **un calendrier de la semaine** : chaque chantier qui débloque une action bloquée a son jour
> (ou un report avec sa raison), 1 à 3 publications nomment un brouillon existant, aucun créneau passé n'est sans issue.
> Le **vendredi**, juste après `/weekly-routine`, pour la semaine qui vient ; `/morning-routine` montre ensuite le créneau du jour.
> Cible : moins de 20k tokens, un seul passage de jugement.
> **Depuis le 03/11/2026** (équipe média) : le calendrier se lit **par projet**, sur **les canaux que nomme sa stratégie** (`canaux:` d'une stratégie active, ouverts le 09/12/2026 : un réseau, une newsletter, un blog…), et c'est **buzz**
> (`.claude/agents/buzz.md`) qui le propose au geste 2 ; le mode `/editorial x` prépare le compte X.

## Ce qui fait foi (rien n'est recopié ici)
- **Ce qui débloque** : `suivi/etat.json` — une action ouverte dont dépend une action `bloquee` (décision du 24/10 :
  « le contenu débloque les opportunités »). Le contenu qui rapporte passe avant le contenu qui fait rayonner.
- **Les contenus** : `60-strategie/contenus/brouillons/` et `publies/`, frontmatter `type: contenu` (schéma
  `schema/contenu.yml` (celui de l'instance prime, sinon celui du moteur) : `canal`, un nom court que sa stratégie nomme — jamais une liste du moteur —, `compte` pour la voix sur ce réseau, `projet`), écrit par la CLI seulement. Un canal neuf entre d'abord dans les `canaux:` de la stratégie, sur son oui ; un contenu sur un canal qu'aucune stratégie active ne nomme est refusé au rangement et signalé par `check`. `idees.md` reste la
  liste des angles ; `60-strategie/contenus/x/` porte le lancement du compte X et ses fils.
- **Le discours** : `60-strategie/discours/medias.md` (les règles du discours médias : un post est du discours médias,
  pas une candidature ni une prospection).
- **Les preuves vécues** : `git log` des dépôts de `config/editorial.yml` (lecture seule), épics livrés ou vérifiés.
- **La voix** : `10-<prénom>/plume/ton-de-voix.md`, 2-3 exemples de `10-<prénom>/plume/exemples/`, le test de l'oral ; un brouillon
  nouveau ou réécrit passe par `plume`, et ce que l'utilisateur réécrit par le `greffier`.

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py editorial` : chantiers qui débloquent, contenus par statut, créneaux passés, preuves
   de la semaine.
2. **Proposer le calendrier, par projet** (**buzz**) : les chantiers qui débloquent d'abord (un jour chacun, ce qu'ils
   débloquent), puis, projet par projet (la priorité du moment de `60-strategie/discours/medias.md` en tête), 1 à 3 posts LinkedIn et 3 à 5 posts ou un fil sur X,
   chacun un brouillon existant avec sa preuve vécue. Un angle sans brouillon → buzz écrit le brouillon dans la
   séance (`plume` pour un texte qui part par mail), jamais « un post à trouver » au calendrier.
3. **L'utilisateur répond une fois** : calendrier ok ou corrigé ; pour chaque créneau passé, `publie` (date et lien donnés par
   lui) · `reporte <date>` · `abandonne <raison>` ; `retire <raison>` pour un post planifié qui repasse en brouillon, sans créneau (section
   `retraits:`) ; au premier tour, ce qui est déjà sorti parmi les brouillons.
4. Le fichier (`solo editorial --aide-issues`) dans `journal/editorial/issues.yml`, puis
   `python3 scripts/solo.py editorial --issues journal/editorial/issues.yml` (un refus n'écrit rien).
5. `python3 scripts/solo.py done editorial` : code 0 obligatoire avant de rendre l'écran.

**Une stratégie qui publie pose sa boucle de retour, d'office** (09/12, C-034 : « tu devrais être censé comprendre que
ces posts vont apporter des statistiques ») : dès qu'un calendrier ou une stratégie prévoit de publier, dis-le en une
ligne — les publications rangées ici (avec leur lien) se relèvent avec `/editorial retour` (vues, réactions, commentaires, ce
que le canal offre), au rythme qu'il choisit une fois (chaque jour, chaque semaine, à sa demande) et par la voie
gardée de chaque canal (API ou MCP · export · navigateur · copie, dans cet ordre) : pose-les dans le même tour
(`/editorial retour`, § Poser la boucle) ; la section « mesurer » d'une stratégie renvoie à `/editorial retour`, jamais « les
réactions ne se comptent que si tu les donnes ». Un réseau qui porte plusieurs voix (son profil, la page d'une
marque) : chaque contenu dit la sienne, `compte: <nom court>` au rangement (`arriere`, `issues`).

## Le mode `x` : la préparation du compte X
Quand `x` est l'un des canaux de sa stratégie ; sinon, Buzz propose d'abord de l'y ajouter, sur son oui.
Buzz prépare tout jusqu'au bouton dans `60-strategie/contenus/x/lancement.md` : nom d'affichage, identifiant proposé,
bio (160 caractères, sa voix), lien, visuel à fournir par l'utilisateur, post épinglé, 10 premiers posts dont un fil de
présentation, 20 comptes à suivre (segments de `config/medias.yml`, vérifiés sur leur page publique). **L'utilisateur crée le
compte, vérifie l'identifiant, pose le visuel et publie** (`🔧 compte`). Suivi : `ACT-MEDIA-COMPTE-X`.

## L'écran de fin (6 lignes au plus)
```
🗓️ ÉDITORIAL — semaine {AAAA-Sww}
🔓 DÉBLOQUE   {jour : chantier → ce qu'il débloque · …}
📅 {canal}    {jour : projet · contenu · …}      ← une ligne par canal qui a un créneau cette semaine (au-delà de trois, les autres sur une seule)
⏰ PASSÉS     {publié · reporté · abandonné, ou aucun}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Garde-fous de contenu (inchangés, `CLAUDE.md`)
AI Product Builder, jamais « développeur from scratch » · les garde-fous de discrétion de l'instance (`CLAUDE.md`) · pas de
« Claude Code » en accroche · jamais « formation IA » (on dit : accompagner) · jamais « disponible / je cherche /
urgent » · ses chiffres oui, noms de clients non · les canaux de sa stratégie, rien d'autre (un compte neuf est préparé par buzz, créé par lui) · « équipe », jamais « collaborateurs » · le discours médias (`60-strategie/discours/medias.md`),
pas le commercial : aucun prix dans un post.

## La garde (lot 2 de la boussole, sécurisée le 29/11/2026)
`/editorial` refuse de planifier un post sans `projet:` connu (ou `moi`), et un post qui dit « j'ai… » sur une simple
intention (garde de Promoter). Le relevé les montre en `🛡️ GARDE` ; `done editorial` rejoue la garde sur chaque post
planifié (un post réécrit après planification bloque, ligne `GARDE`), et un report de créneau la repasse aussi.

## Ce qui ne se fait jamais
- Publier, programmer une publication sur un canal, créer ou suivre un compte, ou écrire une date de publication que l'utilisateur
  n'a pas donnée.
- Inventer une preuve vécue : elle vient d'un commit, d'un épic, d'une mission que l'utilisateur cite.
- Éditer un frontmatter de contenu ou le calendrier à la main pour faire passer `done editorial`.

## La boucle de retour : `/editorial retour`

Le texte entier de la boucle de retour des publications, gardé tel quel : elle se pose ici, avec le calendrier qui publie, et se relance à son rythme.

> **C-034 (09/12/2026)** — l'utilisateur fondateur : « ces différentes statistiques, le nombre de vues, le nombre de
> commentaires, le nombre de likes […] vont devoir être aussi analysées […] une commande quotidienne ou hebdomadaire,
> du moins quand je le souhaite » ; « peu importe les outils ». Posée d'office dès qu'une stratégie prévoit de
> publier (le calendrier ci-dessus, une stratégie rattachée à un OKR, un canevas dont l'OKR se joue en publiant) ; relancée
> selon son rythme (le matin, `/weekly-routine`, ou à sa demande) et avant chaque revue de sprint d'un OKR qui publie. Fini
> quand chaque publication due a son relevé (ou son « illisible », dit) et sa décision.

### Ce qui fait foi (rien n'est recopié ici)
- **Les publications** : celles que `/editorial` a rangées (`60-strategie/contenus/publies/`, statut `publie`, avec
  leur `lien`) — une seule liste ; le canal se lit dans leur frontmatter (`canal`), sinon dans l'adresse, suivi de la
  voix quand le réseau en porte plusieurs (`compte` : son profil, la page d'une marque) → `linkedin/marque`. Une voie
  ne se pose que sur un canal que ses contenus nomment (brouillons compris) : jamais un nom inventé.
- **Les relevés et les décisions** : `journal/retours/releves.jsonl` (ajout seul), écrit par la CLI.
- **Le rythme et la voie de chaque canal** : `config/retours.yml`, choisis une fois avec lui, gardés, jamais redemandés.

### Poser la boucle (une fois, dès qu'une stratégie publie)
« une commande quotidienne ou hebdomadaire, du moins quand je le souhaite » : le **rythme** —
`retours --rythme quotidien|hebdomadaire|demande` (quotidien : le relevé dû entre dans les routines du matin ;
hebdomadaire : `/weekly-routine` le propose ; à la demande : rien ne le relance). Puis, pour chaque canal de sa stratégie, la
**voie**. Solo ne connaît d'avance aucun réseau : **dès qu'un canal s'ajoute, tu lis sa documentation officielle**
(Context7 d'abord, puis l'aide officielle du réseau, jamais une page d'un tiers ni ta mémoire ; 09/12 : « il doit
obligatoirement aller lire la documentation dès que cela se présente », après un réglage proposé que le réseau avait
retiré). Puis, pour chaque voie, dans cet ordre — `api` (une API ou un MCP officiel, s'il existe et qu'il y a droit)
· `export` (le fichier que le réseau fournit) · `navigateur` (sa page, dans son navigateur, en lecture seule, sur son
accord) · `copie` (il copie ou envoie une capture, toujours possible) —, ce qu'elle demande (un compte, un
abonnement, une validation), ce qu'elle coûte et ce qu'elle risque (les conditions du réseau), avec la date de ta
lecture. **Ta reco nomme d'abord le plus sûr** (officiel, sans validation tierce, sans risque pour son compte), puis
le plus pratique. Sur son oui : `retours --voie "<canal>=<voie>" --doc "<canal>=<l'adresse lue>"` (une voie sans
documentation citée est refusée ; relue au-delà de 90 jours). La voie gardée est celle que tu prends au relevé
suivant, sans la redemander. **Un canal illisible par décision** (un suivi coupé, une offre sans statistiques) se pose
une fois : `retours --illisible "<canal>=<pourquoi>"` ; ses publications ne sont jamais comptées dues, jamais zéro. Un
canal que nomme une stratégie active (`canaux:`) se pose avant son premier contenu. **Un canal sur son propre site**
(un blog, des fiches) n'a pas de documentation de réseau à lire : ce qui décide, c'est sa décision de mesure
d'audience (RGPD), dite et datée — une voie si elle mesure, `--illisible` sinon ; ne cherche pas une documentation
qui n'existe pas. **Une voie qui ne sert plus** (un ancien nom, un canal quitté) : l'écran la signale 🧹, et
`retours --retirer "<canal>"` retire sa voie, sa documentation et son illisible, sur son oui.

### Le déroulé — quatre gestes
1. `python3 scripts/solo.py retours` : chaque publication, par canal, son dernier relevé, et ⏰ ce qui est dû
   (jamais relevé, ou relevé il y a plus de 7 jours).
2. **Les chiffres, jamais devinés**, pour chaque ⏰, par la voie gardée de son canal (l'écran la dit ; « voie à
   choisir » → § Poser la boucle) : l'**API ou le MCP officiel** ; l'**export** du réseau
   (`retours --csv <fichier> --source "export du …"`, relié par l'adresse de chaque publication) ; **son navigateur,
   en lecture seule** ; ou il **copie** ses chiffres, ou envoie une **capture** (tu la lis). Une voie qui échoue ce
   jour-là se dit, et la copie prend le relais. Un canal illisible se dit `illisible: <pourquoi>`, jamais zéro.
3. **L'analyse, une décision par publication** : lue par canal, voix, public et pilier (frontmatter), comparée aux relevés
   d'avant — `garder` · `ajuster` · `arreter` · `attendre` (le prochain relevé ; « ne rien faire » est une décision),
   chacune avec son `pourquoi` en une phrase. Tu proposes, il tranche. Un chiffre qui nourrit un résultat clé de son
   OKR (des vues, des abonnés, des commentaires) se relève aussi là-bas : `objectif mesure <slug> --rc … --valeur N
   --source "retours, le …"`, sur son oui.
4. Le fichier (`solo retours --aide`) dans `journal/retours/dit.yml`, puis
   `python3 scripts/solo.py retours --dit journal/retours/dit.yml` (un refus n'écrit rien).

### L'écran de fin (5 lignes au plus)
```
📈 RETOURS     {n relevés · m illisibles · k décisions}
🏆 CE QUI MARCHE  {la publication, ses chiffres, pourquoi}
🔧 À AJUSTER   {la publication, ce qui change}
🎯 OKR         {le résultat clé relevé, ou « rien à relever »}
⏭ PROCHAIN    {le prochain relevé, selon son rythme : demain au matin · dans /weekly-routine · à sa demande}
```

### Ce qui ne se fait jamais
- Un chiffre deviné, arrondi « à vue », ou un canal illisible compté zéro.
- Une liste de réseaux supposée : les canaux sont ceux de ses publications.
- Une connexion à un compte, un abonnement ou une lecture de navigateur sans son accord, ni sans la carte 🧰 OUTILS.
- Publier, répondre ou réagir à sa place : cette commande lit et analyse, elle ne publie rien.
