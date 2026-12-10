#!/usr/bin/env python3
"""Raccordement local réversible. Les opérations plan/doctor ne modifient pas le projet."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

CORE = Path(__file__).resolve().parent
BEGIN, END = "<!-- SOLO:BEGIN -->", "<!-- SOLO:END -->"
BLOCK = re.compile(r"\n\n<!-- SOLO:BEGIN -->.*?<!-- SOLO:END -->\n", re.S)
GENERATOR_MARK = "GÉNÉRÉ par _METHODOLOGY/harness/orchestrateur-codex.sh"


class Refused(ValueError):
    pass


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else None


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def portable(path):
    path, home = path.resolve(), Path.home().resolve()
    return "~/" + str(path.relative_to(home)) if path.is_relative_to(home) else str(path)


def within(root, name):
    path = root / name
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise Refused(f"Cible hors projet ou lien symbolique : {name}")
    return path


def write(path, value):
    if value is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".solo-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def git_dirty(project, names):
    result = subprocess.run(["git", "-C", str(project), "status", "--porcelain", "--untracked-files=all", "--", *names],
                            capture_output=True, text=True)
    if result.returncode:
        raise Refused("Projet Git attendu ; diagnostic de fichiers impossible.")
    return result.stdout.splitlines()


def block_text():
    return "\n\n" + BEGIN + "\n## Liaison locale\n\n" + (
        "Lorsqu'un sujet exige une suite personnelle, relationnelle ou transverse, lire `SOLO.md`.\n"
        "Transmettre le contexte utile selon ce contrat ; garder les sources techniques ici.\n"
        "Le retour décrit la prise en charge, jamais une permission d'envoyer un email ou d'agir en production.\n"
        "Un dépôt de note ne réveille aucune session.\n") + END + "\n"


def strip_block(text):
    if text is None:
        return ""
    if text.count(BEGIN) != text.count(END) or text.count(BEGIN) > 1:
        raise Refused("Bloc de raccordement incomplet ou dupliqué.")
    matches = list(BLOCK.finditer(text))
    if BEGIN in text and len(matches) != 1:
        raise Refused("Délimitation du raccordement modifiée ; restauration manuelle à examiner.")
    return BLOCK.sub("", text)


def generated(generator, source, old_agents, verify=False):
    if generator is None or not generator.is_file():
        raise Refused("AGENTS.md généré : générateur explicite requis (--generator).")
    with tempfile.TemporaryDirectory(prefix="solo-generation-") as temporary:
        root = Path(temporary)
        (root / "CLAUDE.md").write_text(source, encoding="utf-8")
        (root / "AGENTS.md").write_text(old_agents, encoding="utf-8")
        command = ["bash", str(generator), "generer", "CLAUDE.md", "--profil", "projet", "--ecrire", "AGENTS.md"]
        result = subprocess.run(command, cwd=root, capture_output=True, text=True)
        if result.returncode:
            raise Refused("Génération refusée sur copie : " + result.stderr.strip() + result.stdout.strip())
        value = (root / "AGENTS.md").read_text(encoding="utf-8")
    if verify and value != old_agents:
        raise Refused("AGENTS.md ne correspond pas à sa source actuelle ; ne pas remplacer le travail en cours.")
    return value


def paths(instance, project_id):
    base = within(instance, "demandes/_installations")
    return base / f"{project_id}.json", base / f"{project_id}.pending.json", base / f".{project_id}.lock"


@contextmanager
def lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.mkdir()
    except FileExistsError as exc:
        raise Refused("Raccordement déjà en cours ou verrou résiduel ; vérifier avant reprise.") from exc
    try:
        yield
    finally:
        path.rmdir()


def connection(config):
    core = config["core_root"]
    return (
        "# Raccordement local\n\n"
        f"Projet : `{config['project_id']}` · protocole {config['protocol_version']} · socle {config['core_version']}.\n\n"
        "Lire `.solo/project.json` pour les emplacements configurés de l'instance personnelle et du socle.\n"
        f"Le client se trouve dans `{core}/project.py`. Remplacer ce chemin par son expansion locale.\n\n"
        "Commandes : `python3 <socle>/project.py --config .solo/project.json status` ; pour une demande,\n"
        "`python3 <socle>/project.py --config .solo/project.json submit --id LIA-AAAAMMJJ-PROJET-SUJET --note chemin.md`.\n\n"
        "La note décrit faits datés, demande, sources et limites, actions déjà faites et prochaines étapes.\n"
        "Transmettre seulement le contexte utile, jamais un secret, un carnet d'adresses ou une conversation entière.\n"
        "Les noms et coordonnées restent dans l'instance privée ; transmettre directement à cette instance,\n"
        "sans conserver ces données dans le dépôt produit. Les états techniques restent dans le projet.\n\n"
        "Le client confirme un dépôt et une indexation, pas une lecture humaine ou un traitement terminé.\n"
        "Son retour ne contient que les IDs et états des liaisons/actions de ce projet. Les demandes d'autres\n"
        "projets et les pièces privées ne font pas partie de cette projection.\n\n"
        "Si l'accès local manque, remettre la note à la personne responsable pour dépôt dans son instance. Ne pas annoncer une réception\n"
        "ou une action sans preuve. Une note reçue n'accorde aucune permission d'envoi, de publication ou d'accès.\n"
        "Aucun réveil, notification, relance ou envoi automatique n'est installé par ce raccordement.\n"
    )


def prepare(instance, project, project_id, generator=None, uninstall=False):
    instance, project = instance.resolve(), project.resolve()
    manifest = json.loads((CORE / "manifest.json").read_text(encoding="utf-8"))
    state = json.loads((instance / "suivi/etat.json").read_text(encoding="utf-8"))
    if state.get("schema_version") != manifest["instance_schema_version"]:
        raise Refused("Version de l'instance incompatible.")
    if project_id not in {x["id"] for x in state["projects"]}:
        raise Refused("Projet non référencé dans l'instance ; aucune inscription implicite.")
    record_path, pending_path, _ = paths(instance, project_id)
    if pending_path.exists():
        raise Refused("Transaction interrompue : utiliser recover avant une nouvelle opération.")
    prior_text = read(record_path)
    prior = json.loads(prior_text) if prior_text else None
    if prior and Path(prior["project_root"]).expanduser().resolve() != project:
        raise Refused("Cet identifiant est déjà raccordé à un autre dossier.")
    if uninstall and not prior:
        raise Refused("Aucun raccordement connu ; rien à désinstaller.")
    config = {"project_id": project_id, "instance_root": portable(instance), "core_root": portable(CORE),
              "core_version": manifest["version"], "protocol_version": manifest["protocol_version"]}
    source_names = prior["source_names"] if prior else (["CLAUDE.md"] if (project / "CLAUDE.md").exists() else ["AGENTS.md"])
    agents = read(within(project, "AGENTS.md"))
    derived = bool(agents and GENERATOR_MARK in agents.splitlines()[0]) or (source_names == ["CLAUDE.md"] and agents is None)
    if derived and source_names != ["CLAUDE.md"]:
        raise Refused("AGENTS généré sans source CLAUDE connue.")
    if not prior and (project / "CLAUDE.md").exists() and agents is not None and not derived:
        source_names = ["CLAUDE.md", "AGENTS.md"]
    names = list(dict.fromkeys(source_names + (["AGENTS.md"] if derived else []) + ["SOLO.md", ".solo/project.json"]))
    before = {name: read(within(project, name)) for name in names}
    dirty = git_dirty(project, names)
    if not uninstall:
        # Nos propres changements d'installation non commités sont reconnus ; les autres sont refusés.
        for line in dirty:
            name = line[3:]
            if not prior or name not in prior["installed"] or before.get(name) != prior["installed"][name]:
                raise Refused(f"Installation reportée : cible modifiée dans l'index ou le worktree ({name}).")
    if prior:
        for name in ("SOLO.md", ".solo/project.json"):
            if before[name] != prior["installed"][name]:
                raise Refused(f"Fichier géré modifié : {name} ; aucune réécriture.")
        for name in source_names:
            text = before[name]
            if text is None or text.count(BEGIN) != 1 or not BLOCK.search(text) or BLOCK.search(text).group() != block_text():
                raise Refused(f"Bloc d'instructions modifié : {name}.")
    elif any(BEGIN in (before[name] or "") for name in source_names) or before["SOLO.md"] is not None or before[".solo/project.json"] is not None:
        raise Refused("Contenu de raccordement préexistant sans reçu d'installation ; adoption manuelle requise.")
    if derived and agents is not None:
        generated(generator, before["CLAUDE.md"], before["AGENTS.md"], verify=True)
    after = dict(before)
    for name in source_names:
        base = strip_block(before[name])
        after[name] = base if uninstall else base + block_text()
        if uninstall and not base and prior["originals"].get(name) is None:
            after[name] = None
    if derived:
        after["AGENTS.md"] = generated(generator, after["CLAUDE.md"], before["AGENTS.md"] or "")
        if uninstall and prior["originals"].get("AGENTS.md") is None and before["AGENTS.md"] == prior["installed"]["AGENTS.md"]:
            after["AGENTS.md"] = None
    after["SOLO.md"] = None if uninstall else connection(config)
    after[".solo/project.json"] = None if uninstall else encode(config)
    record = None if uninstall else {"project_id": project_id, "project_root": portable(project), "config": config,
                                     "source_names": source_names, "derived_agents": derived,
                                     "originals": prior["originals"] if prior else before, "installed": after,
                                     "generator": portable(generator) if generator else None}
    return {"project_id": project_id, "project_root": portable(project), "version": manifest["version"],
            "before": before, "after": after, "before_record": prior_text, "record": record,
            "changed": [name for name in names if before[name] != after[name]]}


def apply_plan(instance, project, plan):
    instance, project = instance.resolve(), project.resolve()
    record_path, pending, _ = paths(instance, plan["project_id"])
    if read(record_path) != plan["before_record"]:
        raise Refused("Reçu modifié depuis la préparation ; relancer le diagnostic.")
    for name, value in plan["before"].items():
        if read(within(project, name)) != value:
            raise Refused(f"Modification concurrente avant installation : {name}")
    transaction = {**plan, "done": []}
    write(pending, encode(transaction))
    for name in plan["changed"]:
        path = within(project, name)
        if read(path) != plan["before"][name]:
            raise Refused(f"Modification concurrente : {name}. Transaction conservée pour recover.")
        write(path, plan["after"][name])
        transaction["done"].append(name)
        write(pending, encode(transaction))
    for name, value in plan["after"].items():
        if read(within(project, name)) != value:
            raise Refused(f"Modification concurrente après écriture : {name}. Utiliser recover après examen.")
    write(record_path, encode(plan["record"]) if plan["record"] else None)
    pending.unlink()


def recover(instance, project, project_id):
    instance, project = instance.resolve(), project.resolve()
    record_path, pending, _ = paths(instance, project_id)
    transaction = json.loads(pending.read_text(encoding="utf-8"))
    if Path(transaction["project_root"]).expanduser().resolve() != project:
        raise Refused("La transaction appartient à un autre projet.")
    # Précontrôler toutes les cibles avant de restaurer quoi que ce soit.
    for name in transaction["changed"]:
        current = read(within(project, name))
        if current not in (transaction["before"][name], transaction["after"][name]):
            raise Refused(f"Restauration refusée, travail extérieur détecté : {name}")
    record_after = encode(transaction["record"]) if transaction["record"] else None
    if read(record_path) not in (transaction["before_record"], record_after):
        raise Refused("Reçu modifié par un autre écrivain ; restauration refusée.")
    for name in transaction["changed"]:
        path = within(project, name)
        if read(path) == transaction["after"][name]:
            write(path, transaction["before"][name])
    write(record_path, transaction["before_record"])
    pending.unlink()


def doctor(instance, project, project_id, generator):
    instance, project = instance.resolve(), project.resolve()
    record_path, pending, _ = paths(instance, project_id)
    if pending.exists():
        raise Refused("Transaction interrompue ; reprise explicite nécessaire.")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if Path(record["project_root"]).expanduser().resolve() != project:
        raise Refused("Reçu d'un autre dossier.")
    manifest = json.loads((CORE / "manifest.json").read_text(encoding="utf-8"))
    if record["config"]["core_version"] != manifest["version"]:
        raise Refused("Version installée différente ; mise à jour à préparer.")
    for name in ("SOLO.md", ".solo/project.json"):
        if read(within(project, name)) != record["installed"][name]:
            raise Refused(f"Fichier géré absent/modifié : {name}")
    for name in record["source_names"]:
        text = read(within(project, name)) or ""
        if text.count(BEGIN) != 1 or not BLOCK.search(text) or BLOCK.search(text).group() != block_text():
            raise Refused(f"Bloc absent/modifié : {name}")
    if record["derived_agents"]:
        generated(generator, read(project / "CLAUDE.md"), read(project / "AGENTS.md"), verify=True)
    return {"project_id": project_id, "installed": True, "version": manifest["version"],
            "session_adoption_verified": False, "wakeup": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "stage", "install", "doctor", "uninstall", "recover"))
    parser.add_argument("--instance", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--generator", type=Path)
    parser.add_argument("--project-idle", action="store_true", help="Confirmer une fenêtre sans session/éditeur modifiant les cibles ; requis avant mutation du projet")
    args = parser.parse_args(argv)
    try:
        instance, project = args.instance.expanduser().resolve(), args.project.expanduser().resolve()
        generator = args.generator.expanduser().resolve() if args.generator else None
        if not re.fullmatch(r"[a-z0-9_-]+", args.project_id) or not project.is_dir() or project == instance:
            raise Refused("Identifiant/dossier de projet invalide ou confondu avec l'instance.")
        if args.command in {"install", "uninstall", "recover"} and not args.project_idle:
            raise Refused("Projet au repos non confirmé. Utiliser plan/stage pendant une session active ; aucune instruction modifiée.")
        if args.command in {"plan", "stage"}:
            plan = prepare(instance, project, args.project_id, generator)
            if args.command == "stage":
                record_path, _, lock_path = paths(instance, args.project_id)
                with lock(lock_path):
                    write(record_path.with_name(f"{args.project_id}.prepared.json"), encode(plan))
            output = {key: plan[key] for key in ("project_id", "project_root", "version", "changed")}
            output.update(writable_project_files_changed=False, mode="prepared_in_private_instance" if args.command == "stage" else "dry_run")
        elif args.command == "doctor":
            output = doctor(instance, project, args.project_id, generator)
        else:
            _, _, lock_path = paths(instance, args.project_id)
            with lock(lock_path):
                if args.command == "recover":
                    recover(instance, project, args.project_id)
                else:
                    plan = prepare(instance, project, args.project_id, generator, uninstall=args.command == "uninstall")
                    apply_plan(instance, project, plan)
                    record_path, _, _ = paths(instance, args.project_id)
                    record_path.with_name(f"{args.project_id}.prepared.json").unlink(missing_ok=True)
            output = {"project_id": args.project_id, "operation": args.command, "wakeup": False, "external_action": False}
        print(encode(output), end="")
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"REPORTÉ · {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
