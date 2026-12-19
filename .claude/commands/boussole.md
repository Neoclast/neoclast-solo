---
description: "La boussole : voir ses projets dans l'ordre qui vaut maintenant, avec pourquoi chacun est là et son prochain geste ; dire ce qui compte ou ce qui change (un jour, jusqu'à une date, durablement) ; l'assistant écoute, pose une question seulement si elle manque, montre l'AVANT → APRÈS, et n'écrit rien sans « appliquer »."
argument-hint: "(vide : la carte) · ce qui compte ou ce qui change, en tes mots"
---

# Commande : /boussole

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. Le moteur :
> `python3 scripts/solo.py boussole …` (format d'écriture : `--aide-issues`). Le but : que l'utilisateur dise une fois
> ce qui compte, que son prochain matin en tienne compte, et qu'il n'ait pas à réexpliquer son projet ensuite.

## Ce qui fait foi (rien n'est recopié ici)
- **Le cap** : `00-boussole/cap.md` — ses projets dans leur ordre durable, avec ses mots, et ce qui passe devant
  (un jour daté, jusqu'à une date). Écrit par la CLI seule ; un passage périmé s'efface sans geste.
- **L'ordre du matin** (familles) : `00-boussole/priorites.md`, lu par `/routine-matin`.
- **Les familles** : `modules.yml § boussole` du moteur — ce qui sert chaque sous-priorité, et celles qui ne sont
  « pas encore outillées » (dites telles quelles, jamais maquillées).
- **Le prochain geste** de chaque projet : `suivi/etat.json` (son action ouverte la plus pressée).

## Le déroulé
1. **La carte.** `boussole` : une ligne par projet — rang · projet · pourquoi il est là · prochain geste. La rendre
   **telle quelle**. `--detail` seulement s'il demande les familles, ce qui sert un projet ou ce qui manque.
   La ligne « 🧩 Hors de la boussole » (C-068 A2) : des actions ouvertes du suivi sous un projet qu'elle ne connaît
   pas. Pour chacun, propose : le classer (`projets:`, ses mots) ou rattacher ses actions à un projet classé
   (`tracking update`, `project_id`, une action à la fois) — AVANT → APRÈS, sur son oui ; jamais un refus.
   Quand il classe ses projets, la ligne « 🔀 » le lui dit avec tes mots : le rang départage, un passage devant pèse
   (C-068 A1) — jamais lui laisser croire que l'ordre de la liste fait sa journée.
2. **Écouter.** Ce qu'il dit se range dans l'un de ces gestes, sans lui demander de choisir un mot technique :
   - un projet qu'il nomme pour la première fois → `projets:` (ses mots dans `description`, **mot pour mot**) ;
   - « mercredi matin, c'est mon livre » → un passage `jour`, `moment: matin` (l'après-midi, l'ordre habituel revient) ;
   - « cette semaine, mon livre passe devant mon atelier » → un passage `jusqu_au` (dimanche compris), `devant:` ;
   - « désormais, d'abord mon atelier » → un passage `durable` (l'ordre durable change) ;
   - « les offres passent avant les clients » → `cles:` (les familles du matin). La liste `ordre:` de `priorites.md` fait
     seule foi (C-068 A3) : si ses consignes (`CLAUDE.md`) recopient cet ordre, propose de remplacer la copie par un
     renvoi à `00-boussole/priorites.md` — montré AVANT → APRÈS, sur son oui ; jamais réécrit en silence.
   - « ça, c'est du pro / du perso / de la famille / pour mon assistant » → `branche:` sur le projet ; « c'est une
     partie de mon atelier » → `sous_projet_de: atelier` (il hérite de la branche) ; « ce n'est pas une priorité, c'est
     un moyen » → `boussole: non` (il garde sa maison, il ne prend plus de rang) — C-049. Une branche de plus : la
     proposer, puis `config/branches.yml` de l'instance.
   - « ce projet ne me sert plus » → `retirer_projets: [<id>]` : l'AVANT → APRÈS montre ce qui en dépend (passages,
     canevas, actions ouvertes du suivi) ; un projet qui a des sous-projets se retire après qu'ils sont rattachés
     ailleurs. « C'est fini, range-le » → `clore_projets: [<id>]` : retiré ET sa maison (`maison:`, le dossier
     où il vit, posé sur le projet) rangée dans un `_archive/` voisin ; l'AVANT → APRÈS dit où elle va et quels fichiers
     citent encore son chemin (propose de corriger leurs renvois, sur son oui). « Freelance avant CDD, puis CDI » pour un métier → `contrats:` sur ce métier ou son savoir ; les publics
     de ses pitchs → `publics:` (C-057, C-059).
   - « cette branche ne me sert pas » (une branche du modèle : famille, perso…) → `retirer_branches: [<id>]`, vide
     d'abord (ses projets rangés ailleurs par `branche:`) ; celle de l'assistant ne se retire pas (C-077 E4).
   - Un rangement se montre toujours en arbre, jamais à plat : `boussole arbre` (branche → savoir → projet). Un
     **savoir** est un projet hors boussole qui a des sous-projets ; il n'a pas de champ à lui.
   - Des noms à rallonge (« Pro › Entrepreneur › Contenus ») : `boussole noms-courts` propose le nom court, la branche
     et le parent qu'il devine ; montré AVANT → APRÈS, appliqué sur son oui seulement (étapes 4 et 5).
   Une **échéance** (« l'école attend ma proposition pour jeudi ») n'est pas un passage : elle se note sur l'action,
   avec sa date ; elle remontera seule.
3. **Une question à la fois, seulement si elle manque et change le rangement** : quel projet, jusqu'à quand, devant
   quoi. Une description se garde telle qu'il l'a dite : c'est une **intention**, jamais la preuve d'un fait.
4. **AVANT → APRÈS.** Écrire le fichier (`--aide-issues`) avec `issue: refuser`, lancer `boussole --issues <fichier>` :
   rien n'est écrit, l'AVANT → APRÈS s'affiche. Le montrer.
   Un **skill personnel** qu'il accepte pour un projet (« oui, utilise mon skill de révision pour le livre ») :
   `projets: [{id: livre, skills: [<nom>]}]`. Il doit déjà être dans sa zone personnelle (`python3 scripts/solo.py perso`).
5. **Il tranche une fois** : « appliquer » → `issue: appliquer`, même commande. Puis `python3 scripts/solo.py done boussole`.

## L'écran de fin (4 lignes au plus)
```
🧭 BOUSSOLE — {ce qui a changé, en une ligne}
1. {projet} — {pourquoi} ➜ {prochain geste}
2. {projet} — {pourquoi} ➜ {prochain geste}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`) ; la
première option est le prochain geste du projet en tête.

## Ce qui ne se fait jamais
- Écrire `cap.md` ou `priorites.md` à la main, ou sans son « appliquer ».
- Reformuler sa description ou son « pourquoi » : ses mots sont gardés tels quels.
- Lui faire classer ses outils ou ses skills : ce qui sert un projet se lit dans la table et dans son registre.
- Présenter comme prête une sous-priorité « pas encore outillée ».
