"""Le chantier dépôts de code après l'essai grandeur nature du 27/11/2026 : la Corbeille au lieu de l'effacement, la
commande complète tirée des étapes, le suivi par l'assistant (trace fraîche, photo d'avant, contrôle), la preuve du
build qui ne touche jamais une base, et un dossier copié vérifié avant le retrait de l'origine."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import carte  # noqa: E402
import ranger  # noqa: E402

AUJ = date.today().isoformat()


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True)


class Corbeille(unittest.TestCase):
    def test_ligne_a_la_corbeille_si_trash_existe(self):
        with mock.patch.object(carte, "CORBEILLE", "/usr/bin/trash"):
            self.assertEqual(carte.ligne_retrait(["/a/.next", "/b c/.turbo"]), "trash /a/.next '/b c/.turbo'")

    def test_temoin_sans_trash_l_effacement_est_dit(self):
        with mock.patch.object(carte, "CORBEILLE", None):
            self.assertTrue(carte.ligne_retrait(["/a/.next"]).startswith("rm -rf -- "))
            r = {"total": 10, "dossiers": 1, "depots": [], "etapes": [{"n": 1, "chemins": ["/a/.next"], "poids": 10,
                 "commande": "rm -rf -- /a/.next", "aujourdhui": False}], "commande": "rm -rf -- /a/.next", "corbeille": False}
            e = carte.ecran_depots(r)
            self.assertIn("ces lignes EFFACENT, sans retour possible", e)
            self.assertNotIn("Corbeille vidée", e)


class CommandeComplete(unittest.TestCase):
    def caches(self):
        return [dict(chemin="/x/a", depot="/x", poids=9e9, dernier=AUJ), dict(chemin="/x/b", depot="/x", poids=2e8, dernier="2026-11-20"),
                dict(chemin="/x/c", depot="/x", poids=5e9, dernier="2026-10-01"), dict(chemin="/x/d", depot="/x", poids=10, dernier="2026-11-25")]

    def test_la_complete_est_la_suite_des_etapes_sans_le_cache_du_jour(self):
        et = carte.etapes(self.caches())
        self.assertEqual(carte.commande_complete(et), "\n".join(e["commande"] for e in et[:-1]))
        self.assertTrue(et[-1]["aujourdhui"])
        self.assertNotIn("/x/a", carte.commande_complete(et))                       # témoin : le cache du jour n'y est pas

    def test_un_petit_cache_du_jour_ne_se_cache_pas_dans_les_miettes(self):
        c = self.caches() + [dict(chemin="/x/e", depot="/x", poids=5, dernier=AUJ)]
        et = carte.etapes(c)
        miettes = next(e for e in et if len(e["chemins"]) > 1 or e["chemins"] == ["/x/d"])
        self.assertNotIn("/x/e", miettes["chemins"])
        self.assertTrue(next(e for e in et if e["chemins"] == ["/x/e"])["aujourdhui"])

    def test_ecran_sans_titre_vide_ni_etape_fantome(self):
        r = {"total": 0, "dossiers": 0, "depots": [], "etapes": [], "commande": "", "processus_verifies": False}
        e = carte.ecran_depots(r, Path("/mon assistant"))
        self.assertNotIn("Outil par outil", e)
        self.assertNotIn("l'étape 1", e)
        self.assertIn("cd '/mon assistant' && python3 scripts/solo.py scan --depots", e)   # n'importe quel Terminal


class Suivi(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        self.racine = self.d / "assistant"; (self.racine / "journal/scan").mkdir(parents=True)
        self.depot = self.d / "app"; (self.depot / ".next").mkdir(parents=True)
        git(self.depot, "init", "-q"); git(self.depot, "config", "user.email", "b@e.org"); git(self.depot, "config", "user.name", "b")
        (self.depot / ".gitignore").write_text(".next\n"); (self.depot / "page.tsx").write_text("a\n")
        git(self.depot, "add", "-A"); git(self.depot, "commit", "-qm", "x")
        (self.depot / "page.tsx").write_text("modifié AVANT l'étape\n")                # un changement qui existait déjà
        self.r = {"etapes": [{"n": 1, "chemins": [str(self.depot / ".next")], "depots": [str(self.depot)], "poids": 1,
                              "commande": "x", "aujourdhui": False}], "depots": [], "commande": "x"}

    def tearDown(self):
        self._t.cleanup()

    def test_trace_fraiche_lue_trace_perimee_refusee(self):
        carte.garder_depots(self.racine, self.r, datetime.now() - timedelta(minutes=5))
        self.assertEqual(carte.relire_depots(self.racine)["etapes"][0]["n"], 1)
        carte.garder_depots(self.racine, self.r, datetime.now() - timedelta(hours=3))
        with self.assertRaisesRegex(ValueError, "trop ancienne"):                     # témoin : la trace de la veille
            carte.relire_depots(self.racine)

    def test_controle_compare_a_la_photo_d_avant(self):
        carte.avant_etape(self.racine, self.r, 1)
        shutil.rmtree(self.depot / ".next")                                        # la ligne de l'utilisateur
        ok, dits = carte.controle_etape(self.racine, 1)
        self.assertTrue(ok, dits)                                                  # le fichier modifié AVANT n'est pas une alerte
        self.assertIn("git : rien de nouveau", " ".join(dits))

    def test_temoin_dossier_encore_la_ou_changement_ne_pendant_l_etape(self):
        carte.avant_etape(self.racine, self.r, 1)
        ok, dits = carte.controle_etape(self.racine, 1)
        self.assertFalse(ok); self.assertIn("encore là", " ".join(dits))
        shutil.rmtree(self.depot / ".next"); (self.depot / "nouveau.ts").write_text("x")
        ok, dits = carte.controle_etape(self.racine, 1)
        self.assertFalse(ok); self.assertIn("né(s) pendant l'étape", " ".join(dits))

    def test_controle_sans_photo_refuse(self):
        with self.assertRaisesRegex(ValueError, "pas de photo"):
            carte.controle_etape(self.racine, 1)


class EssaiDu30(unittest.TestCase):
    """3ᵉ essai de /clean-ordinateur (30/11/2026, 8/10) : (a) faux ⛔ sur un dossier refait aussitôt, (b) dossiers à
    point cachés dans la Corbeille du Finder, (c) trace expirée pendant les questions, (d) étapes renumérotées après
    un scan relancé ; et la phrase sous chaque ligne à coller."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        self.racine = self.d / "assistant"; (self.racine / "journal/scan").mkdir(parents=True)
        self.cache = self.d / "app/socle/__pycache__"; self.cache.mkdir(parents=True)
        self.r = {"etapes": [{"n": 1, "chemins": [str(self.cache)], "depots": [], "poids": 1, "commande": "x",
                              "aujourdhui": False}], "depots": [], "commande": "x"}

    def tearDown(self):
        self._t.cleanup()

    @unittest.skipUnless(hasattr(os.stat_result, "st_birthtime"), "date de création propre à macOS")
    def test_a_un_dossier_refait_aussitot_n_est_pas_un_echec(self):
        carte.avant_etape(self.racine, self.r, 1)
        f = self.racine / "journal/scan/etape-1-avant.json"
        photo = json.loads(f.read_text()); photo["quand"] = datetime.now().timestamp(); f.write_text(json.dumps(photo))
        import time; time.sleep(0.05)
        shutil.rmtree(self.cache); self.cache.mkdir()                              # parti, puis refait par l'import
        ok, dits = carte.controle_etape(self.racine, 1)
        self.assertTrue(ok, dits); self.assertIn("refait(s) aussitôt", " ".join(dits))

    def test_a_temoin_un_dossier_jamais_parti_reste_un_echec(self):
        carte.avant_etape(self.racine, self.r, 1)                                  # la photo est prise APRÈS sa naissance
        ok, dits = carte.controle_etape(self.racine, 1)
        self.assertFalse(ok); self.assertIn("encore là", " ".join(dits))

    def test_b_et_c011_chaque_ligne_dit_dessous_ce_qu_elle_fait(self):
        r = {"total": 3e8, "dossiers": 2, "depots": [], "corbeille": True, "commande": "trash /p/web/.next\ntrash /p/api/x",
             "etapes": [{"n": 1, "chemins": ["/p/web/.next"], "poids": 2e8, "commande": "trash /p/web/.next", "aujourdhui": False},
                        {"n": 2, "chemins": ["/p/api/x", "/p/api/y"], "poids": 1e8, "commande": "trash /p/api/x /p/api/y", "aujourdhui": False}]}
        with mock.patch.object(carte, "CORBEILLE", "/usr/bin/trash"):
            lignes = carte.ecran_depots(r).splitlines()
        for e in r["etapes"]:
            i = lignes.index("   " + e["commande"])
            self.assertTrue(lignes[i + 1].startswith("   ↳ Cette ligne envoie à la Corbeille"), lignes[i + 1])
            self.assertIn("ni ton code, ni git", lignes[i + 1]); self.assertIn("Remettre", lignes[i + 1])
        self.assertIn("Cmd + Maj + .", lignes[lignes.index("   trash /p/web/.next") + 1])       # (b) dossier à point
        self.assertNotIn("Cmd + Maj + .", lignes[lignes.index("   trash /p/api/x /p/api/y") + 1])  # témoin : sans point
        with mock.patch.object(carte, "CORBEILLE", None):
            self.assertIn("EFFACE", carte.dit_retrait(["/p/web/.next"], 2e8))        # témoin : l'effacement est dit
        r2 = {"total": 0, "dossiers": 0, "depots": [], "etapes": [], "commande": "", "processus_verifies": False}
        l2 = carte.ecran_depots(r2, Path("/a")).splitlines()
        i = next(k for k, l in enumerate(l2) if "scan --depots" in l and l.startswith("    cd"))
        self.assertTrue(l2[i + 1].strip().startswith("↳ Cette ligne mesure"))

    def test_c_une_trace_d_une_heure_se_relit_encore(self):
        carte.garder_depots(self.racine, self.r, datetime.now() - timedelta(minutes=39))
        self.assertEqual(carte.relire_depots(self.racine)["etapes"][0]["n"], 1)
        carte.garder_depots(self.racine, self.r, datetime.now() - timedelta(hours=3))
        with self.assertRaisesRegex(ValueError, "trop ancienne"):                     # témoin
            carte.relire_depots(self.racine)

    def test_d_un_scan_relance_garde_les_numeros(self):
        e = lambda chemins: {"chemins": chemins, "poids": 1, "commande": "trash " + " ".join(chemins), "aujourdhui": False}
        avant = {"jour": AUJ, "etapes": [dict(e(["/a"]), n=1), dict(e(["/b"]), n=2), dict(e(["/c", "/d"]), n=3), dict(e(["/z"]), n=4)]}
        carte.garder_depots(self.racine, avant)
        apres = {"jour": AUJ, "etapes": [dict(e(["/c"]), n=1), dict(e(["/z"]), n=2), dict(e(["/neuf"]), n=3)]}  # /a et /b faits
        r = carte.numeros_stables(self.racine, apres)
        self.assertEqual([(x["chemins"], x["n"]) for x in r["etapes"]], [(["/c"], 3), (["/z"], 4), (["/neuf"], 5)])
        self.assertEqual(r["commande"], "trash /c\ntrash /z\ntrash /neuf")
        hier = {"jour": "2000-01-01", "etapes": [dict(e(["/c"]), n=1)]}                 # témoin : une trace d'un autre jour
        carte.garder_depots(self.racine, {"jour": "1999-01-01", "etapes": [dict(e(["/c"]), n=7)]})
        self.assertEqual(carte.numeros_stables(self.racine, hier)["etapes"][0]["n"], 1)


