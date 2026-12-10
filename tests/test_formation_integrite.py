"""/formation, l'intégrité des données (sécurisation du 20/11/2026) : aucune écriture concurrente perdue, aucun
« rien n'est écrit » après une écriture, des fichiers mal formés refusés avec leur ligne (jamais un plantage), des
chemins confinés à l'instance. Chaque garde a son témoin."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import formation_banque as banque  # noqa: E402
import formation_fiche as fiche  # noqa: E402
import init  # noqa: E402
import instance  # noqa: E402
import test_init  # noqa: E402
from test_formation_banque import QUESTIONS, poser  # noqa: E402

J = date(2026, 11, 20)

ECRIVAIN = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import formation_banque as banque
racine, d, qui, n = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], int(sys.argv[5])
for i in range(n):
    banque._ajouter(racine, d, [{"k": "garde", "reponse": f"{qui}-{i}", "exemple": "x", "date": "2026-11-20"}])
"""


class Integrite(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts", J, objectif_type="entretien")
        poser(self.f)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def cli(self, *a):
        s = io.StringIO()
        with redirect_stdout(s):
            code = formation.main([*a, "--racine", str(self.d)])
        return code, s.getvalue()

    # ── D1 : aucune écriture concurrente perdue ──
    def test_deux_ecrivains_en_meme_temps_ne_perdent_rien(self):
        n = 40
        procs = [subprocess.Popen([sys.executable, "-c", ECRIVAIN, str(ROOT / "socle"), str(self.d), str(self.f), q, str(n)])
                 for q in ("a", "b")]
        for p in procs:
            self.assertEqual(p.wait(timeout=120), 0)
        self.assertEqual(len(banque.journal(self.f)), 2 * n)

    def test_temoin_lecture_hors_verrou_perd_une_ligne(self):
        # Témoin de l'ancien `_ajouter` : lire avant le verrou, puis réécrire, efface une ligne écrite entre-temps.
        p = self.f / banque.REPONSES
        avant = p.read_text(encoding="utf-8") if p.is_file() else ""
        banque._ajouter(self.d, self.f, [{"k": "garde", "reponse": "autre", "exemple": "x", "date": "2026-11-20"}])
        p.write_text(avant + json.dumps({"k": "garde", "reponse": "moi", "exemple": "x", "date": "2026-11-20"}) + "\n")
        self.assertNotIn("autre", p.read_text(encoding="utf-8"))

    def test_une_reponse_en_double_est_refusee_meme_sous_le_verrou(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 2, J)
        with self.assertRaises(formation.Refus):
            banque.repondre(self.d, "python", o["seance"], "q1", 1, J)
        self.assertEqual(sum(r["question"] == "q1" for r in banque.reponses(self.f)), 1)

    # ── D2 : jamais « rien n'est écrit » après une écriture ──
    def _prete_a_acquerir(self, offre=None):
        f = formation.nouvelle(self.d, "RAG", "guide", "x", J, offre=offre)
        formation.seance(self.d, f.name, 70, "découpage", J, type_="exercice")
        ex = f / "exercices/01-exercice.md"
        ex.write_text(ex.read_text(encoding="utf-8").replace(formation.RESULTAT_VIDE, "fait"), encoding="utf-8")
        return f

    def test_acquise_avec_banque_vide_dit_ce_qui_est_ecrit(self):
        self._prete_a_acquerir()                                      # banque du gabarit : `questions: []`
        code, sortie = self.cli("acquise", "rag", "--preuve", "mini RAG fait seul", "--date", "2026-11-20")
        self.assertEqual(code, 0)
        self.assertNotIn("rien n'est écrit", sortie)
        self.assertIn("✅ acquise", sortie)
        self.assertIn("⚠️ maîtrise par notion non lue", sortie)

    def test_acquise_deux_fois_n_inscrit_l_offre_qu_une_fois(self):
        o = self.d / "70-organisations/x/offre.md"
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_text("---\ntype: opportunite\n---\nL'offre.\n", encoding="utf-8")
        self._prete_a_acquerir(offre=str(o.relative_to(self.d)))
        formation.acquise(self.d, "rag", "preuve", J)
        with self.assertRaises(formation.Refus):                      # témoin : la seconde déclaration est refusée
            formation.acquise(self.d, "rag", "preuve", J)
        self.assertEqual(o.read_text(encoding="utf-8").count("🧪 testé"), 1)

    def test_cloture_tout_ou_rien(self):
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        for q in o["questions"]:
            banque.repondre(self.d, "python", o["seance"], q, 2, J)
        journal_avant = (self.f / banque.REPONSES).read_text(encoding="utf-8")
        seances_avant = (self.f / "seances.md").read_text(encoding="utf-8")
        with mock.patch.object(banque, "seance_sous_verrou", side_effect=OSError("disque plein")):
            with self.assertRaises(OSError):
                banque.cloturer(self.d, "python", o["seance"], J)
        self.assertEqual((self.f / banque.REPONSES).read_text(encoding="utf-8"), journal_avant)
        self.assertEqual((self.f / "seances.md").read_text(encoding="utf-8"), seances_avant)
        self.assertIn(o["seance"], banque.seances_ouvertes(self.f))   # la séance reste ouverte, on peut relancer
        banque.cloturer(self.d, "python", o["seance"], J)
        self.assertEqual(len(formation.seances(self.f)), 1)          # une seule ligne au journal des séances

    def test_garder_reprend_un_exemple_ecrit_sans_sa_ligne(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        r = banque.repondre(self.d, "python", o["seance"], "q4", "Pour libérer la ressource.", J)
        with mock.patch.object(banque, "_ajouter", side_effect=OSError("coupure")):
            with self.assertRaises(OSError):
                banque.garder(self.d, "python", r["reponse"], J)
        cible = banque.garder(self.d, "python", r["reponse"], J)     # reprise : pas de « existe déjà »
        self.assertTrue(cible.is_file())
        self.assertTrue(next(x for x in banque.reponses(self.f) if x["id"] == r["reponse"])["garde"])

    def test_garder_ne_sort_jamais_de_l_instance(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        r = banque.repondre(self.d, "python", o["seance"], "q4", "Pour libérer la ressource.", J)
        dehors = Path(self.t.name) / "dehors"
        dehors.mkdir()
        ex = self.d / instance.dossier(self.d) / "plume/exemples"
        if ex.exists():
            for p in ex.iterdir():
                p.unlink()
            ex.rmdir()
        ex.parent.mkdir(parents=True, exist_ok=True)
        ex.symlink_to(dehors, target_is_directory=True)
        with self.assertRaises(formation.Refus):
            banque.garder(self.d, "python", r["reponse"], J)
        self.assertEqual(list(dehors.iterdir()), [])
        ex.unlink()
        self.assertTrue(banque.garder(self.d, "python", r["reponse"], J).is_file())   # témoin : sans le lien, ça passe

    # ── D4 : la loi de l'instance ──
    def test_loi_partielle_complete_par_le_moteur(self):
        (self.d / "config/formation.yml").write_text("version: 1\nquestions_par_seance: 4\n", encoding="utf-8")
        regles = banque.loi(self.d)
        self.assertEqual((regles["questions_par_seance"], regles["fenetre"]), (4, 5))

    def test_loi_mal_typee_refusee(self):
        for texte in ("reussite: soixante\n", "revision_jours: []\n", "fenetre: 0\n", "maitrise: 140\n", "a: [b\n", "- 1\n"):
            (self.d / "config/formation.yml").write_text(texte, encoding="utf-8")
            with self.assertRaises(formation.Refus, msg=texte):
                banque.loi(self.d)

    # ── D5 : le journal des réponses ──
    def test_journal_mal_forme_refuse_avec_sa_ligne(self):
        p = self.f / banque.REPONSES
        bonnes = '{"k": "garde", "reponse": "r", "exemple": "x", "date": "2026-11-20"}\n'
        for mauvaise in ('[1]', '{"k": "reponse"}', '{"k": "note", "reponse": "r", "score": "80", "date": "2026-11-20"}',
                         '{"k": "note", "reponse": "r", "date": "2026-11-20"}',
                         '{"k": "cloture", "seance": "s", "date": "20/11/2026", "score": 50}', '{"k": "inconnu"}'):
            p.write_text(bonnes + mauvaise + "\n", encoding="utf-8")
            with self.assertRaisesRegex(formation.Refus, "ligne 2", msg=mauvaise):
                banque.journal(self.f)
        p.write_text(bonnes, encoding="utf-8")                        # témoin : la bonne ligne passe
        self.assertEqual(len(banque.journal(self.f)), 1)

    def test_une_note_ne_s_applique_pas_a_un_qcm(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        r = banque.repondre(self.d, "python", o["seance"], "q1", 1, J)
        banque._ajouter(self.d, self.f, [{"k": "note", "reponse": r["reponse"], "score": 100, "retour": "x", "date": "2026-11-20"}])
        self.assertEqual(next(x for x in banque.reponses(self.f) if x["id"] == r["reponse"])["score"], 0)

    # ── D6 : les entrées d'une réponse ──
    def test_question_retiree_et_choix_mal_formes_refuses(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        for mauvais in (True, 2.9, float("inf"), "deux", None):
            with self.assertRaises(formation.Refus, msg=repr(mauvais)):
                banque.repondre(self.d, "python", o["seance"], "q1", mauvais, J)
        poser(self.f, [q for q in QUESTIONS if q["id"] != "q3"])
        with self.assertRaisesRegex(formation.Refus, "retirée"):
            banque.repondre(self.d, "python", o["seance"], "q3", 2, J)
        self.assertTrue(banque.repondre(self.d, "python", o["seance"], "q1", "2", J)["juste"])   # témoin

    # ── D7 : la date de la ligne de commande ──
    def test_date_invalide_refusee_sans_plantage(self):
        code, sortie = self.cli("maitrise", "python", "--date", "2026-13-01")
        self.assertEqual(code, 1)
        self.assertIn("--date", sortie)

    # ── chemins, notions, questions passées ──
    def test_un_nom_de_formation_n_est_jamais_un_chemin(self):
        for nom in ("../ada", "python/../python", "/etc", ""):
            with self.assertRaises(formation.Refus, msg=nom):
                fiche.dossier_formation(self.d, nom)
        self.assertEqual(fiche.dossier_formation(self.d, "python"), self.f)

    def test_slug_garde_les_ligatures(self):
        self.assertEqual(fiche.slug("Cœur du RAG — señor"), "coeur-du-rag-senor")

    def test_une_notion_renommee_garde_son_historique(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 2, J)
        poser(self.f, [q | {"notion": "séquences"} if q["notion"] == "listes" else q for q in QUESTIONS])
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual(m["séquences"]["reponses"], 1)

    def test_les_questions_passees_comptent_comme_non_reussies(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 2, J)       # une juste, trois passées
        c = banque.cloturer(self.d, "python", o["seance"], J)
        self.assertEqual((c["score"], c["passees"]), (25, 3))
        self.assertNotIn("fichiers", c["acquis"])

    # ── Y13 (Lex) : oublier ──
    def test_oublier_une_reponse_montre_puis_efface_tout_ce_qui_la_porte(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        r = banque.repondre(self.d, "python", o["seance"], "q4", "Pour libérer la ressource.", J)["reponse"]
        autre = banque.repondre(self.d, "python", o["seance"], "q1", 2, J)["reponse"]
        banque.noter(self.d, "python", r, 70, "juste", J)
        copie = banque.garder(self.d, "python", r, J)
        apercu = banque.oublier(self.d, "python", r)                    # témoin : sans --oui, rien ne part
        self.assertEqual((apercu["lignes"], apercu["efface"]), (3, False))
        self.assertTrue(copie.is_file())
        banque.oublier(self.d, "python", r, confirme=True)
        self.assertFalse(copie.exists())
        self.assertNotIn(r, (self.f / banque.REPONSES).read_text(encoding="utf-8"))
        self.assertEqual([x["id"] for x in banque.reponses(self.f)], [autre])   # l'autre réponse reste
        with self.assertRaises(formation.Refus):
            banque.oublier(self.d, "python", r, confirme=True)

    def test_oublier_une_formation_efface_son_dossier_par_la_ligne_de_commande(self):
        code, sortie = self.cli("oublier", "python", "--date", "2026-11-20")
        self.assertEqual(code, 0)
        self.assertIn("rien n'est effacé", sortie)
        self.assertTrue(self.f.is_dir())
        code, sortie = self.cli("oublier", "python", "--oui", "--date", "2026-11-20")
        self.assertEqual(code, 0)
        self.assertIn("historique garde une trace", sortie)
        self.assertFalse(self.f.exists())
        self.assertEqual(self.cli("oublier", "../ada", "--oui", "--date", "2026-11-20")[0], 1)   # jamais un chemin


class Garde(unittest.TestCase):
    """`audit:lecture-sous-verrou` (Sen, 20/11) : dans les fichiers de formation, le verrou du socle ne s'ouvre que par
    `formation_fiche.verrou` (qui attend son tour), et le journal ne s'écrit que par `_ajouter` (qui relit sous le
    verrou). Témoin : le motif interdit est bien vu dans un texte construit."""
    def fautes(self, nom: str, texte: str) -> list[str]:
        out = []
        for n, l in enumerate(texte.splitlines(), 1):
            if "tracking.writer(" in l and not (nom == "formation_fiche.py" and "ctx = tracking.writer(racine)" in l):
                out.append(f"{nom}:{n}")
        return out

    def test_un_seul_chemin_vers_le_verrou(self):
        fautes = [f for p in sorted((ROOT / "socle").glob("formation*.py")) for f in self.fautes(p.name, p.read_text(encoding="utf-8"))]
        self.assertEqual(fautes, [])
        self.assertEqual(self.fautes("formation_x.py", "    with tracking." + "writer(racine):\n"), ["formation_x.py:1"])


if __name__ == "__main__":
    unittest.main()
