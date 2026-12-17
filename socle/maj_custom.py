"""Ce que la mise à jour touche dans les fichiers de l'utilisateur (solo v0.1.8, lot 3 — décision du fondateur du
17/12 : `/update-assistant` liste lui-même ce que la mise à jour touche dans le custom de l'instance).

Lu par `solo init <instance> --maj-reglages [--plan]` avant toute écriture. Pour chaque fichier de l'instance que le
plan réécrit ou retire (jamais un lien vers le moteur) : ce qui s'ajoute, et surtout ce qui **disparaîtrait** de sa
version, ligne pour ligne. La règle « rien ne s'écrase » : une ligne à lui qui partirait est montrée avant la pose, et
`/update-assistant` ne pose rien sans son oui sur elle. Rien n'est écrit ici.
"""
from __future__ import annotations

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
    if not out:
        return f"{ENTETE} : aucun de tes fichiers n'est réécrit ni retiré.\n"
    return ENTETE + "\n" + "".join(f"  {l}\n" for l in out)
