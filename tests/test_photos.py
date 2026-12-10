"""`solo scan --photos` (27/11/2026) : la photothèque comptée en lecture seule par une petite application,
les captures rangées dans un album de tri seulement après les comptes du jour, le total contrôlé, jamais d'échec muet."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import test_scan  # noqa: E402

JOUR = date(2026, 11, 27)
COMPTES = {"mode": "compter", "acces": "complet", "total": 21858, "photos": 20033, "videos": 1825, "albums": 28,
           "captures": 3686, "rafales": 22, "live": 8282, "favoris": 51, "masques": 0, "videos_longues": 32,
           "par_an": {"2025": 1825, "2026": 2268}, "doublons": {"groupes": 635, "copies": 688, "octets": 1_920_000_000}}
ALBUM = {"mode": "album", "acces": "complet", "album": "À trier — captures", "cree": True, "captures": 3686,
         "ajoutees": 3686, "dans_album": 3686, "total_avant": 21858, "total_apres": 21858}


class Photos(test_scan.Decor, unittest.TestCase):
    def setUp(self):
        super().setUp()
        import photos
        self.photos = photos
        self.app = tempfile.TemporaryDirectory()
        self.envapp = mock.patch.dict(os.environ, {"SOLO_PHOTOS_DIR": self.app.name})
        self.envapp.start()

    def tearDown(self):
        self.envapp.stop()
        self.app.cleanup()
        super().tearDown()

    def cli(self, *args, lancer=None):
        out = io.StringIO()
        with mock.patch.object(self.photos, "lancer", lancer or mock.Mock(side_effect=AssertionError("lancé"))), redirect_stdout(out):
            code = self.scan.main(["--photos", *args, "--racine", str(self.d), "--date", JOUR.isoformat()])
        return code, out.getvalue()

    # — les comptes ————————————————————————————————————————————————————————————————————————
    def test_comptes_ecran_et_trace(self):
        code, out = self.cli(lancer=mock.Mock(return_value=dict(COMPTES)))
        self.assertEqual(code, 0)
        for attendu in ("lecture seule", "21 858 éléments", "3 686", "17 %", "688 copie(s) en trop", "1,92 Go",
                        "probables, pas prouvés", "« Doublons »"):
            self.assertIn(attendu, out)
        trace = json.loads((self.d / self.photos.TRACE).read_text(encoding="utf-8"))
        self.assertEqual((trace["jour"], trace["captures"]), (JOUR.isoformat(), 3686))
        self.assertNotIn("chemin", json.dumps(trace))                      # des comptes, aucun nom de fichier

    def test_acces_refuse_dit_ou_l_autoriser(self):
        code, out = self.cli(lancer=mock.Mock(return_value={"mode": "compter", "acces": "refuse", "statut": 2}))
        self.assertEqual(code, 1)
        self.assertIn("Confidentialité et sécurité → Photos", out)

    def test_acces_limite_le_dit(self):
        code, out = self.cli(lancer=mock.Mock(return_value=dict(COMPTES, acces="limite")))
        self.assertIn("Accès limité", out)

    # — l'album : seulement après les comptes du jour ———————————————————————————————————————————
    def test_album_refuse_sans_comptes(self):
        code, out = self.cli("--album")                                     # lancer lèverait : il ne doit pas être appelé
        self.assertEqual(code, 1)
        self.assertIn("album non créé", out)

    def test_album_refuse_si_comptes_d_un_autre_jour(self):
        self.photos.garder(self.d, dict(COMPTES, jour="2026-11-26"))
        self.assertEqual(self.cli("--album")[0], 1)

    def test_album_refuse_sans_capture(self):
        self.photos.garder(self.d, dict(COMPTES, captures=0, jour=JOUR.isoformat()))
        self.assertIn("aucune capture", self.cli("--album")[1])

    def test_album_apres_comptes_et_total_controle(self):
        self.photos.garder(self.d, dict(COMPTES, jour=JOUR.isoformat()))
        lancer = mock.Mock(return_value=dict(ALBUM))
        code, out = self.cli("--album", lancer=lancer)
        lancer.assert_called_once_with("album")
        self.assertEqual(code, 0)
        self.assertIn("créé", out)
        self.assertIn("total de la photothèque inchangé (21 858 éléments)", out)
        self.assertIn("Supprimer l'album ne supprime aucune photo", out)

    def test_album_total_change_alerte(self):
        self.photos.garder(self.d, dict(COMPTES, jour=JOUR.isoformat()))
        code, out = self.cli("--album", lancer=mock.Mock(return_value=dict(ALBUM, total_apres=21857)))
        self.assertEqual(code, 1)
        self.assertIn("⛔ le total a changé", out)

    # 28/11 (essai rejoué de /clean-ordinateur) : l'album « retrouvé » et un total qui a bougé entre les comptes et l'album
    def test_album_retrouve_dit_qu_il_vient_d_un_passage_precedent(self):
        self.photos.garder(self.d, dict(COMPTES, jour=JOUR.isoformat()))
        code, out = self.cli("--album", lancer=mock.Mock(return_value=dict(ALBUM, cree=False, ajoutees=12)))
        self.assertEqual(code, 0)
        self.assertIn("retrouvé (créé lors d'un passage précédent", out)

    def test_album_explique_un_total_qui_a_bouge_depuis_les_comptes(self):
        self.photos.garder(self.d, dict(COMPTES, jour=JOUR.isoformat(), fait_a="2026-11-27T10:05:00"))
        code, out = self.cli("--album", lancer=mock.Mock(return_value=dict(ALBUM, total_avant=21788, total_apres=21788)))
        self.assertEqual(code, 0)                                                 # le rangement, lui, n'a rien changé
        self.assertIn("passée de 21 858 à 21 788 éléments (−70)", out)
        self.assertIn("doublons fusionnés", out)
        code, out = self.cli("--album", lancer=mock.Mock(return_value=dict(ALBUM)))
        self.assertNotIn("Entre les comptes", out)                                # témoin : la trace est celle de l'album

    def test_le_chantier_photos_ne_casse_ni_le_scan_ni_la_raison(self):
        b = self.scan.scanner(self.d, date(2026, 11, 25))
        self.photos.garder(self.d, dict(ALBUM, jour=JOUR.isoformat()))            # journal/scan/photos.json, après les dates
        (self.d / "journal/scan/2026-11-26.json").write_text(json.dumps(dict(ALBUM, jour="2026-11-26")), encoding="utf-8")
        self.assertEqual(self.scan.precedent(self.d)["jour"], "2026-11-25")       # ni photos.json, ni un daté abîmé
        dossier = next(d for d, l in b["dossiers"].items() if "ferme" not in l)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.scan.main(["--raison", dossier, "mes factures", "--racine", str(self.d),
                                             "--date", JOUR.isoformat()]), 0)
            self.assertEqual(self.scan.main(["--racine", str(self.d), "--date", JOUR.isoformat()]), 0)
        self.assertIn("raison gardée", out.getvalue())
        self.assertIn("2026-11-25", out.getvalue())                               # comparé au vrai bilan précédent
        self.assertIn("dossiers", json.loads((self.d / f"journal/scan/{JOUR.isoformat()}.json").read_text(encoding="utf-8")))

    # — jamais d'échec muet ——————————————————————————————————————————————————————————————————
    def test_sans_application_ouvrable_donne_la_ligne_du_terminal(self):
        code, out = self.cli(lancer=mock.Mock(side_effect=OSError("bac à sable")))
        self.assertEqual(code, 1)
        self.assertIn(f"cd {self.d}", out.replace("'", ""))
        self.assertIn("scan --photos --relire", out)

    def test_personne_pour_cliquer_le_dit(self):                          # 27/11 : le Mac était inactif, pas le bac à sable
        code, out = self.cli(lancer=mock.Mock(side_effect=subprocess.TimeoutExpired("open", 600)))
        self.assertEqual(code, 1)
        self.assertIn("attend une réponse sur le Mac", out)
        self.assertNotIn("ne peut pas ouvrir", out)

    def test_sans_outils_d_apple_le_dit(self):
        with mock.patch.object(self.photos, "compilateur", return_value=None):
            with self.assertRaises(self.photos.OutilsManquants) as e:
                self.photos.construire()
        self.assertIn("xcode-select --install", str(e.exception))
        code, out = self.cli(lancer=mock.Mock(side_effect=self.photos.OutilsManquants()))
        self.assertIn("xcode-select --install", out)

    def test_relire_trace_fraiche_seulement(self):
        self.photos.garder(self.d, self.photos.verifier(dict(COMPTES), JOUR))
        self.assertEqual(self.photos.relire(self.d)["captures"], 3686)
        with self.assertRaises(ValueError):
            self.photos.relire(self.d, datetime.now() + timedelta(minutes=31))

    # — l'application : reconstruite seulement si sa source change ——————————————————————————————
    def test_pas_de_reconstruction_si_source_identique(self):
        d = Path(self.app.name)
        with mock.patch.object(self.photos, "compilateur", return_value=None):
            with self.assertRaises(self.photos.OutilsManquants):
                self.photos.construire(d)                                   # rien de construit : il faudrait compiler
            exe = d / f"{self.photos.NOM_APP}.app/Contents/MacOS/phototheque"
            exe.parent.mkdir(parents=True, exist_ok=True)
            exe.write_text("binaire")
            import hashlib
            (d / "empreinte").write_text(hashlib.sha256((self.photos.source() + self.photos._plist()).encode()).hexdigest())
            self.assertEqual(self.photos.construire(d).name, f"{self.photos.NOM_APP}.app")   # gardée, sans compiler

    def test_raison_d_usage_declaree(self):
        plist = self.photos._plist()
        self.assertIn("NSPhotoLibraryUsageDescription", plist)            # sans elle, macOS refuse sans fenêtre (27/11)
        self.assertIn("Aucune photo n'est déplacée, modifiée ni supprimée", plist)

    @unittest.skipUnless(shutil.which("xcrun") or shutil.which("swiftc"), "outils de ligne de commande d'Apple absents")
    def test_source_swift_compile(self):
        swiftc = self.photos.compilateur()
        if not swiftc:
            self.skipTest("swiftc introuvable")
        src = Path(self.app.name) / "p.swift"
        src.write_text(self.photos.source(), encoding="utf-8")
        r = subprocess.run([*swiftc, "-typecheck", str(src)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        for interdit in ("deleteAssets", "PHAssetChangeRequest", "removeAssets"):   # ni suppression ni retrait
            self.assertNotIn(interdit, self.photos.source())


if __name__ == "__main__":
    unittest.main()
