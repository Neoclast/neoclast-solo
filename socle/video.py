#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo video` — des vidéos courtes, du sujet au MP4, en apprenant en chemin.

Une vidéo = un dossier `videos/<slug>/` : la fiche `video.md` (son état), le `manifest.json` (le script découpé en
scènes, que le rendu lit tel quel), puis la voix et le MP4. Le moteur ne publie jamais : l'utilisateur publie.

  solo video                          les vidéos par état ; sans LLM
  solo video brief                    la matière de l'instance pour trouver un sujet (offres, discours, ton de voix,
                                      contenus publiés) ; ce qui manque est dit, jamais une erreur
  solo video nouvelle <slug> --titre "…" --canal linkedin [--source <fichier>]
                                      ouvre le dossier et la fiche (format déduit du canal)
  solo video valider <slug>           contrôle le manifest (le même contrôle que le rendu) ; n'écrit rien
  solo video rendu <slug> [--installer]
                                      rend le MP4 d'un script validé (Remotion, sur la machine) ; la première fois,
                                      `--installer` télécharge le moteur de rendu (npm) : jamais sans le dire
  solo video voix <slug> --fournisseur systeme|enregistrement|elevenlabs [--fichier f] [--accord <montant>]
                                      niveau guide : la voix de la vidéo (voix.wav ou voix.mp3) et, si le fournisseur
                                      les donne, les mots horodatés pour les sous-titres ; chaque génération se mesure ;
                                      un service externe : coût et données envoyées d'abord, l'appel seulement avec
                                      `--accord <le montant estimé>`
  solo video visuels <slug> [--accord <montant>]
                                      niveau autonome : une image générée par scène qui porte un `visuel.prompt` ;
                                      sans --accord, le coût estimé seulement (aucun appel) ; l'accord porte le montant
                                      montré, refusé si l'estimation a changé depuis
  solo video serie <nom> --modele <slug> --titres "T1" "T2" …
                                      une série : la structure d'une vidéo (format, rythme, rôles, couleurs) reprise pour
                                      chaque sujet ; le texte reste à écrire, sujet par sujet
  solo video perf                     la performance des vidéos publiées et des séries : vues, rétention, l'accroche
                                      qui retient le mieux ; `--resume` : les mesures à relever (pour /weekly-routine)
  solo video niveau [guide|autonome]  où en est la formation vidéo ; monter d'un niveau, seulement après une séance notée
                                      (60/100 ou plus) et une vidéo rendue au niveau actuel ; jamais à la main
  solo video --issues f.yml           script_valide · publiee · abandonnee ; un refus n'écrit rien
  solo done video                     refuse une fiche mal formée, un script validé dont le manifest ne passe plus,
                                      une vidéo « rendue » sans son MP4

Formats : `--aide-manifest`, `--aide-issues`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import formation  # noqa: E402  (module pour tous : la vidéo s'apprend par sa formation)
import outils  # noqa: E402  (requis : chaque rendu se mesure)
import instance  # noqa: E402
import tracking  # noqa: E402
from video_fiche import (  # noqa: E402
    DOSSIER, FORMATION, NIVEAUX, STATUTS, Partiel, Refus, controle, dossier_video, duree, etat_niveau, jour_iso, lire, loi, manifest, niveau_atteint, niveau_formation, rendre, videos)
from video_rendu import (  # noqa: E402
    rendu)
from video_fournisseurs import (  # noqa: E402
    FOURNISSEURS, visuels, voix)

ISSUES = ("script_valide", "publiee", "abandonnee", "mesure")
MESURE_JOURS = 7                            # une vidéo publiée se mesure après 2 jours, puis chaque semaine
CE_QUI_S_OUVRE = {"guide": "la voix de synthèse et les sous-titres mot à mot, un service externe si tu le choisis",
                  "autonome": "les visuels générés (B-roll), les séries et les mesures de performance"}
OBJECTIF = ("sortir seul une vidéo verticale de 15 s — sujet, accroche, script en scènes, rendu — et expliquer en "
            "deux minutes pourquoi elle retient l'attention ; mesuré par une vidéo rendue et une séance notée")
