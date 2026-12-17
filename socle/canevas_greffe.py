"""La greffe d'un skill sur un canevas (lot G du plan v2, 16/12/2026 — C-059 point 2, C-060), à côté de `canevas.py`.

Le fondateur (C-060) : « le skill qui est en Key Activities va avoir dans son fonctionnement la maîtrise de générer
les key resources » ; « c'est comme ça que tout solo devrait s'architecturer ».

- **Un skill déclare ce qu'il lui faut, une fois** : `.claude/skills/<nom>/greffe.yml`, à côté de son `SKILL.md` (celui
  de l'instance d'abord, sinon celui du moteur). Par **sorte d'entité** qu'il sert (`societe`, `foyer`, `personne`…) :
  ses ressources, ses partenaires (déjà typés : capacite · acces), ses questions d'installation, ses portes (où aller
  chercher), la source qui sert de carte. **La déclaration ne nomme personne et ne dit aucun montant** (C-060 § 5.1) :
  « un cabinet d'expertise comptable », jamais son nom ; la greffe nomme, depuis la réponse de l'utilisateur.
- **Greffer** = proposer, jamais écrire seul : `canevas greffer <canevas> --skill <nom> --entite <sorte>` montre
  l'AVANT → APRÈS (la ligne d'activité dans « Ce que je fais », les ressources dans « Ce sur quoi je m'appuie », les
  partenaires dans « Avec qui ») et **seulement les questions dont la réponse manque** ; `--appliquer` écrit, sur son oui.
  Une ligne qu'il a déjà posée n'est jamais remplacée ; les lignes nouvelles arrivent en `proposition`.
- **Une même structure se greffe une fois** (`--porteur <id>`) : si un autre canevas porte déjà ce skill pour ce porteur,
  la greffe propose un lien (`relie`) vers lui, jamais les partenaires en double.
- Le canevas garde la trace : `greffes: [{skill, entite, porteur, reponses}]`.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

ID = re.compile(r"[a-z0-9][a-z0-9-]*")
MONTANT = re.compile(r"\d[\d\s.,]*\s*(€|euros?\b|k€)", re.I)
TYPES = ("capacite", "acces")


def chemin(racine: Path, moteur: Path, skill: str) -> Path | None:
    for base in (racine, moteur):
        p = base / ".claude/skills" / skill / "greffe.yml"
        if p.is_file():
            return p
    return None


def lire(racine: Path, moteur: Path, skill: str, refus: type[Exception]) -> dict:
    if not ID.fullmatch(skill or ""):
        raise refus("--skill : le nom d'un skill (minuscules, chiffres, tirets)")
    p = chemin(racine, moteur, skill)
    if p is None:
        raise refus(f"le skill « {skill} » ne déclare rien à greffer (.claude/skills/{skill}/greffe.yml) : écris d'abord sa "
                    "déclaration (ses ressources, partenaires, questions, par sorte d'entité), modèle : templates/greffe.yml")
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise refus(f"{p.name} illisible : {e}")
    valider(d, refus)
    return d


def valider(d: dict, refus: type[Exception]) -> None:
    if not isinstance(d, dict) or not str(d.get("activite") or "").strip() or not isinstance(d.get("entites"), dict) or not d["entites"]:
        raise refus("greffe.yml : {activite, entites: {<sorte>: {ressources, partenaires, questions, portes, carte}}}")
    if MONTANT.search(yaml.safe_dump(d, allow_unicode=True)):
        raise refus("greffe.yml : aucun montant dans la déclaration d'un skill (il vit dans la fiche du partenaire)")
    for sorte, e in d["entites"].items():
        if not ID.fullmatch(str(sorte)) or not isinstance(e, dict):
            raise refus(f"greffe.yml : entité « {sorte} »")
        for x in e.get("partenaires") or []:
            if not isinstance(x, dict) or x.get("type") not in TYPES or not str(x.get("texte") or "").strip():
                raise refus(f"greffe.yml ({sorte}) : un partenaire est {{texte, type: capacite|acces, role}} — un rôle, jamais un nom")
        for q in e.get("questions") or []:
            if not isinstance(q, dict) or not ID.fullmatch(str(q.get("cle") or "")) or not str(q.get("question") or "").strip():
                raise refus(f"greffe.yml ({sorte}) : une question est {{cle, question}}")


def _mots(t: str) -> set[str]:
    return set(re.findall(r"\w+", unicodedata.normalize("NFC", str(t or "")).casefold()))


def _meme_partenaire(lignes: list[dict], p: dict, nom: str | None) -> dict | None:
    """La ligne de « Avec qui » qui est déjà ce partenaire : le même nom, ou son rôle dit dans le texte (« Le club »
    pour le rôle `club`). Jamais deviné au-delà : sinon une ligne de plus, que l'utilisateur fusionne s'il le veut."""
    for x in lignes:
        t = _texte(x)
        if (nom and t.casefold() == str(nom).strip().casefold()) or (p.get("role") and p["role"].casefold() in _mots(t)):
            return x
    return None


def _texte(x) -> str:
    return (x.get("texte") if isinstance(x, dict) else str(x)).strip()


def proposer(c: dict, decl: dict, skill: str, entite: str, porteur: str | None, reponses: dict, autres: list[dict],
             refus: type[Exception]) -> dict:
    """Le canevas après la greffe (rien n'est écrit ici), les lignes ajoutées, et les questions qui manquent encore."""
    if entite not in decl["entites"]:
        raise refus(f"--entite : {' · '.join(decl['entites'])} (les sortes d'entité que « {skill} » déclare)")
    e = decl["entites"][entite]
    apres = {**c, "cases": {k: [dict(x) for x in v] for k, v in c["cases"].items()}}
    deja = {_texte(x).lower() for v in apres["cases"].values() for x in v}
    ancien = next((g for g in c.get("greffes") or [] if g["skill"] == skill and g["entite"] == entite), None)
    meme = next((o for o in autres if porteur and any(g["skill"] == skill and g.get("porteur") == porteur
                                                      for g in o.get("greffes") or [])), None)
    deja_dit = next((g.get("reponses") or {} for g in (meme or {}).get("greffes") or []      # lot F : une même structure,
                     if g["skill"] == skill and g.get("porteur") == porteur), {})            # ses réponses déjà données
    connues = {**deja_dit, **((ancien or {}).get("reponses") or {}),
               **{k: v for k, v in (reponses or {}).items() if v not in (None, "")}}
    ajouts: list[tuple[str, str]] = []
    trouves: set[str] = set()

    def ajouter(case: str, ligne: dict) -> None:
        if ligne["texte"].lower() not in deja:
            apres["cases"].setdefault(case, []).append(ligne | {"origine": "proposition"})
            deja.add(ligne["texte"].lower())
            ajouts.append((case, ligne["texte"]))

    ajouter("fais", {"texte": decl["activite"].strip(), "detail": f"le skill « {skill} », greffé", "execute": f"skill:{skill}"})
    for x in apres["cases"].get("fais") or []:            # lot H (C-062) : une ligne déjà là reçoit sa marque, son texte reste
        if _texte(x).lower() == decl["activite"].strip().lower() and not x.get("execute"):
            x["execute"] = f"skill:{skill}"
    if meme:                                                 # une même structure : un lien, jamais les partenaires en double
        relie = [dict(r) for r in apres.get("relie") or []]
        if not any(r.get("canevas") == meme["id"] for r in relie):
            relie.append({"canevas": meme["id"], "sens": "servi", "mot": f"son « {skill} » est porté par"})
            ajouts.append(("relie", meme["id"]))
        apres["relie"] = relie
    else:
        for r in e.get("ressources") or []:
            ajouter("appui", {"texte": _texte(r)} | ({"detail": r["source"]} if isinstance(r, dict) and r.get("source") else {}))
        if e.get("carte"):
            ajouter("appui", {"texte": str(e["carte"]).strip(), "detail": "la source qui sert de carte"})
        for p in e.get("partenaires") or []:
            nom = connues.get(p.get("role")) if p.get("role") else None
            deja_la = _meme_partenaire(apres["cases"].get("avec_qui") or [], p, nom)
            if deja_la is not None:                          # G bis (C-062) : le partenaire est déjà là, il se complète
                complete = {k: v for k, v in (("type", p["type"]), ("detail", p["texte"].strip())) if not deja_la.get(k)}
                deja_la.update(complete)
                if p.get("role"):
                    trouves.add(p["role"])
                if complete:
                    ajouts.append(("avec_qui", f"{deja_la['texte']} — complété ({', '.join(f'{k} : {v}' for k, v in complete.items())})"))
                continue
            ligne = {"texte": str(nom).strip() if nom else p["texte"].strip(), "type": p["type"]}
            if nom:
                ligne["detail"] = p["texte"].strip()        # le rôle reste à côté du nom (sa fiche dit le reste)
            ajouter("avec_qui", ligne)
        if e.get("portes"):
            titre = str(e.get("portes_titre") or decl.get("portes_titre") or "Où je trouve ce qu'il me faut").strip().rstrip(" :")
            ajouter("par_ou", {"texte": f"{titre} : " + " · ".join(str(x) for x in e["portes"])})
    questions = [q for q in e.get("questions") or [] if q["cle"] not in connues]
    questions += [{"cle": p["role"], "question": f"Qui est {p['texte'].strip().lower()} ? (sa fiche, ou son nom)"}
                  for p in e.get("partenaires") or [] if p.get("role") and p["role"] not in set(connues) | trouves and not meme]
    trace = {"skill": skill, "entite": entite, **({"porteur": porteur} if porteur else {}), "reponses": connues}
    apres["greffes"] = [g for g in c.get("greffes") or [] if not (g["skill"] == skill and g["entite"] == entite)] + [trace]
    return {"apres": apres, "ajouts": ajouts, "questions": questions, "renvoi": meme["id"] if meme else None}


def valider_trace(brut: dict, refus: type[Exception]) -> list[dict]:
    g = brut.get("greffes")
    if g is None:
        return []
    if not isinstance(g, list) or not all(isinstance(x, dict) and ID.fullmatch(str(x.get("skill") or "")) and
                                          ID.fullmatch(str(x.get("entite") or "")) for x in g):
        raise refus("`greffes` : [{skill, entite, porteur, reponses}] — écrit par `canevas greffer`, jamais à la main")
    return g


def ecran(c: dict, r: dict, ecrit: bool) -> str:
    l = [f"🌱 GREFFE — « {c['nom']} »"]
    if r["renvoi"]:
        l.append(f"  même structure que « {r['renvoi']} » : un lien vers lui, pas de partenaires en double")
    l += [f"  + {case} : {t}" for case, t in r["ajouts"]] or ["  (rien de nouveau : tout est déjà sur le canevas)"]
    if r["questions"]:
        l.append("  Questions qui manquent (une à la fois, proposition d'abord) :")
        l += [f"  ? {q['cle']} — {q['question']}" for q in r["questions"]]
    l.append("✅ écrit (en propositions : il valide ligne à ligne)" if ecrit else
             "→ rien n'est écrit : montre-le, puis sur son oui `--appliquer` (ses réponses par `--reponses <fichier>`)")
    return "\n".join(l)
