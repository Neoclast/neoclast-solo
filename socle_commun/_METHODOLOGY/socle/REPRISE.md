# Contrat commun — le point de reprise (avant un clear ou une compaction)

> **Socle commun** (13/11/2026) : chargé tel quel par la méthode NeoClast et par un produit compagnon. Il dit la part
> **commune** du point de reprise ; la méthode y ajoute ses rubriques (réconciliations, tickets, épics, bilan —
> `agents/CAIRN.md`). Gardes : `hooks/cta-gate.sh` (reçu 8️⃣) et `hooks/contexte-gate.sh` (rappel au seuil).
> Version et fichiers du socle : `socle/MANIFESTE`.

## 1. Quand

- **Seulement** sur une compaction survenue ou imminente, ou sur un signal de l'utilisateur (« clear », « on perd
  le fil », « faisons un point », « je pars »). Une conversation longue ne suffit jamais.
- Au seuil de contexte, `contexte-gate.sh` relance **une fois**, au moment le moins cher : juste après un commit
  (dépôt sans tickets : tout commit est une fin d'action), ou au plafond dur (seuil + 150k).

## 2. L'invariant

1. **Persister d'abord** dans les sources de vérité du produit (fichiers d'état, notes, décisions).
2. `NEXT_SESSION.md` **ne porte pas la vérité, il y renvoie** ; il est **écrasé** à chaque point, jamais daté.
3. Le clear n'est **jamais retenu** : une fois persisté, l'assistant le dit lui-même, sans qu'on le demande ; toute
   retouche restante est faite dans le même tour.
4. **Le dernier sujet d'abord** (retour d'une instance, 17/12 : un chantier dit juste avant le clear avait disparu de
   la reprise — « c'est là-dessus que je voulais avancer avant de partir ») : avant d'écrire, relire les derniers
   messages de l'utilisateur ; le sujet du dernier échange, même non conclu, ouvre l'ordre du jour de la reprise.

## 3. Le rendu

```
🪧 CAIRN — point de reprise {projet}
📌 À ne pas perdre  — chaque décision ou info née pendant la session + OÙ elle est écrite
🗓️ Ordre du jour    — tableau trié au format Sherpa (rang 🚨🔴🟡🟢 · item · statut prêt/à décider · qui · effort ⚡/🔧)
                      + 💡 Reco « par quoi je commencerais »
🗃️ Fichier de reprise — OUI (NEXT_SESSION.md écrasé) · NON (tout est inline)
```
Le titre s'écrit tel quel, `🪧 CAIRN — …` (la garde lit le gras, mais c'est la forme du contrat). Puis, hors du bloc :
0. **Le pas-à-pas, en trois gestes** (séance d'essai du 07/12 : « on ne me montre même pas de taper le slash clear et
   ensuite de me dire qu'est-ce que je fais ») : ① taper `/clear` puis Entrée — la conversation se vide, rien n'est
   perdu ; ② coller la ligne ▶ et l'envoyer ; ③ ce qui se passe ensuite (l'assistant relit sa note, montre l'ordre du
   jour, on reprend là où on s'est arrêtés). Toujours, pas seulement la première fois.
1. **La ligne ▶** — une ligne d'action prête à coller après le clear (ce qu'on lance, le fichier lu d'abord). Elle
   ouvre aussi `NEXT_SESSION.md` sous `## ▶ À COLLER APRÈS LE CLEAR`, dans un bloc de code.
2. **Dernière ligne, toujours** : `✅ Tu peux clear — NEXT_SESSION est propre, à tout de suite.`
   (sans fichier : `✅ Tu peux clear — tout est inline, à tout de suite.`)

Rien à figer : `🪧 CAIRN — RAS. Micro-session sans décision nouvelle : rien à persister.`

## 4. Le prompt de reprise (dans `NEXT_SESSION.md`)

Auto-suffisant : il fait **relire** les sources de vérité, **vérifier** l'état (git propre, ce qui est en cours),
**afficher l'ordre du jour** priorisé avec sa `💡 Reco`, et **finit par « par quoi on commence ? »** — puis attend.
Cette question porte **le bloc de fin complet du premier coup** (`SHERPA-FORMAT.md` : chaque option avec son
importance et son effort ⚡/🔧, la `💡 Reco`, le pied `💬`, la `📖 Légende` si des glyphes d'importance apparaissent) :
jamais une liste nue que la garde ferait réécrire sous les yeux de l'utilisateur (séance d'essai du 07/12, deux
reprises sur deux).

## 5. Ce que la garde vérifie

- **8️⃣** (`cta-gate.sh`) : un `🪧 CAIRN` non-RAS finit par « ✅ Tu peux clear » ; la phrase « NEXT_SESSION est
  propre » est refusée si le fichier n'a pas été modifié dans les 20 dernières minutes — c'est un constat, pas une
  promesse.
- **Rappel au seuil** (`contexte-gate.sh`) : un seul rappel, réarmé quand le contexte repasse sous le seuil ; le
  seuil se règle par `CONTEXTE_SEUIL` (défaut 450k, 430k sous Codex ; la méthode le lit dans son profil de travail).
