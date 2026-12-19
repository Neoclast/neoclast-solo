"""Le relais d'expert (18/11/2026) : un projet dépose ce qui demande un avocat, un DPO ou un expert-comptable ; l'assistant
conserve sans date limite, prépare un dossier quand un expert existe, suit la réponse et la rapporte au projet."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import experts  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 18)
BLOQUE = {"projet": "Boutique", "ref": "Q-RGPD-01", "expert": "dpo", "etat": "bloque_prod", "epic": "EPIC-PAIEMENT",
          "question": "Peut-on garder les paniers 13 mois ?", "contexte": "Relances de panier par e-mail.",
          "bloque": "T934 (relances de panier)", "source": "Lex"}
PROVISOIRE = {"projet": "Boutique", "ref": "Q-CGV-02", "expert": "avocat", "etat": "provisoire",
              "question": "La clause de rétractation est-elle valable ?", "contexte": "CGV rédigées sur un modèle.",
              "decision_provisoire": "clause standard 14 jours", "si_reponse_differente": "réécrire les CGV et prévenir les clients"}
COMPTA = {"projet": "atelier", "ref": "TVA-1", "expert": "expert-comptable", "etat": "bloque_dessin",
          "question": "Quel taux de TVA sur la consigne ?", "contexte": "Consigne de contenants.", "bloque": "EPIC-CONSIGNE"}


class Relais(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        import os
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        import os
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def choisir(self, expert, nom="Me Durand"):
        f = self.d / "config/experts.yml"
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        c["experts"][expert]["nom"] = nom
        f.write_text(yaml.safe_dump(c, allow_unicode=True), encoding="utf-8")

    def test_module_admin_pose_le_relais(self):
        self.assertTrue((self.d / "experts/questions").is_dir())
        self.assertTrue((self.d / ".claude/commands/experts.md").exists())
        self.assertEqual(experts.experts_choisis(self.d), {})            # gabarit : aucun expert choisi

    def test_depot_puis_conservation_sans_expert(self):
        faits = experts.deposer(self.d, [BLOQUE, PROVISOIRE, COMPTA], J)
        self.assertEqual(faits, ["atelier--tva-1", "boutique--q-cgv-02", "boutique--q-rgpd-01"])
        r = experts.registre(self.d, J)
        self.assertEqual((r["ouvertes"], r["bloquantes"]), (3, 2))
        self.assertEqual([x["etat"] for x in r["lignes"]], ["bloque_dessin", "bloque_prod", "provisoire"])   # ce qui bloque d'abord
        self.assertEqual(r["sans_expert"], ["avocat", "dpo", "expert-comptable"])
        blocages, reserves, _ = experts.verifier(self.d, date(2027, 6, 1))   # six mois plus tard : toujours conservées
        self.assertEqual(blocages, [])
        self.assertIn("conservées faute d'expert", reserves[0])
        self.assertIn("conservées", experts.resume(r))

    def test_temoins_depot_refuse_sans_rien_ecrire(self):
        cas = [dict(PROVISOIRE, decision_provisoire=""),                 # provisoire sans la décision prise
               dict(PROVISOIRE, si_reponse_differente=""),               # …ni ce que la réponse changerait
               dict(BLOQUE, bloque=""),                                  # bloquant sans dire ce qu'il bloque
               dict(BLOQUE, expert="notaire"), dict(BLOQUE, etat="leve"), dict(BLOQUE, contexte=""),
               dict(BLOQUE, inconnu="x")]
        for c in cas:
            with self.assertRaises(experts.Refus, msg=str(c)):
                experts.deposer(self.d, [COMPTA, c], J)                  # une bonne + une mauvaise : rien n'est écrit
        self.assertEqual(list((self.d / "experts/questions").glob("*.md")), [])

    def test_redeposer_met_a_jour_sans_doublon(self):
        experts.deposer(self.d, [BLOQUE], J)
        experts.deposer(self.d, [dict(BLOQUE, etat="provisoire", decision_provisoire="13 mois", si_reponse_differente="purger")], date(2026, 11, 20))
        fm, _ = experts.lire(experts.chemin(self.d, "boutique--q-rgpd-01"))
        self.assertEqual((fm["etat"], fm["depose"], fm["maj"]), ("provisoire", "2026-11-18", "2026-11-20"))
        self.assertEqual(len(list((self.d / "experts/questions").glob("*.md"))), 1)

    def test_dossier_refuse_sans_expert_puis_produit(self):
        experts.deposer(self.d, [BLOQUE, PROVISOIRE, COMPTA], J)
        with self.assertRaises(experts.Refus):                           # témoin : aucun avocat choisi
            experts.dossier(self.d, "avocat", J)
        self.assertFalse((self.d / "experts/dossiers").exists() and list((self.d / "experts/dossiers").iterdir()))
        self.choisir("avocat")
        rel, n = experts.dossier(self.d, "avocat", J)
        t = (self.d / rel).read_text(encoding="utf-8")
        self.assertEqual(n, 1)
        self.assertIn("Me Durand", t)
        self.assertIn("Ce que nous avons fait en attendant** : clause standard 14 jours", t)
        self.assertIn("Ce que votre réponse changerait", t)
        self.assertNotIn("paniers", t)                                   # la question du DPO n'y est pas

    def test_l_envoi_garde_ce_que_le_greffier_a_capitalise(self):
        """C-069 H : un envoi au dossier d'un expert n'a pas de fiche d'échange ; `capitalise` s'écrit sur la question."""
        experts.deposer(self.d, [PROVISOIRE], J)
        qid = "boutique--q-cgv-02"
        experts.appliquer(self.d, [{"id": qid, "issue": "envoyee", "preuve": "fil 1a18", "capitalise": "plume/regle-1.md"}], J)
        fm, _ = experts.lire(experts.chemin(self.d, qid))
        self.assertEqual(fm["capitalise"], "plume/regle-1.md")
        experts.deposer(self.d, [PROVISOIRE], J)                         # redéposer la question : rien ne se perd
        self.assertEqual(experts.lire(experts.chemin(self.d, qid))[0]["capitalise"], "plume/regle-1.md")

    def test_reponse_leve_et_rapporte(self):
        experts.deposer(self.d, [PROVISOIRE], J)
        self.choisir("avocat")
        experts.dossier(self.d, "avocat", J)
        qid = "boutique--q-cgv-02"
        experts.appliquer(self.d, [{"id": qid, "issue": "envoyee", "preuve": "fil 1a18 (SENT)"}], J)
        with self.assertRaises(experts.Refus):                           # témoin : réponse sans verdict
            experts.appliquer(self.d, [{"id": qid, "issue": "reponse", "reponse": "à revoir"}], J)
        with self.assertRaises(experts.Refus):                           # témoin : rapporter avant la réponse
            experts.appliquer(self.d, [{"id": qid, "issue": "rapportee", "preuve": "x"}], J)
        experts.appliquer(self.d, [{"id": qid, "issue": "reponse", "reponse": "clause à réécrire", "verdict": "a_reprendre"}], J)
        retour = (self.d / "experts/retours/boutique.md").read_text(encoding="utf-8")
        self.assertIn("à reprendre dans le projet", retour)
        self.assertIn("Q-CGV-02", retour)
        blocages, _, _ = experts.verifier(self.d, J)
        self.assertTrue(any(b.startswith("RETOUR") for b in blocages))   # levée mais pas rapportée : done refuse
        import subprocess                                                # ⑥ : le bloc se montre par la commande (FB-6)
        r = subprocess.run([sys.executable, str(ROOT / "socle/experts.py"), "retour", "boutique", "--racine", str(self.d)],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, retour))
        r = subprocess.run([sys.executable, str(ROOT / "socle/experts.py"), "retour", "../famille/x", "--racine", str(self.d)],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)                             # témoin : rien hors des retours
        experts.appliquer(self.d, [{"id": qid, "issue": "rapportee", "preuve": "QUESTIONS.md, commit a1b2"}], J)
        self.assertEqual(experts.verifier(self.d, J)[0], [])
        with self.assertRaises(experts.Refus):                           # une question levée ne se rouvre pas
            experts.deposer(self.d, [PROVISOIRE], J)

    def test_raccorder_un_projet(self):
        proj = Path(self.t.name).resolve() / "boutique"
        proj.mkdir()
        f = experts.raccorder(self.d, proj)
        self.assertEqual(f, proj / ".claude/neoclast-assistant")
        self.assertTrue(f.read_text(encoding="utf-8").strip().endswith("ada"))
        with self.assertRaises(experts.Refus):                           # témoin : pas dans l'instance elle-même
            experts.raccorder(self.d, self.d / "experts")

    def test_ligne_de_commande(self):
        import subprocess
        f = Path(self.t.name) / "q.yml"
        f.write_text(yaml.safe_dump([BLOQUE], allow_unicode=True), encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "socle/experts.py"), "depose", "--file", str(f), "--racine", str(self.d)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("conservée(s) par Ada", r.stdout)
        r = subprocess.run([sys.executable, str(ROOT / "socle/experts.py"), "dossier", "dpo", "--racine", str(self.d)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("rien n'est écrit", r.stdout)


if __name__ == "__main__":
    unittest.main()
