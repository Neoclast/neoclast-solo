#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Les liens d'un assistant vers son moteur, réalignés seuls au démarrage (07/12/2026, demande du fondateur : « qu'à
chaque fois qu'une nouvelle version a été mise en place, il me soit quasiment obligatoire de faire un update en priorité
absolue pour tout mettre à jour »).

Le cas réel : le moteur a renommé deux commandes ; les liens de l'assistant vers les anciens noms pointaient dans le
vide, la porte du matin était cassée, et rien ne le disait. La mise à jour manuelle (`init --maj-reglages`) savait déjà
retirer un lien mort et poser le nouveau : personne ne la lançait. Désormais, au démarrage d'une session
(`premier_contact`, bloc SessionStart) :

- ce qui est mécanique et sans risque se fait seul et se dit en une ligne : un lien mort vers le moteur part, un lien
  manquant vers une commande, un agent, un skill ou un script du moteur se pose. Jamais un fichier de l'utilisateur :
  on ne retire qu'un lien qui pointe dans le vide du moteur, on ne pose que là où rien n'existe ;
- un pointeur Codex GÉNÉRÉ d'une commande que le moteur ne porte plus part aussi (10/12, `codex.orphelins`), jamais un
  fichier de la zone personnelle ni un texte sans la marque ; un ancien nom de la table `remplace:` de `modules.yml` se
  dit avec son nouveau nom (« /courrier → /inbox ») ;
- un ancien nom de cette table encore CITÉ dans ses textes (`` `/courrier` `` dans ses consignes, ses discours, sa
  boussole) se dit avec son héritière et les fichiers (12/12, C-048) ; jamais réécrit : un texte demande son oui ;
- ce qui demande un jugement (les règles de ses consignes, ses réglages) n'est pas touché : la ligne
  « 🔄 MISE À JOUR EN ATTENTE » le signale, et `/update-assistant` le traite avec lui.

    solo alignement                 ce que le démarrage ferait, sans rien écrire
    solo alignement demarrage       le réalignement lui-même, sans l'accueil (après un /clear, une reprise ; par `check`)
    solo alignement regles          le nombre de règles du moteur absentes de ses consignes (pour `doctor`)

Ne bloque jamais une session : toute erreur rend le démarrage muet.
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MOTEUR = Path(__file__).resolve().parents[1]
SURS = (".claude/commands/", ".claude/agents/", ".claude/skills/", ".agents/skills/", "scripts/")


def morts(racine: Path, moteur: Path = MOTEUR) -> list[str]:
    """Les liens de l'instance qui pointent dans le moteur vers un fichier qui n'existe plus (commande renommée ou
    retirée). Lecture seule, sans dépendance : `doctor` s'en sert aussi."""
    bases = {str(moteur), str(moteur.resolve())}
    out = []
    for d in SURS:
        dossier = racine / d
        if dossier.is_symlink() or not dossier.is_dir():
            continue
        for e in sorted(dossier.iterdir()):
            if not e.is_symlink() or e.exists():
                continue
            direct = os.path.normpath(os.path.join(str(e.parent), os.readlink(e)))
            if any(direct == b or direct.startswith(b + os.sep) for b in bases):
                out.append(f"{d}{e.name}")
    return out


def plan(racine: Path) -> tuple[list[tuple], list[tuple]]:
    """(les liens à poser seuls, ce qui attend l'utilisateur) : le plan de `init --maj-reglages`, partagé en deux."""
    import init
    ops, _ = init.plan_maj_reglages(racine)
    surs = [op for op in ops if op[1].startswith(SURS)
            and (op[0] == "retirer" or (op[0] == "lien" and Path(op[2]).exists())
                 # le pointeur Codex d'une commande du moteur : un fichier généré, posé seulement là où rien n'existe
                 or (op[0] == "fichier" and op[1].startswith(".agents/skills/") and not (racine / op[1]).exists()))]
    return surs, [op for op in ops if op not in surs]


