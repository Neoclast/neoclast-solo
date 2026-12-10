"""/formation, le serveur de la page (sécurisation du 20/11/2026) : JSON inerte même avec `<!--`, CSP par empreinte
(jamais `unsafe-inline`), délai par connexion, chemin non ASCII, Content-Type, `Origin: null`, garde de séance de
`garder`, corps trop gros, reprise d'une page rechargée. Chaque garde a son témoin."""
import base64
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import unittest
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
from test_formation_page import appel  # noqa: E402

J = date(2026, 11, 20)


def brut(port: int, requete: bytes, attente: float = 3) -> bytes:
    with socket.create_connection(("127.0.0.1", port), timeout=attente) as s:
        s.sendall(requete)
        out = b""
        try:
            while chunk := s.recv(65536):
                out += chunk
        except socket.timeout:
            pass
        return out


class Serveur(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "tenir l'entretien", J, objectif_type="entretien")
        poser(self.f)
        self.o = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        self.demarrer(self.o)

    def demarrer(self, o):
        self.s, self.url = formation_page.serveur(self.d, "python", o, J)
        self.fil = threading.Thread(target=self.s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.fil.start()
        self.jeton = self.url.rstrip("/").rsplit("/", 1)[1]

    def tearDown(self):
        self.s.shutdown()
        self.s.server_close()
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_un_commentaire_html_dans_une_question_garde_la_page_lisible(self):
        poser(self.f, [QUESTIONS[0] | {"enonce": "Un commentaire HTML : <!-- x --> & </script>"}])
        o = banque.ouvrir(self.d, "python", J, n=1, mode="qcm")
        html = formation_page.page(self.d, "python", o)
        brut_json = re.search(r'<script type="application/json" id="donnees">(.*?)</script>', html, re.S)[1]
        self.assertNotIn("<", brut_json)
        self.assertEqual(json.loads(brut_json)["questions"][0]["enonce"], "Un commentaire HTML : <!-- x --> & </script>")
        formation.nouvelle(self.d, "HTML <!-- bases", "guide", "x", J)            # le tableau garde toutes ses cartes
        t = formation_page.tableau(self.d, J).read_text(encoding="utf-8")
        donnees = json.loads(re.search(r'id="donnees">(.*?)</script>', t, re.S)[1])
        self.assertEqual(len(donnees["formations"]), 2)

    def test_la_csp_n_autorise_que_le_script_du_gabarit(self):
        code, html = appel(self.url)
        r = brut(self.s.server_port, f"GET /{self.jeton}/ HTTP/1.1\r\nHost: 127.0.0.1:{self.s.server_port}\r\nConnection: close\r\n\r\n".encode())
        politique = re.search(rb"Content-Security-Policy: ([^\r]+)", r)[1].decode()
        directive = next(x for x in politique.split(";") if x.strip().startswith("script-src"))
        self.assertNotIn("unsafe-inline", directive)
        self.assertIn("frame-ancestors 'none'", politique)
        script = re.search(r"<script>(.*?)</script>", html, re.S)[1]
        attendu = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"'sha256-{attendu}'", politique)
        t = formation_page.tableau(self.d, J).read_text(encoding="utf-8")       # la vue ouverte en file:// a sa CSP
        self.assertIn('http-equiv="Content-Security-Policy"', t)
        self.assertNotIn("__CSP__", t)
        script_t = re.search(r"<script>(.*?)</script>", t, re.S)[1]
        self.assertIn(base64.b64encode(hashlib.sha256(script_t.encode()).digest()).decode(), t)

    def test_une_connexion_muette_ne_bloque_pas_le_serveur(self):
        self.s.shutdown()
        self.s.server_close()
        ancien = formation_page.DELAI_CONNEXION
        formation_page.DELAI_CONNEXION = 0.5
        try:
            s, url = formation_page.serveur(self.d, "python", self.o, J)
        finally:
            formation_page.DELAI_CONNEXION = ancien
        s.timeout = 0.1
        muette = socket.create_connection(("127.0.0.1", s.server_port))
        try:
            debut = time.monotonic()
            s.handle_request()                                                     # la connexion muette
            self.assertLess(time.monotonic() - debut, 3)
        finally:
            muette.close()
            s.server_close()
        self.s, self.url = formation_page.serveur(self.d, "python", self.o, J)    # pour tearDown
        self.fil = threading.Thread(target=self.s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.fil.start()

    def test_un_chemin_non_ascii_rend_404_sans_trace(self):
        r = brut(self.s.server_port, f"GET /\xe9/ HTTP/1.1\r\nHost: 127.0.0.1:{self.s.server_port}\r\nConnection: close\r\n\r\n".encode("latin-1"))
        self.assertIn(b" 404 ", r.split(b"\r\n", 1)[0])

    def test_un_post_qui_n_est_pas_du_json_est_refuse(self):
        port = self.s.server_port
        corps = b'{"question": "q1", "reponse": 2}'
        r = brut(port, (f"POST /{self.jeton}/repondre HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: text/plain\r\n"
                        f"Content-Length: {len(corps)}\r\nConnection: close\r\n\r\n").encode() + corps)
        self.assertIn(b" 415 ", r.split(b"\r\n", 1)[0])
        self.assertEqual(banque.reponses(self.f), [])
        self.assertEqual(appel(self.url + "repondre", {"question": "q1", "reponse": 2})[0], 200)   # témoin

    def test_origin_null_refuse(self):
        self.assertEqual(appel(self.url + "repondre", {"question": "q1", "reponse": 2}, {"Origin": "null"})[0], 404)
        self.assertEqual(banque.reponses(self.f), [])

    def test_corps_trop_gros_refuse(self):
        port = self.s.server_port
        r = brut(port, (f"POST /{self.jeton}/repondre HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
                        f"Content-Length: {formation_page.CORPS_MAX + 1}\r\nConnection: close\r\n\r\n").encode())
        self.assertIn(b" 413 ", r.split(b"\r\n", 1)[0])

    def test_garder_refuse_une_vraie_reponse_d_une_autre_seance(self):
        autre = banque.ouvrir(self.d, "python", J, n=4, mode="mixte", graine=1)
        rid = banque.repondre(self.d, "python", autre["seance"], "q4", "Pour libérer la ressource.", J)["reponse"]
        self.assertEqual(appel(self.url + "garder", {"reponse": rid})[0], 400)
        self.assertFalse(next(r for r in banque.reponses(self.f) if r["id"] == rid)["garde"])

    def test_une_page_rechargee_reprend_ou_elle_en_etait(self):
        appel(self.url + "repondre", {"question": self.o["questions"][0], "reponse": 1})
        _, html = appel(self.url)                                                  # rechargement
        d = json.loads(re.search(r'id="donnees">(.*?)</script>', html, re.S)[1])
        self.assertEqual([f["question"] for f in d["faites"]], [self.o["questions"][0]])
        self.assertIn("i = libre(0);", html)

    def test_une_entree_inattendue_rend_une_erreur_json(self):
        code, r = appel(self.url + "repondre", {"question": "q1", "reponse": True})
        self.assertEqual(code, 400)
        self.assertIn("erreur", json.loads(r))


if __name__ == "__main__":
    unittest.main()
