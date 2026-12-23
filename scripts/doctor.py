#!/usr/bin/env python3
"""`solo doctor [--source <méthode>]` — le socle commun livré avec le moteur : copie entière, outils, instance branchée.

`socle_commun/` arrive avec le moteur (il est posé à son assemblage, jamais recopié à la main). Chez un solopreneur, la
seule question est : la copie est-elle entière ? Sa mise à jour vient avec celle du moteur (git pull, ou
`solo maj-moteur` pour un moteur installé depuis une archive). Un mainteneur
peut en plus comparer la copie à une méthode (version et empreintes) : `--source <dossier>` ou `$SOLO_METHODE` —
n'importe quel dossier qui porte `_METHODOLOGY/socle/MANIFESTE`. Sans eux, aucune comparaison (14/11 : le moteur ne
compare plus d'office à une méthode publiée, qui peut retarder sur le socle assemblé). Lecture seule, toujours.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys

MOTEUR = Path(__file__).resolve().parents[1]
CIBLE = MOTEUR / "socle_commun"
sys.path.insert(0, str(MOTEUR / "socle"))
import moteur_maj  # noqa: E402  (10/12 : le geste de mise à jour dépend de l'installation — git, archive ou atelier)
MANIFESTE = "_METHODOLOGY/socle/MANIFESTE"


class Refus(ValueError):
    pass


def source_par_defaut() -> Path | None:
    """La méthode à laquelle comparer : `$SOLO_METHODE`, sinon aucune."""
    v = os.environ.get("SOLO_METHODE")
    return Path(v).expanduser() if v else None


def lire_manifeste(texte: str) -> tuple[str, list[str]]:
    """(version, chemins) d'un MANIFESTE : `version: x.y.z`, puis un chemin relatif par ligne ; `#` = commentaire."""
    version, chemins = "", []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        if ligne.startswith("version:"):
            version = ligne.split(":", 1)[1].strip()
            continue
        if ligne.startswith("/") or ".." in Path(ligne).parts:
            raise Refus(f"MANIFESTE : chemin {ligne!r} refusé (absolu ou en ..)")
        chemins.append(ligne)
    if not version:
        raise Refus("MANIFESTE sans ligne `version:`")
    if MANIFESTE not in chemins:
        raise Refus(f"MANIFESTE : il ne se liste pas lui-même ({MANIFESTE})")
    return version, chemins


def manifeste_de(racine: Path) -> tuple[str, list[str]]:
    m = racine / MANIFESTE
    if not m.is_file():
        raise Refus(f"{m} absent : la méthode publiée ne porte pas de socle (4.2.0 ou plus attendue)")
    return lire_manifeste(m.read_text(encoding="utf-8"))