def realigner(racine: Path, ecrire: bool = True) -> tuple[list[str], list[str], int]:
    """(liens retirés, liens posés, nombre d'opérations qui attendent). Les liens morts partent d'abord : le plan voit
    alors la place libre et pose le lien d'aujourd'hui dans le même passage."""
    import init
    retires = []
    if ecrire:
        heriter(racine)
    for rel in morts(racine):
        try:
            if ecrire:
                (racine / rel).unlink()
            retires.append(rel)
        except OSError:
            pass
    surs, reste = plan(racine)
    retires += [op[1] for op in surs if op[0] == "retirer" and op[1] not in retires]
    if ecrire and surs:
        init.appliquer_ajout(surs, racine)
    if ecrire and any(op[0] == "retirer" for op in surs):    # 21/12 : une commande devenue skill sous le même nom — son
        suite, reste = plan(racine)                          # pointeur Codex part, le lien du skill se pose dans le même
        if suite:                                            # passage (sinon une session entière sans `$inbox`)
            init.appliquer_ajout(suite, racine)
            surs = [*surs, *suite]
    import notes_version                               # une note de version pas encore jouée attend aussi (v0.1.10)
    return retires, [op[1] for op in surs if op[0] in ("lien", "fichier")], len(reste) + len(notes_version.a_jouer(racine))


def _nom(rel: str) -> str:
    p = Path(rel)
    if rel.startswith(".claude/commands/"):
        return f"/{p.stem}"
    if rel.startswith(".agents/skills/"):
        return f"${p.parent.name if p.name == 'SKILL.md' else p.name} (Codex)"
    return f"skill {p.name}" if "/skills/" in rel else f"agent {p.stem}" if "/agents/" in rel else rel


def remplace(moteur: Path = MOTEUR) -> dict[str, str]:
    """La table `remplace:` de `modules.yml` (10/12/2026) : ancien nom d'une commande → la commande qui fait son travail
    aujourd'hui, avec son mode (« inbox tout ») : le démarrage dit la porte exacte. Le seul registre de « qu'est devenue
    cette commande » (lu aussi par `tests/test_plafond.py`, qui compare le premier mot)."""
    import yaml
    t = yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8")) or {}
    # 21/12 : un skill renommé se dit comme une commande renommée (il se tape aussi avec « / »)
    return {str(k): str(v) for k, v in ((t.get("skills_renommes") or {}) | (t.get("remplace") or {})).items()}


def heriter(racine: Path, moteur: Path = MOTEUR, ecrire: bool = True) -> list[str]:
    """Un skill natif devenu module (`modules.yml` § herite, 21/12/2026) : l'instance qui portait ce skill reçoit le
    module dans sa ligne `modules:`, une fois. Rien ne se retire chez quelqu'un qui s'en servait. Rend les modules
    ajoutés. À jouer AVANT le retrait des liens morts : c'est le lien de l'ancien skill qui dit qu'elle l'avait."""
    import yaml
    try:
        t = yaml.safe_load((moteur / "modules.yml").read_text(encoding="utf-8")) or {}
        f = racine / "config/instance.yml"
        texte = f.read_text(encoding="utf-8")
        m = re.search(r"(?m)^modules:[ \t]*(.*)$", texte)
    except (OSError, yaml.YAMLError):
        return []
    if not m:
        return []
    actifs = [x.strip() for x in m.group(1).split(",") if x.strip()]
    plus = [mod for ancien, mod in (t.get("herite") or {}).items()
            if mod in (t.get("modules") or {}) and mod not in actifs
            and any(os.path.lexists(racine / d / ancien) for d in (".claude/skills", ".agents/skills"))]
    plus = list(dict.fromkeys(plus))
    if plus and ecrire:
        import tracking
        tracking.atomic_write(f, texte[:m.start()] + "modules: " + ", ".join(actifs + plus) + texte[m.end():])
    return plus



# Les textes de l'instance où chercher un ancien nom cité : ses fichiers à elle, jamais un lien vers le moteur, une vue
# générée (`suivi/`, `_vues/`) ni une archive. Borné : le démarrage ne ralentit jamais pour un texte.
HORS = {".git", ".venv", "node_modules", "suivi", "_vues", "_archive", "archives", "socle", "socle_commun", "scripts"}
TEXTES = (".md", ".yml", ".yaml", ".txt")
CITE = re.compile(r"`/([a-z][a-z0-9-]*)(?=[\s`])")
# Une mention HISTORIQUE ne relance pas (C-054, 16/12/2026 : 277 mentions sur 285 l'étaient, le rappel revenait à chaque
# session) : un fichier daté (AAAA-MM-JJ dans son chemin) ou du journal ; une ligne qui nomme aussi l'héritière (« `/courrier`
# → `/inbox` ») ; un chemin que l'instance déclare historique dans `config/liens.yml` (`historiques: [docs/migration/]`).
DATE = re.compile(r"\d{4}-\d{2}-\d{2}|(?<![0-9A-Za-z])20\d{6}(?![0-9A-Za-z])")   # C-067 : aussi AAAAMMJJ (`20261124_…`)
# C-067 (17/12) : une LIGNE qui porte une date (« 20/10 », « 2026-10-20 ») ou une marque d'histoire est de l'histoire, même
# dans un fichier vivant ; et l'héritière se cherche dans le paragraphe (une phrase coupée la met sur la ligne d'avant).
LIGNE_DATEE = re.compile(r"(?<![\d/])\d{1,2}/\d{1,2}(?:/\d{2,4})?(?![\d/])|\d{4}-\d{2}-\d{2}")
MARQUE = re.compile(r"(?<![\w-])ex-|n['’]est plus|\banci?en(?:ne)?s?\b", re.I)


