"""Le prévisionnel du business plan (19/11/2026) : formules et cas de test des règles de calcul de référence
(échéanciers, trésorerie, point mort, couche TVA/IS), avec leurs témoins négatifs. La classe Relecture rejoue, un
par un, les défauts trouvés par la relecture croisée du 19/11 (échange 20261119-1211)."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal as D
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import bp  # noqa: E402
import init  # noqa: E402
import previsionnel as pv  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 19)
cent = pv.cent


def plan(**k):
    return pv.calculer({"depart": "2027-01", "horizon_mois": 36, **k})


PRET = {"nom": "Banque", "montant": 90000, "taux_pct": 4, "duree_mois": 60, "deblocage": "2027-01"}
COMPLET = dict(
    offres=[{"nom": "Conseil", "prix": 1200, "ventes": {"2027-01": 1, "2027-07": 6}, "cout_variable_pct": 5},
            {"nom": "Abo", "type": "abonnement", "prix": 49, "ventes": 4, "attrition_pct": 3, "cout_unitaire": 2}],
    charges=[{"nom": "Hébergement", "montant": 600, "periode": "an"}, {"nom": "Paiement", "pct_ca": 1.4},
             {"nom": "Assurance", "montant": 80, "periode": "mois", "tva": False}],
    embauches=[{"nom": "Designer", "brut": 2800, "charges_patronales_pct": 45, "effectif": 1, "debut": "2027-04"}],
    investissements=[{"nom": "Ordinateur", "montant": 2400, "date": "2027-02", "amortissement_mois": 36},
                     {"nom": "Site", "montant": 6000, "date": "2026-07", "amortissement_mois": 24}],
    emprunts=[dict(PRET, premiere_echeance="2027-08"),
              {"nom": "Ancien", "montant": 12000, "taux_pct": 3, "duree_mois": 24, "deblocage": "2026-03"}],
    apports=[{"nom": "Capital", "montant": 10000, "date": "2026-12"},
             {"nom": "Compte courant", "montant": 5000, "date": "2027-03", "type": "compte_courant"},
             {"nom": "Région", "montant": 8000, "date": "2028-02", "type": "subvention"}],
)


class Echeancier(unittest.TestCase):
    def test_cas_de_reference_differe_six_mois(self):
        """90 000 € · 4 % · 60 mois · janvier → août : 6 × 300 € d'intérêts seuls puis 1 657,49 €."""
        l = pv.echeancier(90000, 4, 60, 0, 7)
        self.assertEqual([(i, it, c) for i, it, c in l[:6]], [(i, 300, 0) for i in range(1, 7)])
        self.assertEqual(len(l), 66)
        self.assertEqual({cent(it + c) for _, it, c in l[6:]}, {D("1657.49")})
        self.assertEqual(l[6][0], 7)
        self.assertEqual(l[6][1], 300)                               # le capital entier porte encore intérêt
        self.assertEqual(sum(c for _, _, c in l), 90000)             # le capital est rendu, exactement
        # Oracle indépendant de la ventilation (relecture du 19/11 : un euro déplacé des intérêts de septembre vers
        # ceux d'octobre laissait la suite verte) : chaque mois, intérêts = capital restant × taux / 12.
        restant, r = F(90000), F(4, 1200)
        for _, it, c in l[6:]:
            self.assertEqual(it, restant * r)
            restant -= c
        self.assertEqual(restant, 0)
        self.assertEqual([cent(l[7][1]), cent(l[8][1])], [D("295.48"), D("290.94")])

    def test_sans_differe_et_taux_nul(self):
        l = pv.echeancier(90000, 4, 60, 0)
        self.assertEqual((l[0][0], cent(l[0][1] + l[0][2]), len(l)), (1, D("1657.49"), 60))
        self.assertEqual({c for _, _, c in pv.echeancier(1200, 0, 12, 0)}, {100})

    def test_temoin_premiere_echeance_avant_le_deblocage(self):
        with self.assertRaises(pv.Refus):
            pv.echeancier(1000, 4, 12, 5, 5)

    def test_ligne_sans_deblocage_ecartee_aucun_flux(self):
        r = plan(emprunts=[{k: v for k, v in PRET.items() if k != "deblocage"}])
        self.assertEqual(r["ecartees"], [("emprunts", "Banque", "sans date de déblocage")])
        self.assertEqual(set(r["cumul"]), {0})
        self.assertEqual(r["a_completer"], [])
        self.assertTrue(all("écartée(s)" in pv._csv(t) and "Banque" in pv._csv(t) for t in pv.tableaux(r).values()))