EXERCICE = """# Exercice 01 — ta première vidéo de 15 secondes

> Sur ton activité : un sujet tiré de ce que tu as déjà publié ou de tes offres. Clap guide, tu décides ; chaque étape
> a sa vérification. La vidéo de cet exercice est `videos/{slug}/`.

## Le but
Une vidéo verticale de 15 secondes, rendue en MP4, que tu oserais publier.

## Les étapes
1. **Le sujet** : un fait vécu qui tient en une idée — **vérification** : tu le dis en une phrase. **Témoin** : s'il
   faut « et aussi », c'est deux vidéos.
2. **L'accroche** : la première scène arrête le pouce (un fait, une question, une erreur avouée) — **vérification** :
   `video valider` l'accepte en scène 1. **Témoin** : « Bonjour, aujourd'hui je vais vous parler de » ne retient personne.
3. **Le découpage** : des scènes de 1 à 4 secondes, 90 caractères au plus — **vérification** : `video valider` répond ✅.
   **Témoin** : une scène de 6 s est refusée.
4. **Le rendu** : `video rendu` — **vérification** : le MP4 se lit, la durée est la bonne.
5. **Le regard** : tu regardes la vidéo sans le son, comme sur un fil — **vérification** : tu comprends le message
   sans lire deux fois.

## Réussi si
- Le MP4 existe et dure 15 secondes environ.
- Tu expliques en deux minutes, sans notes, pourquoi l'accroche est en première scène et pourquoi les scènes sont courtes.

## Résultat réel
{vide}
"""
AIDE_MANIFEST = """manifest.json (dans videos/<slug>/) : le script découpé en scènes, lu tel quel par le rendu.

{
  "titre": "Pourquoi je note tout",
  "format": "vertical_9_16",                 // un format de config/video.yml
  "fps": 30,
  "scenes": [
    {"role": "accroche", "duree": 2.5, "texte": "J'ai perdu un client pour un mail oublié."},
    {"role": "corps",    "duree": 4,   "texte": "Depuis, chaque échange a sa fiche."},
    {"role": "appel",    "duree": 3,   "texte": "Et toi, où notes-tu tes relances ?"}
  ],
  "couleurs": {"fond": "#111111", "texte": "#FFFFFF", "accent": "#F2B705"}   // facultatif : sinon config/video.yml
}
La première scène est l'accroche ; chaque scène dure entre scene_min et scene_max secondes ; texte_max caractères."""
AIDE_ISSUES = """Fichier YAML : une liste, une entrée par vidéo.

- slug: pourquoi-je-note-tout
  issue: script_valide            # l'utilisateur a validé le script : le manifest doit passer le contrôle
- slug: pourquoi-je-note-tout
  issue: publiee                  # donné par l'utilisateur, après SA publication
  date: 2026-11-21
  lien: "https://…"
- slug: autre-idee
  issue: abandonnee
  raison: "le sujet ne tient pas en 15 secondes"
- slug: pourquoi-je-note-tout
  issue: mesure                   # relevé par l'utilisateur sur la plateforme, après publication
  date: 2026-11-28
  vues: 1240
  retention: 38                   # facultatif : % de la vidéo vu en moyenne (ou « vue jusqu'au bout »)
  commentaires: 7                 # facultatif
"""



def monter(racine: Path, cible: str, aujourd: date) -> str:
    e = etat_niveau(racine)
    if e["niveau"] is None:
        raise Refus("aucune formation vidéo : elle s'ouvre avec la première vidéo")
    if cible != e["suivant"]:
        raise Refus(f"on monte d'un niveau à la fois : de {e['niveau']} à {e['suivant'] or '— (dernier niveau atteint)'}")
    if e["manque"]:
        raise Refus("pas encore : il manque " + " ; ".join(e["manque"]))
    p = racine / formation.DOSSIER / FORMATION / "README.md"
    fm, corps = formation.lire(p)
    fm |= {"niveau": cible, "niveau_depuis": aujourd.isoformat(), "maj": aujourd.isoformat(),
           "seances_avant_niveau": len(formation.seances(p.parent))}
    corps = corps.rstrip("\n") + f"\n\n- {aujourd.isoformat()} : passage au niveau **{cible}** — {CE_QUI_S_OUVRE[cible]}.\n"
    with tracking.writer(racine):
        tracking.atomic_write(p, formation.rendre(fm, corps))
    return CE_QUI_S_OUVRE[cible]


