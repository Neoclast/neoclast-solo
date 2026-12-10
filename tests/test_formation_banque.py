"""/formation, les questions (20/11/2026) : une banque validée par le code, des QCM corrigés, des réponses ouvertes
rangées mot pour mot et notées par la session, la maîtrise par notion, le tirage du re-test, la réponse gardée."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import formation_banque as banque  # noqa: E402
import init  # noqa: E402
import instance  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 20)
QUESTIONS = [
    {"id": "q1", "type": "qcm", "notion": "listes", "enonce": "Que rend len([1, 2]) ?", "choix": ["1", "2", "3"],
     "bonne": 2, "explication": "len compte les éléments.", "source": "scripts/tri.py"},
    {"id": "q2", "type": "qcm", "notion": "listes", "enonce": "Quel indice a le premier élément ?", "choix": ["0", "1"],
     "bonne": 1, "explication": "On compte à partir de zéro."},
    {"id": "q3", "type": "qcm", "notion": "fichiers", "enonce": "Quel mode ouvre en lecture ?", "choix": ["w", "r"],
     "bonne": 2, "explication": "r comme read."},
    {"id": "q4", "type": "ouverte", "notion": "fichiers", "enonce": "Explique pourquoi on ferme un fichier.",
     "attendu": ["libérer la ressource", "écrire ce qui attend en mémoire"]},
]


def poser(d: Path, questions=QUESTIONS) -> None:
    (d / "questions.yml").write_text(yaml.safe_dump({"questions": questions}, allow_unicode=True), encoding="utf-8")


class Banque(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts sans aide", J, projet="atelier",
                                    objectif_type="maitrise", format_="mixte")
        poser(self.f)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_la_loi_arrive_avec_l_instance(self):
        self.assertTrue((self.d / "config/formation.yml").is_file())
        self.assertEqual(banque.loi(self.d)["revision_jours"], [1, 3, 7, 21])
        fm = formation.lire(self.f / "README.md")[0]
        self.assertEqual((fm["objectif_type"], fm["format"]), ("maitrise", "mixte"))
        with self.assertRaises(formation.Refus):                                 # témoin : type d'objectif inventé
            formation.nouvelle(self.d, "RAG", "guide", "x", J, objectif_type="diplome")

    def test_banque_valide_et_temoins(self):
        self.assertEqual(banque.bilan_banque(banque.banque(self.f)),
                         {"questions": 4, "qcm": 3, "ouvertes": 1, "notions": ["fichiers", "listes"], "avec_source": 1})
        mauvaises = {
            "id en double": [QUESTIONS[0], QUESTIONS[0]],
            "bonne hors des choix": [QUESTIONS[0] | {"bonne": 4}],
            "bonne en texte": [QUESTIONS[0] | {"bonne": "2"}],
            "qcm sans explication": [{k: v for k, v in QUESTIONS[0].items() if k != "explication"}],
            "ouverte sans attendu": [{k: v for k, v in QUESTIONS[3].items() if k != "attendu"}],
            "sans notion": [QUESTIONS[0] | {"notion": " "}],
            "type inconnu": [QUESTIONS[0] | {"type": "vrai-faux"}],
            "vide": [],
        }
        for nom, qs in mauvaises.items():
            with self.subTest(nom):
                self.assertTrue(banque.controle(qs))
        self.assertEqual(banque.controle(QUESTIONS), [])
        nue = formation.nouvelle(self.d, "RAG", "guide", "x", J)                 # le gabarit posé à la création : vide
        with self.assertRaises(formation.Refus):
            banque.banque(nue)

    def test_une_seance_corrigee_notee_close(self):
        o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        self.assertEqual(sorted(o["questions"]), ["q1", "q2", "q3", "q4"])
        juste = banque.repondre(self.d, "python", o["seance"], "q1", 2, J)
        self.assertEqual((juste["juste"], juste["bonne"]), (True, 2))
        self.assertFalse(banque.repondre(self.d, "python", o["seance"], "q2", "2", J)["juste"])
        banque.repondre(self.d, "python", o["seance"], "q3", 2, J)
        r = banque.repondre(self.d, "python", o["seance"], "q4", "Pour  libérer le fichier,\nsinon rien n'est écrit.", J, "oral")
        self.assertTrue(r["en_attente_de_note"])
        for geste in (lambda: banque.repondre(self.d, "python", o["seance"], "q1", 1, J),        # déjà répondue
                      lambda: banque.repondre(self.d, "python", "s-inconnue", "q1", 1, J),
                      lambda: banque.cloturer(self.d, "python", o["seance"], J)):                # une ouverte attend
            with self.assertRaises(formation.Refus):
                geste()
        att = banque.en_attente(self.f)
        self.assertEqual([(x["reponse"], x["mode"], x["texte"]) for x in att],
                         [(r["reponse"], "oral", "Pour  libérer le fichier,\nsinon rien n'est écrit.")])   # mot pour mot
        with self.assertRaises(formation.Refus):                                 # une note se justifie
            banque.noter(self.d, "python", r["reponse"], 70, "", J)
        banque.noter(self.d, "python", r["reponse"], 70, "le mécanisme y est, il manque le tampon mémoire", J)
        with self.assertRaises(formation.Refus):                                 # pas deux notes
            banque.noter(self.d, "python", r["reponse"], 90, "x", J)
        c = banque.cloturer(self.d, "python", o["seance"], J)
        self.assertEqual((c["score"], c["acquis"], c["a_revoir"], c["au_journal"]), (68, ["fichiers"], ["listes"], True))
        self.assertEqual([(s["type"], s["score"], s["a_revoir"]) for s in formation.seances(self.f)], [("quiz", 68, "listes")])
        with self.assertRaises(formation.Refus):                                 # close une fois
            banque.cloturer(self.d, "python", o["seance"], J)

    def test_la_question_publique_ne_dit_pas_la_reponse(self):
        for q in QUESTIONS:
            self.assertFalse({"bonne", "explication", "attendu"} & set(banque.publique(q)))

    def test_maitrise_et_revision_espacee(self):
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual({x["etat"] for x in m.values()}, {"neuve"})
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 1, J)               # listes : ratée
        banque.repondre(self.d, "python", o["seance"], "q2", 1, J)               # listes : juste (série 1)
        banque.repondre(self.d, "python", o["seance"], "q3", 1, J)               # fichiers : ratée
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual((m["listes"]["taux"], m["listes"]["serie"], m["listes"]["prochaine"], m["listes"]["due"]),
                         (50, 1, "2026-11-21", False))
        self.assertEqual((m["fichiers"]["etat"], m["fichiers"]["serie"], m["fichiers"]["due"]), ("a_revoir", 0, True))
        demain = date(2026, 11, 21)
        self.assertTrue({x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), demain)}["listes"]["due"])
        t = banque.tirage(self.f, banque.loi(self.d), J, n=2, mode="qcm", graine=1)
        self.assertEqual(t[0]["notion"], "fichiers")                             # la notion ratée revient en tête
        self.assertEqual(banque.tirage(self.f, banque.loi(self.d), J, n=1, mode="ouvertes")[0]["id"], "q4")
        with self.assertRaises(formation.Refus):
            banque.tirage(self.f, banque.loi(self.d), J, mode="oral")

    def test_temoin_sans_reponse_ratee_l_ordre_est_alphabetique(self):
        """Le témoin du tirage : sans aucune réponse, « fichiers » ne passe devant que par l'alphabet ; avec « listes »
        ratée et « fichiers » réussie, c'est « listes » qui vient en tête (l'ordre vient bien des réponses)."""
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 1, J)               # listes : ratée
        banque.repondre(self.d, "python", o["seance"], "q3", 2, J)               # fichiers : juste
        self.assertEqual(banque.tirage(self.f, banque.loi(self.d), J, n=1, mode="qcm", graine=1)[0]["notion"], "listes")

    def test_une_notion_jamais_vue_passe_avant_une_notion_reussie(self):
        """Mord sur l'ordre lui-même : « listes » réussie aujourd'hui (pas due) a une meilleure moyenne que « fichiers »
        jamais vue ; un tri par la seule moyenne la mettrait devant."""
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], "q1", 2, J)               # listes : juste
        self.assertEqual(banque.tirage(self.f, banque.loi(self.d), J, n=1, mode="qcm", graine=1)[0]["notion"], "fichiers")
        self.assertEqual(banque.tirage(self.f, banque.loi(self.d), date(2026, 11, 21), n=1, mode="qcm", graine=1)[0]["notion"],
                         "listes")                                               # le lendemain elle est due : elle repasse devant

    def test_acquise_apres_trois_reussites(self):
        for k in range(3):
            o = banque.ouvrir(self.d, "python", J, n=4, mode="qcm", graine=k)
            for q in o["questions"]:
                banque.repondre(self.d, "python", o["seance"], q, {"q1": 2, "q2": 1, "q3": 2}[q], J)
            banque.cloturer(self.d, "python", o["seance"], J)
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual(m["listes"]["etat"], "acquise")
        self.assertEqual(m["fichiers"]["etat"], "acquise")
        self.assertEqual(m["fichiers"]["prochaine"], "2026-11-27")               # 3 réussites d'affilée : dans 7 jours
        self.assertEqual(len(formation.seances(self.f)), 3)

    def test_garder_copie_mot_pour_mot_et_n_ecrit_rien_d_autre(self):
        dossier = self.d / instance.dossier(self.d)
        ton = dossier / "plume/ton-de-voix.md"
        avant = ton.read_text(encoding="utf-8")
        o = banque.ouvrir(self.d, "python", J, n=1, mode="ouvertes")
        texte = "Franchement ? Un fichier ouvert, c'est une porte laissée ouverte."
        r = banque.repondre(self.d, "python", o["seance"], "q4", texte, J, "oral")
        p = banque.garder(self.d, "python", r["reponse"], J)
        self.assertEqual(p.parent, dossier / "plume/exemples")
        self.assertIn("formation-oral-python", p.name)
        self.assertIn(texte, p.read_text(encoding="utf-8"))
        self.assertIn("expression-orale.md", p.read_text(encoding="utf-8"))
        self.assertEqual(ton.read_text(encoding="utf-8"), avant)                 # témoin : la loi du ton n'a pas bougé
        self.assertTrue(banque.reponses(self.f)[0]["garde"])
        with self.assertRaises(formation.Refus):                                 # pas deux fois
            banque.garder(self.d, "python", r["reponse"], J)
        o2 = banque.ouvrir(self.d, "python", J, n=1, mode="qcm", graine=1)
        q = banque.repondre(self.d, "python", o2["seance"], o2["questions"][0], 1, J)
        with self.assertRaises(formation.Refus):                                 # un QCM ne se garde pas
            banque.garder(self.d, "python", q["reponse"], J)

    def test_retest_d_une_formation_acquise_ne_rouvre_pas_son_journal(self):
        formation.seance(self.d, "python", 70, "x", J, type_="exercice")
        ex = self.f / "exercices/01-exercice.md"
        ex.write_text(ex.read_text(encoding="utf-8").replace(formation.RESULTAT_VIDE, "fait"), encoding="utf-8")
        formation.acquise(self.d, "python", "script de tri écrit seul", J)
        o = banque.ouvrir(self.d, "python", date(2026, 12, 20), n=1, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], o["questions"][0], 1, date(2026, 12, 20))
        c = banque.cloturer(self.d, "python", o["seance"], date(2026, 12, 20))
        self.assertFalse(c["au_journal"])
        self.assertEqual(len(formation.seances(self.f)), 1)
        self.assertEqual(formation.verifier(self.d, date(2026, 12, 20))[0], [])

    def test_en_ligne_de_commande(self):
        import io
        from contextlib import redirect_stdout

        def cli(*a):
            s = io.StringIO()
            with redirect_stdout(s):
                code = formation.main([*a, "--racine", str(self.d), "--date", "2026-11-20"])
            return code, s.getvalue()

        self.assertEqual(cli("questions", "python")[0], 0)
        code, sortie = cli("jouer", "python", "--terminal", "--mode", "qcm", "--n", "2", "--graine", "1")
        self.assertEqual(code, 0)
        self.assertNotIn("len compte", sortie)                                   # l'explication ne sort pas avant la réponse
        sid = banque.journal(self.f)[0]["seance"]
        qid = banque.journal(self.f)[0]["questions"][0]
        code, sortie = cli("repondre", "python", "--seance", sid, "--question", qid, "--reponse", "1")
        self.assertEqual(code, 0)
        self.assertRegex(sortie, "✅ juste|❌ la bonne réponse")
        self.assertEqual(cli("maitrise", "python")[0], 0)
        self.assertEqual(cli("clore", "python", "--seance", sid)[0], 0)
        poser(self.f, [QUESTIONS[0] | {"bonne": 9}])
        code, sortie = cli("questions", "python")                                # témoin : banque invalide refusée
        self.assertEqual(code, 1)
        self.assertIn("⛔ rien n'est écrit", sortie)


if __name__ == "__main__":
    unittest.main()
