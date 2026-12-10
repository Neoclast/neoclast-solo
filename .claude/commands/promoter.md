---
description: "Raconter ses projets et soi-même selon la cible (ami, investisseur, banquier, journaliste, recruteur RH, pro de la tech, dirigeant client) : une fiche par sujet × public en trois formats, chaque affirmation reliée à une preuve précise, une question seulement quand elle manque et change le pitch, rien d'écrit sans « appliquer »."
argument-hint: "(vide : la carte) · <sujet> <public> · ranger"
---

# Commande : /promoter

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le moteur :
> `python3 scripts/solo.py promoter …` (aide : `--help`, format d'écriture : `--aide-issues`). Le but : quand
> l'utilisateur prépare une candidature, un rendez-vous ou une interview, retrouver le bon angle et les bonnes
> preuves **sans lui faire répéter ce qu'on sait déjà**.

## Ce qui fait foi (rien n'est recopié ici)
- **Les pitchs** : `60-strategie/discours/pitchs/<sujet>--<public>.md`, avec trois sections : `## COURTE` (30 s),
  `## MOYENNE` (2 min) et `## LONGUE` (une page). Le sujet est le slug d'une venture (`20-ventures/<slug>/`) ou `moi`.
  Le fichier est écrit par la CLI seule.
- **Les personas** : `templates/discours/publics/` du moteur. Un fichier de même nom dans
  `60-strategie/discours/publics/` les remplace. Chacun dit ce que le public veut entendre, ce qui le fait décrocher,
  son vocabulaire, les preuves qu'il attend et **les questions qui changent le pitch**. Un persona décrit un rôle,
  jamais une personne nommée.
- **Les preuves** :
  - `<dossier>/faits.md`, une ligne qui porte un `Id`, avec les colonnes `Id | Périmètre | Période` après
    `Chiffre | Source | Validé le` ;
  - ou un passage d'une source (manifeste, posture, réalisation, fiche venture, réponse rangée dans
    `60-strategie/discours/reponses.md`, formulation datée d'une réunion), cité `[p:<chemin>#<ancre>]`.
- **La vision et les objectifs** : le manifeste, `objectifs/` et `00-boussole/`. Un pitch sert un objectif. Il ne se
  récite pas dans le vide.
- **Les projets de la boussole** (`00-boussole/cap.md`) sont des sujets, sans fiche à préparer : ce que l'utilisateur
  y a dit (sa description, ses « pourquoi ») revient dans `promoter pour` sous `intentions`, mot pour mot. Une
  intention guide l'angle ; **elle ne prouve aucun fait** : `[p:00-boussole/cap.md#…]` est refusé, et « j'ai… » sur les
  mots d'une intention exige une preuve vérifiée sur ce projet.
- **Les règles de discours et de discrétion** : `60-strategie/discours/README.md`, la stratégie du persona et le
  `CLAUDE.md` de l'instance. `promoter pour` les liste : on les lit avant d'écrire.

## Le déroulé
1. **La carte.** `promoter carte` : sujets × publics, avec pour chaque format ✅ validé, · manquant ou ⚠️ à relire.
   Puis demander : « quel sujet, pour quel public ? ». Si une occasion est en cours (une candidature, une réunion
   `prevue`), proposer d'abord ce sujet et ce public.
2. **Partir de l'occasion réelle.** `promoter pour <sujet> <public> --type <candidature|rendez-vous|interview|presse|proposition|nouvelles|oral>
   [--occasion <annonce ou ordre du jour>]` rend :
   - le pitch validé ;
   - le passage source de chaque preuve citée ;
   - les preuves disponibles qui répondent à l'occasion ;
   - **une seule** question qui manque.
   Exemple : pour un premier appel RH, partir de `moi--recruteur-rh`, puis choisir parmi ces preuves celles qui
   répondent à l'annonce.
3. **Une question à la fois, seulement si elle manque et change le pitch.** La CLI ne rend que les questions sans
   réponse dans aucune source, et qui changent l'angle ou les preuves pour ce type d'occasion. La réponse est gardée
   mot pour mot ; « je passe » est une réponse : elle se note (`passe: true`), ne revient plus au fil d'une action, et
   attend en tête de `/interview`. Une question née d'une
   annonce se répond par l'utilisateur ou par une preuve existante, **jamais par une déduction**.
   **« Plus tard, <jour> »** : `plus_tard: <date>` sur la question (et `occasion: <id de l'action>` quand elle sert
   une occasion précise). Elle se tait jusqu'à ce jour, et ne revient que si cette occasion attend encore. On avance
   sans elle : un texte utile maintenant vaut mieux qu'une fiche complète.