def initier(racine: Path, slug: str, aujourd: date) -> Path | None:
    """La première vidéo ouvre la formation « vidéo » (niveau découverte), dont elle est l'exercice 01. Jamais deux fois."""
    if (racine / formation.DOSSIER / FORMATION).exists():
        return None
    d = formation.nouvelle(racine, "vidéo", "decouverte", OBJECTIF, aujourd)
    with tracking.writer(racine):
        tracking.atomic_write(d / "exercices/01-exercice.md", EXERCICE.format(slug=slug, vide=formation.RESULTAT_VIDE))
    return d


def nouvelle(racine: Path, slug: str, titre: str, canal: str, aujourd: date, source: str | None = None,
             niveau: str | None = None) -> Path:
    l = loi(racine)
    niveau = niveau or niveau_formation(racine) or "decouverte"
    d = dossier_video(racine, slug)
    if d.exists():
        raise Refus(f"{d.relative_to(racine)} existe déjà : on reprend cette vidéo, on ne la recrée pas")
    if canal not in (l.get("canaux") or {}):
        raise Refus(f"canal {canal!r} inconnu ({' · '.join(l.get('canaux') or {})})")
    if not str(titre or "").strip():
        raise Refus("titre requis : le sujet de la vidéo en une ligne")
    if source and (Path(source).is_absolute() or not (racine / source).resolve().is_relative_to(racine.resolve())):
        raise Refus(f"source {source!r} : un fichier de l'instance, en chemin relatif à sa racine")
    if source and not (racine / source).is_file():
        raise Refus(f"source {source!r} : aucun fichier à ce chemin dans l'instance")
    if niveau not in NIVEAUX:
        raise Refus(f"niveau {niveau!r} ({' · '.join(NIVEAUX)})")
    fm = {"type": "video", "statut": "brouillon", "titre": titre.strip(), "canal": canal, "format": l["canaux"][canal],
          "niveau": niveau, "cree": aujourd.isoformat(), "maj": aujourd.isoformat()}
    if source:
        fm["source"] = source
    corps = (f"\n# {titre.strip()}\n\n## Script\n\n_Écrit par clap, validé par {instance.prenom()} : le découpage vit dans "
             f"`manifest.json`._\n\n## Ce que j'ai appris\n\n_(après le rendu : une ligne, pour la séance de formation)_\n")
    with tracking.writer(racine):
        d.mkdir(parents=True)
        tracking.atomic_write(d / "video.md", rendre(fm, corps))
    initier(racine, slug, aujourd)
    return d


