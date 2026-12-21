"""Le cœur de `solo formation`, sans effet de bord à l'import : les constantes, le dossier `formations/`, le journal des
séances, créer · noter une séance · déclarer acquise, l'état. Lu par la banque de questions, la page et la CLI
(`formation.py`) ; n'importe aucun d'eux. `video_fiche.py` lit le niveau par `formation.py`, qui ré-exporte."""
from __future__ import annotations

import re
import sys
import time
import unicodedata
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import frontmatter  # noqa: E402
import tracking  # noqa: E402

DOSSIER = "formations"
HORS_GIT = ("# formation : tes réponses et ton ressenti restent hors de git (FS-5)\n"
            "formations/*/reponses.jsonl\n_vues/formations.html\n")


def hors_git(racine: Path) -> bool:
    """Pose les lignes `HORS_GIT` dans le `.gitignore` de l'instance s'il leur en manque (décision Q5 du 21/11 : la
    promesse « tes réponses et ton ressenti restent hors de git » tient aussi pour une instance créée avant FS-5).
    Vrai si le fichier a changé. Un fichier déjà suivi par git le reste : `git rm --cached` est le geste de l'utilisateur."""
    p = racine / ".gitignore"
    avant = p.read_text(encoding="utf-8") if p.is_file() else ""
    lignes = set(avant.splitlines())
    manque = [l for l in HORS_GIT.splitlines() if not l.startswith("#") and l not in lignes]
    if not manque:
        return False
    tete = avant + ("\n" if avant and not avant.endswith("\n") else "")
    tracking.atomic_write(p, tete + HORS_GIT.splitlines()[0] + "\n" + "".join(l + "\n" for l in manque))
    return True
NIVEAUX = {"decouverte": "Découverte — comprendre et savoir en parler",
           "guide": "Pratique guidée — faire avec un pas-à-pas",
           "autonome": "Autonomie — faire seul, et l'expliquer"}
TYPES_SEANCE = ("quiz", "exercice", "test")
STATUTS = ("en_cours", "acquise", "abandonnee")
OBJECTIFS = {"entretien": "tenir un entretien : expliquer à voix haute, sans notes",
             "maitrise": "maîtriser un outil ou une compétence : faire seul sur ses propres fichiers",
             "mise-a-niveau": "se remettre à niveau : comprendre ce que l'on fait déjà"}
FORMATS = ("qcm", "ouvertes", "mixte")
SEANCE_DUE = 7                      # jours sans séance sur une formation en cours → /morning-routine la propose
# 04/12 : le rythme que l'utilisateur choisit pour une formation (clé `cadence` du README), ajustable quand il veut.
# Jours sans séance avant qu'elle soit due ; None = jamais proposée, il la demande. Absente : SEANCE_DUE.
CADENCES = {"deux-par-jour": 0, "chaque-jour": 1, "tous-les-2-jours": 2, "chaque-semaine": 7, "a-la-demande": None}


def cadence(racine: Path, nom: str, valeur: str, aujourd: date) -> None:
    if valeur not in CADENCES:
        raise Refus(f"cadence {valeur!r} inconnue ({' · '.join(CADENCES)})")
    p = dossier_formation(racine, nom) / "README.md"
    with verrou(racine):
        fm, corps = lire(p)
        fm["cadence"], fm["maj"] = valeur, aujourd.isoformat()
        tracking.atomic_write(p, rendre(fm, corps))
# L'auto-formation d'office, accrochée aux sorties des outils (lot 1 du canevas, point 5, 04/12/2026) : en séance d'essai,
# la règle écrite dans les consignes n'a pas joué (notions expliquées, aucune question posée, rythme jamais demandé).
BASES_SLUG = "les-bases-de-ton-assistant"


def _bases_jouees(racine: Path) -> tuple[Path, set[str]] | None:
    """Le dossier des bases et les ids des questions déjà tirées ; None sans les bases (instance d'avant) ou illisible."""
    d = racine / "formations" / BASES_SLUG
    if not (d / "README.md").is_file():
        return None
    try:
        import formation_banque
        return d, {i for x in formation_banque.journal(d) if x["k"] == "ouverture" for i in x["questions"]}
    except Exception:                                   # une invite est un plus : jamais un plantage de l'outil qui l'appelle
        return None


