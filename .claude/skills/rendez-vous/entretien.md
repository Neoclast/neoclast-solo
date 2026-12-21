# L'entretien d'embauche et l'appel RH — la page « entretien » de `/rendez-vous`

> Lue par le skill `rendez-vous` quand il est lancé avec `entretien` (`/rendez-vous entretien <organisation> · liste ·
> test <n> <organisation>`). Jusqu'au 21/12/2026 c'était la commande `/entretien`. Agent : `souffleur`.

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> **Pourquoi elle existe (décision de l'utilisateur du 15/09/2026).** « Imaginons que l'offre ait disparu au moment où j'ai un
> call avec les RH, je passe pour un incompétent. » Il veut que tout soit centralisé et standardisé, que chercher un
> emploi ou une mission soit « une partie de plaisir » sans y passer beaucoup de temps, et être « l'un des prospects
> les plus organisés pour ceux qui recrutent ». D'où : **l'annonce archivée dès le GO** (Atout), puis **une fiche
> d'appel d'une page** (Souffleur).
>
> **Modèle des fiches (bascule de la Phase 3).** La fiche d'appel est la section `## Préparation` d'une **réunion**
> `prevue` (`70-organisations/<slug>/reunions/AAAAMMJJ_<objet>.md`) ; après l'appel, `/rendez-vous next` y ajoute le compte
> rendu, dans le même fichier. Toute écriture passe par la CLI (`python3 scripts/solo.py fiche …`).

## Les modes
- **`/rendez-vous entretien <organisation>`** : lance l'agent **`souffleur`** sur l'opportunité de cette organisation
  (`70-organisations/<slug>/AAAAMMJJ_<contrat>_<poste>.md` ; plusieurs ouvertes → on demande laquelle).
  1. L'annonce `annexes/<opportunité>/annonce.md` : vérifiée, sinon relue en ligne et archivée mot pour mot, sinon
     « introuvable » dit en tête. Puis **le pitch** (`/pitch`) : `python3 scripts/solo.py promoter pour moi
     recruteur-rh --type interview --occasion <annonce.md>` (`client-dirigeant` pour une mission). Le pitch de 30 s
     part de sa version COURTE ; les preuves chiffrées viennent de ses preuves citées et de ses « preuves utiles »,
     avec leur repère. **Absent ou ⚠️ à relire** : on continue avec les sources habituelles, et la préparation porte
     sa ligne `consigne` (« … à relire : la preuve <id> a changé ») ; une preuve changée ne s'écrit jamais comme
     validée.
  2. Tableau **Adéquation v2** ajouté au corps de l'opportunité s'il n'y est pas (`fiche set --ajout`, l'ancien
     tableau reste) : une ligne par exigence, must d'abord, ✅ colle · ⚠️ à défendre (la phrase à dire) · 🧪 à tester
     vite (le mini-test) · ❌ absent.
  3. La **réunion** `prevue` (date et heure de l'appel, participants) avec sa section `## Préparation` : en 10
     secondes · ce qu'ils cherchent · pitch de 30 s · où je colle et où je me défends · 3 preuves chiffrées ·
     questions pièges · mes questions · checklist J-0. La CLI refuse `prevue` sans `## Préparation`. **Date
     inconnue** : on la demande à l'utilisateur, rien n'est inventé ; la préparation attend dans
     `annexes/<opportunité>/preparation-AAAAMMJJ.md` (jamais le scratchpad) et l'action du dossier dit « Fixer la
     date de l'appel avec … » ; la date connue, la réunion naît de ce fichier.
  4. **Une seule action par dossier** : l'action ouverte de l'opportunité passe à « Préparer et tenir l'appel du
     <date> », revue à cette date (`solo update`) ; aucune action ouverte → une `ACT-SUIVI-…`. Contrôle :
     `fiche check` sans « ouverte sans action » ni « plusieurs actions ouvertes pour un même dossier » sur ce dossier.
- **`/rendez-vous entretien liste`** : les opportunités ouvertes après candidature (`_vues/candidatures.md`, après `solo
  index`), avec ce qui manque (annonce, tableau v2, préparation), la plus urgente en tête. Ne crée rien.
- **`/rendez-vous entretien test <n> <organisation>`** : le mini-test 🧪 n° n (ex. un petit RAG), guidé en 1 à 2 h. L'utilisateur le
  fait ; « 🧪 testé le … : ce qu'il a fait » s'ajoute à l'opportunité et à la préparation (`--ajout`).

**Les écarts de ses vitrines** (16/12, C-058 règle 5) : avant un entretien, lis `ecarts-vitrine.md` de son dossier
s'il existe ; un écart que le recruteur peut questionner (ce que dit son CV, que son assistant sait autrement) se
signale en une ligne, avec ce qu'il en a dit. Sa vitrine ne se corrige jamais sans sa demande.

## Ce qui ne se fait jamais, quel que soit le mode
- Inventer un fait, un chiffre, un outil « pratiqué », une date d'appel, ou une annonce disparue.
- Écrire à quelqu'un, postuler, toucher un profil (c'est Plume, Atout, l'utilisateur).
- Réécrire une préparation ou une `fiche-entretien.md` migrée : une mise à jour s'ajoute, datée.
- Éditer un frontmatter à la main ; ouvrir une deuxième action sur un dossier qui en a déjà une.
- Mettre sur une vitrine la préférence « accompagner plutôt que construire et maintenir », ou écrire ailleurs que dans
  la préparation l'argument « un CDI et mes affaires cohabitent ».
- « C-level », « développeur », une entorse aux garde-fous de discrétion de l'instance (`CLAUDE.md`, `60-strategie/discours/README.md`).

## Quand la proposer
- Un recruteur propose un échange, un screening, un entretien (mail repéré par `/inbox` ou Concierge, ou l'utilisateur le
  dit).
- L'utilisateur dit « j'ai un call avec… », « prépare-moi », « sur quoi je dois me défendre ? ».
- Après chaque envoi de candidature (`/opportunity`) : une ligne `/rendez-vous entretien liste` pour voir ce qui manque.
- **Après l'appel** (« mon rdv s'est bien passé ») : ce n'est plus `/rendez-vous entretien`, c'est **`/rendez-vous next <organisation>`**
  (la même réunion passe `tenue`, compte rendu, contacts, remerciement, option LinkedIn).
Une ligne : `/rendez-vous entretien <organisation>` + ce qu'elle produit (annonce archivée, tableau, réunion préparée) + l'agent
réveillé (Souffleur).
