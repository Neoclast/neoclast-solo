"""Un cahier des charges prêt, une échéance : « lance la construction, ça presse » (C-047, 15/12/2026, version réduite).

L'utilisateur fondateur, le 11/12 : « depuis que le cahier des charges a été fait […] tu ne m'as jamais redit on lance
l'application parce que tout est prêt, ça n'attend que toi et attention, ça presse. » Quatre matins sans le rappel :
la construction n'était ni une action du suivi, ni une candidate du matin.

- `poser` — appelé par `cahier relais` : le geste suivant devient une action datée du suivi, `CONSTRUIRE-<canevas>`
  (domaine `construction`), rattachée au projet, avec l'échéance de son OKR quand elle existe. Jamais posée deux fois.
- `en_tete` — chaque matin, tant qu'elle est ouverte : une ligne en tête, « ça n'attend que toi », le nombre de jours
  depuis que tout est prêt et, s'il y a une échéance, « J-N ». Jamais silencieuse parce qu'un autre sujet occupe.

Écarté pour l'instant (C-047 point 2) : le calcul du chemin critique vers l'échéance.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import tracking

DOMAINE = "construction"
PREFIXE = "CONSTRUIRE-"


def echeance(plan: dict | None) -> str | None:
    """La date la plus lointaine que porte l'OKR (ses `echeance`), ou rien."""
    dates: list[str] = []

    def fouiller(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "echeance" and isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                    dates.append(v)
                else:
                    fouiller(v)
        elif isinstance(x, list):
            for v in x:
                fouiller(v)
    fouiller(plan or {})
    return max(dates) if dates else None


def poser(racine: Path, ident: str, titre: str, projet: str | None, dossier: Path, plan: dict | None,
          aujourd: date) -> str:
    """L'action « lancer la construction », due aujourd'hui. Rend ce qui a été fait, en une phrase."""
    aid = PREFIXE + ident
    with tracking.writer(racine):
        etat = tracking.read_json(racine / "suivi/etat.json")
        if any(x.get("id") == aid for x in [*etat["actions"], *etat.get("archives", [])]):
            return f"l'action {aid} existe déjà : gardée"
        projets = {p["id"] for p in etat["projects"]}
        if projet not in projets:
            return (f"pas d'action posée : le projet « {projet} » n'est pas au suivi — le rappel du matin attendra "
                    "qu'il y soit")
        e = echeance(plan)
        etat["actions"].append({
            "id": aid, "title": f"Lancer la construction : {titre}", "project_id": projet, "owner": "utilisateur",
            "status": "prete", "priority": 90, "domain": DOMAINE, "source": f"journal/cahier-des-charges/{ident}.yml",
            "next_step": f"ouvrir {dossier} dans VS Code (une session, pas un terminal seul), puis coller "
                         "/onboarding-methodology",
            "due": {"text": aujourd.isoformat()}, "review": {"date": aujourd.isoformat()}, "pret_le": aujourd.isoformat(),
            **({"echeance_objectif": e} if e else {}),
            "execution_policy": etat.get("execution_policy", "prepare_only"), "dependencies": []})
        tracking.save(racine, etat, aujourd)
    return f"action {aid} posée au suivi, due aujourd'hui" + (f" (échéance de l'objectif : {e})" if e else "")


def a_lancer(etat: dict, aujourd: date) -> list[dict]:
    out = []
    for a in etat.get("actions", []):
        if a.get("domain") != DOMAINE or a.get("status") in tracking.TERMINAL:
            continue
        pret = date.fromisoformat(a.get("pret_le") or aujourd.isoformat())
        e = a.get("echeance_objectif")
        out.append({"id": a["id"], "titre": a["title"].removeprefix("Lancer la construction : "),
                    "depuis": (aujourd - pret).days, "echeance": e,
                    "j": (date.fromisoformat(e) - aujourd).days if e else None})
    return out


def reco(data: dict, etat: dict, aujourd: date, reco_du_jour: str) -> str:
    """Range les constructions à lancer dans `data["construire"]` ; elles passent devant la reco du jour."""
    data["construire"] = c = a_lancer(etat, aujourd)
    if not c:
        return reco_du_jour
    return f"lancer la construction de {c[0]['titre']} (ça n'attend que toi), puis : {reco_du_jour}"


def en_tete(data: dict, lignes: list[str], suite) -> None:
    """Juste sous le titre du matin, après les réponses reçues (`suite` : l'en-tête qui les pose)."""
    n = len(lignes)
    suite(data, lignes)
    k, tete = 1 + len(lignes) - n, []
    for x in data.get("construire") or []:
        quand = "depuis aujourd'hui" if x["depuis"] <= 0 else f"depuis {x['depuis']} j"
        j = "" if x["j"] is None else (f" · J-{x['j']} avant l'échéance du {x['echeance']}" if x["j"] >= 0
                                         else f" · échéance du {x['echeance']} dépassée de {-x['j']} j")
        tete.append(f"🚀 PRÊT À CONSTRUIRE  {x['titre']} — tout est prêt {quand}, ça n'attend que toi, ça presse{j}"
                    f" → ouvre son dossier, /onboarding-methodology")
    lignes[k:k] = tete
