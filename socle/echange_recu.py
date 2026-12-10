"""Un message reçu, en fiche d'échange (lot B du fonds, FB-7, 01/12/2026) — séparé de `fiches.py`.

Cause (carnet L8) : le schéma des échanges ne connaissait que les envois ; une annulation reçue s'est écrite en prose
et quatre fichiers ont gardé « l'appel est confirmé ». Un reçu est une fiche `echange` de statut `recu` (et
`type_echange: recu`), posée à la main sur déclaration de l'utilisateur, avec sa preuve (id du fil) ; son corps est
le texte exact reçu. Aucune collecte automatique de la boîte ici.

Design check de Rex (01/12, ✅ sous conditions) : `de` ne désigne jamais l'utilisateur (1) ; l'auteur d'un reçu
n'est jamais l'utilisateur (2, `fonds._auteur_de`) ; « reçu » testé avant « envoyé » (3, `fonds._etat_fiche`) ; un
reçu est gelé — ni corps, ni `de`/`recu_le`/`preuve`/`type_echange`, ni statut vers ou depuis `recu` (4) ; `statut`
et `type_echange` cohérents dans les deux sens (5) ; le chemin se tire d'un `recu_le` validé, par les groupes de sa
regex (6) ; pas de « ou » dans les conditions du schéma (7).
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

RECU = "recu"
GELES = {"de", "recu_le", "preuve", "type_echange", "statut"}
RECU_LE = re.compile(r"^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})$")


class Refus(Exception):
    pass


def est_recu(fm: dict) -> bool:
    return fm.get("type") == "echange" and RECU in (fm.get("statut"), fm.get("type_echange"))


def coherence(fm: dict) -> list[str]:
    """(5) statut=recu ⇔ type_echange=recu."""
    if fm.get("type") != "echange" or (fm.get("statut") == RECU) == (fm.get("type_echange") == RECU):
        return []
    return ["statut recu et type_echange recu vont ensemble"]


def chemin(base: Path, fm: dict) -> Path:
    """(6) `echanges/AAAAMMJJ_recu-HHMM.md`, à la date et l'heure de `recu_le` — refusé s'il n'est pas valide."""
    m = RECU_LE.match(str(fm.get("recu_le") or ""))
    if not m:
        raise Refus("recu_le : AAAA-MM-JJ HH:MM attendu (l'heure du message reçu)")
    return base / "echanges" / f"{m[1]}{m[2]}{m[3]}_recu-{m[4]}{m[5]}.md"


def _plat(t: str) -> str:
    return " ".join(unicodedata.normalize("NFC", str(t)).casefold().strip("[] ").split())


def _adresses(x) -> set[str]:
    if isinstance(x, dict):
        return set().union(*(_adresses(v) for v in x.values())) if x else set()
    if isinstance(x, list):
        return set().union(*(_adresses(v) for v in x)) if x else set()
    return {_plat(x)} if isinstance(x, str) and "@" in x and "*" not in x else set()


def de_utilisateur(root: Path, de: str, prenom: str, dossier: str) -> bool:
    """(1) Vrai si `de` désigne l'utilisateur : son prénom, le lien de son dossier, une de ses adresses."""
    v = _plat(de)
    soi = {_plat(prenom), _plat(dossier.strip("/").split("/")[-1])} - {""}
    try:
        comptes = yaml.safe_load((root / "config/comptes.yml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        comptes = None
    return v in soi or v in _adresses(comptes) or any(re.search(rf"<{re.escape(a)}>", v) for a in _adresses(comptes))


def gel(fm: dict, champs: dict, ajout: str | None, remplace: str | None, rel: str) -> None:
    """(4) Un reçu ne se modifie plus ; un statut ne devient ni ne quitte `recu` par `set`."""
    if fm.get("type") != "echange":
        return
    if est_recu(fm):
        if ajout is not None or remplace is not None:
            raise Refus(f"{rel} : message reçu, son texte est gelé")
        if touches := sorted(GELES & set(champs)):
            raise Refus(f"{rel} : message reçu, champ(s) gelé(s) : {', '.join(touches)}")
    elif RECU in (champs.get("statut"), champs.get("type_echange")):
        raise Refus(f"{rel} : un reçu ne naît que par `fiche new echange statut=recu …`, jamais par `set`")
