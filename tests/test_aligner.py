"""`solo aligner` : la carte de ce qui sert un objectif, calculée sur une instance fictive (git), issues et fin vérifiée.

Chaque état est prouvé avec son témoin négatif : même registre, une seule différence.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import aligner  # noqa: E402

REGISTRE = """version: 1
objectifs:
  job:
    libelle: recherche de mission
    discours: 60-strategie/discours/job-mission.md
    adn: ["<dossier>/manifeste/manifeste.md"]
    elements:
      - id: cv-a
        type: cv
        libelle: CV A
        source: <dossier>/assets/cv-a.md
        pdf: <dossier>/assets/cv-a.pdf
        angle: formation
      - id: vitrine
        type: plateforme
        libelle: Vitrine
        source: <dossier>/assets/vitrine.md
        cv: [cv-a]
      - id: vitrine-gelee
        type: plateforme
        libelle: Vitrine en test
        source: <dossier>/assets/vitrine.md
        gele: {jusqu_au: 2026-11-23, raison: test des etiquettes}
  clients:
    libelle: trouver des clients
    discours: 60-strategie/discours/commerciale.md
    elements: []
"""
J1, J2, J3 = "2026-11-01", "2026-11-05", "2026-11-09"


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        self.git("init", "-q")
        self.ecrire("config/instance.yml",
                    "version: 1\nassistant: Ada\nprotagoniste:\n  prenom: Lou\n  nom: Martin\ncli: ada\n")
        self.ecrire("config/objectifs.yml", REGISTRE)
        for f in ("10-lou/manifeste/manifeste.md", "60-strategie/discours/job-mission.md",
                  "10-lou/assets/cv-a.md", "10-lou/assets/cv-a.pdf", "10-lou/assets/vitrine.md"):
            self.ecrire(f, f"v1 {f}\n")
        self.commit(J1)

    def tearDown(self):
        self.t.cleanup()

    def git(self, *a, quand=None):
        e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        e |= {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        if quand:
            e |= {"GIT_AUTHOR_DATE": f"{quand}T12:00:00", "GIT_COMMITTER_DATE": f"{quand}T12:00:00"}
        subprocess.run(["git", *a], cwd=self.d, check=True, capture_output=True, env=e)

    def ecrire(self, rel, texte):
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte, encoding="utf-8")

    def commit(self, quand):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", quand, "--allow-empty", quand=quand)

    def carte(self, jour=J3, objectif="job"):
        return {e["id"]: e for e in aligner.carte(self.d, objectif, date.fromisoformat(jour))}

    def issues(self, entrees, jour=J2):
        return aligner.appliquer(self.d, "job", entrees, date.fromisoformat(jour))

    def aligner_tout(self, jour=J2):
        self.issues([{"id": "cv-a", "decision": "valider", "preuve": "PDF 2 pages relu"},
                     {"id": "vitrine", "decision": "valider", "preuve": "relu en ligne", "cv_depose": {"cv-a": J1}}],
                    jour)


class Etats(Base):
    def test_jamais_aligne(self):
        c = self.carte()
        self.assertEqual(c["cv-a"]["etat"], "jamais")
        self.assertEqual(c["vitrine"]["etat"], "jamais")

    def test_aligne_apres_issue_avec_preuve(self):
        self.aligner_tout()
        c = self.carte()
        self.assertEqual((c["cv-a"]["etat"], c["vitrine"]["etat"]), ("aligne", "aligne"), c)

    def test_adn_modifie_apres_la_revue(self):
        self.aligner_tout()
        self.ecrire("10-lou/manifeste/manifeste.md", "v2\n")
        self.commit(J3)
        c = self.carte()
        self.assertEqual(c["cv-a"]["etat"], "a_revoir")
        self.assertTrue(any("manifeste.md" in r and "09/11" in r for r in c["cv-a"]["raisons"]), c["cv-a"])

    def test_temoin_adn_modifie_avant_la_revue(self):  # même modification, commitée avant la revue : rien à revoir
        self.ecrire("10-lou/manifeste/manifeste.md", "v2\n")
        self.commit(J2)
        self.aligner_tout(J3)
        self.assertEqual(self.carte()["cv-a"]["etat"], "aligne")

    def test_discours_modifie(self):
        self.aligner_tout()
        self.ecrire("60-strategie/discours/job-mission.md", "v2\n")
        self.commit(J3)
        self.assertEqual(self.carte()["vitrine"]["etat"], "a_revoir")

    def test_discours_d_un_autre_objectif_ignore(self):  # témoin : le discours commercial ne touche pas `job`
        self.aligner_tout()
        self.ecrire("60-strategie/discours/commerciale.md", "v2\n")
        self.commit(J3)
        self.assertEqual(self.carte()["vitrine"]["etat"], "aligne")

    def test_modification_non_commitee_compte_aujourd_hui(self):
        self.aligner_tout()
        self.ecrire("10-lou/manifeste/manifeste.md", "v2 en cours\n")
        c = self.carte()
        self.assertEqual(c["cv-a"]["etat"], "a_revoir")
        self.assertTrue(any("non commité" in r for r in c["cv-a"]["raisons"]))

    def test_pdf_plus_ancien_que_la_source(self):
        self.ecrire("10-lou/assets/cv-a.md", "v2\n")
        self.commit(J2)
        self.issues([{"id": "cv-a", "decision": "rien", "raison": "on verra"}], J3)
        c = self.carte()
        self.assertEqual(c["cv-a"]["etat"], "a_revoir")
        self.assertTrue(any("PDF" in r for r in c["cv-a"]["raisons"]), c["cv-a"])

    def test_temoin_pdf_refait_avec_la_source(self):
        self.ecrire("10-lou/assets/cv-a.md", "v2\n")
        self.ecrire("10-lou/assets/cv-a.pdf", "v2 pdf\n")
        self.commit(J2)
        self.issues([{"id": "cv-a", "decision": "valider", "preuve": "PDF refait"}], J3)
        self.assertEqual(self.carte()["cv-a"]["etat"], "aligne")

    def test_cv_en_ligne_plus_ancien_que_le_pdf(self):
        self.aligner_tout()                                  # vitrine : CV déposé le J1
        self.ecrire("10-lou/assets/cv-a.pdf", "v2 pdf\n")
        self.commit(J3)
        self.issues([{"id": "cv-a", "decision": "valider", "preuve": "PDF refait"}], J3)
        c = self.carte()
        self.assertEqual(c["cv-a"]["etat"], "aligne")
        self.assertEqual(c["vitrine"]["etat"], "a_revoir")
        self.assertTrue(any("CV cv-a en ligne" in r for r in c["vitrine"]["raisons"]), c["vitrine"])

    def test_temoin_cv_redepose(self):
        self.aligner_tout()
        self.ecrire("10-lou/assets/cv-a.pdf", "v2 pdf\n")
        self.commit(J3)
        self.issues([{"id": "cv-a", "decision": "valider", "preuve": "PDF refait"},
                     {"id": "vitrine", "decision": "valider", "preuve": "importé, par défaut", "cv_depose": {"cv-a": J3}}],
                    J3)
        self.assertEqual(self.carte()["vitrine"]["etat"], "aligne")

    def test_gele_puis_degele_a_la_date(self):
        self.assertEqual(self.carte("2026-11-23")["vitrine-gelee"]["etat"], "gele")
        self.assertEqual(self.carte("2026-11-24")["vitrine-gelee"]["etat"], "jamais")

    def test_source_introuvable(self):
        (self.d / "10-lou/assets/vitrine.md").unlink()
        self.assertEqual(self.carte()["vitrine"]["etat"], "introuvable")


class Issues(Base):
    def refus(self, entrees):
        avant = (self.d / "suivi/alignement.json").exists()
        with self.assertRaises(aligner.Refus):
            self.issues(entrees)
        self.assertEqual((self.d / "suivi/alignement.json").exists(), avant)

    def test_refus_sans_rien_ecrire(self):
        self.refus([{"id": "inconnu", "decision": "valider", "preuve": "x"}])
        self.refus([{"id": "cv-a", "decision": "modifier"}])                       # consigne obligatoire
        self.refus([{"id": "cv-a", "decision": "rien"}])                           # raison obligatoire
        self.refus([{"id": "cv-a", "decision": "peut-etre", "raison": "x"}])
        self.refus([{"id": "vitrine-gelee", "decision": "rien", "raison": "x"}])    # gelé jusqu'au 23/11
        self.refus([{"id": "vitrine", "decision": "valider", "preuve": "x", "cv_depose": {"cv-z": J1}}])
        self.refus([{"id": "cv-a", "decision": "valider", "preuve": "x"},          # une ligne fautive : rien du lot
                    {"id": "vitrine", "decision": "rien"}])

    def test_temoin_issue_valide_ecrite(self):
        self.issues([{"id": "cv-a", "decision": "modifier", "consigne": "angle formation d'abord"}])
        etat = json.loads((self.d / "suivi/alignement.json").read_text(encoding="utf-8"))
        self.assertEqual(etat["objectifs"]["job"]["cv-a"]["decision"], "modifier")
        self.assertEqual(len(etat["historique"]), 1)

    def test_decision_sans_preuve_n_aligne_pas(self):
        self.issues([{"id": "cv-a", "decision": "modifier", "consigne": "angle formation d'abord"}])
        self.assertEqual(self.carte()["cv-a"]["etat"], "a_executer")
        self.issues([{"id": "cv-a", "decision": "modifier", "consigne": "angle formation d'abord",
                      "preuve": "Docs remplacé, PDF 2 pages"}], J3)
        self.assertEqual(self.carte()["cv-a"]["etat"], "aligne")


class Fin(Base):
    def test_done_refuse_tant_qu_un_element_est_a_revoir(self):
        blocages, _, _ = aligner.verifier(self.d, date.fromisoformat(J3))
        self.assertEqual(len(blocages), 2, blocages)                # cv-a et vitrine jamais alignés ; gelé exclu

    def test_done_refuse_une_decision_sans_preuve(self):
        self.aligner_tout()
        self.issues([{"id": "cv-a", "decision": "modifier", "consigne": "x"}], J3)
        blocages, _, _ = aligner.verifier(self.d, date.fromisoformat(J3))
        self.assertTrue(any("cv-a" in b for b in blocages), blocages)

    def test_done_accepte_quand_tout_est_tranche(self):
        self.aligner_tout()
        blocages, reserves, chiffres = aligner.verifier(self.d, date.fromisoformat(J3))
        self.assertEqual(blocages, [])
        self.assertTrue(any("gelé" in r for r in reserves), reserves)
        self.assertEqual(chiffres["alignes"], 2)


class Outils(Base):
    """Le conseil d'outil d'un support : une ligne 💡, jamais un changement d'état."""
    def support(self, **champs):
        reg = REGISTRE.replace("  clients:", "      - id: deck\n        type: support\n        libelle: Deck\n"
                               + "".join(f"        {k}: {v}\n" for k, v in champs.items()) + "  clients:")
        self.ecrire("config/objectifs.yml", reg)
        return self.carte()["deck"]

    def test_outil_autre_que_le_conseille(self):
        l = self.support(nature="plaquette", outil="html-pdf")    # au catalogue, mais pas le conseillé
        self.assertIn("outil conseillé", l["conseil"])
        self.assertIn("Google Docs", l["conseil"])
        self.assertEqual(l["etat"], "jamais")                      # le conseil ne change pas l'état

    def test_temoin_outil_conseille(self):  # même support, sur l'outil conseillé : aucun conseil
        self.assertIsNone(self.support(nature="deck", outil="drive-slides")["conseil"])

    def test_outil_absent_du_catalogue(self):
        self.assertIn("absent du catalogue", self.support(nature="deck", outil="html-pdf")["conseil"])

    def test_nature_inconnue_signalee(self):
        self.assertIn("inconnue", self.support(nature="affiche", outil="x")["conseil"])

    def test_l_instance_prime(self):
        self.ecrire("config/outils-supports.yml",
                    "natures:\n  deck:\n    - {id: html-pdf, nom: HTML, conseille: true}\n")
        self.assertIsNone(self.support(nature="deck", outil="html-pdf")["conseil"])

    def test_un_conseil_ne_bloque_pas_done(self):
        self.support(nature="deck", outil="html-pdf")
        self.aligner_tout()
        self.issues([{"id": "deck", "decision": "rien", "raison": "deck relu"}])
        blocages, _, _ = aligner.verifier(self.d, date.fromisoformat(J3))
        self.assertEqual(blocages, [])

    def test_conseil_dans_la_vue(self):
        self.support(nature="deck", outil="html-pdf")
        v = "\n".join(aligner.tableau(aligner.carte(self.d, "job", date.fromisoformat(J3))))
        self.assertIn("💡 Outils", v)


