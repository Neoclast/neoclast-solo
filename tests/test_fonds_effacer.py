"""Lot B du fonds, FB-10 (01/12/2026) : les affirmations ont une fin. Cause (sécurisation du 30/11, S21) : une
affirmation nominative posée ne s'effaçait jamais, ni seule ni avec le dossier qui l'appuyait ; un `.yml` du
périmètre était lu (un secret en clair possible). Désormais : geste `demarquer`, purge au `retirer`, `.yml` hors du
parcours. Données fictives seulement."""
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import test_fonds_etat as etat  # noqa: E402

PRO, MOTS, CHIFFRE = etat.PRO, etat.MOTS, etat.CHIFFRE
JOUR = etat.base.date(2026, 12, 1)


class Effacer(etat.Etat):
    def issue(self, **d):
        (self.d / "issues.yml").write_text(yaml.safe_dump({"issue": "appliquer", "usage": "pro", **d}, allow_unicode=True),
                                           encoding="utf-8")
        return self.jouer("socle/fonds.py", "--issues", "issues.yml", "--date", "2026-12-01")

    def test_demarquer_efface_l_affirmation_et_elle_seule(self):
        self.assertEqual(self.marquer().returncode, 0)
        self.assertEqual(self.marquer(affirmation="Deux heures d'atelier").returncode, 0)
        r = self.issue(geste="demarquer", affirmation=CHIFFRE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(list(self.etats()), ["Deux heures d'atelier"])
        r = self.issue(geste="demarquer", affirmation=CHIFFRE)                  # plus rien à effacer : dit
        self.assertNotEqual(r.returncode, 0)

    def test_retirer_le_dossier_efface_les_affirmations_qu_il_appuie(self):
        self.assertEqual(self.marquer().returncode, 0)
        plan = fonds.appliquer(self.d, {"geste": "retirer", "usage": "pro", "chemin": PRO}, JOUR)
        self.assertEqual(plan["purge"], 1)
        self.assertIn("1 affirmation(s) appuyée(s) sur ce dossier effacée(s)", fonds.avant_apres(plan))
        self.assertEqual(fonds.affirmations(self.d), [])
        self.assertEqual(yaml.safe_load((self.d / fonds.MARQUES).read_text(encoding="utf-8"))["affirmations"], [])

    def test_un_registre_illisible_n_empeche_pas_de_retirer(self):
        (self.d / fonds.MARQUES).parent.mkdir(exist_ok=True)
        (self.d / fonds.MARQUES).write_text("version: 1\naffirmations: [ {cassé\n", encoding="utf-8")
        plan = fonds.appliquer(self.d, {"geste": "retirer", "usage": "pro", "chemin": PRO}, JOUR)
        self.assertEqual(plan["apres"], [])
        self.assertIn("cassé", (self.d / fonds.MARQUES).read_text(encoding="utf-8"))   # rien réécrit par-dessus

    def poser_appuis(self, *appuis):
        self.assertEqual(self.marquer().returncode, 0)
        d = yaml.safe_load((self.d / fonds.MARQUES).read_text(encoding="utf-8"))
        d["affirmations"][0]["appuis"] = list(appuis)
        (self.d / fonds.MARQUES).write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")

    def test_la_purge_juge_chaque_appui(self):
        """S45 : un appui du suivi rattaché au dossier retiré n'était jamais purgé ; un appui écrit en NFD non plus ;
        une affirmation encore appuyée sur un autre dossier autorisé l'était à tort."""
        import json
        import unicodedata
        autre = self.d / "40-catalogue"
        autre.mkdir()
        (autre / "grille.md").write_text("# Grille\n\nDeux heures.\n", encoding="utf-8")
        fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": "40-catalogue"}, JOUR)
        (self.d / fonds.SUIVI).write_text(json.dumps({"actions": [{"id": "ACT-1", "title": "x",
                                          "fiche": f"{PRO}/offre.md"}]}), encoding="utf-8")
        cas = ((f"{fonds.SUIVI}#act-1@abc",), (unicodedata.normalize("NFD", f"{PRO}/école.md#x"),),
               (f"{PRO}/offre.md#x", "40-catalogue/grille.md#grille"))
        for appuis, purge in zip(cas, (1, 1, 0)):
            with self.subTest(appuis=appuis):
                self.poser_appuis(*appuis)
                plan = fonds.preparer(self.d, {"geste": "retirer", "usage": "pro", "chemin": PRO}, JOUR)
                self.assertEqual(plan["purge"], purge)
                (self.d / fonds.MARQUES).unlink()

    def test_une_purge_sautee_est_dite(self):
        (self.d / fonds.MARQUES).parent.mkdir(exist_ok=True)
        (self.d / fonds.MARQUES).write_text("version: 1\naffirmations: [ {cassé\n", encoding="utf-8")
        plan = fonds.preparer(self.d, {"geste": "retirer", "usage": "pro", "chemin": PRO}, JOUR)
        self.assertIn("illisible : aucune n'a été purgée", fonds.avant_apres(plan))

    def test_un_yml_du_perimetre_n_est_ni_parcouru_ni_rouvert(self):
        (self.d / PRO / "cles.yml").write_text(f"# {MOTS}\njeton: zx81-secret\n", encoding="utf-8")
        with self.compteur() as vus:
            r = fonds.pour(self.d, MOTS + " jeton")
        self.assertFalse(any(p["chemin"].endswith("cles.yml") for p in r["passages"]))
        self.assertFalse(any(v.name == "cles.yml" for v in vus))
        self.assertFalse(fonds.rouvrir(self.d, f"{PRO}/cles.yml#debut")["trouve"])


for _n in dir(etat.Etat):
    if _n.startswith("test_"):
        setattr(Effacer, _n, None)


if __name__ == "__main__":
    unittest.main()
