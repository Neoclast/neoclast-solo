"""Les droits d'écriture d'une pose (`init --maj-reglages`, `--ajouter`), vérifiés AVANT d'écrire (01/12/2026) : une
opération fermée pour ce processus (bac à sable de l'assistant) s'annonce au plan, et la pose ne commence pas ; les
réglages de l'assistant (harnais) s'annoncent d'avance. Sorti d'`init.py` (gel de taille)."""
from __future__ import annotations

import re
from pathlib import Path


HARNAIS = (".claude/settings.json", ".claude/settings.local.json", ".codex/", ".mcp.json")


def ecritures_impossibles(ops: list[tuple], cible: Path) -> list[str]:
    """Les opérations que ce processus ne peut pas écrire (contribution d'un assistant créé à partir de solo, 01/12/2026) : un essai sans rien changer —
    ouverture en écriture d'un fichier existant, création puis retrait d'un fichier ou d'un lien témoin dans le dossier
    parent. `os.access` seul ment sous un bac à sable : on essaie."""
    import uuid
    cible = cible.expanduser().resolve()
    vus, refus = {}, []
    for op in ops:
        chemin = cible / op[1]
        if op[0] != "dossier" and chemin.is_file() and not chemin.is_symlink():
            try:
                with open(chemin, "r+b"):
                    pass
            except OSError:
                refus.append(op[1])
            continue
        parent = chemin if op[0] == "dossier" else chemin.parent
        while not parent.exists() and parent != cible:
            parent = parent.parent
        cle = (parent, op[0] == "lien")
        if cle not in vus:
            essai = parent / f".solo-essai-{uuid.uuid4().hex[:8]}"
            try:
                if op[0] == "lien":
                    essai.symlink_to("essai")
                else:
                    essai.write_bytes(b"")
                essai.unlink()
                vus[cle] = True
            except OSError:
                vus[cle] = False
        if not vus[cle]:
            refus.append(op[1])
    return refus


def touche_le_harnais(ops: list[tuple]) -> list[str]:
    """Les opérations qui écrivent les réglages de l'assistant (01/12) : un assistant ne les écrit pas lui-même."""
    return [op[1] for op in ops if op[1].startswith(HARNAIS) or op[1] in HARNAIS]


def cli(cible: Path) -> str:
    m = re.search(r"(?m)^cli:[ \t]*([A-Za-z0-9_-]+)", (cible / "config/instance.yml").read_text(encoding="utf-8")) \
        if (cible / "config/instance.yml").is_file() else None
    return m.group(1) if m else "solo"


def lignes_de_droits(ops: list[tuple], cible: Path, commande: str) -> tuple[list[str], list[str]]:
    """(lignes du plan, opérations impossibles) : ce qui sera refusé, et l'annonce des réglages du harnais."""
    lance = f"lance-la toi-même : `! python3 scripts/{cli(cible)}.py init . {commande}`"
    refus = ecritures_impossibles(ops, cible)
    lignes = [f"refusé    {r} (fermé en écriture pour ce processus) — {lance}" for r in refus]
    harnais = touche_le_harnais(ops)
    if harnais and not refus:
        lignes.append(f"ℹ️ cette pose touche les réglages de ton assistant ({', '.join(harnais)}) : un assistant ne les "
                      f"écrit pas lui-même — s'il est refusé, {lance}")
    return lignes, refus


def garde(ops: list[tuple], cible: Path, commande: str, plan: bool) -> int:
    """Affiche les lignes de droits du plan ; hors `--plan`, une opération fermée arrête la pose AVANT toute écriture
    (code 1, une phrase, aucune trace Python). 0 : la suite continue."""
    import sys
    lignes, refus = lignes_de_droits(ops, cible, commande)
    for ligne in lignes:
        print(ligne)
    if refus and not plan:
        print(f"❌ rien n'est écrit : {len(refus)} opération(s) fermée(s) en écriture pour ce processus "
              f"({', '.join(refus[:3])}) — lance-la toi-même : `! python3 scripts/{cli(cible)}.py init . {commande}`",
              file=sys.stderr)
        return 1
    return 0


def lire_reponses(source: str, moteur: Path, refus: type[Exception]) -> str:
    """Les réponses de /installer : « - » = l'entrée standard (aucun fichier laissé nulle part), sinon un fichier HORS
    du moteur. Séance d'essai du 04/12/2026 : le fichier de réponses (une adresse dedans) restait dans le dossier du
    moteur après l'installation ; l'instance en garde déjà la copie (`00-boussole/reponses-installation.yml`)."""
    import sys
    if source == "-":
        return sys.stdin.read()
    chemin = Path(source).expanduser().resolve()
    if chemin == moteur or moteur in chemin.parents:
        raise refus(f"le fichier de réponses est dans le dossier du moteur ({chemin.name}) : il y resterait, avec "
                    "ses adresses. Passe les réponses par l'entrée standard : `--reponses -` (voir /installer, étape 4)")
    return chemin.read_text(encoding="utf-8")
