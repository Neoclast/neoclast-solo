"""Le classement de `fonds pour` (lot B, FB-2, 01/12/2026) — séparé de `fonds.py` pour tenir son gel de taille.

Cause (carnet L12, sécurisation S17) : à l'essai réel, une requête large rendait mal — les mots du chemin comptaient
dans chaque section, la rareté se mesurait sur les seuls passages trouvés, aucune longueur n'était normalisée, un long
fichier pouvait remplir la liste. Désormais :
- la rareté (fréquence inverse) se mesure sur TOUT le parcours : chaque section lue est un document, le chemin n'en est
  pas un (le nom d'un organisme dans son dossier ne le rend pas courant) ;
- les mots du chemin comptent une fois par fichier, sur sa meilleure section ;
- clé en trois étages : (1) les mots en commun pondérés par leur rareté — ne dépend que des mots trouvés ; (2) un envoi
  avant un brouillon (règle verrouillée) ; (3) un BM25 (fréquence saturée, longueur normalisée) départage les
  égalités — puis chemin et ligne ;
- un fichier rend au plus MAX_PAR_FICHIER passages ; chaque action du suivi est sa propre pièce.
Le corpus est ce que le filtre `--projet` laisse parcourir. Le score rendu est arrondi : stable d'une machine à l'autre.
"""
from __future__ import annotations

import math

MAX_PAR_FICHIER = 3
K1, B = 1.2, 0.75
RANG_ETAT = {"envoyé": 0, "": 1, "envoyé (sans preuve)": 1, "reçu": 1, "brouillon": 2}


class Corpus:
    def __init__(self, cles: set[str]):
        self.cles, self.n, self.longueurs, self.df = cles, 0, 0, dict.fromkeys(cles, 0)

    def compter(self, mots: list[str]) -> tuple[dict, int]:
        """Une section lue : elle entre dans le corpus ; rend ses mots de la requête (avec leur fréquence) et sa
        longueur."""
        self.n, self.longueurs = self.n + 1, self.longueurs + len(mots)
        tf: dict[str, int] = {}
        for m in mots:
            if m in self.cles:
                tf[m] = tf.get(m, 0) + 1
        for m in tf:
            self.df[m] += 1
        return tf, len(mots)

    def noter(self, trouves: list[dict]) -> None:
        """Pose `score` (étage 1) et `_bm25` (étage 3) ; consomme `_tf`, `_lg`, `_chemin`."""
        n = max(self.n, 1)
        moy = (self.longueurs / self.n) if self.n and self.longueurs else 1.0
        idf = {m: math.log(1 + n / max(self.df[m], 1)) for m in self.cles}
        for p in trouves:
            norme = K1 * (1 - B + B * p["_lg"] / moy)
            p["_bm25"] = round(sum(idf[m] * t * (K1 + 1) / (t + norme) for m, t in p["_tf"].items()), 3)
            p["_contenu"] = bool(p["_tf"])     # S31 : un passage qui n'a que le chemin passe après le contenu
            p["score"] = round(sum(idf[m] for m in set(p["_tf"]) | p.pop("_chemin")), 3)
            del p["_tf"], p["_lg"]


def porter_le_chemin(du_fichier: list[dict], chemin: set[str]) -> list[dict]:
    """Les mots du chemin vont à la meilleure section du fichier (la première à égalité) ; une section sans mot commun
    n'est gardée que si elle les porte."""
    if chemin and du_fichier:
        max(du_fichier, key=lambda p: (len(p["_tf"]), sum(p["_tf"].values())))["_chemin"] = chemin
    return [p for p in du_fichier if p["_tf"] or p["_chemin"]]


def regrouper(trouves: list[dict]) -> list[dict]:
    """S54 : une sous-section rendue avec sa section parente passe SOUS elle, au meilleur rang des deux, et ne prend
    qu'une place (la parente contient déjà son texte). `trouves` est déjà rangé."""
    garde: list[dict] = []
    for p in trouves:
        if "_fin" not in p:
            garde.append(p)
            continue
        dans = lambda q, r: "_fin" in q and q["chemin"] == r["chemin"] and q["ligne"] < r["ligne"] <= q["_fin"]  # noqa: E731
        parent = next((q for q in garde if dans(q, p)), None)
        if parent:
            parent.setdefault("sous", []).append(p)
            continue
        enfants = [q for q in garde if dans(p, q)]
        if enfants:
            i = garde.index(enfants[0])
            for e in enfants:
                garde.remove(e)
                p.setdefault("sous", []).extend([e, *e.pop("sous", [])])
            garde.insert(i, p)
        else:
            garde.append(p)
    for p in garde:
        if p.get("sous"):
            p["sous"].sort(key=lambda x: x["ligne"])
    return garde


def ranger(trouves: list[dict]) -> None:
    trouves.sort(key=lambda p: (not p.pop("_contenu"), -p["score"], RANG_ETAT.get(p["etat"], 1), -p.pop("_bm25"), p["chemin"], p["ligne"]))


def plafonner(trouves: list[dict], maxi: int) -> tuple[list[dict], int]:
    """Les passages rendus (au plus `maxi`, au plus MAX_PAR_FICHIER par pièce) et le nombre des autres."""
    gardes, par_piece = [], {}
    for p in trouves:
        k = p.pop("_cle")
        par_piece[k] = par_piece.get(k, 0) + 1
        if par_piece[k] <= MAX_PAR_FICHIER and len(gardes) < maxi:
            gardes.append(p)
    return gardes, len(trouves) - len(gardes)
