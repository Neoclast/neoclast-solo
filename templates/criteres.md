# 🎯 Mes critères de recherche et la grille de tri

> **Source unique de la grille.** Radar (la veille), Atout (la candidature) et le skill `scoring` trient avec ce
> fichier, et seulement lui. Posé par ton assistant au premier tri (le {date}), à partir de ce que tu as dit à
> l'installation. Il se précise avec toi, ligne par ligne : une ligne « à préciser » donne À DISCUTER, jamais PASSE.
> Chaque offre se **présente** avec [`fiche-offre.md`](fiche-offre.md).

## Ce que tu cherches, dans tes mots
> « {recherche} »

Ce que tu fais et ton tarif, dans tes mots : « {offre} »

## La grille de tri : GO / À DISCUTER / PASSE

| Critère | GO | À DISCUTER | PASSE |
|---|---|---|---|
| **Contrat** | ce que tu as dit chercher ci-dessus | un contrat que tu n'as pas nommé | à préciser |
| **Rythme** | à préciser | temps plein ou partiel non dit | à préciser |
| **Lieu** | à préciser | lieu ou télétravail non affiché | à préciser |
| **Argent** | au niveau de ce que tu as dit | salaire ou tarif non affiché | sous ton plancher dit à l'installation |
| **Rôle** | ton métier, dit ci-dessus | un rôle voisin | hors sujet au titre |
| **Fraîcheur** | publiée depuis `fraicheur.max_jours` jours au plus (`config/jobs.yml`) | — | plus ancienne |
| **Expérience demandée** | à ta portée | non dite, ou au bord de la tienne | à préciser |
| **Accès** | candidature directe | par un cabinet ou une plateforme | à préciser |

## L'ordre de passage (il ne s'applique qu'aux survivants)
Lexicographique, sans additionner : contrat → argent → fraîcheur → accès direct → lieu → terrain.

## Les seuils (lus par le tri automatique : une seule source)
Le plancher CDI en euros bruts annuels (`null` = pas de plancher). Le changer ici suffit : le tri le lit ici.

```yaml
seuils:
  cdi_salaire_min: null
```
