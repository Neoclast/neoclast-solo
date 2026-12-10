#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pyyaml>=6",
#   "google-api-python-client>=2.100",
#   "pysocks>=1.7",
#   "google-auth-oauthlib>=1.2",
# ]
# ///
"""Exécution d'un lot de `/menage` validé par l'utilisateur (migration Phase 2, point 5). Dry-run par défaut.

Verrou (dans le code, vérifié par tests/test_menage_executer.py) : rien ne s'exécute sans
`journal/menage-lot-valide.json` de moins de 2 h, dont chaque clé figure dans `config/expediteurs.yml` § decisions
avec le même numéro de lot. Chaque message est revu au moment d'agir : un expéditeur exclu d'office (relation,
banque, admin, sécurité, candidature…) n'est jamais touché, même sous une clé `*@domaine`.

Gestes, et seulement ceux-là :
- ranger / veille : étiquette `notifications` / `veille` + sortie de la réception (messages.batchModify) ;
- désinscrire + supprimer : désinscription par le seul lien en un clic RFC 8058 (POST https), puis corbeille ;
- supprimer : corbeille (messages.trash, récupérable 30 jours) ; jamais de suppression définitive ;
- garder : rien.
Pas de filtre Gmail (portée gmail.settings.basic non accordée) : `/inbox` applique les décisions à chaque passe.
Aucun envoi, aucun mailto. Chaque geste est journalisé avec son annulation dans `journal/courrier/menage-journal.jsonl`.

Usage :
  uv run scripts/menage_executer.py --lot 1            # dry-run : ce qui serait fait, sans rien toucher
  uv run scripts/menage_executer.py --lot 1 --apply    # exige le lot validé de moins de 2 h
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "socle")]
import instance  # noqa: E402
DONNEES = instance.racine()                       # les données de l'instance ; ROOT = le moteur
_spec = importlib.util.spec_from_file_location("menage", ROOT / "scripts/menage.py")
menage = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("menage", menage)
_spec.loader.exec_module(menage)
tri = menage.tri

LOT_VALIDE = DONNEES / "journal/menage-lot-valide.json"
JOURNAL = DONNEES / "journal/courrier/menage-journal.jsonl"
VALIDITE = timedelta(hours=2)
ETIQUETTE = {"ranger": "notifications", "veille": "veille"}
CORBEILLE = frozenset({"supprimer", "desinscrire_supprimer"})


class VerrouErreur(RuntimeError):
    pass


# ─────────────────────────────── verrou ───────────────────────────────

def verifier_lot(lot_valide: dict, decisions: dict, numero: int, maintenant: datetime) -> dict:
    """Rend {clé: action} du lot, ou lève VerrouErreur. Aucune autre source d'autorisation."""
    if lot_valide.get("lot") != numero:
        raise VerrouErreur(f"lot validé n° {lot_valide.get('lot')!r}, demandé {numero}")
    quand = datetime.fromisoformat(lot_valide["quand"])
    if not timedelta(0) <= maintenant - quand <= VALIDITE:
        raise VerrouErreur(f"validation du {quand:%d/%m %H:%M} hors des 2 h : redemander le GO de {instance.prenom()}")
    cles = lot_valide.get("cles") or []
    if not cles:
        raise VerrouErreur("lot validé sans clé")
    dec = {k.lower(): v for k, v in decisions.items()}
    plan = {}
    for c in cles:
        d = dec.get(c.lower())
        if not d or d.get("lot") != numero:
            raise VerrouErreur(f"{c} absent des décisions du lot {numero} dans config/expediteurs.yml")
        if d["action"] not in menage.ACTIONS:
            raise VerrouErreur(f"{c} : action inconnue {d['action']!r}")
        plan[c.lower()] = d["action"]
    return plan


def requete_gmail(cle: str) -> str:
    """'*@figma.com' → from:figma.com (couvre mail.figma.com) ; une adresse → from:adresse."""
    return f"from:{cle[2:]}" if cle.startswith("*@") else f"from:{cle}"


def cle_couvre(cle: str, adresse: str) -> bool:
    if cle.startswith("*@"):
        dom = menage._domaine(adresse)
        return dom == cle[2:] or dom.endswith("." + cle[2:])
    return adresse == cle


