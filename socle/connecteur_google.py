#!/usr/bin/env python3
"""Le lanceur du connecteur Google (`workspace-mcp`) : ses clés viennent du point de lecture unique (`cles.py`).

Avant le 25/11/2026, solo disait de poser `GOOGLE_OAUTH_CLIENT_ID` et `GOOGLE_OAUTH_CLIENT_SECRET` dans le bloc `env`
de `.claude/settings.local.json` (Claude Code) ou de les exporter dans le terminal (Codex, `env_vars`) : la seule
exception à la règle « secrets 100 % locaux », et elle mettait les deux clés dans l'environnement de CHAQUE commande
de la session. Désormais `.mcp.json` et `.codex/config.toml` lancent ce script, qui lit les deux clés par `cles.cle`
(l'environnement, sinon `.env.local` de l'instance, refusé s'il n'est pas sûr) puis se REMPLACE par le serveur
(`os.execvpe`) : les clés ne vivent que dans le processus qui en a besoin, et nulle part ailleurs.

Appel : `python3 <instance>/scripts/connecteur_google.py uvx --quiet workspace-mcp@… --permissions … --disabled-tools …`
— la commande du serveur reste écrite en clair dans la configuration (la barrière d'envoi s'y lit), le lanceur n'y
ajoute que les deux clés. Une valeur n'est jamais affichée : les messages citent le nom et le fichier.

Sans dépendance (bibliothèque standard seule).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cles  # noqa: E402

CLES = ("GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET")
# La phrase qui lance le branchement guidé du courrier (F3 du premier contact, 02/12/2026) : dite par l'accueil, le
# brief et les consignes de l'instance, toujours la même.
PHRASE = "branche ma boîte"
# Le serveur : lecture et brouillons seulement, envoi et filtres désactivés DANS le serveur (même barrière sous les deux harnais).
ARGS = ["--quiet", "workspace-mcp@2.2.1", "--transport", "stdio", "--permissions", "gmail:drafts", "calendar:readonly",
        "--disabled-tools", "send_gmail_message", "manage_gmail_filter"]
SCRIPT = "scripts/connecteur_google.py"


def cles_posees(racine: Path) -> bool:
    """Les deux clés Google sont là (environnement ou `.env.local`). F6 (02/12) : le connecteur ne s'inscrit dans
    `.mcp.json` / `.codex/config.toml` qu'à ce moment ; avant, il échouait au premier lancement (« Connection closed »)."""
    try:
        return all(cles.cle(n, racine) for n in CLES)
    except cles.CleRefusee:                                   # un .env.local à corriger : des clés ont été posées
        return True


def branchee(racine: Path) -> bool:
    """Au moins une boîte de l'instance a son jeton (F12, 02/12) : sans elle, ni la veille des offres ni la passe d'une
    boîte ne peuvent tourner, et le matin ne les propose pas. yaml importé ici : le lanceur tourne sous le Python du système."""
    import yaml
    p = racine / "config/comptes.yml"
    comptes = ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("comptes") or {}) if p.is_file() else {}
    adresses = [(c or {}).get("adresse") if isinstance(c, dict) else c for c in comptes.values()]
    return any((Path.home() / ".google_workspace_mcp/credentials" / f"{a}.json").is_file() for a in adresses if a)


def sans_jeton(racine: Path, adresse: str) -> str:
    """Une boîte sans jeton, dite simplement : jamais branchée (aucune clé posée) → la phrase du branchement guidé ;
    connexion perdue (clés déjà là : jeton expiré, révoqué ou effacé) → reconnecter, jamais recréer une clé (02/12)."""
    if cles_posees(racine):
        return f"jeton absent ({adresse}) — connexion à refaire (§ Courrier, pas 3)"
    return f"pas encore branchée ({adresse}) — dis « {PHRASE} »"


def commande(cible: Path | None) -> tuple[str, list[str]]:
    """(commande, arguments) que la configuration de l'instance écrit pour lancer le connecteur."""
    lanceur = str(Path(cible).expanduser().resolve() / SCRIPT) if cible is not None else SCRIPT
    return "python3", [lanceur, "uvx", *ARGS]


def entree_mcp(cible: Path | None) -> dict:
    """L'entrée `workspace-mcp` de `.mcp.json` (Claude Code)."""
    c, a = commande(cible)
    return {"command": c, "args": a}


def entree_ancienne(e: object) -> bool:
    """Vrai pour l'entrée que solo écrivait avant le 25/11/2026 (`uvx` direct, clés lues dans l'environnement) :
    c'est le moteur qui l'a posée, la mise à jour peut la remplacer. Toute autre forme est celle de l'utilisateur."""
    return isinstance(e, dict) and e.get("command") == "uvx" and e.get("args") == ARGS and not e.get("env")


def entree_du_moteur(e: object) -> bool:
    """Vrai pour une entrée posée par le moteur : l'ancienne forme, ou celle du lanceur quel que soit le chemin de
    l'instance (instance déplacée). Ce que la mise à jour peut remplacer sans toucher au travail de l'utilisateur."""
    if entree_ancienne(e):
        return True
    if not isinstance(e, dict) or e.get("command") != "python3" or e.get("env"):
        return False
    a = e.get("args")
    return isinstance(a, list) and len(a) >= 2 and str(a[0]).endswith("/" + SCRIPT) and a[1:] == ["uvx", *ARGS]


class Manquante(Exception):
    pass


def racine_de(argv0: str) -> Path:
    """L'instance : le dossier au-dessus de `scripts/` tel qu'on l'a appelé (le lien de l'instance, jamais résolu vers
    le moteur), sinon `$SOLO_DONNEES` ou le premier dossier qui porte `config/instance.yml` en remontant."""
    appel = Path(argv0).absolute().parent.parent
    if (appel / "config/instance.yml").is_file():
        return appel
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import instance
    return instance.racine()


def environnement(racine: Path, base: dict[str, str] | None = None) -> dict[str, str]:
    """L'environnement du serveur : celui reçu, plus les deux clés. Refus (CleRefusee, Manquante) sans rien lancer."""
    env = dict(os.environ if base is None else base)
    manquantes = []
    for nom in CLES:
        v = env.get(nom) or cles.cle(nom, racine)
        if v:
            env[nom] = v
        else:
            manquantes.append(nom)
    if manquantes:
        raise Manquante(" et ".join(f"`{n}`" for n in manquantes) + " absente(s) : " + cles.ou_la_poser(manquantes[0]))
    return env


def main(argv: list[str] | None = None, argv0: str | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage : connecteur_google.py <commande du serveur…> (ex. uvx --quiet workspace-mcp@… …)", file=sys.stderr)
        return 2
    racine = racine_de(argv0 or sys.argv[0])
    try:
        env = environnement(racine)
    except (cles.CleRefusee, Manquante) as e:
        print(f"⛔ connecteur Google ({racine}) : {e}", file=sys.stderr)
        return 1
    os.execvpe(argv[0], argv, env)
    return 0  # jamais atteint : le processus est remplacé


if __name__ == "__main__":
    sys.exit(main())