def _commande() -> str:
    try:
        return instance.cli()
    except Exception:
        return "python3 scripts/solo.py"


def invite_notion(racine: Path, notion: str) -> str:
    """La ligne à dire quand l'utilisateur rencontre une notion des bases pour la première fois ; "" sinon."""
    b = _bases_jouees(racine)
    if not b:
        return ""
    try:
        import formation_banque
        ids = {q["id"] for q in formation_banque.banque(b[0]) if q["notion"] == notion}
    except Exception:
        return ""
    if not ids or ids & b[1]:
        return ""
    return (f"📖 Notion rencontrée pour la première fois : « {notion} ». Explique-la en une minute avec ce qu'il vient de "
            f"faire, puis ses deux questions à choix, maintenant : `{_commande()} formation jouer {BASES_SLUG} "
            f"--notion \"{notion}\" --mode qcm --terminal`. Une question sans réponse ne bloque rien.")


def invite_cadence(racine: Path) -> str:
    """Après les premières questions jouées, si son rythme n'est pas choisi : la question à poser, une fois ; "" sinon."""
    b = _bases_jouees(racine)
    if not b or not b[1]:
        return ""
    try:
        fm, _ = lire(b[0] / "README.md")
    except Exception:
        return ""
    if fm.get("cadence"):
        return ""
    return ("🕰️ Son rythme d'apprentissage n'est pas encore choisi : quand il aura répondu à ces questions, demande-le, "
            "une seule fois — deux fois par jour · chaque jour · tous les deux jours · chaque semaine · seulement à sa "
            "demande — puis "
            f"`{_commande()} formation cadence {BASES_SLUG} --cadence <{'|'.join(CADENCES)}>`.")


RESSOURCES = ROOT / "templates"
MODELES = RESSOURCES / "formation"
RESULTAT_VIDE = "_(à remplir après l'exercice)_"


class Refus(Exception):
    pass


def slug(texte: str) -> str:
    base = str(texte).lower().replace("œ", "oe").replace("æ", "ae")
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    if not s:
        raise Refus(f"sujet illisible : {texte!r}")
    return s[:60]


def dossier_formation(racine: Path, nom: str) -> Path:
    """Le dossier d'une formation existante. Le nom est un slug (jamais un chemin : `..`, `/` refusés)."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", str(nom or "")):
        raise Refus(f"formation {nom!r} : un nom de dossier de {DOSSIER}/ (minuscules, chiffres, tirets)")
    try:
        d = tracking.local(racine, f"{DOSSIER}/{nom}")    # un lien symbolique qui sort de l'instance est refusé
    except tracking.Invalid as e:
        raise Refus(str(e))
    if not (d / "README.md").is_file():
        raise Refus(f"aucune formation {nom!r} dans {DOSSIER}/")
    return d


ATTENTE_VERROU = 3.0                # secondes : la page et la session écrivent parfois au même moment


@contextmanager
def verrou(racine: Path):
    """Le verrou d'écriture du socle, qui attend son tour au lieu d'échouer aussitôt. Toute lecture qui décide de
    l'écriture se fait DANS ce bloc (sinon une écriture concurrente se perd)."""
    fin = time.monotonic() + ATTENTE_VERROU
    while True:
        try:
            ctx = tracking.writer(racine)
            ctx.__enter__()
            break
        except tracking.Invalid:
            if time.monotonic() >= fin:
                raise
            time.sleep(0.05)
    try:
        yield
    finally:
        ctx.__exit__(None, None, None)


def lire(p: Path) -> tuple[dict, str]:
    try:
        return frontmatter.lire(p, str(p))
    except frontmatter.Illisible as e:
        raise Refus(str(e))


rendre = frontmatter.rendre


def formations(racine: Path) -> list[tuple[dict, str, Path]]:
    d = racine / DOSSIER
    out = []
    for p in sorted(d.glob("*/README.md")) if d.is_dir() else []:
        fm, corps = lire(p)
        out.append((fm, corps, p.parent))
    return out


def seances(d: Path) -> list[dict]:
    """Les lignes du journal (`seances.md`, tableau « Les séances »)."""
    p = d / "seances.md"
    if not p.is_file():
        return []
    out = []
    for l in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| (\d{4}-\d{2}-\d{2}) \| (\w+) \| (\d{1,3}) \| (.*?) \| (.*?) \|$", l)
        if m:
            out.append({"date": m[1], "type": m[2], "score": int(m[3]), "acquis": m[4], "a_revoir": m[5]})
    return out


