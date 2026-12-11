"""`solo infra scan` — ce que les projets de l'utilisateur déclarent, en lecture seule (C-036, règle 7, 09/12/2026).

L'utilisateur fondateur : « quand un utilisateur a des projets déjà existants […] qu'il ajoute solo. Comment Solo peut
tout de suite créer son infra en allant analyser les projets déjà existants, en faisant un scan […] de dire voilà ce
que j'ai vu […] avec le moins de friction possible ». Premier essai dans un assistant créé à partir de solo : la
plupart des projets portaient déjà une déclaration (`INFRA.md`) ; le titulaire d'un compte n'y était presque jamais.

Seulement les dossiers qu'il a désignés. Rien n'est écrit, nulle part. Un `INFRA.md` au gabarit du Product Builder IA (obligatoire
dès P1 depuis le 10/12/2026) a sa table « Comptes » lue telle quelle — aucun secret n'y est admis, et une case qui en
a l'air est masquée ; sa table « Clés » n'est pas rendue. Aucune autre valeur n'est lue : d'un fichier d'exemple
de variables (`.env.example`), seuls les NOMS sont pris ; tout autre fichier `.env` est nommé, jamais ouvert. Aucune
liste de services codée : le scan rend des faits (les déclarations trouvées, les noms de variables par préfixe, les
noms à la racine, l'hôte du dépôt), et c'est l'assistant qui lit les déclarations et propose les lignes du registre,
en un seul écran, avant le oui de l'utilisateur.

  solo infra scan <dossier> [<dossier> …]   les dossiers désignés
  solo infra scan                           ceux du registre (`dossiers`), et les déclarations qui ont changé depuis
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import infra
import instance

DECLARATION = re.compile(r"(infra|runbook|handover)[\w.-]*\.md", re.I)   # à la racine du projet, ou dans docs/
EXEMPLE = re.compile(r"\.env[\w.-]*(example|sample|template|dist)[\w.-]*|(example|sample|template)[\w.-]*\.env", re.I)
VARIABLE = re.compile(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]{1,60})\s*=", re.M)
BRUIT = {"node_modules", ".git", ".next", ".turbo", "dist", "build", "out", ".venv", "venv", "__pycache__", ".DS_Store",
         "coverage", ".cache", ".idea", ".vscode"}
PROSE = {".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".lock", ".log"}   # ni config ni service
DOSSIERS_MAX, NOMS_MAX, TAILLE_MAX = 40, 30, 256_000
# La table « Comptes » du gabarit d'`INFRA.md` du Product Builder IA (obligatoire dès P1, en-têtes fixes, 10/12/2026), colonne par
# colonne vers le champ du registre : elle se lit sans interpréter. `❓` est un trou, `—` une case sans objet.
COMPTES = (("service", "Service"), ("sert_a", "Rôle"), ("compte", "Identifiant"), ("titulaire", "Titulaire"),
           ("offre", "Offre"), ("contrat_donnees", "DPA"), ("region", "Région"))


def _dans(f: Path, dossier: Path) -> bool:
    """Un lien qui sort du dossier désigné n'est jamais suivi."""
    try:
        return f.resolve().is_relative_to(dossier)
    except OSError:
        return False


def _depot(dossier: Path) -> str:
    """L'hôte et le propriétaire du dépôt (`github.com/moi`), sans l'identité ni le jeton qu'une adresse peut porter."""
    f = dossier / ".git/config"
    if not f.is_file() or not _dans(f, dossier) or f.stat().st_size > TAILLE_MAX:
        return ""
    m = re.search(r"^\s*url\s*=\s*(\S+)", f.read_text(encoding="utf-8", errors="replace"), re.M)
    if not m:
        return ""
    u = re.sub(r"^[a-z+]+://", "", m.group(1)).split("@")[-1].replace(":", "/")
    return "/".join(u.split("/")[:2])