def historiques(racine: Path, cle: str = "historiques") -> tuple[str, ...]:
    import yaml
    f = racine / "config/liens.yml"
    try:
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {} if f.is_file() else {}
    except (OSError, yaml.YAMLError):
        return ()
    return tuple(str(x).strip("/") for x in (d.get(cle) or []) if str(x).strip("/")) if isinstance(d, dict) else ()


def poser_histoire(racine: Path, nom: str) -> str:
    """C-067 point 4 (17/12) : « c'est de l'histoire », dit une fois pour un ancien nom — `histoire: [nom]` dans
    `config/liens.yml`, ajouté sans réécrire le reste du fichier ; le rappel ne revient plus pour ce nom."""
    nom = nom.strip().lstrip("/")
    if not re.fullmatch(r"[a-z][a-z0-9-]*", nom) or nom not in remplace():
        raise ValueError(f"{nom!r} n'est pas un ancien nom de commande (connus : {', '.join(sorted(remplace()))})")
    if nom in historiques(racine, "histoire"):
        return f"✅ /{nom} est déjà de l'histoire : le rappel ne revient pas"
    f = racine / "config/liens.yml"
    texte = f.read_text(encoding="utf-8") if f.is_file() else ""
    m = re.search(r"(?m)^histoire:[ \t]*\[(.*)\][ \t]*$", texte)
    if m:
        texte = texte[:m.start(1)] + ", ".join([x for x in (m.group(1).strip(),) if x] + [nom]) + texte[m.end(1):]
    elif re.search(r"(?m)^histoire:", texte):
        raise ValueError("config/liens.yml : `histoire:` n'est pas une liste sur une ligne — ajoute le nom à la main")
    else:
        texte += ("" if not texte or texte.endswith("\n") else "\n") + f"histoire: [{nom}]\n"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texte, encoding="utf-8")
    return f"✅ /{nom} posé comme de l'histoire (config/liens.yml) : le rappel ne revient plus pour ce nom"


def _historique(rel: str, declares: tuple[str, ...]) -> bool:
    return bool(DATE.search(rel)) or rel.split("/")[0] == "journal" or any(rel == x or rel.startswith(x + "/") for x in declares)


def cites(racine: Path, table: dict[str, str] | None = None, plafond: int = 3000,
          compte: dict[str, int] | None = None) -> dict[str, list[str]]:
    """Ancien nom de la table `remplace:` → les fichiers de l'instance qui le citent encore entre accents graves.
    `compte` reçoit le nombre de mentions vivantes par nom ; un nom posé `histoire:` n'est plus cherché (C-067 p4)."""
    table = remplace() if table is None else table
    table = {k: v for k, v in table.items() if k not in historiques(racine, "histoire")}
    compte = {} if compte is None else compte
    out: dict[str, set[str]] = {}
    vus, declares = 0, historiques(racine)
    for dossier, sous, fichiers in os.walk(racine):
        sous[:] = sorted(x for x in sous if x not in HORS and not os.path.islink(os.path.join(dossier, x)))
        for f in sorted(fichiers):
            p = Path(dossier) / f
            if not f.endswith(TEXTES) or p.is_symlink() or _historique(str(p.relative_to(racine)), declares):
                continue
            vus += 1
            if vus > plafond:
                return {k: sorted(v) for k, v in sorted(out.items())}
            try:
                if p.stat().st_size > 262144:
                    continue
                texte = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for para in re.split(r"\n\s*\n", texte):
                dans_para = set(CITE.findall(para))
                for ligne in para.splitlines():
                    if LIGNE_DATEE.search(ligne) or MARQUE.search(ligne):
                        continue                                   # C-067 : une ligne d'histoire
                    for nom in set(CITE.findall(ligne)) & table.keys():
                        if table[nom].split()[0] not in dans_para:  # le paragraphe qui nomme l'héritière dit le renommage
                            out.setdefault(nom, set()).add(str(p.relative_to(racine)))
                            compte[nom] = compte.get(nom, 0) + 1
    return {k: sorted(v) for k, v in sorted(out.items())}


