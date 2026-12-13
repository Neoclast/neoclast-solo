#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Les liens d'un assistant vers son moteur, réalignés seuls au démarrage (07/12/2026, demande du fondateur : « qu'à
chaque fois qu'une nouvelle version a été mise en place, il me soit quasiment obligatoire de faire un update en priorité
absolue pour tout mettre à jour »).

Le cas réel : le moteur a renommé deux commandes ; les liens de l'assistant vers les anciens noms pointaient dans le
vide, la porte du matin était cassée, et rien ne le disait. La mise à jour manuelle (`init --maj-reglages`) savait déjà
retirer un lien mort et poser le nouveau : personne ne la lançait. Désormais, au démarrage d'une session
(`premier_contact`, bloc SessionStart) :

- ce qui est mécanique et sans risque se fait seul et se dit en une ligne : un lien mort vers le moteur part, un lien
  manquant vers une commande, un agent, un skill ou un script du moteur se pose. Jamais un fichier de l'utilisateur :
  on ne retire qu'un lien qui pointe dans le vide du moteur, on ne pose que là où rien n'existe ;
- un pointeur Codex GÉNÉRÉ d'une commande que le moteur ne porte plus part aussi (10/12, `codex.orphelins`), jamais un
  fichier de la zone personnelle ni un texte sans la marque ; un ancien nom de la table `remplace:` de `modules.yml` se
  dit avec son nouveau nom (« /courrier → /inbox ») ;
- un ancien nom de cette table encore CITÉ dans ses textes (`` `/courrier` `` dans ses consignes, ses discours, sa
  boussole) se dit avec son héritière et les fichiers (12/12, C-048) ; jamais réécrit : un texte demande son oui ;
- ce qui demande un jugement (les règles de ses consignes, ses réglages) n'est pas touché : la ligne
  « 🔄 MISE À JOUR EN ATTENTE » le signale, et `/update-assistant` le traite avec lui.

    solo alignement                 ce que le démarrage ferait, sans rien écrire
    solo alignement demarrage       le réalignement lui-même, sans l'accueil (après un /clear, une reprise ; par `check`)
    solo alignement regles          le nombre de règles du moteur absentes de ses consignes (pour `doctor`)

Ne bloque jamais une session : toute erreur rend le démarrage muet.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MOTEUR = Path(__file__).resolve().parents[1]
SURS = (".claude/commands/", ".claude/agents/", ".claude/skills/", ".agents/skills/", "scripts/")


def morts(racine: Path, moteur: Path = MOTEUR) -> list[str]:
    """Les liens de l'instance qui pointent dans le moteur vers un fichier qui n'existe plus (commande renommée ou
    retirée). Lecture seule, sans dépendance : `doctor` s'en sert aussi."""
    bases = {str(moteur), str(moteur.resolve())}
    out = []
    for d in SURS:
        dossier = racine / d
        if dossier.is_symlink() or not dossier.is_dir():
            continue
        for e in sorted(dossier.iterdir()):
            if not e.is_symlink() or e.exists():
                continue
            direct = os.path.normpath(os.path.join(str(e.parent), os.readlink(e)))
            if any(direct == b or direct.startswith(b + os.sep) for b in bases):
                out.append(f"{d}{e.name}")
    return out


def plan(racine: Path) -> tuple[list[tuple], list[tuple]]:
    """(les liens à poser seuls, ce qui attend l'utilisateur) : le plan de `init --maj-reglages`, partagé en deux."""
    import init
    ops, _ = init.plan_maj_reglages(racine)
    surs = [op for op in ops if op[1].startswith(SURS)
            and (op[0] == "retirer" or (op[0] == "lien" and Path(op[2]).exists())
                 # le pointeur Codex d'une commande du moteur : un fichier généré, posé seulement là où rien n'existe
                 or (op[0] == "fichier" and op[1].startswith(".agents/skills/") and not (racine / op[1]).exists()))]
    return surs, [op for op in ops if op not in surs]


def realigner(racine: Path, ecrire: bool = True) -> tuple[list[str], list[str], int]:
    """(liens retirés, liens posés, nombre d'opérations qui attendent). Les liens morts partent d'abord : le plan voit
    alors la place libre et pose le lien d'aujourd'hui dans le même passage."""
    import init
    retires = []
    for rel in morts(racine):
        try:
            if ecrire:
                (racine / rel).unlink()
            retires.append(rel)
        except OSError:
            pass
    surs, reste = plan(racine)
    retires += [op[1] for op in surs if op[0] == "retirer" and op[1] not in retires]
    if ecrire and surs:
        init.appliquer_ajout(surs, racine)
    return retires, [op[1] for op in surs if op[0] in ("lien", "fichier")], len(reste)


def _nom(rel: str) -> str:
    p = Path(rel)
    if rel.startswith(".claude/commands/"):
        return f"/{p.stem}"
    if rel.startswith(".agents/skills/"):
        return f"${p.parent.name if p.name == 'SKILL.md' else p.name} (Codex)"
    return f"skill {p.name}" if "/skills/" in rel else f"agent {p.stem}" if "/agents/" in rel else rel


def remplace(moteur: Path = MOTEUR) -> dict[str, str]:
    """La table `remplace:` de `modules.yml` (10/12/2026) : ancien nom d'une commande → la commande qui fait son travail
    aujourd'hui, avec son mode (« inbox tout ») : le démarrage dit la porte exacte. Le seul registre de « qu'est devenue
    cette commande » (lu aussi par `tests/test_plafond.py`, qui compare le premier mot)."""
    import yaml
    t = yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in (t.get("remplace") or {}).items()}


