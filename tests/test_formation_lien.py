"""La séance de formation en lien privé (séance d'essai du 06/12/2026 : sous Claude Code, le port de la page locale est
refusé ; la session était passée au terminal pour dix questions, « faut pas déconner »). La page à publier ne porte ni
bonne réponse ni explication ; `formation recevoir` range d'un coup le document `reponses/<séance>` de sa base et clôt
la séance ; un port refusé dit l'étape suivante (`--lien`), pas `--terminal`. Données fictives seulement."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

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


class SeanceEnLien(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "réussir le test", J)
        poser(self.f, QUESTIONS[:3])                                  # trois QCM

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def cli(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = formation.main([*args, "--racine", str(self.d), "--date", J.isoformat()])
        return code, out.getvalue()

    def doc(self, seance: str, reponses: list, enveloppe: bool = False) -> Path:
        d = {"seance": seance, "envoye_le": "2026-11-20T09:00:00Z", "reponses": reponses}
        f = Path(self.t.name) / "reponses.json"
        f.write_text(json.dumps({"data": d} if enveloppe else d), encoding="utf-8")
        return f

    def test_la_page_en_lien_ne_porte_ni_reponse_ni_explication(self):
        code, s = self.cli("jouer", "python", "--lien", "--mode", "qcm", "--graine", "1")
        self.assertEqual(code, 0, s)
        html = (self.d / formation_page.vue_lien("python")).read_text(encoding="utf-8")
        self.assertIn("Que rend len([1, 2]) ?", html)
        for secret in ("len compte les éléments", "On compte à partir de zéro", '"bonne"', '"explication"', '"attendu"'):
            self.assertNotIn(secret, html)
        self.assertIn('db.doc("reponses/" + D.seance)', html)                   # l'envoi va dans la base de la page
        self.assertNotIn("__DONNEES__", html)
        self.assertNotIn("Content-Security-Policy", html)                       # l'hôte des pages pose la sienne
        self.assertIn("publie-la avec ton outil de pages", s)
        self.assertIn('"read": "admin"', s)                                     # la base telle qu'elle a marché
        self.assertIn("formation recevoir python --seance", s)

    def test_le_lien_garde_se_republie_au_meme_endroit(self):
        self.assertEqual(self.cli("lien", "python", "--url", "pas-une-adresse")[0], 1)          # témoin : refusé
        self.assertEqual(self.cli("lien", "python", "--url", "https://exemple.test/page/abc")[0], 0)
        code, s = self.cli("jouer", "python", "--lien", "--mode", "qcm")
        self.assertIn("republie-la à son lien, qui ne change pas : https://exemple.test/page/abc", s)

    def test_recevoir_range_tout_et_clot(self):
        _, s = self.cli("jouer", "python", "--lien", "--mode", "qcm", "--graine", "1", "--json")
        o = json.loads(s.split("\n🕰️")[0]) if s.lstrip().startswith("{") else None
        sid = o["seance"] if o else banque.seances_ouvertes(self.f).popitem()[0]
        f = self.doc(sid, [{"question": "q1", "reponse": 2}, {"question": "q2", "reponse": 2},
                           {"question": "q3", "reponse": 2}], enveloppe=True)       # la forme rendue par la base
        code, s = self.cli("recevoir", "python", "--seance", sid, "--depuis", str(f))
        self.assertEqual(code, 0, s)
        self.assertIn("✅ q1", s)
        self.assertIn("❌ q2", s)
        self.assertIn(f"séance {sid}", s)
        self.assertNotIn(sid, banque.seances_ouvertes(self.f))                   # close
        self.assertEqual(len([r for r in banque.reponses(self.f) if r["seance"] == sid]), 3)

    def test_temoins_recevoir_refuse_sans_rien_ranger(self):
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        autre = self.doc("s-19990101-01", [{"question": "q1", "reponse": 2}])
        self.assertEqual(self.cli("recevoir", "python", "--seance", o["seance"], "--depuis", str(autre))[0], 1)
        etrangere = self.doc(o["seance"], [{"question": "q99", "reponse": 1}])
        self.assertEqual(self.cli("recevoir", "python", "--seance", o["seance"], "--depuis", str(etrangere))[0], 1)
        self.assertEqual(banque.reponses(self.f), [])                            # rien n'a été rangé

    def test_port_refuse_dit_le_lien_et_garde_la_seance(self):
        with mock.patch.object(formation_page, "servir", side_effect=PermissionError(1, "Operation not permitted")):
            code, s = self.cli("jouer", "python", "--mode", "qcm", "--sans-ouvrir")
        self.assertEqual(code, 3)
        self.assertIn("--lien --seance", s)
        sid = next(iter(banque.seances_ouvertes(self.f)))
        code, s = self.cli("jouer", "python", "--lien", "--seance", sid)          # la même séance, sans doublon
        self.assertEqual(code, 0, s)
        self.assertEqual(len(banque.seances_ouvertes(self.f)), 1)


if __name__ == "__main__":
    unittest.main()