def voir(dossier: Path, registre: dict) -> dict:
    """Un projet, tel qu'il se déclare. Lève `infra.Refus` si le dossier n'existe pas."""
    d = dossier.expanduser()
    if not d.is_dir():
        raise infra.Refus(f"{dossier} : un dossier qui existe (ceux qu'il a désignés, et seulement eux)")
    d = d.resolve()
    racine = sorted(x for x in d.iterdir() if x.name not in BRUIT)
    docs = sorted((d / "docs").iterdir()) if (d / "docs").is_dir() and _dans(d / "docs", d) else []
    declarations = [{"fichier": str(f.relative_to(d)), "modifie_le": date.fromtimestamp(f.stat().st_mtime).isoformat(),
                     **(comptes_normes(f) if f.name.lower() == "infra.md" else {})}
                    for f in [*racine, *docs] if f.is_file() and DECLARATION.fullmatch(f.name) and _dans(f, d)]
    noms: set[str] = set()
    fermes = []
    for f in racine:
        if not f.is_file() or not f.name.startswith(".env") and not f.name.endswith(".env"):
            continue
        if EXEMPLE.fullmatch(f.name) and _dans(f, d) and f.stat().st_size <= TAILLE_MAX:
            noms |= set(VARIABLE.findall(f.read_text(encoding="utf-8", errors="replace")))
        else:
            fermes.append(f.name)                            # peut porter des valeurs : nommé, jamais ouvert
    prefixes: dict[str, int] = {}
    for n in sorted(noms):
        k = n.removeprefix("NEXT_PUBLIC_").removeprefix("VITE_").removeprefix("PUBLIC_").split("_")[0]
        prefixes[k] = prefixes.get(k, 0) + 1
    connus = [c for c, v in registre["comptes"].items()
              if any(infra.plat(p.get("projet")) == infra.plat(d.name)
                     or str(p.get("source") or "").replace("~", str(Path.home())).startswith(str(d)) for p in v.get("projets") or [])]
    return {"dossier": str(dossier), "nom": d.name, "declarations": declarations, "variables": prefixes,
            "jamais_ouverts": fermes, "depot": _depot(d), "a_la_racine": [x.name + ("/" if x.is_dir() else "") for x in racine
                            if x.is_dir() or x.suffix.lower() not in PROSE][:NOMS_MAX],
            "au_registre": connus}


def _cellules(ligne: str) -> list[str]:
    return [c.strip() for c in ligne.strip().strip("|").split("|")]


def comptes_normes(f: Path) -> dict:
    """La table « ## Comptes » d'un `INFRA.md` au gabarit du Product Builder IA, lue telle quelle : une ligne par compte, ses trous
    (`❓`) nommés. Une case qui ressemble à une clé n'est jamais rendue. Sans cette table à ses en-têtes exacts :
    `forme: libre` — l'assistant la lit lui-même, comme avant."""
    if f.stat().st_size > TAILLE_MAX:
        return {"forme": "libre"}
    lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        i = next(k for k, l in enumerate(lignes) if l.strip().lower() == "## comptes")
        j = next(k for k in range(i + 1, len(lignes)) if lignes[k].strip().startswith("|"))
    except StopIteration:
        return {"forme": "libre"}
    if _cellules(lignes[j]) != [titre for _, titre in COMPTES]:
        return {"forme": "libre"}
    comptes, masques = [], 0
    for l in lignes[j + 2:]:
        if not l.strip().startswith("|"):
            break
        cases = (_cellules(l) + [""] * len(COMPTES))[:len(COMPTES)]
        ligne, trous = {}, []
        for (champ, _), v in zip(COMPTES, cases):
            if infra.SECRET.search(v):
                ligne[champ], masques = "(masqué : ressemble à une clé)", masques + 1
            elif v in ("❓", "?", ""):
                trous.append(champ)
            elif v not in ("—", "-", "N/A"):
                ligne[champ] = v
        if ligne.get("service"):
            comptes.append({**ligne, "trous": trous})
    return {"forme": "normee", "comptes": comptes, **({"masques": masques} if masques else {})}


