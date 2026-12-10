"""/formation dans le navigateur (20/11/2026) : la page d'une séance ne porte pas les réponses, le serveur n'écoute que
cette machine et exige son jeton, le tableau de bord est une vue générée."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import formation_banque as banque  # noqa: E402
import formation_page  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402
from test_formation_banque import QUESTIONS, poser  # noqa: E402

J = date(2026, 11, 20)


def appel(url: str, corps: dict | None = None, entetes: dict | None = None) -> tuple[int, str]:
    r = urllib.request.Request(url, data=None if corps is None else json.dumps(corps).encode(),
                               headers={"Content-Type": "application/json", **(entetes or {})},
                               method="GET" if corps is None else "POST")
    try:
        with urllib.request.urlopen(r, timeout=5) as f:
            return f.status, f.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


class Page(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "tenir l'entretien technique", J, objectif_type="entretien")
        poser(self.f)
        self.o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", oral=True, graine=1)
        self.s, self.url = formation_page.serveur(self.d, "python", self.o, J)
        self.fil = threading.Thread(target=self.s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.fil.start()

    def tearDown(self):
        self.s.shutdown()
        self.s.server_close()
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_la_page_ne_porte_ni_reponse_ni_explication(self):
        code, html = appel(self.url)
        self.assertEqual(code, 200)
        self.assertIn("Que rend len([1, 2]) ?", html)
        for secret in ("len compte les éléments", "libérer la ressource", '"bonne"', '"attendu"'):
            self.assertNotIn(secret, html)
        self.assertIn('"oral": true', html)
        self.assertIn('"chrono": 120', html)                                     # objectif entretien : le chrono de la loi

    def test_temoins_sans_jeton_ou_d_ailleurs_rien(self):
        base = self.url.rsplit("/", 2)[0]
        self.assertEqual(appel(base + "/")[0], 404)
        self.assertEqual(appel(base + "/mauvais-jeton/")[0], 404)
        self.assertEqual(appel(base + "/mauvais-jeton/repondre", {"question": "q1", "reponse": 2})[0], 404)
        self.assertEqual(appel(self.url + "repondre", {"question": "q1", "reponse": 2}, {"Host": "evil.example"})[0], 404)
        self.assertEqual(appel(self.url + "repondre", {"question": "q1", "reponse": 2}, {"Origin": "https://evil.example"})[0], 404)
        self.assertEqual(appel(self.url + "autre", {})[0], 404)
        self.assertEqual(banque.reponses(self.f), [])                            # rien n'a été rangé
        self.assertEqual(self.s.server_address[0], "127.0.0.1")

    def test_une_seance_par_la_page(self):
        code, r = appel(self.url + "repondre", {"question": "q1", "reponse": 2})
        self.assertEqual((code, json.loads(r)["juste"]), (200, True))
        self.assertEqual(appel(self.url + "repondre", {"question": "q1", "reponse": 2})[0], 400)   # déjà répondue
        appel(self.url + "repondre", {"question": "q2", "reponse": 1})
        appel(self.url + "repondre", {"question": "q3", "reponse": 1})
        code, r = appel(self.url + "repondre", {"question": "q4", "reponse": "On libère la ressource.", "oral": True})
        rid = json.loads(r)["reponse"]
        self.assertEqual(json.loads(r)["attendu"], QUESTIONS[3]["attendu"])      # rendus APRÈS la réponse
        self.assertEqual(appel(self.url + "garder", {"reponse": "s-ailleurs-01"})[0], 400)
        code, r = appel(self.url + "garder", {"reponse": rid})
        self.assertEqual(code, 200)
        self.assertTrue((self.d / json.loads(r)["exemple"]).is_file())
        code, r = appel(self.url + "fin", {})
        self.assertEqual(json.loads(r), {"reponses": 4, "en_attente": 1})        # une ouverte attend sa note
        self.assertTrue(self.s.fini)
        self.assertEqual(formation.seances(self.f), [])                          # pas de ligne au journal avant la note
        self.assertEqual(banque.reponses(self.f)[-1]["mode"], "oral")
        banque.noter(self.d, "python", rid, 80, "juste, à compléter par le tampon", J)
        self.assertEqual(banque.cloturer(self.d, "python", self.o["seance"], J)["score"], 70)

    def test_qcm_seuls_la_fin_clot_et_inscrit(self):
        o = banque.ouvrir(self.d, "python", J, n=1, mode="qcm", graine=1)
        s, url = formation_page.serveur(self.d, "python", o, J)
        fil = threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        fil.start()
        try:
            appel(url + "repondre", {"question": o["questions"][0], "reponse": 1})
            r = json.loads(appel(url + "fin", {})[1])
        finally:
            s.shutdown()
            s.server_close()
        self.assertEqual(r["en_attente"], 0)
        self.assertEqual(len(formation.seances(self.f)), 1)

    def test_une_balise_dans_une_question_reste_du_texte(self):
        poser(self.f, [QUESTIONS[0] | {"enonce": "</script><script>alert(1)</script>"}])
        o = banque.ouvrir(self.d, "python", J, n=1, mode="qcm")
        html = formation_page.page(self.d, "python", o)
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertEqual(html.count("</script>"), 2)                             # les deux balises du gabarit, pas une de plus

    def test_tableau_de_bord(self):
        appel(self.url + "repondre", {"question": "q1", "reponse": 1})
        p = formation_page.tableau(self.d, J)
        self.assertEqual(p, self.d / "_vues/formations.html")
        html = p.read_text(encoding="utf-8")
        self.assertIn("VUE GÉNÉRÉE", html)
        d = formation_page.donnees_tableau(self.d, J)["formations"][0]
        self.assertEqual((d["sujet"], d["dues"]), ("Python", 1))
        self.assertEqual({n["notion"]: n["etat"] for n in d["notions"]}, {"listes": "a_revoir", "fichiers": "neuve"})
        self.assertNotIn("len compte les éléments", html)                        # la vue ne porte pas les réponses
        nue = formation.nouvelle(self.d, "RAG", "guide", "x", J)
        self.assertIn("questions.yml", {x["slug"]: x for x in formation_page.donnees_tableau(self.d, J)["formations"]}[nue.name]["banque"])


if __name__ == "__main__":
    unittest.main()
