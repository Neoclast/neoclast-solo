#!/usr/bin/env python3
"""`solo` : l'entrée du moteur (Phase 7). Une instance l'appelle sous son propre nom (alias, `config/instance.yml` § cli)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "socle"))
from tracking import *  # Compatibilité de l'API de test et des commandes de phase 1.


def _execuv(prog, argv):
    """Lance `uv run`. Si le cache par défaut n'est pas inscriptible (bac à sable de Claude Code), le cache passe
    dans `.uv-cache/` de l'instance (le seul dossier où le bac à sable écrit ; persistant, ignoré par git), sinon du
    moteur, au lieu d'échouer. G5 (02/12) : dans le moteur, le premier /morning-routine s'arrêtait sur « Operation not permitted »."""
    import os
    _cache_uv()
    if prog == "uv":                     # F2 (02/12) : `uv` posé dans ~/.local/bin, pas encore dans le PATH
        import lanceur_uv
        prog = lanceur_uv.chemin()
        if prog is None:
            print(lanceur_uv.refus(), file=sys.stderr)
            sys.exit(1)
        argv = [prog, *argv[1:]]
    os.execvp(prog, argv)

def _outils_a_lui() -> None:
    """23/12 : `preparer.sh` pose uv et jq dans `~/.local/bin`, que la session en cours ne voit pas encore. Tout ce que
    solo lance les trouve quand même ; `SOLO_PATH_RECU` garde le chemin d'origine, pour que `doctor` dise vrai."""
    import os
    ici, recu = str(Path.home() / ".local/bin"), os.environ.get("PATH", "")
    os.environ.setdefault("SOLO_PATH_RECU", recu)
    if ici not in recu.split(os.pathsep):
        os.environ["PATH"] = recu + os.pathsep + ici if recu else ici


def _cache_uv() -> None:
    """Le cache de `uv` là où le bac à sable écrit (voir `_execuv`)."""
    import os
    if os.environ.get("UV_CACHE_DIR"):
        return
    defaut = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "uv"
    try:
        defaut.mkdir(parents=True, exist_ok=True)
        essai = defaut / f".solo-essai-{os.getpid()}"
        essai.touch(); essai.unlink()
    except OSError:
        import instance
        ici = instance.racine()
        base = ici if (ici / "config/instance.yml").is_file() else Path(__file__).resolve().parents[1]
        os.environ["UV_CACHE_DIR"] = str(base / ".uv-cache")
        if (base / ".uv-cache").is_dir():  # préchauffé : tout vient du cache, jamais PyPI (réseau du bac à sable)
            os.environ.setdefault("UV_OFFLINE", "1")


def _ouverture() -> None:
    """09/12 (constat dans un assistant créé à partir de solo : quatre sessions de suite ouvertes par `/clear`, donc
    aucun « startup », et trois commandes neuves du moteur jamais posées en deux jours). `check` ouvre chaque session :
    les liens vers le moteur s'y réalignent comme au démarrage (mécanique, sans risque) et la ligne 🔄 le dit. Jamais
    une erreur, jamais un blocage : sans PyYAML ni `uv`, rien ne se passe."""
    try:
        import os
        import subprocess
        socle = Path(__file__).resolve().parents[1] / "socle"
        sys.path.insert(0, str(socle))
        import instance
        if not (instance.racine() / "config/instance.yml").is_file():
            return
        try:
            import yaml  # noqa: F401
            import liens
            texte = liens.demarrage(instance.racine().resolve())
        except ImportError:
            import lanceur_uv
            if (uv := lanceur_uv.chemin()) is None:
                return
            _cache_uv()
            texte = subprocess.run([uv, "run", "-q", "--python", "3.12", str(socle / "liens.py"), "demarrage"],
                                   capture_output=True, text=True, timeout=20, env=os.environ).stdout.strip()
        if texte:
            print(texte)
    except Exception:
        pass


