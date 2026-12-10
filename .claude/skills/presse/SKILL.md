---
name: presse
description: La forme d'un communiqué de presse, d'un dossier de presse et d'un pitch à un journaliste, telle que la presse les lit. Une seule façon d'écrire pour la presse, partagée par vibe (/presse) et plume (le mail qui accompagne l'envoi). Ne décide d'aucun fait, ne crée aucune fiche, n'envoie rien.
---

# Presse : ce qu'un journaliste lit, dans l'ordre où il le lit

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`. Le dossier de l'utilisateur, écrit `10-<prénom>/` ici, est `protagoniste.dossier` de `config/instance.yml`.

> Skill de l'équipe média (03/11/2026). Les **faits** viennent de la fiche venture, du manifeste et des documents
> fondateurs ; les **règles de discours** vivent dans `60-strategie/discours/medias.md` ; la **voix** dans
> `10-<prénom>/plume/ton-de-voix.md`. Ici : la forme, rien d'autre. Tu la lis à chaque texte, jamais de mémoire.

## Les dix secondes
Un journaliste lit le titre, le chapeau, puis cherche trois choses : **qui** (une personne, un fait de parcours), **quoi
de neuf** (une date, un lancement, un chiffre), **pourquoi ses lecteurs s'en soucient**. S'il ne les trouve pas dans
les dix premières lignes, il ne lit pas la suite. Tout ce qui suit sert ces trois réponses.

## La couche « envie » (03/11/2026 : « Dynamique, facile à comprendre et que les lecteurs puissent se projeter »)
Un texte conforme mais sans envie est refusé. Avant d'écrire, relis `60-strategie/presse/modeles/README.md` (les sept
procédés) et la section « Ce que publie ce média » de la fiche du média. Chaque communiqué contient :
1. **Une scène d'ouverture vraie**, datée et située, dans le métier du lecteur (un soir, un devis, un client). Donnée par
   l'utilisateur ou tirée d'une source ; si elle manque, c'est une question à l'utilisateur, jamais une invention.
2. **Un personnage** : l'utilisateur, et une personne type de l'équipe du lecteur (la cheffe de projet, le commercial), sans nom.
3. **Un avant/après par produit**, en une ou deux phrases chacun, dans les gestes du quotidien.
4. **Une preuve qu'on peut voir** : une démo, un prototype, un outil en ligne, un chiffre comparé à ce que le lecteur connaît.
5. **Une citation qui peut devenir un titre** : une conviction en une phrase, pas une description.
6. **Une chute qui révèle ou reste humble** (« la première marche »), jamais un superlatif.
7. **Un encadré « En pratique »** : liens (méthode, site, démo), visuels disponibles, contact.
Rythme : phrases courtes, un verbe d'action, une idée par phrase. Le premier paragraphe se publie seul, tel quel
(c'est ce que reprend la rubrique d'un média pro, 150 à 250 mots).

## Le communiqué (une page, 500 à 700 mots)
1. **La ligne d'en-tête** : `COMMUNIQUÉ DE PRESSE · {Ville}, le {date en lettres}`. La date est celle de la diffusion,
   donnée par l'utilisateur.
2. **Le titre** (une ligne) : le fait (qui fait quoi, pour qui), ou une phrase tournée vers le lecteur, dans ses mots
   (« Pilotez la sécu de vos événements avec Orrik »). Jamais une promesse creuse, pas de point final, pas de marque technique.
3. **Le chapeau** (gras, deux ou trois phrases) : le fait, la personne, ce que ça change pour le lecteur de ce média.
   Lu seul, il permet d'écrire une brève juste.
4. **La scène et le problème** (un paragraphe) : la scène vraie du métier, puis ce qu'elle coûte, dans les mots de la cible.
5. **Le récit** (deux à quatre intertitres) : la filiation de l'utilisateur, puis ce qu'il met en place, puis « et demain ».
   Chaque intertitre tient seul ; un paragraphe de 3 à 5 phrases sous chacun. Un terme technique (open source, agent)
   s'explique en une proposition, à sa première apparition, pour un lecteur qui ne le connaît pas.
6. **La citation** (une, de l'utilisateur, entre guillemets français, suivie de son nom et de son titre) : ce qu'il dirait à
   l'oral, pas une phrase de plaquette. Jamais inventée, jamais reformulée sans son GO.
7. **« À propos de {venture} »** (3 lignes, les mêmes d'un communiqué à l'autre tant que la fiche venture ne change pas).
8. **Contact presse** : nom, adresse e-mail, téléphone, site. Toujours les quatre.
Pas de prix, pas d'appel à candidatures, pas de « nous recrutons ». Les puces se limitent à l'encadré « En pratique » et
aux chiffres clés (un journaliste copie des phrases, pas des puces).

## Le dossier de presse (4 à 6 pages)
Un chapitre par question qu'un journaliste pose, dans cet ordre : **l'histoire** (le fondateur, la filiation, en une
page) · **le problème et pour qui** · **ce que c'est, en clair** (un schéma décrit en mots si besoin : la mémoire, les
agents, la méthode) · **comment ça se passe chez une entreprise** (sans grille de prix ; les étapes, les garde-fous,
ce que gardent les équipes) · **les chiffres et les dates** (sourcés : parcours, année de création, nombre
d'applications livrées si documenté) · **la vision** (« et demain ») · **les visuels disponibles** (liste, fournis
par l'utilisateur) · **À propos + contact presse**. Chaque page commence par sa conclusion en une phrase.
En plus, toujours : **un portrait** de l'utilisateur (une page, avec une scène de son ancien métier) · **les dates clés** (frise des
dates du récit, `60-strategie/discours/medias.md`) · **« une journée avec, une journée sans »** chez un client type de la cible ·
**les chiffres clés prêts à copier** (un encadré, chacun sourcé) · **la fiche pratique** (liens, démo, visuels, contact).

## Le pitch (le message qui accompagne l'envoi, 5 à 8 lignes)
1. Une première phrase sur **eux** : la rubrique, un article récent, ce que lisent leurs lecteurs (phrase vraie de la
   fiche du média, datée).
2. Le **fait** en une phrase (le titre du communiqué, dit simplement).
3. **Pourquoi leurs lecteurs** : une phrase.
4. La **proposition** : un échange de 15 minutes, une interview, un témoignage ; le communiqué en pièce jointe ou
   en lien ; les dates où il est joignable (données par lui).
5. Signature : nom, fondateur de {venture}, téléphone. Tutoiement ou vouvoiement : demandé à l'utilisateur au cas par cas.

## Ce qui disqualifie un texte presse
- Un titre qui promet (« révolutionne », « réinvente », « la première ») au lieu de dire le fait.
- Un texte sans scène, sans personnage, sans preuve qu'on peut voir : conforme, mais personne ne s'y projette.
- Un chapeau de plus de trois phrases, ou qui ne tient pas seul.
- Un chiffre sans source, une citation que l'utilisateur n'a pas dite, un client nommé.
- Un terme technique non expliqué pour la cible ; une marque technique en titre ou en chapeau.
- Un prix, une grille, une « suite payante », un « disponible / urgent ».
- Les tirets cadratins, les superlatifs, le jargon de cabinet, le mot « collaborateurs ».