def changees(registre: dict) -> list[dict]:
    """La resynchronisation se fait par lecture : une déclaration modifiée après le relevé d'un compte est à relire."""
    out = []
    for ident, c in registre["comptes"].items():
        for p in c.get("projets") or []:
            f = Path(str(p.get("source") or "")).expanduser()
            try:
                modif = date.fromtimestamp(f.stat().st_mtime).isoformat() if p.get("source") and f.is_file() else None
            except OSError:
                modif = None
            if modif and modif > str(c.get("vu_le") or ""):
                out.append({"compte": ident, "projet": p["projet"], "source": p["source"], "modifie_le": modif, "vu_le": c.get("vu_le")})
    return out


def ecran(vus: list[dict], relire: list[dict]) -> str:
    o = [f"🔎 CE QUE J'AI VU — {len(vus)} dossier(s), en lecture seule : rien n'est écrit, aucune valeur n'est lue"]
    for v in vus:
        o.append(f"\n{v['nom']}  ({v['dossier']})")
        o.append("  déclarations : " + (" · ".join(f"{x['fichier']} (modifiée le {x['modifie_le']})" for x in v["declarations"])
                                        or "aucune — ses services se demandent, ou se lisent dans ce qui suit"))
        for x in v["declarations"]:
            if x.get("forme") == "libre":
                o.append(f"  {x['fichier']} : d'avant le gabarit du Product Builder IA (pas de table « Comptes ») — à lire toi-même")
            elif x.get("forme") == "normee":
                o.append(f"  {x['fichier']}, table « Comptes » lue telle quelle — {len(x['comptes'])} compte(s)"
                         + (f", {x['masques']} case(s) masquée(s) : elles ressemblent à une clé" if x.get("masques") else "") + " :")
                for c in x["comptes"]:
                    faits = " · ".join(f"{t.lower()} {c[k]}" for k, t in COMPTES[1:] if c.get(k))
                    o.append(f"    · {c['service']}" + (f" — {faits}" if faits else "")
                             + (f"  ❓ {', '.join(dict(COMPTES)[k].lower() for k in c['trous'])}" if c["trous"] else ""))
        if v["variables"]:
            o.append("  noms de variables, par préfixe (un indice de service, jamais une valeur) : "
                     + " · ".join(f"{k} ({n})" for k, n in v["variables"].items()))
        if v["jamais_ouverts"]:
            o.append("  jamais ouverts (ils peuvent porter des valeurs) : " + " · ".join(v["jamais_ouverts"]))
        if v["depot"]:
            o.append(f"  dépôt : {v['depot']}")
        o.append("  à la racine, hors textes et images (les noms seuls) : " + (" · ".join(v["a_la_racine"]) or "rien"))
        o.append("  déjà au registre : " + (" · ".join(v["au_registre"]) or "rien"))
    o += [f"\n🔁 à relire : {x['source']} a changé le {x['modifie_le']}, après le relevé du compte « {x['compte']} » "
          f"({x['vu_le']})" for x in relire]
    o.append("\n→ une table « Comptes » lue ci-dessus se reprend telle quelle (ses ❓ sont les trous) ; lis toi-même les autres "
             "déclarations, puis rends-lui UN écran, projet par projet : chaque service avec ce qui "
             "est certain et ce qui est un trou ; les trous en questions fermées, groupées, posées une fois (le titulaire "
             f"d'un compte n'est presque jamais écrit dans un projet). Rien ne s'écrit avant son oui (`{instance.cli()} "
             "infra --dit`) ; chaque ligne pointe vers la déclaration du projet (`source`), sans la recopier.")
    return "\n".join(o)


def geste(racine: Path, dossiers: list[str], aujourd: date, en_json: bool) -> int:
    r = infra.lire(racine)
    cibles = dossiers or r.get("dossiers") or []
    if not cibles:
        raise infra.Refus("scan <dossier> … : les dossiers de projets qu'il a désignés (demande-lui d'abord : « as-tu des "
                          "projets en cours dont je dois être au courant ? »)")
    if len(cibles) > DOSSIERS_MAX:
        raise infra.Refus(f"scan : {DOSSIERS_MAX} dossiers au plus à la fois")
    vus = [voir(Path(x), r) for x in cibles]
    relire = changees(r)
    print(json.dumps({"date": aujourd.isoformat(), "vus": vus, "a_relire": relire}, ensure_ascii=False, indent=1)
          if en_json else ecran(vus, relire))
    return 0
