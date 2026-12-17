"""L'inventaire des compétences et le registre des écarts de la vitrine (lot D du plan v2, 16/12/2026 — C-057 d11,
C-058 § « L'inventaire » et règle 5).

- **L'inventaire** (`<dossier de l'utilisateur>/inventaire-competences.md`, posé au premier besoin depuis
  `templates/inventaire-competences.md`) : un tableau par famille (concevoir · construire et livrer · contrôler · former
  et accompagner · diriger), une ligne par outil ou savoir-faire : **niveau** (maîtrisé · pratiqué · pas encore · pas mon
  métier), **preuve**, **validé** (une date : vide = une proposition), et la **règle de tri** propre à l'utilisateur
  (« exigé au cœur = PASSE ») — dans sa ligne, jamais dans le skill commun `scoring`.
- **`inventaire face "<exigence>" …`** : le test « les yeux fermés » de `scoring` — chaque exigence centrale d'une offre
  face à une ligne validée : maîtrisé ou pratiqué = tient · pas encore ou pas mon métier = PASSE · absente ou non validée
  = À DISCUTER (et une ligne à proposer). Il remplace la recherche dans six fichiers à chaque offre.
- **Aucun niveau ne monte sans preuve et sans son oui** : `proposer` écrit une ligne non validée ; `valider` la date, sur
  son oui ; une ligne validée ne se réécrit pas par `proposer`.
- **Le registre des écarts** (`<dossier>/ecarts-vitrine.md`) : ce que dit une vitrine (CV, profil) quand l'utilisateur
  a choisi de la garder différente de ce qu'il dit à son assistant. Jamais corrigée sans sa demande ; le tri ne lit que
  l'inventaire et les canevas ; avant un entretien, l'écart qui peut être questionné se signale.
- Le tri automatique écarte au titre un outil « pas mon métier » validé (`hors_sujet`, lu par `criteres.regles`).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402

MOTEUR = Path(__file__).resolve().parents[1]
NIVEAUX = ("maîtrisé", "pratiqué", "pas encore", "pas mon métier")
TIENT, PASSE = ("maîtrisé", "pratiqué"), ("pas encore", "pas mon métier")
COLONNES = "| Outil ou savoir-faire | Niveau | Preuve | Validé | Règle de tri |"


class Refus(ValueError):
    pass


def fichier(racine: Path, nom: str = "inventaire-competences.md") -> Path:
    return racine / instance.dossier(racine) / nom


def poser(racine: Path) -> Path:
    f = fichier(racine)
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text((MOTEUR / "templates/inventaire-competences.md").read_text(encoding="utf-8"), encoding="utf-8")
    return f


def _cellules(l: str) -> list[str]:
    return [x.strip() for x in l.strip().strip("|").split("|")]


def lire(racine: Path) -> list[dict]:
    f = fichier(racine)
    if not f.is_file():
        return []
    out, famille = [], ""
    for l in f.read_text(encoding="utf-8").splitlines():
        if l.startswith("## "):
            famille = l[3:].strip()
        elif l.startswith("|") and not re.match(r"\|\s*(Outil|-)", l):
            c = (_cellules(l) + [""] * 5)[:5]
            if c[0]:
                out.append({"famille": famille, "outil": c[0], "niveau": c[1].lower(), "preuve": c[2], "valide": c[3], "regle": c[4]})
    return out


def _ecrire(racine: Path, lignes: list[dict]) -> None:
    f = poser(racine)
    texte, familles = f.read_text(encoding="utf-8"), []
    tete = texte.split("\n## ", 1)[0].rstrip() + "\n"
    for x in re.findall(r"^## (.+)$", texte, re.M):
        familles.append(x.strip())
    for x in lignes:
        if x["famille"] not in familles:
            familles.append(x["famille"])
    corps = []
    for fam in familles:
        corps += ["", f"## {fam}", "", COLONNES, "|---|---|---|---|---|"]
        corps += [f"| {x['outil']} | {x['niveau']} | {x['preuve']} | {x['valide']} | {x['regle']} |" for x in lignes if x["famille"] == fam]
    f.write_text(tete + "\n".join(corps) + "\n", encoding="utf-8")


def _cherche(lignes: list[dict], outil: str) -> dict | None:
    return next((x for x in lignes if x["outil"].lower() == outil.strip().lower()), None)


def proposer(racine: Path, famille: str, outil: str, niveau: str, preuve: str = "", regle: str = "") -> dict:
    if niveau not in NIVEAUX:
        raise Refus(f"--niveau : {' · '.join(NIVEAUX)}")
    if niveau in TIENT and not preuve.strip():
        raise Refus("un niveau « maîtrisé » ou « pratiqué » se dit avec sa preuve (--preuve) : aucun niveau ne monte sans elle")
    if any("|" in x for x in (famille, outil, preuve, regle)):
        raise Refus("pas de « | » dans une cellule")
    lignes = lire(racine)
    deja = _cherche(lignes, outil)
    if deja and deja["valide"]:
        raise Refus(f"« {deja['outil']} » est validée ({deja['valide']}) : elle ne se réécrit pas par une proposition ; "
                    "dis-lui l'écart, il tranche, puis `valider`")
    neuve = {"famille": famille.strip(), "outil": outil.strip(), "niveau": niveau, "preuve": preuve.strip(), "valide": "", "regle": regle.strip()}
    _ecrire(racine, [x for x in lignes if x is not deja] + [neuve])
    return neuve


def valider(racine: Path, outil: str, jour: date) -> dict:
    lignes = lire(racine)
    x = _cherche(lignes, outil)
    if x is None:
        raise Refus(f"« {outil} » n'est pas dans l'inventaire")
    if x["niveau"] in TIENT and not x["preuve"]:
        raise Refus(f"« {x['outil']} » : {x['niveau']} sans preuve, elle ne se valide pas")
    x["valide"] = jour.strftime("%d/%m/%Y")
    _ecrire(racine, lignes)
    return x


def face(racine: Path, exigences: list[str]) -> list[dict]:
    """Chaque exigence face à l'inventaire : tient · PASSE · À DISCUTER, avec la ligne et sa règle."""
    lignes = [x for x in lire(racine)]
    out = []
    for e in exigences:
        bas = e.strip().lower()
        x = next((l for l in lignes if l["outil"].lower() in bas or bas in l["outil"].lower()), None)
        if x is None:
            out.append({"exigence": e, "verdict": "À DISCUTER", "pourquoi": "absente de l'inventaire : une ligne à proposer"})
        elif not x["valide"]:
            out.append({"exigence": e, "verdict": "À DISCUTER", "pourquoi": f"« {x['outil']} » n'est pas encore validée"})
        else:
            out.append({"exigence": e, "verdict": "tient" if x["niveau"] in TIENT else "PASSE",
                        "pourquoi": f"« {x['outil']} » : {x['niveau']}" + (f" — sa règle : {x['regle']}" if x["regle"] else "")})
    return out