def appliquer(racine: Path, issues: list[dict], aujourd: date) -> list[str]:
    l = loi(racine)
    textes = {}
    for e in issues or []:
        if not isinstance(e, dict):
            raise Refus(f"entrée illisible : {e!r}")
        slug, i = str(e.get("slug") or ""), e.get("issue")
        d = dossier_video(racine, slug)
        f = d / "video.md"
        if not f.is_file():
            raise Refus(f"{slug} : aucune vidéo de ce nom dans {DOSSIER}/")
        if i not in ISSUES:
            raise Refus(f"{slug} : issue inconnue {i!r} ({' · '.join(ISSUES)})")
        fm, corps = textes[f] if f in textes else lire(f)
        if i == "script_valide":
            m, err = controle(d, l)
            if err:
                raise Refus(f"{slug} : le manifest ne passe pas — {' · '.join(err)}")
            if fm.get("statut") not in ("brouillon", "script_valide"):
                raise Refus(f"{slug} : déjà {fm.get('statut')}")
            fm["statut"] = "script_valide"
        elif i == "publiee":
            if fm.get("statut") != "rendue":
                raise Refus(f"{slug} : on publie une vidéo rendue (elle est {fm.get('statut')})")
            if not (e.get("date") and e.get("lien")):
                raise Refus(f"{slug} : publiee exige `date` et `lien`, donnés par l'utilisateur")
            jp = jour_iso(e["date"])
            if jp is None or jp > aujourd:
                raise Refus(f"{slug} : `date` {e['date']!r} — le jour de la publication, AAAA-MM-JJ, pas dans le futur")
            fm |= {"statut": "publiee", "publiee_le": jp.isoformat(), "lien": str(e["lien"])}
        elif i == "mesure":
            if fm.get("statut") != "publiee":
                raise Refus(f"{slug} : on mesure une vidéo publiée (elle est {fm.get('statut')})")
            vues = e.get("vues")
            if isinstance(vues, bool) or not isinstance(vues, int) or vues < 0:
                raise Refus(f"{slug} : `vues` (un entier relevé sur la plateforme) requis")
            ret = e.get("retention")
            if ret is not None and (isinstance(ret, bool) or not isinstance(ret, (int, float)) or not 0 <= ret <= 100):
                raise Refus(f"{slug} : `retention` en %, de 0 à 100")
            com = e.get("commentaires")
            if com is not None and (isinstance(com, bool) or not isinstance(com, int) or com < 0):
                raise Refus(f"{slug} : `commentaires` : un entier")
            jm = jour_iso(e.get("date") or aujourd)
            if jm is None or jm > aujourd:
                raise Refus(f"{slug} : `date` {e.get('date')!r} — le jour du relevé, AAAA-MM-JJ, pas dans le futur")
            jour = jm.isoformat()
            jp = jour_iso(fm.get("publiee_le"))
            if jp and jm < jp:
                raise Refus(f"{slug} : mesure du {jour}, avant la publication du {fm['publiee_le']}")
            fm["mesures"] = list(fm.get("mesures") or []) + [
                {k: v for k, v in (("date", jour), ("vues", vues), ("retention", ret), ("commentaires", com)) if v is not None}]
        else:
            if not str(e.get("raison") or "").strip():
                raise Refus(f"{slug} : abandonnee exige une `raison`")
            fm |= {"statut": "abandonnee", "raison": str(e["raison"])}
        fm["maj"] = aujourd.isoformat()
        textes[f] = (fm, corps)
    with tracking.writer(racine):
        for f, (fm, corps) in textes.items():
            tracking.atomic_write(f, rendre(fm, corps))
    return sorted(f.parent.name for f in textes)


# ─────────────────────────────── séries et performance (niveau autonome) ───────────────────────────────

def serie(racine: Path, nom: str, modele: str, titres: list[str], canal: str | None, aujourd: date) -> list[str]:
    """Une vidéo par titre, sur la structure du modèle : le rythme qui a marché se garde, le texte s'écrit à neuf."""
    l = loi(racine)
    if not niveau_atteint(racine, "autonome"):
        raise Refus("les séries s'ouvrent au niveau autonome (`video niveau`)")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", nom or ""):
        raise Refus(f"nom de série {nom!r} : minuscules, chiffres et tirets")
    dm = dossier_video(racine, modele)
    m, err = controle(dm, l)
    if err:
        raise Refus(f"modèle {modele} : {' · '.join(err)}")
    fm_m, _ = lire(dm / "video.md")
    titres = [x.strip() for x in titres or [] if str(x).strip()]
    if len(titres) < 2:
        raise Refus("une série, c'est au moins deux sujets (`--titres \"…\" \"…\"`)")
    slugs = [f"{nom}-{i}" for i in range(1, len(titres) + 1)]
    for s in slugs:
        if dossier_video(racine, s).exists():
            raise Refus(f"{s} existe déjà : rien n'est créé")
    squelette = {"titre": "", "format": m["format"], "fps": m.get("fps", l.get("fps", 30)),
                 "scenes": [{"role": s["role"], "duree": s["duree"], "texte": ""} for s in m["scenes"]]}
    if m.get("couleurs"):
        squelette["couleurs"] = m["couleurs"]
    if (canal or fm_m.get("canal")) not in (l.get("canaux") or {}):
        raise Refus(f"canal {canal or fm_m.get('canal')!r} inconnu : rien n'est créé")
    crees: list[Path] = []
    try:                                                     # tout ou rien : un échec retire ce qui a été créé
        for s, titre in zip(slugs, titres):
            d = nouvelle(racine, s, titre, canal or fm_m["canal"], aujourd)
            crees.append(d)
            f = d / "video.md"
            fm, corps = lire(f)
            with tracking.writer(racine):
                tracking.atomic_write(f, rendre(fm | {"serie": nom, "modele": modele}, corps))
                tracking.atomic_write(d / "manifest.json", json.dumps(squelette | {"titre": titre}, ensure_ascii=False, indent=1) + "\n")
    except BaseException:
        for d in crees:
            shutil.rmtree(d, ignore_errors=True)
        raise
    return slugs


