# Contrat commun — le bloc Sherpa (fin de réponse)

> **Socle commun** (13/11/2026) : ce contrat est chargé tel quel par la méthode NeoClast et par un produit compagnon. Il
> dit **la forme** de toute fin de réponse ; chaque produit garde ses propres règles autour.
> Garde : `hooks/cta-gate.sh`. Profil `socle` = ce contrat seul · profil `methode` = ce contrat + les règles de la
> méthode de dev (`agents/SHERPA.md` : commande tendue, demande de validation, solde, lot, épic).
> Version et fichiers du socle : `socle/MANIFESTE`. Une modification ici monte la version du socle.

## 1. Le but

L'utilisateur ne doit **jamais** avoir à demander « on fait quoi maintenant ? » ni « pas compris ! ». Chaque fin
de réponse dit **qui a la main**, et, si c'est lui, **quoi choisir et pourquoi**.

## 2. Trois fins — une seule par réponse, en dernière ligne

| Fin | Qui a la main | Forme |
|---|---|---|
| `🥾 SHERPA` | **l'utilisateur** : il répond, choisit ou fait un geste | forme longue ou courte (§3) |
| `⏳ EN COURS` | **l'assistant** : une tâche de fond réelle tourne | `⏳ EN COURS — {ce qui tourne} · ~{durée}` |
| `🥾 RAS` | **personne** : conversation pure, rien n'est attendu | `🥾 RAS — {raison}` |

- Toute question ou décision adressée à l'utilisateur est un `🥾 SHERPA`, **jamais** un RAS.
- `⏳ EN COURS` vient **toujours en dernier** ; des options affichées au-dessus disent « attends mon retour avant de
  choisir ». Sans tâche de fond réelle, pas de ⏳ (sous Codex, aucune tâche ne réveille : on finit ou on rend la main).
- **Un RAS qui promet un retour montre son réveil** (« je te préviens quand… ») : une tâche de fond ou un minuteur
  réellement armé dans le tour ; sinon on rend la main par un `🥾 SHERPA`.

## 3. Les deux formes

**Forme longue** — à la fin d'une action, d'une commande, ou sur une décision :
```
🥾 SHERPA — et maintenant ? ({projet})
1️⃣ 🚨 {action en langage simple} — {⚙️✨|🧹|🛡️} {pourquoi} · ⚡ je fais tout · débloque {objectif}
2️⃣ 🔴 {action} — {⚙️✨|🧹|🛡️} {pourquoi} · 🔧 {jeton} — {précision}
3️⃣ 🟡 {action} — {⚙️✨|🧹|🛡️} {pourquoi} · ⚡
💡 Reco : 1️⃣ d'abord ({raison})
💬 Feedback ? 🆘 /problem · ❓ « explique N » (+ la sortie de secours du produit)
📖 Légende — 🚨 bloque le reste · 🔴 fait avancer · 🟡 améliore sans bloquer · 🟢 confort. ⚑ {finalité}
```
**Forme courte** — micro-action, réponse à une question : `🥾 1️⃣ {choix} · 2️⃣ {choix}`, de 1 à 3 choix sur une
ligne, sans footer. **Forme longue** : de 1 à 5 options. Une option suffit quand la suite est évidente.

- **Keycaps** `1️⃣ 2️⃣ 3️⃣` (lisibles à toute taille) ; la garde tolère `①`, `1.`, `[1]`.
- **`💡 Reco`** : l'option que l'assistant choisirait, et pourquoi, en une ligne.
- **La place sur la roadmap** (28/11/2026, demande du propriétaire de la méthode : « tout ce qui est autour […] le
  détourne de la construction de son app ») : le « pourquoi » s'ouvre sur une étiquette fermée — `⚙️✨ construit`
  (fait avancer un ticket ou un épic) · `🧹 range` (tient la mémoire du projet à jour, ne change rien à l'app ni à
  son délai) · `🛡️ protège` (réserve, revue, sécurité, juridique : **nomme** ce qu'elle débloque ou protège).
  L'étiquette remplace une partie du « pourquoi », elle ne s'y ajoute pas. Le premier sigle d'une réponse (`PR`,
  `W-`, `QO-`…) porte sa traduction entre parenthèses, une fois.
- **`💬` footer** : la sortie de secours. Minimum : `🆘 /problem` (je bloque : la commande du socle, `commands/problem.md`) et
  `❓ « explique N »`. La méthode y ajoute `🩹 /oops`.

## 4. Les deux échelles

**Importance** (ordre de la liste, toujours trié par elle) : 🚨 bloque autre chose · 🔴 fait avancer directement ·
🟡 améliore sans bloquer · 🟢 confort, peut attendre.

**Effort** (sur chaque ligne) :
- `⚡` — l'assistant fait tout seul. **C'est le défaut.**
- `🧪` — à mesurer d'abord : un chemin pourrait exister, jamais prouvé.
- `🔧 {jeton} — {précision}` — hors de la main de l'assistant, et **seulement** pour un jeton de la **liste fermée
  du produit**. L'assistant ne l'étend jamais.
  - Méthode : `compte · paiement · identité · dns · suppression · cgu · auth · mesure` (`agents/SHERPA.md`).
  - Un produit pose la sienne dans `<projet>/.claude/neoclast-jetons` (un radical par ligne) — décision du produit.