def empreinte(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def reference(source: Path) -> str:
    """Le tag et le commit de la méthode recopiée, pour le message (rien n'est écrit sur le disque)."""
    def git(*a):
        r = subprocess.run(["git", "-C", str(source), *a], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    commit = git("rev-parse", "--short", "HEAD")
    tag = git("describe", "--tags", "--exact-match", "HEAD")
    return " ".join(x for x in (tag, commit) if x) or "hors git"


# ─────────────────────── solo doctor : la copie est-elle entière (et à la version de la méthode lue) ? ───────────────────────

STOP_SOCLE = ("socle_commun/_METHODOLOGY/hooks/cta-gate.sh", "socle_commun/_METHODOLOGY/hooks/contexte-gate.sh")


def _version(v: str) -> tuple:
    return tuple(int(x) if x.isdigit() else 0 for x in v.split("."))


def diagnostic_socle(source: Path | None, cible: Path = CIBLE) -> list[tuple[str, str]]:
    """[(état ✅|⚠️|❌, ligne)] sur `socle_commun/`, la copie livrée avec le moteur.
    Chez un solopreneur (moteur cloné seul, sans la méthode) : la copie est-elle entière ? C'est tout ce qui compte
    pour lui ; sa mise à jour vient avec celle du moteur (git pull). Chez le mainteneur (une méthode lue par --source ou $SOLO_METHODE) :
    version et empreintes contre elle, jamais d'écart silencieux — même version et contenu différent = ❌."""
    try:
        v_copie, chemins = manifeste_de(cible)
    except Refus as e:
        return [("❌", f"socle_commun/ illisible ({e}) : {moteur_maj.geste(cible.parent)}")]
    manquants = [c for c in chemins if not (cible / c).is_file()]
    muets = [c for c in STOP_SOCLE if (cible.parent / c).is_file() and not os.access(cible.parent / c, os.X_OK)] \
        if cible.name == "socle_commun" else []
    if manquants or muets:
        return [("❌", f"socle {v_copie} incomplet ({', '.join(manquants + [m + ' non exécutable' for m in muets])}) : "
                       f"{moteur_maj.geste(cible.parent)}")]
    if source is None or not (source.expanduser() / MANIFESTE).is_file():
        return [("✅", f"socle {v_copie} : copie du moteur entière (garde Sherpa et contrats)")]
    try:
        v_meth, chemins_meth = manifeste_de(source.expanduser())
    except Refus as e:
        return [("⚠️", f"socle {v_copie} ; MANIFESTE de la méthode illisible, version non comparée ({e})")]
    if _version(v_copie) < _version(v_meth):
        return [("❌", f"socle {v_copie} en retard sur la méthode lue ({v_meth}) : remettre le moteur à jour")]
    if _version(v_copie) > _version(v_meth):
        return [("⚠️", f"socle {v_copie} plus récent que la méthode lue ({v_meth}, {source}) : la mettre à jour (git pull)")]
    ecarts = [c for c in sorted(set(chemins) | set(chemins_meth))
              if not (cible / c).is_file() or not (source.expanduser() / c).is_file()
              or empreinte(cible / c) != empreinte(source.expanduser() / c)]
    if ecarts:
        return [("❌", f"socle {v_copie} : même version, contenu différent ({', '.join(ecarts)}) : remettre le moteur à jour")]
    return [("✅", f"socle {v_copie} = méthode lue ({reference(source.expanduser())})")]


def diagnostic_installation(moteur: Path = MOTEUR) -> list[tuple[str, str]]:
    """Un moteur installé depuis une archive (sans compte GitHub, 10/12) : sa version et son geste de mise à jour. Rien
    sinon. La prochaine marche (GitHub puis le Product Builder IA) n'est pas ici : elle se dit à la fin d'une mise à jour."""
    if moteur_maj.installation(moteur) != "archive":
        return []
    try:
        v = moteur_maj.lire_manifeste(moteur)["version"]
    except moteur_maj.Refus as e:
        return [("⚠️", f"moteur installé depuis une archive, manifeste illisible ({e})")]
    return [("ℹ️", f"moteur installé depuis une archive, version {v} ; sa mise à jour : solo maj-moteur (la dernière version publiée)")]


def diagnostic_instance(racine: Path) -> list[tuple[str, str]]:
    """Les réglages du socle dans une instance : lien socle_commun, profil `socle`, bloc Stop."""
    import json
    manque = []
    if not (racine / "socle_commun/_METHODOLOGY/socle/MANIFESTE").is_file():
        manque.append("lien socle_commun")
    try:
        profil = (racine / ".claude/neoclast-profil").read_text(encoding="utf-8").strip()
    except OSError:
        profil = ""
    if profil != "socle":
        manque.append("profil socle (.claude/neoclast-profil)")
    import re                                                        # 18/11 : l'outil choisi à /installer (sans
    try:                                                             # PyYAML : doctor tourne aussi sous python3 nu)
        m = re.search(r"(?m)^outil:[ \t]*([a-z-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
    except OSError:
        m = None
    outil = m.group(1) if m else "claude"
    for harnais, fichier in (("claude", ".claude/settings.json"), ("codex", ".codex/hooks.json")):
        if outil not in (harnais, "les-deux"):
            continue
        try:
            stop = json.loads((racine / fichier).read_text(encoding="utf-8")).get("hooks", {}).get("Stop", [])
        except (OSError, ValueError):
            stop = []
        commandes = " ".join(h.get("command", "") for e in stop for h in e.get("hooks", []))
        if not all(c in commandes for c in STOP_SOCLE):
            manque.append(f"garde Sherpa (bloc Stop de {fichier})")
    if outil in ("codex", "les-deux") and not (racine / "AGENTS.md").is_file():
        manque.append("AGENTS.md (les règles de l'instance sous Codex)")
    if not (racine / ".claude/commands/problem.md").is_file():          # socle 1.1.0 : lien posé, cible présente
        manque.append("commande /problem (.claude/commands/problem.md)")
    if manque:
        return [("❌", f"instance {racine.name} : manque {' · '.join(manque)} → solo init {racine} --maj-reglages")]
    return [("✅", f"instance {racine.name} : socle branché (profil socle, garde Sherpa, /problem)")]


# ─────────────────────── alignement : le moteur, la zone personnelle, la dérive (25/11/2026) ───────────────────────
# La règle (README § Alignement) : une instance suit son moteur ; elle ne s'en écarte que dans sa zone personnelle,
# déclarée dans config/perso.yml. Tout autre écart est une DÉRIVE : doctor la nomme avec le geste pour réaligner, ou
# pour la déclarer. Les données de l'instance (fiches, config/, suivi/, journal…) ne sont jamais lues ici.
DOSSIERS_MOTEUR = (".claude/commands", ".claude/agents", ".claude/skills", "scripts", ".agents/skills", ".codex/agents")
ZONE_PERSO = (".claude/commands", ".claude/agents", ".claude/skills")
MARQUE_CODEX = "GÉNÉRÉ par solo init"
IGNORES = {"__pycache__", ".DS_Store"}


def _perso_declares(racine: Path) -> set[str]:
    """Les chemins de config/perso.yml, lus sans PyYAML (doctor tourne sous python3 nu ; le fichier est écrit par
    `perso inscrire`, en YAML simple)."""
    import re
    try:
        texte = (racine / "config/perso.yml").read_text(encoding="utf-8")
    except OSError:
        return set()
    return {m.group(1).strip().strip("'\"").rstrip("/") for m in re.finditer(r"(?m)^\s*-?\s*chemin:\s*(.+?)\s*$", texte)}


def _dans(p: Path, base: Path) -> bool:
    """Le lien `p` mène-t-il dans `base` ? Sa cible DIRECTE suffit (le moteur peut lui-même relier un fichier à sa copie
    du socle : la chaîne complète en sort sans que l'instance s'écarte) ; sinon sa cible résolue."""
    try:
        bases = {str(base), str(base.resolve())}
        if p.is_symlink():
            direct = os.path.normpath(os.path.join(str(p.parent), os.readlink(p)))
            if any(direct == b or direct.startswith(b + os.sep) for b in bases):
                return True
        return p.resolve().is_relative_to(base.resolve())
    except OSError:
        return False


def diagnostic_alignement(racine: Path, moteur: Path = MOTEUR) -> list[tuple[str, str]]:
    """[(état, ligne)] : ✅ alignée, ou une ligne ⚠️ par dérive avec son geste. Lecture seule."""
    import json
    import re
    perso = _perso_declares(racine)
    miroirs = {f".agents/skills/{Path(c).stem if c.endswith('.md') else Path(c).name}" for c in perso}
    try:
        m = re.search(r"(?m)^cli:[ \t]*([A-Za-z0-9_-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
    except OSError:
        m = None
    alias = f"{m.group(1)}.py" if m else None
    derives: list[str] = []
    for d in DOSSIERS_MOTEUR:
        dossier = racine / d
        if dossier.is_symlink():
            if _dans(dossier, moteur):
                derives.append(f"{d}/ — dossier entier lié au moteur : un fichier à toi écrit là irait DANS le moteur "
                               f"(écrasé à sa mise à jour) → réaligner : retirer le lien `{d}`, puis "
                               f"`solo init {racine} --maj-reglages` (un lien par fichier)")
            else:
                derives.append(f"{d}/ — lié hors du moteur et de l'instance → le retirer, puis `--maj-reglages`")
            continue
        if not dossier.is_dir():
            continue
        for e in sorted(dossier.iterdir()):
            if e.name in IGNORES:
                continue
            rel = f"{d}/{e.name}"
            if e.is_symlink():
                if not e.exists() and _dans(e, moteur):   # 07/12 : une commande renommée par le moteur laissait un lien mort, muet
                    derives.append(f"{rel} — lien dans le vide (renommé ou retiré par le moteur) → il se refait seul au "
                                   "prochain démarrage d'une session, ou tout de suite par `--maj-reglages`")
                    continue
                if _dans(e, moteur) or (rel in miroirs and _dans(e, racine)):
                    continue
                derives.append(f"{rel} — lien vers ailleurs que le moteur → le retirer, puis `--maj-reglages`")
                continue
            if rel.rstrip("/") in perso:
                continue
            if d in (".agents/skills", ".codex/agents"):
                f = e / "SKILL.md" if e.is_dir() else e
                try:
                    if MARQUE_CODEX in f.read_text(encoding="utf-8"):
                        continue                                     # pointeur généré par le moteur
                except OSError:
                    pass
            if d == "scripts" and e.name == alias:
                continue                                             # l'alias de l'instance, écrit par solo init
            nom = e.name
            homonyme = (moteur / d / nom).exists() or (d == ".agents/skills" and (
                (moteur / ".claude/commands" / f"{nom}.md").exists() or (moteur / ".claude/skills" / nom).exists()))
            if homonyme:
                derives.append(f"{rel} — remplace le fichier du moteur du même nom → réaligner : le mettre de côté "
                               f"HORS des dossiers du harnais (`mkdir -p _avant-realignement && mv {rel} _avant-realignement/`), puis "
                               "`--maj-reglages` ; s'il porte quelque chose "
                               "que solo ne sait pas faire, le garder sous un autre nom et le déclarer perso")
            elif d in ZONE_PERSO:
                derives.append(f"{rel} — à toi mais non déclaré → `perso inscrire {rel} --quoi \"…\" --pourquoi \"…\"`, "
                               "ou le retirer")
            else:
                # 25/11/2026 (démo du chantier) : à toi d'abord — le ranger et le déclarer ; proposer reste ton choix.
                derives.append(f"{rel} — hors de la zone personnelle ({d}/ est au moteur) → s'il est à toi : le ranger "
                               "dans `.claude/skills/<nom>/` puis `perso inscrire` (son pointeur Codex est reposé) ; "
                               "sinon le retirer. Le proposer aux autres (/contribute) reste ton choix, jamais automatique")
    try:
        import importlib.util                                       # par son chemin : aucun homonyme ne s'y substitue
        spec = importlib.util.spec_from_file_location("_solo_connecteur_google", moteur / "socle/connecteur_google.py")
        if spec is None or spec.loader is None:
            raise ImportError("connecteur_google absent du moteur")
        cg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cg)
        e = (json.loads((racine / ".mcp.json").read_text(encoding="utf-8")).get("mcpServers") or {}).get("workspace-mcp")
        if e is not None and e != cg.entree_mcp(racine):
            if cg.entree_du_moteur(e):
                derives.append(".mcp.json — connecteur Google sous une ancienne forme du moteur → `--maj-reglages` la remplace")
            else:
                derives.append(".mcp.json — connecteur Google lancé autrement que par le moteur → réaligner : retirer "
                               "l'entrée `workspace-mcp` (ses clés restent dans .env.local), puis `--maj-reglages`")
    except (OSError, ValueError, ImportError, FileNotFoundError):
        pass
    try:
        env = (json.loads((racine / ".claude/settings.local.json").read_text(encoding="utf-8")) or {}).get("env") or {}
    except (OSError, ValueError):
        env = {}
    restes = [n for n in ("GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET") if n in env]
    if restes:
        derives.append(f".claude/settings.local.json — clés Google dans le bloc env ({', '.join(restes)}) → les "
                       "déplacer dans .env.local (`chmod 600`), puis les retirer du bloc env")
    if not derives:
        return [("✅", f"alignement : instance alignée sur le moteur ({len(perso)} élément(s) perso déclaré(s))")]
    lignes = [("⚠️", f"alignement : {len(derives)} dérive(s) — écart au moteur hors de la zone personnelle")]
    lignes += [("⚠️", "  dérive : " + x) for x in derives[:12]]
    if len(derives) > 12:
        lignes.append(("⚠️", f"  … et {len(derives) - 12} autre(s)"))
    return lignes


def diagnostic_regles(racine: Path, moteur: Path = MOTEUR) -> list[tuple[str, str]]:
    """Les règles de solo absentes des consignes de l'instance (30/11/2026) : muet à 0. Lecture seule."""
    try:
        sys.path.insert(0, str(moteur / "socle"))
        import yaml
        import codex
        import gabarit
        inst = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
        n = gabarit.absentes(racine, moteur, gabarit.valeurs(inst), gabarit.docs(codex.outil_de(inst)))
    except ImportError as e:                                 # 01/12 : le module et la relance, nommés
        cli = re.search(r"(?m)^cli:[ \t]*([A-Za-z0-9_-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8")) \
            if (racine / "config/instance.yml").is_file() else None
        import lanceur_uv                                    # F2 (02/12) : sans uv, la relance ne marcherait pas
        if lanceur_uv.chemin() is None:
            return [("⚠️", f"règles : non vérifiées — {lanceur_uv.refus().removeprefix('⛔ ')}")]
        try:                                                 # 07/12 : compté par la CLI et son cache, sans relance à taper
            r = subprocess.run([sys.executable, str(moteur / "scripts/solo.py"), "alignement", "regles"], cwd=racine,
                               capture_output=True, text=True, timeout=60)
            n = int(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else None
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            n = None
        if n is not None:
            return [] if not n else [("⚠️", f"règles : {n} règle(s) de solo absente(s) de tes consignes → `/update-assistant`")]
        return [("⚠️", f"règles : non vérifiées — module `{e.name or '?'}` absent du Python qui lance la CLI "
                       f"({sys.version_info.major}.{sys.version_info.minor}) ; relance : `uv run --python 3.12 python "
                       f"scripts/{cli.group(1) if cli else 'solo'}.py doctor`")]
    except Exception as e:                                   # une mesure impossible se dit, jamais un 0 silencieux
        return [("⚠️", f"règles : non vérifiées ({type(e).__name__})")]
    if not n:
        return []
    return [("⚠️", f"règles : {n} règle(s) de solo absente(s) de tes consignes → `python3 scripts/solo.py init . "
                   "--maj-reglages --plan` les montre, puis sans `--plan` les pose")]


def _poser(outil: str) -> str:
    """Comment installer un outil du système ici : toujours avec l'accord de l'utilisateur, jamais d'office."""
    if sys.platform == "darwin":
        return f"brew install {outil}"
    return f"sudo apt install -y {outil}"


def diagnostic_outils(chemin: str | None = None) -> list[tuple[str, str]]:
    """La garde Sherpa lit sa fin de réponse avec `jq` ; sans lui elle se tait sans rien dire : on le dit ici.
    22/12 (premier essai sur PC) : la présence de `jq` rend la garde POSSIBLE, elle ne la prouve pas active — cela se
    lit dans `diagnostic_integration`."""
    recu = os.environ.get("SOLO_PATH_RECU") if chemin is None else None
    if recu is not None and shutil.which("jq") and not shutil.which("jq", path=recu):
        return [("➖", "jq est posé (~/.local/bin), mais cette session a été ouverte avant : ferme et rouvre ton application "
                      "pour que la garde Sherpa le trouve")]
    if shutil.which("jq", path=chemin) and shutil.which("bash", path=chemin):
        return [("✅", "jq et bash présents : la garde Sherpa peut lire les fins de réponse")]
    return [("❌", "jq (ou bash) absent : la garde Sherpa est inactive — bash scripts/preparer.sh, dans le "
                   "moteur, pose jq tout seul)")]


def diagnostic_git(chemin: str | None = None) -> list[tuple[str, str]]:
    """Sans git, l'assistant marche mais ne sauvegarde rien : aucun retour en arrière possible (essai sur Ubuntu nu)."""
    if shutil.which("git", path=chemin):
        return []
    return [("❌", f"git absent : ton travail n'est pas sauvegardé (aucun retour en arrière) — avec ton accord : {_poser('git')}")]


def diagnostic_fuseaux(base: Path = Path("/usr/share/zoneinfo")) -> list[tuple[str, str]]:
    """Un Linux nu (conteneur, image minimale) n'a pas la base des fuseaux : les dates tombent en erreur (22/12)."""
    if sys.platform == "darwin" or (base / "Europe/Paris").exists():
        return []
    return [("❌", f"fuseaux horaires absents (tzdata) : les dates et les échéances tombent en erreur — avec ton accord : {_poser('tzdata')}")]


def _sous_wsl() -> bool:
    """L'application de bureau garde ses réglages côté Windows : lus depuis Ubuntu, ceux d'ici ne disent rien d'elle."""
    return bool(os.environ.get("WSL_DISTRO_NAME"))


def _codex_confiance(racine: Path, maison: Path | None = None) -> bool | None:
    """Codex tient-il ce dossier pour sûr ? Lu dans SON fichier de réglages, jamais écrit. None : illisible d'ici."""
    maison = maison or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        texte = (maison / "config.toml").read_text(encoding="utf-8")
    except OSError:
        return None
    for chemin in {str(racine), str(racine.resolve())}:
        m = re.search(r'(?ms)^\[projects\."' + re.escape(chemin) + r'"\]\s*\n(.*?)(?=^\[|\Z)', texte)
        if m and re.search(r'(?m)^trust_level\s*=\s*"trusted"', m.group(1)):
            return True
    return False


def diagnostic_integration(racine: Path, maison_codex: Path | None = None) -> list[tuple[str, str]]:
    """Ce qui dépend de l'APPLICATION, à part des prérequis (22/12 : « deux diagnostics, deux impressions de réussite »).
    Une garde n'est jamais dite active sur la seule présence de ses fichiers : ce qui ne se lit pas d'ici est dit
    « non vérifiable d'ici », avec la preuve qui le montrera. ➖ n'est pas un échec."""
    try:
        m = re.search(r"(?m)^outil:[ \t]*([a-z-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
    except OSError:
        m = None
    outil = m.group(1) if m else "claude"
    lignes: list[tuple[str, str]] = []
    if outil in ("codex", "les-deux"):
        confiance = _codex_confiance(racine, maison_codex)
        if confiance:
            lignes.append(("✅", "Codex : ce dossier est tenu pour sûr (ses agents et ses gardes peuvent se charger)"))
        elif confiance is None:
            lignes.append(("➖", "Codex : confiance du dossier non vérifiable d'ici (réglages de Codex illisibles)"))
        else:
            lignes.append(("➖", ("Codex : si tu l'ouvres dans l'application de Windows, la confiance du dossier se lit "
                                 "côté Windows, pas d'ici ; sinon, " if _sous_wsl() else "Codex : ")
                                 + "ce dossier n'est pas encore tenu pour sûr — à l'ouverture du dossier, Codex "
                                 "le demande : réponds oui (sans cela, ni agents ni gardes)"))
        lignes.append(("➖", "Codex : l'approbation des gardes ne se lit pas d'ici — preuve : une réponse sans la "
                             "liste 🥾 de fin est reprise par la garde ; sinon, au terminal, `/hooks` une fois"))
        absents = sorted(Path(c).name for c in _perso_declares(racine)
                         if c.startswith(".claude/skills/") and not os.path.lexists(racine / ".agents/skills" / Path(c).name))
        if absents:
            lignes.append(("❌", f"Codex ne voit pas encore : {', '.join(absents)} (savoir-faire écrit, raccourci non posé) "
                                 f"— un seul geste, dans un terminal, dans ce dossier : python3 scripts/{_cli(racine)}.py perso miroir"))
    if outil in ("claude", "les-deux"):
        lignes.append(("➖", "Claude Code : les gardes se chargent à l'ouverture du dossier — preuve : une réponse "
                             "sans la liste 🥾 de fin est reprise par la garde"))
    return lignes


def _cli(racine: Path) -> str:
    try:
        m = re.search(r"(?m)^cli:[ \t]*([A-Za-z0-9_-]+)", (racine / "config/instance.yml").read_text(encoding="utf-8"))
    except OSError:
        m = None
    return m.group(1) if m else "solo"


def racine_instance() -> Path | None:
    d = os.environ.get("SOLO_DONNEES")
    if d:
        return Path(d).expanduser().resolve()
    for p in (Path.cwd(), *Path.cwd().parents):
        if (p / "config/instance.yml").is_file():
            return p
    return None


def doctor(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="solo doctor", description="le socle commun : version de la copie, réglages de l'instance")
    a.add_argument("--source", type=Path, default=None)
    a.add_argument("--cible", type=Path, default=CIBLE, help=argparse.SUPPRESS)
    x = a.parse_args(argv)
    lignes = diagnostic_socle(x.source or source_par_defaut(), x.cible) + diagnostic_outils() + diagnostic_git() + diagnostic_fuseaux()
    lignes += diagnostic_installation(x.cible.parent)
    inst = racine_instance()
    if inst and inst != MOTEUR:
        lignes += diagnostic_instance(inst) + diagnostic_alignement(inst) + diagnostic_regles(inst)
        lignes += diagnostic_integration(inst)
    for etat, ligne in lignes:
        print(f"{etat} {ligne}")
    return 1 if any(e == "❌" for e, _ in lignes) else 0


if __name__ == "__main__":
    sys.exit(doctor())