def perf(racine: Path, aujourd: date) -> dict:
    lignes = []
    for v in videos(racine):
        if v.get("statut") != "publiee" or v["erreurs"]:          # une fiche en erreur : `done video` la dit
            continue
        ms = v.get("mesures") or []
        der = ms[-1] if ms else None
        m, _ = manifest(racine / DOSSIER / v["slug"])
        sc = m.get("scenes") if isinstance(m, dict) else None
        accroche = sc[0].get("texte") if isinstance(sc, list) and sc and isinstance(sc[0], dict) else None
        a_relever = (not der and (aujourd - jour_iso(v["publiee_le"])).days >= 2) or \
                    (der and (aujourd - jour_iso(der["date"])).days >= MESURE_JOURS)
        lignes.append({"slug": v["slug"], "titre": v.get("titre"), "serie": v.get("serie"), "canal": v.get("canal"),
                       "publiee_le": v.get("publiee_le"), "vues": der.get("vues") if der else None,
                       "retention": der.get("retention") if der else None, "commentaires": der.get("commentaires") if der else None,
                       "accroche": accroche, "a_relever": bool(a_relever)})
    series = {}
    for x in lignes:
        if x["serie"] and x["vues"] is not None:
            s = series.setdefault(x["serie"], {"videos": 0, "vues": 0, "retentions": []})
            s["videos"] += 1
            s["vues"] += x["vues"]
            if x["retention"] is not None:
                s["retentions"].append(x["retention"])
    for s in series.values():
        s["retention"] = round(sum(s["retentions"]) / len(s["retentions"]), 1) if s["retentions"] else None
        del s["retentions"]
    mesurees = [x for x in lignes if x["retention"] is not None]
    meilleure = max(mesurees, key=lambda x: x["retention"]) if mesurees else None
    return {"lignes": lignes, "series": series, "meilleure_accroche": meilleure,
            "a_relever": [x["slug"] for x in lignes if x["a_relever"]]}


def resume_perf(p: dict) -> str:
    if not p["a_relever"]:
        return ""
    return f"📈 vidéo : {len(p['a_relever'])} mesure(s) à relever sur les plateformes ({', '.join(p['a_relever'])}) → /video"


def ecran_perf(p: dict, aujourd: date) -> str:
    out = [f"📈 PERFORMANCE DES VIDÉOS — {aujourd:%d/%m/%Y}", ""]
    if not p["lignes"]:
        return "\n".join(out + ["_aucune vidéo publiée : la performance se mesure après TA publication_"]) + "\n"
    out += ["| Vidéo | Série | Canal | Publiée | Vues | Rétention | Commentaires |", "|---|---|---|---|---|---|---|"]
    for x in sorted(p["lignes"], key=lambda x: -(x["vues"] or 0)):
        out.append(f"| {x['slug']}{' ⚠️ à relever' if x['a_relever'] else ''} | {x['serie'] or '—'} | {x['canal']} | {x['publiee_le']} | "
                   f"{x['vues'] if x['vues'] is not None else '—'} | {str(x['retention']) + ' %' if x['retention'] is not None else '—'} | "
                   f"{x['commentaires'] if x['commentaires'] is not None else '—'} |")
    if p["series"]:
        out += ["", "| Série | Vidéos mesurées | Vues | Rétention moyenne |", "|---|---|---|---|"]
        out += [f"| {k} | {s['videos']} | {s['vues']} | {str(s['retention']) + ' %' if s['retention'] is not None else '—'} |"
                for k, s in p["series"].items()]
    if p["meilleure_accroche"]:
        b = p["meilleure_accroche"]
        out += ["", f"🪝 L'accroche qui retient le mieux ({b['retention']} %) : « {b['accroche']} » — {b['slug']}"]
    return "\n".join(out) + "\n"