class Charges(unittest.TestCase):
    def test_mensualisation_et_cout_charge(self):
        r = plan(charges=[{"nom": "Supabase", "montant": 600, "periode": "an"}, {"nom": "Stripe", "pct_ca": 1.4}],
                 embauches=[{"nom": "Designer", "brut": 2800, "charges_patronales_pct": 45, "effectif": 1},
                            {"nom": "Dev", "brut": 3600, "charges_patronales_pct": 45, "effectif": 1}])
        self.assertEqual(r["fixes"][0], 50)                          # 600 €/an → 50 €/mois
        self.assertEqual(r["personnel"][0], 9280)                    # 4 060 + 5 220
        self.assertEqual(r["a_completer"], [])                       # variable seule : complète, hors total fixe

    def test_temoin_charge_incomplete_exclue_et_dite(self):
        r = plan(charges=[{"nom": "Loyer", "periode": "mois"}, {"nom": "Net", "montant": 30, "periode": "mois"}],
                 embauches=[{"nom": "Stagiaire", "brut": 600, "effectif": 1}])
        self.assertEqual(r["fixes"][0], 30)
        self.assertEqual(r["personnel"][0], 0)
        self.assertEqual([n for _, n, _ in r["a_completer"]], ["Loyer", "Stagiaire"])
        for nom, t in pv.tableaux(r).items():
            self.assertIn("partiel — 2 à compléter", pv._csv(t), nom)
        self.assertIn("partiel — 2 à compléter", pv.synthese(r, "x"))

    def test_temoin_cle_inconnue_refusee(self):
        with self.assertRaises(pv.Refus):                            # « montent » ne devient pas une charge à zéro
            plan(charges=[{"nom": "Loyer", "montent": 900, "periode": "mois"}])
        with self.assertRaises(pv.Refus):
            plan(charge=[])
        with self.assertRaises(pv.Refus):
            plan(charges=[{"nom": "Loyer", "montant": -5, "periode": "mois"}])
        with self.assertRaises(pv.Refus):
            pv.calculer({"depart": "2027-01", "horizon_mois": 30})


class Tresorerie(unittest.TestCase):
    def test_calcul_a_la_main(self):
        """Capital 10 000 en janvier, emprunt 12 000 à 6 % sur 12 mois, 2 ventes à 1 000 €, 500 € de fixes."""
        r = plan(offres=[{"nom": "O", "prix": 1000, "ventes": 2}], charges=[{"nom": "F", "montant": 500, "periode": "mois"}],
                 apports=[{"nom": "K", "montant": 10000, "date": "2027-01"}],
                 emprunts=[{"nom": "P", "montant": 12000, "taux_pct": 6, "duree_mois": 12, "deblocage": "2027-01"}])
        pmt = F(12000) * F(5, 1000) / (1 - F(1005, 1000) ** -12)
        self.assertEqual(cent(pmt), D("1032.80"))
        self.assertEqual(r["cumul"][0], 23500)                       # 2 000 − 500 + 10 000 + 12 000
        self.assertEqual(r["cumul"][1], 23500 + 1500 - pmt)          # la mensualité sort une fois, entière
        self.assertEqual(r["interets"][1], 60)
        self.assertEqual(cent(r["resultat"][1]), D("1440.00"))       # le résultat, lui, ne porte que les intérêts
        self.assertEqual(r["point_mort"], 0)
        self.assertEqual(r["besoin"], 0)
        self.assertIn("aucun", pv.synthese(r, "x"))

    def test_identite_exploitation_plus_financement(self):
        r = plan(**COMPLET)
        avant = r["ouverture"]
        for i in range(r["N"]):
            self.assertEqual(r["exploitation"][i] + r["financement"][i], r["cumul"][i] - avant, i)   # exact, pas « au centime »
            self.assertEqual(r["exploitation"][i], r["resultat"][i] + r["dotations"][i])
            avant = r["cumul"][i]

    def test_ouverture_et_vraies_dates_d_un_pret_anterieur(self):
        r = plan(**COMPLET)
        ancien = pv.echeancier(12000, 3, 24, -10)
        echu = sum(it + c for i, it, c in ancien if i < 0)
        self.assertEqual(len([1 for i, _, _ in ancien if i < 0]), 9)
        self.assertEqual(r["ouverture"], 12000 + 10000 - 6000 - echu)
        self.assertEqual(r["avant"]["dot"], 6 * 250)              # le site amortit depuis juillet 2026
        self.assertEqual(r["dotations"][0], 250)                     # seules les dotations du plan entrent au résultat
        self.assertEqual(r["capital"][0], ancien[9][2])              # l'échéancier n'est pas ré-ancré au mois 0
        sans = plan()
        self.assertEqual(sans["ouverture"], 0)

    def test_besoin_et_point_bas(self):
        r = plan(charges=[{"nom": "F", "montant": 1000, "periode": "mois"}],
                 offres=[{"nom": "O", "prix": 500, "ventes": {"2027-06": 4}}])
        self.assertEqual((r["besoin"], r["point_bas"]), (5000, 4))
        self.assertEqual(r["point_mort"], 5)
        self.assertIn("5 000,00 € à couvrir, point bas en 2027-05", pv.synthese(r, "x"))

    def test_point_mort_non_calculable(self):
        sans_offre = plan(charges=[{"nom": "F", "montant": 10, "periode": "mois"}])
        self.assertIsNone(sans_offre["point_mort"])
        self.assertIn("**Point mort** : — (aucune offre comptée)", pv.synthese(sans_offre, "x"))
        self.assertIn("Chiffre d'affaires;;—;—", pv._csv(pv.tableaux(sans_offre)["tresorerie"]))
        jamais = plan(offres=[{"nom": "O", "prix": 10, "ventes": 1}], charges=[{"nom": "F", "montant": 100, "periode": "mois"}])
        self.assertIsNone(jamais["point_mort"])
        self.assertIn("jamais atteint sur 36 mois", pv.synthese(jamais, "x"))
        self.assertNotIn("mois 0", pv.synthese(jamais, "x"))

    def test_abonnement_et_paliers(self):
        r = plan(offres=[{"nom": "A", "type": "abonnement", "prix": 10, "ventes": {"2027-02": 10}, "attrition_pct": 10}])
        self.assertEqual(r["ca"][:4], [0, 100, 190, 271])     # 10 · 10×0,9+10 · 19×0,9+10


