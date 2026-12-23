"""L'instance sous Codex (18/11/2026, chantier « site ↔ produits », lot 1) : ce que `solo init` pose quand l'utilisateur
a choisi `outil: codex` ou `outil: les-deux` à la question « outil » de `/installer`.

Rien n'est réinventé ici : les pointeurs (skills, agents) et la déclaration des hooks viennent de l'adaptateur Codex
COMMUN à la méthode et à solo, `socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh` (socle 1.3.5), et les gates de
`socle_commun/_METHODOLOGY/socle/hooks-socle.codex.json`. Ce module ne fait que dire OÙ, pour une instance.

Ce qui est mesuré et ce qui ne l'est pas (à jour de la recette) :
- skills `.agents/skills/<nom>/SKILL.md` : lues par Codex sans condition ; agents `.codex/agents/<NOM>.toml`,
  `.codex/hooks.json` et `.codex/config.toml` : lus SEULEMENT si le dossier est de confiance, et chaque hook neuf
  attend une approbation dans `/hooks` (terminal seulement) — mesures de la méthode (harness-codex.sh).
- la barrière d'envoi Gmail est dans le serveur lui-même (`--permissions gmail:drafts`, `--disabled-tools
  send_gmail_message`) : elle tient sous Codex comme sous Claude Code, quel que soit le hook.
- les clés Google : plus de `env_vars` depuis le 25/11/2026 — le lanceur `scripts/connecteur_google.py` les lit dans
  `.env.local` et se remplace par le serveur ; à mesurer à la première connexion réelle sous Codex.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connecteur_google  # noqa: E402

OUTILS = ("claude", "codex", "les-deux")
MARQUE = "GÉNÉRÉ par solo init (neoclast-solo) pour Codex"
EQUIVALENCES = "socle/EQUIVALENCES-codex.md"          # lu depuis la racine de l'instance (`socle` → moteur)
# Les seuls hôtes que le bac à sable de Codex joint (Gmail, Agenda v3, jeton OAuth) : mesurés le 19/11/2026.
HOTES_GOOGLE = ("gmail.googleapis.com", "www.googleapis.com", "oauth2.googleapis.com")


def outil_de(rep_ou_instance: dict) -> str:
    o = str(rep_ou_instance.get("outil") or "claude").strip().lower()
    if o not in OUTILS:
        raise ValueError(f"outil {o!r} inconnu (connus : {', '.join(OUTILS)})")
    return o


def avec_claude(outil: str) -> bool:
    return outil in ("claude", "les-deux")


def avec_codex(outil: str) -> bool:
    return outil in ("codex", "les-deux")


def _lib(moteur: Path) -> Path:
    return moteur / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh"


def _pointeurs(moteur: Path, *args: str) -> str:
    lib = _lib(moteur)
    if not lib.is_file():
        raise FileNotFoundError(f"{lib} absent : socle commun d'avant 1.3.5 (réassembler le moteur)")
    r = subprocess.run(["bash", str(lib), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"codex-pointeurs.sh {args[0]} : {r.stderr.strip() or r.returncode}")
    return r.stdout


def _frontmatter(f: Path, cle: str) -> str:
    lignes = f.read_text(encoding="utf-8").splitlines()
    if not lignes or lignes[0] != "---":
        return ""
    for l in lignes[1:]:
        if l == "---":
            break
        if l.startswith(cle + ":"):
            return l[len(cle) + 1:].strip().strip('"')
    return ""


def skill(moteur: Path, commande: str) -> tuple:
    """La skill-pointeur d'une commande : ('fichier', '.agents/skills/<c>/SKILL.md', texte)."""
    src = moteur / ".claude/commands" / f"{commande}.md"
    texte = _pointeurs(moteur, "skill", str(src), MARQUE, f".claude/commands/{commande}.md", EQUIVALENCES)
    return ("fichier", f".agents/skills/{commande}/SKILL.md", texte)


