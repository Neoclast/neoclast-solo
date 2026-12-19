"""Le gabarit `CLAUDE.md` / `AGENTS.md` d'une instance (sécurisation du lot 2 de la boussole, L1, 29/11/2026).

À la création, `init` le rend une fois. Avant ce module, une instance existante n'en recevait plus rien : ni « la
boussole d'abord » (lot 1), ni « ça me ressemble », ni « une échéance dite en une phrase » (lot 2). Désormais
`solo init <instance> --maj-reglages` ajoute les blocs du gabarit qui lui manquent :

- un bloc = une ligne `- **titre**` et ses lignes de suite indentées ; on compare sur le titre RENDU (avec le prénom) ;
- un bloc manquant s'ajoute à la fin de sa section, le reste du fichier est gardé à l'octet près ; un bloc que
  l'utilisateur a réécrit sous le même titre reste tel quel ;
- un bloc qu'il a supprimé exprès ne revient pas (décision du 29/11) : le registre
  `config/regles-posees.yml` retient les titres déjà posés une fois ; un titre inscrit mais absent n'est plus réinjecté ;
- un bloc dont la section n'existe pas dans le fichier (consignes réécrites à la main, 30/11/2026) se pose dans une
  section de repli `## Règles de solo`, créée une fois en fin de fichier ; le plan le dit, ligne `règle` ;
- un bloc dont une valeur manque n'est pas écrit ; le plan le dit aussi ;
- le registre ne retient que les titres réellement présents : un bloc jamais posé n'y est pas inscrit (sinon il ne
  viendrait plus jamais) ;
- un bloc présent, resté mot pour mot à un texte que le moteur a posé avant (`templates/regles-anterieures.yml`), est
  remplacé par le texte d'aujourd'hui : personne ne l'a réécrit, c'est le moteur qui a changé (S23, 30/11/2026 — sans
  ça, une consigne corrigée n'atteignait aucune instance existante). Réécrit par l'utilisateur : gardé tel quel.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

REGISTRE = "config/regles-posees.yml"
ANTERIEURES = "templates/regles-anterieures.yml"   # les textes que le moteur a posés avant, par document et titre
DOCS = ("CLAUDE.md", "AGENTS.md")
TITRE = re.compile(r"^- \*\*(.+?)\*\*")
REPLI = "Règles de solo"
REPLI_TETE = (f"## {REPLI}\n\n> Les règles de solo que tes consignes n'avaient pas encore. Garde, réécris ou retire chacune : "
              "une règle retirée ne revient pas.\n")


class Note(str):
    """Une ligne du plan sur une règle des consignes (posée en repli, ou non posée) : ni dérive, ni fichier gardé."""



def meme(chemin: Path, op: tuple) -> bool:
    """Ce qui est déjà là est ce que le moteur poserait : le lien vers la même cible, ou le fichier mot pour mot (C-080 C :
    un lien vers le moteur, identique, était dit « autre contenu »)."""
    try:
        if op[0] == "lien":
            return chemin.resolve() == Path(op[2]).resolve()
        return op[0] == "fichier" and chemin.is_file() and chemin.read_text(encoding="utf-8") == op[2]
    except (OSError, UnicodeDecodeError):
        return False


def ligne_plan(g: str) -> str:
    """La ligne du plan `--maj-reglages` pour un élément gardé : une règle des consignes, ou un fichier de l'instance."""
    if isinstance(g, Note):
        return f"règle     {g}"
    return f"gardé     {g} (déjà là, autre contenu : gardé ; à toi → `perso inscrire`, sinon `doctor` le signale comme dérive)"


MODULES = re.compile(r"(?m)^Modules actifs : [^\n]*?\. Commande")


class _Absente(dict):
    def __missing__(self, cle):
        return f"\x00{cle}\x00"                        # une valeur absente se voit : le bloc qui la porte n'est pas posé


def docs(outil: str) -> list[str]:
    """Les documents de règles de l'instance selon son harnais : CLAUDE.md (Claude Code), AGENTS.md (Codex)."""
    import codex
    return [d for d, avec in zip(DOCS, (codex.avec_claude, codex.avec_codex)) if avec(outil)]


