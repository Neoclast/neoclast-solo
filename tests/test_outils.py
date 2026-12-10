"""Les outils externes (20/11/2026) : ce que l'assistant sait d'un outil est daté, périmé après la veille, et ne
s'écrit que par une fiche proposée et acceptée ; une fiche mal formée est refusée sans rien écrire."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import outils  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 20)
VOIX = {"id": "elevenlabs", "nom": "ElevenLabs", "thematique": "voix", "acces": "api", "plan": "gratuit",
        "limites": "un quota mensuel de caractères", "cout": "au-delà, abonnement mensuel", "vu_le": "2026-11-20",
        "source": "https://exemple.org/tarifs"}


class Outils(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "comptes": None, "priorites": ["projets"]}, self.d, J), self.d)   # outils : pour tous
        os.environ["SOLO_DONNEES"] = str(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_pose_pour_tous_avec_ses_graines(self):
        self.assertTrue((self.d / "config/outils.yml").is_file())
        self.assertTrue((self.d / "outils").is_dir() and (self.d / "journal/outils").is_dir())
        r = outils.registre(self.d, J)
        self.assertEqual(r["mal_formees"], 0, [x["erreurs"] for x in r["lignes"] if x["erreurs"]])
        rendu = [x for x in r["lignes"] if x["thematique"] == "rendu"]
        self.assertEqual([x["id"] for x in rendu], ["remotion"])
        self.assertFalse(rendu[0]["a_revoir"])
        self.assertIn("3 personnes", rendu[0]["limites"])
        self.assertEqual(outils.verifier(self.d, J)[0], [])

    def test_jamais_releve_est_a_revoir(self):  # plan inconnu = la veille ne l'a pas fait : jamais présenté comme connu
        r = {x["id"]: x for x in outils.registre(self.d, J)["lignes"]}
        self.assertTrue(r["elevenlabs"]["a_revoir"])
        self.assertFalse(r["voix-systeme"]["a_revoir"])

    def test_perime_apres_la_veille(self):
        r = {x["id"]: x for x in outils.registre(self.d, date(2026, 12, 21))["lignes"]}
        self.assertTrue(r["remotion"]["a_revoir"])                       # 31 j > 30 j
        self.assertFalse({x["id"]: x for x in outils.registre(self.d, date(2026, 12, 20))["lignes"]}["remotion"]["a_revoir"])
        self.assertIn("⚠️ à revoir", outils.ecran(outils.registre(self.d, date(2026, 12, 21)), date(2026, 12, 21)))

    def test_noter_remplace_la_graine(self):
        self.assertEqual(outils.noter(self.d, [VOIX], J), ["elevenlabs"])
        r = {x["id"]: x for x in outils.registre(self.d, J)["lignes"]}
        self.assertEqual((r["elevenlabs"]["origine"], r["elevenlabs"]["plan"]), ("fiche", "gratuit"))
        self.assertFalse(r["elevenlabs"]["a_revoir"])
        self.assertEqual(r["elevenlabs"]["statut"], "repere")
        self.assertEqual(outils.verifier(self.d, J)[0], [])                  # ce que noter écrit, done l'accepte
        corps = (self.d / "outils/elevenlabs.md").read_text(encoding="utf-8")
        outils.noter(self.d, [VOIX | {"statut": "a_l_essai"}], J)            # la fiche garde son corps
        self.assertIn(corps.split("---\n", 2)[2], (self.d / "outils/elevenlabs.md").read_text(encoding="utf-8"))

    def test_temoin_sans_date_de_releve_rien_n_est_ecrit(self):
        sans = {k: v for k, v in VOIX.items() if k != "vu_le"}
        with self.assertRaisesRegex(outils.Refus, "vu_le"):
            outils.noter(self.d, [{**VOIX, "id": "autre"}, sans], J)          # tout ou rien
        self.assertEqual(list((self.d / "outils").iterdir()), [])

    def test_temoins_vocabulaire_et_futur(self):
        for faute, motif in (({"acces": "magie"}, "acces"), ({"plan": "offert"}, "plan"),
                             ({"thematique": "cuisine"}, "thematique"), ({"vu_le": "2027-01-01"}, "futur"),
                             ({"id": "Eleven Labs"}, "minuscules"), ({"prix": "0"}, "inconnu")):
            with self.assertRaisesRegex(outils.Refus, motif):
                outils.noter(self.d, [VOIX | faute], J)
        self.assertEqual(list((self.d / "outils").iterdir()), [])

    def test_done_refuse_une_fiche_abimee_a_la_main(self):
        outils.noter(self.d, [VOIX], J)
        p = self.d / "outils/elevenlabs.md"
        p.write_text(p.read_text(encoding="utf-8").replace("plan: gratuit", "plan: offert"), encoding="utf-8")
        blocages, _, _ = outils.verifier(self.d, J)
        self.assertEqual(len(blocages), 1)
        self.assertIn("plan", blocages[0])

    def test_carte_selon_l_intention(self):
        outils.noter(self.d, [VOIX | {"plan": "essai", "statut": "retenu"}], J)
        ids = lambda i: [x["id"] for x in outils.choisir(self.d, "voix", i, J)["outils"]]
        self.assertEqual(ids("initier")[:2], ["enregistrement", "voix-systeme"])   # local et gratuit d'abord
        self.assertEqual(ids("initier")[2], "elevenlabs")
        self.assertEqual(ids("capitaliser")[0], "elevenlabs")                      # ce qui a fait ses preuves
        self.assertEqual(ids("cout")[-1], "elevenlabs")                            # l'essai après le gratuit

    def test_carte_ecarte_et_au_plus_trois(self):
        outils.noter(self.d, [VOIX | {"statut": "ecarte"}], J)
        c = outils.choisir(self.d, "voix", "capitaliser", J)
        self.assertNotIn("elevenlabs", [x["id"] for x in c["outils"]])
        autres = [VOIX | {"id": f"v{i}", "nom": f"V{i}"} for i in range(4)]
        outils.noter(self.d, autres, J)
        self.assertEqual(len(outils.choisir(self.d, "voix", "initier", J)["outils"]), 3)

    def test_temoins_carte(self):
        c = outils.choisir(self.d, "memoire", "initier", J)                        # thématique connue, aucun outil
        self.assertTrue(c["veille_a_faire"])
        self.assertIn("veille à faire", outils.carte(c))
        perime = outils.choisir(self.d, "rendu", "initier", date(2027, 1, 1))
        self.assertTrue(perime["veille_a_faire"])
        self.assertIn("⚠️", outils.carte(perime))
        for faux in (("cuisine", "initier"), ("voix", "luxe")):
            with self.assertRaises(outils.Refus):
                outils.choisir(self.d, *faux, J)

    def test_usages_du_moteur_completes_par_l_instance(self):
        self.assertEqual(outils.usages(self.d, "inconnue"), [])
        loi = self.d / "config/outils.yml"
        loi.write_text(loi.read_text(encoding="utf-8").replace("usages:\n", "usages:\n  essai: [voix, rendu]\n", 1), encoding="utf-8")
        self.assertEqual(outils.usages(self.d, "essai"), ["voix", "rendu"])
        self.assertEqual(outils.main(["liste", "--pour", "essai", "--racine", str(self.d), "--date", "2026-11-20"]), 0)
        self.assertEqual(outils.main(["liste", "--racine", str(self.d)]), 1)       # sans --pour : refus

    def test_veille_rien_en_usage_sans_commande_qui_s_en_sert(self):
        self.assertEqual(outils.veille(self.d, J), [])                           # l'instance de base n'a pas /video
        self.assertEqual(outils.resume_matin(outils.veille(self.d, J)), "")

    def test_veille_d_un_outil_engage(self):
        outils.noter(self.d, [VOIX | {"statut": "a_l_essai"}], J)
        v = {x["thematique"]: x for x in outils.veille(self.d, J)}
        self.assertEqual(list(v), ["voix"])
        self.assertFalse(v["voix"]["due"])                                       # relevé du jour, moteur compris
        plus_tard = date(2026, 12, 25)
        v = outils.veille(self.d, plus_tard)[0]
        self.assertTrue(v["due"])
        self.assertIn("elevenlabs", v["perimes"])
        self.assertIn("elevenlabs à relever", outils.resume_matin([v]))
        with self.assertRaisesRegex(outils.Refus, "relever d'abord"):            # témoin : pas de veille de complaisance
            outils.faite(self.d, "voix", "rien de neuf", plus_tard)
        self.assertFalse((self.d / outils.JOURNAL).exists())
        outils.noter(self.d, [VOIX | {"statut": "a_l_essai", "vu_le": "2026-12-25"}], plus_tard)
        outils.faite(self.d, "voix", "rien de neuf ; aucun équivalent interne au LLM", plus_tard)
        self.assertEqual(outils.passages(self.d), {"voix": "2026-12-25"})
        self.assertFalse(outils.veille(self.d, plus_tard)[0]["due"])

    def test_temoins_faite(self):
        for t, c, motif in (("cuisine", "x", "inconnue"), ("voix", " ", "constat")):
            with self.assertRaisesRegex(outils.Refus, motif):
                outils.faite(self.d, t, c, J)
        self.assertFalse((self.d / outils.JOURNAL).exists())

    def test_mesures_et_agregat(self):
        outils.noter(self.d, [VOIX], J)
        n = outils.mesurer(self.d, [{"outil": "elevenlabs", "commande": "video", "unites": 400, "unite": "caracteres", "note": 4},
                                    {"outil": "elevenlabs", "commande": "video", "unites": 100, "unite": "caracteres", "cout": 0.5, "note": 2},
                                    {"outil": "voix-systeme", "commande": "video", "unites": 15, "unite": "secondes"}], J)
        self.assertEqual(n, 3)
        a = outils.agregat(self.d)["voix"]
        self.assertEqual((a["elevenlabs"]["usages"], a["elevenlabs"]["unites"], a["elevenlabs"]["cout"], a["elevenlabs"]["note"]),
                         (2, {"caracteres": 500}, 0.5, 3.0))
        self.assertIsNone(a["voix-systeme"]["note"])
        self.assertIn("500 caracteres", outils.ecran_mesures(outils.agregat(self.d)))

    def test_capitaliser_suit_la_note_mesuree(self):
        outils.mesurer(self.d, [{"outil": "voix-systeme", "commande": "video", "unites": 1, "note": 5},
                                {"outil": "enregistrement", "commande": "video", "unites": 1, "note": 2}], J)
        self.assertEqual(outils.choisir(self.d, "voix", "capitaliser", J)["outils"][0]["id"], "voix-systeme")

    def test_un_outil_utilise_est_engage(self):
        outils.mesurer(self.d, [{"outil": "remotion", "commande": "video", "unites": 15, "unite": "secondes"}], J)
        r = {x["id"]: x for x in outils.registre(self.d, date(2026, 12, 25))["lignes"]}
        self.assertFalse(r["remotion"]["utilise"])                                # 35 j après : plus « en usage »
        plus_tard = date(2026, 12, 25)
        outils.mesurer(self.d, [{"outil": "remotion", "commande": "video", "unites": 15}], plus_tard)
        with self.assertRaisesRegex(outils.Refus, "remotion"):                    # utilisé et périmé : à relever d'abord
            outils.faite(self.d, "rendu", "rien de neuf", plus_tard)

    def test_l_usage_se_lit_a_la_date_donnee(self):                         # pas à la date du jour réel
        loin = date(2027, 6, 1)
        outils.mesurer(self.d, [{"outil": "remotion", "commande": "video", "unites": 15}], loin)
        self.assertEqual(outils.en_usage(self.d, loin), ["rendu"])
        self.assertEqual(outils.en_usage(self.d, date(2027, 8, 1)), [])           # 61 j après : plus en usage
        self.assertTrue(outils.veille(self.d, loin)[0]["due"])                    # utilisé, relevé du moteur périmé

    def test_temoins_mesure_rien_n_est_ecrit(self):
        for faute, motif in (({"outil": "inconnu"}, "inconnu"), ({"commande": ""}, "commande"), ({"unites": -1}, "positif"),
                             ({"note": 9}, "1 à 5"), ({"detail": "sk_" + "live_abcdefghijklmnop1234"}, "clé")):
            with self.assertRaisesRegex(outils.Refus, motif):
                outils.mesurer(self.d, [{"outil": "remotion", "commande": "video", "unites": 1} | faute], J)
        self.assertFalse((self.d / outils.MESURES).exists())

    def test_cout_unitaire_chiffre(self):
        outils.noter(self.d, [VOIX | {"cout_unitaire": 0.01, "unite_cout": "1000 caracteres"}], J)
        with self.assertRaisesRegex(outils.Refus, "cout_unitaire"):
            outils.noter(self.d, [VOIX | {"cout_unitaire": "pas cher"}], J)

    def test_temoin_cle_dans_une_fiche(self):
        with self.assertRaisesRegex(outils.Refus, "clé d'API"):
            outils.noter(self.d, [VOIX | {"note": "ma clé : sk-abcdefghijklmnopqrstu"}], J)
        outils.noter(self.d, [VOIX | {"source": "https://exemple.org/p/" + "a" * 40}], J)   # une adresse longue passe

    def test_compte_jusqu_au_bouton(self):
        outils.noter(self.d, [VOIX], J)
        gestes = outils.compte(self.d, "ouvrir", "elevenlabs", False, J)
        self.assertTrue(any("🔧 compte" in g for g in gestes) and any("ELEVENLABS_API_KEY" in g for g in gestes))
        self.assertEqual(outils.lire(self.d / "outils/elevenlabs.md")[0]["compte"], "aucun")    # rien n'est écrit
        with self.assertRaisesRegex(outils.Refus, "aucun compte ouvert"):         # témoin : fermer ce qui n'existe pas
            outils.compte(self.d, "fermer", "elevenlabs", True, J)
        outils.compte(self.d, "ouvrir", "elevenlabs", True, J)
        fm = outils.lire(self.d / "outils/elevenlabs.md")[0]
        self.assertEqual((fm["compte"], fm["statut"]), ("ouvert", "a_l_essai"))
        self.assertTrue(any("🔧 suppression" in g for g in outils.compte(self.d, "fermer", "elevenlabs", False, J)))
        outils.compte(self.d, "fermer", "elevenlabs", True, J)
        fm = outils.lire(self.d / "outils/elevenlabs.md")[0]
        self.assertEqual((fm["compte"], fm["statut"]), ("ferme", "ferme"))
        self.assertNotIn("elevenlabs", [x["id"] for x in outils.choisir(self.d, "voix", "initier", J)["outils"]])

    def test_la_cli_des_positionnels(self):                                      # l'ordre action · cible · quoi
        outils.noter(self.d, [VOIX], J)
        r = lambda *a: outils.main([*a, "--racine", str(self.d), "--date", "2026-11-20"])
        self.assertEqual(r("choisir", "voix"), 0)
        self.assertEqual(r("compte", "ouvrir", "elevenlabs"), 0)
        self.assertEqual(r("compte", "ouvrir", "elevenlabs", "--fait"), 0)
        self.assertEqual(outils.lire(self.d / "outils/elevenlabs.md")[0]["compte"], "ouvert")
        self.assertEqual(r("compte", "elevenlabs", "ouvrir"), 1)

    def test_la_cli_tourne_et_dit_une_ligne(self):
        self.assertEqual(outils.main(["--racine", str(self.d), "--date", "2026-11-20", "--resume"]), 0)
        self.assertEqual(outils.main(["noter", "--racine", str(self.d)]), 1)   # sans --file : refus, code 1


if __name__ == "__main__":
    unittest.main()


class Robustesse(Outils):
    """La vague /securiser-epic du 20/11 : une fiche cassée, une clé déguisée, un journal abîmé se disent, sans trace."""

    def test_temoin_fiche_cassee_dite_sans_trace(self):
        import contextlib, io
        (self.d / "outils").mkdir(exist_ok=True)
        (self.d / "outils/casse.md").write_text("---\nid: [pas fermé\n---\n", encoding="utf-8")
        (self.d / "outils/sans-entete.md").write_text("rien\n", encoding="utf-8")
        r = outils.registre(self.d, J)
        mal = {x["id"]: x["erreurs"] for x in r["lignes"] if x["erreurs"]}
        self.assertTrue(all("illisible" in e[0] for e in mal.values()) and set(mal) == {"casse", "sans-entete"})
        for argv in (["--resume"], []):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(outils.main(argv + ["--racine", str(self.d), "--date", "2026-11-20"]), 0)
        self.assertTrue(outils.verifier(self.d, J)[0])                          # done outils : refusé, pas planté

    def test_temoin_cles_deguisees(self):
        for v in ("gh" + "p_" + "a1B2" * 9, {"x": ["sk-" + "a" * 20]}, "https://doc.example/p?api_key=abc123",
                  "https://doc.example/p?token=x", "QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVo0MjQyNDI0Mg+/=="):
            with self.subTest(v=v):
                self.assertTrue(outils.ressemble_cle(v, adresse=isinstance(v, str) and v.startswith("http")))
        for v in ("https://www.remotion.dev/docs/license/faq-and-commercial-use-of-remotion-for-companies",
                  "gratuit jusqu'à 3 personnes, licence d'entreprise au-delà", 0.003):
            with self.subTest(v=v):
                self.assertFalse(outils.ressemble_cle(v, adresse=True))
        with self.assertRaisesRegex(outils.Refus, "clé d'API"):
            outils.faite(self.d, "rendu", "rien de neuf, clé gh" + "p_" + "Z9y8" * 9, J)

    def test_lignes_du_journal_illisibles_comptees(self):
        outils.mesurer(self.d, [{"outil": "remotion", "commande": "video", "unites": 15, "unite": "s"}], J)
        p = self.d / outils.MESURES
        p.write_text(p.read_text(encoding="utf-8") + '{"outil": "remotion", "date": "20/11"}\n{coupé\n', encoding="utf-8")
        outils.ILLISIBLES.clear()
        self.assertEqual(len(outils.mesures(self.d)), 1)
        self.assertEqual(sum(outils.ILLISIBLES.values()), 2)
        self.assertIn("2 ligne(s) du journal illisible(s)", outils.ecran_mesures(outils.agregat(self.d)))

    def test_temoin_date_illisible(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(outils.main(["--racine", str(self.d), "--date", "20/11/2026"]), 1)
        self.assertIn("AAAA-MM-JJ", out.getvalue())
