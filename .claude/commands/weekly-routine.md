---
description: "Fermer la semaine : bilan calculé (envoyés, offres par canal, commandes), passoire et sa tendance, ordre de passage confirmé, /menage des nouveaux expéditeurs, week-end famille préparé ; une réponse de l'utilisateur, une issue par action de la passoire écrite par la CLI, fin vérifiée. N'envoie jamais."
argument-hint: "[vide = la semaine en cours]"
---

# Commande : /weekly-routine

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> **Phase 5 de la migration** (spec `migration/05-hebdo.md`, validée par l'utilisateur le 31/10/2026 : « go reco » = A sur
> Q1-Q5). Fini quand **les priorités sont confirmées, la passoire affichée, le `/menage` des nouveaux expéditeurs fait et
> le week-end famille préparé**. Le **vendredi après-midi** ; rattrapable le samedi ou le dimanche.
> Cible : 15 minutes, moins de 20k tokens, un seul passage de jugement.

## Ce qui fait foi (rien n'est recopié ici)
- **La passoire** : `suivi/etat.json`, champ `decided_on` (posé par `tracking.save` à chaque changement d'une action,
  quelle que soit la commande). Ouverte et sans décision depuis plus de 7 jours = dans la passoire ; les bloquées sont
  affichées avec ce qui les débloque, sans issue exigée.
- **L'ordre de passage** : `00-boussole/priorites.md` (le confirmer ne touche que sa ligne `maj:`) et, s'il existe,
  le cap des projets `00-boussole/cap.md`. Une correction passe par **la même écriture que `/focus-board`**.
- **Les nouveaux expéditeurs** : `scripts/menage.py` sur les 8 derniers jours de la boîte pro, en lecture seule ; les
  décisions vivent dans `config/expediteurs.yml`.
