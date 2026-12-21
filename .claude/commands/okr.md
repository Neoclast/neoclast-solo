---
description: "Atteindre un objectif vérifiable : l'assistant propose un plan de jalons et leurs preuves, l'utilisateur le valide ou l'ajuste, puis l'assistant exécute son mandat, montre à chaque reprise ce qui est vérifié, le prochain geste et le chemin restant, documente les détours et propose une nouvelle trajectoire quand le plan doit changer — jusqu'à la vérification finale."
argument-hint: "<objectif en une phrase> · point <slug> · oublier <slug> · (vide : tous les objectifs)"
---

# Commande : /okr

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le moteur :
> `python3 scripts/solo.py objectif …` (aide : `--help`). Un objectif vit dans `objectifs/<slug>/` : le plan
> (`objectif.yml`), le journal (`journal.jsonl`), les preuves (`preuves/`). Chaque jalon validé est une action du suivi
> (`OBJ-<slug>-<id>`) : son état et ses preuves vivent là. Le journal ne fait que s'allonger : **tout texte libre qu'on
> y écrit (observation, détour, source, raison) y reste** jusqu'à un `oublier` (§ Oublier) — l'écrire en le sachant.

## Ce qui fait foi
- **La dernière version entièrement validée** du plan. Une validation interrompue ne compte pas : le point le dit et
  `valider <slug> --reprendre` la termine, sans doublon.
- **L'id d'un jalon** (`J-referentiel`) : il ne change jamais, même quand le jalon change de place. Preuves, sources et
  notes s'y rattachent.
- **Le critère final convenu**, chiffré (mesure, valeur visée, source), observé sur le terrain (qui · fait quoi ·
  seul ou aidé · où on l'observe), ou un **OKR** (`forme: okr`, C-031) : plusieurs **résultats clés** (`RC-<nom>`, ou `KR-<nom>` — key result, son mot anglais :
  ce qu'on compte, départ, cible, sens, échéance, comment on le voit ; et, s'il le faut, son `unite` et ce qui
  `compte` ou ne compte pas — « un post, un article, une lettre ; pas un simple relais », à demander quand la mesure
  peut se lire de deux façons ; une cible de régularité s'écrit par période, « jours publiés par semaine : 5 », relevée
  chaque semaine dans `/weekly-routine`), jamais de valeur courante — les relevés vivent
  au journal (`objectif mesure <slug> --rc RC-… --valeur N --source S`), le dernier fait foi ; une `condition` s'il
  dépend d'un autre chantier. Un OKR est **rattaché à une seule case de son canevas** (`ancre: {canevas, case}`, case :
  apporte · fais · appui · rapporte ; `aussi: [lien, par_ou]` dit les autres cases du même canevas qu'il sert, sans
  rouvrir son critère) : les deux sont toujours liés, et ses cibles ne s'écrivent nulle part ailleurs (ni le
  cahier des charges, ni le canevas). Son jalon final se prouve par ses relevés : `objectif prouver <slug> J-final`,
  sans rien d'autre, refuse tant qu'un résultat clé n'a pas de relevé ou reste sous sa cible. Une observation datée qui dit qui a réalisé le test suffit si c'est ce qui a été
  convenu. **Qui = un rôle, jamais un nom** (« un entraîneur du club », « la cliente pilote ») : dans le critère, `--par`,
  les observations, les détours, les sources et les raisons. Un nom recopié là reste dans le journal, le suivi et
  l'historique ; le rôle suffit à la preuve.

## Le déroulé
1. **Cadrer.** Retrouver dans les sources (fiches, suivi, journal) ce qui a déjà été dit. Une seule question
   d'ouverture : « pour en faire quoi ? ». « Rien de plus » est une réponse complète : l'objectif reste tel quel.
2. **Proposer le plan.** `objectif nouveau <slug> --projet <id du suivi> --objectif "…"`, puis remplir
   `objectif.yml` : le critère, les jalons (titre, `qui` = assistant · utilisateur · tiers:<projet>, preuve attendue,
   dépendances), le jalon final en dernier. `objectif controler <slug>` jusqu'au vert. Montrer le plan en phrases ;
   distinguer les faits donnés, les hypothèses et les décisions à faire confirmer.