def _prechauffer() -> int:
    """Remplit le cache de `uv` de l'instance (`.uv-cache/`) pour chaque script du moteur qui déclare ses dépendances :
    ensuite, dans un bac à sable sans réseau (Codex), les commandes tournent sans demander d'élévation. À lancer une
    fois hors bac à sable, et après une mise à jour du moteur. N'écrit que dans `.uv-cache/` et `.gitignore`."""
    import os
    import subprocess
    import instance
    racine = instance.racine()
    if not (racine / "config/instance.yml").is_file():
        print("⛔ prechauffer se lance depuis une instance (config/instance.yml introuvable)")
        return 1
    import lanceur_uv
    uv = lanceur_uv.chemin()
    if uv is None:
        print(lanceur_uv.refus())
        return 1
    cache = racine / ".uv-cache"
    ignore = racine / ".gitignore"
    lignes = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    if ".uv-cache/" not in lignes:
        ignore.write_text("\n".join(lignes + [".uv-cache/"]) + "\n", encoding="utf-8")
    moteur = Path(__file__).resolve().parents[1]
    scripts = [f for d in ("scripts", "socle") for f in sorted((moteur / d).glob("*.py"))
               if "# /// script" in f.read_text(encoding="utf-8")[:400]]
    rates = []
    for f in scripts:
        r = subprocess.run([uv, "sync", "-q", "--python", "3.12", "--script", str(f)],
                           env={**{k: v for k, v in os.environ.items() if k != "UV_OFFLINE"}, "UV_CACHE_DIR": str(cache)},
                           capture_output=True, text=True)    # UV_OFFLINE (posé sous Codex) empêcherait de remplir
        if r.returncode:
            rates.append(f"{f.name} : {(r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else r.returncode}")
    for x in rates:
        print(f"❌ {x}")
    print(f"{'⚠️' if rates else '✅'} cache de uv dans {cache.name}/ : {len(scripts) - len(rates)}/{len(scripts)} scripts prêts")
    return 1 if rates else 0


