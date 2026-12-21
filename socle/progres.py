#!/usr/bin/env python3
"""Le skill qui progresse avec des faits réels (solo v0.1.9 lot 2 ; note du 18/12/2026, décisions du fondateur).

Le fondateur, le 18/12 : un skill de l'utilisateur doit pouvoir s'améliorer avec ce qu'il lit, entend et essaie, sans
devenir un fourre-tout. Quatre niveaux, et un seul renforce le skill :

    📚 proposé   une idée, avec sa source dite (lue, entendue, née d'une séance)
    🧪 essayé    l'idée mise à l'épreuve : le critère est écrit AVANT l'essai, avec la date de l'occasion
    ✅ validé    le résultat contre le critère, dit par l'utilisateur (des mots ; un chiffre s'il existe)
    ❌ laissé    essayé sans tenir le critère, ou refusé : une raison courte, et plus jamais reproposé

    solo skill progres <skill>                                              le journal, par niveau
    solo skill progres <skill> proposer --idee "…" --source "…" [--projet <id>]
    solo skill progres <skill> essayer <n> --critere "…" --le AAAA-MM-JJ
    solo skill progres <skill> resultat <n> --dit "…" (--valide | --laisse --raison "…" | --pas-encore --le AAAA-MM-JJ)
    solo skill progres <skill> appliquer <n> --regle "…" [--oui]           l'AVANT → APRÈS ; écrit sur --oui seulement

Le journal (`journal/skills/<skill>.jsonl`) reste dans l'instance : il porte des faits de sa vie. Le skill ne reçoit
que la règle générale, datée, avec le numéro du progrès qui la fonde (jamais le critère ni le résultat), dans sa
section « L'améliorer ». Un skill venu de Solo (un lien vers le moteur) n'est jamais écrit : sa règle part à son
auteur par /contribute, sans les faits. Rien ne lance de recherche : le mécanisme range ce qui arrive.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import tracking  # noqa: E402

DOSSIER = Path("journal/skills")
NOM = re.compile(r"^[a-z0-9][a-z0-9-]*$")
NIVEAUX = {"propose": "📚", "essaye": "🧪", "valide": "✅", "laisse": "❌"}
AMELIORER = re.compile(r"(?mi)^(#+|\*\*)[^\n]*l['’]améliorer[^\n]*$")   # un titre, ou une ligne en gras


class Refus(Exception):
    pass


def _plat(t: str) -> str:
    return " ".join(str(t).lower().split())


def _fichier(racine: Path, skill: str) -> Path:
    if not NOM.match(skill):
        raise Refus(f"« {skill} » : un nom de skill est en minuscules, chiffres et tirets")
    return racine / DOSSIER / f"{skill}.jsonl"


def texte_du_skill(racine: Path, skill: str) -> Path | None:
    for p in (racine / ".claude/skills" / skill / "SKILL.md", racine / ".claude/commands" / f"{skill}.md"):
        if p.is_file():
            return p
    return None


def lire(racine: Path, skill: str) -> list[dict]:
    """Les progrès d'un skill, dans l'ordre : chaque ligne du journal est l'état entier d'un progrès, la dernière gagne."""
    f = _fichier(racine, skill)
    par_n: dict[int, dict] = {}
    if f.is_file():
        for i, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if ligne.strip():
                try:
                    e = json.loads(ligne)
                except ValueError as x:
                    raise Refus(f"{f.relative_to(racine)} ligne {i} illisible ({x}) : rien n'est écrit")
                par_n[int(e["n"])] = e
    return [par_n[n] for n in sorted(par_n)]


def _ecrire(racine: Path, skill: str, e: dict) -> None:
    f = _fichier(racine, skill)
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as h:
        h.write(json.dumps(e, ensure_ascii=False) + "\n")


def _un(racine: Path, skill: str, n: int) -> dict:
    e = next((x for x in lire(racine, skill) if x["n"] == n), None)
    if not e:
        raise Refus(f"{skill} : pas de progrès n°{n} (`skill progres {skill}` les liste)")
    return e


def proposer(racine: Path, skill: str, idee: str, source: str, projet: str = "", jour: date | None = None) -> dict:
    if not texte_du_skill(racine, skill):
        raise Refus(f"{skill} : ni skill ni commande de ce nom dans ton assistant")
    if not idee.strip() or not source.strip():
        raise Refus("une idée se propose avec sa source dite (--idee et --source) : d'où vient-elle ?")
    tous = lire(racine, skill)
    for x in tous:
        if x["niveau"] == "laisse" and (_plat(x["idee"]), _plat(x["source"])) == (_plat(idee), _plat(source)):
            raise Refus(f"déjà laissée (n°{x['n']}, {x.get('raison') or 'sans raison'}) : elle n'est plus reproposée")
    e = {"n": max((x["n"] for x in tous), default=0) + 1, "niveau": "propose", "idee": idee.strip(),
         "source": source.strip(), "critere": "", "occasion": "", "resultat": "", "projet": projet,
         "le": (jour or date.today()).isoformat()}
    _ecrire(racine, skill, e)
    return e


def essayer(racine: Path, skill: str, n: int, critere: str, le: str, jour: date | None = None) -> dict:
    if not critere.strip():
        raise Refus("un essai se fait avec son critère écrit AVANT (--critere « les enfants tiennent 10 minutes ») : "
                    "sans lui, le résultat ne se mesure pas")
    try:
        occasion = date.fromisoformat(le)
    except ValueError:
        raise Refus(f"--le {le} : la date de l'occasion s'écrit AAAA-MM-JJ")
    e = _un(racine, skill, n)
    if e["niveau"] != "propose":
        raise Refus(f"n°{n} est déjà {NIVEAUX[e['niveau']]} : seul un 📚 s'essaie")
    e = {**e, "niveau": "essaye", "critere": critere.strip(), "occasion": occasion.isoformat(),
         "le": (jour or date.today()).isoformat()}
    _ecrire(racine, skill, e)
    return e


def resultat(racine: Path, skill: str, n: int, dit: str, issue: str, raison: str = "", le: str = "",
             jour: date | None = None) -> dict:
    aujourd = jour or date.today()
    e = _un(racine, skill, n)
    if e["niveau"] != "essaye" and not (issue == "laisse" and e["niveau"] == "propose"):   # refusée sans l'essayer
        raise Refus(f"n°{n} est {NIVEAUX[e['niveau']]} : un résultat se dit sur un 🧪")
    if issue == "pas-encore":
        try:
            nouvelle = date.fromisoformat(le)
        except ValueError:
            raise Refus("« pas encore » se dit avec la prochaine occasion (--le AAAA-MM-JJ) : la question revient ce jour-là")
        if nouvelle <= aujourd:
            raise Refus(f"--le {le} : la prochaine occasion est après aujourd'hui")
        e = {**e, "occasion": nouvelle.isoformat(), "le": aujourd.isoformat()}
    elif issue == "valide":
        if not dit.strip():
            raise Refus("un ✅ se dit avec le résultat, dans ses mots (--dit)")
        e = {**e, "niveau": "valide", "resultat": dit.strip(), "le": aujourd.isoformat()}
    elif issue == "laisse":
        if not raison.strip():
            raise Refus("un ❌ se dit avec une raison courte (--raison) : c'est elle qui évite de le reproposer à tort")
        e = {**e, "niveau": "laisse", "resultat": dit.strip(), "raison": raison.strip(), "le": aujourd.isoformat()}
    else:
        raise Refus("l'issue : --valide, --laisse ou --pas-encore")
    _ecrire(racine, skill, e)
    return e


def _cible_ecrivable(racine: Path, skill: str) -> Path:
    p = texte_du_skill(racine, skill)
    if not p:
        raise Refus(f"{skill} : ni skill ni commande de ce nom dans ton assistant")
    chaine = [p, *[d for d in p.parents if d != racine and d.is_relative_to(racine)]]
    if any(x.is_symlink() for x in chaine) or not p.resolve().is_relative_to(racine.resolve()):
        raise Refus(f"{skill} vient de Solo (un lien vers le moteur) : il ne s'écrit pas ici. Ta règle validée peut "
                    "partir à son auteur par /contribute, sur ton oui, sans tes faits")
    return p


def appliquer(racine: Path, skill: str, n: int, regle: str, oui: bool = False, jour: date | None = None) -> tuple[str, str, bool]:
    """(avant, après, écrit) : la section « L'améliorer » du skill, avant et après la règle validée."""
    e = _un(racine, skill, n)
    if e["niveau"] != "valide":
        raise Refus(f"n°{n} est {NIVEAUX[e['niveau']]} : seul un ✅ renforce le skill")
    if e.get("applique"):
        raise Refus(f"n°{n} est déjà dans le skill depuis le {e['applique']} : rien n'est réécrit")
    if not regle.strip():
        raise Refus("la règle s'écrit en mots généraux (--regle) : le skill ne porte ni ton critère ni ton résultat")
    p = _cible_ecrivable(racine, skill)
    texte = p.read_text(encoding="utf-8")
    m = AMELIORER.search(texte)
    if not m:
        raise Refus(f"{p.relative_to(racine)} n'a pas de section « L'améliorer » : ajoute-la d'abord (skill `canevas` § 4)")
    fin = re.search(rf"(?m)^#{{1,{len(m.group(1))}}} " if m.group(1).startswith("#") else r"(?m)^(#+ |\*\*)", texte[m.end():])
    bout = m.end() + (fin.start() if fin else len(texte) - m.end())
    avant = texte[m.start():bout].rstrip("\n")
    ligne = f"- {regle.strip()} (validé le {(jour or date.today()):%d/%m/%Y}, progrès n°{n})"
    apres = avant + "\n" + ligne
    if oui:
        reste = texte[bout:].lstrip("\n")
        tracking.atomic_write(p, texte[:m.start()] + apres + "\n" + ("\n" + reste if reste.strip() else ""))
        _ecrire(racine, skill, {**e, "applique": (jour or date.today()).isoformat()})
    return avant, apres, oui