4. **Proposer en AVANT → APRÈS**, format par format, la **courte d'abord**. La moyenne et la longue viennent quand
   l'occasion les demande (un échange de 2 minutes ou plus, un dossier de presse, une page de candidature). Chaque
   affirmation chiffrée ou factuelle porte sa preuve `[p:…]`. Le texte se dit à voix haute : le test est de savoir si
   l'utilisateur le dirait tel quel. Pour une occasion `oral`, relis d'abord `10-<prénom>/plume/expression-orale.md`
   et ses textes oraux gardés (`python3 scripts/solo.py style`) : la version à dire suit sa façon de parler.
   Une phrase qu'il dit ou réécrit lui-même et dont il dit « ça me ressemble » se garde (`style garder`, origine
   `promoter`).
5. **L'utilisateur tranche une fois** : `appliquer` · `refuser` · `plus_tard <date>`. Puis le fichier
   (`promoter --aide-issues`), et `python3 scripts/solo.py promoter --issues <fichier>`. La CLI refuse sans rien
   écrire dans ces cas :
   - un chiffre sans preuve ;
   - une valeur qui n'est pas celle de la preuve ;
   - une période omise ;
   - un chiffre d'un autre projet ;
   - dans un pitch `moi`, le chiffre d'un projet sans le nom de ce projet ;
   - un compte (« quatre chefs d'équipe ») qui n'est pas celui de la preuve ;
   - **une exigence de l'annonce présentée comme une expérience** : avec `occasion:` dans le fichier (obligatoire
     quand le pitch est écrit pour une occasion), un détail repris de l'annonce (« de nuit ») doit se trouver dans la
     preuve que la phrase cite, ou, si elle n'en cite aucune, dans les sources de l'utilisateur. Sinon : garder la
     partie prouvée (« j'ai formé quatre chefs d'équipe à l'outil de préparation, et ils l'ont adopté ») ; poser une
     question seulement si ce détail change la préparation.
   Une réponse du même fichier est citable dans la même écriture.

## `/promoter ranger` — capitaliser une formulation réelle
- `promoter formulations` liste les formulations datées (section `## Formulations` d'une réunion, posée par Souffleur
  après l'entretien) qu'aucun pitch ne cite encore.
- Pour chacune qui dit mieux que le pitch : proposer AVANT → APRÈS en la citant
  (`[p:70-organisations/…/reunions/….md#<ancre>]`), puis attendre « appliquer ».

## Au service, pour une occasion
`promoter pour … --occasion <annonce>` retire du texte servi toute phrase validée qui reprend un détail de cette
annonce sans preuve (`retirees`, et une `consigne` « ne pas les dire ») ; la partie prouvée reste.

## Quand une preuve change
- Seuls les formats qui **citent** cette preuve passent ⚠️ à relire ; un changement sans rapport ne touche à rien.
- Un format à relire ne se sert jamais tel quel : `pour` rend son statut et la preuve changée, jamais son texte.
- Atout, Souffleur et Vibe continuent alors avec leurs sources habituelles, et disent dans la préparation : « pitch
  <sujet>--<public> à relire : la preuve <id> a changé ».

## L'amorce (installation)
`/installer` garde mot pour mot la réponse d'amorce dans `60-strategie/discours/reponses.md`. Tant que le pitch court
qu'elle attend n'est pas validé, `promoter amorce` le signale. On propose alors la version COURTE `moi × <public>`, en
citant cette réponse.

## L'écran de fin (4 lignes au plus)
```
🎤 PROMOTER — {sujet} × {public}
✅ VALIDÉ     {formats appliqués} · refusés {n} · plus tard {n, date}
❓ QUESTIONS  {répondues n} · passées {n} (en tête de /interview)
```
Avant l'écran : `python3 scripts/solo.py done promoter` (code 0 ; une réserve « à relire » se dit sur l'écran).
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`), complet
du premier coup ; la suite proposée part des gestes de l'accueil s'il est encore là (une offre avant la prospection
pour qui cherche un poste, P6 du 02/12).

## Ce qui ne se fait jamais
- Écrire ou modifier un pitch sans l'« appliquer » de l'utilisateur, ou éditer un fichier de `pitchs/` à la main.
- Reformuler une réponse : elle est gardée mot pour mot.
- Reprendre le texte d'un format ⚠️ à relire, ou citer comme validée une preuve qui a changé.
- Nommer une personne dans un persona ou dans un pitch sans son accord : un rôle suffit (règles de discrétion de
  l'instance).
