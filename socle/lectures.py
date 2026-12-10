"""Les lectures directes de la session, hors du fonds (lot B du fonds, B3, 30/11/2026).

Le verrou avant outil (`scripts/hooks/verrou_fichiers.py`) note chaque fichier de l'instance lu en direct — hors du
moteur et du harnais — dans `.solo/lectures.log` (`.solo/` s'ignore lui-même : rien n'entre dans git). `fonds lectures` les rend, dédoublonnés,
pour que l'assistant les nomme en fin de réponse : « ce que j'ai lu » ne dépend plus de sa mémoire.

`fonds ouvrir <sous-dossier privé> --pour <skill>` (décisions du 30/11 et 3 A du 01/12) : un skill personnel dont c'est
le travail ouvre SON sous-dossier pour 2 h, s'il est déclaré au registre de l'utilisateur (`~/.config/solo/
ouvertures.yml`) ; le verrou l'y laisse lire, l'ouverture est notée au journal. `fonds fermer` les referme toutes.
"""
from __future__ import annotations

import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

def _contrat():
    """Le contrat de `.solo/` et des ouvertures, propriété du verrou (`scripts/hooks/contrat_solo.py`) : la CLI
    valide une ouverture avec la règle même du verrou (G de Rex, 01/12/2026)."""
    import importlib.util
    f = Path(__file__).resolve().parents[1] / "scripts/hooks/contrat_solo.py"
    spec = importlib.util.spec_from_file_location("contrat_solo", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


contrat = _contrat()
ETAT, JOURNAL, OUVERTS, PRIVES, DUREE = contrat.ETAT, contrat.JOURNAL, contrat.OUVERTS, contrat.PRIVES, contrat.DUREE


class Refus(ValueError):
    pass


def _etat(racine: Path) -> Path:
    d = racine / ETAT
    if d.is_symlink():
        raise Refus(".solo/ est un lien : rien n'est écrit")
    d.mkdir(exist_ok=True)
    if not (d / ".gitignore").is_file():
        (d / ".gitignore").write_text("*\n", encoding="utf-8")
    return d


def ouvrir(racine: Path, dossier: str, pour: str, maintenant: datetime | None = None) -> str:
    """Ouvre UN sous-dossier privé pour 2 h, pour le skill que le registre de l'utilisateur y autorise (décision 3 A :
    `~/.config/solo/ouvertures.yml`, hors de l'instance). Rend la ligne à dire."""
    rel = unicodedata.normalize("NFC", str(dossier or "")).strip().strip("/")
    raison = contrat.valider(racine, rel, pour)
    if raison:
        raise Refus(f"ouvrir : {raison}")
    maintenant = maintenant or datetime.now()
    _etat(racine)
    for f in (OUVERTS, JOURNAL):
        if (racine / f).is_symlink():
            raise Refus(f"{f} est un lien : rien n'est écrit")
    with open(racine / OUVERTS, "a", encoding="utf-8") as f:
        f.write(f"{(maintenant + DUREE).isoformat(timespec='seconds')}\t{rel}\t{pour}\n")
    contrat.ecrire_journal(racine, [f"{maintenant.isoformat(timespec='seconds')}\t[ouvert pour {pour}] {contrat.propre(rel)}"])
    return f"🔓 {rel}/ ouvert pour {pour} jusqu'à {(maintenant + DUREE).strftime('%H:%M')} — le reste du privé reste fermé"


def purger(racine: Path, dossier: str) -> int:
    """Les lignes du journal qui nomment ce dossier (ou un fichier dessous) : retirées quand il quitte le périmètre
    (S38, Lex). Rend leur nombre ; un journal illisible ou lié : 0."""
    rel = unicodedata.normalize("NFC", str(dossier or "")).strip().strip("/")
    j = racine / JOURNAL
    if not rel or j.is_symlink() or not j.is_file():
        return 0
    lignes = j.read_text(encoding="utf-8", errors="replace").splitlines()
    garde = [x for x in lignes if not (lambda c: c == rel or c.startswith(rel + "/"))(
        unicodedata.normalize("NFC", x.partition("\t")[2].strip()))]
    if len(garde) != len(lignes):
        j.write_text("".join(x + "\n" for x in garde), encoding="utf-8")
    return len(lignes) - len(garde)


def fermer(racine: Path) -> str:
    f = racine / OUVERTS
    if f.is_file() and not f.is_symlink():
        f.write_text("", encoding="utf-8")
    return "🔒 dossiers privés refermés"


def commande(racine: Path, action: str, quoi: str | None, pour: str | None) -> str:
    if action == "ouvrir":
        return ouvrir(racine, quoi or "", pour or "")
    if action == "fermer":
        return fermer(racine)
    return ecran(recentes(racine))


def recentes(racine: Path, heures: float = 12, maintenant: datetime | None = None) -> list[str]:
    """Les chemins lus en direct depuis `heures`, dans l'ordre de leur première lecture."""
    f = racine / JOURNAL
    if f.is_symlink() or not f.is_file():
        return []
    depuis = (maintenant or datetime.now()) - timedelta(hours=heures)
    vus: dict[str, None] = {}
    for ligne in f.read_text(encoding="utf-8", errors="replace").splitlines()[-20000:]:
        quand, _, chemin = ligne.partition("\t")
        try:
            if datetime.fromisoformat(quand) >= depuis and chemin.strip():
                vus.setdefault(chemin.strip(), None)
        except ValueError:
            continue
    return list(vus)


def ecran(chemins: list[str]) -> str:
    if not chemins:
        return "Aucune lecture directe notée : tout est passé par le fonds ou par une commande."
    return (f"👁️ Lu en direct, hors du fonds ({len(chemins)}) — à nommer en fin de réponse :\n"
            + "\n".join(f"- {c}" for c in chemins))
