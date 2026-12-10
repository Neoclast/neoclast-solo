#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6", "google-api-python-client>=2.100", "pysocks>=1.7", "google-auth-oauthlib>=1.2"]
# ///
"""`solo libelles [--ecrire] [--fixtures f.json]` — relever les identifiants Gmail de la classification standard.

Lit `config/libelles.yml` (clé → nom) et `config/comptes.yml` (les boîtes) ; pour chaque boîte, liste ses libellés
Gmail (`labels.list`, lecture seule) et les rapproche par leur nom exact.
- sans `--ecrire` : dit ce qui est trouvé et ce qui manque, boîte par boîte, et n'écrit rien ;
- `--ecrire` : remplace les jetons `<id:clé>` (fichiers de tri d'une boîte) et `<id:clé:boîte>` (jobs.yml,
  veille.yml) par les identifiants ; s'il manque un seul libellé, rien n'est écrit.
Ce script ne crée aucun libellé : la session les crée par le connecteur, sur l'accord de l'utilisateur, avec la liste
exacte que ce script affiche (création seulement, jamais de suppression). Aucun mail lu, aucun envoi.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

import yaml

MOTEUR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MOTEUR / "socle"))
import instance  # noqa: E402

JETON = re.compile(r"<id:([a-z_]+)(?::([a-z0-9_-]+))?>")


class Refus(ValueError):
    pass


def lire(racine: Path) -> tuple[dict[str, str], dict[str, str]]:
    noms = (yaml.safe_load((racine / "config/libelles.yml").read_text(encoding="utf-8")) or {}).get("libelles") or {}
    comptes = (yaml.safe_load((racine / "config/comptes.yml").read_text(encoding="utf-8")) or {}).get("comptes") or {}
    if not noms or not comptes:
        raise Refus("config/libelles.yml et config/comptes.yml (module email) attendus")
    return noms, {c: str(v["adresse"]).lower() for c, v in comptes.items()}


def libelles_gmail(adresse: str) -> list[dict]:
    """labels.list sur la boîte (jeton du connecteur local) : [{id, name}]. Lecture seule."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    jeton = Path.home() / ".google_workspace_mcp/credentials" / f"{adresse}.json"
    if not jeton.is_file():
        raise Refus(f"{adresse} : jeton absent ({jeton}) — connecter la boîte au connecteur Gmail d'abord")
    cred = Credentials.from_authorized_user_file(str(jeton))
    if not cred.valid:
        cred.refresh(Request())                        # en mémoire seulement : le fichier n'est jamais réécrit
    u = build("gmail", "v1", credentials=cred, cache_discovery=False).users()
    if u.getProfile(userId="me").execute(num_retries=instance.REPRISES)["emailAddress"].lower() != adresse.lower():
        raise Refus(f"jeton d'une autre boîte que {adresse} : refus (pas de compte implicite)")
    return u.labels().list(userId="me").execute(num_retries=instance.REPRISES)["labels"]


def rapprocher(noms: dict[str, str], gmail: dict[str, list[dict]]) -> tuple[dict, dict]:
    """→ ({boîte: {clé: id}}, {boîte: [noms manquants]}) ; le nom doit être exact (Gmail les garde tels quels)."""
    ids, manquants = {}, {}
    for boite, labels in gmail.items():
        par_nom = {l["name"]: l["id"] for l in labels}
        ids[boite] = {k: par_nom[n] for k, n in noms.items() if n in par_nom}
        manquants[boite] = [n for k, n in noms.items() if n not in par_nom]
    return ids, manquants


def fichiers_a_remplir(racine: Path) -> list[Path]:
    return [p for p in sorted((racine / "config").glob("*.yml")) if JETON.search(p.read_text(encoding="utf-8"))]


def remplir(texte: str, ids: dict, boite_du_fichier: str | None) -> tuple[str, list[str]]:
    restes = []

    def sub(m):
        cle, boite = m.group(1), m.group(2) or boite_du_fichier
        if boite in ids and cle in ids[boite]:
            return ids[boite][cle]
        restes.append(m.group(0))
        return m.group(0)
    return JETON.sub(sub, texte), restes


def ecrire(racine: Path, ids: dict) -> list[str]:
    nouveaux, restes = {}, []
    for p in fichiers_a_remplir(racine):
        texte = p.read_text(encoding="utf-8")
        boite = (re.search(r"^compte:\s*([a-z0-9_-]+)", texte, re.M) or [None, None])[1]
        nouveau, r = remplir(texte, ids, boite)
        restes += [f"{p.relative_to(racine)} : {x}" for x in r]
        nouveaux[p] = nouveau
    if restes:
        raise Refus("rien n'est écrit, jetons sans libellé : " + " · ".join(restes))
    for p, t in nouveaux.items():
        p.write_text(t, encoding="utf-8")
    return [str(p.relative_to(racine)) for p in nouveaux]


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(prog="solo libelles", description=__doc__.splitlines()[0])
    a.add_argument("--ecrire", action="store_true")
    a.add_argument("--fixtures", type=Path, help="relevé de test : {boîte: [{id, name}]}")
    a.add_argument("--racine", type=Path, default=None)
    x = a.parse_args(argv)
    racine = (x.racine or instance.racine()).resolve()
    try:
        noms, comptes = lire(racine)
        fx = json.loads(x.fixtures.read_text(encoding="utf-8")) if x.fixtures else None
        gmail = {b: (fx.get(b, []) if fx is not None else libelles_gmail(adr)) for b, adr in comptes.items()}
        ids, manquants = rapprocher(noms, gmail)
        for b, adr in comptes.items():
            print(f"📮 {b} ({adr}) : {len(ids[b])}/{len(noms)} libellés trouvés")
            for n in manquants[b]:
                print(f"   ➕ à créer : {n}")
        if any(manquants.values()):
            print("→ la session crée les libellés manquants par le connecteur, sur l'accord de l'utilisateur, puis relance")
            if x.ecrire:
                raise Refus("rien n'est écrit tant qu'un libellé manque")
            return 0
        if x.ecrire:
            print("✅ identifiants écrits : " + ", ".join(ecrire(racine, ids) or ["aucun jeton à remplir"]))
        else:
            print(f"→ tout est là : `{instance.commande()} libelles --ecrire`")
    except Refus as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
