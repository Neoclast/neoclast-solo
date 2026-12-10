"""Lot B du fonds, FB-4 (01/12/2026) : les marques « à confirmer » déjà écrites dans les fichiers. Cause (carnet L9) :
l'instance les écrivait sous plusieurs formes (section, champ de fiche, note) et `fonds pour` les rendait comme du
texte ordinaire. Chaque passage rend désormais ses marques. Données fictives seulement."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_ouvert  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO


class Ouvert(base.Pour):
    def passage(self, ancre):
        return next(p for p in fonds.pour(self.d, "tarif reliure")["passages"] if p["ancre"] == ancre)

    def test_les_trois_formes_sont_rendues(self):
        (self.d / PRO / "fiche.md").write_text(base.fiche({"tarif": "Non affiché, à confirmer"},
                                               "# Fiche\n\n## Tarif de la reliure\nLe tarif suit la grille.\n\n"
                                               "## À confirmer\nLe tarif horaire de la reliure.\n\n"
                                               "## Note\nTarif reliure : 40 € (non vérifié auprès de l'école).\n"),
                                               encoding="utf-8")
        self.assertIn("champ tarif : Non affiché, à confirmer", self.passage("tarif-de-la-reliure")["ouvert"])
        self.assertTrue(any("À confirmer" in x for x in self.passage("a-confirmer")["ouvert"]))
        self.assertTrue(any("non vérifié" in x for x in self.passage("note")["ouvert"]))
        self.assertIn("⚑ marqué dans le fichier : « ", fonds.ecran_pour(fonds.pour(self.d, "tarif reliure")))  # S40

    def test_un_verbe_n_est_pas_une_marque(self):
        self.assertEqual(fonds_ouvert.releve("Apprendre à vérifier ce que l'outil produit.\n"
                                             "La date sert à vérifier un retour.\nUne pratique confirmée.\n"), [])
        self.assertEqual(len(fonds_ouvert.releve("à vérifier avant d'accepter\n(à vérifier)\nfaits à vérifier.\n")), 3)

    def test_sans_marque_rien(self):
        (self.d / PRO / "net.md").write_text("# Net\n\n## Tarif reliure\nLe tarif est de 40 €.\n", encoding="utf-8")
        self.assertEqual(self.passage("tarif-reliure")["ouvert"], [])
        self.assertNotIn("⚑", fonds.ecran_pour(fonds.pour(self.d, "tarif reliure")))

    def test_la_marque_reste_visible_dans_une_ligne_longue(self):
        x = fonds_ouvert.releve("mot " * 60 + "et ce chiffre est à confirmer par Lou.")[0]
        self.assertIn("à confirmer par Lou", x)
        self.assertLessEqual(len(x), fonds_ouvert.LONGUEUR + 2)


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Ouvert, _n, None)


class Cout(base.Pour):
    """S51 : marques et extrait pour les seuls passages rendus ; l'instance lue une fois par recherche."""
    def test_le_releve_ne_tourne_que_pour_les_passages_rendus(self):
        for i in range(fonds.MAX_PASSAGES + 6):
            (self.d / PRO / f"n{i:02d}.md").write_text(f"# Note {i}\n\n## Tarif reliure\nLe tarif reliure {i}.\n",
                                                       encoding="utf-8")
        from unittest import mock
        import fonds_auteur
        vrai = fonds_ouvert.releve
        with mock.patch.object(fonds_ouvert, "releve", side_effect=vrai) as r, \
                mock.patch.object(fonds_auteur, "_lire_protagoniste", side_effect=fonds_auteur._lire_protagoniste) as lp:
            fonds_auteur._PROTAGONISTE.clear()
            x = fonds.pour(self.d, "tarif reliure")
        self.assertEqual(r.call_count, len(x["passages"]))
        self.assertGreater(x["autres"], 0)
        self.assertLessEqual(lp.call_count, 1)
        self.assertTrue(all("extrait" in p and "ouvert" in p and "_sec" not in p for p in x["passages"]))


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Cout, _n, None)


class Borne(unittest.TestCase):
    def test_une_ligne_longue_se_releve_en_temps_lineaire(self):
        """S32 : la position de la marque se recalait préfixe par préfixe — 80 000 signes = 30 s."""
        import time
        ligne = "é" * 200_000 + " à confirmer"
        t0 = time.monotonic()
        out = fonds_ouvert.releve(ligne)
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertTrue(out and "à confirmer" in out[0], out)
        self.assertIn("à confirmer", fonds_ouvert.releve("Prix : à confirmer avec l'école.")[0])

if __name__ == "__main__":
    unittest.main()
