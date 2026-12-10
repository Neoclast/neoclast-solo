# Contribuer à solo

Lu par `/contribute` (`$contribute` sous Codex). Le circuit d'envoi est commun à tous les produits ; ce fichier dit
seulement ce qu'est une contribution utile pour un assistant créé à partir de solo.

**Par défaut, tout reste ici.** Un skill, une commande ou un agent que l'assistant crée pour toi est personnel : rien
ne part, jamais automatiquement. Une proposition aux autres utilisateurs ne se prépare que si tu le demandes, et
rien ne s'envoie sans ton accord sur le texte exact.

## Savoir local

« Garde ça pour moi » range le savoir dans la **zone personnelle** de l'instance, déclarée au registre
`config/perso.yml` :

- un savoir-faire que l'assistant doit rejouer → un skill personnel `.claude/skills/<nom>/SKILL.md` (vrai fichier,
  même sous Codex : l'inscription pose son pointeur), écrit avec le skill creator natif du harnais ;
- puis l'inscription, par l'assistant lui-même :
  `python3 scripts/{cli}.py perso inscrire .claude/skills/<nom> --quoi "…" --pourquoi "…"`.

La mise à jour du moteur n'y touche jamais ; elle signale seulement si solo sait désormais faire la même chose.

## Contribution utile

Une capacité que d'autres utilisateurs de solo voudraient aussi : une commande, un skill, une règle d'une commande
existante. Elle contient :

- **le besoin**, en une phrase, tel qu'un utilisateur le dirait ;
- **ce que l'assistant fait**, étape par étape ;
- **ce qu'il ne fait jamais** (envoyer, publier, payer sans accord…) ;
- **le module visé** de `modules.yml`, ou « nouveau module » ;
- **le cas qui l'a fait naître**, décrit sans nom (« une boutique en ligne qui relance ses paniers abandonnés »).

## Toujours privé

- les fiches de l'instance (organisations, personnes, opportunités), le suivi, le journal, la boussole ;
- `config/` (comptes, boîtes, libellés, le registre perso lui-même) et `.env.local` ;
- les adresses e-mail, les noms de clients, de contacts, d'entreprises et de projets, les montants réels ;
- le contenu d'un mail, d'un document ou d'une page lus par l'assistant ;
- le prénom de l'utilisateur, sauf s'il demande à être crédité.

## Déjà connu

Avant l'aperçu, chercher sans rien demander, puis lire ce qui ressort :

- un module qui répond déjà : `python3 scripts/{cli}.py modules --pour "<le besoin>"` ;
- les commandes et skills du moteur : `grep -ril "<mot clé>" .claude/commands/ .claude/skills/` ;
- la zone personnelle : `python3 scripts/{cli}.py perso`.

## Exemple

> **[contribution] Relancer un devis resté sans réponse**
> Module visé : pipeline.
> Besoin : « un devis envoyé il y a dix jours n'a pas de réponse, rappelle-le-moi et prépare la relance ».
> L'assistant date une échéance à l'envoi du devis, la remonte dans /relance à J+10, et rédige une relance courte en
> brouillon qui rappelle l'objet et propose un créneau. Il n'envoie jamais. Cas : un artisan qui perdait des devis
> faute de relance.
>
> *(Exemple de forme seulement, fictif.)*