def message_cites(trouves: dict[str, list[str]], table: dict[str, str] | None = None,
                  compte: dict[str, int] | None = None) -> str:
    if not trouves:
        return ""
    table, compte = remplace() if table is None else table, compte or {}
    quoi = " · ".join(f"/{a} → /{table[a]} ({f'{compte[a]} mention(s) vivante(s) : ' if a in compte else ''}"
                      f"{', '.join(f[:3])}{f' +{len(f) - 3}' if len(f) > 3 else ''})" for a, f in trouves.items())
    return ("📝 ANCIEN NOM CITÉ — ses textes citent encore une commande renommée : " + quoi + ". Dis-le-lui en une "
            "ligne et propose de corriger ces renvois ; ne réécris rien sans son oui. S'il répond « c'est de "
            "l'histoire » : `alignement cites --histoire <nom>`, une fois — le rappel ne revient plus pour ce nom.")


def _cites_dits(racine: Path) -> str:
    compte: dict[str, int] = {}
    return message_cites(cites(racine, compte=compte), compte=compte)


def anciens_noms(racine: Path) -> dict[str, list[str]]:
    """C-058 r6 (17/12/2026) : un ancien nom de SES produits ou projets survit dans ses canevas. Il les déclare une fois
    dans `config/liens.yml` (`anciens_noms: {ancien: nouveau}`) ; le démarrage les cherche dans `canevas/` (le mot
    entier, sans la casse). Ancien nom → les canevas qui le portent encore."""
    import yaml
    f = racine / "config/liens.yml"
    try:
        d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
        table = {str(k): str(v) for k, v in ((d.get("anciens_noms") or {}) if isinstance(d, dict) else {}).items() if str(k).strip()}
    except (OSError, yaml.YAMLError, AttributeError):
        return {}
    out: dict[str, list[str]] = {}
    for p in sorted((racine / "canevas").glob("*.yml")) if table else []:
        try:
            texte = p.read_text(encoding="utf-8") if not p.is_symlink() and p.stat().st_size <= 262144 else ""
        except (OSError, UnicodeDecodeError):
            continue
        for ancien in table:
            if re.search(rf"(?<!\w){re.escape(ancien)}(?!\w)", texte, re.I):
                out.setdefault(ancien, []).append(str(p.relative_to(racine)))
    return out


def message_anciens_noms(trouves: dict[str, list[str]], racine: Path) -> str:
    if not trouves:
        return ""
    import yaml
    table = (yaml.safe_load((racine / "config/liens.yml").read_text(encoding="utf-8")) or {}).get("anciens_noms") or {}
    quoi = " · ".join(f"« {a} » → « {table.get(a)} » ({', '.join(f)})" for a, f in trouves.items())
    return ("📝 ANCIEN NOM DANS UN CANEVAS — " + quoi + ". Dis-le-lui en une ligne et propose de les remplacer ; ne "
            "réécris rien sans son oui (une mention qui raconte l'histoire reste).")


def _cle(rel: str) -> tuple[str, bool]:
    """(nom de la commande, vu sous Codex seulement ?) d'un chemin retiré."""
    p = Path(rel)
    if rel.startswith(".agents/skills/"):
        return (p.parent.name if p.name == "SKILL.md" else p.name), True
    return p.stem, False