class Fiscal(unittest.TestCase):
    def test_reconciliation_franchise_sans_is(self):
        r = plan(**COMPLET)
        self.assertEqual(r["tresorerie"], r["cumul"])                # au centime, et même exactement
        self.assertNotIn("TVA collectée", pv._csv(pv.tableaux(r)["tresorerie"]))

    def test_is_bareme_et_paiement_le_quatrieme_mois(self):
        r = plan(offres=[{"nom": "O", "prix": 50000, "ventes": {"2027-12": 1, "2028-01": 0}}], impot_societes=True)
        self.assertEqual(r["exercices"][0]["is"], D("8250.00"))      # 42 500 × 15 % + 7 500 × 25 %
        self.assertEqual([i for i, v in enumerate(r["is_paye"]) if v], [15])
        self.assertEqual(r["exercices"][0]["bilan"]["dette_is"], D(8250))
        self.assertEqual(r["exercices"][1]["bilan"]["dette_is"], 0)
        self.assertEqual(r["tresorerie"][15], r["cumul"][15] - 8250)
        perte = plan(charges=[{"nom": "F", "montant": 10, "periode": "mois"}], impot_societes=True)
        self.assertEqual({e["is"] for e in perte["exercices"]}, {0})

    def test_tva_mensuelle_et_trimestrielle(self):
        h = dict(offres=[{"nom": "O", "prix": 1000, "ventes": 1}], charges=[{"nom": "F", "montant": 100, "periode": "mois"},
                                                                         {"nom": "Assurance", "montant": 50, "periode": "mois", "tva": False}],
                 investissements=[{"nom": "I", "montant": 5000, "date": "2027-02", "amortissement_mois": 0}])
        m = plan(**h, tva={"regime": "mensuel", "taux_pct": 20})
        self.assertEqual(m["tva_reversee"][:5], [0, 180, 0, 0, 0])   # janvier payé en février ; février : crédit de 820
        self.assertEqual(m["tva_reversee"][7], 80)                   # crédit épuisé : 180 × 5 − 820 = 80, payé en août
        self.assertEqual(m["tresorerie"][0], m["cumul"][0] + 180)
        t = plan(**h, tva={"regime": "trimestriel", "taux_pct": 20})
        self.assertEqual(t["tva_reversee"][:7], [0, 0, 0, 0, 0, 0, 80])   # T1 : crédit 460 ; T2 : 540 − 460, payé en juillet
        with self.assertRaises(pv.Refus):
            plan(tva={"regime": "mensuel"})

    def test_bilan_equilibre_dans_toutes_les_configurations(self):
        for regime in pv.REGIMES:
            for avec_is in (False, True):
                r = plan(**COMPLET, tva={"regime": regime, "taux_pct": 20}, impot_societes=avec_is)
                for e in r["exercices"]:
                    self.assertEqual(e["bilan"]["ecart"], 0, (regime, avec_is, e["libelle"]))   # exactement zéro
                    self.assertEqual(e["plan"]["tresorerie_fin"], e["bilan"]["tresorerie"])
                T = pv.tableaux(r)
                nb = lambda s: D(s.replace(",", "."))  # noqa: E731
                pf = {l[0]: l[1:] for l in T["plan-de-financement"] if len(l) > 2}
                lignes = [v for k, v in pf.items() if k not in ("", "Variation de trésorerie", "Trésorerie de fin") and not k.startswith("dont écart")]
                solde = D(0)
                for j, fin in enumerate(pf["Trésorerie de fin"]):    # le plan retombe sur la trésorerie, au centime affiché
                    solde += sum(nb(l[j]) for l in lignes) + nb(pf["dont écart d'arrondi (variation − somme des lignes affichées)"][j])
                    self.assertEqual(solde, nb(fin), (regime, avec_is, j))
                bl = {l[0]: l[1:] for l in T["bilan"] if len(l) > 2}
                for j in range(len(r["exercices"])):                 # les totaux affichés sont la somme des lignes affichées
                    actif = sum(nb(bl[k][j]) for k in ("Immobilisations brutes", "Amortissements cumulés", "Crédit de TVA", "Trésorerie"))
                    self.assertEqual(actif, nb(bl["Total actif"][j]))
                    self.assertEqual(nb(bl["Total actif"][j]) - nb(bl["Total passif"][j]),
                                     nb(bl["Écart d'arrondi de présentation (total actif − total passif affichés)"][j]))

    def test_bilan_calcule_a_la_main(self):
        """Capital 10 000 et machine 2 400 (24 mois) en janvier, prêt 12 000 à 0 % sur 12 mois, 1 000 € de ventes par mois."""
        r = pv.calculer({"depart": "2027-01", "horizon_mois": 12, "offres": [{"nom": "O", "prix": 1000, "ventes": 1}],
                         "apports": [{"nom": "K", "montant": 10000, "date": "2027-01"}],
                         "investissements": [{"nom": "M", "montant": 2400, "date": "2027-01", "amortissement_mois": 24}],
                         "emprunts": [{"nom": "P", "montant": 12000, "taux_pct": 0, "duree_mois": 12, "deblocage": "2027-01"}]})
        b = r["exercices"][0]["bilan"]
        self.assertEqual((b["immos_brutes"], b["amortissements"], b["tresorerie"]), (2400, 1200, 20600))
        self.assertEqual((b["capital"], b["resultats"], b["emprunts"]), (10000, 10800, 1000))
        self.assertEqual((b["actif"], b["passif"], b["ecart"]), (21800, 21800, 0))
        # Témoin : le même plan sans la machine ne donne PAS ce bilan (un flux retiré du calcul se voit).
        sans = pv.calculer({"depart": "2027-01", "horizon_mois": 12, "offres": [{"nom": "O", "prix": 1000, "ventes": 1}],
                            "apports": [{"nom": "K", "montant": 10000, "date": "2027-01"}]})
        self.assertNotEqual(sans["exercices"][0]["bilan"]["actif"], 21800)


