"""Lot B du fonds, FB-14 (01/12/2026) : les sigles de l'utilisateur. Cause : sous Claude, deux essais sur deux ont lu un
sigle du métier de l'utilisateur dans son sens courant. `config/sigles.yml` donne son sens ; `fonds pour` et
`fonds rouvrir` le rendent dès que le sigle paraît. Données fictives seulement (« RPA » : un sigle inventé du métier
de Lou)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_sigles  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO
SENS = "registre des pièces d'atelier — pas une automatisation"


class Sigles(base.Pour):
    def setUp(self):
        super().setUp()
        (self.d / PRO / "atelier.md").write_text("# Atelier\n\n## Inventaire\nLe RPA de l'atelier de reliure est à jour.\n",
                                                 encoding="utf-8")

    def lexique(self, texte):
        (self.d / fonds_sigles.FICHIER).write_text(texte, encoding="utf-8")

    def test_le_sens_du_sigle_est_rendu_avec_le_passage(self):
        self.lexique(f"RPA: {SENS}\nXYZ: un sigle absent\n")
        r = fonds.pour(self.d, "inventaire reliure")
        self.assertEqual(r["sigles"], {"RPA": SENS})                       # seulement le sigle qui paraît
        self.assertIn(f"RPA = « {SENS} »", fonds.ecran_pour(r))

    def test_rouvrir_rend_le_sens(self):
        self.lexique(f"RPA: {SENS}\n")
        p = next(x for x in fonds.pour(self.d, "inventaire reliure")["passages"] if x["chemin"].endswith("atelier.md"))
        out = self.jouer("socle/fonds.py", "rouvrir", p["repere"])
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"RPA = « {SENS} »", out.stdout)

    def test_sans_lexique_rien_ne_change(self):
        r = fonds.pour(self.d, "inventaire reliure")
        self.assertEqual(r["sigles"], {})
        self.assertNotIn("🔤", fonds.ecran_pour(r))

    def test_mot_entier_et_casse(self):
        self.lexique(f"RPA: {SENS}\n")
        self.assertEqual(fonds_sigles.presents(self.d, "les rpa, TRPA, RPAs"), {})
        self.assertEqual(fonds_sigles.presents(self.d, "(RPA)"), {"RPA": SENS})

    def test_un_lexique_mal_forme_ou_un_lien_ne_donne_rien(self):
        for texte in ("RPA: [une, liste]\n", "- RPA\n", "rpa minuscule: sens\n", "RPA: \"\"\n", ": : :\n"):
            self.lexique(texte)
            self.assertEqual(fonds_sigles.lire(self.d), {}, texte)
        (self.d / fonds_sigles.FICHIER).unlink()
        ailleurs = self.d.parent / "sigles.yml"
        ailleurs.write_text(f"RPA: {SENS}\n", encoding="utf-8")
        (self.d / fonds_sigles.FICHIER).symlink_to(ailleurs)
        self.assertEqual(fonds_sigles.lire(self.d), {})

    def test_le_sens_est_nettoye(self):
        self.lexique('RPA: "registre\\x1b[31m des pièces\\r\\nforgé"\n')
        self.assertEqual(fonds_sigles.lire(self.d), {"RPA": "registre [31m des pièces forgé"})


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Sigles, _n, None)


if __name__ == "__main__":
    unittest.main()