def agent(moteur: Path, nom: str) -> tuple | None:
    """Le rôle-pointeur d'un agent (sans modèle : Codex donne celui de la session), ou None sans `name`."""
    src = moteur / ".claude/agents" / f"{nom}.md"
    name = _frontmatter(src, "name") or nom
    texte = _pointeurs(moteur, "agent", str(src), name, MARQUE, f".claude/agents/{nom}.md", EQUIVALENCES)
    return ("fichier", f".codex/agents/{nom}.toml", texte)


def ops_perso(moteur: Path, cible: Path, entrees: list[dict]) -> list[tuple]:
    """Le miroir Codex de la zone personnelle (25/11/2026) : un skill est relié sous `.agents/skills/<nom>`, une commande
    reçoit sa skill-pointeur, un agent son rôle-pointeur — comme ceux du moteur, mais lus dans l'instance."""
    ops: list[tuple] = []
    for e in entrees:
        c = str(e.get("chemin") or "").rstrip("/")
        t = e.get("type")
        nom = Path(c).stem if c.endswith(".md") else Path(c).name
        src = Path(cible) / c
        if t == "skill":
            ops.append(("lien", f".agents/skills/{nom}", src))
        elif t == "commande" and src.is_file():
            ops.append(("fichier", f".agents/skills/{nom}/SKILL.md",
                        _pointeurs(moteur, "skill", str(src), MARQUE, c, EQUIVALENCES)))
        elif t == "agent" and src.is_file():
            name = _frontmatter(src, "name") or nom
            ops.append(("fichier", f".codex/agents/{nom}.toml",
                        _pointeurs(moteur, "agent", str(src), name, MARQUE, c, EQUIVALENCES)))
    return ops


def orphelins(moteur: Path, cible: Path, socle: tuple = (), perso: list[dict] | None = None) -> list[str]:
    """Les pointeurs Codex GÉNÉRÉS d'une commande que le moteur ne porte plus (10/12/2026, consolidation de solo : après
    le renommage du 02/12, les pointeurs `matin` et `soir` restaient chez l'instance ; seuls les liens morts partaient).

    Un pointeur n'est orphelin que si TOUT est vrai : un vrai fichier `.agents/skills/<n>/SKILL.md` qui porte la marque
    et dit « la vérité est .claude/commands/<n>.md » ; le moteur n'a plus `.claude/commands/<n>.md` (ni fichier, ni
    lien) ; `<n>` n'est ni une commande du socle, ni une entrée de la zone personnelle ; l'instance n'a pas elle-même un
    `.claude/commands/<n>.md` vivant (le miroir d'une commande personnelle porte la même marque et la même vérité).
    Lecture seule : rend les chemins à retirer."""
    import os
    base = Path(cible) / ".agents/skills"
    if base.is_symlink() or not base.is_dir():
        return []
    a_lui = {Path(str(e.get("chemin") or "").rstrip("/")).stem for e in perso or []}
    out = []
    for d in sorted(base.iterdir()):
        n, f = d.name, d / "SKILL.md"
        if d.is_symlink() or not d.is_dir() or f.is_symlink() or not f.is_file() or n in socle or n in a_lui:
            continue
        if os.path.lexists(Path(moteur) / ".claude/commands" / f"{n}.md") or (Path(cible) / ".claude/commands" / f"{n}.md").exists():
            continue
        texte = f.read_text(encoding="utf-8", errors="replace")
        if MARQUE in texte and f"la vérité est .claude/commands/{n}.md " in texte:
            out.append(f".agents/skills/{n}/SKILL.md")
    return out


VERROU_COURRIER = ('python3 "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"/scripts/hooks/verrou_gmail.py')
MATCHER_COURRIER = r"^mcp__(codex_apps__(gmail|google_calendar)_|workspace-mcp__)"
VERROU_FICHIERS = ('python3 "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"/scripts/hooks/verrou_fichiers.py')
MATCHER_FICHIERS = r"^Bash$"
MATCHER_ECRITURE = r"^apply_patch$"   # S42 (01/12/2026) : l'outil d'écriture de Codex