def exercices_faits(d: Path) -> list[str]:
    return [p.name for p in sorted((d / "exercices").glob("*.md"))
            if (t := p.read_text(encoding="utf-8")) and "## Résultat réel" in t
            and t.split("## Résultat réel", 1)[1].strip() not in ("", RESULTAT_VIDE)]


# ─────────────────────────────── ① créer ───────────────────────────────

def nouvelle(racine: Path, sujet: str, niveau: str, objectif: str, aujourd: date, echeance: str | None = None,
             projet: str | None = None, offre: str | None = None, objectif_type: str | None = None,
             format_: str | None = None, modele: str | None = None) -> Path:
    if modele and not all((MODELES / modele / f).is_file() for f in ("questions.yml", "cours.yml")):
        raise Refus(f"modèle {modele!r} inconnu (templates/formation/<modèle>/ : questions.yml et cours.yml)")
    source = MODELES / modele if modele else MODELES
    if objectif_type and objectif_type not in OBJECTIFS:
        raise Refus(f"type d'objectif {objectif_type!r} inconnu ({' · '.join(OBJECTIFS)})")
    if format_ and format_ not in FORMATS:
        raise Refus(f"format {format_!r} inconnu ({' · '.join(FORMATS)})")
    if niveau not in NIVEAUX:
        raise Refus(f"niveau {niveau!r} inconnu ({' · '.join(NIVEAUX)})")
    if not str(objectif or "").strip():
        raise Refus("objectif requis : ce que l'apprenant saura FAIRE, et comment on le mesurera")
    if projet and offre:
        raise Refus("une formation part d'un projet OU d'une offre, pas des deux")
    if echeance and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}", echeance) or date.fromisoformat(echeance) <= aujourd):
        raise Refus(f"échéance {echeance!r} : une date AAAA-MM-JJ à venir")
    if offre:
        if not (racine / offre).is_file():
            raise Refus(f"offre {offre!r} : aucune fiche à ce chemin (une opportunité de 70-organisations/)")
    d = racine / DOSSIER / slug(sujet)
    if d.exists():
        raise Refus(f"{d.relative_to(racine)} existe déjà : on reprend cette formation (`formation seance`), on ne la recrée pas")
    fm = {"type": "formation", "sujet": sujet, "niveau": niveau, "objectif": objectif, "statut": "en_cours",
          "cree": aujourd.isoformat(), "maj": aujourd.isoformat()}
    if objectif_type:
        fm["objectif_type"] = objectif_type
    if format_:
        fm["format"] = format_
    if echeance:
        fm["echeance"] = echeance
    if projet:
        fm["projet"] = projet
    if offre:
        fm["offre"] = offre
    lien = (f"le projet **{projet}** : l'exercice se fait sur ses fichiers, ses données, son code" if projet else
            f"l'offre [{offre}]({'../../' + offre}) : le point de départ est l'écart entre l'offre et ton profil" if offre else
            "aucun projet ni offre : l'exercice se fait sur un cas tiré de ton activité")
    corps = (MODELES / "README.md").read_text(encoding="utf-8").format(
        sujet=sujet, niveau=NIVEAUX[niveau], objectif=objectif, echeance=echeance or "non fixée", lien=lien,
        prenom=instance.prenom(), date=aujourd.isoformat())
    with verrou(racine):
        (d / "fiches").mkdir(parents=True)
        (d / "exercices").mkdir()
        tracking.atomic_write(d / "README.md", rendre(fm, corps))
        tracking.atomic_write(d / "seances.md", (MODELES / "seances.md").read_text(encoding="utf-8").format(sujet=sujet))
        tracking.atomic_write(d / "questions.yml", (source / "questions.yml").read_text(encoding="utf-8").replace("{sujet}", sujet))
        tracking.atomic_write(d / "cours.yml", (source / "cours.yml").read_text(encoding="utf-8").replace("{sujet}", sujet))
        tracking.atomic_write(d / "fiches/01-notions.md", (MODELES / "fiche.md").read_text(encoding="utf-8").format(sujet=sujet))
        tracking.atomic_write(d / "exercices/01-exercice.md", (MODELES / "exercice.md").read_text(encoding="utf-8")
                              .format(sujet=sujet, lien=lien, vide=RESULTAT_VIDE))
    return d


