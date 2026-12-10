"""Vague du lot B (01/12/2026), S54 (Rae) : l'écran du fonds dit le geste, nomme ce qui manque, ne compte qu'une
place pour une section et sa sous-section. Données fictives seulement."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_ecran  # noqa: E402
import fonds_tiers  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO


class Rendu(base.Pour):
    def ecran(self, tache="tarif reliure"):
        return fonds.ecran_pour(fonds.pour(self.d, tache))

    def test_dossiers_autorises_au_lieu_de_collections(self):
        (self.d / PRO / "t.md").write_text("# T\n\n## Tarif reliure\nLe tarif reliure.\n", encoding="utf-8")
        e = self.ecran()
        self.assertNotIn("collection", e)
        self.assertIn("1 dossier autorisé)", e)

    def test_la_ligne_rouvrir_seulement_s_il_y_a_un_passage(self):
        self.assertNotIn("en le rouvrant", self.ecran("zzzqqq introuvable"))
        (self.d / PRO / "t.md").write_text("# T\n\n## Tarif reliure\nLe tarif reliure.\n", encoding="utf-8")
        self.assertIn("en le rouvrant", self.ecran())

    def test_la_source_absente_est_nommee_le_prive_jamais(self):
        (self.d / PRO / "t.md").write_text(base.fiche({"sources": ["notes/devis-2025.md", "famille/x.md"]},
                                                      "# T\n\n## Tarif reliure\nLe tarif reliure.\n"), encoding="utf-8")
        e = self.ecran()
        self.assertIn("source citée introuvable dans le périmètre : notes/devis-2025.md", e)
        self.assertIn("1 source dans un dossier privé (non nommée)", e)
        self.assertNotIn("famille/x.md", e)

    def test_parent_et_sous_section_une_seule_place(self):
        (self.d / PRO / "t.md").write_text("# T\n\n## Tarif reliure\nLe tarif reliure des écoles.\n\n"
                                           "### Deux formules reliure\nLe tarif reliure en deux formules.\n", encoding="utf-8")
        r = fonds.pour(self.d, "tarif reliure")
        chemins = [p for p in r["passages"] if p["chemin"].endswith("t.md")]
        self.assertEqual(len(chemins), 1, [p["ancre"] for p in chemins])
        self.assertEqual([s["ancre"] for s in chemins[0].get("sous", [])], ["deux-formules-reliure"])
        self.assertRegex(fonds_ecran.pour(r), r"↳ sous-section \S+#deux-formules-reliure@[0-9a-f]{12} ")
        self.assertFalse([k for s in chemins[0]["sous"] for k in s if k.startswith("_")])

    def test_s61_la_sous_section_porte_son_repere_et_se_rouvre_sans_fausse_alerte(self):
        """S61 (essai réel du 01/12, dans un assistant créé à partir de solo) : la ligne ↳ ne donnait que #ancre ; le repère recomposé avec
        l'empreinte de la parente faisait dire à `rouvrir` « le passage a changé » sur un passage inchangé."""
        (self.d / PRO / "t.md").write_text("# T\n\n## Tarif reliure\nLe tarif reliure des écoles.\n\n"
                                           "### Deux formules reliure\nLe tarif reliure en deux formules.\n", encoding="utf-8")
        r = fonds.pour(self.d, "tarif reliure")
        sous = next(p for p in r["passages"] if p["chemin"].endswith("t.md"))["sous"][0]
        self.assertRegex(sous["repere"], r"#deux-formules-reliure@[0-9a-f]{12}$")
        self.assertIn(f"↳ sous-section {sous['repere']}", fonds_ecran.pour(r))
        x = fonds.rouvrir(self.d, sous["repere"])
        self.assertTrue(x["trouve"]) ; self.assertFalse(x["change"])
        self.assertIn("deux formules", x["texte"])

    def test_aucune_source_dit_le_geste(self):
        r = {"collections": 0, "usage": "pro", "commande": "python3 scripts/ada.py"}
        self.assertIn("fonds --issues f.yml (geste autoriser", fonds_ecran.pour(r))
        self.assertNotIn("Voir :", fonds_ecran.pour(r))

    def test_le_second_oui_a_sa_commande(self):
        x = {"ok": False, "chemin": "70-organisations", "raison": fonds_tiers.A_CONFIRMER}
        g = fonds._geste(self.d, x, "pro")
        self.assertIn("fonds --issues f.yml (geste autoriser, usage pro, chemin 70-organisations, `tiers: oui`", g)
        self.assertEqual(fonds._geste(self.d, {"ok": True, "chemin": PRO, "raison": ""}, "pro"), "")

    def test_le_prive_nomme_par_l_utilisateur_recoit_la_porte(self):
        (self.d / "compta/acme").mkdir(parents=True)
        with self.assertRaises(fonds.Refus) as e:
            fonds.valider_chemin(self.d, "compta/acme")
        self.assertIn("dossier privé compta/", str(e.exception))
        self.assertIn("fonds ouvrir compta/<entité> --pour compta", str(e.exception))


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Rendu, _n, None)


if __name__ == "__main__":
    unittest.main()
