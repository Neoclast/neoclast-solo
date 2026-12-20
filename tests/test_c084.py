"""C-084 B (solo v0.1.13) : une offre fermée aux candidatures se clôt, sans échange ni dossier. Données fictives."""
import importlib
import json
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fonds_pour as base  # noqa: E402

J = date(2026, 12, 20)


class OffreFermee(base.Pour):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        patch.start()
        self.addCleanup(patch.stop)
        global fiches, opportunite
        fiches = importlib.import_module("fiches")
        opportunite = importlib.import_module("opportunite")
        fiches.nouvelle(self.d, "organisation", {"nom": "Réseau Tapir", "categorie": "entreprise", "slug": "reseau-tapir",
                                                 "resume": "Un réseau de formateurs"}, J.isoformat())
        self.rel = str(fiches.nouvelle(self.d, "opportunite", {
            "organisation": "[[reseau-tapir]]", "poste": "Formateur", "resume": "Formateur — Réseau Tapir",
            "posture": "salarie", "contrat": "a_confirmer", "source": "linkedin", "etape": "reperee",
            "prochaine_action": "monter le dossier", "echeance": "2026-12-21"}, J.isoformat()).relative_to(self.d))

    def test_une_offre_fermee_se_clot_sans_dossier(self):
        manques = opportunite.verifier(self.d, self.rel, J)
        self.assertTrue(any(m.startswith("ANNONCE") for m in manques), manques)          # témoin : ouverte, il manque tout
        with self.assertRaises(fiches.Refus):
            opportunite.fermer(self.d, self.rel, "  ", J)                                   # sans raison : refusé
        ligne = opportunite.fermer(self.d, self.rel, "« Les candidatures ne sont pas acceptées »", J)
        self.assertIn("offre fermée", ligne)
        fm = fiches.lire(self.d / self.rel)[0]
        self.assertEqual((fm["etape"], fm["statut"]), ("refusee", "close"))
        self.assertEqual(opportunite.verifier(self.d, self.rel, J), [])
        self.assertTrue((self.d / "70-organisations/reseau-tapir/_fiche.md").exists())     # l'organisme reste


if __name__ == "__main__":
    unittest.main()
