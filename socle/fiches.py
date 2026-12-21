#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Fiches à frontmatter : créer, modifier, montrer, contrôler, et générer `_vues/` (migration Phase 3, cadrage A).

Une écriture de fiche passe par ici, jamais par un fichier tapé à la main : le schéma (`schema/` du moteur,
remplacé fichier par fichier par celui de l'instance) est appliqué à chaque écriture.

- `new <type> champ=valeur …`  crée la fiche au chemin du schéma ; refuse un champ inconnu, un champ requis absent,
                               une valeur hors vocabulaire, un fichier existant. `cree` et `maj` = aujourd'hui.
                               `--corps FICHIER` : le corps est ce fichier à l'octet (texte exact d'un échange).
- `set <chemin> champ=valeur …` modifie des champs connus, pose `maj` ; refuse toute écriture qui **ajoute** une erreur
                               (une fiche migrée imparfaite reste modifiable, jamais dégradée). `--ajout FICHIER` ajoute
                               ce texte à la fin du corps (jamais de réécriture ; refusé sur un échange envoyé).
                               `--corps FICHIER` remplace le corps d'un échange **brouillon** seulement (texte
                               retouché par l'utilisateur avant l'envoi) ; refusé ailleurs.
- `show <chemin>`              frontmatter et erreurs de la fiche.
- `check`                      toutes les fiches (code 1 s'il y a des erreurs) ; `--max` lignes par constat.
- `index`                      régénère `_vues/` : candidatures, relances-du-jour, leads-chauds, missions, ventures,
                               contacts (`en-attente.md` et `liaisons.md` restent à `tracking render`).

Le statut d'une opportunité se calcule depuis `etape` (jamais saisi). Une valeur `champ=valeur` est lue en YAML
(`null`, `[a, b]`) ; une date reste une chaîne `AAAA-MM-JJ`.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import tempfile
import unicodedata
from datetime import date
from pathlib import Path

import yaml

import echange_recu
import frontmatter
import instance

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_MOTEUR = ROOT / "schema"                  # les schémas du moteur, sans nom de personne
SCHEMA_INSTANCE = (Path("migration/schema"), Path("schema"))   # un fichier de l'instance prime (schema/ en dernier)
DOSSIERS = ("20-ventures", "30-implications", "40-catalogue", "50-cibles", "60-strategie", "70-organisations",
            "80-personnes", "90-veille", "demandes")
TERMINAL = {"terminee", "abandonnee", "traite", "classe_sans_suite", "levee"}   # = socle/tracking.py
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_HEURE = re.compile(r"^\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?$")
LIEN = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
ENTETE = f"> **VUE GÉNÉRÉE, ne pas éditer.** Source : les fiches. Outil : `{instance.cli()} index`.\n"


class Refus(ValueError):
    pass


# ─────────────────────────────── schéma et fichiers ───────────────────────────────

def fichiers_schema(root: Path) -> dict[str, Path]:
    """Nom de fichier → chemin : ceux du moteur, remplacés un à un par ceux de l'instance."""
    trouves = {p.name: p for p in sorted(SCHEMA_MOTEUR.glob("*.yml"))}
    for rel in SCHEMA_INSTANCE:
        d = root / rel
        if d.resolve() != SCHEMA_MOTEUR.resolve():
            trouves |= {p.name: p for p in sorted(d.glob("*.yml"))}
    return trouves


def _fusion(moteur: dict, inst: dict) -> dict:
    """La surcharge se fait PAR CHAMP (C-034, 10/12/2026 : l'instance gardait une copie entière des schémas, figée à sa
    migration ; aucun changement du moteur ne l'atteignait sans geste à la main). Une clé du type, ou un champ, que
    l'instance porte remplace celui du moteur ; le reste vient du moteur ; `champ: null` le retire. Une copie entière
    reste valable : elle remplace chaque champ qu'elle nomme, et reçoit les champs neufs du moteur."""
    out = moteur | {k: v for k, v in inst.items() if k != "champs"}
    if "champs" in moteur or "champs" in inst:
        champs = dict(moteur.get("champs") or {}) | dict(inst.get("champs") or {})
        for spec in (inst.get("champs") or {}).values():   # un champ renommé par l'instance remplace celui du moteur
            if isinstance(spec, dict) and spec.get("alias"):  # (09/12 au soir : il revenait en double, son requis criait)
                champs.pop(spec["alias"], None)
        out["champs"] = {k: v for k, v in champs.items() if v is not None}
    return out


def ecarts(root: Path) -> list[dict]:
    """Chaque schéma de l'instance, réduit à ce qu'il change au moteur (retour du 09/12 au soir : l'allègement avait
    demandé un script maison). `reduit` None = identique au moteur ; `propre` = un type que le moteur n'a pas."""
    out = []
    for rel in SCHEMA_INSTANCE:
        d = root / rel
        if not d.is_dir() or d.resolve() == SCHEMA_MOTEUR.resolve():
            continue
        for f in sorted(d.glob("*.yml")):
            inst = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            m = SCHEMA_MOTEUR / f.name
            if not m.is_file():
                out.append({"fichier": str(f.relative_to(root)), "propre": True, "reduit": inst})
                continue
            mot = yaml.safe_load(m.read_text(encoding="utf-8")) or {}
            reduit = {k: v for k, v in inst.items() if k != "champs" and mot.get(k) != v}
            ch = {k: v for k, v in (inst.get("champs") or {}).items() if (mot.get("champs") or {}).get(k) != v}
            if ch:
                reduit["champs"] = ch
            if _fusion(mot, reduit) != _fusion(mot, inst):         # jamais : la preuve avant toute écriture
                raise Refus(f"{f.name} : la version allégée ne redonne pas le même schéma — rien n'est écrit")
            out.append({"fichier": str(f.relative_to(root)), "propre": False, "reduit": reduit or None,
                        "garde": sorted([*(k for k in reduit if k != "champs"), *(f"champs.{k}" for k in ch)])})
    return out


def alleger(root: Path, ecrire: bool) -> list[str]:
    """Le plan (et, avec `ecrire`, l'écriture) : un schéma identique au moteur part, les autres ne gardent que leurs
    écarts. Les commentaires du fichier ne sont pas gardés (l'historique de l'instance les garde)."""
    lignes = []
    for e in ecarts(root):
        f = root / e["fichier"]
        if e["propre"]:
            lignes.append(f"= {e['fichier']} : un type propre à l'instance, gardé tel quel")
        elif e["reduit"] is None:
            lignes.append(f"− {e['fichier']} : identique au moteur, retiré")
            if ecrire:
                f.unlink()
        else:
            lignes.append(f"~ {e['fichier']} : garde {', '.join(e['garde'])}")
            if ecrire:
                f.write_text("# Surcharge de l'instance : seulement ses écarts au moteur, champ par champ "
                             f"(`{instance.cli()} fiche schema --alleger`).\n" + yaml.safe_dump(e["reduit"], allow_unicode=True,
                             sort_keys=False, width=120, default_flow_style=None), encoding="utf-8")
    return lignes


def charger_schema(root: Path) -> tuple[dict, dict[str, dict]]:
    fichiers = fichiers_schema(root)

    def charge(nom: str, p: Path) -> dict:
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        m = SCHEMA_MOTEUR / nom
        return _fusion(yaml.safe_load(m.read_text(encoding="utf-8")) or {}, d) if m.is_file() and p.resolve() != m.resolve() else d

    socle = charge("_socle.yml", fichiers.pop("_socle.yml"))
    types = {}
    for nom, p in sorted(fichiers.items()):
        t = charge(nom, p)
        types[t["type"]] = t
    champ_type = (socle.get("champs") or {}).get("type")
    if isinstance(champ_type, dict):                 # un type ajouté par l'instance (son schema/<type>.yml) est connu
        champ_type["valeurs"] = sorted(set(champ_type.get("valeurs") or []) | set(types))   # sans remplacer _socle.yml
    return socle, types


def _texte(v):
    return v.isoformat() if isinstance(v, date) else v


def lire(chemin: Path) -> tuple[dict, str]:
    try:
        return frontmatter.lire(chemin, str(chemin))
    except frontmatter.Illisible as e:
        raise Refus(str(e))


def valeur_yaml(v) -> str:
    """Même forme que migration/scripts/migrate.py : une ligne par champ, listes en ligne."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, list):
        return "[" + ", ".join(valeur_yaml(x) for x in v) + "]"
    s = str(v).replace("\n", " ").strip()
    if s == "" or any(c in s for c in ':#[]{}"\'|>&*!%@`') or s.lower() in {"null", "true", "false", "yes", "no"}:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def ecrire(chemin: Path, fm: dict, corps: str) -> None:
    texte = "---\n" + "".join(f"{k}: {valeur_yaml(v)}\n" for k, v in fm.items()) + "---\n" + corps
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".fiche-", dir=chemin.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texte)
        os.replace(tmp, chemin)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# Un texte comparé à une règle (garde de /pitch, sécurisation du lot 2, 29/11/2026) : accents composés (NFC, le
# macOS copie souvent en NFD), apostrophes rares ramenées à « ' », caractères invisibles retirés.
_NORME = {0x2BC: "'", 0x2032: "'", 0x60: "'", 0xFF07: "'", 0x200B: None, 0x200C: None, 0x200D: None, 0x2060: None, 0xFEFF: None}


def pour_garde(texte: str) -> str:
    return unicodedata.normalize("NFC", str(texte)).translate(_NORME)


def slugify(texte: str) -> str:
    """Une seule règle d'ancre dans le socle : celle de `frontmatter.ancre` (sécurisation du fonds, 30/11, L7)."""
    return frontmatter.ancre(texte)


# ─────────────────────────────── validation ───────────────────────────────

def _condition(expr: str, fm: dict, t: dict) -> bool:
    """`si ouverte` · `si actif` · `si email` · `si canal email_*` · `si X in [a, b]` · `si A et B` · `si X != v` ·
    `si sans X` (X absent)."""
    expr = expr.strip()
    if not expr.startswith("si "):
        raise Refus(f"condition de schéma non comprise : {expr!r}")
    parts = expr[3:].split(" et ")
    ok = True
    for p in parts:
        p = p.strip()
        if m := re.fullmatch(r"sans (\w+)", p):           # C-075 F (19/12) : un champ absent (`si … et sans point_le`)
            ok &= fm.get(m[1]) in (None, "")
        elif m := re.fullmatch(r"(\w+) in \[(.*)\]", p):
            ok &= fm.get(m[1]) in [x.strip() for x in m[2].split(",")]
        elif m := re.fullmatch(r"(\w+) != (\S+)", p):
            ok &= fm.get(m[1]) != m[2]
        elif m := re.fullmatch(r"(\w+) (\S+)", p):
            ok &= fnmatch.fnmatch(str(fm.get(m[1]) or ""), m[2])
        elif p in ((t.get("statut") or {}).get("valeurs") or []):
            ok &= fm.get("statut") == p
        elif p in (t.get("champs") or {}):
            ok &= bool(fm.get(p))
        else:
            raise Refus(f"condition de schéma non comprise : {expr!r}")
    return ok


def deriver(fm: dict, t: dict) -> None:
    if (t.get("statut") or {}).get("derive_de") == "etape" and fm.get("etape"):
        fm["statut"] = "close" if fm["etape"] in (t.get("etapes_terminales") or []) else "ouverte"


def erreurs(fm: dict, socle: dict, types: dict[str, dict], corps: str | None = None) -> list[str]:
    """Erreurs du frontmatter ; avec `corps`, aussi les sections exigées par le schéma (`sections:`)."""
    err = []
    t = types.get(fm.get("type"))
    if t is None:
        return [f"type inconnu : {fm.get('type')!r}"]
    for k, spec in socle["champs"].items():
        if spec.get("requis") and fm.get(k) in (None, ""):
            err.append(f"{k} requis")
    for k in ("cree", "maj"):
        if fm.get(k) is not None and not DATE.match(str(fm[k])):
            err.append(f"{k} : date AAAA-MM-JJ attendue")
    err += echange_recu.coherence(fm)                 # FB-7 (5)
    vocab = (t.get("statut") or {}).get("valeurs") or []
    if fm.get("statut") is not None and fm["statut"] not in vocab:
        err.append(f"statut {fm['statut']!r} hors vocabulaire {vocab}")
    for k, spec in (t.get("champs") or {}).items():
        v, requis = fm.get(k), spec.get("requis")
        if isinstance(requis, str):
            requis = _condition(requis, fm, t)
        if requis and v in (None, ""):
            err.append(f"{k} requis")
        if v in (None, ""):
            continue
        if "valeurs" in spec and v not in spec["valeurs"]:
            err.append(f"{k} {v!r} hors vocabulaire {spec['valeurs']}")
        if "motif" in spec and any(not re.fullmatch(spec["motif"], str(x)) for x in (v if isinstance(v, list) else [v])):
            err.append(f"{k} {v!r} : {spec.get('forme') or 'forme ' + spec['motif']}")   # une liste ouverte garde sa forme (C-034)
        if "valeurs_par_posture" in spec:
            permis = spec["valeurs_par_posture"].get(fm.get("posture"), [])
            if v not in permis:
                err.append(f"{k} {v!r} hors vocabulaire de la posture {fm.get('posture')!r} {permis}")
        if str(spec.get("format", "")).startswith("AAAA-MM-JJ HH:MM"):
            if not DATE_HEURE.match(str(v)):
                err.append(f"{k} : date AAAA-MM-JJ HH:MM attendue")
        elif str(spec.get("format", "")).startswith("AAAA-MM-JJ") and not DATE.match(str(v)):
            err.append(f"{k} : date AAAA-MM-JJ attendue")
    if corps is not None:
        titres = {l.strip() for l in corps.splitlines() if l.startswith("## ")}
        for cond, exigees in (t.get("sections") or {}).items():
            if _condition(cond, fm, t):
                err += [f"section « {x} » requise" for x in exigees if x not in titres]
    return err


def normaliser(champs: dict, t: dict) -> dict:
    """Un champ au format `[[slug]]` reçu nu (`organisation=acme`) est mis entre crochets."""
    for k, spec in (t.get("champs") or {}).items():
        v = champs.get(k)
        if (isinstance(v, str) and v and str(spec.get("format", "")).startswith("[[") and not v.startswith("[[")
                and "@" not in v and " " not in v):            # une adresse générique reste une adresse
            champs[k] = f"[[{v}]]"
    return champs


def champs_connus(t: dict, socle: dict) -> set[str]:
    return set(socle["champs"]) | set(t.get("champs") or {})


def lire_champs(paires: list[str]) -> dict:
    out = {}
    for p in paires:
        if "=" not in p:
            raise Refus(f"champ=valeur attendu : {p!r}")
        k, v = p.split("=", 1)
        if v.strip().startswith("[[["):
            raise Refus(f"{k} : une liste de liens s'écrit {k}='[\"[[a]]\", \"[[b]]\"]', pas {v.strip()}")
        if v.strip().startswith("[[") and v.strip().endswith("]]"):   # un lien `[[slug]]` reste un texte, pas une liste
            out[k.strip()] = v.strip()
            continue
        try:
            val = yaml.safe_load(v) if v.strip() else None
        except yaml.YAMLError:
            val = v
        if isinstance(val, dict):                      # « Re: objet » est un texte, pas un dictionnaire
            val = v
        out[k.strip()] = _texte(val) if not isinstance(val, list) else [_texte(x) for x in val]
    return out


# ─────────────────────────────── new / set ───────────────────────────────

def chemin_nouvelle(t: dict, fm: dict, root: Path, aujourd: str) -> Path:
    typ, jour = t["type"], aujourd.replace("-", "")
    org = str(fm.get("organisation") or "").strip("[]")
    if typ in ("opportunite", "echange", "reunion"):
        orgs = root / "70-organisations"
        # S41 : un slug seul, jamais un chemin (« ../../x » écrivait hors de l'instance) ni un lien qui en sort
        if (not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", org) or ".." in org or not (orgs / org).is_dir()
                or (orgs / org).resolve().parent != orgs.resolve()):
            raise Refus(f"organisation=[[slug]] d'un dossier 70-organisations/ existant requise (reçu {org!r})")
        base = root / "70-organisations" / org
        if typ == "opportunite":
            poste = fm.pop("poste", None) or fm.get("resume") or ""
            return base / f"{jour}_{fm.get('contrat')}_{slugify(str(poste))}.md"
        if typ == "echange" and fm.get("statut") == echange_recu.RECU:
            try:                                          # FB-7 (6) : à l'heure du message reçu
                return echange_recu.chemin(base, fm)
            except echange_recu.Refus as e:
                raise Refus(str(e)) from e
        if typ == "echange":
            p = base / "echanges" / f"{jour}_{fm.get('type_echange')}.md"
            if not p.exists():
                return p
            # C-075 G : un second le même jour, à UN AUTRE destinataire, prend son nom (sinon son rang) ; le même
            # destinataire reste refusé (`existe déjà`) — un `new` rejoué ne double jamais une relance
            dest = str(fm.get("destinataire") or "")
            for q in p.parent.glob(f"{p.stem}*.md"):
                if dest and str(lire(q)[0].get("destinataire") or "") == dest:
                    return q
            qui = slugify(re.sub(r"@.*$", "", dest.strip("[]")))[:40]
            if qui and not p.with_name(f"{p.stem}_{qui}.md").exists():
                return p.with_name(f"{p.stem}_{qui}.md")
            return next(p.with_name(f"{p.stem}_{n}.md") for n in range(2, 100) if not p.with_name(f"{p.stem}_{n}.md").exists())
        jour_rdv = str(fm.get("date") or "")[:10].replace("-", "")     # une réunion porte la date de l'appel
        jour_rdv = jour_rdv if re.fullmatch(r"\d{8}", jour_rdv) else jour
        return base / "reunions" / f"{jour_rdv}_{slugify(str(fm.get('objet') or fm.get('resume') or ''))}.md"   # objet : champ du type
    slug = fm.pop("slug", None) or slugify(str(fm.get("nom") or fm.get("resume") or ""))
    motif = t["chemin"].split("#")[0].strip().strip('"')
    if "<dossier>" in motif:                         # dossier choisi par un champ (schéma § dossier : selon, valeur → dossier)
        regle = dict(t.get("dossier") or {})
        champ = regle.pop("selon", None)
        valeur = str(fm.get(champ) or "")
        if not champ or valeur not in regle:
            raise Refus(f"{champ or 'dossier'}={valeur!r} : aucun dossier prévu (connus : {', '.join(sorted(regle))})")
        motif = motif.replace("<dossier>", str(regle[valeur]))
    if re.search(r"[{}]", motif):
        raise Refus(f"chemin du schéma {typ} ambigu : {motif}")
    motif = re.sub(r"<[^>]+>", slug, motif).replace("AAAAMMJJ", jour).replace("AAAA-MM-JJ", aujourd)
    return root / motif


def nouvelle(root: Path, typ: str, champs: dict, aujourd: str, corps: str | None = None) -> Path:
    socle, types = charger_schema(root)
    t = types.get(typ)
    if t is None:
        raise Refus(f"type inconnu : {typ!r} (connus : {', '.join(sorted(types))})")
    chemin_seul = {"poste", "objet", "slug"} | ({"organisation"} if typ in ("echange", "reunion") else set())
    inconnus = set(champs) - champs_connus(t, socle) - chemin_seul
    if inconnus:
        raise Refus(f"champ(s) inconnu(s) du type {typ} : {', '.join(sorted(inconnus))}")
    champs = normaliser(champs, t)
    statut = champs.pop("statut", None)
    if statut is None and not (t.get("statut") or {}).get("derive_de"):
        statut = ((t.get("statut") or {}).get("valeurs") or [None])[0]      # premier mot du vocabulaire
    fm = {"type": typ, "statut": statut, "resume": champs.pop("resume", None),
          "cree": aujourd, "maj": aujourd, **champs}
    if typ == "echange" and statut == echange_recu.RECU:       # FB-7 : le type suit le statut (5) ; `de` n'est pas soi (1)
        fm.setdefault("type_echange", echange_recu.RECU)
        try:
            prenom = str(((instance.lire(root / "config/instance.yml") or {}).get("protagoniste") or {}).get("prenom") or "")
            dossier = instance.dossier(root) if prenom else ""
        except (OSError, KeyError, TypeError, instance.InstanceIncomplete):
            prenom = dossier = ""
        if fm.get("de") and echange_recu.de_utilisateur(root, str(fm["de"]), prenom, dossier):
            raise Refus("de : l'expéditeur d'un message reçu n'est jamais l'utilisateur lui-même")
    if typ == "organisation" and "slug" not in fm:
        fm["slug"] = slugify(str(fm.get("nom") or ""))
    chemin = chemin_nouvelle(t, fm, root, aujourd)
    if typ in ("echange", "reunion"):
        fm.pop("organisation", None)                 # porté par le dossier, pas par la fiche
    deriver(fm, t)
    if chemin.exists():
        raise Refus(f"{chemin.relative_to(root)} existe déjà : `set` pour le modifier")
    if corps is not None and not corps.strip():
        raise Refus("--corps vide : le texte exact du message est attendu")
    titre = fm.get("nom") or fm.get("resume") or ""
    corps = corps if corps is not None else f"# {titre}\n"
    err = erreurs(fm, socle, types, corps)
    if err:
        raise Refus(f"fiche {typ} refusée : " + " · ".join(err))
    ecrire(chemin, fm, corps)
    return chemin


def modifier(root: Path, rel: str, champs: dict, aujourd: str, ajout: str | None = None,
             remplace: str | None = None) -> list[str]:
    chemin = root / rel
    if not chemin.is_file():
        raise Refus(f"{rel} introuvable")
    socle, types = charger_schema(root)
    fm, corps = lire(chemin)
    t = types.get(fm.get("type"))
    if t is None:
        raise Refus(f"{rel} : type inconnu {fm.get('type')!r}")
    if "statut" in champs and (t.get("statut") or {}).get("derive_de"):
        raise Refus(f"statut d'une fiche {t['type']} calculé depuis {t['statut']['derive_de']} : jamais saisi")
    inconnus = set(champs) - champs_connus(t, socle) - {"type", "cree", "maj"}
    if inconnus or {"type", "cree", "maj"} & set(champs):
        raise Refus(f"champ(s) non modifiable(s) : {', '.join(sorted(inconnus | ({'type', 'cree', 'maj'} & set(champs))))}")
    try:
        echange_recu.gel(fm, champs, ajout, remplace, rel)   # FB-7 (4)
    except echange_recu.Refus as e:
        raise Refus(str(e)) from e
    if ajout is not None:
        if not ajout.strip():
            raise Refus("--ajout vide")
        if fm.get("type") == "echange" and fm.get("statut") == "envoye":
            raise Refus(f"{rel} : échange envoyé, son corps est gelé")
    if remplace is not None:
        if ajout is not None or not remplace.strip():
            raise Refus("--corps vide, ou avec --ajout")
        if fm.get("type") != "echange" or fm.get("statut") != "brouillon":
            raise Refus(f"{rel} : --corps ne remplace que le texte d'un échange brouillon")
    avant = set(erreurs(fm, socle, types, corps))
    fm.update(normaliser(champs, t))
    fm["maj"] = aujourd
    deriver(fm, t)
    if ajout is not None:
        corps = corps.rstrip("\n") + "\n\n" + ajout
    if remplace is not None:
        corps = remplace
    apres = erreurs(fm, socle, types, corps)
    nouvelles = [e for e in apres if e not in avant]
    if nouvelles:
        raise Refus(f"{rel} : écriture refusée, elle ajoute : " + " · ".join(nouvelles))
    ecrire(chemin, fm, corps)
    return apres


# ─────────────────────────────── index et check ───────────────────────────────

def fiches(root: Path):
    for base in DOSSIERS:
        for p in sorted((root / base).rglob("*.md")) if (root / base).is_dir() else []:
            rel = p.relative_to(root)
            if "annexes" in rel.parts or p.name in ("README.md", "GABARIT.md"):
                continue
            try:
                fm, _ = lire(p)
            except Refus:
                continue
            if fm.get("type"):
                yield str(rel), fm


A_VENIR = ("brouillon", "planifie")                     # un contenu publié ou abandonné garde le canal qu'il avait


def _canaux_de(fm: dict) -> list[str]:
    c = fm.get("canaux")
    return [str(x).strip() for x in ([c] if isinstance(c, str) else (c or []))]


def pas_actives(root: Path, canal: str) -> list[str]:
    """Les stratégies qui nomment ce canal sans être `active` (retour du 10/12 : `statut: validee`, ses `canaux:`
    ignorés en silence) : un refus les nomme, avec leur statut, au lieu de dire qu'aucune ne le nomme."""
    base = canal.split("/")[0]
    return [f"{rel} (statut : {fm.get('statut') or 'aucun'}, `active` attendu)" for rel, fm in fiches(root)
            if fm.get("type") == "strategie" and fm.get("statut") != "active" and {canal, base} & set(_canaux_de(fm))]


def canaux_declares(root: Path) -> set[str] | None:
    """Les canaux que nomment ses stratégies actives (`canaux:`), ou None si aucune n'en nomme : la liste vient de lui,
    jamais du moteur (C-034, 09/12/2026)."""
    noms = [c for _, fm in fiches(root) if fm.get("type") == "strategie" and fm.get("statut") == "active"
            for c in _canaux_de(fm)]
    return set(noms) if noms else None


def _cell(v) -> str:
    return str(v if v not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")


def _org(fm: dict) -> str:
    return str(fm.get("organisation") or "").strip("[]") or "—"


def actions_vivantes(root: Path) -> set[str]:
    """`fiche:` des actions ouvertes et non bloquées d'`etat.json` : ce qui peut être proposé aujourd'hui."""
    etat_p = root / "suivi/etat.json"
    etat = json.loads(etat_p.read_text(encoding="utf-8")) if etat_p.exists() else {}
    return {a["fiche"] for a in etat.get("actions", [])
            if a.get("fiche") and a.get("status") not in TERMINAL and a.get("status") != "bloquee"}


def relances(par: dict, vivantes: set[str], jusqu_au: str) -> list[tuple[str, str, str, str]]:
    """(dû le, quoi, fiche, texte) : échéances d'opportunités ouvertes et relances d'échanges envoyés ≤ `jusqu_au`.
    Lu par la vue `relances-du-jour` et par `/morning-routine` (socle/brief.py)."""
    opp = par.get("opportunite", [])
    dues = [(str(fm["echeance"]), f"{_org(fm)} · {fm.get('prochaine_action') or 'échéance'}", rel, fm.get("resume"))
            for rel, fm in opp if fm.get("statut") == "ouverte" and fm.get("echeance") and str(fm["echeance"]) <= jusqu_au]
    dues += [(str(fm["relance_le"]), f"relance {fm.get('type_echange')} · {_cell(fm.get('destinataire'))}", rel, fm.get("objet") or fm.get("resume"))
             for rel, fm in par.get("echange", []) if fm.get("statut") == "envoye" and fm.get("relance_le")
             and str(fm["relance_le"]) <= jusqu_au and rel in vivantes]   # relance faite ou bloquée : hors de la vue
    dues += [(str(fm["point_le"]), f"point, sans relance · {_cell(fm.get('destinataire'))}", rel, fm.get("objet") or fm.get("resume"))
             for rel, fm in par.get("echange", []) if fm.get("statut") == "envoye" and fm.get("point_le")
             and str(fm["point_le"]) <= jusqu_au and rel in vivantes]     # C-075 F : un canal où l'on ne relance pas
    return dues


def vues(root: Path, aujourd: str) -> dict[str, str]:
    tout = list(fiches(root))
    vivantes = actions_vivantes(root)
    par = {}
    for rel, fm in tout:
        par.setdefault(fm["type"], []).append((rel, fm))

    def lien(rel, texte):
        return f"[{_cell(texte)}](../{rel})"

    opp = par.get("opportunite", [])
    cand = "# Candidatures et opportunités\n\n" + ENTETE + "\n| Organisation | Opportunité | Posture | Contrat | Étape | Échéance | Prochaine action |\n|---|---|---|---|---|---|---|\n"
    for rel, fm in sorted(opp, key=lambda x: (x[1].get("statut") != "ouverte", str(x[1].get("echeance") or "9999"), x[0])):
        cand += f"| {_cell(_org(fm))} | {lien(rel, fm.get('resume'))} | {_cell(fm.get('posture'))} | {_cell(fm.get('contrat'))} | {_cell(fm.get('etape'))} | {_cell(fm.get('echeance'))} | {_cell(fm.get('prochaine_action'))} |\n"

    rel_j = "# Relances du jour\n\n" + ENTETE + f"\nAu {aujourd} : échéances d'opportunités ouvertes et relances d'échanges envoyés, dues ou dépassées.\n\n| Dû le | Quoi | Fiche |\n|---|---|---|\n"
    dues = relances(par, vivantes, aujourd)
    for d, quoi, rel, txt in sorted(dues):
        rel_j += f"| {d} | {_cell(quoi)} | {lien(rel, txt)} |\n"
    if not dues:
        rel_j += "| — | rien de dû | — |\n"

    chauds = "# Leads chauds\n\n" + ENTETE + "\n| Organisation | Étape | Dernier contact | Prochaine action |\n|---|---|---|---|\n"
    for rel, fm in par.get("organisation", []):
        if fm.get("etape_prospection") in ("contacte", "en_discussion", "recommande"):
            chauds += f"| {lien(rel, fm.get('nom'))} | {_cell(fm.get('etape_prospection'))} | {_cell(fm.get('dernier_contact'))} | {_cell(fm.get('prochaine_action'))} |\n"
    for rel, fm in opp:
        if fm.get("posture") == "entrepreneur" and fm.get("etape") in ("lead", "qualifie", "proposition", "negociation"):
            chauds += f"| {lien(rel, fm.get('resume'))} | {_cell(fm.get('etape'))} | — | {_cell(fm.get('prochaine_action'))} |\n"

    miss = "# Missions\n\n" + ENTETE + "\n| Organisation | Mission | État | Rémunération |\n|---|---|---|---|\n"
    for rel, fm in opp:
        if fm.get("mission") in ("a_venir", "en_cours"):
            miss += f"| {_cell(_org(fm))} | {lien(rel, fm.get('resume'))} | {_cell(fm.get('mission'))} | {_cell(fm.get('remuneration'))} |\n"

    vent = "# Ventures\n\n" + ENTETE + "\n| Venture | Statut | Stade | Prochaine étape |\n|---|---|---|---|\n"
    for rel, fm in par.get("venture", []):
        vent += f"| {lien(rel, fm.get('nom'))} | {_cell(fm.get('statut'))} | {_cell(fm.get('stade'))} | {_cell(fm.get('prochaine_etape'))} |\n"

    cont = "# Contacts\n\n" + ENTETE + "\n| Personne | Organisation | Rôle | Relation | Statut |\n|---|---|---|---|---|\n"
    for rel, fm in sorted(par.get("personne", []), key=lambda x: (_org(x[1]), x[0])):
        cont += f"| {lien(rel, fm.get('nom'))} | {_cell(_org(fm))} | {_cell(fm.get('role'))} | {_cell(fm.get('relation'))} | {_cell(fm.get('statut'))} |\n"

    return {"_vues/candidatures.md": cand, "_vues/relances-du-jour.md": rel_j, "_vues/leads-chauds.md": chauds,
            "_vues/missions.md": miss, "_vues/ventures.md": vent, "_vues/contacts.md": cont}


def dossier_de(rel: str, fm: dict) -> str:
    """Le dossier suivi par une fiche : l'opportunité elle-même, celle d'un échange ou d'une réunion, sinon l'organisation."""
    p = Path(rel)
    if fm.get("type") == "opportunite":
        return rel
    if fm.get("type") in ("echange", "reunion"):
        org = p.parent.parent
        opp = str(fm.get("opportunite") or "").strip("[]")
        return str(org / f"{opp}.md") if opp else str(org)
    return str(p.parent)


def controler(root: Path) -> dict[str, list[str]]:
    socle, types = charger_schema(root)
    etat_p = root / "suivi/etat.json"
    etat = json.loads(etat_p.read_text(encoding="utf-8")) if etat_p.exists() else {}
    pointees = {a["fiche"] for a in etat.get("actions", []) if a.get("fiche") and a.get("status") not in TERMINAL}
    pointees |= {l["note"] for l in etat.get("liaisons", []) if l.get("note") and l.get("status") not in TERMINAL}  # une demande est couverte par sa liaison
    tout = list(fiches(root))
    slugs = {Path(r).parent.name for r, _ in tout} | {Path(r).stem for r, _ in tout}
    constats: dict[str, list[str]] = {}
    par_rel = dict(tout)
    dossiers: dict[str, list[str]] = {}
    for a in etat.get("actions", []):
        if a.get("fiche") and a.get("status") not in TERMINAL:
            dossiers.setdefault(dossier_de(a["fiche"], par_rel.get(a["fiche"]) or {}), []).append(a.get("id", "?"))
    for cle, ids in sorted(dossiers.items()):
        if len(ids) > 1:                                   # une seule action ouverte par dossier (/sent, /rendez-vous next)
            constats.setdefault("plusieurs actions ouvertes pour un même dossier", []).append(f"{cle} : {', '.join(ids)}")
    remerciements = {(str(Path(r).parent.parent), str(f.get("cree") or "")) for r, f in tout
                     if f.get("type") == "echange" and f.get("type_echange") == "remerciement"}
    canaux = canaux_declares(root)
    for rel, fm in tout:
        if (canaux is not None and fm.get("type") == "contenu" and fm.get("statut") in A_VENIR and fm.get("canal")
                and fm["canal"] not in canaux):          # l'historique n'est pas jugé sur la stratégie d'aujourd'hui
            constats.setdefault("canal hors stratégie", []).append(f"{rel} : {fm['canal']} (ses stratégies actives : "
                                                                  f"{', '.join(sorted(canaux))})")
        if fm.get("type") == "reunion" and fm.get("statut") == "tenue":
            jour, org = str(fm.get("date") or "")[:10], str(Path(rel).parent.parent)
            if not any(o == org and c >= jour for o, c in remerciements):
                constats.setdefault("réunion tenue sans remerciement", []).append(rel)   # /rendez-vous liste
        for e in erreurs(fm, socle, types, lire(root / rel)[1]):
            constats.setdefault(e.split(" ")[0] + " " + ("requis" if "requis" in e else "invalide"), []).append(f"{rel} : {e}")
        for c in LIEN.findall((root / rel).read_text(encoding="utf-8")):
            if c.strip() not in slugs:
                constats.setdefault("lien sans cible", []).append(f"{rel} : [[{c}]]")
        t = types.get(fm.get("type")) or {}
        if fm.get("statut") in ((t.get("statut") or {}).get("ouvert") or []) and rel not in pointees:
            dossier = str(Path(rel).parent.parent) + "/"          # brouillon, réunion prévue : couverts par l'action de leur organisation
            if not (fm.get("type") in ("echange", "reunion") and any(f.startswith(dossier) for f in pointees)):
                constats.setdefault("fiche ouverte sans action", []).append(rel)
        if (fm.get("type") == "organisation" and fm.get("etape_prospection") == "contacte"
                and not any(f.startswith(str(Path(rel).parent) + "/") for f in pointees)):
            constats.setdefault("organisme contacté sans action", []).append(rel)   # règle J+7 / J+14 de /sent
        if fm.get("type") == "echange" and fm.get("statut") == "envoye" and not fm.get("capitalise"):
            constats.setdefault("échange envoyé sans capitalisation", []).append(rel)   # filet de greffier (/morning-routine)
    annexes(root, tout, constats)
    return constats


ANNEXES_STRATEGIE = Path("60-strategie/annexes")
# « annexes/… » ou « 60-strategie/annexes/… » en début de chemin : le chemin entier vers l'annexe d'un autre dossier
# (20-ventures/<v>/annexes/…) n'est pas un renvoi au planning (rejoué sur une copie de l'instance le 10/12).
RENVOI_ANNEXE = re.compile(r"(?<![\w./-])(?:60-strategie/)?annexes/([^\s)\]>|\"'`]+\.md)")


def annexes(root: Path, tout: list, constats: dict[str, list[str]]) -> None:
    """Le renvoi stratégie ↔ annexe, vérifié dans les deux sens (retour de pose du 10/12, C-034) : le planning sorti en
    annexe ne tenait que par une ligne de renvoi, et rien ne disait une annexe orpheline ni un renvoi vers un fichier
    absent. Une annexe est rattachée quand une stratégie nomme son fichier."""
    textes = {rel: (root / rel).read_text(encoding="utf-8") for rel, fm in tout if fm.get("type") == "strategie"}
    for rel, texte in sorted(textes.items()):
        for nom in sorted(set(RENVOI_ANNEXE.findall(texte))):
            if not (root / ANNEXES_STRATEGIE / nom).is_file():
                constats.setdefault("renvoi vers une annexe absente", []).append(f"{rel} : annexes/{nom}")
    dossier = root / ANNEXES_STRATEGIE
    for p in sorted(dossier.rglob("*.md")) if dossier.is_dir() else []:
        nom = p.relative_to(dossier).as_posix()
        if not any(nom in t for t in textes.values()):
            constats.setdefault("annexe sans stratégie", []).append(
                f"{ANNEXES_STRATEGIE / nom} (aucune stratégie n'y renvoie : une ligne « annexes/{nom} » dans la sienne)")


# ─────────────────────────────── CLI ───────────────────────────────

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--root", type=Path, default=instance.racine())
    p.add_argument("--date", help="date de référence AAAA-MM-JJ (tests)")
    s = p.add_subparsers(dest="cmd", required=True)
    n = s.add_parser("new"); n.add_argument("type"); n.add_argument("champs", nargs="*")
    n.add_argument("--corps", type=Path, help="fichier dont le contenu devient le corps, à l'octet")
    m = s.add_parser("set"); m.add_argument("chemin"); m.add_argument("champs", nargs="*")
    m.add_argument("--ajout", type=Path, help="fichier dont le contenu s'ajoute à la fin du corps")
    m.add_argument("--corps", type=Path, help="échange brouillon : fichier qui remplace le corps")
    w = s.add_parser("show"); w.add_argument("chemin")
    c = s.add_parser("check"); c.add_argument("--max", type=int, default=10)
    s.add_parser("index")
    sc = s.add_parser("schema", help="ce que les schémas de l'instance changent au moteur ; --alleger : les y réduire")
    sc.add_argument("--alleger", action="store_true", help="le plan : ce qui part, ce qui reste")
    sc.add_argument("--ecrire", action="store_true", help="avec --alleger : l'écrire (sur son oui)")
    a = p.parse_args(argv)
    root, aujourd = a.root.resolve(), a.date or date.today().isoformat()
    try:
        if a.cmd == "new":
            if a.corps is not None and not a.corps.is_file():
                raise Refus(f"--corps {a.corps} introuvable")
            corps = a.corps.read_text(encoding="utf-8") if a.corps is not None else None
            print(f"✚ {nouvelle(root, a.type, lire_champs(a.champs), aujourd, corps).relative_to(root)}")
        elif a.cmd == "set":
            if a.ajout is not None and not a.ajout.is_file():
                raise Refus(f"--ajout {a.ajout} introuvable")
            if a.corps is not None and not a.corps.is_file():
                raise Refus(f"--corps {a.corps} introuvable")
            if not a.champs and a.ajout is None and a.corps is None:
                raise Refus("set : au moins un champ=valeur, --ajout ou --corps")
            ajout = a.ajout.read_text(encoding="utf-8") if a.ajout is not None else None
            remplace = a.corps.read_text(encoding="utf-8") if a.corps is not None else None
            reste = modifier(root, a.chemin, lire_champs(a.champs), aujourd, ajout, remplace)
            print(f"✓ {a.chemin}" + (f" · erreurs préexistantes : {' · '.join(reste)}" if reste else ""))
        elif a.cmd == "show":
            socle, types = charger_schema(root)
            fm, _ = lire(root / a.chemin)
            print(json.dumps(fm, ensure_ascii=False, indent=1))
            for e in erreurs(fm, socle, types):
                print(f"⚠️ {e}")
        elif a.cmd == "schema":
            if a.ecrire and not a.alleger:
                raise Refus("--ecrire va avec --alleger")
            if a.alleger:
                l = alleger(root, a.ecrire)
                print(("✅ allégé" if a.ecrire else "📋 PLAN (rien n'est écrit ; `--alleger --ecrire` sur son oui)")
                      + (" :\n  " + "\n  ".join(l) if l else " : l'instance ne surcharge aucun schéma"))
                return 0
            es = ecarts(root)
            print("Ce que l'instance change au moteur :" if es else "L'instance ne surcharge aucun schéma : tout vient du moteur.")
            for e in es:
                print(f"  {e['fichier']} : " + ("un type propre à l'instance" if e["propre"] else
                      "identique au moteur (peut partir)" if e["reduit"] is None else ", ".join(e["garde"])))
            return 0
        elif a.cmd == "check":
            c = controler(root)
            print("✅ fiches conformes" if not c else "Constats : " + " · ".join(f"{k} {len(v)}" for k, v in c.items()))
            for k, v in c.items():
                print(f"\n## {k} ({len(v)})")
                print("\n".join(f"  {x}" for x in v[:a.max]) + (f"\n  … {len(v) - a.max} de plus" if len(v) > a.max else ""))
            return 1 if c else 0
        else:
            for nom, texte in vues(root, aujourd).items():
                chemin = root / nom
                chemin.parent.mkdir(parents=True, exist_ok=True)
                chemin.write_text(texte, encoding="utf-8")
                print(f"↻ {nom} ({texte.count(chr(10)) - 5} lignes)")
    except Refus as e:
        print(f"STOP · {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