class Relecture(unittest.TestCase):
    """Les défauts trouvés par la relecture croisée du 19/11, chacun avec le cas chiffré qui le montrait."""

    def test_investissement_sans_duree_garde_son_decaissement(self):
        r = plan(apports=[{"nom": "K", "montant": 5000, "date": "2027-01"}],
                 investissements=[{"nom": "Machine", "montant": 5000, "date": "2027-01"}], tva={"regime": "mensuel", "taux_pct": 20})
        self.assertEqual((r["investissements"][0], r["cumul"][0]), (5000, 0))       # avant : 0 et 5 000
        self.assertEqual((r["tva_deductible"][0], r["tresorerie"][0]), (1000, -1000))
        self.assertEqual(set(r["dotations"]), {0})                                  # la dotation, elle, reste inconnue
        self.assertEqual([n for _, n, _ in r["a_completer"]], ["Machine"])
        self.assertEqual(r["exercices"][0]["bilan"]["ecart"], 0)
        sans_montant = plan(investissements=[{"nom": "Machine", "date": "2027-01", "amortissement_mois": 12}])
        self.assertEqual(set(sans_montant["investissements"]), {0})                 # témoin : sans montant, aucun flux inventé

    def test_point_mort_a_l_equilibre_exact(self):
        charges = [{"nom": f"C{i}", "montant": 2, "periode": "an"} for i in range(3)]
        r = plan(offres=[{"nom": "O", "prix": "0.5", "ventes": 1}], charges=charges)
        self.assertEqual((r["resultat"][0], r["point_mort"]), (0, 0))               # avant : -1E-28 et « jamais atteint »
        moins = plan(offres=[{"nom": "O", "prix": "0.499", "ventes": 1}], charges=charges)
        self.assertIsNone(moins["point_mort"])                                      # témoin : un millième sous l'équilibre reste négatif
        self.assertLess(moins["resultat"][0], 0)

    def test_totaux_affiches_au_demi_centime(self):
        r = pv.calculer({"depart": "2027-01", "horizon_mois": 12, "offres": [{"nom": "O", "prix": "1000.01", "ventes": 1}],
                         "apports": [{"nom": "K", "montant": 1000, "date": "2026-12"}],
                         "investissements": [{"nom": "I", "montant": "100.03", "date": "2027-01", "amortissement_mois": 24}]})
        bl = {l[0]: l[1:] for l in pv.tableaux(r)["bilan"] if len(l) > 1}
        nb = lambda s: D(s.replace(",", "."))  # noqa: E731
        self.assertEqual(nb(bl["Immobilisations brutes"][0]) + nb(bl["Amortissements cumulés"][0]) + nb(bl["Crédit de TVA"][0])
                         + nb(bl["Trésorerie"][0]), nb(bl["Total actif"][0]))
        ecart = nb(bl["Total actif"][0]) - nb(bl["Total passif"][0])
        self.assertEqual(bl["Écart d'arrondi de présentation (total actif − total passif affichés)"][0], pv._fr(ecart))
        self.assertEqual(bl["Actif − Passif avant arrondi, à régulariser"][0], "0,00")   # le calcul, lui, est exact
        self.assertEqual(r["exercices"][0]["bilan"]["ecart"], 0)

    def test_plan_vide_ne_rend_aucun_zero(self):
        r = plan()
        self.assertTrue(r["vide"])
        s = pv.synthese(r, "x")
        self.assertIn("vide : aucune ligne", s)
        self.assertNotIn("aucun (la trésorerie", s)
        self.assertNotIn("0,00", s)
        for nom, tab in pv.tableaux(r).items():
            if nom != "hypotheses":
                self.assertNotIn("0,00", pv._csv(tab), nom)
        seul = plan(apports=[{"nom": "K", "montant": 100, "date": "2027-01"}])       # témoin : un apport seul est une valeur
        self.assertIn("Trésorerie fin de mois (cumul);0,00;100,00", pv._csv(pv.tableaux(seul)["tresorerie"]))
        self.assertIn("résultat net —", pv.synthese(seul, "x"))                      # mais aucun résultat d'exploitation

    def test_cle_ecrite_sans_valeur_est_une_inconnue(self):
        r = plan(offres=[{"nom": "O", "prix": 100, "ventes": 1, "cout_variable_pct": None}])
        self.assertEqual([n for _, n, _ in r["a_completer"]], ["O"])                 # avant : complète, coût variable à 0
        self.assertEqual(set(r["ca"]), {0})
        r = plan(charges=[{"nom": "Banque", "montant": 30, "periode": "mois", "pct_ca": None}])
        self.assertEqual([n for _, n, _ in r["a_completer"]], ["Banque"])
        self.assertEqual(plan(offres=[{"nom": "O", "prix": 100, "ventes": 1}])["a_completer"], [])   # témoin : clé absente
        partiel = plan(offres=[{"nom": "O", "prix": 1000}], impot_societes=True)
        self.assertIn("Impôt sur les sociétés (sur base partielle)", pv._csv(pv.tableaux(partiel)["compte-de-resultat"]))

    def test_hypotheses_contradictoires_refusees(self):
        for h in ({"charges": False}, {"tva": 0}, {"tva": {"regime": "mensuel", "taux_pct": 200}},
                  {"apports": [{"nom": "K", "montant": 10000, "date": "2027-02-31"}]},
                  {"offres": [{"nom": "O", "prix": 100, "ventes": {"2027-01": 7, "2027-01-01": 1}}]},
                  {"emprunts": [dict(PRET, taux_pct=400)]},
                  {"embauches": [{"nom": "E", "brut": 2000, "charges_patronales_pct": 450, "effectif": 1}]}):
            with self.assertRaises(pv.Refus, msg=str(h)):
                plan(**h)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "business-plans/x/hypotheses.yml"
            f.parent.mkdir(parents=True)
            f.write_text("depart: 2027-01\ncharges:\n  - nom: Loyer\n    montant: 900\n    periode: mois\n    montant: 0\n", encoding="utf-8")
            with self.assertRaises(pv.Refus) as c:
                pv.lire(Path(d), "x")
            self.assertIn("écrite deux fois", str(c.exception))
            f.write_text("depart: 2027-01\ncharges:\n  - nom: Loyer\n    montant: 900\n    periode: mois\n", encoding="utf-8")
            self.assertEqual(pv.calculer(pv.lire(Path(d), "x"))["fixes"][0], 900)    # témoin : le même fichier sans doublon

    def test_differe_a_taux_nul_et_taux_infime(self):
        r = plan(emprunts=[{"nom": "Z", "montant": 1200, "taux_pct": 0, "duree_mois": 12, "deblocage": "2027-01", "premiere_echeance": "2027-08"}])
        self.assertEqual(r["prets"][0]["differe"], 6)                                # avant : 0, différé invisible
        self.assertIn("6 mois de différé sans intérêts (taux nul), puis mensualité de 100,00 € à partir de 2027-08", pv.synthese(r, "x"))
        self.assertEqual([i for i, c in enumerate(r["capital"]) if c][0], 7)
        l = pv.echeancier(1200, F(1, 10 ** 26), 12, 0)                               # avant : DivisionByZero
        self.assertEqual(sum(c for _, _, c in l), 1200)
        self.assertEqual(cent(l[0][1] + l[0][2]), D("100.00"))