class ParObjectif(Base):
    """`done aligner <objectif>` : un objectif fini ne se rouvre pas quand un autre en ouvre un."""
    def ouvrir_clients(self):
        self.ecrire("config/objectifs.yml", REGISTRE.replace(
            "    elements: []\n", "    elements:\n      - {id: page, type: plateforme, libelle: Page}\n"))

    def test_job_fini_reste_fini(self):
        self.aligner_tout()
        self.ouvrir_clients()
        self.assertEqual(aligner.verifier(self.d, date.fromisoformat(J3), "job")[0], [])
        self.assertTrue(aligner.verifier(self.d, date.fromisoformat(J3), "clients")[0])

    def test_temoin_sans_objectif_tout_compte(self):  # même état, contrôle global : clients bloque
        self.aligner_tout()
        self.ouvrir_clients()
        self.assertTrue(any("clients" in b for b in aligner.verifier(self.d, date.fromisoformat(J3))[0]))

    def test_objectif_inconnu(self):
        with self.assertRaises(aligner.Refus):
            aligner.verifier(self.d, date.fromisoformat(J3), "inconnu")


class SupportPdf(Base):
    """Un support avec source et PDF : PDF plus ancien que sa source = ⚠️, comme un CV."""
    def support(self):
        self.ecrire("config/objectifs.yml", REGISTRE.replace("  clients:", "      - id: offre-pdf\n        type: support\n"
                    "        libelle: Offre\n        source: <dossier>/assets/offre.md\n        pdf: <dossier>/assets/offre.pdf\n"
                    "  clients:"))
        self.ecrire("10-lou/assets/offre.md", "v1\n")
        self.ecrire("10-lou/assets/offre.pdf", "v1\n")
        self.commit(J1)
        self.issues([{"id": "offre-pdf", "decision": "rien", "raison": "relu"}], J2)

    def test_pdf_perime(self):
        self.support()
        self.ecrire("10-lou/assets/offre.md", "prix changés\n")
        self.commit(J3)
        l = self.carte()["offre-pdf"]
        self.assertTrue(any("PDF" in r for r in l["raisons"]), l)

    def test_revue_apres_le_changement_tranche(self):  # « rien » décidé après la modification : le PDF reste juste
        self.support()
        self.ecrire("10-lou/assets/offre.md", "ajout hors PDF\n")
        self.commit(J3)
        self.issues([{"id": "offre-pdf", "decision": "rien", "raison": "ajout hors cible du PDF"}], J3)
        self.assertEqual(self.carte()["offre-pdf"]["etat"], "aligne")

    def test_temoin_cv_reste_independant_de_la_revue(self):  # même scénario sur un CV : le PDF périmé reste signalé
        self.aligner_tout()
        self.ecrire("10-lou/assets/cv-a.md", "v2\n")
        self.commit(J3)
        self.issues([{"id": "cv-a", "decision": "rien", "raison": "relu"}], J3)
        self.assertTrue(any("PDF" in r for r in self.carte()["cv-a"]["raisons"]))

    def test_temoin_pdf_refait(self):  # même changement, PDF refait le même jour : rien à revoir côté PDF
        self.support()
        self.ecrire("10-lou/assets/offre.md", "prix changés\n")
        self.ecrire("10-lou/assets/offre.pdf", "refait\n")
        self.commit(J3)
        self.assertFalse(any("PDF" in r for r in self.carte()["offre-pdf"]["raisons"]))


class Vue(Base):
    def test_vue_generee(self):
        aligner.ecrire_vue(self.d, "job", aligner.carte(self.d, "job", date.fromisoformat(J3)), date.fromisoformat(J3))
        v = (self.d / "_vues/alignement-job.md").read_text(encoding="utf-8")
        self.assertIn("VUE GÉNÉRÉE", v)
        self.assertIn("Vitrine en test", v)

    def test_objectif_inconnu_refuse(self):
        with self.assertRaises(aligner.Refus):
            aligner.carte(self.d, "inconnu", date.fromisoformat(J3))


if __name__ == "__main__":
    unittest.main()
