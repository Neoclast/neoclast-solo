"""Lot 3 de la boussole, T3 (30/11/2026) : l'état porte sur une affirmation et son auteur, jamais sur un passage
entier, et il est recalculé à chaque lecture sur ses appuis. Annoncé ≠ mesuré ; réservé par l'un ≠ accepté par
l'autre. Données fictives seulement."""
import os
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import test_fonds_pour as base  # noqa: E402

MOTS, PRO = base.MOTS, base.PRO

CHIFFRE = "120 élèves formés l'an dernier"


class Etat(base.Pour):
    def marquer(self, affirmation=CHIFFRE, auteur="Lou", appuis=None, etat="a-confirmer", issue="appliquer"):
        appuis = appuis if appuis is not None else [self.repere("relance.md")]
        (self.d / "issues.yml").write_text(yaml.safe_dump({"issue": issue, "geste": "marquer", "usage": "pro",
                                                            "affirmation": affirmation, "auteur": auteur, "etat": etat,
                                                            "appuis": appuis}, allow_unicode=True), encoding="utf-8")
        return self.jouer("socle/fonds.py", "--issues", "issues.yml", "--date", "2026-11-30")

    def repere(self, fin):
        return next(p["repere"] for p in fonds.pour(self.d, MOTS)["passages"] if p["chemin"].endswith(fin))

    def etats(self):
        return {x["affirmation"]: x["etat"] for x in fonds.affirmations(self.d)}

    def test_un_chiffre_marque_ressort_a_confirmer(self):
        r = self.marquer(issue="refuser")
        self.assertIn("refusé", r.stdout)
        self.assertFalse((self.d / fonds.MARQUES).exists())
        self.assertEqual(self.marquer().returncode, 0)
        self.assertEqual(self.etats(), {CHIFFRE: "à confirmer"})
        relance = next(p for p in fonds.pour(self.d, MOTS)["passages"] if p["chemin"].endswith("relance.md"))
        self.assertEqual(relance["affirmations"], [{"affirmation": CHIFFRE, "auteur": "Lou", "etat": "à confirmer"}])
        self.assertIn(f"↳ « {CHIFFRE} » (Lou) — à confirmer", self.jouer("socle/fonds.py", "pour", MOTS).stdout)

    def test_l_appui_retire_rend_l_affirmation_insuffisamment_etayee(self):
        self.assertEqual(self.marquer(affirmation="L'école a demandé une proposition écrite", etat="fait-foi").returncode, 0)
        self.assertEqual(self.marquer(affirmation="Lou a réservé le créneau", appuis=[self.repere("brouillon.md")],
                                      etat="fait-foi").returncode, 0)
        (self.d / PRO / "echanges/relance.md").unlink()                          # l'entrant retiré
        e = self.etats()
        self.assertEqual(e["L'école a demandé une proposition écrite"], "insuffisamment étayée")
        self.assertEqual(e["Lou a réservé le créneau"], "fait foi")              # l'autre reste, attribuée à son auteur

    def test_reserve_par_l_un_n_est_pas_accepte_par_l_autre(self):
        r = self.marquer(affirmation="L'école accepte l'appel", auteur="L'école", etat="fait-foi")
        self.assertEqual(r.returncode, 0)                                         # posée…
        self.assertEqual(self.etats()["L'école accepte l'appel"], "auteur non étayé")   # …mais jamais rendue « fait foi »

    def test_ce_que_l_utilisateur_a_envoye_est_de_lui_sans_auteur_declare(self):
        """Essai T5 (30/11) : une relance envoyée sans champ `auteur` ne pouvait appuyer aucune affirmation."""
        f = self.d / PRO / "echanges/sans-auteur.md"
        f.write_text(base.fiche({"statut": "envoye", "envoye_le": "2026-11-30", "preuve": "copie"},
                                "# Envoi\n\nAtelier de reliure pour l'école, mon offre.\n"), encoding="utf-8")
        (self.d / PRO / "echanges/tiers.md").write_text("# Leur message\n\nAtelier de reliure : l'école accepte.\n",
                                                        encoding="utf-8")
        self.assertEqual(self.marquer(affirmation="Lou a proposé un atelier", appuis=[self.repere("sans-auteur.md")],
                                      etat="fait-foi").returncode, 0)
        self.assertEqual(self.marquer(affirmation="Lou a accepté", appuis=[self.repere("tiers.md")],
                                      etat="fait-foi").returncode, 0)
        e = self.etats()
        self.assertEqual(e["Lou a proposé un atelier"], "fait foi")
        self.assertEqual(e["Lou a accepté"], "auteur non étayé")              # un texte sans auteur n'est pas à elle

    def test_un_appui_qui_change_se_dit(self):
        self.assertEqual(self.marquer(etat="fait-foi").returncode, 0)
        f = self.d / PRO / "echanges/relance.md"
        f.write_text(f.read_text(encoding="utf-8").replace("120", "150"), encoding="utf-8")
        self.assertEqual(self.etats()[CHIFFRE], "marque sur une version antérieure")
        relance = next(p for p in fonds.pour(self.d, MOTS)["passages"] if p["chemin"].endswith("relance.md"))
        self.assertEqual(relance["affirmations"][0]["etat"], "marque sur une version antérieure")

    def test_aucune_marque_hors_du_perimetre(self):
        self.pieges()
        prive = "famille/devoirs/seance.md#seance@0123456789ab"
        for appuis in ([prive], [f"{PRO}/lien-fichier.md#seance@0123456789ab"], ["pas-un-repere"], [],
                       [self.repere("relance.md")[:-1] + "0"]):
            r = self.marquer(appuis=appuis)
            self.assertEqual(r.returncode, 1, f"{appuis} : {r.stdout}")
        self.assertFalse((self.d / fonds.MARQUES).exists())
        self.assertNotIn("famille", (self.d / fonds.MARQUES).read_text() if (self.d / fonds.MARQUES).exists() else "")

    def test_un_registre_d_affirmations_illisible_n_est_pas_reecrit(self):
        (self.d / fonds.MARQUES).parent.mkdir(exist_ok=True)
        (self.d / fonds.MARQUES).write_text("version: 9\naffirmations: []\n", encoding="utf-8")
        self.assertEqual(self.marquer().returncode, 1)
        self.assertEqual((self.d / fonds.MARQUES).read_text(encoding="utf-8"), "version: 9\naffirmations: []\n")


for _n in dir(base.Pour):                       # les témoins de T2 se jouent dans leur fichier, pas une seconde fois ici
    if _n.startswith("test_") and _n not in Etat.__dict__:
        setattr(Etat, _n, None)


if __name__ == "__main__":
    unittest.main()