class Commande(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_gabarit_puis_tableaux(self):
        f = pv.nouveau(self.d, "Atelier")
        with self.assertRaises(pv.Refus):
            pv.nouveau(self.d, "Atelier")
        r, d = pv.ecrire(self.d, "Atelier")                          # le gabarit vide se calcule : tout est « — »
        self.assertIsNone(r["point_mort"])
        self.assertTrue(r["vide"])
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["bilan.csv", "compte-de-resultat.csv", "hypotheses.csv",
                                                               "plan-de-financement.csv", "synthese.md", "tresorerie.csv"])
        f.write_text(f.read_text(encoding="utf-8").replace("emprunts: []", "emprunts:\n  - {nom: Banque, montant: 90000, taux_pct: 4, duree_mois: 60, deblocage: 2027-01, premiere_echeance: 2027-08}")
                     .replace("depart: ", "depart: 2027-01 #"), encoding="utf-8")
        r, d = pv.ecrire(self.d, "Atelier")
        s = (d / "synthese.md").read_text(encoding="utf-8")
        self.assertIn("90 000,00 €, 6 mois d'intérêts seuls, puis mensualité de 1 657,49 € à partir de 2027-08 🧮", s)
        self.assertEqual(bp.sans_source(s), [])                      # la synthèse se recopie dans le dossier sans refus
        self.assertIn("Intérêts d'emprunt;;0,00;-300,00;", (d / "tresorerie.csv").read_text(encoding="utf-8"))

    def test_ligne_de_commande_et_refus(self):
        cli = [sys.executable, str(ROOT / "socle/previsionnel.py")]
        env = dict(os.environ, SOLO_DONNEES=str(self.d))
        r = subprocess.run(cli + ["atelier", "--racine", str(self.d)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("previsionnel nouveau", r.stdout)
        self.assertEqual(subprocess.run(cli + ["nouveau", "atelier", "--racine", str(self.d)], capture_output=True, text=True, env=env).returncode, 0)
        r = subprocess.run(cli + ["atelier", "--racine", str(self.d)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (self.d / "business-plans/atelier/hypotheses.yml").write_text("depart: 2027-01\nofres: []\n", encoding="utf-8")
        r = subprocess.run(cli + ["atelier", "--racine", str(self.d)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("clé(s) inconnue(s) : ofres", r.stdout)


if __name__ == "__main__":
    unittest.main()