- **Le week-end** : agenda perso principal et « Famille » (lecture seule), `journal/courrier/perso-a-faire.md`, et les
  notes de `famille/` **par la CLI seulement** (`hebdo` les lit et les rend à l'écran) : le dossier ne se lit, ne se
  liste ni ne se cherche en direct (le verrou refuse toute commande qui le nomme, et Read).

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py hebdo --menage` : relevé des nouveaux expéditeurs (lecture seule, quelques minutes),
   puis l'écran de la semaine. Les fois suivantes, `solo hebdo` suffit (le relevé de la semaine est gardé).
   **L'ordinateur** (module cleanup) : lancer d'abord `python3 scripts/solo.py scan` (deux secondes, lecture
   seule) pour que l'écran dise ce qui est apparu, a disparu ou a bougé depuis la semaine passée. La ligne
   « 🖥️ ORDINATEUR » compte les dossiers à revoir : les proposer dans la liste de fin (`/clean-computer scan`, `/clean-computer`),
   sans les dérouler ici.
2. **Le ménage** : s'il y a de nouveaux expéditeurs, présenter le lot (20 au plus, numéro donné par l'écran) avec une
   proposition par ligne — garder · ranger · veille · désinscrire + supprimer · supprimer. L'utilisateur valide ou corrige
   **en une réponse** ; alors seulement, écrire ses décisions dans `config/expediteurs.yml` (avec `lot: N`),
   `journal/menage-lot-valide.json`, puis `python3 scripts/solo.py menage-executer` (dry-run montré) et `--apply`.
   Corbeille seulement, désinscription par le lien en un clic seulement, jamais de filtre Gmail (portée non accordée).
3. **Les retours** (C-034) : si des publications sont parties depuis le dernier relevé (module marketing), propose
   `/editorial retour` — leurs chiffres, une décision par publication ; jamais lancé sans son oui.
   **Ses comptes** (C-036) : `python3 scripts/solo.py infra scan` s'il a désigné des projets — une ligne 🔁 par
   déclaration modifiée depuis le relevé ; propose `/outillage compte` s'il y en a, ou si une question ❓ attend.
3 bis. **Le filet du `greffier`** : si « 🧬 À CAPITALISER » n'est pas à 0, le réveiller sur ces textes.
4. **L'utilisateur répond une fois** : l'ordre de passage tient-il (s'il le corrige : montrer l'AVANT → APRÈS, attendre son « appliquer », puis
   écrire sa correction dans `ordre:` du fichier d'issues — `hebdo --aide-issues` ; c'est l'écriture du focus, la
   même ligne d'historique que depuis `/focus-board`) · les **euros signés**, que l'écran calcule (ligne « 💶 SIGNÉ », depuis les opportunités
   gagnées, acceptées ou en référence) : il ne les tape pas, il corrige seulement si le calcul se trompe (`euros:`,
   gardé à côté du calcul ; un écart = une fiche à mettre à jour) · le week-end (ok, ou ce qu'il ajoute) · et, pour chaque action de la passoire,
   une issue que la session propose et qu'il tranche : `avancee <preuve> <prochaine revue>` · `reporter <date> <raison>` ·
   `bloquer <ACT-…> <date> <raison>` · `clore <preuve>`. Jamais de date ni de raison inventée. Par lots de 5.
   **Ses OKR** (C-031, 08/12/2026), s'il en a : `python3 scripts/solo.py objectif --resume`, puis pour chaque OKR un
   **relevé par résultat clé** — il dit le chiffre, tu ne le devines jamais (« je ne sais pas » laisse le dernier
   relevé tel quel) : `objectif mesure <slug> --rc RC-… --valeur N --source S`. Une revue de sprint due (🏁) se fait
   ici : ce qu'il a appris, avec ses mots, puis garder · affiner · changer de cap (`objectif sprint <slug> clore
   --appris "…" --verdict …`) ; « changer de cap » propose la trajectoire et le canevas modifié, sur son oui ; les
   phrases du carnet nées pendant ce sprint se trient une par une (garder, où elle entre · laisser). Puis la
   page de l'OKR régénérée (`objectif page <slug> --lien`, republiée à son lien).
4 bis. **L'équilibre** (C-083 B, le fondateur, 20/12/2026 : il se mesure à « la réussite des objectifs mesurés dans la
   canvas […] pas par une séance de psychanalyse ») : il se lit dans ce qui précède — la passoire tranchée, rien en
   suspens, ses OKR relevés, les euros signés. Puis **une seule question**, en une touche : « Et toi, cette semaine :
   ok · moyen · pas ok ? (tu peux en dire plus) » — facultative, jamais relancée ; sa touche va dans `ressenti:`, ses
   mots, s'il en ajoute, dans `ressenti_plus:`. Un **« pas ok »** ouvre une proposition de nouvelle organisation
   (l'ordre de passage, la charge, ce qui peut s'automatiser dans son canevas de tête), sur son oui : l'exécution dit
   où ça coince, tu ne l'interroges pas sur ses états d'âme. Pas de plafond d'heures : une grosse charge bien maîtrisée
   est un bon équilibre, s'il le dit.
5. Le fichier (`solo hebdo --aide-issues`) dans `journal/hebdo/issues.yml`, puis
   `python3 scripts/solo.py hebdo --issues journal/hebdo/issues.yml` (un refus n'écrit rien), puis
   `python3 scripts/solo.py done hebdo` : code 0 obligatoire avant de rendre l'écran.

## L'écran de fin (8 lignes au plus)
```
🗓️ HEBDO — semaine {AAAA-Sww}
🧭 ORDRE      confirmé
🪣 PASSOIRE   {n à l'ouverture} → 0 à trancher · {n} bloquées · tendance {…}
🧹 MÉNAGE     {aucun nouvel expéditeur | lot N : rangés · corbeille · désinscriptions}
💶 SIGNÉ      {le calcul, et sa correction s'il y en a une}
🎯 OKR        {n relevés · sprint N en cours, revue le … | revue du sprint N faite : verdict} (s'il a un OKR)
⚖️ ÉQUILIBRE  {rien en suspens | n tranchées} · {ressenti en une touche, s'il l'a donné}
🏡 WEEK-END   {ce qui l'attend}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`) — il propose **`/digest`** si le dernier digest de `90-veille/digests/` a plus de
6 jours (spec `migration/05-veille.md`, Q2 A), puis **`/editorial`** pour la semaine qui vient (spec
`migration/05-editorial.md`, Q3 A), puis **`/interview`** (10 minutes, spec `migration/05-interview.md`, Q4 A). Si
`python3 scripts/solo.py outils --resume` rend une ligne, il propose aussi **`/outillage`** : la veille mensuelle des outils. Si
`python3 scripts/solo.py video perf --resume` rend une ligne (module `video`), il propose **`/video`** pour relever la
performance des vidéos publiées.

## Ce qui ne se fait jamais
- Envoyer, poser un filtre Gmail, créer un événement d'agenda, supprimer définitivement.
- Exécuter un lot de ménage sans la réponse de l'utilisateur sur ce lot.
- Éditer `etat.json`, `decided_on`, la note de la semaine ou `priorites.md` à la main pour faire passer `done hebdo`.
