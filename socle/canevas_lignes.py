"""Les lignes d'un canevas : identifiant, ressource citée, segment, partenaire typé — et la couche privée (lot C du plan
v2, 16/12/2026 — C-052 R4 à R7, C-050, C-060 § 5.2), à côté de `canevas.py`.

- **Une ligne a un `id`** (unique dans son canevas) : on la cite par lui, jamais par son texte.
- **Un canevas cite, il ne recopie pas** (R5) : `ressource: <chemin dans l'instance>#<ancre>` se déplie sur la page ;
  une adresse hors de l'instance (https, chemin absolu) est permise et dite « hors de portée, non vérifiée » ; une
  ressource d'un dossier privé (famille, compta, experts) ne se déplie jamais.
- **Un segment est défini une fois** (R6), dans `canevas/_segments.yml` (`canevas segment --dit`), avec `prive: oui|non` ;
  une ligne le cite par `segment: <id>`, jamais un segment inconnu.
- **Privé et versionné sont séparés** (R7) : le nom réel d'un segment privé vit dans `canevas/_prive.yml`, hors de git
  (`canevas prive --dit`, la ligne de `.gitignore` posée d'abord) ; la page de l'utilisateur le joint, la page à
  partager (`canevas page --partage`) le laisse de côté.
- **Deux sortes de partenaires** (C-060 § 5.2, repris de l'application NeoClast) : une ligne de « Avec qui » porte
  `type: capacite` (il te permet de produire ; ses coûts lui sont rattachés par `partenaire: <id>` dans « Ce que ça me
  coûte ») ou `type: acces` (il t'amène ceux qui paient ; `proposition:` dit ce qu'il y gagne). Celui qui paie est un
  client (« Pour qui »), jamais un partenaire. Une façon de ranger, pas une invention : prescripteur et partenaire de
  distribution existent ailleurs ; la méthode les sépare dans la même case, côté coûts et côté acquisition.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ID = re.compile(r"[a-z0-9][a-z0-9-]*")
TYPES = {"capacite": "capacité", "acces": "accès"}
CHAMPS = {"texte", "detail", "origine", "id", "ressource", "segment", "type", "proposition", "partenaire", "execute", "hybride"}
# Qui exécute une ligne (lot H, 17/12/2026 — C-062, C-064, C-065 : le modèle du fondateur, tranché le 16/12) : un skill
# greffé, une routine (un rythme nommé), un OKR, ou l'utilisateur lui-même ; `hybride: oui` quand le dernier geste est
# à lui (tout ce qui sort : envoi, publication, paiement — jamais promis automatique).
EXECUTE = re.compile(r"(skill|okr):([a-z0-9][a-z0-9-]*)|routine|manuel")
EXECUTANTS = {"skill": "🧩 skill", "okr": "🎯 OKR", "routine": "🔁 routine", "manuel": "✋ manuel"}
SEGMENTS, PRIVE = Path("canevas/_segments.yml"), Path("canevas/_prive.yml")
# Les noms réels restent hors de git, et les pages qui les joignent aussi (seule la page à partager peut se versionner).
HORS_GIT = ("# lot C (16/12/2026) : les noms réels des segments privés restent hors de git, avec les pages qui les montrent\n"
            "canevas/_prive.yml\n_vues/canevas.html\n_vues/canevas-lien.html\n")
PRIVES = ("famille", "compta", "experts")                 # comme PRIVES du verrou (scripts/hooks/contrat_solo.py)
DEPLIE_MAX = 1500


def _yaml(p: Path) -> dict:
    try:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except (OSError, yaml.YAMLError):
        return {}
    return d if isinstance(d, dict) else {}


def segments(racine: Path) -> dict[str, dict]:
    return {str(k): v for k, v in (_yaml(racine / SEGMENTS).get("segments") or {}).items() if isinstance(v, dict)}


def noms_prives(racine: Path) -> dict[str, str]:
    return {str(k): str(v) for k, v in (_yaml(racine / PRIVE).get("segments") or {}).items()}


def exports_prives(racine: Path) -> dict[str, str]:
    """C-080 B : le texte qu'un skill de l'utilisateur a exporté d'un dossier privé, sur son oui (`canevas prive --dit
    {ressources: {famille/x.md: texte}}`), hors de git avec les noms réels. Le moteur ne lit jamais le dossier privé."""
    return {str(k): str(v) for k, v in (_yaml(racine / PRIVE).get("ressources") or {}).items()}


def ids_segment(x: dict) -> list[str]:
    """Les segments d'une ligne : un seul (`segment: aine`) ou plusieurs (`segment: [aine, cadet]`, C-080 B)."""
    s = x.get("segment")
    return [str(v) for v in s] if isinstance(s, list) else ([str(s)] if s else [])


def valider_ligne(cle: str, x: dict, refus: type[Exception], connus: dict | None) -> dict:
    """Les champs du lot C d'une ligne, contrôlés (le texte, le détail et l'origine restent à `canevas.valider`)."""
    out = {}
    if x.get("id") is not None:
        if not ID.fullmatch(str(x["id"])):
            raise refus(f"case `{cle}` : `id` d'une ligne en minuscules, chiffres, tirets")
        out["id"] = str(x["id"])
    if x.get("ressource") is not None:
        r = str(x["ressource"]).strip()
        if not r or len(r) > 300 or "\n" in r or (not r.startswith(("https://", "/", "~")) and ".." in Path(r.split("#")[0]).parts):
            raise refus(f"case `{cle}` : `ressource` : un chemin de l'instance (#ancre facultative) ou une adresse https")
        out["ressource"] = r
    if x.get("segment") is not None:
        ids = ids_segment(x)
        if not ids or not all(ID.fullmatch(s) for s in ids):
            raise refus(f"case `{cle}` : `segment` : un id de segment, ou une liste d'ids")
        for s in ids:
            if connus is not None and s not in connus:
                raise refus(f"case `{cle}` : segment « {s} » inconnu — un segment se définit une fois (`canevas segment --dit`), "
                            "puis se cite")
        out["segment"] = ids[0] if len(ids) == 1 else ids
    if x.get("type") is not None:
        if cle != "avec_qui" or x["type"] not in TYPES:
            raise refus("`type` : seulement dans « Avec qui » — capacite (il te permet de produire) · acces (il t'amène "
                        "ceux qui paient) ; celui qui paie est un client, dans « Pour qui »")
        out["type"] = x["type"]
    if x.get("proposition") is not None:
        if x.get("type") != "acces" or not str(x["proposition"]).strip():
            raise refus("`proposition` : ce qu'un partenaire d'accès y gagne, sur une ligne `type: acces`")
        out["proposition"] = str(x["proposition"]).strip()
    if x.get("execute") is not None:
        if not EXECUTE.fullmatch(str(x["execute"])):
            raise refus(f"case `{cle}` : `execute` : skill:<nom> · okr:<slug> · routine · manuel (qui exécute la ligne)")
        out["execute"] = str(x["execute"])
    if x.get("hybride") is not None:                     # C-078 D : seul, il vaut `execute: manuel` (le geste est à toi)
        if x["hybride"] not in (True, "oui"):
            raise refus(f"case `{cle}` : `hybride: oui` (le dernier geste est à toi), ou rien")
        out.setdefault("execute", "manuel")
        out["hybride"] = True
    if x.get("partenaire") is not None:
        if cle != "coute":
            raise refus("`partenaire` : seulement dans « Ce que ça me coûte » (le coût rattaché à un partenaire de capacité)")
        out["partenaire"] = str(x["partenaire"])
    return out


def valider_canevas(cases: dict, refus: type[Exception]) -> None:
    """Ce qui se contrôle sur le canevas entier : des `id` uniques, un `partenaire` qui nomme une ligne de capacité."""
    ids = [x["id"] for lignes in cases.values() for x in lignes if x.get("id")]
    if len(ids) != len(set(ids)):
        raise refus(f"`id` de ligne en double : {sorted({i for i in ids if ids.count(i) > 1})}")
    capacites = {x["id"] for x in cases.get("avec_qui") or [] if x.get("id") and x.get("type") == "capacite"}
    for x in cases.get("coute") or []:
        if x.get("partenaire") and x["partenaire"] not in capacites:
            raise refus(f"`partenaire: {x['partenaire']}` : l'`id` d'une ligne de « Avec qui » de type capacite")


def executant(x: dict) -> str | None:
    """Le libellé de qui exécute une ligne : « 🧩 skill compta · hybride »."""
    e = x.get("execute")
    if not e:
        return None
    if e == "skill:a-creer":
        return "🌱 premier skill · en attente, à créer ensemble"
    sorte, _, nom = e.partition(":")
    return f"{EXECUTANTS[sorte]}{' ' + nom if nom else ''}{' · hybride' if x.get('hybride') else ''}"


def introuvables(racine: Path, moteur: Path, c: dict, okrs: list[str]) -> list[str]:
    """Les exécutants nommés qui n'existent pas (un skill non installé, un OKR inconnu) : signalés, jamais bloquants."""
    o = []
    for x in (x for v in c["cases"].values() for x in v if x.get("execute", "").count(":")):
        sorte, nom = x["execute"].split(":")
        if x["execute"] == "skill:a-creer":                  # 23/12 : le premier skill, en attente d'être créé ensemble
            continue
        if sorte == "skill" and not any((b / ".claude/skills" / nom / "SKILL.md").is_file()      # une commande exécute
                                        or (b / ".claude/commands" / f"{nom}.md").is_file() for b in (racine, moteur)):   # aussi (C-070 B)
            o.append(f"🧩 « {x['texte']} » : le skill « {nom} » n'est pas installé")
        if sorte == "okr" and nom not in okrs:
            o.append(f"🎯 « {x['texte']} » : l'OKR « {nom} » n'existe pas (objectifs/)")
    return o


def est_reference(c: dict) -> bool:
    """📌 la référence de son projet : `dimension: reference`, ou `reference: oui` qui garde sa dimension (C-080 A)."""
    return c.get("dimension") == "reference" or c.get("reference") is True


def signaux(c: dict) -> list[str]:
    """Ce que la page attend encore des partenaires (C-060 § 5.2) et des exécutants (lot H) : rien n'est bloquant."""
    o, avec = [], c["cases"].get("avec_qui") or []
    toutes = [x for v in c["cases"].values() for x in v]
    if est_reference(c) and (n := sum(1 for x in toutes if x.get("origine") == "proposition" and x.get("execute") != "skill:a-creer")):
        o.append(f"📌 {n} proposition(s) en attente sur une référence : chacune se tranche (oui ou non) avant qu'elle fasse foi")
    if est_reference(c) or any(x.get("execute") for x in toutes):     # le modèle s'applique ici
        if (n := sum(1 for x in c["cases"].get("fais") or [] if not x.get("execute"))):
            o.append(f"❔ {n} activité(s) sans exécutant dit : un skill, une routine, un OKR, ou toi (`execute:`)")
        if (n := sum(1 for x in c["cases"].get("lien") or [] if not str(x.get("execute", "")).startswith(("routine", "okr:")))):
            o.append(f"❔ {n} ligne(s) du lien sans routine ni OKR : un OKR finit, une relation dure — les deux se nomment")
    if (n := sum(1 for x in avec if not x.get("type"))):
        o.append(f"🤝 {n} partenaire(s) sans type : te permet-il de produire (capacite) ou t'amène-t-il ceux qui paient (acces) ?")
    if (n := sum(1 for x in avec if x.get("type") == "acces" and not x.get("proposition"))):
        o.append(f"🤝 {n} partenaire(s) d'accès sans ce qu'il y gagne (`proposition:`) : la ligne reste un vœu")
    payeurs = {s for x in c["cases"].get("pour_qui") or [] for s in ids_segment(x)}
    if any(set(ids_segment(x)) & payeurs for x in avec):
        o.append("🤝 un segment de « Pour qui » est aussi rangé en partenaire : celui qui paie est un client")
    return o


def _section(texte: str, ancre: str) -> str | None:
    lignes, debut, niveau = texte.splitlines(), None, 0
    for i, l in enumerate(lignes):
        m = re.match(r"(#+)\s+(.*)", l)
        if not m:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", m[2].lower()).strip("-")
        if debut is None and (slug == ancre or m[2].strip() == ancre):
            debut, niveau = i, len(m[1])
        elif debut is not None and len(m[1]) <= niveau:
            return "\n".join(lignes[debut:i]).strip()
    return "\n".join(lignes[debut:]).strip() if debut is not None else None


def deplier(racine: Path, ressource: str) -> dict:
    """{etat, texte} d'une ressource citée : ici (dépliée) · hors (hors de portée) · prive · introuvable."""
    if ressource.startswith(("https://", "/", "~")):
        return {"etat": "hors"}
    chemin, _, ancre = ressource.partition("#")
    if Path(chemin).parts[:1] and Path(chemin).parts[0] in PRIVES:
        return {"etat": "prive"}
    p = (racine / chemin).resolve()
    try:
        p.relative_to(racine.resolve())
    except ValueError:
        return {"etat": "hors"}
    if not p.is_file() or p.stat().st_size > 262144:
        return {"etat": "introuvable"}
    try:
        texte = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {"etat": "introuvable"}
    if ancre:
        texte = _section(texte, ancre)
        if texte is None:
            return {"etat": "introuvable"}
    return {"etat": "ici", "texte": texte[:DEPLIE_MAX] + ("…" if len(texte) > DEPLIE_MAX else "")}


def pour_la_page(racine: Path, c: dict, partage: bool, skills: dict | None = None) -> None:
    """Ajoute à chaque ligne ce que la page montre : la ressource dépliée, le nom du segment (le nom réel seulement hors
    partage), le libellé du type et le partenaire d'un coût."""
    segs, prives = segments(racine), ({} if partage else noms_prives(racine))
    exports = {} if partage else exports_prives(racine)       # C-080 B : jamais sur la page à partager
    par_id = {x["id"]: x for lignes in c["cases"].values() for x in lignes if x.get("id")}
    for lignes in c["cases"].values():
        for x in lignes:
            if x.get("ressource"):
                x["deplie"] = deplier(racine, x["ressource"])
                ex = exports.get(x["ressource"], exports.get(x["ressource"].partition("#")[0]))
                if x["deplie"]["etat"] == "prive" and ex is not None:
                    x["deplie"] = {"etat": "ici", "prive": True, "texte": ex[:DEPLIE_MAX] + ("…" if len(ex) > DEPLIE_MAX else "")}
            noms = []
            for sid in ids_segment(x):
                s = segs.get(sid) or {}
                vrai = prives.get(sid) if s.get("prive") == "oui" else None
                noms.append(f"{vrai} ({s.get('nom') or sid})" if vrai else str(s.get("nom") or sid))
            if noms:
                x["segment_nom"] = " · ".join(noms)
            if x.get("type"):
                x["type_nom"] = TYPES[x["type"]]
            if x.get("partenaire") in par_id:
                x["partenaire_nom"] = par_id[x["partenaire"]]["texte"]
            if x.get("execute"):                            # lot H : la pastille, et le canevas du skill s'il en a un
                x["execute_nom"] = executant(x)
                nom = x["execute"].partition("skill:")[2]
                if nom and (skills or {}).get(nom):
                    x["execute_vers"] = skills[nom]


def hors_git(racine: Path, refus: type[Exception]) -> None:
    """Pose les lignes manquantes de `.gitignore` ; refuse si git suit déjà l'un de ces fichiers (ignorer ne le retire
    pas : `git rm --cached` est le geste de l'utilisateur, dit en clair)."""
    import subprocess
    chemins = [l for l in HORS_GIT.splitlines() if not l.startswith("#")]
    try:
        suivis = subprocess.run(["git", "-C", str(racine), "ls-files", "--", *chemins], capture_output=True, text=True).stdout.split()
    except OSError:
        suivis = []
    if suivis:
        raise refus(f"git suit déjà {', '.join(suivis)} : un nom privé y entrerait. D'abord `git rm --cached {' '.join(suivis)}` "
                    "(le fichier reste sur ton ordinateur), puis recommence")
    p = racine / ".gitignore"
    avant = p.read_text(encoding="utf-8") if p.is_file() else ""
    manque = [l for l in chemins if l not in avant.splitlines()]
    if manque:
        p.write_text(avant + ("\n" if avant and not avant.endswith("\n") else "") + HORS_GIT.splitlines()[0] + "\n"
                     + "".join(l + "\n" for l in manque), encoding="utf-8")


def garder_hors_git(racine: Path) -> str:
    """À chaque page fabriquée (retour d'une instance, C-069 C, 17/12) : les lignes manquantes de `.gitignore` posées
    sans refus ; un fichier que git suit encore est dit, avec le geste exact. « » quand tout est en place."""
    import subprocess
    if not (racine / ".git").exists():
        return ""
    chemins = [l for l in HORS_GIT.splitlines() if not l.startswith("#")]
    p = racine / ".gitignore"
    avant = p.read_text(encoding="utf-8") if p.is_file() else ""
    if (manque := [l for l in chemins if l not in avant.splitlines()]):
        p.write_text(avant + ("\n" if avant and not avant.endswith("\n") else "") + HORS_GIT.splitlines()[0] + "\n"
                     + "".join(l + "\n" for l in manque), encoding="utf-8")
    try:
        suivis = subprocess.run(["git", "-C", str(racine), "ls-files", "--", *chemins], capture_output=True, text=True).stdout.split()
    except OSError:
        return ""
    return (f"🧹 git suit encore {', '.join(suivis)} (une page qui peut montrer des noms privés) : `git rm --cached "
            f"{' '.join(suivis)}`, puis `git commit -m \"pages hors de git\"` SANS chemin nommé — un commit sur le chemin "
            "relirait le fichier resté sur le disque. Le fichier reste sur ton ordinateur.") if suivis else ""