# ─────────────────────────────── le brief : la matière de l'instance ───────────────────────────────

def _titres(racine: Path, d: Path, n: int = 8) -> list[str]:
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:n]:
        try:
            fm, _ = lire(p)
        except (Refus, yaml.YAMLError, UnicodeDecodeError):
            fm = {}
        out.append(f"{p.relative_to(racine)} — {fm.get('resume') or fm.get('titre') or p.stem}")
    return out


def brief(racine: Path) -> dict:
    """Ce qui nourrit un sujet et une voix. Une source absente se dit, elle n'arrête rien."""
    try:
        moi = instance.dossier(racine)
    except Exception:  # noqa: BLE001 — une instance sans noms : le dossier par défaut est inconnu, on le dit
        moi = None
    sources = {
        "offres": racine / "40-catalogue",
        "discours": racine / "60-strategie/discours",
        "publies": racine / "60-strategie/contenus/publies",
        "ton_de_voix": racine / moi / "plume/ton-de-voix.md" if moi else None,
    }
    out = {}
    for cle, p in sources.items():
        if p is None:
            out[cle] = {"chemin": None, "present": False, "elements": []}
        elif cle == "ton_de_voix":
            out[cle] = {"chemin": str(p.relative_to(racine)), "present": p.is_file(), "elements": []}
        else:
            el = _titres(racine, p)
            out[cle] = {"chemin": str(p.relative_to(racine)), "present": bool(el), "elements": el}
    return out


def ecran_brief(b: dict) -> str:
    noms = {"offres": "Offres", "discours": "Discours", "publies": "Contenus déjà publiés", "ton_de_voix": "Ton de voix"}
    out = ["🎬 BRIEF VIDÉO — la matière pour un sujet", ""]
    for cle, x in b.items():
        if not x["present"]:
            out.append(f"- ⚠️ {noms[cle]} : absent ({x['chemin'] or 'dossier de l’utilisateur inconnu'}) — on fait sans, ou on le nourrit")
            continue
        out.append(f"- ✅ {noms[cle]} : {x['chemin']}")
        out += [f"    · {e}" for e in x["elements"]]
    return "\n".join(out) + "\n"


# ─────────────────────────────── registre et contrôle de fin ───────────────────────────────

def resume(vs: list[dict]) -> str:
    if not vs:
        return "🎬 vidéo : aucune vidéo pour l'instant (`/video` pour la première)"
    par = {s: sum(v.get("statut") == s for v in vs) for s in STATUTS}
    morceaux = [f"{n} {STATUTS[s].split(' ', 1)[1]}" for s, n in par.items() if n and s != "abandonnee"]
    mal = sum(1 for v in vs if v["erreurs"])
    return "🎬 vidéo : " + " · ".join(morceaux or ["rien en cours"]) + (f" · ❌ {mal} mal formée(s)" if mal else "")


def ecran(vs: list[dict], aujourd: date) -> str:
    out = [f"🎬 VIDÉOS — {aujourd:%d/%m/%Y}", resume(vs), ""]
    if vs:
        out += ["| Vidéo | Canal · format | État | Durée | Manifest |", "|---|---|---|---|---|"]
        for v in vs:
            m = "✅" if v["manifest_ok"] else ("❌ " + " · ".join(v["erreurs_manifest"])[:80] if v["manifest"] else "à écrire")
            out.append(f"| {v['slug']} — {v.get('titre') or '?'} | {v.get('canal')} · {v.get('format')} | "
                       f"{STATUTS.get(v.get('statut'), v.get('statut'))} | {v['duree'] if v['duree'] is not None else '—'} s | {m} |")
    mal = [v for v in vs if v["erreurs"]]
    if mal:
        out += ["", "### ❌ Vidéos mal formées"] + [f"- {v['slug']} : {' · '.join(v['erreurs'])}" for v in mal]
    return "\n".join(out).rstrip() + "\n"