class PreuveBuild(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve(); self.racine = self.d / "a"; (self.racine / "journal/scan").mkdir(parents=True)
        self.depot = self.d / "web"; self.depot.mkdir()

    def tearDown(self):
        self._t.cleanup()

    def pj(self, build):
        (self.depot / "package.json").write_text(json.dumps({"scripts": {"build": build}}))

    def test_ligne_de_preuve_avec_le_bon_outil(self):
        self.pj("next build"); (self.depot / "pnpm-lock.yaml").write_text("")
        b = carte.preuve_build(self.racine, str(self.depot))
        self.assertIn("pnpm run build >", b["ligne"]); self.assertIn("journal/scan/build-web.txt", b["ligne"])
        self.assertEqual(b["script"], "next build")

    def test_temoin_un_build_qui_touche_une_base_ou_deploie_n_est_jamais_propose(self):
        for s in ("prisma migrate deploy && next build", "next build && supabase db push", "npm run seed && next build", "vercel --prod"):
            self.pj(s)
            b = carte.preuve_build(self.racine, str(self.depot))
            self.assertIsNone(b["ligne"], s); self.assertIn("jamais proposé", b["raison"])

    def test_sans_script_build_non_mesure(self):
        self.assertIn("non mesurée", carte.preuve_build(self.racine, str(self.depot))["raison"])
        self.pj("")
        self.assertIn("non mesurée", carte.preuve_build(self.racine, str(self.depot))["raison"])

    def test_lecture_du_resultat(self):
        f = self.racine / "journal/scan/build-web.txt"; depuis = datetime.now() - timedelta(minutes=1)
        self.assertIsNone(carte.lire_build(self.racine, str(self.depot), depuis)[0])
        f.write_text("compilé\ncode 0\n"); self.assertTrue(carte.lire_build(self.racine, str(self.depot), depuis)[0])
        f.write_text("x\ny\nerreur fatale\ncode 1\n"); ok, dit = carte.lire_build(self.racine, str(self.depot), depuis)
        self.assertFalse(ok); self.assertIn("erreur fatale", dit)
        self.assertIsNone(carte.lire_build(self.racine, str(self.depot), datetime.now() + timedelta(minutes=1))[0])   # témoin : ancien


class FormesUnicode(unittest.TestCase):
    def test_protege_et_mise_de_cote_reconnus_sous_les_deux_formes(self):
        import unicodedata
        import scan
        nfc = Path(unicodedata.normalize("NFC", "/Users/x/Mes sons à garder"))
        nfd = Path(unicodedata.normalize("NFD", "/Users/x/Mes sons à garder/kick.txt"))
        cfg = {"proteges": {"extensions": [], "chemins": [str(nfc)]}}
        with mock.patch.object(scan, "chemin", side_effect=lambda c: Path(c)):
            self.assertTrue(scan.protege(nfd, cfg))
            self.assertFalse(scan.protege(Path("/Users/x/Autre/kick.txt"), cfg))   # témoin

class CopieDeDossier(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        self.de = self.d / "photos"; (self.de / "sous").mkdir(parents=True)
        for i in range(3):
            (self.de / "sous" / f"{i}.jpg").write_bytes(b"x" * 100)
        (self.d / "vers").mkdir()

    def tearDown(self):
        self._t.cleanup()

    def entre_disques(self):
        return mock.patch.object(ranger.os, "rename", side_effect=OSError("autre disque"))

    def test_copie_complete_puis_origine_retiree(self):
        with self.entre_disques():
            ranger._deplacer(self.de, self.d / "vers")
        self.assertFalse(self.de.exists()); self.assertEqual(len(list((self.d / "vers/photos/sous").iterdir())), 3)

    def test_temoin_copie_incomplete_origine_intacte(self):
        vraie = shutil.copytree

        def amputee(src, dst, *a, **k):                                           # copytree se rappelle pour chaque sous-dossier
            r = vraie(src, dst, *a, **k)
            f = Path(dst) / "sous/2.jpg"
            if f.exists():
                os.remove(f)
            return r
        with self.entre_disques(), mock.patch.object(ranger.shutil, "copytree", side_effect=amputee):
            with self.assertRaisesRegex(OSError, "incomplète, origine intacte"):
                ranger._deplacer(self.de, self.d / "vers")
        self.assertEqual(len(list((self.de / "sous").iterdir())), 3)               # l'origine n'a pas bougé
        self.assertFalse((self.d / "vers/photos").exists())                        # la copie ratée est retirée


if __name__ == "__main__":
    unittest.main()
