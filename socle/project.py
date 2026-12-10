#!/usr/bin/env python3
"""Client local d'un projet raccordé ; aucun email ni réveil de session."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance as instance_yml  # noqa: E402  (« instance » désigne ici la racine visée)

CORE = Path(__file__).resolve().parent

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def context(config_path):
    if config_path.is_symlink() or config_path.parent.is_symlink():
        raise ValueError("Une configuration raccordée ne peut pas être un lien vers un autre projet.")
    config_path = config_path.resolve()
    config = load(config_path)
    manifest = load(CORE / "manifest.json")
    if config.get("protocol_version") != manifest["protocol_version"] or config.get("core_version") != manifest["version"]:
        raise ValueError("Version de protocole incompatible.")
    instance = Path(config["instance_root"]).expanduser().resolve()
    if config_path.name != "project.json" or config_path.parent.name != ".solo":
        raise ValueError("Configuration de raccordement attendue dans .solo/project.json.")
    project = config_path.parent.parent
    project_id = config.get("project_id", "")
    if not re.fullmatch(r"[a-z0-9_-]+", project_id):
        raise ValueError("Identifiant de projet invalide.")
    record = load(instance / "demandes/_installations" / f"{project_id}.json")
    if (Path(record["project_root"]).expanduser().resolve() != project or record["config"] != config
            or record["installed"][".solo/project.json"] != config_path.read_text(encoding="utf-8")
            or Path(config["core_root"]).expanduser().resolve() != CORE):
        raise ValueError("Configuration différente du raccordement vérifié ; diagnostic requis.")
    state = load(instance / "suivi/etat.json")
    if state.get("schema_version") != 1:
        raise ValueError("Version d'instance incompatible.")
    if config["project_id"] not in {x["id"] for x in state["projects"]}:
        raise ValueError("Projet non référencé par l'instance.")
    return config, instance, state


def receipts(config, state, requested=None):
    """Projection autorisée : pas de pièces, contacts, prochaines étapes privées ou autres projets."""
    project = config["project_id"]
    rows = []
    for item in state["liaisons"]:
        if item["project_id"] != project or (requested and requested != item["id"]):
            continue
        actions = [x for x in state["actions"] if x["id"] in item["action_ids"] and x["project_id"] == project]
        actions += [{**x, "archived": True} for x in state.get("archives", [])
                    if x["kind"] == "action" and x["id"] in item["action_ids"] and x["project_id"] == project]
        rows.append({"id": item["id"], "status": item["status"],
                     "actions": [{"id": x["id"], "status": x["status"], "blocked": x["status"] == "bloquee",
                                  "archived": x.get("archived", False)} for x in actions]})
    for item in state.get("archives", []):
        if item["kind"] == "liaison" and item["project_id"] == project and (not requested or requested == item["id"]):
            rows.append({"id": item["id"], "status": item["status"], "archived": True})
    if requested and not rows:
        raise ValueError("Liaison inconnue ou non accessible à ce projet.")
    return {"project_id": project, "liaisons": rows, "wakeup": False,
            "scope": "projection_locale_sans_acces_aux_pieces_privees"}


def submit(config, instance, state, note_id, note_file):
    if not re.fullmatch(r"LIA-[A-Z0-9_-]+", note_id):
        raise ValueError("Identifiant de liaison invalide.")
    if any(x["id"] == note_id for group in ("liaisons", "actions", "decisions", "projects", "archives") for x in state[group]):
        raise ValueError("Identifiant déjà présent ; aucune seconde réception.")
    text = note_file.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("Note vide.")
    # Création exclusive : un deuxième émetteur ne peut écraser la première note.
    relative = f"demandes/{note_id}.md"
    target = instance / relative
    if not target.resolve().is_relative_to(instance):
        raise ValueError("Destination de note hors instance.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".solo-note-", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target)  # Publication atomique et exclusive, sans écrasement.
    finally:
        os.unlink(temporary)
    metadata = {"kind": "liaison", "id": note_id, "project_id": config["project_id"], "status": "a_traiter",
                "owner": instance_yml.commande(), "source": relative, "note": relative, "receipt": None, "action_ids": [],
                "next_step": "Qualifier la note à la prochaine routine", "review": {"trigger": "prochaine_routine"},
                "received_at": datetime.now().astimezone().isoformat(), "protocol_version": 1}
    with tempfile.TemporaryDirectory(prefix="solo-note-") as temp:
        payload = Path(temp) / "liaison.json"
        payload.write_text(json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run([sys.executable, str(CORE / "tracking.py"), "--root", str(instance),
                                 "add", "--file", str(payload)], capture_output=True, text=True)
    if result.returncode:
        # Ne pas effacer la demande : le contrôle de routine signalera cette note non indexée.
        raise ValueError(f"Note conservée à {relative}, indexation non confirmée. À reprendre dans {instance_yml.assistant()}, sans exposer le diagnostic privé aux autres projets.")
    return {"id": note_id, "status": "a_traiter", "received": True, "wakeup": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    subs = parser.add_subparsers(dest="command", required=True)
    show = subs.add_parser("status")
    show.add_argument("--id")
    send = subs.add_parser("submit")
    send.add_argument("--id", required=True)
    send.add_argument("--note", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        config, instance, state = context(args.config)
        output = receipts(config, state, args.id) if args.command == "status" else submit(config, instance, state, args.id, args.note)
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"STOP · {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