if __name__ == "__main__":
    _outils_a_lui()
    if sys.argv[1:2] == ["prechauffer"]:  # cache de uv dans l'instance, pour un bac à sable sans réseau (Codex)
        sys.exit(_prechauffer())
    if sys.argv[1:2] == ["done"]:  # fin de commande (scripts/done.py) : dépendances Gmail via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).with_name("done.py")), *sys.argv[2:]])
    if sys.argv[1:2] in (["tri"], ["menage-executer"]):  # C-081 A : le cache de uv posé par _execuv, jamais à la main
        f = "tri.py" if sys.argv[1] == "tri" else "menage_executer.py"
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).with_name(f)), *sys.argv[2:]])
    if sys.argv[1:2] in (["fiche"], ["index"]):  # fiches à frontmatter (socle/fiches.py) : PyYAML via uv
        import os
        reste = sys.argv[2:] if sys.argv[1] == "fiche" else ["index", *sys.argv[2:]]
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/fiches.py"), *reste])
    if sys.argv[1:2] == ["brief"]:  # brief du matin (socle/brief.py) : PyYAML et lecture Google via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/brief.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["premier-contact"]:  # le tout premier mot accueille (socle/premier_contact.py, SessionStart, 06/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/premier_contact.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["premier-projet"]:  # le premier projet verrouillé, puis son skill (socle/premier_projet.py, 23/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/premier_projet.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["criteres"]:  # la grille de tri posée au premier besoin (socle/criteres.py, P3 du 02/12) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/criteres.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["inventaire"]:  # l'inventaire des compétences et les écarts de la vitrine (socle/inventaire.py, 16/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/inventaire.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["mode"]:  # économe ou rapide : la façon de travailler de la prospection (socle/mode.py, 21/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/mode.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["facon"]:  # « à ma façon » : la surcouche d'une pièce native (socle/facon.py, 21/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/facon.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["pistes"]:  # la carte du jour de /opportunity, offres et organismes (socle/pistes.py, 21/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/pistes.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["jobs"]:  # alertes emploi (socle/jobs.py) : PyYAML et lecture Gmail via uv
        import os
        import instance
        ici = instance.racine()                                          # comme toute commande : en remontant
        if not (ici / "config/jobs.yml").is_file():                    # 19/12 : la veille des offres, pour qui cherche
            import re
            cli = re.search(r"(?m)^cli:\s*([a-z][a-z0-9-]*)", (ici / "config/instance.yml").read_text(encoding="utf-8")
                            if (ici / "config/instance.yml").is_file() else "")
            sys.exit("⛔ pas de veille des offres dans cet assistant (config/jobs.yml absent) : pour chercher un emploi ou "
                     f"des missions, `python3 scripts/{cli.group(1) if cli else 'solo'}.py init . --ajouter jobs --plan`, puis ton « oui »")
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/jobs.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["relance"]:  # échéances dues et leurs issues (socle/relance.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/relance.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["opportunite"]:  # fin vérifiée d'une opportunité (socle/opportunite.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/opportunite.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["demandes"]:  # demandes des autres projets (socle/demandes.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/demandes.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["business-plan"]:  # le dossier de financement, chaque chiffre sourcé (socle/bp.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/bp.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["previsionnel"]:  # les tableaux financiers du business plan, depuis ses hypothèses (socle/previsionnel.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/previsionnel.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["formation"]:  # se former sur un sujet, à tout niveau (socle/formation.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/formation.py"), *sys.argv[2:]])
    if sys.argv[1:3] in (["objectif", "retirer"], ["objectif", "rouvrir"], ["objectif", "renommer"]):  # C-051 p3 (socle/objectif_gestes.py, 17/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/objectif_gestes.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["objectif"]:  # un objectif vérifiable, ses jalons et leurs preuves (socle/objectif.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/objectif.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["promoter"]:  # raconter ses projets et soi selon la cible, chaque affirmation prouvée (socle/promoter.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/promoter.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["outils"]:  # les outils externes, datés, avant de s'en servir (socle/outils.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/outils.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["modules"]:  # ce que l'assistant sait faire, et ce qu'il peut activer en un geste (socle/modules.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/modules.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["video"]:  # des vidéos courtes, du sujet au MP4 (socle/video.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/video.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["cahier"]:  # le cahier des charges depuis le canevas : journal, contrôle de fin, alignement, page (socle/cahier.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/cahier.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["passage"]:  # le passage de contexte vers un autre produit NeoClast : son cahier des charges (socle/passage.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/passage.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["transmettre"]:  # déposer une note dans l'inbox d'un projet, suivre son issue (socle/transmettre.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/transmettre.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["enregistrer"]:  # le travail en attente enregistré dans git, jamais une pièce personnelle (socle/enregistrer.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/enregistrer.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["scan"]:  # la photographie de l'ordinateur, dossier par dossier (socle/scan.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/scan.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["ranger"]:  # déplacer ce que l'utilisateur a validé, rien d'autre ; tout s'annule (socle/ranger.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/ranger.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["bilan"]:  # « tout s'est bien passé ? » : la réponse de l'utilisateur en fin de commande (socle/bilan.py)
        import bilan
        sys.exit(bilan.main(sys.argv[2:]))
    if sys.argv[1:2] == ["experts"]:  # le relais d'expert : questions des projets pour avocat, DPO, expert-comptable (socle/experts.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/experts.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["soir"]:  # fermer la journée (socle/soir.py) : PyYAML et lecture Google via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/soir.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["hebdo"]:  # fermer la semaine (socle/hebdo.py) : PyYAML et lecture Google via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/hebdo.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["brouillon"]:  # un brouillon local, retrouvé le lendemain (socle/brouillon.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/brouillon.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["ecole"]:  # une formation en école : ressources, planning, groupe (socle/formation_ecole.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/formation_ecole.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["remarque"]:  # une remarque sur l'assistant, gardée mot pour mot (socle/remarque.py, séance du 06/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/remarque.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["echeance"]:  # une action datée en une phrase (socle/echeance.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/echeance.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["fonds"]:  # le fonds : le périmètre déclaré, puis « sur quoi je m'appuie » (socle/fonds.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/fonds.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["style"]:  # « ça me ressemble, garde-le » (socle/style.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/style.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["boussole"]:  # ce qui compte et l'ordre des projets (socle/boussole.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/boussole.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["veille"]:  # la veille des deux boîtes, un digest par projet (socle/veille.py) : PyYAML et lecture Gmail via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/veille.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["editorial"]:  # le calendrier de la semaine (socle/editorial.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/editorial.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["infra"]:  # le registre des comptes et des services, lu avant d'agir (socle/infra.py, C-036)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/infra.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["retours"]:  # la boucle de retour des publications (socle/retours.py, C-034) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/retours.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["interview"]:  # l'interview de l'utilisateur qui nourrit son ADN (socle/interview.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/interview.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["presse"]:  # l'état des textes de presse (socle/presse.py), équipe média du 03/11
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/presse.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["medias"]:  # le vivier des médias et les sollicitations reçues (socle/medias.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/medias.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["init"]:  # créer une instance neuve depuis les réponses de /installer (socle/init.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/init.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["libelles"]:  # relever les identifiants Gmail de la classification standard (socle/libelles.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/libelles.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["aligner"]:  # ce qui sert un objectif, vérifié contre l'ADN puis réaligné (socle/aligner.py)
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/aligner.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["lint"]:  # lint des brouillons (socle/lint.py) : PyYAML via uv
        import os
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/lint.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["canevas"]:  # le canevas d'une proposition de valeur, à l'écran et sur sa page locale (socle/canevas.py)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/canevas.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["notes"]:  # la note de version livrée avec le moteur, jouée par /update-assistant (v0.1.10)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "socle"))
        import notes_version
        sys.exit(notes_version.main(sys.argv[2:]))
    if sys.argv[1:2] == ["lexique"]:  # les noms propres de l'utilisateur (socle/lexique.py, C-069 F) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/lexique.py"), *sys.argv[2:]])
    if sys.argv[1:3] == ["skill", "progres"]:  # le skill qui progresse avec des faits réels (socle/progres.py, 19/12)
        import progres
        sys.exit(progres.main(sys.argv[3:]))
    if sys.argv[1:2] == ["perso"]:  # la zone personnelle et son registre config/perso.yml (socle/perso.py) : PyYAML via uv
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/perso.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["alignement"]:  # les liens vers le moteur, réalignés seuls au démarrage (socle/liens.py, 07/12)
        _execuv("uv", ["uv", "run", "-q", "--python", "3.12", str(Path(__file__).resolve().parents[1] / "socle/liens.py"), *sys.argv[2:]])
    if sys.argv[1:2] == ["maj-moteur"]:  # un moteur installé depuis une archive, mis à jour sans git (socle/moteur_maj.py, 10/12)
        import moteur_maj
        sys.exit(moteur_maj.main(sys.argv[2:]))
    if sys.argv[1:2] == ["doctor"]:  # le socle commun : copie entière, outils, instance branchée (scripts/doctor.py)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import doctor
        sys.exit(doctor.doctor(sys.argv[2:]))
    if sys.argv[1:2] in (["migrer"], ["cloture"]):  # la clôture du mois du suivi (socle/cloture.py, C-066, 17/12)
        import cloture
        sys.exit(cloture.main(sys.argv[1:]))
    if sys.argv[1:2] == ["check"]:  # l'ouverture d'une session, même après un /clear : les liens se réalignent (09/12)
        _ouverture()
    sys.exit(main())