# ─────────────────────────────── plan ───────────────────────────────

@dataclass
class Geste:
    cle: str
    action: str
    ajouter: list[str] = field(default_factory=list)
    retirer: list[str] = field(default_factory=list)
    corbeille: list[str] = field(default_factory=list)     # ids de messages
    etiqueter: list[str] = field(default_factory=list)     # ids de messages
    desinscriptions: dict[str, str] = field(default_factory=dict)   # adresse → lien un clic
    liens_a_cliquer: dict[str, str] = field(default_factory=dict)       # lien sans un clic : l'utilisateur clique
    ecartes: Counter = field(default_factory=Counter)               # raison → nombre de messages


def planifier(cle: str, action: str, messages: list[dict], cfg: dict, domaines: set[str],
              ex: menage.Exclusions) -> Geste:
    g = Geste(cle=cle, action=action)
    etiq = cfg["etiquettes"]
    if action in ETIQUETTE:
        g.ajouter, g.retirer = [etiq[ETIQUETTE[action]]], ["INBOX"]
    for m in messages:
        c = menage.courrier_depuis_api(m)
        if not cle_couvre(cle, c.de):
            g.ecartes["hors clé"] += 1
            continue
        cat, _ = menage.categorie_tri(c, cfg, domaines)
        raison = ex.raison(c.de, cat)
        if raison:
            g.ecartes[raison] += 1                     # revu au moment d'agir : un exclu n'est jamais touché
            continue
        if action in ETIQUETTE:
            if set(g.ajouter) - c.libelles or set(g.retirer) & c.libelles:
                g.etiqueter.append(c.id)
        elif action in CORBEILLE:
            g.corbeille.append(c.id)
            if action == "desinscrire_supprimer":
                if c.desinscription == "un_clic":
                    g.desinscriptions.setdefault(c.de, c.lien)
                elif c.desinscription == "lien":
                    g.liens_a_cliquer.setdefault(c.de, c.lien)
    return g


# ─────────────────────────────── exécution ───────────────────────────────

