# Socle local du moteur solo, prototype 0.2.0

Ce dossier rassemble du code et un contrat génériques, séparés des données de l'instance personnelle.
Il peut être copié seul et fonctionner sur une instance compatible : ce parcours est testé avec des données
fictives. Il constitue l'extraction préparatoire au futur dépôt indépendant, **pas une publication du dépôt privé**.
Aucune installation de bibliothèque, aucun service en arrière-plan, aucune notification ou action externe.

## Contenu

- `manifest.json` : version du socle, du protocole et du schéma d'instance supporté.
- `tracking.py` : moteur local du suivi, extrait de la phase 1 ; l'opérateur et sa politique sont des paramètres
  de l'instance, pas une identité intégrée au code.
- `install.py` : plan, préparation privée, pose, diagnostic, retrait et reprise après interruption.
- `project.py` : dépôt local d'une note et lecture de son reçu filtré.

`scripts/solo.py` est l'entrée du moteur ; une instance peut lui donner un alias à son nom (`scripts/<cli>.py`,
`cli:` dans `config/instance.yml`), avec son entrée de raccordement.

## Préparer pendant qu'un projet travaille

```sh
python3 socle/install.py plan --instance <instance> --project <projet> --project-id <id>
python3 socle/install.py stage --instance <instance> --project <projet> --project-id <id>
```

`plan` ne change aucun fichier du projet ou de l'instance. `stage` écrit seulement le candidat dans l'instance
privée, sous `demandes/_installations/<id>.prepared.json`. Aucun état « installé » n'est annoncé.
Le candidat contient les différences et les copies nécessaires à l'examen, il n'est pas à publier ni à versionner.
Un projet dont les cibles ont des changements non reconnus, indexés ou non, est reporté ; les fichiers métier
hors périmètre ne bloquent pas la préparation.

## Poser quand les instructions ne sont plus en cours d'édition

```sh
python3 socle/install.py install --instance <instance> --project <projet> --project-id <id> --project-idle
python3 socle/install.py doctor --instance <instance> --project <projet> --project-id <id>
```

`--project-idle` confirme une fenêtre sans session/éditeur modifiant les cibles. **Un arbre Git propre ne suffit
pas à établir cette condition.** L'outil ne sait pas détecter toutes les sessions ni leur lecture effective des
instructions. Ne pas mettre ce drapeau pour forcer une installation pendant le travail d'une autre session.

L'outil revérifie les contenus avant les écritures, utilise un verrou coopérant et conserve une transaction
privée. Ce n'est pas une primitive atomique de comparaison/remplacement entre écrivains indépendants : une
session qui ignore le protocole pourrait écrire entre le contrôle et le remplacement. La fenêtre de repos
est donc une condition opérationnelle, pas une garantie déduite du verrou.

La pose crée `.solo/project.json`, `SOLO.md` (noms du protocole de raccordement, gardés tels quels) et un petit bloc balisé dans les instructions du projet.
Aucun override ni règle globale n'est installé. Les fichiers métier, index Git, hooks et permissions restent
hors du périmètre de mutation.

### Source Claude et entrée Codex générée

Si `AGENTS.md` suit le pipeline `orchestrateur-codex.sh`, fournir explicitement
`--generator <chemin-vers-orchestrateur-codex.sh>`. La source est modifiée sur copie, l'entrée Codex générée et
vérifiée avant la pose. La partie propre à Codex est conservée. Un projet Claude sans entrée Codex exige ce
générateur pour créer la seconde entrée ; aucune compatibilité Codex n'est prétendue en lisant CLAUDE en secours.
Un autre pipeline de génération doit recevoir son adaptateur ; ce prototype ne l'adopte pas implicitement.

Pour des instructions autonomes existantes, le bloc est ajouté dans chaque entrée présente. Sans instructions,
une entrée `AGENTS.md` est créée. Le code ne déclare pas un agent Claude autonome installé dans ce dernier cas.

## Mise à jour, retrait et reprise

Une seconde pose identique ne duplique rien. Une version nouvelle se pose avec `install` après diagnostic et
examen des cibles. `doctor` signale les fichiers gérés altérés et une version différente ; il ne les répare pas.

```sh
python3 socle/install.py uninstall --instance <instance> --project <projet> --project-id <id> --project-idle
python3 socle/install.py recover --instance <instance> --project <projet> --project-id <id> --project-idle
```

Le retrait enlève le bloc et les fichiers intégralement gérés restés identiques. Il conserve les ajouts extérieurs
au bloc, régénère Codex si nécessaire et ne restaure jamais aveuglément tout le fichier source d'origine.
`recover` restaure une transaction interrompue seulement si toutes ses cibles correspondent encore à un état
attendu avant/après pose. Sinon il refuse pour préserver le travail extérieur. Un verrou résiduel demande une
vérification de l'activité, jamais un effacement automatique. Aucun reset, checkout, add ou commit Git produit.

## Transmettre et consulter

Depuis un projet raccordé, utiliser son emplacement de socle configuré :

```sh
python3 <socle>/project.py --config .solo/project.json submit --id LIA-AAAAMMJJ-PROJET-SUJET --note <note-locale>
python3 <socle>/project.py --config .solo/project.json status --id LIA-AAAAMMJJ-PROJET-SUJET
```

Une note est publiée atomiquement avec création exclusive, puis indexée par le moteur de confiance du socle.
Un échec d'indexation conserve la note et la laisse visible au contrôle de routine ; l'erreur ne vaut pas réception
confirmée. Aucun diagnostic privé des autres projets n'est renvoyé au producteur.
Les actions archivées restent visibles dans le reçu par leurs métadonnées, sans lecture de leur historique.

Le client vérifie la configuration contre le reçu privé et le dossier raccordé. Il exécute le moteur du socle,
jamais un script choisi dans les données transmises. Le retour filtre les autres projets, contacts, sources et
prochaines étapes privées. **Ce client local n'est pas une barrière système** contre un processus disposant déjà
des mêmes accès disque : authentification distante et isolation entre utilisateurs ne sont pas implémentées.
Une app hors de cette machine nécessitera un autre transport, hors de cette phase.

Les notes sont des données à examiner. Elles ne donnent aucun mandat d'envoi ni de publication et ne modifient
pas la politique de l'instance. Un raccordement sur disque ne prouve pas son adoption par une session déjà ouverte.

## Validation du prototype

Les scénarios utilisent des projets et instances temporaires : pose, seconde pose, mise à jour, retrait,
génération Codex et conservation de sa partie propre, refus de cible modifiée et de lien symbolique, coupure,
reprise refusant un écrasement extérieur, configuration substituée, réception, doublon, reçu filtré et copie
autonome du socle.
