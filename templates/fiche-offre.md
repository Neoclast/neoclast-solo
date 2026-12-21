# 🗂️ La fiche d'offre — le format de TOUTE offre proposée à l'utilisateur

> **Pourquoi (décision de l'utilisateur du 13/10/2026).** « Afin de rendre tout le travail plus palpable, prendre plus facilement
> des décisions et saisir toutes les opportunités, lorsque tu me proposes des offres, je veux toujours voir » : le
> provider, le contrat et ses conditions, le contexte et la mission, les responsabilités, l'environnement technique, le
> profil recherché et les qualités.
> **Source unique du format.** `radar` (la sélection), `atout` (la carte « j'y vais ? »), `/morning-routine` et
> les passes du courrier la **citent**, ils ne la recopient pas. Une offre se trie avec [`criteres.md`](criteres.md) ;
> elle se **présente** avec ce fichier.

## Quand
- **Chaque offre proposée** : chaque GO et chaque À DISCUTER d'une veille (`offres/veille/selection.md` et le rendu dans
  le chat), la carte « j'y vais ? » d'Atout, l'offre du rang 1 de `/morning-routine`.
- Un **PASSE** n'est pas proposé : il reste une ligne avec sa raison (et la ligne de la grille qui l'a fait tomber).
- **Toute offre soumise à une décision de l'utilisateur reçoit la fiche complète**, y compris un PASSE que Radar signale ou
  qu'une échéance oblige à trancher : sans l'intitulé et les principaux outils,
  l'utilisateur ne peut pas trancher.
- **Un tableau de veille rendu dans le chat** porte, sur chaque ligne, l'**intitulé exact** de l'annonce et ses
  **principaux outils à maîtriser** (3 au plus, marqués ✅ / ⚠️ selon la règle 7), même pour un PASSE.

## Le format
```
### {n}. {Entreprise} · {Poste}
🥇 Rang {n} — départagé ligne {k} ({critère : …})
📡 Provider : {Collective | LinkedIn | Indeed | WTTJ | Malt | Free-Work | France Travail | site de l'entreprise} · {URL}
🗓️ Publiée le {JJ/MM} (il y a {n} j) {· ⚡ à saisir} — ou « date non précisée dans l'annonce »
⭐ Note : {n}/10 — ✅ {ce qui colle, preuve sourcée} · ⚠️ {ce qui manque} · 📈 {+N avec {formation} ({durée}) | aucune formation ne la change}
📄 Contrat : {freelance | CDD {n} mois | mi-temps / temps partiel | CDI} · 💶 {TJM €/j | salaire brut annuel | « selon profil »}
🏠 Télétravail : {full remote | {n} j/sem sur site à {lieu} | non précisé dans l'annonce} · ⏳ {durée · démarrage · rythme}
🧭 Contexte et mission : {3 à 5 lignes : qui est le client, pourquoi il recrute maintenant, ce qu'il faut livrer}
🎯 Responsabilités : 1. … 2. … 3. … (3 au plus, les plus importantes)
🛠️ Environnement technique : à maîtriser : {…} · à connaître : {…}
👤 Profil recherché :
   • {compétence technique ou professionnelle}
   • … (3 à 5 puces)
🏅 Qualités : indispensables : {1 ou 2} · un plus : {1 ou 2}
✅ Pourquoi c'est pour toi : {1 ligne, avec la preuve sourcée} · ⚠️ Ce qui coince : {1 ligne, ou « rien de bloquant »}
🤝 Réseau : {quelqu'un de son réseau dans la boîte, ou « non vérifié »}
```

## Les règles
1. **Tout se lit dans l'annonce complète**, sur la plateforme (jamais sur l'extrait d'un mail d'alerte ni sur le titre).
2. **Rien n'est inventé.** Un champ que l'annonce ne donne pas s'écrit « non précisé dans l'annonce ». Le TJM non affiché
   s'écrit « selon profil » (la grille le lit au TJM de `criteres.md`, la fiche dit ce qui est affiché).
3. **Synthétiser, pas recopier** : la mission en 3 à 5 lignes, 3 responsabilités au plus, 3 à 5 puces de profil, 1 ou 2
   qualités par colonne. Les mots de l'annonce sont gardés quand ils comptent (un outil, une exigence, un chiffre).
4. **Le télétravail est toujours dit**, avec le nombre de jours sur site quand il est affiché (règle des 5 j/sem :
   `criteres.md`, ligne 7).
5. **« Ce qui coince » est honnête** : une exigence de la colonne À DISCUTER, un écart de profil, une fraîcheur
   douteuse. Une fiche sans « ce qui coince » sur une offre À DISCUTER est fausse.
6. **La carte « j'y vais ? » d'Atout** = cette fiche, puis la question « j'y vais ? ». Aucun fichier dans `offres/`
   avant son « j'y vais ».
7. **L'environnement technique se compare à SES outils** (13/10/2026) : ses outils favoris sont listés dans
   `criteres.md`. Un outil de l'annonce qu'il pratique est marqué ✅, un outil spécialisé qu'il ne pratique pas est marqué ⚠️ ;
   une mission **centrée** sur des outils ⚠️ est un PASSE (`criteres.md`, ligne 3), même s'ils s'apprennent vite.
8. **La date de publication est toujours en tête** (19/11/2026) : lue sur l'annonce complète, jamais devinée. Une
   offre de `fraicheur.a_saisir_jours` jours ou moins (`config/jobs.yml`) porte ⚡ « à saisir » ; au-delà de
   `fraicheur.max_jours`, elle n'est pas proposée (PASSE de fraîcheur, `solo jobs --verdicts` refuse de la proposer).
9. **La note sur 10 mesure l'accord entre ses CV et l'offre** (19/11/2026), lue dans les sources de preuve d'Atout
   (`.claude/agents/atout.md` § « Chaque preuve dit d'où elle vient ») : 9-10 = chaque exigence a sa preuve · 7-8 = un
   écart mineur · 5-6 = un écart qui se discute · 4 ou moins = plusieurs écarts. Elle est **toujours justifiée** (ce qui
   colle, ce qui manque) et dit si **une formation** la ferait monter (laquelle, combien de temps, de combien). Elle
   **informe sans reclasser** : la grille de `criteres.md` dit qui reste, l'ordre de passage dit dans quel ordre ; la
   note aide à choisir entre les GO.
10. **Contrôle** : dans une sélection, `grep -c '🛠️ Environnement' offres/veille/selection.md` = le nombre de GO et
   d'À DISCUTER.