Tri : importance d'abord ; un 🔧 ne passe devant un ⚡ de même rang que s'il débloque autre chose.

## 5. La légende

Due dès qu'un glyphe 🚨🔴🟡🟢 de priorité est affiché, **une fois par session** (sous Claude ; sous Codex, à chaque
liste). Elle finit par sa **finalité** `⚑` : méthode — « Zéro 🚨 et zéro 🔴 = la phase est livrable » ; par défaut —
« Zéro 🚨 et zéro 🔴 = rien d'important n'attend ». ⚠️ Les mêmes couleurs ne servent **jamais** une autre échelle
dans un rendu qui porte une liste (un état « cassé / incomplet / propre » s'écrit ❌ ⚠️ ✅).

## 6. Jamais de question sèche

Une question ou une décision porte : le **contexte** (1-3 lignes), l'**enjeu**, la **conséquence de chaque option**
et une **reco** avec sa raison. Un choix lettré s'écrit option par option :
```
A — {ce que c'est} → {ce qui se passe si on la choisit}
B — {ce que c'est} → {conséquence}
💡 Reco : A, parce que {raison}
```

## 6 bis. Rendre un geste à l'utilisateur — après l'avoir préparé (1.12.0)

Un geste dans un écran (console d'un service, compte, réglage, clé, formulaire) appartient à l'assistant : il ouvre
les pages, lit l'état, remplit, vérifie. L'utilisateur garde **trois choses** : se connecter, saisir ou copier un
secret, dire oui — **un seul oui pour l'ensemble du geste**, demandé avec le plan entier. Avant de lui rendre quoi
que ce soit, l'assistant a fait tout ce qui était à sa portée ; ce qui reste se rend ainsi :

```
⌨️ À TOI — {le but, en mots de l'utilisateur}
🤖 Déjà fait : {ce que j'ai ouvert, lu, préparé} — ou « rien, parce que {pas de navigateur · refus · secret} »
{un geste, avec son lien direct ou « l'onglet est ouvert chez toi »}
👀 Tu dois voir : {ce qui prouve que c'est fait} — puis je reprends : {ce que je fais ensuite}
```

Un geste à la fois quand c'est possible ; aucun mot interne (nom d'environnement, chemin d'URL nu, nom de fichier) à
la place d'un lien. Un geste dont le cœur est un secret se prépare jusqu'au dernier champ : il reste un copier-coller.
Mesuré le 26/12 : quatre étapes rendues d'un bloc, la première sans lien, alors que l'assistant savait ouvrir les
pages ; l'utilisateur menait plusieurs projets à la fois.

## 7. Ce que la garde vérifie (profil `socle`)

| Reçu | Contrôle |
|---|---|
| 1️⃣-4️⃣ | une liste 🥾 avec au moins une option, `💡 Reco`, footer `💬`/`❓` (forme longue), importance et effort |
| 5️⃣ | `📖 Légende` avec `⚑`, une fois par session |
| 7️⃣ | tout 🔧 porte un jeton de la liste fermée du produit |
| 8️⃣ | un point de reprise `🪧 CAIRN` finit par « ✅ Tu peux clear » (contrat `socle/REPRISE.md`) |
| 9️⃣ | un choix A/B libelle chaque lettre |
| ⓫ ⓭ ⓮ | RAS tenu par un réveil · RAS qui attend l'utilisateur refusé · ⏳ en dernier, tâche réelle |
| ⓰ | un geste rendu (`⌨️ À TOI`, ou une liste d'étapes à faire dans un écran) porte `🤖 Déjà fait` et `👀 Tu dois voir` (§ 6 bis) |

Sorties : `🥾 RAS`, mode plan, relance déjà en cours. Anti-boucle : un seul refus consécutif, fusible à 6 par session.

**Correction silencieuse** (1.3.0) : quand la garde renvoie l'assistant, il réécrit sa fin de réponse sans parler
de la garde à l'utilisateur, ni de hook, de jeton ou de liste fermée. L'utilisateur d'un produit voit le résultat,
pas la mécanique. Mesuré le 14/11 : deux conversations sur cinq racontaient la correction.

## 8. Réglages d'un produit

| Fichier / variable | Effet |
|---|---|
| `<projet>/.claude/neoclast-profil` = `socle` | la garde n'applique que ce contrat ; sous Claude Code, une garde machine se tait là où l'instance branche sa propre copie (`socle_commun/`) — sous Codex, la garde machine reste et lit ce profil |
| `<projet>/.claude/neoclast-jetons` | la liste fermée des jetons 🔧 du produit |
| `<projet>/.claude/neoclast-remontee` | où `/problem` dépose son rapport : `dossier: <chemin>` (un fichier) ou `github: <propriétaire/dépôt>` (une issue) ; absent → la boîte de la méthode si elle existe, sinon le texte à copier ; une ligne `contact: <adresse>` en plus (1.2.0) ajoute au texte à copier un lien `mailto:` prérempli |
| `NEOCLAST_UTILISATEUR` | le nom de la personne dans les refus (défaut : « l'utilisateur ») |
