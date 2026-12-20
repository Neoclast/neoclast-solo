"""C-075 F et G (solo v0.1.9 lot 4) : un second échange du même jour prend un suffixe ; un canal sans relance pose un
point au lieu d'une relance. Données fictives seulement."""
import importlib
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fonds_pour as base  # noqa: E402

ORGA = "70-organisations/ecole"
JOUR = "2026-12-01"
INVITE = {"statut": "envoye", "type_echange": "linkedin", "canal": "linkedin", "envoye_le": JOUR, "preuve": "écran",
          "relance_le": "2026-12-11", "resume": "Invitation", "organisation": "[[ecole]]"}


class Suite(base.Pour):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        patch.start()
        self.addCleanup(patch.stop)
        global fiches
        fiches = importlib.import_module("fiches")
        (self.d / ORGA / "echanges").mkdir(parents=True)

    def poser(self, **champs):
        return fiches.nouvelle(self.d, "echange", {**INVITE, **champs}, JOUR, "Bonjour.\n")

    def test_g_le_second_du_meme_jour_prend_son_destinataire_puis_son_rang(self):
        a = self.poser(destinataire="[[claire-tapir]]")
        b = self.poser(destinataire="[[paul-loutre]]")
        c = self.poser(destinataire="contact@ecole.example")
        self.assertEqual([p.name for p in (a, b, c)],
                         ["20261201_linkedin.md", "20261201_linkedin_paul-loutre.md", "20261201_linkedin_contact.md"])
        for dest in ("[[paul-loutre]]", "[[claire-tapir]]"):                             # le même destinataire : refusé
            with self.assertRaisesRegex(fiches.Refus, "existe déjà"):
                self.poser(destinataire=dest)
        self.assertEqual(len(list((self.d / ORGA / "echanges").glob("*.md"))), 3)
        d = self.poser(destinataire="contact@autre.example")                             # même nom court : son rang
        self.assertEqual(d.name, "20261201_linkedin_2.md")
        self.assertEqual(fiches.lire(a)[0]["destinataire"], "[[claire-tapir]]")          # le premier n'a pas bougé

    def test_f_un_point_tient_lieu_de_relance_et_se_montre_comme_point(self):
        champs = {k: v for k, v in INVITE.items() if k != "relance_le"}
        with self.assertRaisesRegex(fiches.Refus, "relance_le"):                         # témoin : ni l'un ni l'autre
            fiches.nouvelle(self.d, "echange", {**champs, "destinataire": "[[rh]]"}, JOUR, "Bonjour.\n")
        f = fiches.nouvelle(self.d, "echange", {**champs, "destinataire": "[[rh]]", "point_le": "2026-12-11"}, JOUR, "Bonjour.\n")
        rel = str(f.relative_to(self.d))
        dues = fiches.relances({"echange": [(rel, fiches.lire(f)[0])]}, {rel}, "2026-12-11")
        self.assertEqual([q for _, q, _, _ in dues], ["point, sans relance · [[rh]]"])

    def test_f_le_reglage_par_canal_existe_et_vide_par_defaut(self):
        import yaml
        self.assertEqual(yaml.safe_load((ROOT / "templates/config/relances.yml").read_text(encoding="utf-8"))["sans_relance"], [])

    def test_e_l_exception_declaree_a_sans_relance_gagne(self):
        """C-080 E : la plateforme reçoit un point, sauf la catégorie d'organisme relancée quand même."""
        import relance
        conf = {"sans_relance": ["plateforme"], "sans_relance_sauf": ["organisme_formation"]}
        self.assertEqual(relance.mode(conf, "plateforme", "organisme_formation"), "relance")
        self.assertEqual(relance.mode(conf, "plateforme", "entreprise"), "point")               # témoin : hors exception
        self.assertEqual(relance.mode({"sans_relance": ["plateforme"]}, "plateforme", "organisme_formation"), "point")
        self.assertEqual(relance.mode(conf, "email_pro", "entreprise"), "relance")               # un canal ordinaire


    def test_la_relance_est_une_strategie_par_scenario_canal_et_cas(self):
        """Le fondateur, 20/12 : « relancer dans quel cas, sur quel scénario, avec quel canal »."""
        import relance
        regles = ["emploi plateforme : point J+10", "emploi plateforme organisme_formation contact : relance J+7",
                  "clients * : relance J+5 J+12", "* email : relance J+7 J+14"]
        p = fiches.nouvelle(self.d, "strategie", {"nom": "Ma recherche", "statut": "active", "decision": "« ok » (20/12)", "resume": "r",
                                                  "relances": regles}, JOUR, "Pourquoi.\n")
        self.assertEqual(fiches.lire(p)[0]["relances"], regles)                          # la fiche garde ses règles
        conf = {"delais": {"organisme": 7, "offre": 10}, "relance_2": {"offre": 7}}
        d = lambda *a, **k: relance.decider(self.d, conf, *a, **k)
        self.assertEqual(d("emploi", "plateforme")["alors"], "point")
        self.assertEqual(d("emploi", "plateforme", {"organisme_formation", "contact"})["delais"], [7])   # le cas précis gagne
        self.assertEqual(d("emploi", "plateforme", {"organisme_formation"})["alors"], "point")   # témoin : sans contact
        self.assertEqual(d("clients", "plateforme")["delais"], [5, 12])                    # un autre scénario, sa règle
        self.assertIn("stratégie", d("missions", "email")["pourquoi"])
        r = d("missions", "salon", genre="offre")                                          # aucune règle : l'ancien réglage
        self.assertEqual((r["alors"], r["delais"]), ("relance", [10, 7]))
        self.assertIn("config/relances.yml", r["pourquoi"])
        with self.assertRaises(fiches.Refus):                                              # une règle illisible est refusée
            fiches.nouvelle(self.d, "strategie", {"nom": "Autre", "statut": "active", "decision": "x", "resume": "r",
                                                  "relances": ["relancer partout"]}, JOUR, "x\n")

if __name__ == "__main__":
    unittest.main()