def verifier(racine: Path, aujourd: date) -> tuple[list[str], list[str], dict]:
    """`done video` : un brouillon sans manifest est du travail en cours (réserve), une fiche fausse bloque."""
    vs = videos(racine)
    blocages = [f"FORMAT     {v['slug']} : {' · '.join(v['erreurs'])}" for v in vs if v["erreurs"]]
    reserves = [f"{v['slug']} : script à écrire ou à corriger" for v in vs
                if v.get("statut") == "brouillon" and not v["manifest_ok"]]
    return blocages, reserves, {"videos": len(vs), "publiees": sum(v.get("statut") == "publiee" for v in vs)}


# ─────────────────────────────── la CLI ───────────────────────────────

def _cli_brief(a, racine: Path, aujourd: date) -> int:
    b = brief(racine)
    print(json.dumps(b, ensure_ascii=False, indent=1) if a.json else ecran_brief(b))
    return 0


def _cli_nouvelle(a, racine: Path, aujourd: date) -> int:
    premiere = not (racine / formation.DOSSIER / FORMATION).exists()
    d = nouvelle(racine, a.slug or "", a.titre or "", a.canal or "", aujourd, a.source, a.niveau)
    print(f"✅ {d.relative_to(racine)}/ ouvert ; le script s'écrit dans manifest.json (`video --aide-manifest`), "
          f"puis `video valider {a.slug}`")
    if premiere:
        print(f"🎓 première vidéo : la formation « vidéo » est ouverte ({formation.DOSSIER}/{FORMATION}/, niveau "
              f"découverte) ; cette vidéo en est l'exercice 01")
    return 0


def _cli_valider(a, racine: Path, aujourd: date) -> int:
    d = dossier_video(racine, a.slug or "")
    m, err = controle(d, loi(racine))
    if err:
        print(f"❌ {a.slug} : " + "\n   ".join(err))
        return 1
    print(f"✅ {a.slug} : {len(m['scenes'])} scène(s), {duree(m):g} s, {m['format']} — prêt à valider par l'utilisateur")
    return 0


def _cli_voix(a, racine: Path, aujourd: date) -> int:
    r = voix(racine, a.slug or "", a.fournisseur or "", aujourd, a.fichier, a.voix_id, accord=a.accord)
    if not r["fait"]:
        print(f"💶 {r['unites']} caractères = {r['estime']:g} € estimés (relevé du {r['vu_le']}) — rien n'est envoyé\n"
              f"{r['envoi']}\nsur l'accord de l'utilisateur : `video voix {a.slug} --fournisseur elevenlabs "
              f"--accord {r['estime']:g}`")
        return 0
    print(f"✅ {r['fichier']} posé ({r['duree']:g} s" + (f", {r['mots']} mots horodatés" if r["mots"] else "") + ")")
    if not r["tient"]:
        print("⚠️ la voix ne tient pas dans la vidéo : allonger les scènes (`video valider` le dit) avant le rendu")
    return 0


def _cli_serie(a, racine: Path, aujourd: date) -> int:
    faits = serie(racine, a.slug or "", a.modele or "", a.titres or [], a.canal, aujourd)
    print(f"✅ série {a.slug} : {len(faits)} vidéo(s) ouverte(s) ({', '.join(faits)}), structure de {a.modele} ; "
          "le texte de chaque scène reste à écrire")
    return 0


def _cli_perf(a, racine: Path, aujourd: date) -> int:
    pf = perf(racine, aujourd)
    if a.resume:
        if resume_perf(pf):
            print(resume_perf(pf))
        return 0
    print(json.dumps(pf, ensure_ascii=False, indent=1, default=str) if a.json else ecran_perf(pf, aujourd))
    return 0


def _cli_visuels(a, racine: Path, aujourd: date) -> int:
    r = visuels(racine, a.slug or "", aujourd, a.accord)
    if a.accord is None:
        print(f"💶 {r['images']} image(s) × {r['cout_unitaire']} € = {r['estime']:g} € estimés (relevé du {r['vu_le']}) — "
              f"rien n'est généré\n{r['envoi']}\nsur l'accord de l'utilisateur : `video visuels {a.slug} "
              f"--accord {r['estime']:g}`")
    else:
        print(f"✅ {r['generees']} image(s) générée(s), {r['estime']} € estimés, mesurés au journal des outils")
    return 0


