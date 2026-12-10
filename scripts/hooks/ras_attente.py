#!/usr/bin/env python3
"""Hook Stop — pas de « 🥾 RAS », ni de fin à une seule option, tant que quelque chose attend l'utilisateur (19/11/2026).

Pourquoi : dans une instance, l'assistant fermait un tour par « 🥾 RAS — les deux points sont traités » alors que la
file du courrier portait 42 lignes ouvertes et le suivi plus de 25 revues dues. La garde du socle (`cta-gate.sh`)
juge la FORME de la fin ; elle ne sait rien de ce qui attend dans l'instance. Ce hook, propre au moteur, regarde les
données : si la réponse se ferme par un RAS et que quelque chose attend, il refuse et donne les suites à proposer.
Étendu le même jour, après un essai réel sous Codex : la fin réécrite ne proposait qu'UNE option (la suite du sujet
en cours) alors que 7 courriers « Cash » attendaient. Refusé aussi, donc : une fin sans aucun 🥾 (la garde du socle la
refuse déjà ; ce hook ajoute, dans le même refus, ce qui attend — sinon la réécriture, relancée avec
`stop_hook_active`, ne le verrait jamais) et une fin 🥾 à une seule option. Deux options ou plus : la fin passe.

Ce qui « attend » (lu sans dépendance, par le python système) :
  - `journal/courrier/a-traiter.md` : les lignes `- [ ]` (à faire) et `- [~]` (brouillon prêt à relire), par rubrique ;
  - `suivi/etat.json` : les actions ouvertes dont la revue est due (date ≤ aujourd'hui), par priorité.
Jamais bloquant par accident : entrée illisible, fichier absent, relance déjà provoquée par un hook
(`stop_hook_active`), fin en `⏳ EN COURS` ou en `🥾` à options → exit 0. Un seul refus par fin de tour.
"""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

TERMINAL = {"terminee", "abandonnee", "traite", "classe_sans_suite", "levee"}
RAS = re.compile(r"🥾[\s*_]*RAS")
TOUCHES = re.compile("([1-9])\ufe0f?\u20e3")


def fin(message: str) -> tuple[str, int]:
    """(« ras » | « options » | « en_cours » | « aucune », nombre d'options) de la fin de réponse."""
    lignes = message.rstrip().splitlines()
    if any(l.lstrip().startswith("⏳") for l in lignes[-3:]):
        return "en_cours", 0
    bottes = [i for i, l in enumerate(lignes) if "🥾" in l]
    if not bottes:
        return "aucune", 0
    if RAS.search(lignes[bottes[-1]]) and not TOUCHES.search(lignes[bottes[-1]]):
        return "ras", 0
    # Le bloc de fin commence au « 🥾 SHERPA » s'il y en a un, sinon à la première ligne 🥾 qui porte une option.
    debut = next((i for i in reversed(bottes) if "SHERPA" in lignes[i]),
                 next((i for i in bottes if TOUCHES.search(lignes[i])), bottes[-1]))
    options = {m for l in lignes[debut:] if not l.lstrip().startswith(("💡", "💬", "📖")) for m in TOUCHES.findall(l)}
    return "options", len(options)


def racine(entree: dict) -> Path:
    d = Path(os.environ.get("CLAUDE_PROJECT_DIR") or entree.get("cwd") or Path.cwd())
    for x in (d, *d.parents):
        if (x / "config/instance.yml").is_file():
            return x
    return d


def prenom(r: Path) -> str:
    try:
        m = re.search(r"(?m)^\s*prenom:\s*(\S.*?)\s*(?:#.*)?$", (r / "config/instance.yml").read_text(encoding="utf-8"))
        return m.group(1).strip("\"'") if m else "l'utilisateur"
    except OSError:
        return "l'utilisateur"


def qui_premier(ligne: str) -> str:
    """« Fournil » depuis « … · Qui : « Fournil », boulangerie … » ; sinon le début de la ligne."""
    m = re.search(r"Qui\s*:\s*(.+?)(?:,| · |$)", ligne)
    return (m.group(1) if m else ligne).strip()[:40]


