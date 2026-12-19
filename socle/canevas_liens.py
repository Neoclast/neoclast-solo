"""Pourquoi, pour qui, les liens d'un canevas, ses savoirs et ses pitchs (lot B du plan v2, 16/12/2026 — C-052 R1-R3,
C-057, C-058, C-059, C-060), à côté de `canevas.py`.

- `intro` : pourquoi ce canevas existe, en une ou deux phrases (`{texte, detail}` : la suite, repliée) ;
  `commanditaire` : qui l'a demandé ou le paie, distinct
  de « Pour qui » (ceux qu'il sert).
- `relie` : ses liens à d'autres canevas, `[{canevas, sens, mot, pourquoi}]` (C-072 : `nom` au lieu de `canevas` pour
  ce qui n'a pas de canevas, dessiné en pointillé ; `groupe` rassemble plusieurs liens dans une case du schéma) ; `sens: sert` (ce canevas sert l'autre :
  à droite du schéma) ou `sens: servi` (l'autre le sert : à gauche) ; `mot` dit le lien (« donne naissance à »,
  « terrain d'essai », « même savoir-faire ») ; `pourquoi` est facultatif. Le lien inverse se lit seul sur l'autre
  canevas : un moyen écrit une fois, relié à dix projets, s'affiche une fois, avec ses dix liens (C-059 point 2).
- Les savoirs et les ancêtres d'un canevas viennent de la boussole (`boussole_arbre`), jamais d'une table écrite à la main.
- Les pitchs : seulement sur un canevas de référence, pour les `publics` de son projet (ou du savoir au-dessus), lus
  dans les pitchs validés de /promoter ; un format non validé n'est jamais montré.
"""
from __future__ import annotations

from pathlib import Path

import boussole_arbre as arbre

SENS = ("sert", "servi")
MOT_MAX, POURQUOI_MAX, INTRO_MAX = 60, 300, 500
INTRO_DETAIL_MAX = 3000          # C-072, décision du fondateur : 500 en tête, la suite repliée dans `detail`


def valider(brut: dict, refus: type[Exception]) -> dict:
    """Les clés de ce module, contrôlées ; rend ce qui s'écrit (rien pour une clé absente)."""
    out = {}
    if brut.get("intro") is not None:
        i = brut["intro"]
        texte = i.get("texte") if isinstance(i, dict) else i
        if not isinstance(texte, str) or not texte.strip() or len(texte) > INTRO_MAX:
            raise refus(f"`intro` : une ou deux phrases ({INTRO_MAX} caractères au plus)")
        if isinstance(i, dict) and i.get("origine") not in (None, "proposition", "accepte"):
            raise refus("`intro.origine` : proposition · accepte")
        if isinstance(i, dict) and (set(i) - {"texte", "origine", "detail"} or (i.get("detail") is not None and (
                not isinstance(i["detail"], str) or not i["detail"].strip() or len(i["detail"]) > INTRO_DETAIL_MAX))):
            raise refus(f"`intro` : {{texte, origine?, detail?}} — `detail`, la suite de ses mots ({INTRO_DETAIL_MAX} au plus), "
                        "se lit en « lire la suite »")
        out["intro"] = i
    if brut.get("commanditaire") is not None:
        if not isinstance(brut["commanditaire"], str) or not brut["commanditaire"].strip():
            raise refus("`commanditaire` : qui l'a demandé ou le paie, en quelques mots")
        out["commanditaire"] = brut["commanditaire"]
    if brut.get("relie") is not None:
        if not isinstance(brut["relie"], list):
            raise refus("`relie` attend une liste : [{canevas | nom, sens, mot, pourquoi?, groupe?}]")
        vus = set()
        for k, r in enumerate(brut["relie"], 1):
            if not isinstance(r, dict):
                raise refus(f"`relie[{k}]` : {{canevas | nom, sens, mot, pourquoi?, groupe?}}")
            if r.get("canevas") is None and r.get("nom") is not None:     # C-072 D2 : ce qui n'a pas de canevas
                if not isinstance(r["nom"], str) or not r["nom"].strip() or len(r["nom"]) > MOT_MAX:
                    raise refus(f"`relie[{k}].nom` : ce qui n'a pas de canevas, en quelques mots ({MOT_MAX} au plus)")
            elif r.get("nom") is not None or not arbre.ID.fullmatch(str(r.get("canevas") or "")):
                raise refus(f"`relie[{k}]` : `canevas` (le nom court d'un canevas) ou `nom` (ce qui n'en a pas), jamais les deux")
            if r.get("groupe") is not None and (not isinstance(r["groupe"], str) or not r["groupe"].strip()
                                                or len(r["groupe"]) > MOT_MAX):
                raise refus(f"`relie[{k}].groupe` : la case qui rassemble plusieurs liens ({MOT_MAX} caractères au plus)")
            if r.get("sens") not in SENS:
                raise refus(f"`relie[{k}].sens` : sert (ce canevas sert l'autre) · servi (l'autre le sert)")
            if not isinstance(r.get("mot"), str) or not r["mot"].strip() or len(r["mot"]) > MOT_MAX:
                raise refus(f"`relie[{k}].mot` : le mot du lien ({MOT_MAX} caractères au plus)")
            if r.get("pourquoi") is not None and (not isinstance(r["pourquoi"], str) or len(r["pourquoi"]) > POURQUOI_MAX):
                raise refus(f"`relie[{k}].pourquoi` : {POURQUOI_MAX} caractères au plus")
            cle = r.get("canevas") or "nom:" + r["nom"].strip().casefold()
            if (cle, r["sens"]) in vus:
                raise refus(f"`relie` : le lien {r['sens']} « {r.get('canevas') or r['nom']} » est écrit deux fois")
            vus.add((cle, r["sens"]))
        out["relie"] = [{k: r[k] for k in ("canevas", "nom", "sens", "mot", "pourquoi", "groupe") if r.get(k) is not None}
                        for r in brut["relie"]]
    return out