3. **Faire valider.** L'utilisateur valide ou ajuste. Sur son accord seulement : `objectif valider <slug>`.
4. **Exécuter le mandat.** Les jalons `assistant` se font ici, dans les verrous de l'instance : le code de solo
   n'envoie et ne publie rien, et rien ne part sans l'accord de l'utilisateur. Mais **l'assistant est un modèle
   distant** : pour tenir l'objectif, il lit le plan, le journal, les preuves et les sources — le dire si l'utilisateur
   demande « où vont mes notes ? ». Les jalons `utilisateur` sont rendus comme prochain geste. Un jalon `tiers` passe par une note :
   `objectif note <slug> --projet P --jalons …` (P : un projet du suivi ou le tiers du plan qui reçoit la note) dit si
   une note déjà déposée vaut encore (réutilisée) ou s'il faut en déposer une — et laquelle elle remplace quand les
   jalons ont changé (`/handoff` sur accord, ou un brouillon que l'utilisateur envoie), puis `--deposee <chemin>`
   (relatif à l'instance, sur une ligne). **La note dit l'état des jalons et ce qu'on attend du tiers, jamais le texte
   des preuves ni des sources** (ni observation, ni passage, ni nom). Son brouillon est un fichier de l'instance (une
   annexe de la venture, comme pour `/handoff`) ; déposée, elle est copiée dans `_INBOX/` du projet, et son titre
   reste dans `journal/transmissions.md` : ni l'un ni l'autre ne passe par `oublier`.
5. **Prouver.** `objectif prouver <slug> <jalon> --observation "…" [--par qui]` (ou `--reference <fichier>`) ; une
   étape intermédiaire : `--etape`. Le jalon final : `--le <date> --par <qui a fait le test> --observation "…"`
   (terrain : une phrase qui dit ce qu'on a vu, et le rôle de qui a fait le test) ou `--valeur N --source S --le
   <date>` (chiffré). Une preuve vide est refusée ; une capture d'écran se cite par `--reference`, une page en
   `https://`.
6. **Le point, à chaque reprise.** `objectif point <slug>` : ce qui est vérifié (avec sa preuve et ses sources), le
   prochain geste et qui le porte, le chemin restant, les versions du plan et les détours. Le montrer avant toute autre
   chose de l'objectif, **sans le résumer** : chaque jalon vérifié avec ses preuves et ses sources, chaque version avec
   ce qu'elle a changé, chaque détour avec ce qu'on a appris — c'est ce qui permet de reprendre sans rien redemander. Un relevé d'un
   critère chiffré : `objectif mesure <slug> --valeur N --source S`.
7. **Un détour.** `objectif detour <slug> --declencheur "…" --appris "…" --reprise "…"`. S'il change le plan validé
   (`--change-plan`) : modifier `objectif.yml`, puis `objectif trajectoire <slug> --explication "ce que ça change
   pour l'objectif"`. Seuls les jalons qui en dépendent sont suspendus ; les autres avancent. L'utilisateur tranche :
   `objectif trancher <slug> accepter|refuser`. Un jalon vérifié déplacé derrière un travail non fini est rouvert : sa
   preuve reste, il faudra la reconfirmer — le dire avant qu'il tranche.
8. **Une connaissance qui fait avancer une décision** : `objectif source <slug> <jalon> --source S --passage P
   --objet O` (la page, la figure ou l'intervalle de vidéo utile, et l'objet concerné). `--passage` est **un repère
   (« p. 12, fig. 3 », « 04:10-05:30 »), jamais une citation** recopiée.
9. **Prolonger, un pas à la fois.** Quand un jalon est vérifié et qu'un prolongement rendrait l'objectif plus utile,
   en proposer **un seul** : `objectif prolonger <slug> proposer --titre "…"`. Accepté : `accepter`, puis le plan
   modifié passe par `trajectoire`. Refusé : `refuser --raison "…"` — il ne se repropose plus. La raison dit **pourquoi,
   jamais qui** (« le compte suffit », pas un nom) : elle reste au journal, et c'est le prolongement lui-même (sa clé)
   qui bloque une reproposition, même une fois sa raison effacée. S'appuyer sur les
   commandes existantes de l'instance (un planning de publication : `/editorial`).
10. **La page d'un OKR** (C-031 : « lorsque je clique sur OKR, on puisse avoir accès directement à un artefact avec
    les OKR et les différents sprints »). `objectif page <slug>` écrit sa page (résultats clés du départ à la cible,
    sprints, jalons), lue depuis le plan et le journal, jamais retouchée ; `--lien` donne la version à publier en lien
    privé, puis `objectif lien <slug> <https://…>` la garde : la page du canevas y renvoie par un lien qui se clique.
    Elle se régénère après chaque relevé ou chaque sprint, et se republie au même lien.
11. **Les sprints** (C-031, calqués sur NeoClast App). `objectif sprint <slug> ouvrir --but "…" [--focus "a ; b"] [--semaines N]` (1 à 4 points de focus) (1 à
    12 semaines, choisie au premier sprint puis reprise sans la redemander ; un seul ouvert à la fois, le suivant
    commence le lendemain du précédent ; sur un plan pas encore validé, propose de le valider dans le même tour, puis
    ouvre — un sprint s'adosse toujours à un plan validé) ; à sa fin, la **revue** :
    `objectif sprint <slug> clore --appris "…" --verdict garder|affiner|changer_de_cap`. « Ce qu'on a appris » est le
    seul champ obligatoire, avec ses mots ; la revue est figée au journal. « Affiner » ou « changer de cap » **propose**
    (une trajectoire, le canevas modifié, avant → après), jamais écrit dans le même geste. Le point et le matin disent
    le sprint en cours, puis « revue due » ; les relevés se font chaque semaine dans `/weekly-routine`. **Une revue d'un OKR qui
    publie passe d'abord par `/editorial retour`** (C-034) : le matin le met en routine (« le relevé des retours […] avant la
    revue du sprint ») ; les chiffres relevés nourrissent ses résultats clés, puis vient le verdict. La page de l'OKR montre
    les sprints passés, en cours, et ceux à venir jusqu'à l'échéance de l'OKR (chacun se déplie sur la phrase à dire),
    les jalons qui y tombent ; un fil relie les trois pages : canevas · OKR · stratégie.
    **Sa stratégie** (C-035 : « ces OKR, ils ne valent rien tant que » le planning stratégique n'est pas fait) : son
    fichier Markdown, qu'il garde et que tu ne réécris jamais, se rattache à l'OKR —
    `objectif strategie <slug> <chemin.md>` (dans son dossier) ; sa page se génère avec celle de l'OKR, et son lien
    privé, une fois publiée, se garde : `objectif strategie <slug> https://…`. Le rattacher ne change pas le plan.
    **Une stratégie qui publie pose sa boucle de retour dans le même tour** (C-034 : « tu devrais être censé
    comprendre que ces posts vont apporter des statistiques ») : tu la lis ; si elle prévoit des posts, des articles
    ou des lettres, quel que soit le réseau, tu poses `/editorial retour` (son rythme, puis la voie de chaque canal) sans
    attendre qu'il le demande — le rattachement le rappelle tant que la boucle n'est pas posée.
12. **Le carnet de réflexion et le bilan de fin** (C-033, 09/12 : « un petit carnet qui va être lié aux OKR […] on l'a
    souvent sous le nez »). Une phrase forte qu'il dit pendant un OKR (🔥) s'écrit **dans le tour**, mot pour mot :
    `objectif carnet <slug> noter --texte "…" --sujet "…"` (le sprint en cours s'y attache seul) ; elle n'engage ni
    le produit ni un canevas. Tu dis : « 🔥 c'est ta phrase, je la garde au carnet de l'OKR ; à la revue, on décide ».
    Puis `lexique verifier --texte "…"` (C-069 F) : un nom de son lexique mal dicté se propose, jamais réécrit seul.
    À la revue de sprint, les phrases du sprint se trient une par une : `carnet <slug> garder --phrase N --ou "…"`
    (où elle entre durablement — l'y écrire est un autre geste, sur son oui) ou `laisser` (archivée avec l'OKR). Le
    carnet se voit sur la page de l'OKR. **Le bilan de fin**, atteint, manqué ou abandonné : `objectif clore <slug>
    --verdict atteint|manque|abandonne --appris "…"` — aucun sprint ouvert, le carnet trié, « atteint » seulement si
    le jalon final est prouvé ; il se fige, puis tu proposes la suite (un nouvel OKR, un cap changé), jamais écrite
    dans le même geste.
13. **Fin.** `python3 scripts/solo.py done objectif` rend 0 ; l'objectif est atteint quand le jalon final porte la
    preuve du critère. Le dossier de l'objectif reste ensuite chez l'utilisateur, sans durée fixée par solo (question
    ouverte au juriste) : à la clôture, proposer un `oublier` des observations qui désignent un tiers.

## Oublier
« Efface ce nom », « retire cette observation » : `objectif oublier <slug> --texte "…"` montre d'abord où le texte est
recopié (journal, plans compris, `objectif.yml`, `preuves/`, jalons du suivi) ; sur son oui, la même commande avec
`--oui` le remplace partout par « [effacé le AAAA-MM-JJ] ». La structure (ids, versions, rôles, chemins) et les décisions
(version qui fait foi, preuve du critère, notes, prolongements refusés) ne bougent pas : un effacement qui en changerait
une est refusé, rien n'est écrit. Restent, et la commande les nomme : un texte qui est aussi un id ou un chemin (le
renommer par une trajectoire), les fichiers cités par `--reference`, les notes déposées hors du dossier, les archives
du suivi, et tout autre endroit de l'instance qui recopie le même texte (suivi, `journal/transmissions.md`). Sans retour possible ; si l'instance est versionnée par git, son historique garde une trace des versions
d'avant : le dire. Rectifier le plan, c'est une trajectoire ; effacer un texte, c'est `oublier`.

## Ce qui ne se fait jamais
- Avancer un jalon suspendu, ou exécuter sur une trajectoire non tranchée.
- Clore un jalon sans preuve, ou le critère final avec une preuve qui ne le satisfait pas.
- Changer le critère final, ou ajouter un prolongement, sans l'accord de l'utilisateur.
- Laisser les activités voisines prendre la place du résultat attendu : le prochain geste sert l'objectif.
- Écrire dans une note qui sort de l'instance un secret, un téléphone ou l'identité d'un tiers.
- Nommer une personne là où un rôle suffit (critère, `--par`, observation, détour, source, raison).

## Retirer, rouvrir, renommer
- « créé par erreur » → `objectif retirer <slug> --raison "…"` ; un jalon abandonné à tort → `objectif rouvrir <slug>
  <jalon>` ; « il s'appelle autrement » → `objectif renommer <slug> --vers <nouveau>` (dossier, plan, journal, ids du
  suivi, lignes `okr:` des canevas ; refusé si un de ses jalons est déjà archivé, ou pendant une validation commencée).
  Chacun montre l'AVANT → APRÈS ; `--appliquer` sur son oui.

## Pannes
- `⛔ … validation … interrompue` : `objectif valider <slug> --reprendre`.
- `⛔ … suspendu` : la trajectoire attend la décision de l'utilisateur ; avancer un jalon libre en attendant.
- `⛔ … attend …` : une dépendance n'est pas vérifiée ; le point dit laquelle.
- `✍️ écriture en cours` : une autre session ou routine écrit ; réessayer dans un instant, ne rien retirer.
- `🔒 verrou résiduel suivi/.writer-lock` (plus de 2 min) : un geste a été coupé net. Vérifier qu'aucun ne tourne,
  retirer le dossier, rejouer le geste (`valider --reprendre` si le point le dit) — rien n'est perdu, le journal s'écrit
  d'abord. Une « Vue périmée » ensuite : `solo render` après examen de son diff.

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), ses options : 1️⃣ le prochain geste du point · 2️⃣ le jalon libre suivant ou le prolongement proposé · 3️⃣ une autre priorité du jour.
