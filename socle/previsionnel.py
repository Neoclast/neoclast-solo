#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo previsionnel` — le prévisionnel d'un business plan : des hypothèses écrites, cinq tableaux recalculables.

Lit `business-plans/<projet>/hypotheses.yml` (offres, charges, embauches, investissements, emprunts, apports) et écrit
dans `business-plans/<projet>/previsionnel/` : hypotheses.csv, tresorerie.csv (mois par mois), compte-de-resultat.csv,
bilan.csv, plan-de-financement.csv (par exercice de douze mois) et synthese.md (point mort, besoin de trésorerie),
chaque ligne marquée 🧮. CSV au format des tableurs français (« ; », virgule décimale), à coller dans FISY ou ailleurs.

Les règles (un banquier doit pouvoir recalculer chaque nombre) :
  - une ligne incomplète est exclue ET tous les tableaux portent « partiel — N à compléter » : jamais un zéro silencieux
    (un investissement daté et chiffré sans durée d'amortissement garde son décaissement, seule la dotation manque) ;
  - le calcul est exact (fractions) ; l'arrondi au centime n'existe qu'à l'affichage, et son écart a sa ligne ;
  - une ligne de financement sans date ne produit aucun flux, elle est nommée « écartée » ;
  - une valeur inconnue s'écrit « — », un zéro est une valeur ; une clé inconnue est refusée (une faute de frappe ne
    retire pas une ligne du calcul) ;
  - emprunt : pendant le différé, intérêts seuls (capital × taux / 12) ; ensuite mensualité constante
    A·r / (1 − (1 + r)^−n), r = taux / 12 ; sans première échéance, le mois qui suit le déblocage ;
  - trésorerie : cumul[i] = cumul[i−1] + CA − fixes − variables − personnel + financement, où le financement porte
    apports et déblocages moins les investissements et les mensualités COMPLÈTES (les intérêts n'en sortent qu'une
    fois) ; l'ouverture = les flux datés avant le premier mois du plan ;
  - résultat du mois = CA − fixes − variables − personnel − dotations − intérêts ; point mort = premier mois où
    CA > 0 et résultat ≥ 0, sinon « — » ; besoin = le point le plus bas du cumul s'il est négatif, sinon « aucun » ;
  - TVA et IS sont une couche à part, jamais dans le cumul : franchise et IS décoché → la trésorerie est le cumul, au
    centime. IS = 15 % jusqu'à 42 500 € de résultat courant puis 25 %, payé le quatrième mois de l'exercice suivant.

  solo previsionnel nouveau <projet>     pose hypotheses.yml (le gabarit commenté)
  solo previsionnel <projet>             calcule et écrit les tableaux ; rien n'est inventé, rien n'est arrondi en route