# Les textes de l'instance où chercher un ancien nom cité : ses fichiers à elle, jamais un lien vers le moteur, une vue
# générée (`suivi/`, `_vues/`) ni une archive. Borné : le démarrage ne ralentit jamais pour un texte.
HORS = {".git", ".venv", "node_modules", "suivi", "_vues", "_archive", "archives", "socle", "socle_commun", "scripts"}
TEXTES = (".md", ".yml", ".yaml", ".txt")
CITE = re.compile(r"`/([a-z][a-z0-9-]*)(?=[\s`])")


def cites(racine: Path, table: dict[str, str] | None = None, plafond: int = 3000) -> dict[str, list[str]]:
    """Ancien nom de la table `remplace:` → les fichiers de l'instance qui le citent encore entre accents graves."""
    table = remplace() if table is None else table
    out: dict[str, set[str]] = {}
    vus = 0
    for dossier, sous, fichiers in os.walk(racine):
        sous[:] = sorted(x for x in sous if x not in HORS and not os.path.islink(os.path.join(dossier, x)))
        for f in sorted(fichiers):
            p = Path(dossier) / f
            if not f.endswith(TEXTES) or p.is_symlink():
                continue
            vus += 1
            if vus > plafond:
                return {k: sorted(v) for k, v in sorted(out.items())}
            try:
                if p.stat().st_size > 262144:
                    continue
                texte = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for nom in set(CITE.findall(texte)) & table.keys():
                out.setdefault(nom, set()).add(str(p.relative_to(racine)))
    return {k: sorted(v) for k, v in sorted(out.items())}


def message_cites(trouves: dict[str, list[str]], table: dict[str, str] | None = None) -> str:
    if not trouves:
        return ""
    table = remplace() if table is None else table
    quoi = " · ".join(f"/{a} → /{table[a]} ({', '.join(f[:3])}{f' +{len(f) - 3}' if len(f) > 3 else ''})"
                      for a, f in trouves.items())
    return ("📝 ANCIEN NOM CITÉ — ses textes citent encore une commande renommée : " + quoi + ". Dis-le-lui en une "
            "ligne et propose de corriger ces renvois ; ne réécris rien sans son oui.")


def _cle(rel: str) -> tuple[str, bool]:
    """(nom de la commande, vu sous Codex seulement ?) d'un chemin retiré."""
    p = Path(rel)
    if rel.startswith(".agents/skills/"):
        return (p.parent.name if p.name == "SKILL.md" else p.name), True
    return p.stem, False


def message(retires: list[str], poses: list[str], reste: int, table: dict[str, str] | None = None) -> str:
    lignes = []
    if retires or poses:
        if table is None:
            table = remplace()
        renommes: dict[str, bool] = {}                  # ancien nom → vu sous Codex seulement
        autres = []
        for x in retires:
            n, sous_codex = _cle(x)
            if n in table:
                renommes[n] = renommes.get(n, True) and sous_codex
            else:
                autres.append(x)
        quoi = [("renommé : " + ", ".join(f"${a} → ${table[a]} (Codex)" if c else f"/{a} → /{table[a]}"
                                           for a, c in renommes.items()))] if renommes else []
        quoi += [f"retiré du moteur : {', '.join(_nom(x) for x in autres)}"] if autres else []
        quoi += [f"nouveau : {', '.join(_nom(x) for x in poses)}"] if poses else []
        lignes.append("🔄 MOTEUR MIS À JOUR — les liens de l'assistant se sont réalignés seuls ; dis-le-lui en une ligne, "
                      "avant toute autre chose : " + " · ".join(quoi) + "."
                      + (" S'il tape encore un ancien nom, fais ce que fait le nouveau et redis-lui le nouveau nom."
                         if renommes else "")
                      + (" Une commande retirée a souvent été renommée : s'il la tape encore, donne-lui le nouveau nom."
                         if autres else ""))
    if reste:
        lignes.append(f"🔄 MISE À JOUR EN ATTENTE — {reste} réglage(s) ou règle(s) du moteur ne sont pas encore posés chez "
                      "lui : propose `/update-assistant` en premier, avant la routine du matin (une mise à jour en cours "
                      "passe avant le reste). « Plus tard » est une réponse : tu le rediras à la prochaine session.")
    return "\n".join(lignes)


def demarrage(racine: Path) -> str:
    """Le texte à rendre au démarrage ("" quand tout est aligné, ou sur la moindre erreur)."""
    textes = []
    for f in (lambda: message(*realigner(racine)), lambda: message_cites(cites(racine))):
        try:
            textes.append(f())
        except Exception:                               # un démarrage de session ne casse jamais pour un réalignement
            pass
    return "\n".join(t for t in textes if t)


def main(argv: list[str]) -> int:
    import instance
    racine = instance.racine().resolve()
    if argv[:1] == ["demarrage"]:                       # 09/12 : une session ouverte par /clear ne joue aucun « startup »
        if (t := demarrage(racine)):
            print(t)
        return 0
    if argv[:1] == ["regles"]:
        import yaml
        import codex
        import gabarit
        inst = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
        print(gabarit.absentes(racine, MOTEUR, gabarit.valeurs(inst), gabarit.docs(codex.outil_de(inst))))
        return 0
    try:
        retires, poses, reste = realigner(racine, ecrire=False)
    except Exception as e:
        print(f"⛔ alignement illisible : {e}")
        return 1
    texte = "\n".join(t for t in (message(retires, poses, reste).replace(
        "se sont réalignés seuls", "se réaligneront seuls au prochain démarrage"), message_cites(cites(racine))) if t)
    print(texte or "✅ aligné sur le moteur : rien à faire")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
