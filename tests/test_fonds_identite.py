"""Lot B du fonds, FB-3 (01/12/2026) : l'identité du dossier autorisé. Cause (sécurisation du 30/11, S18) :
l'autorisation tenait au nom ; un dossier privé renommé sous un nom autorisé s'ouvrait. Désormais l'autorisation
retient l'identité du dossier ; un autre dossier sous le même nom reste fermé jusqu'au geste `autoriser`. Données
fictives seulement."""
import shutil
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_entree  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO
JOUR = base.date(2026, 12, 1)


class Identite(base.Pour):
    def entree(self):
        return yaml.safe_load((self.d / fonds.FICHIER).read_text(encoding="utf-8"))["usages"]["pro"][0]

    def ouvert(self):
        return next(x for x in fonds.etat(self.d, "pro") if x["chemin"] == PRO)

    def remplacer(self):
        """Le dossier autorisé disparaît ; un autre (un carnet personnel, ses mots) prend son nom."""
        shutil.rmtree(self.d / PRO)
        autre = self.d / "carnet-perso"
        autre.mkdir()
        (autre / "note.md").write_text("# Note\n\n" + base.MOTS + " : ma note personnelle.\n", encoding="utf-8")
        autre.rename(self.d / PRO)

    def test_l_autorisation_inscrit_l_identite(self):
        self.assertEqual(self.entree()["identite"], fonds_entree.identite(self.d / PRO))
        self.assertTrue(self.ouvert()["ok"])
        self.assertEqual(self.ouvert()["raison"], "")

    def test_un_autre_dossier_sous_le_nom_autorise_reste_ferme(self):
        self.remplacer()
        x = self.ouvert()
        self.assertFalse(x["ok"])
        self.assertIn("n'est plus le dossier autorisé", x["raison"])
        with self.compteur() as vus:
            self.assertEqual(fonds.pour(self.d, base.MOTS)["passages"], [])
        self.assertFalse(any(v.name == "note.md" for v in vus))                 # ni rendu ni ouvert

    def test_le_geste_autoriser_reconfirme_le_dossier(self):
        self.remplacer()
        plan = fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": PRO}, JOUR)
        self.assertIn("reconfirmé tel qu'il est", fonds.avant_apres(plan))
        self.assertTrue(self.ouvert()["ok"])
        with self.assertRaises(fonds.Refus):                                    # une fois reconfirmé : déjà autorisé
            fonds.preparer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": PRO}, JOUR)

    def test_une_entree_d_avant_reste_ouverte_et_signalee(self):
        e = self.entree()
        del e["identite"]
        (self.d / fonds.FICHIER).write_text(yaml.safe_dump({"version": 1, "usages": {"pro": [e]}}), encoding="utf-8")
        x = self.ouvert()
        self.assertTrue(x["ok"])
        self.assertIn("identité non inscrite", fonds.ecran(self.d, "pro"))
        plan = fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": PRO}, JOUR)
        self.assertIn("identité du dossier inscrite", fonds.avant_apres(plan))
        self.assertEqual(self.ouvert()["raison"], "")


    def test_une_identite_mal_formee_ferme(self):
        """S50 : `identite: null` (ou un nombre) se lisait « pas d'identité », donc ouvert."""
        for v in (None, 12, ["x"]):
            with self.subTest(v=v):
                e = {**self.entree(), "identite": v}
                (self.d / fonds.FICHIER).write_text(yaml.safe_dump({"version": 1, "usages": {"pro": [e]}}),
                                                    encoding="utf-8")
                self.assertFalse(self.ouvert()["ok"])
                self.assertEqual(fonds.pour(self.d, base.MOTS)["passages"], [])

for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Identite, _n, None)


if __name__ == "__main__":
    unittest.main()
