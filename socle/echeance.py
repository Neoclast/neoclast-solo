#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Une action datée en une phrase (28/11/2026, lot 2 de la boussole) : « l'école attend ma proposition pour jeudi »
devient une action du suivi, datée, sans fichier de suivi à écrire à la main.

    solo echeance poser --dit <fichier>   le fichier YAML : {projet, quoi, pour (AAAA-MM-JJ), dit (ses mots, facultatif),
                                          consigne (facultatif : ce qu'on attend de lui, mot pour mot)}
    solo echeance fait <id> --dit <fichier>   c'est fait : {preuve: ce qui le montre, en une phrase}
    solo echeance                         les échéances posées ainsi qui attendent encore

L'échéance remonte au matin par sa date, dans la famille de son projet (dès J-7, règle du matin) ; une consigne
portée par l'action s'affiche la veille et le jour même (`🎤 À PRÉPARER`). Faite, elle ne revient plus.
Le projet doit être connu du suivi (nommé à `/focus-board` ou à l'installation) : sinon, on le nomme d'abord.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import tracking  # noqa: E402

SOURCE = "/echeance"


class Refus(ValueError):
    pass


def _ligne(v, quoi: str, requis: bool = True) -> str:
    if v is not None and not isinstance(v, (str, int, float, date)):   # une liste ou un alias YAML ne se développe jamais
        raise Refus(f"`{quoi}` : un texte d'une ligne")
    s = str(v or "").strip()
    if requis and not s:
        raise Refus(f"`{quoi}` manque")
    if "\n" in s:
        raise Refus(f"`{quoi}` tient sur une ligne")
    if len(s) > 300:
        raise Refus(f"`{quoi}` : 300 caractères au plus")
    return s


def est_echeance(a: dict) -> bool:
    """Une action posée par /echeance — la seule que `echeance fait` ferme : les autres ont leur propre preuve."""
    return str(a.get("source", "")).endswith(f"({SOURCE})")


# C-081 C (19/12/2026) : 🎤 sonnait sur une action technique datée avec une consigne ; il ne sonne plus que pour une
# prise de parole, dite par le titre ou la consigne.
ORAL = re.compile(r"\b(oral|orale|rendez-vous|rdv|entretien|pr[ée]sentation|pitch|r[ée]union|appel|visio|soutenance|"
                  r"intervention|atelier|conf[ée]rence|jury|d[ée]mo|table ronde|webinaire|interview)\b", re.I)


def a_preparer(a: dict) -> bool:
    """Une action qui porte sa consigne et qui est une prise de parole : le matin la redonne et propose /pitch."""
    d = str(a.get("description") or "").strip()
    return bool(d) and bool(ORAL.search(f"{a.get('title') or ''} {d}"))


def _norme(titre: str) -> str:
    return " ".join("".join(c if c.isalnum() else " " for c in unicodedata.normalize("NFC", titre).casefold()).split())


def _ident(etat: dict, projet: str, quoi: str) -> str:
    base = unicodedata.normalize("NFKD", quoi).encode("ascii", "ignore").decode().upper()
    mots = "-".join("".join(c if c.isalnum() else " " for c in base).split()[:5]) or "ACTION"
    pid = re.sub(r"[^A-Z0-9]+", "-", projet.upper()).strip("-")
    pris = {x["id"] for g in tracking.GROUPS for x in etat.get(g) or []} | {x["id"] for x in etat.get("archives") or []}
    ident, n = f"ACT-{pid}-{mots}", 1
    while ident in pris:
        n += 1
        ident = f"ACT-{pid}-{mots}-{n}"
    return ident


def poser(racine: Path, dit: dict, aujourd: date) -> dict:
    if not isinstance(dit, dict):
        raise Refus("le fichier attend {projet, quoi, pour}")
    projet, quoi = _ligne(dit.get("projet"), "projet"), _ligne(dit.get("quoi"), "quoi")
    mots, consigne = _ligne(dit.get("dit"), "dit", False), _ligne(dit.get("consigne"), "consigne", False)
    try:
        pour = date.fromisoformat(str(dit.get("pour") or "")[:10])
    except ValueError:
        raise Refus("`pour` : une date AAAA-MM-JJ (« jeudi » se traduit en date avant d'écrire)")
    if pour < aujourd:
        raise Refus(f"`pour` : {pour.isoformat()} est passé — une échéance se pose pour aujourd'hui ou plus tard")
    try:
        prenom = instance.lire(racine / "config/instance.yml")["protagoniste"]["prenom"]
    except (KeyError, TypeError, instance.InstanceIncomplete):
        raise Refus("config/instance.yml : le prénom manque (protagoniste.prenom)")
    with tracking.writer(racine):
        etat = tracking.read_json(tracking.local(racine, tracking.STATE))
        if projet not in {p["id"] for p in etat["projects"]}:
            raise Refus(f"projet inconnu : « {projet} » — nomme-le d'abord à /focus-board (il entre alors au suivi)")
        double = next((a for a in etat["actions"] if a.get("project_id") == projet and a.get("status") not in tracking.TERMINAL
                       and _norme(a.get("title", "")) == _norme(quoi)), None)
        if double:
            raise Refus(f"déjà posée : {double['id']} (« {double['title']} »)")
        a = {"id": _ident(etat, projet, quoi), "title": quoi, "status": "prete", "project_id": projet,
             "owner": prenom,
             "source": f"dit le {aujourd:%d/%m/%Y} ({SOURCE})", "domain": "projet", "priority": 50,
             "execution_policy": etat.get("execution_policy", "prepare_only"), "next_step": quoi,
             "review": {"date": pour.isoformat()}, "due": {"text": mots or pour.isoformat(), "date": pour.isoformat()}}
        if consigne:
            a["description"] = consigne
        etat["actions"].append(a)
        tracking.save(racine, etat, aujourd)
    return a


def fait(racine: Path, ident: str, preuve: str, quand: datetime) -> dict:
    preuve = _ligne(preuve, "preuve")
    with tracking.writer(racine):
        etat = tracking.read_json(tracking.local(racine, tracking.STATE))
        a = next((x for x in etat["actions"] if x["id"] == ident), None)
        if a is None or a.get("status") in tracking.TERMINAL:
            raise Refus(f"{ident} : aucune action ouverte de ce nom")
        if not est_echeance(a):
            raise Refus(f"{ident} n'est pas une échéance posée par /echeance : elle se ferme par son propre geste "
                        f"(source : {a.get('source') or '—'})")
        a["status"] = "terminee"
        a["evidence"] = a.get("evidence", []) + [{"kind": "dit", "reference": str(tracking.STATE),
                                                  "verified_at": quand.isoformat(timespec="seconds"),
                                                  "verified_by": str(a.get("owner") or "").lower() or "utilisateur"}]
        a["next_step"] = f"Faite le {quand:%d/%m/%Y} : {preuve}"
        tracking.save(racine, etat, quand.date())
    return a


def en_attente(racine: Path) -> list[dict]:
    etat = tracking.read_json(tracking.local(racine, tracking.STATE))
    return [a for a in etat["actions"] if est_echeance(a) and a.get("status") not in tracking.TERMINAL]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "poser", "fait"], default="liste")
    p.add_argument("ident", nargs="?")
    p.add_argument("--dit", type=Path, help="le fichier YAML (jamais un texte libre entre guillemets dans une commande)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action in ("poser", "fait"):
            if not a.dit or not a.dit.is_file():
                raise Refus("--dit <fichier> : un YAML")
            if a.dit.stat().st_size > 64_000:
                raise Refus("--dit : 64 Ko au plus (une phrase, pas un document)")
            dit = yaml.safe_load(a.dit.read_text(encoding="utf-8"))
            if a.action == "poser":
                x = poser(racine, dit, aujourd)
                print(f"✅ posée : {x['id']} — « {x['title']} » pour le {date.fromisoformat(x['due']['date']):%d/%m} ; "
                      "elle remontera au matin par sa date")
            else:
                if not a.ident or not isinstance(dit, dict):
                    raise Refus("fait <id> --dit <fichier {preuve: …}>")
                x = fait(racine, a.ident, dit.get("preuve"), datetime.combine(aujourd, datetime.now(ZoneInfo("Europe/Paris")).timetz()))
                print(f"✅ faite : {x['id']} — elle ne revient plus au matin")
        else:
            print("\n".join(f"- {x['id']} · « {x['title']} » · pour le {x['due'].get('date')}" for x in en_attente(racine))
                  or "Aucune échéance posée qui attende.")
    except (Refus, tracking.Invalid, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