def hooks(moteur: Path, avec_courrier: bool = False) -> str:
    """`.codex/hooks.json` : le contrôle de démarrage du moteur, puis les gates du socle (déclaration du socle, ajoutés
    un à un EN FIN de groupe par l'adaptateur commun)."""
    import shutil
    import tempfile
    if not shutil.which("jq"):                          # 23/12 : une trace Python arrêtait l'installation sur un Ubuntu neuf
        raise SystemExit(f"⛔ rien n'est écrit : jq manque, et les gardes de Codex en ont besoin. Un seul geste, sans mot de passe : "
                         f"bash {moteur}/scripts/preparer.sh, puis relance la même commande")
    socle = json.loads((moteur / "socle_commun/_METHODOLOGY/socle/hooks-socle.codex.json").read_text(encoding="utf-8"))
    debut = ('r="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"; [ -e "$r/socle_commun/_METHODOLOGY" ] '
             '&& [ -e "$r/scripts/solo.py" ] || echo "⛔ MOTEUR INTROUVABLE — les liens de cette instance pointent dans '
             'le vide. Ses verrous, ses gardes et ses commandes ne tournent pas sur cette machine. Avant tout travail : '
             'remettre le moteur en place à cet endroit, puis relancer la session."')
    decl = [("SessionStart", debut, 10, "NeoClast · moteur présent")]
    for ev, groupes in socle["hooks"].items():
        for g in groupes:
            for h in g["hooks"]:
                decl.append((ev, h["command"], h.get("timeout", 20), h.get("statusMessage", "")))
    # La garde propre au moteur (19/11/2026) : pas de « 🥾 RAS » tant que quelque chose attend l'utilisateur. En FIN,
    # après celles du socle : l'approbation de Codex est positionnelle, les trois premières gardent leur empreinte.
    decl.append(("Stop", 'python3 "$(git rev-parse --show-toplevel)"/scripts/hooks/ras_attente.py', 10, "NeoClast · suites en attente"))
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "hooks.json"
        for ev, cmd, delai, nom in decl:
            f.write_text(_pointeurs(moteur, "hook-ajoute", str(f), ev, cmd, str(delai), nom), encoding="utf-8")
        texte = f.read_text(encoding="utf-8")
    if avec_courrier:
        # 19/11/2026 : sous Codex, aucune garde avant outil n'existait ; le connecteur Gmail/Agenda NATIF de Codex a
        # servi 22 fois dans une session d'instance (archivage compris) et peut écrire dans l'agenda. Le verrou du
        # courrier joue donc ici aussi, filtré par nom d'outil (un nouvel événement : les empreintes des autres hooks
        # ne bougent pas, Codex demandera seulement d'approuver celui-ci).
        d = json.loads(texte)
        d["hooks"]["PreToolUse"] = [{"matcher": MATCHER_COURRIER, "hooks": [
            {"type": "command", "command": VERROU_COURRIER, "timeout": 10, "statusMessage": "NeoClast · verrou du courrier"}]}]
        texte = json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    # 25/11/2026 (rangement) : le verrou des fichiers protégés garde l'outil de commandes, pour toute instance. Ajouté
    # APRÈS le verrou du courrier : un nouvel événement pour qui n'a pas le courrier, une ligne de plus sinon ; Codex
    # demandera d'approuver cette seule déclaration.
    d = json.loads(texte)
    d["hooks"].setdefault("PreToolUse", []).append({"matcher": MATCHER_FICHIERS, "hooks": [
        {"type": "command", "command": VERROU_FICHIERS, "timeout": 10, "statusMessage": "NeoClast · fichiers protégés"}]})
    # 01/12/2026 (S42, mesuré sous Codex 0.172) : apply_patch écrivait dans .solo/ et config/fonds.yml sans être vu. Le
    # même verrou, en mode écriture, EN FIN : Codex demandera d'approuver cette seule déclaration.
    d["hooks"]["PreToolUse"].append({"matcher": MATCHER_ECRITURE, "hooks": [
        {"type": "command", "command": VERROU_FICHIERS + " --ecriture", "timeout": 10,
         "statusMessage": "NeoClast · écritures protégées"}]})
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def config(avec_courrier: bool, cible: Path | None = None) -> str:
    """`.codex/config.toml` de l'instance : le bac à sable, le cache de `uv` DANS l'instance, et le serveur Gmail en
    brouillons seulement (module email)."""
    lignes = [f"# {MARQUE} — ne pas éditer à la main : `solo init <instance> --maj-reglages` le repose.",
              "# Lu par Codex seulement si ce dossier est de confiance (réponds OUI à la première ouverture).",
              'sandbox_mode = "workspace-write"']
    if avec_courrier:
        # 19/11/2026, mesuré sous Codex 0.163 et 0.169 (échange réseau-bac-a-sable-instances-solo) : le réseau du bac
        # à sable s'ouvre aux SEULS hôtes des API Google ; tout autre domaine, PyPI compris, est refusé par le proxy,
        # et une connexion qui l'évite ne résout même pas le nom. `mode = "full"` est obligatoire : `limited` refuse
        # les POST (rafraîchissement OAuth) et intercepte TLS, ce que le client Google n'accepte pas. Le client Google
        # (httplib2) ne passe par le proxy qu'avec `pysocks`, déclaré par chaque script du moteur : ne pas le retirer.
        # `network_proxy` est une fonction EXPÉRIMENTALE de Codex. Le premier consentement Google (accounts.google.com)
        # se fait hors bac à sable. Reste ouvert : un envoi vers un compte Google tiers via ces mêmes API.
        lignes += ["# Réseau : les seules API Google (Gmail, Agenda, jeton OAuth) ; tout le reste est refusé.",
                   'default_permissions = "google"']
    lignes.append("")
    if cible is not None:
        # 25/11/2026 (rangement) : le bac à sable écrit aussi là où `ranger` déplace — les racines et la mise de côté
        # de config/rangement.yml, rien d'autre. Le verrou des fichiers (hook avant outil) refuse toute suppression
        # ou déplacement dans ces dossiers hors de `ranger`. 🧪 Sous le profil de permissions du courrier
        # (`default_permissions`), l'effet de cette clé reste à mesurer.
        import os
        import init
        zones = [str(Path(os.path.expanduser(z)).resolve()) for z in init.zones_ecriture(Path(cible).expanduser())]
        lignes += ["# Écriture ouverte sur les dossiers rangés (config/rangement.yml) et le dossier des projets, nulle part ailleurs.",
                   "[sandbox_workspace_write]", "writable_roots = [" + ", ".join(json.dumps(z) for z in zones) + "]", ""]
        # 19/11/2026, mesuré dans le bac à sable de Codex : `uv` écrivait son cache hors de l'instance, chaque commande
        # du moteur demandait une élévation (8 pour un brief). Avec le cache dans le dossier, rempli une fois par
        # `prechauffer`, les commandes sans réseau passent seules. Le réseau, lui, reste fermé : c'est un choix à part.
        lignes += ["# Le cache de `uv` vit dans l'instance (`.uv-cache/`, ignoré par git) : le bac à sable peut y écrire.",
                   "# À remplir une fois, hors bac à sable : `python3 scripts/<cli>.py prechauffer`.",
                   "[shell_environment_policy]",
                   "# UV_OFFLINE : `uv` prend tout dans ce cache, sans revalider l'index (mesuré le 19/11 : passé quelques",
                   "# minutes, il rejoignait PyPI, que le bac à sable refuse). `prechauffer` l'ignore pour remplir le cache.",
                   "set = { UV_CACHE_DIR = " + json.dumps(str(Path(cible).expanduser().resolve() / ".uv-cache")) + ', UV_OFFLINE = "1" }', ""]
    if avec_courrier:
        commande, args = connecteur_google.commande(cible)
        inscrit = cible is None or connecteur_google.cles_posees(Path(cible).expanduser())   # F6 (02/12)
        lignes += ["# Le connecteur Gmail : lecture et brouillons seulement, envoi désactivé DANS le serveur (même",
                   "# barrière que sous Claude Code). Ses clés Google : `.env.local` de l'instance, lues par le lanceur",
                   "# (scripts/connecteur_google.py) et données à ce seul processus — jamais écrites ici.",
                   *(["[mcp_servers.workspace-mcp]", f"command = {json.dumps(commande)}",
                      "args = [" + ", ".join(json.dumps(a) for a in args) + "]", ""] if inscrit else
                     ["# Le serveur s'inscrit ici au branchement guidé (clés posées, puis `init <instance> --maj-reglages`).", ""]),
                   "[features]", "network_proxy = true", "",
                   "[permissions.google]", 'extends = ":workspace"', "",
                   "[permissions.google.network]", "enabled = true", 'mode = "full"',
                   "domains = { " + ", ".join(f'"{h}" = "allow"' for h in HOTES_GOOGLE) + " }", "",
                   "# Les apps (connecteurs natifs de Codex, 19/11/2026) : aucun outil qui se déclare destructif.",
                   "# Seconde barrière derrière le verrou du courrier (hook PreToolUse), documentée par Codex.",
                   "[apps._default]", "destructive_enabled = false", ""]
    return "\n".join(lignes)


