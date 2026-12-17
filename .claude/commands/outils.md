---
description: "Les outils externes de ton assistant et tes comptes : ce qu'il sait de chaque outil (accès, plan gratuit, limites, coût), daté et revu ; la carte qui compare les outils d'une thématique selon ton intention ; et le registre de tes comptes et services (`comptes` : hébergement, base de données, envoi d'e-mails, paiement, domaines, dépôts, coffre des secrets — titulaire, facturation, offre, contrat de données, échéances, projets), lu avant toute proposition qui touche un compte. Jamais un secret. N'ouvre aucun compte, n'achète rien."
argument-hint: "[vide = le registre des outils · choisir <thématique> [initier|cout|capitaliser] · pour <commande> · compte (ou comptes) [pour <service ou projet> | scan <dossiers>]]"
---

# Commande : /outils

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml`. La loi est `config/outils.yml` ;
> les fiches de l'instance vivent dans `outils/` et remplacent les graines du moteur du même identifiant. La façon de
> présenter une carte est la skill `outillage` : tu la suis, jamais de mémoire.

## Le déroulé
1. **Le registre** : `python3 scripts/<cli>.py outils` — par thématique, les outils connus, leur relevé et son âge.
   Le montrer tel quel. Un outil « ⚠️ à revoir » a un relevé de plus de `veille_jours` jours, ou n'a jamais été relevé.
2. **Choisir** (`/outils choisir voix cout`, ou à la demande d'une autre commande) :
   `python3 scripts/<cli>.py outils choisir <thématique> --intention <intention>`, puis la skill `outillage` § « Ce que
   tu fais ». Pour une commande entière : `outils liste --pour <commande>`.
3. **Mettre une fiche à jour** (un outil découvert, un plan qui a changé, un essai fait) : tu cherches dans Context7, sinon
   dans la documentation officielle de l'outil, jamais de mémoire. Tu montres AVANT → APRÈS (plan, limites, coût, date du
   relevé, la page lue). Sur le « oui » de l'utilisateur seulement : un fichier au format `outils --aide-noter`, puis
   `python3 scripts/<cli>.py outils noter --file <fichier>`. Un refus n'écrit rien. Une valeur que la source ne donne
   pas reste absente : on n'invente ni un quota ni un prix.
4. **La veille** (due chaque mois par thématique en usage, signalée par `/routine-matin` et proposée par `/hebdo`) :
   `python3 scripts/<cli>.py outils veille` dit quelles thématiques sont dues et pourquoi. Pour chacune : relever les
   outils engagés ; chercher ce qui est apparu, **d'abord ce que Claude ou Codex savent faire sans outil externe**, puis
   les plans gratuits ; proposer AVANT → APRÈS et noter sur accord (geste 3) ; enfin
   `outils veille --faite <thématique> --constat "…"` (même « rien de neuf »). Refusé tant qu'un outil engagé reste à
   revoir : on ne déclare pas une veille qu'on n'a pas faite.
5. **Changer l'état d'un outil** (`a_l_essai`, `retenu`, `ecarte`) : la même fiche, renotée avec le nouveau `statut`,
   sur la décision de l'utilisateur.
6. **Mesurer** : chaque usage d'un outil externe se note — `outils mesure --file f.yml` (format : `--aide-mesure` :
   outil, commande, unités consommées, coût, note de 1 à 5 **dite par l'utilisateur**). `video rendu` note les siennes
   seul. `outils mesures` rend l'agrégat par thématique et par outil ; la note moyenne départage « capitaliser ». Un outil
   utilisé dans la période de veille compte comme engagé : sa veille est due quand son relevé périme.
7. **Ouvrir ou fermer un compte** : `outils compte ouvrir|fermer <outil>` donne les gestes jusqu'au bouton (page
   officielle, plan, `🔧 compte`, `🔧 cgu` ou `🔧 suppression`, où poser la clé d'API) et n'écrit rien. C'est
   l'utilisateur qui crée, accepte, supprime. Après SON geste seulement : la même commande avec `--fait`.
8. **La fin vérifiée** : `python3 scripts/<cli>.py done outils` (refuse une fiche mal formée ; un relevé périmé est une
   réserve, jamais un blocage).

Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Garde-fous
- Aucun compte ouvert ou fermé, aucune condition acceptée, aucun achat : l'assistant prépare jusqu'au bouton,
  l'utilisateur clique.
- Une clé d'API vit dans `.env.local` à la racine de l'instance (ignoré par git, `chmod 600`) ou dans l'environnement (Doppler en option), jamais dans une fiche ni dans `config/`.
- Une fiche d'outil externe dit ce qui part chez lui (`donnees_envoyees`, `localisation`, `conservation`,
  `entrainement`), relevé par la veille comme le reste ; inconnu = « veille à faire », jamais deviné.
- Le `detail` d'une mesure ne nomme aucun tiers.
- Un outil interne au LLM ou local passe avant un service externe, à service rendu égal.
- `config/outils-supports.yml` (les outils des supports, pour `/aligner`) est un autre catalogue : `/outils` n'y touche pas.

## Les comptes et les services : `/outils compte`

Le texte entier du registre des comptes (`config/infrastructure.yml`, la CLI `infra`), gardé tel quel. Les outils disent ce qu'un service sait faire ; les comptes disent ce que l'utilisateur en a déjà.

> **C-036 (09/12/2026)** — l'utilisateur fondateur : « Tu dois connaître parfaitement mon infrastructure globale […]
> pour toujours savoir exactement où on en est, plutôt que de te poser des questions » ; « je ne veux plus jamais voir
> d'hésitation » ; « ne jamais s'éparpiller et que les datas soient toujours au bon endroit ». Fini quand chaque
> compte qu'il utilise a sa ligne, que chaque trou a été posé une fois, et que rien n'est écrit sans sa source.

### Chaque fait vit à un seul endroit
- **Le projet fait foi sur sa technique** : sa déclaration (`INFRA.md` ou équivalent, dans son dossier) dit les
  services qu'il utilise. Le registre n'en garde que le chemin (`source`), jamais une copie.
- **Le registre fait foi sur ce qu'aucun projet ne sait** : le compte, son titulaire, sa facturation, son offre, son
  contrat de données, ses échéances, qui le partage — `config/infrastructure.yml`, écrit par la CLI seulement.
- **Les valeurs secrètes** restent dans son coffre (gestionnaire de secrets, `.env.local`) : le registre dit où les
  trouver, jamais leur valeur. La CLI refuse ce qui ressemble à une clé, et n'écrit rien.

### Avant toute proposition qui touche un compte
`python3 scripts/solo.py infra pour "<le service ou le projet>"` — puis tu pars de l'existant : « ton compte existe, il
est au nom de X, ce projet y entre comme Y, son contrat de données est rangé là ». « Rien au registre » n'est pas la
preuve qu'aucun compte n'existe : une question fermée, une fois, puis sa réponse s'écrit.

### Le déroulé
1. `python3 scripts/solo.py infra` : chaque compte, ses projets, ❓ les questions à poser, ⚠️ les écarts à sa règle,
   ⏰ les échéances des 30 jours, ⏳ les relevés anciens.
2. **Ses projets existants** (à l'installation, ou quand il le demande) : il désigne les dossiers ; tu lui montres la
   liste (les noms seuls) et il la valide. `infra scan <dossiers>` (lecture seule : rien n'est écrit, aucune valeur
   n'est lue, un fichier `.env` n'est jamais ouvert) rend ce que chaque projet déclare. La table « Comptes » d'un
   `INFRA.md` au gabarit du Product Builder IA est déjà lue, colonne par colonne vers le registre (ses `❓` sont les trous) : tu
   la reprends telle quelle. Tu lis toi-même les autres déclarations, puis tu rends **un seul écran**, projet par projet : chaque service, ce qui est certain, ce
   qui est un trou. Deux projets qui se contredisent sur un même compte : tu le dis, tu ne choisis pas.
3. **Les trous, en questions fermées, groupées, posées une fois** (« ce compte est-il au nom de ta société ? ») : le
   titulaire d'un compte n'est presque jamais écrit dans un projet. L'écran les groupe déjà (❓ À POSER : une question
   par sujet, une ligne par compte) ; sur chaque ligne, **ta réponse proposée**, déduite de ses fichiers (un projet
   perso, un compte en test, un service qui voit des adresses IP) et dite « proposée » : un « ok » les prend toutes
   (retour de pose du 09/12 : 30 lignes devenues 3 questions, réglées d'un mot). Sans réponse, note la question (`demandes`) : elle
   ne sera pas reposée. Une question sur **un projet** (un dossier qui t'est fermé : « quelle organisation, quelle
   région, quel coffre ? ») va dans `questions`, et s'éteint par `repondues`. Un compte **hors de sa règle**
   (`hors_regle`, et pourquoi : un service gratuit sans facture, le compte d'un client) ne pose pas la question du
   titulaire.
   **Le titulaire est l'entité** (la raison sociale), jamais la personne : celle qui la représente va dans
   `representant`. Une raison sociale pas encore vue reste un trou à confirmer, jamais un écart.
4. **Sur son oui**, le fichier (`solo infra --aide`), puis `python3 scripts/solo.py infra --dit <fichier>` (un refus
   n'écrit rien). Chaque ligne dit sa `source` et sa `certitude` : `vu` (dans sa console), `declare` (par un projet ou
   par lui), `a_confirmer`. Un champ faux s'efface sans retirer le compte : `titulaire: null`, avec sa `source`
   (l'ancienne valeur reste dans `effaces`). Une réponse sur parole n'abaisse jamais un compte vu : il reste `vu`, et
   ses champs dits sur parole sont nommés (`declares`). Un compte resté `declare`, ou un champ sur parole : 👁️ ; quand il ouvre la
   console de ce service, relis la ligne avec lui et passe-la en `vu` (une lecture, jamais une question de plus).
5. **Sa règle de titulaire**, s'il en a une (« tout compte qui encaisse ou facture porte le nom de ma société ») :
   `titulaire_attendu`. Les écarts s'affichent ; un compte qui n'est pas le sien le dit (`hors_regle`, et pourquoi).
   Corriger un réglage de compte est son geste, ou le tien sur son oui explicite, un réglage à la fois.

### Lire une console (sur son accord, dans son navigateur, en lecture seule)
Un champ de formulaire se constate **sur une capture d'écran**, jamais sur le texte de la page : la lecture du texte
ne voit pas ce qui est écrit dans un champ (premier essai du 09/12 : trois facturations déclarées « sans nom de
société » alors qu'elles étaient en règle). Avant de dire qu'un champ est vide ou faux, regarde-le.

### Garder le registre vrai
`infra scan` sans dossier relit ceux du registre et nomme 🔁 les déclarations modifiées depuis le relevé : proposé
chaque semaine dans `/hebdo`. Une alerte reçue d'un service (quota, clé qui expire, facture, sécurité) se rattache à sa
ligne : son échéance s'y écrit (`echeances`).

### L'écran de fin (5 lignes au plus)
```
🧩 COMPTES     {n comptes · m projets lus}
✅ CERTAIN     {ce qui est vu ou déclaré, avec sa source}
❓ À CONFIRMER {les questions posées, celles qui attendent}
⚠️ ÉCARTS      {à sa règle de titulaire, ou « aucun »}
⏰ ÉCHÉANCES   {ce qui tombe dans les 30 jours, ou « rien »}
```

### Ce qui ne se fait jamais
- Proposer d'ouvrir un compte sans avoir lu le registre, ni parler de contrat de données ou de RGPD à l'aveugle.
- Écrire une clé, un jeton, un mot de passe, ni ouvrir un fichier qui peut en porter.
- Deviner un titulaire, une offre ou un contrat : un trou reste un trou, dit comme tel.
- Recopier la technique d'un projet dans le registre : on pointe vers sa déclaration.
- Scanner un dossier qu'il n'a pas désigné, ou modifier un réglage de compte sans son oui explicite.