def ancetres(cap: dict, pid: str) -> list[str]:
    par_id, out = {p.get("id"): p for p in cap.get("projets") or []}, []
    p = par_id.get(pid, {}).get("sous_projet_de")
    while p in par_id and p not in out:
        out.append(p)
        p = par_id[p].get("sous_projet_de")
    return out


def publics_de(cap: dict, pid: str) -> list[str]:
    par_id = {p.get("id"): p for p in cap.get("projets") or []}
    for x in [pid, *ancetres(cap, pid)]:
        if par_id.get(x, {}).get("publics"):
            return list(par_id[x]["publics"])
    return []


def pitchs(racine: Path, sujet: str, publics: list[str]) -> list[dict]:
    """Les pitchs validés du sujet, un public à la fois ; vide si /promoter n'est pas lisible ici."""
    if not publics:
        return []
    try:
        import promoter
        personas = promoter.publics(racine)
    except Exception:                                       # la page ne tombe jamais pour un pitch
        return []
    out = []
    for pub in publics:
        lu = promoter.lire_pitch(racine, sujet, pub)
        formats = {}
        if lu:
            fm, textes = lu
            formats = {f: textes[f] for f in promoter.FORMATS
                       if promoter.etat_format(racine, fm, textes[f], f)["etat"] == "valide"}
        out.append({"public": pub, "titre": str((personas.get(pub) or {}).get("titre") or pub), "formats": formats})
    return out


def enrichir(racine: Path, cap: dict, tous: list[dict]) -> list[dict]:
    """Ajoute à chaque canevas ses ancêtres, ses liens des deux côtés et, pour une référence, ses pitchs ; rend les savoirs."""
    par_id = {c["id"]: c for c in tous}
    for c in tous:
        c["ancetres"] = [] if c.get("exemple") else ancetres(cap, c["projet"])
        c["liens"] = {"gauche": [], "droite": []}
        c["pitchs"] = pitchs(racine, c["projet"], publics_de(cap, c["projet"])) if c.get("dimension") == "reference" or c.get("reference") is True else []
    for c in tous:
        for r in c.get("relie") or []:
            autre = par_id.get(r.get("canevas"))
            ligne = {"canevas": r.get("canevas"), "nom": autre["nom"] if autre else r.get("nom"), "mot": r["mot"],
                     "pourquoi": r.get("pourquoi"), "groupe": r.get("groupe"), "sans_canevas": "nom" in r}
            c["liens"]["droite" if r["sens"] == "sert" else "gauche"].append(ligne)
            if autre:                                        # le lien se lit aussi depuis l'autre canevas
                autre["liens"]["gauche" if r["sens"] == "sert" else "droite"].append(
                    {"canevas": c["id"], "nom": c["nom"], "mot": r["mot"], "pourquoi": r.get("pourquoi")})
    for c in tous:                                           # un lien écrit des deux côtés ne s'affiche qu'une fois
        for cote in ("gauche", "droite"):
            vus, garde = set(), []
            for x in c["liens"][cote]:
                cle = x["canevas"] or "nom:" + x["nom"]
                if cle not in vus:
                    vus.add(cle)
                    garde.append(x)
            c["liens"][cote] = garde
    return [{"id": p["id"], "nom": p.get("nom") or p["id"], "branche": arbre.branche_de(cap, p["id"]) or arbre.A_RANGER}
            for p in arbre.savoirs(cap)]