def hors_sujet(racine: Path) -> list[str]:
    """Les outils validés « pas mon métier » : le tri automatique les écarte au titre."""
    return [x["outil"] for x in lire(racine) if x["valide"] and x["niveau"] == "pas mon métier"]


def ecart(racine: Path, vitrine: str, ou: str, dit: str, jour: date) -> Path:
    f = fichier(racine, "ecarts-vitrine.md")
    if not all(x.strip() for x in (vitrine, ou, dit)) or any("|" in x for x in (vitrine, ou, dit)):
        raise Refus("--vitrine, --ou, --dit : trois textes, sans « | »")
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# Les écarts de mes vitrines\n\nCe que mes vitrines disent, gardé par mon choix, et ce que j'en ai dit. Jamais "
                     "corrigé sans ma demande ; le tri des offres ne lit pas ce fichier.\n\n"
                     "| Ce que dit la vitrine | Où | Ce que j'en ai dit | Le |\n|---|---|---|---|\n", encoding="utf-8")
    with f.open("a", encoding="utf-8") as h:
        h.write(f"| {vitrine.strip()} | {ou.strip()} | {dit.strip()} | {jour.strftime('%d/%m/%Y')} |\n")
    return f


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["voir", "proposer", "valider", "face", "ecart"], default="voir")
    p.add_argument("quoi", nargs="*")
    for x in ("famille", "niveau", "preuve", "regle", "vitrine", "ou", "dit"):
        p.add_argument(f"--{x}", default="")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    jour = date.fromisoformat(a.date) if a.date else date.today()
    try:
        if a.action == "proposer":
            x = proposer(racine, a.famille or "À ranger", " ".join(a.quoi), a.niveau, a.preuve, a.regle)
            print(f"📝 proposée : {x['outil']} — {x['niveau']} (validée seulement sur son oui : `inventaire valider \"{x['outil']}\"`)")
        elif a.action == "valider":
            x = valider(racine, " ".join(a.quoi), jour)
            print(f"✅ validée le {x['valide']} : {x['outil']} — {x['niveau']}")
        elif a.action == "face":
            for r in face(racine, a.quoi):
                print(f"{'✅' if r['verdict'] == 'tient' else '⛔' if r['verdict'] == 'PASSE' else '❔'} {r['exigence']} — "
                      f"{r['verdict']} ({r['pourquoi']})")
        elif a.action == "ecart":
            print(f"✅ écart noté : {ecart(racine, a.vitrine, a.ou, a.dit, jour).relative_to(racine)} (la vitrine n'est pas touchée)")
        else:
            poser(racine)
            lignes = lire(racine)
            print(f"🧰 INVENTAIRE — {len(lignes)} ligne(s), dont {sum(1 for x in lignes if not x['valide'])} proposition(s)")
            print("\n".join(f"- {x['outil']} · {x['niveau']} · {x['valide'] or 'à valider'}" for x in lignes))
    except Refus as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