def valeurs(inst: dict) -> dict:
    """Les valeurs du gabarit que `config/instance.yml` porte ; une absente retient les blocs qui la citent."""
    p = inst.get("protagoniste") or {}
    import instance                                    # 01/12 : le défaut que tout le moteur prend déjà
    dossier = p.get("dossier") or (instance.dossier_par_defaut(str(p["prenom"])) if p.get("prenom") else None)
    return {k: v for k, v in (("assistant", inst.get("assistant")), ("prenom", p.get("prenom")), ("cli", inst.get("cli")),
                              ("dossier", dossier)) if v}


def rendre(moteur: Path, doc: str, valeurs: dict) -> str:
    return (moteur / "templates" / doc).read_text(encoding="utf-8").format_map(_Absente(valeurs))


def modules_actifs(texte: str, actifs: list[str]) -> str:
    """La ligne « Modules actifs » suit les modules de l'instance (20/11/2026)."""
    return MODULES.sub(f"Modules actifs : {', '.join(actifs)}. Commande", texte, count=1)


def blocs(texte: str) -> list[tuple[str, str, str]]:
    """(section, titre, bloc) dans l'ordre du texte. La section est le titre `## …` qui précède."""
    out, section, courant = [], "", None
    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            section, courant = ligne[3:].strip(), None
        elif (m := TITRE.match(ligne)):
            courant = [section, m.group(1).strip(), ligne]
            out.append(courant)
        elif courant is not None and ligne.startswith((" ", "\t")) and ligne.strip():
            courant[2] += "\n" + ligne
        else:
            courant = None
    return [tuple(b) for b in out]


def fusionner(texte: str, ajouts: list[tuple[str, str, str]]) -> tuple[str, list[str]]:
    """Ajoute chaque bloc à la fin de sa section ; faute de section, à la fin de la section de repli `Règles de solo`
    (créée au besoin). Rend (texte, titres posés en repli, avec leur section d'origine)."""
    lignes, replis = texte.split("\n"), []
    for section, titre, bloc in ajouts:
        debut = next((i for i, l in enumerate(lignes) if l.startswith("## ") and l[3:].strip() == section), None)
        if debut is None:
            debut = next((i for i, l in enumerate(lignes) if l.startswith("## ") and l[3:].strip() == REPLI), None)
            if debut is None:
                while lignes and not lignes[-1].strip():
                    lignes.pop()
                debut = len(lignes) + 1
                lignes += [""] + REPLI_TETE.split("\n")
            replis.append(f"{titre} → « {REPLI} » (ta section « {section} » n'existe pas)")
        fin = next((i for i in range(debut + 1, len(lignes)) if lignes[i].startswith(("## ", "# "))), len(lignes))
        while fin > debut + 1 and not lignes[fin - 1].strip():
            fin -= 1
        lignes[fin:fin] = bloc.split("\n")
    return "\n".join(lignes), replis


def registre(cible: Path) -> dict | None:
    p = cible / REGISTRE
    if not p.is_file():
        return None
    x = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return x if isinstance(x, dict) else {}


def texte_registre(poses: dict[str, list[str]]) -> str:
    return ("# Les règles du gabarit déjà posées une fois dans CLAUDE.md / AGENTS.md. Écrit par solo : une règle que tu\n"
            "# supprimes de ton fichier ne revient pas à la mise à jour tant que son titre est ici.\n"
            + yaml.safe_dump({d: sorted(set(t)) for d, t in poses.items()}, allow_unicode=True, sort_keys=True))


def registres_neufs(fichier, poses: dict[str, list[str]]) -> None:
    """À la création : le registre des règles, et celui des notes de version — une instance neuve n'a rien à migrer,
    les notes que son moteur livre déjà sont jouées d'office (v0.1.10)."""
    import notes_version
    fichier(REGISTRE, texte_registre(poses))
    fichier(notes_version.REGISTRE, notes_version.texte([v for v, _ in notes_version.notes()]))


def anterieures(moteur: Path, doc: str, valeurs: dict) -> dict[str, set[str]]:
    """{titre rendu: textes rendus que le moteur a posés avant pour ce bloc}. Une version qui cite une valeur absente
    ne compte pas : elle n'a jamais pu être posée telle quelle."""
    f = moteur / ANTERIEURES
    brut = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    out: dict[str, set[str]] = {}
    for titre, textes in ((brut.get(doc) or {}).items() if isinstance(brut, dict) else []):
        rendus = {x.format_map(_Absente(valeurs)) for x in (textes or []) if isinstance(x, str)}
        out[str(titre).format_map(_Absente(valeurs))] = {r for r in rendus if "\x00" not in r}
    return out


