#!/usr/bin/env python3
"""La réponse arrivée sur une action en attente (C-048 point 5, décidé le 12/12/2026).

Le cas réel : un expert avait répondu dans un fil ; l'action de suivi disait encore « en attente de sa réponse » sept
jours plus tard. Une action `en_attente` d'un tiers porte son fil Gmail (`fil` : `{compte, id}`, facultatif, validé par
`tracking`) ; chaque matin, le brief relit chaque fil en attente, quel que soit son âge, et monte en tête « réponse
reçue, à traiter » quand le dernier message ne vient plus de la boîte elle-même. Gmail seulement, dit comme tel.
Module à part : `brief.py` est gelé en taille (`test_secu_lot1.Tailles`) — on découpe plutôt que grossir.
"""
from __future__ import annotations

import re
from pathlib import Path

import instance
import tracking


def en_attente(etat: dict) -> list[dict]:
    return [a for a in etat.get("actions", []) if a.get("status") == "en_attente" and isinstance(a.get("fil"), dict)]


def relire(g, root: Path, compte: str, src: dict) -> list[dict]:
    """Lecture du courrier du jour de `compte` (`g.fils_24h()`, rendue telle quelle) ET de chaque fil en attente sur
    cette boîte, rangé dans `src["fils_attente"]`. Un fil illisible se dit (`src["erreurs"]`), il ne fait pas taire les
    autres ni la boîte."""
    from googleapiclient.discovery import build
    lus = src.setdefault("fils_attente", {})
    actions = [a for a in en_attente(tracking.read_json(root / "suivi/etat.json")) if a["fil"]["compte"] == compte]
    if actions:
        t = build("gmail", "v1", credentials=g.creds, cache_discovery=False).users().threads()
        for a in actions:
            try:
                lus[a["id"]] = t.get(userId="me", id=a["fil"]["id"], format="metadata",
                                     metadataHeaders=["From", "Subject", "Date"]).execute(num_retries=instance.REPRISES)
            except Exception as x:  # noqa: BLE001
                src.setdefault("erreurs", {})[f"fil {a['id']}"] = f"{type(x).__name__} : {str(x)[:80]}"
    return g.fils_24h()


def _dernier(thread: dict) -> tuple[str, str, str]:
    m = (thread.get("messages") or [{}])[-1]
    h = {x["name"].lower(): x["value"] for x in m.get("payload", {}).get("headers", [])}
    de = re.search(r"<([^>]+)>", h.get("from", ""))
    return (de[1] if de else h.get("from", "")).strip().lower(), h.get("subject", ""), h.get("date", "")


def reponses(comptes: dict, etat: dict, src: dict) -> dict:
    lus = src.get("fils_attente") or {}
    recues, non_lus = [], []
    for a in en_attente(etat):
        t = lus.get(a["id"])
        if t is None:
            non_lus.append(a["id"])
            continue
        moi = ((comptes.get(a["fil"]["compte"]) or {}).get("adresse") or "").lower()
        de, objet, le = _dernier(t)
        if de and de != moi:
            recues.append({"id": a["id"], "de": de, "objet": objet[:70], "le": le[:16]})
    return {"recues": recues, "non_lus": non_lus}


def reco(data: dict, comptes: dict, etat: dict, src: dict, reco_du_jour: str) -> str:
    """Range les réponses dans `data["reponses"]` ; une réponse qui attend passe avant tout le reste de la reco."""
    data["reponses"] = r = reponses(comptes, etat, src)
    if not r["recues"]:
        return reco_du_jour
    return f"traiter d'abord la réponse reçue sur {', '.join(x['id'] for x in r['recues'])} (/inbox), puis : {reco_du_jour}"


def en_tete(data: dict, lignes: list[str]) -> None:
    """Juste sous le titre du matin. Un fil que le matin n'a pas relu se dit : jamais un zéro silencieux."""
    r = data.get("reponses") or {}
    tete = [f"📨 RÉPONSE REÇUE  {x['id']} — {x['de']} a répondu (« {x['objet']} », {x['le']}) : à traiter → /inbox"
            for x in r.get("recues") or []]
    if r.get("non_lus"):
        # C-081 C : « non relu » se lisait « un message non lu » ; c'est le matin qui n'a pas pu relire le fil
        tete.append(f"📨 FILS EN ATTENTE  {len(r['non_lus'])} fil(s) non vérifié(s) ce matin ({', '.join(r['non_lus'][:3])})"
                    " : sa boîte n'a pas été lue, une réponse éventuelle n'est pas vue — rien de nouveau n'est signalé")
    lignes[1:1] = tete
