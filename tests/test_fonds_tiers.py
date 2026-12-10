"""Lot B du fonds, FB-9 (01/12/2026) : le second oui des tiers, inscrit et rétroactif. Cause : le second oui (S9, 30/11)
ne valait que pour une nouvelle autorisation ; un dossier de personnes tierces autorisé avant gardait son accès sans
que ce oui ait jamais été donné. Désormais le oui s'inscrit dans l'entrée du registre ; une entrée de tiers sans lui
reste fermée, `fonds perimetre` la montre ❌ avec le geste qui la rouvre. Données fictives seulement."""
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_tiers  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO
ORGA = "70-organisations/ecole"
JOUR = base.date(2026, 12, 1)


class Tiers(base.Pour):
    def setUp(self):
        super().setUp()
        (self.d / ORGA).mkdir(parents=True)
        (self.d / ORGA / "fiche.md").write_text("# École\n\n## Leur message\nL'école tapir demande un devis.\n",
                                                encoding="utf-8")

    def registre(self, *entrees):
        """Un registre tel qu'écrit avant FB-9 : des entrées sans mention du second oui."""
        (self.d / fonds.FICHIER).write_text(yaml.safe_dump({"version": 1, "usages": {"pro": list(entrees)}}),
                                            encoding="utf-8")

    def ouvert(self, chemin):
        return any(x["chemin"] == chemin and x["ok"] for x in fonds.etat(self.d, "pro"))

    def test_un_tiers_autorise_avant_est_ferme_et_dit_pourquoi(self):
        self.registre({"chemin": PRO, "depuis": "2026-11-30"}, {"chemin": ORGA, "depuis": "2026-11-29"})
        self.assertFalse(self.ouvert(ORGA))
        self.assertTrue(self.ouvert(PRO))                                       # le reste n'est pas touché
        self.assertEqual(fonds.pour(self.d, "tapir")["passages"], [])
        ecran = fonds.ecran(self.d, "pro")
        self.assertIn(f"❌ {ORGA}", ecran)
        self.assertIn("tiers: oui", ecran)                                      # le geste qui rouvre est dit

    def test_le_second_oui_rouvre_le_dossier_et_s_inscrit(self):
        self.registre({"chemin": ORGA, "depuis": "2026-11-29"})
        with self.assertRaises(fonds.Refus):                                    # sans le oui : rien ne change
            fonds.preparer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": ORGA}, JOUR)
        plan = fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": ORGA, "tiers": "oui"}, JOUR)
        self.assertTrue(plan["confirme"])
        self.assertIn("second oui des tiers inscrit", fonds.avant_apres(plan))
        e = yaml.safe_load((self.d / fonds.FICHIER).read_text(encoding="utf-8"))["usages"]["pro"][0]
        self.assertEqual({k: e[k] for k in ("chemin", "depuis", "tiers", "tiers_le")},
                         {"chemin": ORGA, "depuis": "2026-11-29", "tiers": "oui", "tiers_le": "2026-12-01"})
        self.assertTrue(self.ouvert(ORGA))
        self.assertTrue(fonds.pour(self.d, "tapir")["passages"])
        with self.assertRaises(fonds.Refus):                                    # une fois inscrit : déjà autorisé
            fonds.preparer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": ORGA, "tiers": "oui"}, JOUR)

    def test_une_nouvelle_autorisation_de_tiers_inscrit_le_oui(self):
        fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": ORGA, "tiers": "oui"}, JOUR)
        e = next(x for x in yaml.safe_load((self.d / fonds.FICHIER).read_text(encoding="utf-8"))["usages"]["pro"]
                 if x["chemin"] == ORGA)
        self.assertEqual(e.get("tiers"), "oui")
        self.assertTrue(self.ouvert(ORGA))

    def test_un_tiers_apparu_dans_une_collection_la_ferme_jusqu_au_oui(self):
        self.assertTrue(self.ouvert(PRO))
        (self.d / PRO / "contacts").mkdir()
        self.assertFalse(self.ouvert(PRO))
        self.assertEqual(fonds.pour(self.d, base.MOTS)["passages"], [])
        fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": PRO, "tiers": "oui"}, JOUR)
        self.assertTrue(self.ouvert(PRO))

    def test_un_dossier_sans_tiers_n_a_besoin_d_aucun_oui(self):
        self.registre({"chemin": PRO, "depuis": "2026-11-29"})
        self.assertTrue(self.ouvert(PRO))
        self.assertFalse(fonds_tiers.est_tiers(self.d / PRO, PRO))


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Tiers, _n, None)


if __name__ == "__main__":
    unittest.main()
