#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo pistes` — la carte du jour de `/opportunity` sans argument (21/12/2026, après deux essais réels de la porte).

Le texte seul laissait la session deviner : quels organismes montrer, dans quel ordre, et ce que « j'y vais B » désigne
une fois la conversation vidée. Ce script le décide et le garde. Il ne cherche rien, n'écrit aucune fiche, ne touche
aucune boîte : il lit les fiches et la sélection, et écrit un seul fichier, `journal/veille-offres/carte-du-jour.json`.

  solo pistes                 la carte en deux blocs, et le fichier du jour
  solo pistes jy-vais 2       un numéro = une offre : dit la commande qui la prend (`jobs jy-vais 2`)
  solo pistes jy-vais B       une lettre = un organisme : dit sa fiche et les gestes de sa candidature ouverte

Les offres : les titres « ### N. » de `journal/veille-offres/selection.md`, avec leurs numéros, tels quels.
Les organismes (décision de l'utilisateur fondateur du 21/12, « A ») : ceux qui sont `a_contacter`, ont une phrase vraie
et n'ont ENCORE AUCUNE candidature ouverte (un brouillon existant ferait un doublon) ; ceux de sa zone d'abord (le mot
de son réglage se lit dans le champ `zone` de la fiche), puis la fiche la plus ancienne (`cree`), puis le nom du
dossier ; `par_jour` au plus. Aucune recherche nouvelle ici : elle reste à `/opportunity organismes`.
L'accord (décision du 21/12, « A ») : tant que moins de TROIS inscriptions réelles ont eu lieu (jours distincts du
journal des alertes marquées lues), la porte s'arrête sur l'essai à blanc et attend son oui avant `--apply`.
"""
from __future__ import annotations

import json
import re
import string
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fiches  # noqa: E402
import instance  # noqa: E402
import prospection  # noqa: E402
import tracking  # noqa: E402

CARTE = Path("journal/veille-offres/carte-du-jour.json")
SELECTION = Path("journal/veille-offres/selection.md")
JOURNAL_LUS = Path("journal/courrier/jobs-journal.jsonl")
ACCORDS = 3


def offres(racine: Path) -> list[dict]:
    try:
        texte = (racine / SELECTION).read_text(encoding="utf-8")
    except OSError:
        return []
    return [{"n": int(n), "titre": t.strip()} for n, t in re.findall(r"(?m)^### (\d+)\. (.+)$", texte)]


def organismes(racine: Path) -> list[dict]:
    """Les organismes à montrer aujourd'hui, dans l'ordre, lettrés. Rien n'est deviné : la règle est dans l'en-tête."""
    r = prospection.reglage(racine)
    zone = str(r.get("zone") or "").strip().lower()
    toutes = list(fiches.fiches(racine))
    deja = {str(Path(rel).parent.parent) for rel, fm in toutes
            if fm.get("type") == "echange" and fm.get("type_echange") == "candidature" and not fm.get("opportunite")}
    retenus = []
    for rel, fm in toutes:
        dossier = str(Path(rel).parent)
        if (fm.get("type") != "organisation" or fm.get("etape_prospection") != "a_contacter"
                or not str(fm.get("phrase_vraie") or "").strip() or dossier in deja):
            continue
        dans_zone = bool(zone) and zone in str(fm.get("zone") or "").lower()
        retenus.append((not dans_zone, str(fm.get("cree") or "9999"), dossier, rel, fm))
    retenus.sort(key=lambda x: x[:3])
    return [{"lettre": string.ascii_uppercase[i], "fiche": rel, "nom": str(fm.get("nom") or Path(rel).parent.name),
             "segment": str(fm.get("categorie") or "—"), "zone": str(fm.get("zone") or "—"),
             "phrase": str(fm.get("phrase_vraie")).strip().strip("«»\" ").strip()}
            for i, (_, _, _, rel, fm) in enumerate(retenus[:min(int(r.get("par_jour") or 0), 26)])]


def preparees(racine: Path) -> int:
    """Les organismes encore à contacter dont la candidature ouverte est déjà préparée : ils ne sont pas sur la carte
    (un doublon), mais un brouillon qui dort se dit (troisième essai réel : dix dormaient sans que rien ne le montre)."""
    toutes = list(fiches.fiches(racine))
    deja = {str(Path(rel).parent.parent) for rel, fm in toutes
            if fm.get("type") == "echange" and fm.get("type_echange") == "candidature" and not fm.get("opportunite")}
    return sum(1 for rel, fm in toutes if fm.get("type") == "organisation" and fm.get("etape_prospection") == "a_contacter"
               and str(Path(rel).parent) in deja)


def inscriptions(racine: Path) -> int:
    """Le nombre de jours où des alertes ont réellement été marquées lues (le journal d'annulation de `jobs --apply`)."""
    jours = set()
    try:
        for ligne in (racine / JOURNAL_LUS).read_text(encoding="utf-8").splitlines():
            try:
                jours.add(str(json.loads(ligne).get("quand") or "")[:10])
            except (ValueError, AttributeError):
                continue
    except OSError:
        pass
    return len(jours - {""})


def carte(racine: Path, aujourd: date) -> dict:
    return {"date": aujourd.isoformat(), "offres": offres(racine), "organismes": organismes(racine),
            "preparees": preparees(racine), "inscriptions": inscriptions(racine)}


def ecran(c: dict) -> str:
    cmd, l = instance.cli(), [f"🧭 PISTES DU JOUR — {date.fromisoformat(c['date']):%d/%m/%Y}", ""]
    l.append(f"OFFRES ({len(c['offres'])}) — leurs cartes, leur note et ce qui coince : {SELECTION}")
    l += [f"  {o['n']} · {o['titre']}" for o in c["offres"]] or ["  aucune offre retenue dans la sélection"]
    l += ["", f"ORGANISMES ({len(c['organismes'])}) — non notés : la grille juge une annonce, pas un organisme"]
    l += [f"  {o['lettre']} · {o['nom']} — {o['segment']} · {o['zone']} · « {o['phrase']} »" for o in c["organismes"]] \
        or ["  aucun organisme à contacter sans candidature déjà préparée (en chercher : /opportunity organismes)"]
    if c.get("preparees"):
        l.append(f"  ✉️ {c['preparees']} autre(s) ont déjà leur candidature préparée, pas encore envoyée (/opportunity organismes relances)")
    l += ["", f"(pour toi, pas pour lui) son « j'y vais » : {cmd} pistes jy-vais <numéro ou lettre>"]
    if c["inscriptions"] < ACCORDS:
        l.append(f"🔒 inscription des offres : {c['inscriptions']} sur {ACCORDS} déjà faite(s) avec lui — montre l'essai à blanc "
                 "de `jobs --verdicts` et attends son oui avant `--apply`")
    return "\n".join(l)


def jy_vais(racine: Path, cible: str, aujourd: date) -> tuple[int, str]:
    cmd = instance.cli()
    try:
        c = json.loads((racine / CARTE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 1, f"⛔ aucune carte du jour : lancer `{cmd} pistes` d'abord"
    if c.get("date") != aujourd.isoformat():
        return 1, f"⛔ la carte date du {c.get('date')} : numéros et lettres ne valent que pour leur jour — relancer `{cmd} pistes`"
    if cible.isdigit():
        if int(cible) not in [o["n"] for o in c.get("offres") or []]:
            return 1, f"⛔ aucune offre n° {cible} sur la carte du jour ({', '.join(str(o['n']) for o in c.get('offres') or []) or 'aucune offre'})"
        return 0, (f"offre n° {cible} → si son annonce n'a jamais été lue, la lire et la rejuger d'abord (skill scoring) ; un PASSE s'arrête là.\n"
                   f"Puis : {cmd} jobs jy-vais {cible}, {cmd} index, et /opportunity <le chemin rendu> (temps 3)")
    o = next((o for o in c.get("organismes") or [] if o["lettre"] == cible.upper()), None)
    if o is None:
        return 1, f"⛔ aucune piste « {cible} » sur la carte du jour ({', '.join(x['lettre'] for x in c.get('organismes') or []) or 'aucun organisme'})"
    slug = Path(o["fiche"]).parent.name
    return 0, "\n".join([
        f"organisme {o['lettre']} · {o['nom']} → {o['fiche']}",
        "sa candidature ouverte, et elle seule (l'étape ② de /opportunity organismes) :",
        "  1. plume rédige, dans sa voix et ses règles propres, à partir de la phrase vraie de la fiche ;",
        f"  2. {cmd} fiche new echange organisation={slug} type_echange=candidature statut=brouillon --corps <fichier> ;",
        f"  3. {cmd} lint <l'échange créé>, puis l'action de relance datée ; l'utilisateur relit et envoie, jamais toi."])


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    racine, aujourd = instance.racine(), date.today()
    if argv[:1] == ["jy-vais"] and len(argv) == 2:
        code, texte = jy_vais(racine, argv[1], aujourd)
        print(texte, file=sys.stderr if code else sys.stdout)
        return code
    if argv:
        print(__doc__)
        return 0 if argv[0] in ("--aide", "--help", "-h") else 1
    c = carte(racine, aujourd)
    (racine / CARTE).parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(racine / CARTE, json.dumps(c, ensure_ascii=False, indent=1) + "\n")
    print(ecran(c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
