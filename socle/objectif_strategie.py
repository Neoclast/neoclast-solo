"""La stratégie d'un OKR, et les trois pages liées : canevas · OKR · stratégie (C-035, lot E du débrief du
09/12/2026).

L'utilisateur fondateur : « pour réussir ces OKR, il faut mettre en place un planning stratégique à propos de la
publication. Donc ces OKR, ils ne valent rien tant que tout ça n'est pas fait » ; « je veux pouvoir naviguer sur ma
page OKR et Canvas qui sont liées ». Constat : la stratégie vivait dans un fichier Markdown du dossier de l'utilisateur,
sa page et la barre commune dans deux scripts personnels — le moteur ne la connaissait pas.

La stratégie reste SON fichier (le moteur ne la réécrit jamais) ; l'OKR en garde le chemin et le lien privé de sa page
à côté du plan (`objectifs/<slug>/strategie.yml`), comme le lien de sa page : la rattacher ne change pas le plan validé
(aucune trajectoire). Sa page se génère avec celle de l'OKR, depuis le fichier, jamais retouchée ; un fil commun relie
les trois pages, chacune par la page voisine en local ou par son lien privé gardé — jamais une autre adresse.

  solo objectif strategie <slug> <chemin du fichier .md dans l'instance>   la rattacher
  solo objectif strategie <slug> https://…                                le lien privé de sa page, une fois publiée
"""
from __future__ import annotations

import re
from datetime import date
from html import escape as h
from pathlib import Path

import frontmatter
import tracking
import yaml
from objectif_plan import Refus

FICHIER = "strategie.yml"                                   # objectifs/<slug>/strategie.yml : {fichier, url, depuis}
URL = re.compile(r"https://[^\s<>\"']{8,300}")
TAILLE_MAX = 256_000
# C-034 (point 1) : le déclencheur est la stratégie, pas l'outil. L'assistant la lit et juge si elle publie (aucun mot-clé
# ici) ; le paquet ne lit rien du module marketing, il le dit seulement au rattachement.
BOUCLE = ("📈 Une stratégie qui publie (posts, articles, lettres, quel que soit le réseau) appelle la boucle de retour : "
          "les chiffres de chaque publication, relevés puis analysés. Si celle-ci publie et que la boucle n'est pas "
          "posée, pose-la dans ce tour avec `/editorial retours` : le rythme (`retours --rythme quotidien|hebdomadaire|demande`), "
          "puis la voie de chaque canal (`--voie <canal>=api|export|navigateur|copie`, dans cet ordre de préférence).")


def rattachee(racine: Path, slug: str) -> dict:
    f = racine / "objectifs" / slug / FICHIER
    try:
        d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    except (OSError, yaml.YAMLError):
        d = {}
    d = d if isinstance(d, dict) else {}
    url = d.get("url") if isinstance(d.get("url"), str) and URL.fullmatch(d["url"]) else ""
    return {"fichier": d.get("fichier") if isinstance(d.get("fichier"), str) else "", "url": url}


def _source(racine: Path, rel: str) -> Path:
    if not rel.endswith(".md"):
        raise Refus("strategie : le chemin d'un fichier Markdown (.md) de ton dossier, ou le lien https:// de sa page")
    try:
        p = tracking.local(racine, rel)
    except tracking.Invalid:
        raise Refus(f"{rel} mène hors de l'instance : une stratégie se lit dans ton dossier, jamais ailleurs") from None
    if not p.is_file() or p.stat().st_size > TAILLE_MAX:
        raise Refus(f"{rel} : un fichier qui existe, de {TAILLE_MAX // 1000} Ko au plus")
    return p


def rattacher(racine: Path, slug: str, cible: str, aujourd: date) -> dict:
    d = rattachee(racine, slug)
    if URL.fullmatch(cible or ""):
        if not d["fichier"]:
            raise Refus("rattache d'abord le fichier de la stratégie (`objectif strategie <slug> <chemin.md>`), puis son lien")
        d["url"] = cible
    else:
        _source(racine, cible or "")
        d = {"fichier": cible, "url": d["url"] if d["fichier"] == cible else ""}
    tracking.atomic_write(racine / "objectifs" / slug / FICHIER,
                          yaml.safe_dump(d | {"depuis": aujourd.isoformat()}, allow_unicode=True))
    return d