def poser_segments(racine: Path, brut: dict, refus: type[Exception]) -> list[str]:
    neufs = (brut or {}).get("segments")
    if not isinstance(neufs, dict) or not neufs:
        raise refus("--dit : {segments: {<id>: {nom, prive: oui|non}}}")
    tous = segments(racine)
    for k, v in neufs.items():
        if not ID.fullmatch(str(k)) or not isinstance(v, dict) or not str(v.get("nom") or "").strip() \
                or v.get("prive", "non") not in ("oui", "non") or set(v) - {"nom", "prive", "fiche"}:
            raise refus(f"segment « {k} » : {{nom, prive: oui|non, fiche}} — le nom dit un rôle, jamais un nom privé")
        tous[str(k)] = {"nom": str(v["nom"]).strip(), "prive": v.get("prive", "non"), **({"fiche": v["fiche"]} if v.get("fiche") else {})}
    (racine / SEGMENTS).parent.mkdir(parents=True, exist_ok=True)
    (racine / SEGMENTS).write_text(yaml.safe_dump({"segments": tous}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return sorted(str(k) for k in neufs)


def poser_prive(racine: Path, brut: dict, refus: type[Exception]) -> list[str]:
    neufs, segs, res = (brut or {}).get("segments") or {}, segments(racine), (brut or {}).get("ressources") or {}
    if not isinstance(neufs, dict) or not isinstance(res, dict) or not (neufs or res):
        raise refus("--dit : {segments: {<id d'un segment privé>: <son nom réel>}, ressources: {<famille/…>: <texte exporté>}}")
    for k, v in res.items():                                # C-080 B : seulement ce qu'un dossier privé tait
        if not (Path(str(k).partition("#")[0]).parts[:1] and Path(str(k)).parts[0] in PRIVES) or not isinstance(v, str):
            raise refus(f"ressource « {k} » : un chemin de {', '.join(p + '/' for p in PRIVES)} et son texte exporté "
                        "(une ressource hors d'un dossier privé se déplie déjà seule)")
    for k in neufs:
        if (segs.get(str(k)) or {}).get("prive") != "oui":
            raise refus(f"« {k} » n'est pas un segment privé (`canevas segment`, `prive: oui`) : son nom réel n'a rien à faire ici")
    hors_git(racine, refus)                                 # les lignes de .gitignore d'abord, puis le fichier
    tous = noms_prives(racine) | {str(k): str(v) for k, v in neufs.items()}
    ex = exports_prives(racine) | {str(k): v for k, v in res.items()}
    (racine / PRIVE).parent.mkdir(parents=True, exist_ok=True)
    (racine / PRIVE).write_text(yaml.safe_dump({"segments": tous} | ({"ressources": ex} if ex else {}), allow_unicode=True,
                                               sort_keys=False), encoding="utf-8")
    return sorted(str(k) for k in [*neufs, *res])