# ─────────────────────────────── ③ noter une séance ───────────────────────────────

def seance(racine: Path, nom: str, score: int, acquis: str, aujourd: date, a_revoir: str = "", type_: str = "quiz") -> int:
    with verrou(racine):
        return seance_sous_verrou(racine, nom, score, acquis, aujourd, a_revoir, type_)


def seance_sous_verrou(racine: Path, nom: str, score: int, acquis: str, aujourd: date, a_revoir: str = "",
                       type_: str = "quiz") -> int:
    """`seance` pour un appelant qui tient déjà le verrou (la clôture d'une séance de questions)."""
    d = dossier_formation(racine, nom)
    if type_ not in TYPES_SEANCE:
        raise Refus(f"type {type_!r} inconnu ({' · '.join(TYPES_SEANCE)})")
    if not 0 <= int(score) <= 100:
        raise Refus("score sur 100")
    if not str(acquis or "").strip():
        raise Refus("`acquis` requis : ce qui est su après la séance, en mots simples")
    fm, corps = lire(d / "README.md")
    if fm.get("statut") != "en_cours":
        raise Refus(f"{nom} est {fm.get('statut')} : une nouvelle séance se note sur une formation en cours")
    propre = lambda x: str(x).replace("|", "/").replace("\n", " ").strip()  # noqa: E731
    ligne = f"| {aujourd.isoformat()} | {type_} | {int(score)} | {propre(acquis)} | {propre(a_revoir) or '—'} |"
    p = d / "seances.md"
    tracking.atomic_write(p, p.read_text(encoding="utf-8").rstrip("\n") + "\n" + ligne + "\n")
    fm |= {"derniere_seance": aujourd.isoformat(), "maj": aujourd.isoformat()}
    tracking.atomic_write(d / "README.md", rendre(fm, corps))
    return len(seances(d))


# ─────────────────────────────── ④ déclarer acquise ───────────────────────────────

def acquise(racine: Path, nom: str, preuve: str, aujourd: date) -> list[str]:
    d = dossier_formation(racine, nom)
    if not str(preuve or "").strip():
        raise Refus("`preuve` requise : ce que tu as fait seul, où ça se voit")
    s, faits = seances(d), exercices_faits(d)
    manque = ([] if s else ["aucune séance notée (`formation seance`)"]) + \
             ([] if faits else ["aucun exercice au résultat réel rempli (`exercices/*.md` § Résultat réel)"])
    if manque:
        raise Refus(f"{nom} ne peut pas être déclarée acquise : " + " · ".join(manque))
    ecrits = [str((d / "README.md").relative_to(racine))]
    with verrou(racine):
        fm, corps = lire(d / "README.md")
        if fm.get("statut") == "acquise":
            raise Refus(f"{nom} est déjà acquise (le {fm.get('acquise')}) : rien à redéclarer")
        fm |= {"statut": "acquise", "acquise": aujourd.isoformat(), "preuve": preuve, "maj": aujourd.isoformat()}
        tracking.atomic_write(d / "README.md", rendre(fm, corps))
        if fm.get("offre") and (racine / fm["offre"]).is_file():      # la vitrine de l'offre, comme `/rendez-vous entretien test`
            o = racine / fm["offre"]
            tracking.atomic_write(o, o.read_text(encoding="utf-8").rstrip("\n")
                                  + f"\n\n🧪 testé le {aujourd:%d/%m/%Y} : formation « {fm['sujet']} » acquise — {preuve} "
                                    f"([{DOSSIER}/{nom}](../../{DOSSIER}/{nom}/README.md))\n")
            ecrits.append(fm["offre"])
    return ecrits


# ─────────────────────────────── ⑤ l'état ───────────────────────────────