def courrier(r: Path, court: bool = False) -> list[str]:
    f = r / "journal/courrier/a-traiter.md"
    if not f.is_file():
        return []
    rubrique, a_faire, prets, premier = "", {}, 0, {}
    for l in f.read_text(encoding="utf-8").splitlines():
        if l.startswith("## "):
            rubrique = l[3:].strip()
        elif l.startswith("- [ ]"):
            a_faire[rubrique] = a_faire.get(rubrique, 0) + 1
            premier.setdefault(rubrique, re.sub(r"\s+", " ", l[5:]).strip()[:110])
        elif l.startswith("- [~]"):
            prets += 1
    out = []
    if court:
        out += [f"{n} courrier(s) « {k or 'à traiter'} » — {qui_premier(premier[k])} en tête" for k, n in list(a_faire.items())[:2]]
        if prets:
            out.append(f"{prets} brouillon(s) prêt(s) à relire")
        return out
    if prets:
        out.append(f"{prets} brouillon(s) de réponse prêt(s) à relire dans la file du courrier")
    for k, n in list(a_faire.items())[:2]:                         # l'ordre du fichier est l'ordre de priorité
        out.append(f"{n} courrier(s) à traiter dans « {k or 'la file'} » — le premier : {premier[k]}")
    reste = sum(list(a_faire.values())[2:])
    if reste:
        out.append(f"{reste} autre(s) courrier(s) ouvert(s) dans la file (`journal/courrier/a-traiter.md`)")
    return out


def revues(r: Path, aujourd: date, court: bool = False) -> list[str]:
    try:
        etat = json.loads((r / "suivi/etat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    dues = []
    for a in etat.get("actions") or []:
        jour = (a.get("review") or {}).get("date")
        try:
            if a.get("status") not in TERMINAL and jour and date.fromisoformat(jour) <= aujourd:
                dues.append((a.get("priority") or 9, jour, a.get("title") or a.get("id")))
        except (TypeError, ValueError):
            continue
    if not dues:
        return []
    dues.sort()
    if court:
        return [f"{len(dues)} revue(s) due(s) dans le suivi — {dues[0][2]} en tête"]
    return [f"{len(dues)} action(s) du suivi dont la revue est due — en tête : " + " · ".join(t for _, _, t in dues[:3])]


def attente(r: Path, aujourd: date, court: bool = False) -> list[str]:
    return courrier(r, court) + revues(r, aujourd, court)


def sous_codex(entree: dict) -> bool:
    """Même règle que `tf_harnais` (socle, transcript-format.sh) : sous Codex, le refus s'AFFICHE à l'utilisateur."""
    chemin = str(entree.get("transcript_path") or "")
    return bool(re.search(r"/sessions/.*rollout-[^/]*\.jsonl$", chemin)) or (
        "turn_id" in entree and "model" in entree and "prompt_id" not in entree)


def main() -> int:
    try:
        entree = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if entree.get("stop_hook_active") is True:
        return 0
    message = str(entree.get("last_assistant_message") or "")
    if not message.strip():
        return 0
    genre, n = fin(message)
    if genre == "en_cours" or (genre == "options" and n >= 2):
        return 0
    r = racine(entree)
    codex = sous_codex(entree)
    suites = attente(r, date.today(), court=codex)
    if not suites:
        return 0
    qui = prenom(r)
    if codex:
        # 19/11/2026 : sous Codex, ce refus revient dans la conversation en bulle « Hook feedback », côté
        # utilisateur (codex-rs/hooks/src/events/stop.rs). L'utilisateur l'a lu en entier dans son instance (« visuellement
        # c'est très chiant »). Sous Codex, il tient donc en quelques lignes lisibles par l'humain.
        sys.stderr.write(f"↩︎ Ajoute à ta fin une ou deux suites parmi ce qui attend {qui}, après la suite du sujet en cours :\n"
                         + "".join(f"• {s}\n" for s in suites))
        return 2
    titre = {"ras": "🥾 RAS refusé", "aucune": "Fin sans suites",
             "options": "Une seule option, alors que d'autres choses attendent"}[genre]
    sys.stderr.write(
        f"{titre} — des choses attendent {qui} dans cette instance, il ne doit pas avoir à demander « et maintenant ? ».\n"
        "Ferme ta réponse par un 🥾 (contrat socle/SHERPA-FORMAT.md) qui garde la suite du sujet en cours s'il y en a une,\n"
        "et AJOUTE une ou deux suites prises ci-dessous, en langage simple, la plus importante en premier, avec une\n"
        "💡 Reco. Ce qui attend :\n"
        + "".join(f"  • {s}\n" for s in suites)
        + "Tu peux ajouter une suite constructive de ton cru. N'en fais aucune sans son choix.\n"
        "Corrige en silence : ne parle ni de cette garde ni de hook, réécris simplement ta fin de réponse.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