def _cli_niveau(a, racine: Path, aujourd: date) -> int:
    if a.slug:
        ouvre = monter(racine, a.slug, aujourd)
        print(f"✅ formation vidéo au niveau {a.slug} : s'ouvre {ouvre}")
        return 0
    e = etat_niveau(racine)
    print(f"🎓 vidéo : niveau {e['niveau'] or '—'}" + (f" depuis le {e['depuis']}" if e.get("depuis") else ""))
    if e["suivant"]:
        print(f"   pour passer à {e['suivant']} : " + (" ; ".join(e["manque"]) if e["manque"] else "✅ tout y est"))
    return 0


def _cli_rendu(a, racine: Path, aujourd: date) -> int:
    s = rendu(racine, a.slug or "", aujourd, a.installer)
    print(f"✅ {s.relative_to(racine)} rendu ({duree(manifest(s.parent)[0]):g} s) — à regarder ; la publication "
          f"reste à {instance.prenom()}, puis `video --issues` avec `publiee`")
    return 0


ACTIONS = {"brief": _cli_brief, "nouvelle": _cli_nouvelle, "valider": _cli_valider, "rendu": _cli_rendu, "niveau": _cli_niveau,
           "voix": _cli_voix, "visuels": _cli_visuels, "serie": _cli_serie, "perf": _cli_perf}   # l'ordre de l'aide


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=list(ACTIONS))
    p.add_argument("--modele", help="serie : la vidéo dont la structure est reprise")
    p.add_argument("--titres", nargs="*", help="serie : un titre par vidéo de la série")
    p.add_argument("--accord", type=float, help="voix (service externe), visuels : le montant estimé que l'utilisateur a accepté")
    p.add_argument("--fournisseur", choices=list(FOURNISSEURS), help="voix : systeme · enregistrement · elevenlabs")
    p.add_argument("--fichier", type=Path, help="voix enregistrement : ton enregistrement")
    p.add_argument("--voix-id", help="voix elevenlabs : l'identifiant de la voix")
    p.add_argument("--installer", action="store_true", help="rendu : télécharger le moteur de rendu la première fois")
    p.add_argument("slug", nargs="?")
    p.add_argument("--titre")
    p.add_argument("--canal")
    p.add_argument("--source", help="nouvelle : le fichier de l'instance dont la vidéo part (un post publié, une offre)")
    p.add_argument("--niveau", choices=list(NIVEAUX), help="nouvelle : sinon celui de la formation vidéo")
    p.add_argument("--issues", type=Path)
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--resume", action="store_true", help="une ligne, pour /morning-routine")
    p.add_argument("--aide-manifest", action="store_true")
    p.add_argument("--aide-issues", action="store_true")
    a = p.parse_args(argv)
    if a.aide_manifest or a.aide_issues:
        print(AIDE_MANIFEST if a.aide_manifest else AIDE_ISSUES)
        return 0
    racine = (a.racine or instance.racine()).resolve()
    try:
        aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    except ValueError:
        print(f"⛔ rien n'est écrit : --date {a.date!r} — AAAA-MM-JJ")
        return 1
    try:
        if a.action:
            return ACTIONS[a.action](a, racine, aujourd)
        if a.issues:
            faits = appliquer(racine, yaml.safe_load(a.issues.read_text(encoding="utf-8")) or [], aujourd)
            print(f"✅ {len(faits)} vidéo(s) mise(s) à jour ; puis `{instance.commande()} done video`")
            return 0
    except Partiel as e:
        print(f"⛔ arrêté en chemin : {e}")
        return 1
    except (Refus, outils.Refus, formation.Refus, tracking.Invalid, OSError, yaml.YAMLError) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    vs = videos(racine)
    print(json.dumps(vs, ensure_ascii=False, indent=1, default=str) if a.json else resume(vs) if a.resume else ecran(vs, aujourd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
