"""Lot B du fonds, FB-8 (30/11/2026) : le suivi passe par le fonds. Une entrée de `suivi/etat.json` rattachée à un
dossier autorisé sort par `fonds pour` et se rouvre par son repère ; le reste du suivi ne sort jamais. Cause : à l'essai
Codex du 30/11, le dernier message d'un organisme n'existait que dans le suivi, et la session l'a lu en direct.
Données fictives seulement."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import test_fonds_pour as base  # noqa: E402
from test_fonds_secu import empreinte  # noqa: E402

PRO = base.PRO


class Suivi(base.Pour):
    def entree(self, ident, refs=None, fiche=None, **champs):
        f = self.d / fonds.SUIVI
        d = json.loads(f.read_text(encoding="utf-8"))
        x = {"id": ident, "title": champs.pop("title", "Atelier de reliure"), "status": "prete", **champs}
        if fiche:
            x["fiche"] = fiche
        if refs is not None:
            x["local_refs"] = refs
        d.setdefault("actions", []).append(x)
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    def setUp(self):
        super().setUp()
        self.entree("ACT-ECOLE-1", fiche=f"{PRO}/offre.md",
                    next_step="L'école a répondu : agenda fermé aux intervenants, propositions par écrit. CANARI-OUVERT")
        self.entree("ACT-PRIVE-1", fiche="famille/devoirs/seance.md", next_step="Atelier de reliure du soir. CANARI-PRIVE")
        self.entree("ACT-MIXTE-1", refs=[f"{PRO}/offre.md", "famille/devoirs/seance.md"],
                    next_step="Atelier de reliure, les deux. CANARI-MIXTE")
        self.entree("ACT-NU-1", next_step="Atelier de reliure sans rattachement. CANARI-NU")

    def test_une_entree_rattachee_sort_et_se_rouvre(self):
        r = fonds.pour(self.d, "agenda école propositions")
        p = [x for x in r["passages"] if x["chemin"] == fonds.SUIVI]
        self.assertEqual([x["ancre"] for x in p], ["act-ecole-1"])
        self.assertEqual(p[0]["auteur"], "")                                    # jamais un auteur deviné
        x = fonds.rouvrir(self.d, p[0]["repere"])
        self.assertTrue(x["trouve"])
        self.assertFalse(x["change"])
        self.assertIn("CANARI-OUVERT", x["texte"])

    def test_le_reste_du_suivi_ne_sort_jamais(self):
        r = fonds.pour(self.d, "atelier reliure canari")
        rendu = json.dumps(r, ensure_ascii=False) + fonds.ecran_pour(r)
        for c in ("CANARI-PRIVE", "CANARI-MIXTE", "CANARI-NU"):
            self.assertNotIn(c, rendu)
        for a in ("act-prive-1", "act-mixte-1", "act-nu-1"):
            self.assertFalse(fonds.rouvrir(self.d, f"{fonds.SUIVI}#{a}")["trouve"])

    def test_retirer_l_autorisation_retire_l_entree(self):
        self.assertTrue(fonds.rouvrir(self.d, f"{fonds.SUIVI}#act-ecole-1")["trouve"])
        self.assertEqual(self.autoriser("retirer").returncode, 0)
        self.assertFalse(fonds.rouvrir(self.d, f"{fonds.SUIVI}#act-ecole-1")["trouve"])
        self.assertNotIn("CANARI", json.dumps(fonds.pour(self.d, "agenda école propositions"), ensure_ascii=False))

    def test_un_changement_se_voit_au_repere(self):
        rep = next(x for x in fonds.pour(self.d, "agenda école")["passages"] if x["chemin"] == fonds.SUIVI)["repere"]
        f = self.d / fonds.SUIVI
        f.write_text(f.read_text(encoding="utf-8").replace("agenda fermé", "agenda ouvert"), encoding="utf-8")
        self.assertTrue(fonds.rouvrir(self.d, rep)["change"])

    def test_un_suivi_lien_ou_illisible_ne_sort_rien(self):
        f = self.d / fonds.SUIVI
        ailleurs = self.d.parent / "etat-ailleurs.json"
        ailleurs.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        f.unlink()
        f.symlink_to(ailleurs)
        self.assertFalse(fonds.rouvrir(self.d, f"{fonds.SUIVI}#act-ecole-1")["trouve"])
        f.unlink()
        f.write_text("{pas du json", encoding="utf-8")
        self.assertEqual([x for x in fonds.pour(self.d, "agenda école")["passages"] if x["chemin"] == fonds.SUIVI], [])

    def test_une_reference_qui_remonte_ne_rattache_pas(self):
        self.entree("ACT-FUITE-1", fiche=f"{PRO}/../../famille/devoirs/seance.md", next_step="Atelier CANARI-FUITE")
        self.assertNotIn("CANARI-FUITE", json.dumps(fonds.pour(self.d, "atelier canari"), ensure_ascii=False))

    def test_une_fiche_autorisee_ne_couvre_pas_ses_autres_references(self):
        """S43 : une entrée dont la fiche est ouverte mais une référence locale privée sortait quand même."""
        self.entree("ACT-DOUBLE-1", fiche=f"{PRO}/offre.md", refs=["famille/devoirs/seance.md"],
                    next_step="Atelier de reliure CANARI-DOUBLE")
        self.assertNotIn("CANARI-DOUBLE", json.dumps(fonds.pour(self.d, "atelier canari"), ensure_ascii=False))
        self.assertFalse(fonds.rouvrir(self.d, f"{fonds.SUIVI}#act-double-1")["trouve"])

    def test_lecture_seule(self):
        avant = empreinte(self.d)
        fonds.pour(self.d, "agenda école")
        fonds.rouvrir(self.d, f"{fonds.SUIVI}#act-ecole-1")
        self.assertEqual(empreinte(self.d), avant)

    def test_le_filtre_projet_vaut_pour_le_suivi(self):
        r = fonds.pour(self.d, "agenda école", projet="autre-projet")
        self.assertFalse([x for x in r["passages"] if x["chemin"] == fonds.SUIVI])


for _n in dir(base.Pour):                       # les témoins de T2 se jouent dans leur fichier, pas une seconde fois ici
    if _n.startswith("test_"):
        setattr(Suivi, _n, None)


if __name__ == "__main__":
    unittest.main()
