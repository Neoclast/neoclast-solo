#!/usr/bin/env python3
"""Suivi local de l'assistant : une source JSON, des vues Markdown, aucun effet externe."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from copy import deepcopy
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path

import instance
import re
import sys
import tempfile
from zoneinfo import ZoneInfo

STATE = Path("suivi/etat.json")
ACTION_STATES = {"proposee", "prete", "en_cours", "en_attente", "bloquee", "terminee", "abandonnee"}
LIAISON_STATES = {"a_traiter", "en_cours", "en_attente", "traite", "classe_sans_suite"}
TERMINAL = {"terminee", "abandonnee", "traite", "classe_sans_suite", "levee"}
GROUPS = ("projects", "actions", "liaisons", "decisions")
PASSOIRE_JOURS = 7   # prompt v2 § Compteur de passoire : ouverte sans décision depuis plus de 7 jours


class Invalid(ValueError):
    pass


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Invalid(f"Lecture impossible : {path.name} ({exc})") from exc


def local(root, relative):
    """Les références opératoires restent dans l'instance, même via un lien symbolique."""
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise Invalid(f"Chemin hors instance refusé : {relative}")
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".solo-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


@contextmanager
def writer(root):
    lock = local(root, "suivi/.writer-lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise Invalid("Écriture déjà en cours ou verrou résiduel : suivi/.writer-lock ; vérifier avant reprise.") from exc
    try:
        yield
    finally:
        lock.rmdir()


def all_objects(state):
    return [item for group in GROUPS for item in state[group]]


def archive_index(state):
    return {item["id"]: item for item in state.get("archives", [])}


def dependency_met(dependency, active, archived):
    target = active.get(dependency["action_id"]) or archived.get(dependency["action_id"])
    if not target or target.get("status") != "terminee":
        return False
    requirement = dependency.get("requirement", "terminee")
    if requirement == "terminee":
        return True
    return requirement in target.get("proof_kinds", []) or any(   # schéma 2 : types de preuves figés à l'archivage
        proof.get("kind") == requirement and proof.get("reference")
        and proof.get("verified_at") and proof.get("verified_by")
        for proof in target.get("evidence", [])
    )


def archive_mois(root, state, record):
    """Schéma 2 (C-066) : l'objet archivé, lu dans le fichier de son mois vérifié AVANT d'en extraire quoi que ce soit."""
    attendu = {f["path"]: f["sha256"] for f in state.get("archive_files", [])}.get(record["path"])
    path = local(root, record["path"])
    if not attendu or not path.is_file() or digest(path) != attendu:
        raise Invalid(f"Archive absente ou modifiée : {record['path']}")
    return read_json(path)["objets"][record["id"]]


def unresolved(action, state):
    active = {item["id"]: item for item in state["actions"]}
    archived = archive_index(state)
    return [dep["action_id"] for dep in action.get("dependencies", [])
            if not dependency_met(dep, active, archived)]


def validate(state, root):
    errors = []
    if not isinstance(state, dict):
        return ["Objet JSON attendu à la racine."]
    if state.get("schema_version") not in (1, 2):
        return ["Version de schéma inconnue."]
    if state["schema_version"] == 2 and (not isinstance(state.get("archive_files"), list)
                                         or any(not isinstance(x, dict) for x in state["archive_files"])):
        return ["Liste d'objets attendue : archive_files (schéma 2)."]
    for group in (*GROUPS, "archives"):
        if not isinstance(state.get(group), list) or any(not isinstance(x, dict) for x in state[group]):
            errors.append(f"Liste d'objets attendue : {group}")
    if errors:
        return errors
    # Contrôle de forme avant toute utilisation imbriquée ou calcul de rendu.
    for item in all_objects(state):
        key = item.get("id", "sans ID")
        if item in state["projects"]:
            continue
        for field in ("owner", "source", "next_step", "status", "project_id"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                label = "responsable" if field == "owner" else field
                errors.append(f"{key} : {label} absent ou invalide.")
        if not isinstance(item.get("review"), dict) or not (item["review"].get("date") or item["review"].get("trigger")):
            errors.append(f"{key} : revue absente ou invalide.")
        for field in ("local_refs", "related_projects", "action_ids"):
            if field in item and (not isinstance(item[field], list) or any(not isinstance(x, str) for x in item[field])):
                errors.append(f"{key} : collection {field} invalide.")
        proofs = item.get("evidence", [])
        if not isinstance(proofs, list) or any(not isinstance(x, dict) for x in proofs):
            errors.append(f"{key} : collection de preuves invalide.")
            continue
        for proof in proofs:
            if any(not isinstance(proof.get(k), str) or not proof[k].strip()
                   for k in ("kind", "reference", "verified_at", "verified_by")):
                errors.append(f"{key} : preuve incomplète (type, référence, date et vérificateur requis).")
                continue
            try:
                datetime.fromisoformat(proof["verified_at"])
            except ValueError:
                errors.append(f"{key} : date de preuve invalide.")
            if not proof["reference"].startswith("https://") and not local(root, proof["reference"].split("#")[0]).is_file():
                errors.append(f"{key} : référence de preuve locale introuvable.")
    for action in state["actions"]:
        if not isinstance(action.get("due"), dict) or not isinstance(action["due"].get("text"), str):
            errors.append(f"{action.get('id')} : échéance structurée invalide — `due` attendu "    # C-071 E
                          f"{{\"text\": \"…\"}} (la date de revue va dans `review.date`), reçu {json.dumps(action.get('due'))[:60]}.")
        if not isinstance(action.get("priority", 50), int):
            errors.append(f"{action.get('id')} : priorité invalide.")
        if not isinstance(action.get("description", ""), str):
            errors.append(f"{action.get('id')} : description invalide.")
        if "decided_on" in action:
            try:
                date.fromisoformat(action["decided_on"])
            except (TypeError, ValueError):
                errors.append(f"{action.get('id')} : date de décision invalide.")
        # C-048 (5) : une action en attente d'un tiers porte son fil Gmail ; le brief le relit pour voir si la réponse est là.
        if "fil" in action and (not isinstance(action["fil"], dict)
                                or not isinstance(action["fil"].get("compte"), str) or not action["fil"]["compte"].strip()
                                or not isinstance(action["fil"].get("id"), str)
                                or not re.fullmatch(r"[A-Za-z0-9]+", action["fil"]["id"])):
            errors.append(f"{action.get('id')} : fil invalide (attendu : {{\"compte\": \"<boîte de comptes.yml>\", \"id\": \"<id du fil Gmail>\"}}).")
        if "fiche" in action and (not isinstance(action["fiche"], str) or not action["fiche"].endswith(".md")
                                  or not local(root, action["fiche"]).is_file()):
            errors.append(f"{action.get('id')} : fiche introuvable ({action.get('fiche')}).")
    for item, field in [(x, "dependencies") for x in state["actions"]] + [(x, "requirements") for x in state["decisions"]]:
        values = item.get(field, [])
        if (not isinstance(values, list) or any(not isinstance(x, dict) or not isinstance(x.get("action_id"), str)
                                               for x in values)):
            errors.append(f"{item.get('id')} : collection {field} invalide.")
    if errors:
        return errors
    objects = all_objects(state) + state["archives"]
    ids = [item.get("id") for item in objects]
    if any(not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", key) for key in ids):
        return ["Identifiant absent ou invalide."]
    if len(set(ids)) != len(ids):
        errors.append("Identifiant dupliqué : aucune écriture autorisée.")
    projects = {item["id"] for item in state["projects"]}
    active = {item["id"]: item for item in state["actions"]}
    archived = archive_index(state)
    action_ids = set(active) | {key for key, item in archived.items() if item.get("kind") == "action"}

    for item in all_objects(state):
        key = item["id"]
        if item in state["projects"]:
            if not item.get("name") or item.get("context") not in {"personnel", "professionnel", "artistique"}:
                errors.append(f"{key} : nom/type de projet absent ou invalide.")
            continue
        if item.get("project_id") not in projects:
            errors.append(f"{key} : projet inconnu.")
        if not item.get("source"):
            errors.append(f"{key} : source absente.")
        if not item.get("owner"):
            errors.append(f"{key} : responsable absent.")
        if not item.get("next_step"):
            errors.append(f"{key} : prochaine étape absente.")
        review = item.get("review", {})
        if not isinstance(review, dict) or not (review.get("date") or review.get("trigger")):
            errors.append(f"{key} : prochaine revue absente.")
        elif review.get("date"):
            try:
                date.fromisoformat(review["date"])
            except (TypeError, ValueError):
                errors.append(f"{key} : date de revue invalide.")
        elif review.get("trigger") != "prochaine_routine":
            errors.append(f"{key} : déclencheur de revue inconnu.")
        for project_id in item.get("related_projects", []):
            if project_id not in projects:
                errors.append(f"{key} : projet lié inconnu ({project_id}).")

    for action in state["actions"]:
        key = action["id"]
        if action.get("status") not in ACTION_STATES:
            errors.append(f"{key} : état d'action invalide.")
        if not action.get("domain") or action.get("execution_policy") != state.get("execution_policy", "prepare_only"):
            errors.append(f"{key} : domaine/politique invalide ; aucun mandat d'envoi dans cette phase.")
        if action.get("status") in TERMINAL and not action.get("evidence"):
            errors.append(f"{key} : clôture sans preuve.")
        for dep in action.get("dependencies", []):
            if dep.get("action_id") not in action_ids:
                errors.append(f"{key} : dépendance inconnue ({dep.get('action_id')}).")
        if action.get("status") in {"prete", "en_cours", "terminee"} and unresolved(action, state):
            errors.append(f"{key} : action exécutable/terminée malgré dépendance non satisfaite.")

    # Détection de cycles sans lecture des archives (les actions archivées sont terminales).
    def visit(key, visiting, visited):
        if key in visiting:
            errors.append(f"Cycle de dépendances : {key}.")
            return
        if key in visited:
            return
        visiting.add(key)
        for dep in active[key].get("dependencies", []):
            if dep.get("action_id") in active:
                visit(dep["action_id"], visiting, visited)
        visiting.remove(key)
        visited.add(key)
    visited = set()
    for key in active:
        visit(key, set(), visited)

    known_notes = set()
    for liaison in state["liaisons"]:
        key = liaison["id"]
        if liaison.get("status") not in LIAISON_STATES:
            errors.append(f"{key} : état de liaison invalide.")
        note = liaison.get("note", "")
        if not note or note in known_notes:
            errors.append(f"{key} : note absente ou déjà rattachée.")
        known_notes.add(note)
        if not note or not local(root, note).is_file():
            errors.append(f"{key} : note introuvable ({note}).")
        if ((liaison.get("status") not in {"a_traiter", "classe_sans_suite"} and not liaison.get("action_ids"))
                or any(x not in action_ids for x in liaison.get("action_ids", []))):
            errors.append(f"{key} : actions de prise en charge absentes ou inconnues.")
        if liaison.get("status") in TERMINAL and not liaison.get("receipt"):
            errors.append(f"{key} : clôture sans reçu.")
        if liaison.get("receipt") and not local(root, liaison["receipt"]).is_file():
            errors.append(f"{key} : reçu introuvable.")

    for decision in state["decisions"]:
        key = decision["id"]
        if not decision.get("action_ids") or not decision.get("requirements"):
            errors.append(f"{key} : actions protégées et conditions structurées obligatoires.")
        if decision.get("status") not in {"active", "levee"}:
            errors.append(f"{key} : état de décision invalide.")
        if not decision.get("text"):
            errors.append(f"{key} : texte de décision absent.")
        if any(x not in action_ids for x in decision.get("action_ids", [])):
            errors.append(f"{key} : référence d'action inconnue.")
        if decision.get("status") == "active":
            for requirement in decision.get("requirements", []):
                if requirement["action_id"] not in action_ids:
                    errors.append(f"{key} : condition de décision inconnue.")
            for action_id in decision.get("action_ids", []):
                action = active.get(action_id) or archived.get(action_id)
                requirements = decision.get("requirements", [])
                if action and any(req not in action.get("dependencies", []) for req in requirements):
                    errors.append(f"{key} : condition de décision supprimée sur {action_id}.")
                unmet = any(not dependency_met(req, active, archived) for req in requirements)
                if action and (unmet or unresolved(action, state)) and action.get("status") != "bloquee":
                    errors.append(f"{key} : blocage actif non reflété sur {action_id}.")
        elif not any(proof.get("kind") in {"decision_humaine", "decision_" + state.get("operator_id", "human")}
                     and proof.get("verified_by") == state.get("operator_id", "human")
                     for proof in decision.get("evidence", [])):
            errors.append(f"{key} : décision levée sans preuve de décision de la personne responsable.")

    fichiers_mois = {x.get("path") for x in state.get("archive_files", [])}
    for record in state["archives"]:
        if record.get("kind") not in {"action", "liaison", "decision"} or record.get("status") not in TERMINAL:
            errors.append(f"{record['id']} : archive non terminale ou type invalide.")
        if state["schema_version"] == 1 and (not record.get("path") or not record.get("sha256")
                                             or "closed_on_source" in record):
            errors.append(f"{record['id']} : métadonnées d'archive incomplètes (ou état mixte : migrer d'abord).")
        if state["schema_version"] == 2 and (record.get("path") not in fichiers_mois or "sha256" in record
                                             or record.get("closed_on_source") not in {"preuve", "decision", "reglement", "inconnu"}):
            errors.append(f"{record['id']} : archive du schéma 2 invalide (fichier du mois, date de clôture).")
    return errors


def discovered_notes(root):
    # Noms uniquement, jamais lecture de tout l'historique ni recherche récursive dans actions/archive.
    paths = [path for path in (root / "demandes").glob("*.md") if path.name not in ("README.md", "GABARIT.md")]
    paths += list((root / "liaisons/notes").glob("*.md"))     # ancien dossier (avant le 30/10) : signalé par check
    paths += [path for path in (root / "journal/actions").glob("*.md")
              if "transmission" in path.name or "liaison" in path.name]
    return sorted({str(path.relative_to(root)) for path in paths})


def check(state, root, integrity=False, views=True):
    errors = validate(state, root)
    if errors:
        return errors
    known = {item["note"] for item in state["liaisons"]}
    known.update(item["note"] for item in state["archives"] if item.get("note"))
    for path in discovered_notes(root):
        if path.startswith("liaisons/"):
            errors.append(f"Note dans l'ancien dossier : {path} → la déplacer dans demandes/ (protocole : demandes/README.md)")
        elif path not in known:
            errors.append(f"Note non indexée : {path}")
    if views:
        for name, expected in rendered(state).items():
            path = local(root, name)
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                errors.append(f"Vue périmée/modifiée : {name} ; contrôler le diff avant render.")
    if integrity:
        for snapshot in state.get("snapshots", []):
            path = local(root, snapshot["path"])
            if not path.is_file() or digest(path) != snapshot["sha256"]:
                errors.append(f"Copie de migration absente/modifiée : {snapshot['path']}")
        controles = state.get("archive_files") if state["schema_version"] == 2 else state["archives"]
        for item in controles:
            path = local(root, item["path"])
            if not path.is_file() or digest(path) != item["sha256"]:
                errors.append(f"Archive absente/modifiée : {item.get('id', item['path'])}")
        indexed_archives = {item["path"] for item in controles}
        for path in (root / "suivi/archives").glob("*.json"):
            if str(path.relative_to(root)) not in indexed_archives:
                errors.append(f"Archive non indexée : {path.relative_to(root)} ; reprise explicite nécessaire.")
        for item in all_objects(state):
            for reference in item.get("local_refs", []):
                if reference.startswith(("https://", "http://")):   # C-066 (5) : une adresse web n'est pas un fichier
                    continue
                if not local(root, reference.split("#")[0].strip()).exists():
                    errors.append(f"{item['id']} : référence locale introuvable ({reference}).")
    return errors


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def review_text(item):
    review = item["review"]
    return review.get("date") or review.get("trigger", "")


def rendered(state):
    projects = {item["id"]: item for item in state["projects"]}
    actions = [item for item in state["actions"] if item["status"] not in TERMINAL]
    header = f"> **VUE GÉNÉRÉE, ne pas éditer.** Source : `suivi/etat.json`. Outil : `{instance.cli()}`.\n"
    action_view = "# ⏳ Actions en attente\n\n" + header
    action_view += "> Les projets font foi sur leur technique ; candidatures et courrier gardent leurs suivis spécialisés.\n\n"
    action_view += "## Décisions actives\n\n"
    for decision in state["decisions"]:
        if decision["status"] == "active":
            action_view += f"- **{decision['id']}** : {decision['text']}\n"
    action_view += "\n| ID | Projet | Domaine | Action | Responsable | État | Dépendances | Prochaine revue | Échéance / réserve | Source |\n"
    action_view += "|---|---|---|---|---|---|---|---|---|---|\n"
    for item in sorted(actions, key=lambda x: (x.get("priority", 50), x["id"])):
        deps = ", ".join(unresolved(item, state)) or "aucune non satisfaite"
        fields = [item["id"], projects[item["project_id"]]["name"], item["domain"], item["next_step"],
                  item["owner"], item["status"], deps, review_text(item), item["due"]["text"], item["source"]]
        action_view += "| " + " | ".join(map(cell, fields)) + " |\n"
    action_view += f"\nDétail d'une action : `{instance.cli()} show ID`. L'historique ne se charge pas à la routine.\n"

    liaison_view = "# Registre des liaisons\n\n" + header
    liaison_view += "> Réception et résolution sont distinctes. Le statut courant appartient à la source structurée ; les reçus décrivent des faits datés.\n\n"
    liaison_view += "| ID | Projet | Statut | Actions prises en charge | Prochaine étape | Revue | Note / reçu |\n|---|---|---|---|---|---|---|\n"
    for item in state["liaisons"]:
        if item["status"] in TERMINAL:
            continue
        receipt = f" · [Reçu](../{item['receipt']})" if item.get("receipt") else " · reçu à établir"
        fields = [item["id"], projects[item["project_id"]]["name"], item["status"], ", ".join(item.get("action_ids", [])) or "à qualifier",
                  item["next_step"], review_text(item), f"[Note](../{item['note']}){receipt}"]
        liaison_view += "| " + " | ".join(map(cell, fields)) + " |\n"
    liaison_view += "\nProtocole : [README](../demandes/README.md). Les éléments clôturés restent accessibles par identifiant avec `show`.\n"

    active_view = f"# Vue active {instance.assistant()}\n\n" + header
    active_view += "\n## Décisions applicables\n\n"
    for item in state["decisions"]:
        if item["status"] == "active":
            active_view += f"- **{item['id']}** : {item['text']}\n"
    active_view += "\n## Prochaines actions par projet\n\n"
    for item in sorted(actions, key=lambda x: (x.get("priority", 50), x["id"])):
        active_view += f"- **{projects[item['project_id']]['name']} · {item['id']} · {item['status']}** : {item['next_step']}\n"
    active_view += "\nContexte détaillé : `show ID`. Les archives sont exclues de cette vue.\n"
    return {"_vues/en-attente.md": action_view, "_vues/demandes.md": liaison_view, "suivi/actif.md": active_view}


def render(root, state):
    for name, text in rendered(state).items():
        atomic_write(local(root, name), text)


def paris_today():
    return datetime.now(ZoneInfo("Europe/Paris")).date()


def stamp_decisions(state, before, today):
    """`decided_on` = jour de la dernière écriture qui a changé l'action (spec 05-hebdo Q2 A).
    Une valeur posée par l'appelant (rattrapage depuis git) est gardée telle quelle."""
    def sans(item):
        return {k: v for k, v in item.items() if k != "decided_on"}
    for action in state["actions"]:
        old = before.get(action["id"])
        if "decided_on" in action and (old is None or action["decided_on"] != old.get("decided_on")):
            continue
        if old is None or sans(old) != sans(action):
            action["decided_on"] = today.isoformat()


def stamp_closed(state, before, today):
    """`closed_on` = jour où un objet devient terminal (C-066 : compter par mois) ; retiré s'il est rouvert."""
    for item in (x for group in ("actions", "liaisons", "decisions") for x in state[group]):
        if item.get("status") not in TERMINAL:
            item.pop("closed_on", None)
        elif "closed_on" not in item and (item["id"] not in before or before[item["id"]].get("status") not in TERMINAL):
            item["closed_on"] = today.isoformat()


def save(root, state, today=None):
    path = local(root, STATE)
    ancien = read_json(path) if path.is_file() else {}
    before = {a["id"]: a for a in ancien.get("actions", [])}
    stamp_closed(state, {x["id"]: x for g in ("actions", "liaisons", "decisions") for x in ancien.get(g, [])},
                 today or paris_today())
    stamp_decisions(state, before, today or paris_today())
    errors = check(state, root, views=False)
    errors = [error for error in errors if not error.startswith("Note non indexée :")]
    if errors:
        raise Invalid("\n".join(errors))
    outputs = rendered(state)  # Aucun état invalide ne doit être persisté avant le calcul des vues.
    state["revision"] += 1
    atomic_write(local(root, STATE), json_text(state))
    # Après interruption entre ces écritures, check signale les vues périmées ; aucune réussite implicite.
    for name, text in outputs.items():
        atomic_write(local(root, name), text)


def passoire(state, today):
    """Actions ouvertes sans décision depuis plus de 7 jours ; sans `decided_on` = jamais décidée, donc dedans."""
    limite = today.toordinal() - PASSOIRE_JOURS
    out = [x for x in state["actions"] if x["status"] not in TERMINAL
           and (not x.get("decided_on") or date.fromisoformat(x["decided_on"]).toordinal() < limite)]
    return {"a_trancher": [x["id"] for x in out if x["status"] != "bloquee"],
            "bloquees": [x["id"] for x in out if x["status"] == "bloquee"]}


def status_report(state, today):
    actions = [x for x in state["actions"] if x["status"] not in TERMINAL]
    due = [x["id"] for x in actions if x["review"].get("date") and date.fromisoformat(x["review"]["date"]) <= today]
    routine = [x["id"] for x in actions if x["review"].get("trigger") == "prochaine_routine"]
    return {"date": today.isoformat(), "actions_ouvertes": len(actions),
            "liaisons_ouvertes": sum(x["status"] not in TERMINAL for x in state["liaisons"]),
            "revues_dues": due, "a_revoir_a_la_routine": routine,
            "blocages": {x["id"]: unresolved(x, state) for x in actions if unresolved(x, state)},
            "decisions_actives": [x["id"] for x in state["decisions"] if x["status"] == "active"],
            "passoire": passoire(state, today),
            "archives_lues": 0}


def run(args):
    root = args.root.resolve()
    today = date.fromisoformat(args.date) if args.date else datetime.now(ZoneInfo("Europe/Paris")).date()
    if args.command == "archive":   # C-066 (17/12) : l'archivage se fait par la clôture du mois, en lot, une fois
        raise Invalid(f"L'archivage se fait par la clôture du mois : `{instance.cli()} cloture AAAA-MM --essai`, puis "
                      "sans --essai (au schéma 1 : `migrer --essai` d'abord). Rien n'est archivé.")
    if args.command in {"render", "update", "add"}:
        with writer(root):
            state = read_json(local(root, STATE))
            errors = check(state, root, views=args.command != "render")
            # Les mutations de réparation restent possibles si plusieurs notes sont à qualifier.
            # check/status restent STOP tant qu'une note non indexée subsiste.
            errors = [error for error in errors if not error.startswith("Note non indexée :")]
            if errors and args.command == "update" and validate(state, root):
                # 12/12/2026 (C-048, point 8) : un patch qui RÉPARE (une fiche dont le dossier a été renommé) passait
                # après un contrôle de l'état courant, donc jamais. Seul l'état après le patch compte : `save` le
                # valide en entier. Une vue retouchée à la main reste un arrêt : on la compare au rendu de l'état
                # courant, et s'il ne se calcule pas, on refuse comme avant.
                try:
                    errors = [f"Vue périmée/modifiée : {name} ; contrôler le diff avant render."
                              for name, expected in rendered(state).items()
                              if not local(root, name).is_file() or local(root, name).read_text(encoding="utf-8") != expected]
                except Exception:
                    pass
            if errors:
                raise Invalid("\n".join(errors))
            if args.command == "render":
                render(root, state)
                print("Vues recalculées ; source inchangée.")
                return 0
            candidate = deepcopy(state)
            if args.command == "add":
                item = read_json(args.file)
                kind = item.pop("kind", None)
                group = {"action": "actions", "liaison": "liaisons", "decision": "decisions", "project": "projects"}.get(kind)
                if not group:
                    raise Invalid("Objet à ajouter : kind action/liaison/decision/project attendu.")
                candidate[group].append(item)
            else:
                matches = [(group, x) for group in GROUPS for x in candidate[group] if x["id"] == args.id]
                if not matches:
                    raise Invalid(f"Identifiant actif inconnu : {args.id}")
                group, item = matches[0]
                if args.command == "update":
                    patch = read_json(args.file)
                    if "id" in patch and patch["id"] != args.id:
                        raise Invalid("Un identifiant stable ne se renomme pas.")
                    inconnues = cles_inconnues(state, group, patch)
                    if inconnues:
                        raise Invalid(f"Clé(s) inconnue(s) : {', '.join(inconnues)} — rien n'est écrit. Clés de ce suivi : "
                                      f"{', '.join(sorted(cles_connues(state, group)))}")
                    item.update(patch)
            save(root, candidate, today)
            print("État et vues enregistrés. Aucun effet externe.")
            for error in check(candidate, root):
                print(f"À traiter · {error}")
            return 0

    state = read_json(local(root, STATE))
    errors = check(state, root, integrity=args.command == "check" and args.integrity)
    if errors:
        raise Invalid("\n".join(errors))
    if args.command == "check":
        print(f"OK · révision {state['revision']} · {len(state['actions'])} actions · {len(state['liaisons'])} liaisons · contrôle local uniquement")
    elif args.command == "status":
        print(json_text(status_report(state, today)), end="")
    else:
        item = next((x for x in all_objects(state) if x["id"] == args.id), None)
        if item is None:
            item = archive_index(state).get(args.id)
            if item and args.history:
                if state["schema_version"] == 2:
                    item = archive_mois(root, state, item)
                else:
                    item = read_json(local(root, item["path"]))
        if item is None:
            raise Invalid(f"Identifiant inconnu : {args.id}")
        print(json_text(item), end="")
    return 0


CLES = {"id", "title", "project_id", "source", "owner", "next_step", "review", "status", "domain", "execution_policy",
        "evidence", "dependencies", "related_projects", "description", "due", "priority", "fiche", "fil", "note", "text",
        "decided_on", "closed_on", "closed_on_source", "requirements", "local_refs", "receipt", "action_ids", "name",
        "context", "path", "kind"}


def cles_connues(state: dict, group: str) -> set[str]:
    """C-081 B (19/12/2026) : les clés qu'un `update` peut poser — celles du suivi, et celles déjà portées par ce groupe."""
    return CLES | {k for x in state.get(group, []) for k in x}


def cles_inconnues(state: dict, group: str, patch: dict) -> list[str]:
    """Une faute de frappe (`evidence_add`) s'écrivait telle quelle et ne se retirait plus : elle est refusée."""
    return sorted(set(patch) - cles_connues(state, group))


def globales_devant(argv: list[str], globales=("--root", "--date")) -> list[str]:
    """C-061 friction 2 (19/12/2026) : `solo status --date X` était refusé ; une option globale placée après l'action
    passe devant, avec sa valeur (aucune sous-commande ne porte ces noms)."""
    devant, reste, i = [], [], 0
    while i < len(argv):
        x = argv[i]
        if x in globales and i + 1 < len(argv):
            devant += [x, argv[i + 1]]
            i += 2
            continue
        (devant if x.split("=", 1)[0] in globales else reste).append(x)
        i += 1
    return devant + reste


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=instance.racine())
    parser.add_argument("--date", help="Date de référence ISO ; sinon Europe/Paris")
    subs = parser.add_subparsers(dest="command", required=True)
    check_parser = subs.add_parser("check", help="Lecture seule ; erreurs => code 1")
    check_parser.add_argument("--integrity", action="store_true", help="Vérifier aussi archives et références historiques")
    subs.add_parser("status", help="Résumé actif, sans lecture des archives")
    subs.add_parser("render", help="Recalculer les vues après examen de leur diff")
    show = subs.add_parser("show")
    show.add_argument("id")
    show.add_argument("--history", action="store_true")
    add = subs.add_parser("add")
    add.add_argument("--file", type=Path, required=True)
    update = subs.add_parser("update")
    update.add_argument("id")
    update.add_argument("--file", type=Path, required=True)
    archive = subs.add_parser("archive")
    archive.add_argument("id")
    args = parser.parse_args(globales_devant(list(sys.argv[1:] if argv is None else argv)))
    try:
        return run(args)
    except (Invalid, TypeError, KeyError, ValueError, AttributeError, OSError) as exc:
        print(f"STOP · {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