def desinscrire_un_clic(lien: str, ouvrir=urllib.request.urlopen) -> int:
    """RFC 8058 § 3.2 : POST du corps « List-Unsubscribe=One-Click » sur le lien https. Jamais de mailto."""
    if not lien.lower().startswith("https://"):
        raise VerrouErreur(f"lien de désinscription non https refusé : {lien}")
    req = urllib.request.Request(lien, data=b"List-Unsubscribe=One-Click", method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with ouvrir(req, timeout=15) as rep:
        return rep.status


def executer(gestes: list[Geste], boite, journal: Path, compte: str, ouvrir=urllib.request.urlopen) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8") as j:
        def noter(**x):
            j.write(json.dumps({"quand": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                "compte": compte, **x}, ensure_ascii=False) + "\n")
            j.flush()

        for g in gestes:
            if g.etiqueter:
                boite.etiqueter(g.etiqueter, g.ajouter, g.retirer)
                noter(cle=g.cle, geste="etiqueter", messages=g.etiqueter, ajoute=g.ajouter, retire=g.retirer,
                      annulation={"ajouter": g.retirer, "retirer": g.ajouter})
            for adresse, lien in g.desinscriptions.items():
                try:
                    statut = desinscrire_un_clic(lien, ouvrir)
                except Exception as e:                      # une désinscription ratée n'empêche pas la corbeille
                    statut = f"échec : {type(e).__name__}"
                noter(cle=g.cle, geste="desinscription", adresse=adresse, lien=lien, statut=statut,
                      annulation="aucune (se réabonner chez l'expéditeur)")
            if g.corbeille:
                boite.corbeille(g.corbeille)
                noter(cle=g.cle, geste="corbeille", messages=g.corbeille,
                      annulation="messages.untrash sous 30 jours")


class Boite(menage.Boite):
    """Lecture héritée de menage.Boite, plus deux gestes d'écriture : étiqueter et mettre à la corbeille."""

    def messages(self, q: str, maximum: int = 5000) -> list[dict]:
        return self.entetes(self.ids(q, maximum), menage.ENTETES)

    def etiqueter(self, ids: list[str], ajouter: list[str], retirer: list[str]) -> None:
        for i in range(0, len(ids), 1000):
            self._executer(self._m.batchModify(userId="me", body={
                "ids": ids[i:i + 1000], "addLabelIds": ajouter, "removeLabelIds": retirer}))

    def corbeille(self, ids: list[str]) -> None:
        for mid in ids:
            self._executer(self._m.trash(userId="me", id=mid))


# ─────────────────────────────── CLI ───────────────────────────────

def rapport(gestes: list[Geste], appliquer: bool) -> str:
    lignes = [f"{'APPLIQUÉ' if appliquer else 'DRY-RUN'} · {len(gestes)} clés · "
              f"{sum(len(g.etiqueter) for g in gestes)} messages à ranger/veille · "
              f"{sum(len(g.corbeille) for g in gestes)} à la corbeille · "
              f"{sum(len(g.desinscriptions) for g in gestes)} désinscriptions en un clic · "
              f"{sum(len(g.liens_a_cliquer) for g in gestes)} liens laissés à {instance.prenom()}"]
    ecartes = sum((g.ecartes for g in gestes), Counter())
    ecartes.pop("hors clé", None)
    if ecartes:
        lignes.append("Écartés au moment d'agir (exclus d'office) : " +
                      " · ".join(f"{r} {n}" for r, n in ecartes.most_common()))
    for g in gestes:
        if g.etiqueter or g.corbeille or g.desinscriptions or g.liens_a_cliquer:
            lignes.append(f"  {g.cle:<45} {g.action:<22} étiq. {len(g.etiqueter):>4} · corb. {len(g.corbeille):>3}"
                          f" · désinscr. {len(g.desinscriptions)} · liens {len(g.liens_a_cliquer)}")
    for g in gestes:
        for adr, lien in g.liens_a_cliquer.items():
            lignes.append(f"  🔗 à cliquer par {instance.prenom()} — {adr} : {lien}")
    return "\n".join(lignes)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--lot", type=int, required=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--config", type=Path, default=DONNEES / "config/expediteurs.yml")
    p.add_argument("--tri", type=Path, default=DONNEES / "config/tri.yml")
    p.add_argument("--lot-valide", type=Path, default=LOT_VALIDE)
    p.add_argument("--journal", type=Path, default=JOURNAL)
    p.add_argument("--jeton", type=Path)
    a = p.parse_args(argv)

    import yaml
    men = yaml.safe_load(a.config.read_text(encoding="utf-8"))
    cfg = tri.charger_config(a.tri)
    domaines = tri.domaines_connus(cfg)
    decisions = men.get("decisions") or {}
    if a.apply:
        if not a.lot_valide.exists():
            sys.exit(f"--apply refusé : {a.lot_valide} absent (lot non validé par {instance.prenom()}).")
        try:
            plan = verifier_lot(json.loads(a.lot_valide.read_text(encoding="utf-8")), decisions, a.lot,
                                datetime.now(timezone.utc))
        except VerrouErreur as e:
            sys.exit(f"--apply refusé : {e}")
    else:
        plan = {k.lower(): v["action"] for k, v in decisions.items() if v.get("lot") == a.lot}

    boite = Boite(cfg["adresse"], a.jeton or tri.jeton_par_defaut(cfg))
    envoyes = boite.entetes(boite.ids("in:sent", 5000), ["To", "Cc"])
    ex = menage.charger_exclusions({**men, "decisions": {}}, cfg,
                                   {x for m in envoyes for x in menage.courrier_depuis_api({**m, "id": ""}).a})
    q_base = " -in:sent -in:drafts -in:chats -in:trash -in:spam"
    gestes = [planifier(cle, action, boite.messages(requete_gmail(cle) + q_base) if action != "garder" else [],
                        cfg, domaines, ex) for cle, action in plan.items()]
    if boite.manquants:
        sys.exit(f"{len(boite.manquants)} messages non lus (quota) : plan incomplet, rien n'est exécuté.")
    if a.apply:
        executer(gestes, boite, a.journal, cfg["compte"])
    print(rapport(gestes, a.apply))
    return 0


if __name__ == "__main__":
    sys.exit(main())
