"""Le premier branchement du courrier, écrit dans les consignes de l'instance (CLAUDE.md, AGENTS.md § Courrier).
Sorti d'`init.py` le 02/12/2026 (F3 du premier contact) : lancé par la phrase de l'utilisateur, jamais exigé à
l'installation, et précédé de la création de la clé Google, guidée."""
from __future__ import annotations

import connecteur_google


ETAPE0_COURRIER = """
Quand {prenom} dit « {phrase} » (ou le demande autrement), la session suit ces pas **un à la fois** : elle dit le
geste, attend que {prenom} dise « fait », puis passe au suivant. Rien n'est exigé à l'installation ni au premier
`{matin}`. Elle ne demande, ne lit ni ne répète jamais une clé : c'est {prenom} qui la colle.
0. **Créer la clé Google** (une fois, une dizaine de minutes, gratuit), connecté au compte Google de la boîte :
   a. créer un projet : https://console.cloud.google.com/projectcreate (nom libre, par exemple « assistant ») ;
   b. activer Gmail (https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com) et l'agenda
      (https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com) ;
   c. l'écran de consentement (OAuth consent screen) : https://console.cloud.google.com/apis/credentials/consent ,
      type « Externe », un nom et l'adresse de {prenom} ; puis dans « Audience », ajouter chaque boîte aux
      « Utilisateurs tests » (test users) — l'application reste en mode « Test », c'est normal pour un usage personnel ;
   d. la clé : https://console.cloud.google.com/apis/credentials → « Créer des identifiants » → « ID client OAuth »
      (OAuth client ID), type « Application de bureau » (Desktop app) ; Google affiche l'ID client et le code secret,
      que {prenom} garde ouverts pour le pas 1."""


def branchement_courrier(cli: str, prenom: str, harnais: str = "claude") -> str:
    """Les gestes du premier branchement du courrier, dans l'ordre (mesurés au premier passage réel du 08/11/2026 ;
    sous Codex le 18/11 : les clés passent par l'environnement, pas par un fichier de réglages). Depuis le 02/12 (F3
    du premier contact) : lancé par la phrase de l'utilisateur, jamais exigé à l'installation, et précédé de la
    création de la clé Google, guidée."""
    etape0 = ETAPE0_COURRIER
    if harnais == "codex":
        return f"""
## Courrier : le premier branchement (une fois, dans cet ordre)
{etape0.format(prenom=prenom, phrase=connecteur_google.PHRASE, matin="$morning-routine")}
1. **Clés Google** : le connecteur Gmail (`.codex/config.toml`, serveur `workspace-mcp`, lancé par
   `scripts/connecteur_google.py`) lit `GOOGLE_OAUTH_CLIENT_ID` et `GOOGLE_OAUTH_CLIENT_SECRET` dans `.env.local` à la
   racine de l'instance (ignoré par git, `chmod 600 .env.local`). `solo init` ne les écrit jamais (secrets) : {prenom}
   les y pose, une ligne `NOM=valeur` chacune ; la session lance
   `python3 scripts/{cli}.py init . --maj-reglages` (le connecteur ne s'inscrit qu'alors), puis {prenom} relance la session. Elles ne vont qu'au connecteur.
2. **Testeurs Google** : tant que l'application Google est en mode « Test », chaque boîte doit figurer dans
   « Audience → Utilisateurs tests » de la console Google Cloud, sinon « Erreur 403 : access_denied ».
3. **Connexion** de chaque boîte par le connecteur Gmail (lien Google, compte choisi par {prenom}).
4. **Scripts Gmail** : `libelles`, `scripts/tri.py`, `scripts/done.py`, `jobs` et `veille` joignent Gmail ; si le bac
   à sable de Codex refuse le réseau, la session donne la commande exacte que {prenom} lance avec `!`, par exemple
   `! python3 scripts/{cli}.py libelles`. Jamais de conseil d'élargir le bac à sable.
5. **Libellés** : `python3 scripts/{cli}.py libelles` liste ceux qui manquent ; sur l'accord de {prenom}, la session les
   crée par le connecteur ; puis `python3 scripts/{cli}.py libelles --ecrire` (plus aucun jeton `<id:…>`).
6. **Tri à blanc** : `uv run -q --python 3.12 scripts/tri.py`, rien n'est déplacé ; {prenom} lit où irait chaque fil.
   **Seulement ensuite**, `$inbox`.
"""
    return f"""
## Courrier : le premier branchement (une fois, dans cet ordre)
{etape0.format(prenom=prenom, phrase=connecteur_google.PHRASE, matin="/morning-routine")}
1. **Clés Google** : le connecteur Gmail (`.mcp.json`) lit `GOOGLE_OAUTH_CLIENT_ID` et `GOOGLE_OAUTH_CLIENT_SECRET`
   (client OAuth « application de bureau » du projet Google de {prenom}), dans `.env.local` à la racine de l'instance
   (ignoré par git, `chmod 600 .env.local`), par `scripts/connecteur_google.py`. `solo init` ne les écrit jamais
   (secrets) : {prenom} les y pose, une ligne `NOM=valeur` chacune ; la session lance
   `python3 scripts/{cli}.py init . --maj-reglages` (le connecteur ne s'inscrit qu'alors), puis {prenom} relance la session. Elles ne vont qu'au connecteur.
   Sans elles, le lanceur ne démarre pas le connecteur et dit laquelle manque et où la poser (jamais sa valeur).
2. **Testeurs Google** : tant que l'application Google est en mode « Test », chaque boîte doit figurer dans
   « Audience → Utilisateurs tests » de la console Google Cloud, sinon « Erreur 403 : access_denied ».
3. **Connexion** de chaque boîte par le connecteur Gmail (lien Google, compte choisi par {prenom}).
4. **Scripts Gmail par `!`** : `libelles`, `scripts/tri.py`, `scripts/done.py`, `jobs` et `veille` joignent Gmail par
   une bibliothèque qui ne passe pas le relais réseau du bac à sable de Claude. La session tente une fois ; au refus,
   elle donne la commande exacte que {prenom} lance avec `!`, par exemple `! python3 scripts/{cli}.py libelles` ou
   `! uv run -q --python 3.12 scripts/tri.py`. Jamais de conseil d'élargir le bac à sable.
5. **Libellés** : `python3 scripts/{cli}.py libelles` liste ceux qui manquent ; sur l'accord de {prenom}, la session les
   crée par le connecteur ; puis `python3 scripts/{cli}.py libelles --ecrire` (plus aucun jeton `<id:…>`).
6. **Tri à blanc** : `uv run -q --python 3.12 scripts/tri.py`, rien n'est déplacé ; {prenom} lit où irait chaque fil.
   **Seulement ensuite**, `/inbox`.
"""
