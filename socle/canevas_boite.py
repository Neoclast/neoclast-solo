"""« 🧰 Ma boîte à outils » (tri de la coquille, lot 4, 21/12/2026) : les pièces de l'assistant, lues dans l'instance.

Le fondateur, le 20/12 : « il faut que l'utilisateur puisse comprendre les premières pièces maîtresses ». La page
montrait « Mes skills » seuls ; elle montre maintenant la rangée entière, dans l'ordre de l'enchaînement :
focus → commands → skills → agents → sub-agents, les hooks en garde, et les modules où tout cela est rangé (21/12 :
le module n'est plus une pièce de la chaîne, c'est le rangement du natif). Chaque pièce dit ce que l'instance
porte vraiment (ses liens vers le moteur : « venu de Solo » ; ses fichiers : « à moi »), jamais une liste écrite à la
main. La fiche détaillée des skills (leurs canevas, où ils sont branchés) reste celle de `canevas_skills`.

Lecture seule. Sans dépendance hors de PyYAML.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontmatter  # noqa: E402

# (id, icône, nom au singulier, nom dans la rangée, couleur du lexique, définition) — la liste unique des pièces
PIECES = (
    ("focus", "🧭", "focus", "focus", "--c0",
     "Ton focus : tes projets, dans ton ordre, et ce qui passe devant. Ton assistant le relit chaque matin pour savoir "
     "par quoi commencer."),
    ("command", "⌨️", "command", "commands", "--c2",
     "Une command (commande) : un mot que tu tapes après « {signe} » pour lancer un travail tout prêt, par exemple ta "
     "routine du matin."),
    ("skill", "🧩", "skill", "skills", "--c1",
     "Un skill : un savoir-faire écrit une fois, que ton assistant relit chaque fois que le sujet revient. Tu peux "
     "aussi le lancer en tapant son nom après « {signe} »."),
    ("agent", "🎭", "agent", "agents", "--c3",
     "Un agent : un rôle spécialisé que ton assistant prend pour une tâche — écrire, trier, surveiller."),
    ("sub-agent", "👥", "sub-agent", "sub-agents", "--c4",
     "Un sub-agent (sous-agent) : un second assistant, lancé par le tien, qui travaille à part et lui rend son "
     "résultat. Plusieurs peuvent travailler en même temps."),
    ("hook", "🛡️", "hook", "hooks", "--flou",
     "Un hook : une garde automatique. Elle se déclenche seule à un moment précis, par exemple avant un envoi, pour "
     "vérifier une règle."),
    ("module", "🧳", "module", "modules", "--doux",
     "Un module : la boîte dans laquelle tes outils arrivent. Ce n'est pas un outil, tu ne t'en sers pas : tu te sers "
     "de ce qu'il apporte. Tout ce qui vient de Solo est rangé dans un module ; certains sont là dès l'arrivée, les "
     "autres s'activent le jour où tu en as besoin, sur ton oui."),
)
# Ce que Codex fait autrement (lu dans `socle/codex.py` et `socle/EQUIVALENCES-codex.md`, tri § 11)
CODEX = {
    "command": "Sous Codex, une command est posée comme un skill : tu tapes « $ » au lieu de « / ». Les noms sont les mêmes.",
    "skill": "Sous Codex, ce sont les mêmes dossiers de skills.",
    "agent": "Sous Codex, un agent est un rôle, chargé seulement si ton dossier est déclaré « de confiance ». Sinon ton "
             "assistant lit la fiche et joue le rôle lui-même.",
    "sub-agent": "Codex a ses propres sous-agents. Le travail en parallèle n'y est pas encore mesuré.",
    "hook": "Sous Codex, chaque garde attend ton approbation une fois, dans le terminal. L'envoi de mail est coupé dans "
            "le connecteur lui-même. La garde des clics dans une page web n'a pas d'équivalent garanti.",
}
# Les gardes du moteur et du socle, dites en une phrase ; une garde inconnue est montrée par son nom de fichier.
GARDES = {
    "verrou_fichiers.py": "Garde tes fichiers : ton assistant ne supprime ni n'écrase un fichier protégé, et n'ouvre pas "
                          "tes dossiers privés.",
    "verrou_gmail.py": "Refuse l'envoi et la suppression d'un mail : il prépare le brouillon, tu envoies.",
    "verrou_envoi.py": "Dans une page web, refuse de cliquer sur Envoyer, Publier ou Postuler à ta place.",
    "cta-gate.sh": "Vérifie que chaque réponse finit en te disant quoi faire ensuite.",
    "contexte-gate.sh": "Propose un point de reprise quand la conversation devient trop longue.",
    "ras_attente.py": "Empêche de te répondre « rien à signaler » tant que quelque chose t'attend.",
}
SOCLE = ("problem", "contribute")                     # posées par le socle commun dans chaque instance


def _phrase(p: Path) -> str:
    try:
        d = str(frontmatter.lire_brut(p)[0].get("description") or "").strip()
    except (frontmatter.Illisible, OSError):
        d = ""
    if not d:                                           # un en-tête que YAML refuse (un « : » dans la phrase) : la ligne, telle quelle
        try:
            m = re.search(r"(?m)^description:[ \t]*(.+)$", p.read_text(encoding="utf-8")[:4000])
        except (OSError, UnicodeDecodeError):
            m = None
        d = m.group(1).strip().strip("\"'") if m else ""
    return re.split(r"(?<=[.!?])\s|\s—\s", d, maxsplit=1)[0][:240]


def phrases(moteur: Path) -> dict:
    """Les phrases simples des pièces natives (`templates/boite-phrases.yml`) ; {} si le fichier manque."""
    try:
        t = yaml.safe_load((moteur / "templates/boite-phrases.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return {k: {str(n): str(p) for n, p in (v or {}).items()} for k, v in t.items() if isinstance(v, dict)}


def _poses(racine: Path, dossier: str, motif: str, simples: dict | None = None) -> list[dict]:
    """Ce que l'instance porte dans un dossier : un lien vers le moteur est « venu de Solo », un fichier est « à moi ».
    Une pièce native se dit par sa phrase simple ; une pièce à lui, par sa propre description."""
    base, out = racine / dossier, []
    if not base.is_dir():
        return out
    for e in sorted(base.iterdir()):
        f = e / "SKILL.md" if motif == "skill" else e
        if e.name.startswith((".", "_")) or not f.is_file() or (motif != "skill" and e.suffix != ".md"):
            continue
        lie = e.is_symlink() or f.is_symlink()
        nom = e.name if motif == "skill" else e.stem
        out.append({"nom": nom, "phrase": (lie and (simples or {}).get(nom)) or _phrase(f), "origine": "solo" if lie else "moi"})
    return out


def _focus(racine: Path) -> list[dict]:
    import boussole
    try:
        cap = boussole.lire_cap(racine) or {}
    except boussole.Refus:
        return []
    return [{"nom": str(p.get("nom") or p.get("id")), "phrase": "", "origine": "moi"}
            for p in cap.get("projets") or [] if p.get("boussole") != "non"]


def _modules(table: dict, actifs: list[str], simples: dict | None = None, noms: dict | None = None) -> list[dict]:
    """Tous les modules publiés, ceux que tout le monde a compris (21/12 : c'est là que le natif est rangé) : toujours
    là, actif ou à activer, avec ce qu'il pose."""
    out = []
    for nom, d in (table.get("modules") or {}).items():
        if d.get("publie") is False:
            continue
        fixe = bool(d.get("toujours"))
        out.append({"nom": nom, "titre": (noms or {}).get(nom, nom), "phrase": (simples or {}).get(nom, ""),
                    "origine": "solo", "toujours": fixe,
                    "actif": fixe or nom in actifs,
                    "pose": {"commands": list(d.get("commandes") or []), "skills": list(d.get("skills") or []),
                             "agents": list(d.get("agents") or [])}})
    return sorted(out, key=lambda m: (not m["toujours"], not m["actif"], m["nom"]))


def _rangement(table: dict) -> dict:
    """De quel module vient chaque pièce native : {(genre, nom): module}."""
    return {(genre, str(n)): nom for nom, d in (table.get("modules") or {}).items()
            for genre, cle in (("command", "commandes"), ("skill", "skills"), ("agent", "agents")) for n in d.get(cle) or []}


def _sub_agents(racine: Path, simples: dict) -> list[dict]:
    """En mode rapide (`solo mode`, jamais sous Codex) : les agents lancés en fond, un par domaine le matin
    (`/morning-routine`) et les deux de la porte `/opportunity`. En économe : aucun, une chose après l'autre."""
    import mode
    if mode.effectif(racine) != "rapide":
        return []
    quand = {"radar": "tes offres, en fond", "passeur": "tes organismes, en fond", "buzz": "tes réseaux, en fond",
             "kiosque": "ta veille, en fond"}                                   # jamais facteur : la boîte se passe avec lui
    return [{"nom": n, "phrase": simples.get(n, ""), "origine": "solo", "quand": q} for n, q in quand.items()
            if (racine / f".claude/agents/{n}.md").is_file()]


def _hooks(racine: Path) -> list[dict]:
    """Les gardes réellement branchées dans `.claude/settings.json` (avant une action, à la fin d'une réponse)."""
    try:
        s = json.loads((racine / ".claude/settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    vus: dict[str, dict] = {}
    for moment in ("PreToolUse", "Stop"):
        for e in (s.get("hooks") or {}).get(moment) or []:
            for h in e.get("hooks") or []:
                m = re.search(r"([\w-]+\.(?:py|sh))", str(h.get("command") or ""))
                if m and m.group(1) not in vus:
                    vus[m.group(1)] = {"nom": m.group(1).rsplit(".", 1)[0].replace("_", " "), "origine": "solo",
                                       "phrase": GARDES.get(m.group(1), "Une garde ajoutée à ton assistant."),
                                       "quand": "avant une action" if moment == "PreToolUse" else "à la fin d'une réponse"}
    return list(vus.values())


def boite(racine: Path, moteur: Path) -> dict:
    """Les données de la rangée : l'outil de l'instance, puis chaque pièce avec ses éléments."""
    try:
        inst = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        inst = {}
    try:
        table = yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        table = {}
    anciens = table.get("anciens") or {}
    actifs = [str(anciens.get(m.strip(), m.strip()) or "") for m in str(inst.get("modules") or "").split(",") if m.strip()]
    outil = str(inst.get("outil") or "claude")
    dit = phrases(moteur)
    items = {"focus": _focus(racine),
             "command": _poses(racine, ".claude/commands", "commande", dit.get("commands")),
             "skill": _poses(racine, ".claude/skills", "skill", dit.get("skills")),
             "module": _modules(table, actifs, dit.get("modules"), dit.get("noms_modules")),
             "agent": _poses(racine, ".claude/agents", "agent", dit.get("agents")),
             "sub-agent": _sub_agents(racine, dit.get("agents") or {}),
             "hook": _hooks(racine)}
    range_ = _rangement(table)
    for genre in ("command", "skill", "agent"):
        for x in items[genre]:
            if x["origine"] == "solo" and (genre, x["nom"]) in range_:
                x["module"] = (dit.get("noms_modules") or {}).get(range_[(genre, x["nom"])], range_[(genre, x["nom"])])
    import facon
    facons = {f["nom"] for f in facon.lire(racine) if f["etat"] != "orpheline"}
    for genre in ("command", "skill", "agent"):
        for x in items[genre]:
            if x["origine"] == "solo" and x["nom"] in facons:
                x["facon"] = True
    for c in items["command"]:
        c["entretien"] = c["nom"] in SOCLE or c["nom"] == "update-assistant"
    return {"outil": outil if outil in ("claude", "codex", "les-deux") else "claude", "codex": CODEX,
            "pieces": [{"id": i, "icone": ic, "nom": n, "pluriel": pl, "k": k, "def": d, "items": items[i]}
                       for i, ic, n, pl, k, d in PIECES]}
