---
description: "Fermer la journée : relecture calculée (priorités du matin, revues dues, ce qui attend un envoi, textes à capitaliser, agenda de demain), trois lignes de l'utilisateur, une issue par priorité et par revue due écrite par la CLI, fin vérifiée. N'envoie jamais."
argument-hint: "[vide = le soir du jour]"
---

# Commande : /evening-routine

> L'utilisateur, l'assistant et la commande sont nommés dans `config/instance.yml` ; les adresses dans `config/comptes.yml`.

> **Phase 5 de la migration** (spec `migration/05-soir.md`, validée par l'utilisateur le 30/10/2026 : « je veux continuer »
> = A sur Q1-Q5). Fini quand **le journal est écrit et les statuts à jour**. Cible : 5 minutes, moins de 10k tokens,
> un seul passage de jugement. Jours de semaine ; le soir du vendredi ouvre le matin du lundi.

## Ce qui fait foi (rien n'est recopié ici)
- **Les priorités du jour** : `_vues/brief-du-jour.md` (choisies au `/morning-routine`). Pas de matin aujourd'hui → réserve,
  seules les revues dues comptent.
- **Les revues dues** : `suivi/etat.json` (actions ouvertes, non bloquées, revue ≤ aujourd'hui).
- **Ce qui s'est passé** : les commits du jour, `journal/routine.md` (une ligne par commande finie).

## Le déroulé — cinq gestes
1. `python3 scripts/solo.py soir` : l'écran de relecture (8 lignes). Rien d'autre n'est lu par la session.
2. **Le filet du `greffier`** (Q5 A) : si « 🧬 À CAPITALISER » n'est pas à 0, réveiller `greffier` sur les textes
   envoyés aujourd'hui (constat « échange envoyé sans capitalisation » de `fiche check`), avant qu'ils refroidissent.
3. **L'utilisateur dit trois choses**, mot pour mot : ce qui a avancé · ce qui a bloqué (et pourquoi) · demain, d'abord. Puis,
   pour chaque priorité du matin et chaque revue due, la session propose une issue (la plus probable d'abord) et il
   tranche : `avancee <preuve> [prochaine revue]` · `reporter <date> <raison>` · `bloquer <ACT-…> <date> <raison>` ·
   `clore <preuve>`. Jamais de date ni de raison inventée : c'est l'utilisateur qui les donne. Par lots de 5.
   Une ligne « 🧪 ESSAI » (un skill qui progresse, 19/12) : sa question, une seule, mot pour mot ; sa réponse →
   `solo skill progres <skill> resultat <n> --dit "…"` avec `--valide`, `--laisse --raison "…"` ou `--pas-encore --le
   <prochaine occasion>`. Après un ✅, l'AVANT → APRÈS du skill (`appliquer <n> --regle "…"`), écrit sur son oui.
4. Le fichier (`solo soir --aide-issues`) dans `journal/soir/issues.yml`, puis
   `python3 scripts/solo.py soir --issues journal/soir/issues.yml` (un refus n'écrit rien ; un deuxième report
   d'affilée sans fait nouveau est refusé, `assume: true` seulement si l'utilisateur l'a dit), puis
   `python3 scripts/solo.py done soir` : code 0 obligatoire avant de rendre l'écran.
5. **Le travail du jour dans git, d'office** (28/11/2026 : 205 fichiers écrits par les commandes attendaient depuis un
   mois, à un clic de « tout annuler » ; séance d'essai du 05/12/2026, le testeur : « il va de soi que tu les
   enregistres, mais l'utilisateur n'a pas besoin de savoir qu'il y a 99 fichiers […] ils font partie de toi ») :
   `python3 scripts/solo.py enregistrer --tout`, sans rien demander. Puis **une phrase sur le travail, jamais un nombre
   de fichiers ni un nom de dossier technique** : ce qui a été créé ou changé pour lui aujourd'hui (« ton CV adapté, ta
   candidature et sa relance, ta formation sont sauvegardés »), lu dans le journal du jour. Une pièce personnelle
   (passeport, carte d'identité, RIB…) n'est jamais enregistrée : l'écran la nomme, la dire.

## L'écran de fin (6 lignes au plus)
```
🌙 SOIR — {date}
✅ AVANCÉ   {sa ligne}
⛔ BLOQUÉ   {sa ligne}
▶ DEMAIN   {sa ligne} — première candidate du /morning-routine
🔁 ISSUES   avancée {n} · reporté {n} · bloqué {n} · clos {n}
```
Fermeture : le bloc Sherpa en forme longue (§ 3 du contrat `socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md`).

## Ce qui ne se fait jamais
- Envoyer, ou rouvrir une passe du jour (`/inbox`, `/opportunity`, `/follow-up`…) : le soir relit, il ne refait pas.
- Écrire une « avancée » sans preuve, ou repousser une revue sans date ni raison.
- Éditer `etat.json`, le brief ou le journal du soir à la main pour faire passer `done soir`.
- Annuler des changements pour « remettre à zéro » : on enregistre, on n'efface jamais.
