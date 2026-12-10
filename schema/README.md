# Schéma des fiches — neoclast-solo

Un fichier YAML par type de fiche. La CLI (`socle/`, futur `solo`) lit ces fichiers pour :
valider le frontmatter de chaque fiche (`check`), refuser une création incomplète (`add`), indexer les fiches
pour générer `_vues/`, et exiger qu'une fiche ouverte ait au moins une action ouverte dans `suivi/etat.json`.

Ces schémas sont ceux du moteur, sans nom de personne. Une instance peut en remplacer un, fichier par fichier, en
posant le sien dans `schema/` (ou `migration/schema/`, emplacement historique) : **champ par champ** (depuis le
10/12/2026) — un champ ou une clé que l'instance nomme remplace celui du moteur, le reste vient du moteur, `champ: null`
le retire. L'instance ne garde donc que ce qu'elle change (sa liste `projet`, ses mots) : un champ neuf du moteur
l'atteint sans geste. Un champ que l'instance renomme porte `alias: <nom du moteur>` : il remplace celui du moteur.
`solo fiche schema` montre ce que l'instance change ; `--alleger` le plan pour ne garder que ses écarts, `--ecrire` sur
son oui (la version allégée est vérifiée identique avant toute écriture).

| Fichier | Type | Dossier de données | Statut (vocabulaire) |
|---|---|---|---|
| `_socle.yml` | champs communs à toutes les fiches | — | — |
| `organisation.yml` | `organisation` | `70-organisations/<slug>/_fiche.md` | `actif · archive` (+ `etape_prospection` pour le pipeline intervention) |
| `opportunite.yml` | `opportunite` | `70-organisations/<slug>/AAAAMMJJ_<contrat>_<poste>.md` | `ouverte · close` ; le détail est dans `etape` |
| `echange.yml` | `echange` | `70-organisations/<slug>/echanges/AAAAMMJJ_<type>.md` (reçu : `AAAAMMJJ_recu-HHMM.md`) | `brouillon · envoye · recu` |
| `reunion.yml` | `reunion` | `70-organisations/<slug>/reunions/AAAAMMJJ_<objet>.md` | `prevue · tenue · annulee` |
| `personne.yml` | `personne` | `80-personnes/<slug>.md` | `actif · exclu · archive` |
| `venture.yml` | `venture` | `20-ventures/<slug>/_fiche.md` | `idee · actif · en_pause · archive` |
| `implication.yml` | `implication` | `30-implications/<slug>.md` | `actif · archive` |
| `catalogue.yml` | `catalogue` | `40-catalogue/<slug>.md` | `active · en_pause` |
| `cible.yml` | `cible` | `50-cibles/<slug>.md` | `active · archive` |
| `strategie.yml` | `strategie` | `60-strategie/<slug>.md` | `brouillon · active · obsolete` |
| `demande.yml` | `demande` | `demandes/AAAAMMJJ_<slug>.md` | `nouvelle · redigee · envoyee · close` |
| `veille.yml` | `veille` (digest) | `90-veille/digests/AAAA-MM-JJ.md` | `lu · a_lire` |

Conventions communes (`_socle.yml`) : frontmatter YAML en tête, `type` obligatoire, `statut` dans le vocabulaire
du type, `resume` d'une ligne, `cree` et `maj` au format `AAAA-MM-JJ`, liens entre fiches en `[[slug]]`,
**jamais de statut dans le nom du fichier ni dans un dossier**. Les actions restent dans `suivi/etat.json`
(schéma existant, inchangé) et pointent une fiche par `fiche: 70-organisations/<slug>/<fichier>.md`.