def ops_instance(moteur: Path, commandes: list[str], agents: list[str], skills: list[str], avec_courrier: bool,
                 cible: Path | None = None) -> list[tuple]:
    """Tout ce que Codex lit dans une instance : skills, agents, hooks, config. AGENTS.md est écrit par init.plan."""
    ops: list[tuple] = []
    for c in commandes:
        ops.append(skill(moteur, c))
    for k in skills:                                # déjà au format SKILL.md : liées telles quelles
        if k in commandes:                          # `presse` est aussi une commande : la commande garde le nom, la
            continue                                # skill reste lue par son chemin (.claude/skills/press/), cité par vibe et plume
        ops.append(("lien", f".agents/skills/{k}", moteur / ".claude/skills" / k))
    for a in agents:
        op = agent(moteur, a)
        if op:
            ops.append(op)
    ops.append(("fichier", ".codex/hooks.json", hooks(moteur, avec_courrier)))
    ops.append(("fichier", ".codex/config.toml", config(avec_courrier, cible)))
    return ops


def fin_installation(cible, cli: str) -> str:
    """Ce que `solo init` dit en fin d'installation sous Codex (22/12/2026, premier essai sur PC : trois gestes au
    terminal étaient annoncés d'un bloc, l'utilisateur ne savait plus où agir). Un seul geste indispensable pour lui ;
    ce que la session peut faire, elle le fait d'abord ; le confort attend."""
    return (f"🔐 sous Codex, UN geste indispensable pour l'utilisateur : ouvrir le dossier EXISTANT {cible} dans Codex "
            "(rien n'est copié : ses fichiers restent où ils sont) et répondre OUI quand Codex demande si ce dossier "
            "est sûr — sans ce oui, ni agents ni gardes\n"
            f"⚡ à la session, AVANT de rendre la main : lance toi-même `python3 scripts/{cli}.py prechauffer` dans "
            f"{cible} (il télécharge les bibliothèques de l'assistant : demande l'accord réseau). Refusé par le bac à "
            "sable ? alors seulement, donne-le comme un seul geste au terminal, hors de Codex\n"
            "➡️ son premier travail se fait dans une conversation ouverte dans CE dossier : ici, tu es chez le moteur, ses "
            "consignes ne sont pas chargées. S'il continue quand même dans cette conversation : lis d'abord "
            f"{cible}/AGENTS.md puis {cible}/.claude/skills/canevas/SKILL.md (§ 0), et suis-les — la page de son "
            "assistant, son projet validé, puis seulement son premier skill\n"
            "   plus tard, sans urgence : `/hooks` au terminal, une fois, approuve les gardes de fin de réponse "
            "(les savoir-faire marchent sans)")