"""
from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import instance  # noqa: E402
import tracking  # noqa: E402

DOSSIER = "business-plans"
MODELE = ROOT / "templates/business-plan/hypotheses.yml"
SORTIE = "previsionnel"
# Tout le calcul est EXACT (fractions) : aucune division par 12, aucune puissance ne laisse de résidu. L'arrondi au
# centime n'existe qu'à l'affichage (`cent`), et l'IS, arrondi au centime par la règle.
D0 = Fraction(0)
IS_SEUIL, IS_REDUIT, IS_NORMAL = Fraction(42500), Fraction(15, 100), Fraction(25, 100)
REGIMES = ("franchise", "mensuel", "trimestriel")
TYPES_APPORT = ("capital", "compte_courant", "subvention")
CLES = {
    "racine": {"depart", "horizon_mois", "tva", "impot_societes", "offres", "charges", "embauches", "investissements",
               "emprunts", "apports"},
    "tva": {"regime", "taux_pct"},
    "offres": {"nom", "type", "prix", "ventes", "attrition_pct", "cout_variable_pct", "cout_unitaire"},
    "charges": {"nom", "montant", "periode", "pct_ca", "debut", "fin", "tva"},
    "embauches": {"nom", "brut", "charges_patronales_pct", "effectif", "debut", "fin"},
    "investissements": {"nom", "montant", "date", "amortissement_mois"},
    "emprunts": {"nom", "montant", "taux_pct", "duree_mois", "deblocage", "premiere_echeance"},
    "apports": {"nom", "montant", "date", "type"},
}


class Refus(Exception):
    pass


def slug(texte: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(texte).lower()).strip("-")
    if not s:
        raise Refus(f"projet illisible : {texte!r}")
    return s


# ── lecture stricte ──────────────────────────────────────────────────────────────────────────────────────────────

def cent(x) -> Decimal:
    """L'arrondi d'affichage : au centime, demi-centime vers le haut en valeur absolue."""
    n = Fraction(x) * 100
    e = (abs(n).numerator * 2 + abs(n).denominator) // (2 * abs(n).denominator)
    return Decimal(e if n >= 0 else -e) / 100


def _dec(v, quoi: str) -> Fraction | None:
    if v is None:
        return None
    if isinstance(v, bool):
        raise Refus(f"{quoi} : un nombre est attendu, pas {v!r}")
    try:
        d = Fraction(str(v).replace(" ", "").replace("\u00a0", "").replace("\u202f", "").replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise Refus(f"{quoi} : {v!r} n'est pas un nombre") from None
    if d < 0:
        raise Refus(f"{quoi} : {v!r} doit être un nombre positif ou nul")
    return d


def _pct(v, quoi: str) -> Fraction | None:
    d = _dec(v, quoi)
    if d is not None and d > 100:
        raise Refus(f"{quoi} : {v!r} dépasse 100 %")
    return d


def _mois(v, quoi: str) -> tuple[int, int] | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        v = v.date()
    if isinstance(v, date):
        return v.year, v.month
    m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", str(v).strip())
    try:
        date(int(m[1]), int(m[2]), int(m[3] or 1))            # « 2027-02-31 » n'est pas une date : refus, jamais février
    except (TypeError, ValueError):
        raise Refus(f"{quoi} : {v!r} n'est pas un mois (AAAA-MM) ni une date") from None
    return int(m[1]), int(m[2])


def _lignes(h: dict, section: str) -> list[dict]:
    brut = h.get(section)
    brut = [] if brut is None else brut
    if not isinstance(brut, list):
        raise Refus(f"{section} : une liste est attendue")
    vus = set()
    for n, x in enumerate(brut, 1):
        if not isinstance(x, dict):
            raise Refus(f"{section} n°{n} : une ligne « nom: … » est attendue")
        inconnues = sorted(set(map(str, x)) - CLES[section])
        if inconnues:
            raise Refus(f"{section} n°{n} : clé(s) inconnue(s) {', '.join(inconnues)} (attendues : {', '.join(sorted(CLES[section]))})")
        if not str(x.get("nom") or "").strip():
            raise Refus(f"{section} n°{n} : la ligne n'a pas de nom")
        if x["nom"] in vus:
            raise Refus(f"{section} : deux lignes s'appellent « {x['nom']} »")
        vus.add(x["nom"])
    return brut


# ── échéancier d'un emprunt (§5.4) ───────────────────────────────────────────────────────────────────────────────

def mensualite(montant, taux_pct, duree: int) -> Fraction:
    montant, taux_pct = Fraction(montant), Fraction(taux_pct)
    r = taux_pct / 100 / 12
    return montant * r / (1 - (1 + r) ** -duree) if r else montant / duree


def echeancier(montant, taux_pct, duree: int, deblocage: int, premiere: int | None = None) -> list[tuple[int, Fraction, Fraction]]:
    """[(mois, intérêts, capital)] — les mois sont des rangs (0 = premier mois du plan, négatif = avant le plan).

    Différé = les mois strictement entre le déblocage et la première échéance : intérêts seuls. Jamais tronqué."""
    premiere = deblocage + 1 if premiere is None else premiere
    if premiere <= deblocage:
        raise Refus("emprunt : la première échéance doit suivre le mois du déblocage")
    if duree < 1:
        raise Refus("emprunt : la durée est d'au moins un mois")
    montant, taux_pct = Fraction(montant), Fraction(taux_pct)
    r = taux_pct / 100 / 12
    out = [(i, montant * r, D0) for i in range(deblocage + 1, premiere)]
    pmt, restant = mensualite(montant, taux_pct, duree), montant
    for k in range(duree):
        intr = restant * r
        cap = restant if k == duree - 1 else pmt - intr
        restant -= cap
        out.append((premiere + k, intr, cap))
    return out


# ── le calcul ────────────────────────────────────────────────────────────────────────────────────────────────────

def _palier(ventes, rang, quoi: str):
    """ventes : un nombre (constant) ou {mois: nombre par mois à partir de ce mois}. Rend f(i) → Decimal."""
    if isinstance(ventes, dict):
        paliers = sorted((rang(_mois(k, f"{quoi} · ventes")), _dec(v, f"{quoi} · ventes {k}")) for k, v in ventes.items())
        if not paliers or any(v is None for _, v in paliers):
            return None
        if len({j for j, _ in paliers}) != len(paliers):
            raise Refus(f"{quoi} · ventes : deux paliers désignent le même mois")

        def f(i: int) -> Decimal:
            courant = D0
            for j, v in paliers:
                if j > i:
                    break
                courant = v
            return courant
        return f
    v = _dec(ventes, f"{quoi} · ventes")
    return None if v is None else (lambda i: v)


def calculer(h: dict) -> dict:
    if not isinstance(h, dict):
        raise Refus("hypothèses illisibles : un document YAML « clé: valeur » est attendu")
    inconnues = sorted(set(map(str, h)) - CLES["racine"])
    if inconnues:
        raise Refus(f"clé(s) inconnue(s) : {', '.join(inconnues)} (attendues : {', '.join(sorted(CLES['racine']))})")
    depart = _mois(h.get("depart"), "depart")
    if depart is None:
        raise Refus("depart manque : le premier mois du plan (AAAA-MM)")
    y0, m0 = depart
    N = h.get("horizon_mois", 36)
    if isinstance(N, bool) or not isinstance(N, int) or N < 12 or N % 12 or N > 120:
        raise Refus("horizon_mois : un multiple de 12 entre 12 et 120 (les exercices sont des blocs de douze mois)")
    tva = {} if h.get("tva") is None else h["tva"]
    if not isinstance(tva, dict) or set(map(str, tva)) - CLES["tva"]:
        raise Refus("tva : attend « regime: franchise | mensuel | trimestriel » et « taux_pct »")
    regime = tva.get("regime", "franchise")
    if regime not in REGIMES:
        raise Refus(f"tva.regime : {regime!r} — attendu {' | '.join(REGIMES)}")
    taux_tva = _pct(tva.get("taux_pct"), "tva.taux_pct")
    if regime != "franchise" and taux_tva is None:
        raise Refus("tva.taux_pct manque (le régime n'est pas la franchise)")
    avec_is = h.get("impot_societes", False)
    if not isinstance(avec_is, bool):
        raise Refus("impot_societes : true ou false")

    def rang(ym) -> int:
        return (ym[0] - y0) * 12 + ym[1] - m0

    def nom_mois(i: int) -> str:
        a, m = divmod(y0 * 12 + m0 - 1 + i, 12)
        return f"{a:04d}-{m + 1:02d}"

    z = lambda: [D0] * N  # noqa: E731
    ca, var, fix, pers, dot, intr, cap = z(), z(), z(), z(), z(), z(), z()
    debloc, inv, base_tva = z(), z(), z()
    app = {t: z() for t in TYPES_APPORT}
    avant = {"debloc": D0, "inv": D0, "intr": D0, "cap": D0, "dot": D0, **{t: D0 for t in TYPES_APPORT}}
    a_completer: list[tuple[str, str, str]] = []
    ecartees: list[tuple[str, str, str]] = []
    restitution: list[list[str]] = []
    presents = {"offres": False, "fixes": False, "variables": False, "personnel": False, "investissements": False,
                "emprunts": False, "apports": False}

    def note(section, x, etat, detail=""):
        restitution.append([section, str(x["nom"]), etat, detail])

    def incomplet(section, x, raison):
        a_completer.append((section, str(x["nom"]), raison))
        note(section, x, f"à compléter — {raison}")

    def fenetre(x, quoi):
        d, f = _mois(x.get("debut"), f"{quoi} · debut"), _mois(x.get("fin"), f"{quoi} · fin")
        i0, i1 = (rang(d) if d else 0), (rang(f) if f else N - 1)
        if i1 < i0:
            raise Refus(f"{quoi} : la fin précède le début")
        return max(0, i0), min(N - 1, i1)

    # Offres : CA et coûts variables de chaque offre.
    for x in _lignes(h, "offres"):
        quoi = f"offre « {x['nom']} »"
        genre = x.get("type", "unitaire")
        if genre not in ("unitaire", "abonnement"):
            raise Refus(f"{quoi} : type {genre!r} — attendu unitaire | abonnement")
        prix, f = _dec(x.get("prix"), f"{quoi} · prix"), (_palier(x["ventes"], rang, quoi) if x.get("ventes") is not None else None)
        if prix is None or f is None:
            incomplet("offres", x, "prix ou ventes manquant")
            continue
        vides = [k for k in ("attrition_pct", "cout_variable_pct", "cout_unitaire") if k in x and x[k] is None]
        if vides:                                              # une clé écrite sans valeur est une inconnue, jamais 0
            incomplet("offres", x, f"{', '.join(vides)} sans valeur")
            continue
        attr = (_pct(x.get("attrition_pct"), f"{quoi} · attrition_pct") or D0) / 100
        if genre == "unitaire" and x.get("attrition_pct") is not None:
            raise Refus(f"{quoi} : attrition_pct ne vaut que pour un abonnement")
        cv_pct = (_pct(x.get("cout_variable_pct"), f"{quoi} · cout_variable_pct") or D0) / 100
        cv_u = _dec(x.get("cout_unitaire"), f"{quoi} · cout_unitaire") or D0
        actifs, total = D0, D0
        for i in range(N):
            volume = f(i)
            if genre == "abonnement":
                actifs = actifs * (1 - attr) + volume
                volume = actifs
            c = prix * volume
            v = c * cv_pct + cv_u * volume
            ca[i] += c
            var[i] += v
            base_tva[i] += v
            total += c
        presents["offres"] = True
        if cv_pct or cv_u:
            presents["variables"] = True
        note("offres", x, "complète", f"{genre} · CA sur le plan {_fr(total)} €")

    ca_offres = list(ca)

    # Charges : part fixe mensualisée, part variable en % du CA (§5.0).
    for x in _lignes(h, "charges"):
        quoi = f"charge « {x['nom']} »"
        montant, pct = _dec(x.get("montant"), f"{quoi} · montant"), _pct(x.get("pct_ca"), f"{quoi} · pct_ca")
        periode = x.get("periode")
        soumis = x.get("tva", True)
        if not isinstance(soumis, bool):
            raise Refus(f"{quoi} · tva : true ou false")
        if periode not in (None, "mois", "an"):
            raise Refus(f"{quoi} · periode : {periode!r} — attendu mois | an")
        i0, i1 = fenetre(x, quoi)
        if montant is None and periode is None and pct is None:
            incomplet("charges", x, "ni montant ni part variable")
            continue
        if (montant is None) != (periode is None):
            incomplet("charges", x, "part fixe sans montant ou sans périodicité")
            continue
        vides = [k for k in ("montant", "periode", "pct_ca") if k in x and x[k] is None]
        if vides:                                              # nature déclarée sans sa valeur (§5.0) : à compléter
            incomplet("charges", x, f"{', '.join(vides)} sans valeur")
            continue
        mensuel = None if montant is None else (montant if periode == "mois" else montant / 12)
        for i in range(i0, i1 + 1):
            f_i = mensuel or D0
            v_i = ca_offres[i] * pct / 100 if pct is not None else D0
            fix[i] += f_i
            var[i] += v_i
            if soumis:
                base_tva[i] += f_i + v_i
        presents["fixes"] |= mensuel is not None
        presents["variables"] |= pct is not None
        detail = " + ".join(p for p in (f"{_fr(mensuel)} €/mois" if mensuel is not None else "", f"{_fr(pct)} % du CA" if pct is not None else "") if p)
        note("charges", x, "complète", detail)

    # Embauches : brut × (1 + charges patronales) × effectif, du début au dernier mois rémunéré inclus (§5.0).
    for x in _lignes(h, "embauches"):
        quoi = f"embauche « {x['nom']} »"
        brut, eff = _dec(x.get("brut"), f"{quoi} · brut"), _dec(x.get("effectif"), f"{quoi} · effectif")
        taux = _pct(x.get("charges_patronales_pct"), f"{quoi} · charges_patronales_pct")
        i0, i1 = fenetre(x, quoi)
        if brut is None or taux is None or eff is None:
            incomplet("embauches", x, "brut, charges patronales ou effectif manquant")
            continue
        cout = brut * (1 + taux / 100) * eff
        for i in range(i0, i1 + 1):
            pers[i] += cout
        presents["personnel"] = True
        note("embauches", x, "complète", f"coût chargé {_fr(cout)} €/mois")

    # Investissements : décaissés à leur date, amortis linéairement depuis leur vrai mois (§5.5).
    immos: list[tuple[int, Decimal]] = []
    for x in _lignes(h, "investissements"):
        quoi = f"investissement « {x['nom']} »"
        montant, d = _dec(x.get("montant"), f"{quoi} · montant"), _mois(x.get("date"), f"{quoi} · date")
        duree = x.get("amortissement_mois")
        if duree is not None and (isinstance(duree, bool) or not isinstance(duree, int) or duree < 0):
            raise Refus(f"{quoi} · amortissement_mois : un nombre entier de mois (0 = non amorti)")
        if d is None:
            ecartees.append(("investissements", str(x["nom"]), "sans date"))
            note("investissements", x, "écartée — sans date : aucun flux")
            continue
        if montant is None:
            incomplet("investissements", x, "montant manquant")
            continue
        i = rang(d)
        immos.append((i, montant))
        if i < 0:
            avant["inv"] += montant
        elif i < N:
            inv[i] += montant
            if regime != "franchise":
                base_tva[i] += montant
        presents["investissements"] = True
        if duree is None:                                      # le décaissement est connu : il reste ; la dotation, non
            a_completer.append(("investissements", str(x["nom"]), "durée d'amortissement manquante : décaissé, dotation inconnue"))
            note("investissements", x, "à compléter — durée d'amortissement manquante", f"{nom_mois(i)} · décaissement compté, aucune dotation")
            continue
        for j in range(i, i + duree):
            if j < 0:
                avant["dot"] += montant / duree
            elif j < N:
                dot[j] += montant / duree
        note("investissements", x, "complète", f"{nom_mois(i)} · " + (f"dotation {_fr(montant / duree)} €/mois sur {duree} mois" if duree else "non amorti"))

    # Emprunts : l'échéancier garde ses vraies dates, seul le fenêtrage borne la restitution (§5.4, §5.5).
    prets: list[dict] = []
    for x in _lignes(h, "emprunts"):
        quoi = f"emprunt « {x['nom']} »"
        montant, taux = _dec(x.get("montant"), f"{quoi} · montant"), _pct(x.get("taux_pct"), f"{quoi} · taux_pct")
        duree = x.get("duree_mois")
        if duree is not None and (isinstance(duree, bool) or not isinstance(duree, int) or duree < 1):
            raise Refus(f"{quoi} · duree_mois : un nombre entier de mois")
        d, p = _mois(x.get("deblocage"), f"{quoi} · deblocage"), _mois(x.get("premiere_echeance"), f"{quoi} · premiere_echeance")
        if d is None:
            ecartees.append(("emprunts", str(x["nom"]), "sans date de déblocage"))
            note("emprunts", x, "écartée — sans date de déblocage : aucun flux")
            continue
        if montant is None or taux is None or duree is None:
            incomplet("emprunts", x, "montant, taux ou durée manquant")
            continue
        try:
            lignes = echeancier(montant, taux, duree, rang(d), rang(p) if p else None)
        except Refus as e:
            raise Refus(f"{quoi} : {e}") from None
        i = rang(d)
        if i < 0:
            avant["debloc"] += montant
        elif i < N:
            debloc[i] += montant
        for j, it, c in lignes:
            if j < 0:
                avant["intr"] += it
                avant["cap"] += c
            elif j < N:
                intr[j] += it
                cap[j] += c
        pmt = mensualite(montant, taux, duree)
        premiere = rang(p) if p else i + 1
        differe = premiere - i - 1                             # les mois strictement entre déblocage et 1ʳᵉ échéance
        prets.append({"nom": str(x["nom"]), "rang": i, "montant": montant, "taux": taux, "mensualite": pmt,
                      "differe": differe, "premiere": nom_mois(premiere), "echeancier": lignes})
        presents["emprunts"] = True
        attente = "d'intérêts seuls" if taux else "de différé"
        note("emprunts", x, "complète", f"déblocage {nom_mois(i)} · " + (f"{differe} mois {attente} puis " if differe else "") + f"{duree} mensualités de {_fr(pmt)} € dès {nom_mois(premiere)}")

    # Apports : capital, comptes courants d'associés, subventions — encaissés à leur date.
    for x in _lignes(h, "apports"):
        quoi = f"apport « {x['nom']} »"
        montant, d = _dec(x.get("montant"), f"{quoi} · montant"), _mois(x.get("date"), f"{quoi} · date")
        genre = x.get("type", "capital")
        if genre not in TYPES_APPORT:
            raise Refus(f"{quoi} : type {genre!r} — attendu {' | '.join(TYPES_APPORT)}")
        if d is None:
            ecartees.append(("apports", str(x["nom"]), "sans date"))
            note("apports", x, "écartée — sans date : aucun flux")
            continue
        if montant is None:
            incomplet("apports", x, "montant manquant")
            continue
        i = rang(d)
        if i < 0:
            avant[genre] += montant
        elif i < N:
            app[genre][i] += montant
        presents["apports"] = True
        note("apports", x, "complète", f"{genre} · {nom_mois(i)} · {_fr(montant)} €")

    # Trésorerie et résultat (§5.5).
    apports = [sum(app[t][i] for t in TYPES_APPORT) for i in range(N)]
    ouverture = avant["debloc"] + sum(avant[t] for t in TYPES_APPORT) - avant["inv"] - avant["intr"] - avant["cap"]
    res = [ca[i] - fix[i] - var[i] - pers[i] - dot[i] - intr[i] for i in range(N)]
    exploitation = [ca[i] - fix[i] - var[i] - pers[i] - intr[i] for i in range(N)]
    financement = [apports[i] + debloc[i] - inv[i] - cap[i] for i in range(N)]
    cum, courant = [], ouverture
    for i in range(N):
        courant += exploitation[i] + financement[i]
        cum.append(courant)
    point_bas = min(range(N), key=lambda i: cum[i])
    besoin = -min(D0, cum[point_bas])
    point_mort = next((i for i in range(N) if ca[i] > 0 and res[i] >= 0), None)

    # Couche TVA / IS (§5.6) : à côté du cumul, jamais dedans.
    E = N // 12
    an = lambda s, k: sum(s[12 * k:12 * k + 12], D0)  # noqa: E731
    t = (taux_tva or D0) / 100 if regime != "franchise" else D0
    tva_coll = [t * ca[i] for i in range(N)]
    tva_ded = [t * base_tva[i] for i in range(N)]
    tva_rev, credit, acc = z(), D0, D0
    if regime != "franchise":
        for i in range(N):
            acc += tva_coll[i] - tva_ded[i]
            if regime == "mensuel" or ((m0 - 1 + i) % 12 + 1) % 3 == 0:      # trimestres civils
                solde, acc = acc - credit, D0
                credit = D0 if solde > 0 else -solde
                if solde > 0 and i + 1 < N:
                    tva_rev[i + 1] = solde
    is_du = []
    for k in range(E):
        rc = an(res, k)
        is_du.append(Fraction(cent(min(rc, IS_SEUIL) * IS_REDUIT + max(D0, rc - IS_SEUIL) * IS_NORMAL)) if avec_is and rc > 0 else D0)
    is_paye = z()
    for k, montant in enumerate(is_du):
        if montant and 12 * (k + 1) + 3 < N:
            is_paye[12 * (k + 1) + 3] = montant
    dette_tva, dette_is, treso = [], [], []
    s_tva = s_is = D0
    for i in range(N):
        s_tva += tva_coll[i] - tva_ded[i] - tva_rev[i]
        s_is -= is_paye[i]
        if i % 12 == 11:
            s_is += is_du[i // 12]
        dette_tva.append(s_tva)
        dette_is.append(s_is)
        treso.append(cum[i] + s_tva - sum(is_paye[:i + 1], D0))

    # Par exercice : compte de résultat, bilan, plan de financement.
    exercices = []
    for k in range(E):
        f = 12 * k + 11
        rc = an(res, k)
        brutes = sum((m for i, m in immos if i <= f), D0)
        amort = avant["dot"] + sum(dot[:f + 1], D0)
        dus = sum((p["montant"] for p in prets if p["rang"] <= f), D0) - avant["cap"] - sum(cap[:f + 1], D0)
        cumul = {g: avant[g] + sum(app[g][:f + 1], D0) for g in TYPES_APPORT}
        net_cumule = sum(res[:f + 1], D0) - sum(is_du[:k + 1], D0)
        actif = brutes - amort + max(D0, -dette_tva[f]) + treso[f]
        passif = (cumul["capital"] + cumul["subvention"] - avant["dot"] - avant["intr"] + net_cumule
                  + cumul["compte_courant"] + dus + max(D0, dette_tva[f]) + dette_is[f])
        fiscal_avant = (dette_tva[f - 12] + dette_is[f - 12]) if k else D0
        exercices.append({
            "libelle": f"Exercice {k + 1} ({nom_mois(12 * k)} → {nom_mois(f)})",
            "ca": an(ca, k), "variables": an(var, k), "fixes": an(fix, k), "personnel": an(pers, k),
            "dotations": an(dot, k), "interets": an(intr, k), "resultat_courant": rc, "is": is_du[k],
            "resultat_net": rc - is_du[k],
            "bilan": {"immos_brutes": brutes, "amortissements": amort, "credit_tva": max(D0, -dette_tva[f]),
                      "tresorerie": treso[f], "capital": cumul["capital"], "subventions": cumul["subvention"],
                      "anterieur": -avant["dot"] - avant["intr"], "resultats": net_cumule,
                      "comptes_courants": cumul["compte_courant"], "emprunts": dus,
                      "dette_tva": max(D0, dette_tva[f]), "dette_is": dette_is[f], "actif": actif, "passif": passif,
                      "ecart": actif - passif},
            "plan": {"caf": rc - is_du[k] + an(dot, k), **{g: an(app[g], k) for g in TYPES_APPORT},
                     "emprunts": an(debloc, k), "investissements": an(inv, k), "remboursements": an(cap, k),
                     "dettes_fiscales": dette_tva[f] + dette_is[f] - fiscal_avant,
                     "tresorerie_fin": treso[f]},
        })

    vide = not any(presents.values()) and not a_completer and not ecartees
    return {
        "vide": vide, "exploite": any(presents[k] for k in ("offres", "fixes", "variables", "personnel", "investissements", "emprunts")),
        "depart": nom_mois(0), "N": N, "mois": [nom_mois(i) for i in range(N)], "regime": regime, "taux_tva": taux_tva,
        "avec_is": avec_is, "presents": presents, "a_completer": a_completer, "ecartees": ecartees,
        "restitution": restitution, "prets": prets, "avant": avant, "ouverture": ouverture,
        "ca": ca, "variables": var, "fixes": fix, "personnel": pers, "dotations": dot, "interets": intr, "capital": cap,
        "deblocages": debloc, "investissements": inv, "apports": apports, "resultat": res,
        "exploitation": exploitation, "financement": financement, "cumul": cum, "besoin": besoin,
        "point_bas": point_bas, "point_mort": point_mort, "tva_collectee": tva_coll, "tva_deductible": tva_ded,
        "tva_reversee": tva_rev, "is_paye": is_paye, "tresorerie": treso, "exercices": exercices,
    }


# ── restitution ──────────────────────────────────────────────────────────────────────────────────────────────────

def _fr(x) -> str:
    """Un montant au centime, à la française ; une valeur inconnue est « — », jamais 0."""
    return "—" if x is None else f"{cent(x):.2f}".replace(".", ",")


def _lisible(x) -> str:
    """Pour la synthèse : séparateur de milliers."""
    if x is None:
        return "—"
    q = cent(x)
    entier, dec = f"{abs(q):.2f}".split(".")
    groupes = re.sub(r"(?<=\d)(?=(\d{3})+$)", " ", entier)
    return ("-" if q < 0 else "") + groupes + "," + dec


def etat(r: dict) -> list[str]:
    out = []
    if r["vide"]:
        return ["vide : aucune ligne dans les hypothèses, rien n'est calculé"]
    if r["a_completer"]:
        n = len(r["a_completer"])
        out.append(f"partiel — {n} à compléter : " + " · ".join(f"{nom} ({raison})" for _, nom, raison in r["a_completer"]))
    else:
        out.append("complet : toutes les lignes des hypothèses sont comptées")
    if r["ecartees"]:
        out.append("écartée(s), aucun flux : " + " · ".join(f"{nom} ({raison})" for _, nom, raison in r["ecartees"]))
    return out


def tableaux(r: dict) -> dict[str, list[list[str]]]:
    """Les cinq tableaux. Chaque LIGNE est arrondie au centime ; un total de bilan ou de plan de financement est la
    somme des lignes AFFICHÉES, et l'écart d'arrondi avec le calcul exact a sa propre ligne, jamais caché."""
    p, ex = r["presents"], r["exercices"]
    entete = [[x] for x in etat(r)]
    plein, expl = not r["vide"], r["exploite"]
    suffixe_is = " (sur base partielle)" if r["a_completer"] else ""

    def serie(s, present=True, signe=1):
        return [(_fr(signe * v) if present else "—") for v in s]

    hyp = [["Hypothèses"], *entete,
           ["Premier mois", r["depart"]], ["Horizon (mois)", str(r["N"])],
           ["TVA", r["regime"] + (f" · {_fr(r['taux_tva'])} %" if r["regime"] != "franchise" else "")],
           ["Impôt sur les sociétés", "calculé" if r["avec_is"] else "non calculé"],
           ["Section", "Ligne", "État", "Détail"], *r["restitution"]]

    fin_present = p["emprunts"] or p["apports"] or p["investissements"]
    tre = [["Trésorerie mensuelle (€ HT) — lignes arrondies au centime, totaux calculés avant arrondi"], *entete,
           ["", "Ouverture", *r["mois"]],
           ["Chiffre d'affaires", "", *serie(r["ca"], p["offres"])],
           ["Charges variables", "", *serie(r["variables"], p["variables"], -1)],
           ["Charges fixes", "", *serie(r["fixes"], p["fixes"], -1)],
           ["Personnel", "", *serie(r["personnel"], p["personnel"], -1)],
           ["Intérêts d'emprunt", "", *serie(r["interets"], p["emprunts"], -1)],
           ["Flux d'exploitation", "", *serie(r["exploitation"], expl)],
           ["Apports", "", *serie(r["apports"], p["apports"])],
           ["Emprunts débloqués", "", *serie(r["deblocages"], p["emprunts"])],
           ["Investissements", "", *serie(r["investissements"], p["investissements"], -1)],
           ["Remboursement du capital", "", *serie(r["capital"], p["emprunts"], -1)],
           ["Flux de financement", "", *serie(r["financement"], fin_present)],
           ["Trésorerie fin de mois (cumul)", _fr(r["ouverture"]) if plein else "—", *serie(r["cumul"], plein)],
           ["Dotations aux amortissements (non décaissées)", "", *serie(r["dotations"], p["investissements"], -1)],
           ["Résultat du mois", "", *serie(r["resultat"], expl)]]
    if r["regime"] != "franchise" or r["avec_is"]:
        tre += [["TVA collectée", "", *serie(r["tva_collectee"], plein)],
                ["TVA déductible", "", *serie(r["tva_deductible"], plein, -1)],
                ["TVA reversée", "", *serie(r["tva_reversee"], plein, -1)],
                ["IS payé" + suffixe_is, "", *serie(r["is_paye"], plein, -1)],
                ["Trésorerie après TVA et IS", _fr(r["ouverture"]) if plein else "—", *serie(r["tresorerie"], plein)]]

    def bloc(lignes, colonnes):
        """lignes : (libellé, valeur(colonne), présent) → (lignes affichées, total des lignes affichées par colonne)."""
        valeurs = [[cent(f(c)) for c in colonnes] for _, f, _ in lignes]
        rendu = [[lib] + [(_fr(v) if present else "—") for v in vs] for (lib, _, present), vs in zip(lignes, valeurs)]
        return rendu, [sum((vs[j] for vs in valeurs), Decimal(0)) for j in range(len(colonnes))]

    def ligne(libelle, valeurs, present=True):
        return [libelle] + [(_fr(v) if present else "—") for v in valeurs]

    # Compte de résultat : les sous-totaux sont exacts puis arrondis ; l'écart avec la somme des lignes est dit.
    cr_lignes, cr_somme = bloc([
        ("Chiffre d'affaires", lambda e: e["ca"], p["offres"]),
        ("Charges variables", lambda e: -e["variables"], p["variables"]),
        ("Charges fixes et externes", lambda e: -e["fixes"], p["fixes"]),
        ("Personnel (coût chargé)", lambda e: -e["personnel"], p["personnel"]),
        ("Dotations aux amortissements", lambda e: -e["dotations"], p["investissements"]),
        ("Intérêts d'emprunt", lambda e: -e["interets"], p["emprunts"]),
        ("Impôt sur les sociétés" + suffixe_is, lambda e: -e["is"], r["avec_is"])], ex)
    ca_, var_, fix_, pers_, dot_, intr_, is_ = cr_lignes
    cr = [["Compte de résultat prévisionnel (€ HT)"], *entete, [""] + [e["libelle"] for e in ex],
          ca_, var_, ligne("Marge brute", [e["ca"] - e["variables"] for e in ex], expl),
          fix_, ligne("Valeur ajoutée", [e["ca"] - e["variables"] - e["fixes"] for e in ex], expl),
          pers_, ligne("Excédent brut d'exploitation", [e["ca"] - e["variables"] - e["fixes"] - e["personnel"] for e in ex], expl),
          dot_, ligne("Résultat d'exploitation", [e["resultat_courant"] + e["interets"] for e in ex], expl),
          intr_, ligne("Résultat courant", [e["resultat_courant"] for e in ex], expl),
          is_, ligne("Résultat net", [e["resultat_net"] for e in ex], expl),
          ligne("Écart d'arrondi (résultat net − somme des lignes affichées)", [cent(e["resultat_net"]) - s for e, s in zip(ex, cr_somme)], expl)]

    b = lambda cle, signe=1: (lambda e: signe * e["bilan"][cle])  # noqa: E731
    actif, tot_a = bloc([("Immobilisations brutes", b("immos_brutes"), plein), ("Amortissements cumulés", b("amortissements", -1), plein),
                         ("Crédit de TVA", b("credit_tva"), plein), ("Trésorerie", b("tresorerie"), plein)], ex)
    passif, tot_p = bloc([("Capital apporté", b("capital"), plein), ("Subventions", b("subventions"), plein),
                          ("Résultat antérieur au plan (dotations et intérêts déjà passés)", b("anterieur"), plein),
                          ("Résultats nets cumulés du plan", b("resultats"), plein),
                          ("Comptes courants d'associés", b("comptes_courants"), plein), ("Emprunts restant dus", b("emprunts"), plein),
                          ("Dette de TVA", b("dette_tva"), plein), ("Dette d'IS" + suffixe_is, b("dette_is"), plein)], ex)
    bil = [["Bilan prévisionnel (€), fin d'exercice — chaque total est la somme des lignes affichées"], *entete,
           [""] + [e["libelle"] for e in ex],
           ["ACTIF"], *actif, ligne("Total actif", tot_a, plein),
           ["PASSIF"], *passif, ligne("Total passif", tot_p, plein),
           ligne("Écart d'arrondi de présentation (total actif − total passif affichés)", [a - q for a, q in zip(tot_a, tot_p)], plein),
           ligne("Actif − Passif avant arrondi, à régulariser", [e["bilan"]["ecart"] for e in ex], plein)]

    a = r["avant"]
    colonnes = [None] + ex                                     # None = avant le plan
    av = lambda valeur, cle, signe=1: (lambda e: valeur if e is None else signe * e["plan"][cle])  # noqa: E731
    ress, tot_r = bloc([("Capacité d'autofinancement (résultat net + dotations)", av(-a["intr"], "caf"), plein),
                        ("Apports en capital", av(a["capital"], "capital"), plein),
                        ("Comptes courants d'associés", av(a["compte_courant"], "compte_courant"), plein),
                        ("Subventions", av(a["subvention"], "subvention"), plein),
                        ("Emprunts débloqués", av(a["debloc"], "emprunts"), plein)], colonnes)
    bes, tot_b = bloc([("Investissements", av(-a["inv"], "investissements", -1), plein),
                       ("Remboursement du capital des emprunts", av(-a["cap"], "remboursements", -1), plein),
                       ("Variation des dettes de TVA et d'IS", av(D0, "dettes_fiscales"), plein)], colonnes)
    fins = [cent(r["ouverture"])] + [cent(e["plan"]["tresorerie_fin"]) for e in ex]
    variations = [fins[0]] + [fins[j] - fins[j - 1] for j in range(1, len(fins))]
    pf = [["Plan de financement (€) — la variation est celle de la trésorerie affichée"], *entete,
          ["", "Avant le plan"] + [e["libelle"] for e in ex],
          ["RESSOURCES"], *ress, ["BESOINS"], *bes,
          ligne("Variation de trésorerie", variations, plein),
          ligne("dont écart d'arrondi (variation − somme des lignes affichées)", [v - x - y for v, x, y in zip(variations, tot_r, tot_b)], plein),
          ligne("Trésorerie de fin", fins, plein)]

    return {"hypotheses": hyp, "tresorerie": tre, "compte-de-resultat": cr, "bilan": bil, "plan-de-financement": pf}


def synthese(r: dict, projet: str) -> str:
    N, ex = r["N"], r["exercices"]
    out = [f"# Prévisionnel — {projet}", "",
           f"> Calculé depuis `hypotheses.yml` ({r['depart']}, {N} mois). Chaque ligne est un calcul 🧮 : elle se recopie",
           "> telle quelle dans le dossier ; un chiffre retouché à la main perd son 🧮 et devient \\*.", ""]
    out += [f"- ⚠️ {x} 🧮" for x in etat(r) if not x.startswith("complet")]
    if r["vide"]:
        out += ["- **Point mort** : — (aucune hypothèse) 🧮", "- **Besoin de trésorerie** : — (aucune hypothèse) 🧮", ""]
        return "\n".join(out)
    pm = r["point_mort"]
    if pm is None:
        raison = "aucune offre comptée" if not r["presents"]["offres"] else f"jamais atteint sur {N} mois"
        out.append(f"- **Point mort** : — ({raison}) 🧮")
    else:
        out.append(f"- **Point mort** : {r['mois'][pm]}, {pm + 1}{'ᵉʳ' if pm == 0 else 'ᵉ'} mois du plan (premier mois où le chiffre d'affaires couvre charges, dotations et intérêts) 🧮")
    if r["besoin"] > 0:
        out.append(f"- **Besoin de trésorerie** : {_lisible(r['besoin'])} € à couvrir, point bas en {r['mois'][r['point_bas']]} 🧮")
    else:
        out.append("- **Besoin de trésorerie** : aucun (la trésorerie ne passe jamais sous zéro) 🧮")
    if r["regime"] != "franchise" or r["avec_is"]:
        bas = min(range(N), key=lambda i: r["tresorerie"][i])
        out.append(f"- **Point bas après TVA et IS** : {_lisible(r['tresorerie'][bas])} € en {r['mois'][bas]} 🧮")
    out.append(f"- **Trésorerie d'ouverture** : {_lisible(r['ouverture'])} € (flux datés avant {r['depart']}) 🧮")
    for e in ex:
        ca = _lisible(e["ca"]) + " €" if r["presents"]["offres"] else "—"
        net = _lisible(e["resultat_net"]) + " €" if r["exploite"] else "—"
        out.append(f"- **{e['libelle']}** : chiffre d'affaires {ca} · résultat net {net} · trésorerie de fin {_lisible(e['plan']['tresorerie_fin'])} € 🧮")
    for p in r["prets"]:
        differe = ""
        if p["differe"]:
            differe = f"{p['differe']} mois d'intérêts seuls, puis " if p["taux"] else f"{p['differe']} mois de différé sans intérêts (taux nul), puis "
        out.append(f"- **Emprunt « {p['nom']} »** : {_lisible(p['montant'])} €, {differe}mensualité de {_lisible(p['mensualite'])} € à partir de {p['premiere']} 🧮")
    out += ["", "## Ce que ce calcul ne fait pas", "",
            "- Les ventes sont encaissées et les charges payées dans le mois : aucun délai client ou fournisseur, aucun stock.",
            "- Le personnel est saisi en coût chargé (brut et taux de charges patronales donnés) : aucun barème social n'est appliqué.",
            "- L'IS, s'il est calculé, ne reporte pas les déficits des exercices précédents et suppose le taux réduit acquis : il majore l'impôt après une année de perte. À faire relire par l'expert-comptable (`/experts`).",
            "- La TVA, si elle est calculée, s'applique au même taux à tout le chiffre d'affaires, aux charges marquées soumises et aux investissements du plan ; celle d'un achat antérieur au plan n'est pas reprise (ni payée, ni récupérée).",
            "- Une subvention est comptée comme un apport : elle ne passe pas par le compte de résultat.",
            "- Une trésorerie négative est affichée telle quelle, au bilan compris : le financement qui manque n'est pas inventé, c'est le besoin à couvrir.", ""]
    return "\n".join(out)


def _csv(lignes: list[list[str]]) -> str:
    s = io.StringIO()
    csv.writer(s, delimiter=";", lineterminator="\n").writerows(lignes)
    return s.getvalue()


class _Strict(yaml.SafeLoader):
    """Le lecteur sûr de PyYAML, qui en plus REFUSE une clé écrite deux fois (PyYAML garde la dernière en silence :
    « montant: 900 » puis « montant: 0 » rendait une charge à zéro)."""


def _sans_doublon(loader, node, deep=False):
    vues = set()
    for cle, _ in node.value:
        c = loader.construct_object(cle, deep=True)
        if c in vues:
            raise Refus(f"hypotheses.yml ligne {cle.start_mark.line + 1} : la clé {c!r} est écrite deux fois")
        vues.add(c)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _sans_doublon)


def nouveau(racine: Path, projet: str) -> Path:
    f = racine / DOSSIER / slug(projet) / "hypotheses.yml"
    if f.exists():
        raise Refus(f"{f.relative_to(racine)} existe : on le reprend, on ne le recrée pas")
    with tracking.writer(racine):
        tracking.atomic_write(f, MODELE.read_text(encoding="utf-8").replace("{depart}", date.today().strftime("%Y-%m")))
    return f


def lire(racine: Path, projet: str) -> dict:
    f = racine / DOSSIER / slug(projet) / "hypotheses.yml"
    if not f.is_file():
        raise Refus(f"aucune hypothèse pour {projet!r} (`previsionnel nouveau {projet}`)")
    try:
        return yaml.load(f.read_text(encoding="utf-8"), Loader=_Strict) or {}  # noqa: S506 — SafeLoader durci
    except yaml.YAMLError as e:
        raise Refus(f"{f.relative_to(racine)} illisible : {e}") from None


def ecrire(racine: Path, projet: str) -> tuple[dict, Path]:
    r = calculer(lire(racine, projet))
    d = racine / DOSSIER / slug(projet) / SORTIE
    with tracking.writer(racine):
        for nom, lignes in tableaux(r).items():
            tracking.atomic_write(d / f"{nom}.csv", _csv(lignes))
        tracking.atomic_write(d / "synthese.md", synthese(r, projet))
    return r, d


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("mots", nargs="+", help="<projet> · ou : nouveau <projet>")
    p.add_argument("--racine", type=Path, default=None)
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    try:
        if a.mots[0] == "nouveau":
            if len(a.mots) != 2:
                raise Refus("nouveau attend le nom du projet")
            f = nouveau(racine, a.mots[1])
            print(f"✅ {f.relative_to(racine)} posé : les hypothèses à remplir avec {instance.prenom()}, puis `previsionnel {slug(a.mots[1])}`")
            return 0
        if len(a.mots) != 1:
            raise Refus("previsionnel attend un projet (ou : nouveau <projet>)")
        r, d = ecrire(racine, a.mots[0])
        print(synthese(r, a.mots[0]))
        print(f"✅ cinq tableaux et la synthèse dans {d.relative_to(racine)}/")
        return 0
    except (Refus, tracking.Invalid, OSError) as e:
        print(f"⛔ {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