def resume(racine: Path, skill: str) -> dict | None:
    """Pour « 🧰 Ma boîte à outils » : `3 ✅ · 1 🧪 en cours · 4 📚` et le dernier ✅ ; None sans journal."""
    try:
        tous = lire(racine, skill)
    except Refus:
        return None
    if not tous:
        return None
    c = {k: sum(1 for x in tous if x["niveau"] == k) for k in NIVEAUX}
    parts = [f"{c['valide']} ✅"] + ([f"{c['essaye']} 🧪 en cours"] if c["essaye"] else []) + ([f"{c['propose']} 📚"] if c["propose"] else [])
    der = max((x for x in tous if x["niveau"] == "valide"), key=lambda x: x["le"], default=None)
    return {"compte": " · ".join(parts),
            "dernier": f"{der['idee']} — {date.fromisoformat(der['le']):%d/%m/%Y}" if der else ""}


def echus(racine: Path, aujourd: date) -> list[dict]:
    """Les essais dont l'occasion est passée, pour la question du soir : une par essai, plus rien après la réponse."""
    out = []
    d = racine / DOSSIER
    for f in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        try:
            tous = lire(racine, f.stem)
        except Refus:
            continue
        out += [{"skill": f.stem, "n": x["n"], "idee": x["idee"], "critere": x["critere"]} for x in tous
                if x["niveau"] == "essaye" and x["occasion"] and date.fromisoformat(x["occasion"]) <= aujourd]
    return out