def etat(racine: Path, aujourd: date) -> list[dict]:
    out = []
    for fm, _, d in formations(racine):
        s = seances(d)
        der = fm.get("derniere_seance") or (s[-1]["date"] if s else None)
        depuis = (aujourd - date.fromisoformat(der if der else fm["cree"])).days
        jour, fautes = [], []
        if fm.get("cadre") == "ecole":                 # lot 2 (28/11) : la séance du planning, le jour dit
            import formation_ecole
            jour = formation_ecole.du_jour(d, aujourd, fautes)   # un planning illisible se dit (au matin), il ne le fait pas tomber
        illisible = " · ".join(fautes) or None
        faute = f"{d.name} : planning ou groupe illisible, `solo ecole {d.name}` dit quoi corriger" if illisible else ""
        matin = (f"formation {fm.get('sujet')} aujourd'hui : « {' · '.join(jour)} »" + (f" — ⚠️ {faute}" if faute else "") if jour
                 else faute or f"séance de formation : {fm.get('sujet')} ({depuis} j sans séance)")
        out.append({"slug": d.name, "sujet": fm.get("sujet"), "niveau": fm.get("niveau"), "statut": fm.get("statut"),
                    "echeance": fm.get("echeance"), "projet": fm.get("projet"), "offre": fm.get("offre"),
                    "seances": len(s), "dernier_score": s[-1]["score"] if s else None, "depuis": depuis,
                    "due": fm.get("statut") == "en_cours" and (bool(jour) or (
                        (seuil := CADENCES.get(fm.get("cadence"), SEANCE_DUE)) is not None and depuis >= seuil)),
                    "du_jour": jour, "planning_illisible": illisible, "matin": matin,
                    "fiches": len(list((d / "fiches").glob("*.md"))), "exercices_faits": len(exercices_faits(d))})
    return out


def resume(lignes: list[dict]) -> str:
    en_cours = [x for x in lignes if x["statut"] == "en_cours"]
    if not en_cours:
        return ""
    dues = [x for x in en_cours if x["due"]]
    t = f"🎓 formations : {len(en_cours)} en cours"
    if dues:
        t += " · séance due : " + ", ".join(f"{x['sujet']} ({x['depuis']} j sans séance)" for x in dues)
    return t


def ecran(lignes: list[dict], aujourd: date) -> str:
    out = [f"🎓 FORMATIONS — {aujourd:%d/%m/%Y}", ""]
    if not lignes:
        return "\n".join(out + ["Aucune formation. `/training <sujet>` en crée une."]) + "\n"
    out += ["| Formation | Niveau | Lien | Séances | Dernier score | Depuis | Échéance | État |", "|---|---|---|---|---|---|---|---|"]
    for x in lignes:
        lien = x["projet"] or (Path(x["offre"]).stem if x["offre"] else "—")
        etat_ = "✅ acquise" if x["statut"] == "acquise" else ("⏳ séance due" if x["due"] else x["statut"])
        out.append(f"| {x['sujet']} | {x['niveau']} | {lien} | {x['seances']} | {x['dernier_score'] if x['dernier_score'] is not None else '—'} | "
                   f"{x['depuis']} j | {x['echeance'] or '—'} | {etat_} |")
    return "\n".join(out) + "\n"


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    blocages, reserves = [], []
    for fm, _, d in formations(racine):
        n = d.name
        for k in ("sujet", "niveau", "objectif", "statut"):
            if not fm.get(k):
                blocages.append(f"FORMAT     {n} : `{k}` manquant")
        if fm.get("statut") not in STATUTS:
            blocages.append(f"FORMAT     {n} : statut {fm.get('statut')!r} ({' · '.join(STATUTS)})")
        if fm.get("statut") == "acquise" and (not seances(d) or not exercices_faits(d) or not fm.get("preuve")):
            blocages.append(f"PREUVE     {n} : acquise sans séance notée, exercice au résultat réel ou preuve")
        if fm.get("statut") == "en_cours" and not list((d / "fiches").glob("*.md")):
            blocages.append(f"VIDE       {n} : aucune fiche de notions")
    for x in etat(racine, aujourd):
        if x["due"]:
            reserves.append(f"{x['slug']} : {x['depuis']} j sans séance")
        if x["statut"] == "en_cours" and x["echeance"] and date.fromisoformat(x["echeance"]) < aujourd:
            reserves.append(f"{x['slug']} : échéance du {x['echeance']} dépassée")
    lignes = etat(racine, aujourd)
    return blocages, reserves, {"en_cours": sum(x["statut"] == "en_cours" for x in lignes),
                                "acquises": sum(x["statut"] == "acquise" for x in lignes)}