def _en_ligne(t: str) -> str:
    t = h(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    return re.sub(r"\[([^\]]+)\]\((https://[^)\s\"<>]+)\)", r'<a href="\2" rel="noopener">\1</a>', t)


def rendre_md(texte: str) -> tuple[str, str]:
    """Le Markdown de la stratégie en HTML échappé : titres, paragraphes, listes, citations, tableaux ; un lien
    seulement en https. Rend (titre, corps)."""
    if texte.startswith("---\n"):                            # un en-tête YAML ne se montre pas (le lecteur du socle)
        try:
            texte = frontmatter.lire_brut(Path("strategie.md"), texte=texte)[1]
        except frontmatter.Illisible:
            pass
    titre, o, liste, table, para = "", [], [], [], []

    def vider():
        if para:
            o.append(f"<p>{_en_ligne(' '.join(para))}</p>")
            para.clear()
        if liste:
            o.append("<ul>" + "".join(f"<li>{_en_ligne(x)}</li>" for x in liste) + "</ul>")
            liste.clear()
        if table:
            rangs = [r for r in table if not re.fullmatch(r"\|?[\s:|-]+\|?", r)]
            cell = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rangs]
            if cell:
                o.append("<table><tr>" + "".join(f"<th>{_en_ligne(c)}</th>" for c in cell[0]) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{_en_ligne(c)}</td>" for c in r) + "</tr>" for r in cell[1:])
                         + "</table>")
            table.clear()
    for l in texte.splitlines():
        if (m := re.match(r"(#{1,4}) (.*)", l)):
            vider()
            if len(m.group(1)) == 1 and not titre:
                titre = m.group(2).strip()
            else:
                n = max(2, len(m.group(1)))                  # le « # » est le titre de la page ; « ## » un sous-titre
                o.append(f"<h{n}>{_en_ligne(m.group(2))}</h{n}>")
        elif l.startswith("|"):
            if para or liste:
                vider()
            table.append(l)
        elif (m := re.match(r"\s*(?:[-*]|\d+\.) (.*)", l)):
            if para or table:
                vider()
            liste.append(m.group(1))
        elif l.startswith(">"):
            vider()
            o.append(f"<blockquote>{_en_ligne(l.lstrip('> '))}</blockquote>")
        elif not l.strip():
            vider()
        elif liste and l.startswith("  "):
            liste[-1] += " " + l.strip()
        else:
            if liste or table:
                vider()
            para.append(l.strip())
    vider()
    return titre, "".join(o)


def fil(racine: Path, slug: str, lien: bool, ici: str, nom_canevas: str) -> str:
    """Le fil commun des trois pages : chacune par la page voisine en local, ou par son lien privé gardé en lien."""
    import objectif_page
    s = rattachee(racine, slug)
    cibles = [("canevas", f"Ton canevas « {nom_canevas} »", objectif_page.vers_le_canevas(racine, lien)),
              ("okr", "Ton OKR", objectif_page.lien_publie(racine, slug) if lien else f"okr-{slug}.html")]
    if s["fichier"]:
        cibles.append(("strategie", "Sa stratégie", s["url"] if lien else f"strategie-{slug}.html"))
    morceaux = []
    for k, texte, adr in cibles:
        if k == ici:
            morceaux.append(f"<b>{h(texte)}</b>")
        elif adr:
            morceaux.append(f'<a href="{h(adr)}">{h(texte)}</a>')
        else:
            morceaux.append(f"<span>{h(texte)} (publie sa page en lien pour y revenir d'un clic)</span>")
    return '<nav class="fil">' + " · ".join(morceaux) + "</nav>"


def page(racine: Path, slug: str, aujourd: date, lien: bool, nom_canevas: str, objectif: str, css: str) -> Path | None:
    """La page de la stratégie, si une stratégie est rattachée : depuis SON fichier, jamais retouchée."""
    s = rattachee(racine, slug)
    if not s["fichier"]:
        return None
    titre, corps = rendre_md(_source(racine, s["fichier"]).read_text(encoding="utf-8"))
    doc = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
           + ("" if lien else "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\">")
           + f'<title>Stratégie — {h(titre or objectif)}</title><style>{css}</style></head><body><main class="page strategie">'
           + fil(racine, slug, lien, "strategie", nom_canevas)
           + f'<header class="tete"><div><p class="origine">La stratégie de ton OKR <b>{h(objectif)}</b></p>'
           f'<h1>{h(titre or "Ta stratégie")}</h1></div></header><section>{corps}</section>'
           f'<p class="doux">Page générée par ton assistant le {aujourd.isoformat()} depuis ton fichier '
           f'<code>{h(s["fichier"])}</code> ; elle se régénère avec la page de l\'OKR, jamais retouchée à la main.</p>'
           '</main></body></html>')
    f = racine / f"_vues/strategie-{slug}{'-lien' if lien else ''}.html"
    tracking.atomic_write(f, doc)
    return f


def geste(racine: Path, a, aujourd: date) -> int:
    import objectif as o
    o.dossier(racine, a.slug)
    import objectif_page
    objectif_page.lu(racine, a.slug)                         # un objectif qui existe, lisible
    d = rattacher(racine, a.slug, a.cible or "", aujourd)
    if URL.fullmatch(a.cible or ""):
        print(f"✅ lien de la page de la stratégie gardé : le fil des trois pages y mène\n→ {a.cible}")
    else:
        print(f"✅ stratégie rattachée à l'OKR « {a.slug} » : {d['fichier']} (ton fichier, jamais réécrit)\n"
              f"→ sa page se génère avec celle de l'OKR : `objectif page {a.slug}`")
        print(BOUCLE)
    return 0