def ecran(skill: str, tous: list[dict]) -> str:
    if not tous:
        return f"🌱 {skill} : aucun progrès encore. Une idée lue ou entendue : `skill progres {skill} proposer --idee … --source …`\n"
    out = [f"🌱 {skill} — {resume_texte(tous)}"]
    for k in ("valide", "essaye", "propose", "laisse"):
        for x in (x for x in tous if x["niveau"] == k):
            det = {"valide": x["resultat"], "essaye": f"critère : {x['critere']} · le {x['occasion']}",
                   "propose": f"source : {x['source']}", "laisse": x.get("raison", "")}[k]
            out.append(f"{NIVEAUX[k]} n°{x['n']} {x['idee']} — {det}")
    return "\n".join(out) + "\n"


def resume_texte(tous: list[dict]) -> str:
    return " · ".join(f"{sum(1 for x in tous if x['niveau'] == k)} {v}" for k, v in NIVEAUX.items())


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["progres"]:
        argv = argv[1:]
    a = argparse.ArgumentParser(prog="skill progres", description=__doc__.split("\n\n")[0])
    a.add_argument("skill")
    a.add_argument("geste", nargs="?", choices=["proposer", "essayer", "resultat", "appliquer"])
    a.add_argument("n", nargs="?", type=int)
    for o in ("--idee", "--source", "--projet", "--critere", "--le", "--dit", "--raison", "--regle"):
        a.add_argument(o, default="")
    for o in ("--valide", "--laisse", "--pas-encore", "--oui"):
        a.add_argument(o, action="store_true")
    x = a.parse_args(argv)
    racine = instance.racine()
    try:
        if not x.geste:
            print(ecran(x.skill, lire(racine, x.skill)), end="")
            return 0
        if x.geste == "proposer":
            e = proposer(racine, x.skill, x.idee, x.source, x.projet)
            print(f"📚 n°{e['n']} gardée : {e['idee']} (source : {e['source']})")
            return 0
        if x.n is None:
            raise Refus(f"{x.geste} : le numéro du progrès (`skill progres {x.skill}` les liste)")
        if x.geste == "essayer":
            e = essayer(racine, x.skill, x.n, x.critere, x.le)
            print(f"🧪 n°{e['n']} à l'essai le {e['occasion']} — critère : {e['critere']}. Le soir venu, une question.")
        elif x.geste == "resultat":
            issue = "valide" if x.valide else "laisse" if x.laisse else "pas-encore" if x.pas_encore else ""
            e = resultat(racine, x.skill, x.n, x.dit, issue, x.raison, x.le)
            print({"valide": f"✅ n°{e['n']} validé. Pour renforcer le skill : `skill progres {x.skill} appliquer {e['n']} --regle \"…\"`",
                   "laisse": f"❌ n°{e['n']} laissé ({e.get('raison')}) : plus reproposé",
                   "essaye": f"🧪 n°{e['n']} : la question revient le {e['occasion']}"}[e["niveau"]])
        else:
            avant, apres, ecrit = appliquer(racine, x.skill, x.n, x.regle, x.oui)
            print(f"AVANT :\n{avant}\n\nAPRÈS :\n{apres}\n")
            print("✅ écrit dans le skill" if ecrit else "Rien n'est écrit : sur son oui, la même commande avec --oui")
        return 0
    except Refus as r:
        print(f"⛔ {r}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
