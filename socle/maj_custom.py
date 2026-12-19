"""Ce que la mise à jour touche dans les fichiers de l'utilisateur (solo v0.1.8, lot 3 — décision du fondateur du
17/12 : `/update-assistant` liste lui-même ce que la mise à jour touche dans le custom de l'instance).

Lu par `solo init <instance> --maj-reglages [--plan]` avant toute écriture. Pour chaque fichier de l'instance que le
plan réécrit ou retire (jamais un lien vers le moteur) : ce qui s'ajoute, et surtout ce qui **disparaîtrait** de sa
version, ligne pour ligne. La règle « rien ne s'écrase » : une ligne à lui qui partirait est montrée avant la pose, et
`/update-assistant` ne pose rien sans son oui sur elle. Rien n'est écrit ici.
"""
from __future__ import annotations

import os
from pathlib import Path

ENTETE = "🧩 TON CUSTOM FACE À CETTE MISE À JOUR"
MONTRE = 3                                           # les premières lignes retirées, citées ; le reste se compte


def _lignes(texte: str) -> list[str]:
    return [l.rstrip() for l in texte.splitlines() if l.strip()]


def touche(cible: Path, ops: list[tuple]) -> str:
    """Le bloc à afficher sous le plan, fin de ligne comprise ; une seule ligne quand rien de sien n'est touché."""
    cible = Path(cible).expanduser().resolve()
    out = []
    for op in ops:
        chemin = cible / op[1]
        if op[0] not in ("remplacer", "fichier", "retirer") or chemin.is_symlink() or not chemin.is_file():
            continue                                 # un lien du moteur, ou un fichier neuf : rien de sien
        try:
            avant = chemin.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            out.append(f"⚠️ {op[1]} : illisible ici — regarde-le avant de poser")
            continue
        if op[0] == "retirer":
            out.append(f"⚠️ {op[1]} : retiré ({len(_lignes(avant))} ligne(s)) — vérifie qu'il n'est pas à toi avant de poser")
            continue
        apres = set(_lignes(op[2]))
        partent = [l for l in _lignes(avant) if l not in apres]
        viennent = len([l for l in _lignes(op[2]) if l not in set(_lignes(avant))])
        if partent:
            cites = " · ".join(f"« {l.strip()[:80]} »" for l in partent[:MONTRE])
            reste = f" (et {len(partent) - MONTRE} autre(s))" if len(partent) > MONTRE else ""
            out.append(f"⚠️ {op[1]} : {len(partent)} ligne(s) de ta version partiraient — {cites}{reste}. Montre-les, "
                       "rien ne se pose sans son oui sur elles")
        else:
            out.append(f"✅ {op[1]} : réécrit, rien de ta version ne part ({viennent} ligne(s) ajoutée(s))")
    import perso                                     # C-074 B : qui lit quoi dans son custom
    try:
        liens = qui_lit(cible, perso.lire(cible))
    except (perso.Refus, OSError) as e:              # un registre illisible ne cache pas le reste du bloc
        liens = f"  ⚠️ qui lit quoi : illisible ({e})\n"
    if not out:
        return f"{ENTETE} : aucun de tes fichiers n'est réécrit ni retiré.\n" + liens
    return ENTETE + "\n" + "".join(f"  {l}\n" for l in out) + liens


# C-074 B (19/12/2026) : comparer fonction par fonction ne suffit pas ; un fichier custom peut être le SEUL lecteur
# d'un autre (le cas réel : une couche de page, seule à lire un fichier de données). Qui cite qui, dans le custom.
SAUTE = {".git", ".venv", "node_modules", "socle", "socle_commun", "__pycache__"}
TEXTES = {".md", ".py", ".html", ".js", ".yml", ".yaml", ".json", ".txt", ".css", ".sh"}
TAILLE = 400_000


def _textes(p: Path) -> list[Path]:
    fichiers = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else []
    return [f for f in fichiers if f.suffix in TEXTES and f.stat().st_size <= TAILLE]


def _archives(cible: Path) -> list[Path]:
    """Les dossiers `_archive/` de l'instance, sans descendre dans ce qui n'est pas à lui (git, environnements, moteur)."""
    out = []
    for d, sous, _ in os.walk(cible):
        sous[:] = [x for x in sous if x not in SAUTE and not (Path(d) / x).is_symlink()]
        out += [Path(d) / x for x in sous if x == "_archive"]
    return out


def _cite(texte: str, chemin: str) -> bool:
    nom = Path(chemin).name
    return chemin in texte or ("." in nom and len(nom) >= 6 and nom in texte)   # un nom de fichier, jamais un mot seul


def cites(cible: Path, entrees: list[dict]) -> dict[str, dict]:
    """{chemin : {par : [fichiers custom qui le citent], archives : [lecteurs rangés dans un _archive/]}} — citer, c'est
    le lire ou l'écrire : le texte ne dit pas lequel, le bloc dit « cité par »."""
    cible = Path(cible).expanduser().resolve()
    chemins = [str(e["chemin"]).rstrip("/") for e in entrees]
    lus = {c: "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in _textes(cible / c)) for c in chemins}
    archive = {str(f.relative_to(cible)): f.read_text(encoding="utf-8", errors="replace")
               for d in _archives(cible) for f in _textes(d)}
    return {c: {"par": [a for a in chemins if a != c and _cite(lus[a], c)],
                "archives": [a for a, t in archive.items() if _cite(t, c)]} for c in chemins}


ENTREES = (".claude/skills/", ".claude/commands/", ".claude/agents/", ".agents/skills/")


def entree(chemin: str) -> bool:
    """Un point d'entrée (skill, commande, agent) se lance par son nom : personne n'a besoin de le citer (C-080 D)."""
    return str(chemin).startswith(ENTREES)


def qui_lit(cible: Path, entrees: list[dict]) -> str:
    """Les lignes « 🔗 » du bloc 🧩 : chaque fichier custom cité par un autre, et ceux dont le seul lecteur est archivé."""
    out = []
    for c, d in cites(cible, entrees).items():
        if d["par"]:
            out.append(f"🔗 {c} ← cité par {', '.join(d['par'])} : on n'archive pas l'un sans regarder l'autre")
        elif d["archives"] and not entree(c):
            out.append(f"⚠️ {c} : son seul lecteur est archivé ({', '.join(d['archives'][:2])}) — orphelin, ou à rebrancher")
    return "".join(f"  {l}\n" for l in out)


def seul_lecteur(cible: Path, entrees: list[dict], chemin: str) -> list[str]:
    """Les fichiers custom dont `chemin` est le seul lecteur : le retirer les rendrait orphelins (refus de `perso retirer`)."""
    c = chemin.strip().rstrip("/")
    return [x for x, d in cites(cible, entrees).items() if d["par"] == [c] and not entree(x)]