def perimes(instance_texte: str, gabarit_texte: str, anciens: dict[str, set[str]]) -> list[tuple[str, str, str]]:
    """(titre, bloc de l'instance, bloc d'aujourd'hui) pour chaque bloc resté au texte d'une version passée du moteur."""
    neufs = {t: b for _, t, b in blocs(gabarit_texte) if "\x00" not in b}
    return [(t, b, neufs[t]) for _, t, b in blocs(instance_texte)
            if t in neufs and b != neufs[t] and b in anciens.get(t, ())]


def manquants(instance_texte: str, gabarit_texte: str, deja: set[str] | None) -> tuple[list, list[str]]:
    """Les blocs du gabarit absents de l'instance (par titre) et jamais posés ; et ceux qu'une valeur absente retient."""
    presents = {t for _, t, _ in blocs(instance_texte)}
    ajouts, gardes = [], []
    for section, titre, bloc in blocs(gabarit_texte):
        if titre in presents or (deja is not None and titre in deja):
            continue
        if "\x00" in bloc:
            cles = sorted(set(re.findall(r"\x00(\w+)\x00", bloc)))
            gardes.append(f"{titre.replace(chr(0), '')} (valeur absente de config/instance.yml : {', '.join(cles)})")
            continue
        ajouts.append((section, titre, bloc))
    return ajouts, gardes


def ops_regles(cible: Path, moteur: Path, valeurs: dict, docs: list[str], ops: list[tuple], gardes: list[str]) -> None:
    """--maj-reglages : complète `ops` (une seule opération par document, posée sur le texte qu'une autre opération
    aurait déjà préparé, comme la ligne des modules) et `gardes`. Pose ou met à jour le registre."""
    reg = registre(cible)
    poses = {d: list((reg or {}).get(d) or []) for d in DOCS if d in docs or (reg or {}).get(d)}
    change = reg is None
    for doc in docs:
        f = cible / doc
        if not f.is_file() or f.is_symlink():
            continue
        prevu = next((i for i, o in enumerate(ops) if o[:2] == ("remplacer", doc)), None)
        texte = avant = ops[prevu][2] if prevu is not None else f.read_text(encoding="utf-8")
        gab = rendre(moteur, doc, valeurs)
        for titre, ancien, nouveau in perimes(texte, gab, anterieures(moteur, doc, valeurs)):
            texte = texte.replace(ancien, nouveau, 1)
            gardes.append(Note(f"{doc} : mise à jour — {titre} (le texte du moteur a changé, le tien n'avait pas bougé)"))
        ajouts, retenus = manquants(texte, gab, set(poses.get(doc, [])) if reg is not None else None)
        neuf, replis = fusionner(texte, ajouts)
        gardes += [Note(f"{doc} : {g}") for g in replis]
        gardes += [Note(f"{doc} : non posée — {g}") for g in retenus]
        presents = {t for _, t, _ in blocs(neuf)}
        titres = [t for _, t, b in blocs(gab) if "\x00" not in b and t in presents]
        if set(titres) - set(poses.get(doc, [])):
            poses[doc] = sorted(set(poses.get(doc, [])) | set(titres))
            change = True
        if neuf != avant:
            if prevu is not None:
                ops[prevu] = ("remplacer", doc, neuf)
            else:
                ops.append(("remplacer", doc, neuf))
    if change and poses:
        ops.append(("remplacer" if reg is not None else "fichier", REGISTRE, texte_registre(poses)))


def absentes(cible: Path, moteur: Path, valeurs: dict, docs: list[str]) -> int:
    """Le nombre de règles du gabarit absentes des consignes et jamais posées, ou restées au texte d'une version passée
    du moteur (lecture seule, pour `doctor`)."""
    reg = registre(cible)
    n = 0
    for doc in docs:
        f = cible / doc
        if f.is_file() and not f.is_symlink():
            texte, gab = f.read_text(encoding="utf-8"), rendre(moteur, doc, valeurs)
            ajouts, _ = manquants(texte, gab, set((reg or {}).get(doc) or []) if reg is not None else None)
            n += len(ajouts) + len(perimes(texte, gab, anterieures(moteur, doc, valeurs)))
    return n