def message(retires: list[str], poses: list[str], reste: int, table: dict[str, str] | None = None) -> str:
    lignes = []
    if retires or poses:
        if table is None:
            table = remplace()
        renommes: dict[str, bool] = {}                  # ancien nom → vu sous Codex seulement
        autres = []
        for x in retires:
            n, sous_codex = _cle(x)
            if n in table:
                renommes[n] = renommes.get(n, True) and sous_codex
            else:
                autres.append(x)
        memes = [a for a in renommes if table[a].split()[0] == a]          # 21/12 : devenue un skill sans changer de nom
        renommes = {a: c for a, c in renommes.items() if a not in memes}
        quoi = [("renommé : " + ", ".join(f"${a} → ${table[a]} (Codex)" if c else f"/{a} → /{table[a]}"
                                           for a, c in renommes.items()))] if renommes else []
        quoi += [f"devenu un skill, se tape pareil : {', '.join('/' + a for a in memes)}"] if memes else []
        quoi += [f"retiré du moteur : {', '.join(_nom(x) for x in autres)}"] if autres else []
        dits = {table[a].split()[0] for a in [*renommes, *memes]}       # déjà dit par son renommage : pas redit en « nouveau »
        poses = [x for x in poses if _cle(x)[0] not in dits]
        quoi += [f"nouveau : {', '.join(_nom(x) for x in poses)}"] if poses else []
        lignes.append("🔄 MOTEUR MIS À JOUR — les liens de l'assistant se sont réalignés seuls ; dis-le-lui en une ligne, "
                      "avant toute autre chose : " + " · ".join(quoi) + "."
                      + (" S'il tape encore un ancien nom, fais ce que fait le nouveau et redis-lui le nouveau nom."
                         if renommes else "")
                      + (" Une commande retirée a souvent été renommée : s'il la tape encore, donne-lui le nouveau nom."
                         if autres else ""))
    if reste and (n := fabrique_en_cours()) is not None:
        lignes.append(f"⏳ LA FABRIQUE TRAVAILLE SUR LE MOTEUR — dernier assemblage il y a {n} min : {reste} réglage(s) ou "
                      "règle(s) attendent, mais ne propose pas `/update-assistant` maintenant ; dis-lui qu'on attend la fin "
                      "du travail sur le moteur (C-068 B2). La routine passe.")
    elif reste:
        lignes.append(f"🔄 MISE À JOUR EN ATTENTE — {reste} réglage(s), règle(s) ou note(s) de version du moteur attendent chez "
                      "lui : propose `/update-assistant` en premier, avant la routine du matin (une mise à jour en cours "
                      "passe avant le reste). « Plus tard » est une réponse : tu le rediras à la prochaine session.")
    return "\n".join(lignes)


def _deux_sources(racine: Path) -> str:
    import criteres
    return criteres.deux_sources(racine)


def fabrique_en_cours(moteur: Path = MOTEUR, fenetre_min: int | None = None) -> int | None:
    """Minutes depuis le dernier assemblage du moteur, s'il date de moins de `fenetre_min` (trace `_sortie/.fabrique-<p>`
    posée par assembler.sh à côté du moteur) ; None pour un moteur publié, ou un assemblage ancien."""
    try:
        fenetre_min = int(os.environ.get("SOLO_FABRIQUE_MIN", "120")) if fenetre_min is None else fenetre_min
        t = int((moteur.parent / f".fabrique-{moteur.name}").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    n = max(0, int((time.time() - t) // 60))
    return n if n < fenetre_min else None


def demarrage(racine: Path) -> str:
    """Le texte à rendre au démarrage ("" quand tout est aligné, ou sur la moindre erreur)."""
    textes = []
    for f in (lambda: message(*realigner(racine)), lambda: _cites_dits(racine),
              lambda: message_anciens_noms(anciens_noms(racine), racine),
              lambda: _deux_sources(racine),                                  # C-069 G : une seule source par chiffre
              lambda: __import__("facon").demarrage(racine)):                 # 21/12 : ses façons se lisent avant le natif
        try:
            textes.append(f())
        except Exception:                               # un démarrage de session ne casse jamais pour un réalignement
            pass
    return "\n".join(t for t in textes if t)


def main(argv: list[str]) -> int:
    import instance
    racine = instance.racine().resolve()
    if argv[:1] == ["demarrage"]:                       # 09/12 : une session ouverte par /clear ne joue aucun « startup »
        if (t := demarrage(racine)):
            print(t)
        return 0
    if argv[:1] == ["cites"]:                           # C-068 B4 (17/12) : sans importer le socle à la main
        if argv[1:2] == ["--histoire"] and len(argv) == 3:   # C-067 p4 : « c'est de l'histoire », posé une fois
            try:
                print(poser_histoire(racine, argv[2]))
            except ValueError as e:
                print(f"⛔ {e}")
                return 1
            return 0
        n: dict[str, int] = {}
        c = cites(racine, compte=n)
        print("\n".join(f"- `{ancien}` : {n[ancien]} mention(s) vivante(s), {len(fs)} fichier(s) — {', '.join(fs)}"
                        for ancien, fs in sorted(c.items())) or "✅ aucun ancien nom cité dans tes fichiers")
        return 0
    if argv[:1] == ["regles"]:
        import yaml
        import codex
        import gabarit
        inst = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
        print(gabarit.absentes(racine, MOTEUR, gabarit.valeurs(inst), gabarit.docs(codex.outil_de(inst))))
        return 0
    try:
        retires, poses, reste = realigner(racine, ecrire=False)
    except Exception as e:
        print(f"⛔ alignement illisible : {e}")
        return 1
    texte = "\n".join(t for t in (message(retires, poses, reste).replace(
        "se sont réalignés seuls", "se réaligneront seuls au prochain démarrage"), _cites_dits(racine)) if t)
    print(texte or "✅ aligné sur le moteur : rien à faire")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
