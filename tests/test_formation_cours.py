"""/formation, le cours avant les questions (FS-4, 21/11/2026). Paroles de l’utilisateur : « ces question doivent etre la
continuité de quelque théorie mise en exemple avec uniquement des exemples qui touchent à des choses reeles dans mes
projet […] ou qui pourraint etre mise en place dans mes projet ou dans ma vie ». Ce qui est tenu par le code : chaque
notion a son cours dès qu'il est écrit, chaque exemple porte son ancrage (fichier réel ou idée à mettre en place), la
séance rend une notion d'un seul tenant, la page reçoit le cours sans aucune réponse."""
import os
import subprocess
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
import formation_page  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402
from test_formation_banque import QUESTIONS, poser  # noqa: E402

J = date(2026, 11, 20)

COURS = [
    {"notion": "listes", "definition": "Une liste, c'est une rangée de choses gardées dans l'ordre, comme une file d'attente.",
     "analogie": "Une file d'attente numérotée.",
     "exemples": [{"id": "e1", "projet": "atelier", "cas": "existe",
                   "texte": "Ton script de tri garde les fichiers dans une liste avant de les classer.",
                   "fichier": "scripts/tri.py"},
                  {"projet": "ta vie", "cas": "pourrait",
                   "texte": "Tu pourrais lister tes rendez-vous de la semaine pour les trier par heure."}],
     "glossaire": {"rendez-vous": "un moment prévu avec quelqu'un, à une heure donnée"},
     "autrement": {"definition": "Une liste, c'est des cases numérotées où l'on range des choses."},
     "exemples_en_plus": [{"projet": "atelier", "cas": "pourrait", "texte": "Ta liste de courses de la semaine."}],
     "mecanisme": "On retrouve une valeur par son rang, à partir de zéro.",
     "nuance": "Le premier élément est au rang 0."},
    {"notion": "fichiers", "definition": "Un fichier, c'est une boîte où l'ordinateur range un texte pour le retrouver plus tard.",
     "exemples": [{"projet": "atelier", "cas": "existe", "texte": "Ton import lit le tableau des ventes ligne par ligne.",
                   "fichier": "scripts/import.py"}]},
]


def ecrire_cours(d: Path, entrees) -> None:
    (d / "cours.yml").write_text(yaml.safe_dump({"cours": entrees}, allow_unicode=True), encoding="utf-8")


class Cours(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts", J, objectif_type="maitrise",
                                    format_="mixte")
        poser(self.f, [q | {"exemple": "e1"} if q["id"] == "q1" else q for q in QUESTIONS])

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_le_gabarit_vide_vaut_pas_encore_de_cours(self):
        self.assertTrue((self.f / "cours.yml").is_file())                      # écrit par `nouvelle`
        self.assertIsNone(banque.cours(self.f, banque.banque(self.f)))
        self.assertIsNone(formation_page.donnees_seance(self.d, "python", banque.ouvrir(self.d, "python", J, n=2))["cours"])

    def test_un_cours_valide_par_notion(self):
        ecrire_cours(self.f, COURS)
        c = banque.cours(self.f, banque.banque(self.f))
        self.assertEqual(set(c), {"listes", "fichiers"})
        self.assertEqual((c["listes"]["exemples"][0]["projet"], c["listes"]["exemples"][0]["cas"]), ("atelier", "existe"))

    def test_temoin_un_exemple_sans_projet_ou_sans_cas_est_refuse(self):
        """Le témoin négatif : le même cours, un exemple privé de son projet → refusé ; un `cas` inconnu → refusé ;
        une définition absente ou en paragraphe → refusée."""
        e = COURS[0]["exemples"][1]
        for mauvais, motif in ((dict(e, projet=""), "projet. manquant"), (dict(e, cas="peut-etre"), "cas. attend")):
            ecrire_cours(self.f, [dict(COURS[0], exemples=[COURS[0]["exemples"][0], mauvais]), COURS[1]])
            with self.assertRaisesRegex(formation.Refus, motif):
                banque.cours(self.f, banque.banque(self.f))
        for definition, motif in (("", "definition. manquante"), ("x" * (banque.DEFINITION_MAX + 1), "trop longue")):
            ecrire_cours(self.f, [dict(COURS[0], definition=definition), COURS[1]])
            with self.assertRaisesRegex(formation.Refus, motif):
                banque.cours(self.f, banque.banque(self.f))

    def test_une_notion_sans_cours_ou_un_rappel_inconnu_est_refuse(self):
        ecrire_cours(self.f, COURS[:1])
        with self.assertRaisesRegex(formation.Refus, "« fichiers » .* n'a pas de cours"):
            banque.cours(self.f, banque.banque(self.f))
        ecrire_cours(self.f, [dict(COURS[0], exemples=[COURS[0]["exemples"][1]]), COURS[1]])   # plus d'exemple e1
        with self.assertRaisesRegex(formation.Refus, "exemple: e1"):
            banque.cours(self.f, banque.banque(self.f))
        ecrire_cours(self.f, [{k: v for k, v in COURS[0].items() if k != "mecanisme"}, COURS[1]])   # facultatif
        self.assertIn("listes", banque.cours(self.f, banque.banque(self.f)))

    def test_la_seance_rend_une_notion_d_un_seul_tenant(self):
        qs = banque.tirage(self.f, banque.loi(self.d), J, n=4, mode="mixte", graine=2)
        notions = [q["notion"] for q in qs]
        self.assertEqual(len(qs), 4)
        changements = sum(a != b for a, b in zip(notions, notions[1:]))
        self.assertEqual(changements, len(set(notions)) - 1, notions)           # aucune notion coupée en deux

    def test_la_page_recoit_le_cours_sans_aucune_reponse(self):
        ecrire_cours(self.f, COURS)
        o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        D = formation_page.donnees_seance(self.d, "python", o)
        self.assertEqual(set(D["cours"]), {q["notion"] for q in D["questions"]})
        self.assertEqual(D["travaillees"], [])
        self.assertIn("e1", [q.get("exemple") for q in D["questions"]])
        html = formation_page.page(self.d, "python", o)
        for q in QUESTIONS:                                                      # ni explication ni point attendu
            for secret in [q.get("explication")] + list(q.get("attendu") or []):
                if secret:
                    self.assertNotIn(secret, html)
        self.assertIn("Ton script de tri", html)

    def test_une_notion_deja_travaillee_a_son_cours_replie(self):
        ecrire_cours(self.f, COURS)
        o = banque.ouvrir(self.d, "python", J, n=2, mode="qcm", graine=1)
        banque.repondre(self.d, "python", o["seance"], o["questions"][0], 1, J)
        o2 = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)
        D = formation_page.donnees_seance(self.d, "python", o2)
        self.assertEqual(D["travaillees"], [banque.banque(self.f)[[q["id"] for q in QUESTIONS].index(o["questions"][0])]["notion"]])

    def test_la_cli_dit_le_cours_et_le_joue_en_conversation(self):
        ecrire_cours(self.f, COURS)
        cli = [sys.executable, str(ROOT / "socle/formation.py"), "--racine", str(self.d), "--date", "2026-11-20"]
        r = subprocess.run(cli + ["questions", "python"], capture_output=True, text=True)
        self.assertIn("cours valide : 2 notions, 3 exemples (2 qui existent déjà, les autres qui pourraient servir) · projets : atelier · ta vie", r.stdout)
        r = subprocess.run(cli + ["jouer", "python", "--terminal", "--n", "2", "--mode", "qcm", "--graine", "1"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        premier_cours, premiere_question = r.stdout.find("📖 cours"), r.stdout.find("\n1. [")
        self.assertTrue(0 < premier_cours < premiere_question, r.stdout)
        bloc = r.stdout[premier_cours:premiere_question]
        self.assertLess(bloc.find("c'est"), bloc.find("Dans "))                  # la définition, puis les exemples
        self.assertNotIn("r comme read", r.stdout)                                # aucune explication


class Comprehension(unittest.TestCase):
    """FS-5 : le ressenti encadré par encadré, personnel, relu par l'assistant seul."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts", J)
        poser(self.f)
        ecrire_cours(self.f, COURS)
        self.o = banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_glossaire_et_autrement_valides_par_le_code(self):
        self.assertEqual(banque.blocs(COURS[0]), ["definition", "exemple-1", "exemple-2", "analogie", "mecanisme", "nuance"])
        for mauvais, motif in (({"glossaire": {"embeddings": "des nombres"}}, "n'apparaît nulle part"),
                               ({"glossaire": {"rendez-vous": "x" * (banque.GLOSSE_MAX + 1)}}, "trop longue"),
                               ({"autrement": {"exemple-9": "x"}}, "pas un encadré"),
                               ({"exemples_en_plus": [{"texte": "sans projet", "cas": "existe"}]}, "projet. manquant")):
            ecrire_cours(self.f, [COURS[0] | mauvais, COURS[1]])
            with self.assertRaisesRegex(formation.Refus, motif):
                banque.cours(self.f, banque.banque(self.f))

    def test_le_dernier_clic_compte_et_fait_le_ressenti(self):
        sid = self.o["seance"]
        banque.comprendre(self.d, "python", sid, "listes", "definition", "pas_compris", J)
        banque.comprendre(self.d, "python", sid, "listes", "definition", "compris", J)
        banque.comprendre(self.d, "python", sid, "listes", "exemple-1", "compris", J)
        self.assertEqual(banque.comprehension(self.f)["listes"], {"definition": "compris", "exemple-1": "compris"})
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual((m["listes"]["ressenti"], m["fichiers"]["ressenti"]), ("presque", None))  # Q6 : 2 jugés sur 6
        banque.comprendre(self.d, "python", sid, "listes", "exemple-2", "compris", J)
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual(m["listes"]["ressenti"], "a_l_aise")                                     # 3 sur 6 : la moitié
        banque.comprendre(self.d, "python", sid, "listes", "analogie", "pas_sur", J)
        self.assertEqual(banque.ressenti(banque.comprehension(self.f)["listes"]), "presque")
        banque.comprendre(self.d, "python", sid, "listes", "nuance", "pas_compris", J)
        self.assertEqual(banque.ressenti(banque.comprehension(self.f)["listes"]), "pas_encore")

    def test_temoins_encadre_niveau_ou_seance_inconnus_refuses(self):
        sid = self.o["seance"]
        for args in (("listes", "exemple-9", "compris"), ("listes", "definition", "bof"), ("inconnue", "definition", "compris")):
            with self.assertRaises(formation.Refus):
                banque.comprendre(self.d, "python", sid, *args, J)
        with self.assertRaises(formation.Refus):
            banque.comprendre(self.d, "python", "s-29990101-01", "listes", "definition", "compris", J)
        self.assertEqual(banque.comprehension(self.f), {})                      # rien n'est écrit

    def test_ce_que_l_assistant_reprend(self):
        sid = self.o["seance"]
        banque.comprendre(self.d, "python", sid, "listes", "definition", "compris", J)
        banque.comprendre(self.d, "python", sid, "listes", "exemple-2", "pas_compris", J)
        banque.demander(self.d, "python", sid, "listes", "definition", "autrement", True, J)     # servie : rien à faire
        banque.demander(self.d, "python", sid, "fichiers", "exemples", "exemple", False, J)
        with self.assertRaises(formation.Refus):
            banque.demander(self.d, "python", sid, "listes", "nimporte", "autrement", False, J)
        x = banque.a_reecrire(self.f)
        self.assertEqual([(e["notion"], e["bloc"], e["pourquoi"]) for e in x],
                         [("listes", "exemple-2", "pas_compris"), ("fichiers", "exemples", "demande : exemple")])

    def test_oublier_le_ressenti_garde_les_reponses(self):
        sid = self.o["seance"]
        banque.repondre(self.d, "python", sid, self.o["questions"][0], 1, J)
        banque.comprendre(self.d, "python", sid, "listes", "definition", "pas_sur", J)
        self.assertEqual(banque.oublier_comprehension(self.d, "python")["efface"], False)        # aperçu
        self.assertTrue(banque.comprehension(self.f))
        self.assertTrue(banque.oublier_comprehension(self.d, "python", True)["efface"])
        self.assertEqual((banque.comprehension(self.f), len(banque.reponses(self.f))), ({}, 1))

    def test_le_serveur_range_le_ressenti_et_la_page_le_retrouve(self):
        import threading
        from test_formation_page import appel
        s, url = formation_page.serveur(self.d, "python", self.o, J)
        threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        try:
            self.assertEqual(appel(url + "comprendre", {"notion": "listes", "bloc": "definition", "niveau": "pas_sur"})[0], 200)
            code, corps = appel(url + "comprendre", {"notion": "listes", "bloc": "definition", "niveau": "<b>"})
            self.assertEqual(code, 400)
            self.assertEqual(appel(url + "demande", {"notion": "listes", "bloc": "exemples", "quoi": "exemple"})[0], 200)
            self.assertEqual(appel(url.replace(url.split("/")[3], "faux") + "comprendre",
                                   {"notion": "listes", "bloc": "definition", "niveau": "compris"})[0], 404)
        finally:
            s.shutdown()
            s.server_close()
        D = formation_page.donnees_seance(self.d, "python", self.o)
        self.assertEqual(D["comprehension"], [{"notion": "listes", "bloc": "definition", "niveau": "pas_sur"}])
        self.assertEqual(banque.journal(self.f)[-1]["servie"], False)

    def test_oublier_le_ressenti_regenere_le_tableau(self):
        """Lex : l'effacement ne laisse pas l'ancien ressenti dans `_vues/formations.html` ; l'instance l'exclut de git."""
        banque.comprendre(self.d, "python", self.o["seance"], "listes", "definition", "pas_compris", J)
        formation_page.tableau(self.d, J)
        vue = self.d / formation_page.VUE
        self.assertIn('"ressenti": "pas_encore"', vue.read_text(encoding="utf-8"))
        cli = [sys.executable, str(ROOT / "socle/formation.py"), "--racine", str(self.d), "--date", "2026-11-20"]
        r = subprocess.run(cli + ["oublier", "python", "--comprehension", "--oui"], capture_output=True, text=True)
        self.assertIn("tableau de bord régénéré", r.stdout)
        self.assertNotIn('"ressenti": "pas_encore"', vue.read_text(encoding="utf-8"))
        ignore = (self.d / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("formations/*/reponses.jsonl", ignore)
        self.assertIn("_vues/formations.html", ignore)

    def test_la_cli_dit_ce_qui_a_resiste(self):
        banque.comprendre(self.d, "python", self.o["seance"], "listes", "exemple-1", "pas_compris", J)
        cli = [sys.executable, str(ROOT / "socle/formation.py"), "--racine", str(self.d), "--date", "2026-11-20"]
        r = subprocess.run(cli + ["comprehension", "python"], capture_output=True, text=True)
        self.assertIn("listes — exemple 1 : pas compris", r.stdout)
        r = subprocess.run(cli + ["maitrise", "python"], capture_output=True, text=True)
        self.assertIn("✗ pas encore", r.stdout)



def _ecrire(d, k, n, sid):
    """Un processus qui clique `n` fois (banc de concurrence multi-process)."""
    import formation_banque as b
    for i in range(n):
        b.comprendre(d, "python", sid, "listes", "definition", ("compris", "pas_sur")[(k + i) % 2], J)


class Securisation2(unittest.TestCase):
    """Vague de sécurisation du 21/11 sur FS-4 + FS-5 : chaque garde a son témoin, qui rougit si on la retire."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts", J)
        poser(self.f)
        ecrire_cours(self.f, COURS)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def _refuse(self, entrees, motif):
        ecrire_cours(self.f, entrees)
        with self.assertRaisesRegex(formation.Refus, motif):
            banque.cours(self.f, banque.banque(self.f))

    def test_v2_un_champ_mal_type_est_refuse_jamais_converti(self):
        e = COURS[0]["exemples"][0]
        for mauvais, motif in ((dict(e, projet=42), "projet. manquant"), (dict(e, texte=["a"]), "texte. manquant"),
                               (dict(e, fichier=date(2026, 11, 21)), "fichier. attend"), (dict(e, id={"x": 1}), "id. attend")):
            self._refuse([COURS[0] | {"exemples": [mauvais]}, COURS[1]], motif)
        self._refuse([COURS[0] | {"notion": 2026}, COURS[1]], "notion. manquante")
        self._refuse([COURS[0] | {"exemples_en_plus": [{"projet": "atelier", "cas": "existe", "texte": {"a": 1}}]},
                      COURS[1]], "texte. manquant")
        self._refuse([COURS[0] | {"glossaire": {3: "trois"}}, COURS[1]], "attend du texte")
        ecrire_cours(self.f, COURS)                                               # témoin : le cours sain passe
        self.assertEqual(set(banque.cours(self.f, banque.banque(self.f))), {"listes", "fichiers"})

    def test_z1_une_racine_qui_n_est_pas_un_dictionnaire_est_refusee(self):
        for racine in ("[1, 2]", "juste du texte"):
            (self.f / "cours.yml").write_text(racine, encoding="utf-8")
            with self.assertRaisesRegex(formation.Refus, "refusé"):
                banque.cours(self.f, banque.banque(self.f))
        (self.f / "cours.yml").write_text("cours: []\n", encoding="utf-8")       # témoin : vide = pas encore de cours
        self.assertIsNone(banque.cours(self.f, banque.banque(self.f)))

    def test_z18_le_glossaire_lit_aussi_les_variantes(self):
        en_plus = [{"projet": "atelier", "cas": "pourrait", "texte": "Un index de recherche par embeddings."}]
        ecrire_cours(self.f, [COURS[0] | {"exemples_en_plus": en_plus, "glossaire": {"embeddings": "des nombres"}}, COURS[1]])
        self.assertIn("embeddings", banque.cours(self.f, banque.banque(self.f))["listes"]["glossaire"])

    def test_v1_un_cours_refuse_n_ouvre_aucune_seance(self):
        self._refuse([COURS[0] | {"exemples": [dict(COURS[0]["exemples"][0], projet=42)]}, COURS[1]], "projet")
        for _ in range(2):
            with self.assertRaises(formation.Refus):
                banque.ouvrir(self.d, "python", J, n=2)
        self.assertEqual(banque.journal(self.f), [])                              # rien n'est écrit
        cli = [sys.executable, str(ROOT / "socle/formation.py"), "--racine", str(self.d), "--date", "2026-11-20"]
        r = subprocess.run(cli + ["jouer", "python", "--terminal"], capture_output=True, text=True)
        self.assertIn("⛔ rien n'est écrit", r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(banque.journal(self.f), [])
        ecrire_cours(self.f, COURS)                                               # témoin : cours sain → séance ouverte
        banque.ouvrir(self.d, "python", J, n=2)
        self.assertEqual([x["k"] for x in banque.journal(self.f)], ["ouverture"])

    def _seance(self):
        return banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1)

    def test_v7_seance_close_et_notion_hors_seance_refusees(self):
        o = banque.ouvrir(self.d, "python", J, n=1, mode="qcm", graine=1)
        tiree = banque.banque(self.f)
        notion = next(q["notion"] for q in tiree if q["id"] == o["questions"][0])
        autre = next(n for n in ("listes", "fichiers") if n != notion)            # dans la banque et le cours, pas tirée
        with self.assertRaisesRegex(formation.Refus, "pas de cours dans cette séance"):
            banque.comprendre(self.d, "python", o["seance"], autre, "definition", "compris", J)
        banque.comprendre(self.d, "python", o["seance"], notion, "definition", "compris", J)   # témoin
        banque._ajouter(self.d, self.f, [{"k": "cloture", "seance": o["seance"], "date": J.isoformat(), "score": 0}])
        for f in (lambda: banque.comprendre(self.d, "python", o["seance"], notion, "definition", "compris", J),
                  lambda: banque.demander(self.d, "python", o["seance"], notion, "definition", "autrement", False, J)):
            with self.assertRaisesRegex(formation.Refus, "déjà close"):
                f()

    def test_v7_demande_quoi_et_encadre_controles(self):
        sid = self._seance()["seance"]
        n = len(banque.journal(self.f))
        for args in (("listes", "definition", "rm"), ("listes", "definition", "exemple"), ("listes", "exemples", "autrement")):
            with self.assertRaises(formation.Refus):
                banque.demander(self.d, "python", sid, *args, False, J)
        self.assertEqual(len(banque.journal(self.f)), n)                          # rien n'est écrit
        banque.demander(self.d, "python", sid, "listes", "exemples", "exemple", False, J)   # témoin
        self.assertEqual(len(banque.journal(self.f)), n + 1)

    def test_v7_une_ligne_de_journal_hors_liste_est_refusee_a_la_lecture(self):
        sid = self._seance()["seance"]
        for ligne in ({"k": "comprehension", "seance": sid, "date": "2026-11-20", "notion": "listes", "bloc": "definition",
                       "niveau": "bof"},
                      {"k": "demande", "seance": sid, "date": "2026-11-20", "notion": "listes", "bloc": "definition",
                       "quoi": "rm", "servie": False},
                      {"k": "demande", "seance": sid, "date": "2026-11-20", "notion": "listes", "bloc": "definition",
                       "quoi": "autrement", "servie": "false"}):
            with self.assertRaises(formation.Refus):
                banque._forme(ligne, 1)

    def test_z3_la_page_ne_peut_pas_taire_une_demande(self):
        sid = self._seance()["seance"]
        banque.demander(self.d, "python", sid, "fichiers", "definition", "autrement", True, J)   # aucune variante prête
        banque.demander(self.d, "python", sid, "listes", "definition", "autrement", True, J)    # témoin : variante prête
        self.assertEqual([x["servie"] for x in banque.journal(self.f)[-2:]], [False, True])
        self.assertIn(("fichiers", "definition"), {(e["notion"], e["bloc"]) for e in banque.a_reecrire(self.f)})

    def test_z2_z6_le_ressenti_suit_la_notion_renommee_et_oublie_l_encadre_retire(self):
        o = self._seance()
        sid = o["seance"]
        q = next(q for q in banque.banque(self.f) if q["notion"] == "listes" and q["id"] in o["questions"])
        banque.repondre(self.d, "python", sid, q["id"], 1, J)
        banque.comprendre(self.d, "python", sid, "listes", "nuance", "pas_compris", J)
        poser(self.f, [dict(x, notion="tableaux") if x["notion"] == "listes" else x for x in QUESTIONS])
        ecrire_cours(self.f, [COURS[0] | {"notion": "tableaux"}, COURS[1]])
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertEqual(m["tableaux"]["ressenti"], "pas_encore")                 # Z2 : le clic a suivi le renommage
        ecrire_cours(self.f, [{k: v for k, v in COURS[0].items() if k != "nuance"} | {"notion": "tableaux"}, COURS[1]])
        m = {x["notion"]: x for x in banque.maitrise(self.f, banque.loi(self.d), J)}
        self.assertIsNone(m["tableaux"]["ressenti"])                              # Z6 : l'encadré retiré ne compte plus
        self.assertEqual(banque.a_reecrire(self.f), [])

    def test_z4_z5_cli_oublier_et_comprehension_disent_vrai(self):
        cli = [sys.executable, str(ROOT / "socle/formation.py"), "--racine", str(self.d), "--date", "2026-11-20"]
        sid = self._seance()["seance"]
        r = subprocess.run(cli + ["comprehension", "python"], capture_output=True, text=True)
        self.assertIn("aucun ressenti encore", r.stdout)
        banque.comprendre(self.d, "python", sid, "listes", "definition", "compris", J)
        r = subprocess.run(cli + ["comprehension", "python"], capture_output=True, text=True)
        self.assertIn("tout ce que tu as jugé est compris", r.stdout)
        r = subprocess.run(cli + ["oublier", "python", "--comprehension", "--reponse", f"{sid}-01", "--oui"],
                           capture_output=True, text=True)
        self.assertIn("ne se combine pas", r.stdout)
        self.assertTrue(banque.comprehension(self.f))                             # rien n'est effacé

    def test_q5_une_instance_d_avant_fs5_recoit_ses_lignes_hors_git(self):
        g = self.d / ".gitignore"
        g.write_text(".DS_Store\n__pycache__/", encoding="utf-8")                # sans fin de ligne, comme à la main
        self._seance()
        t = g.read_text(encoding="utf-8")
        self.assertIn("__pycache__/\n", t)
        self.assertIn("formations/*/reponses.jsonl\n", t)
        self.assertIn("_vues/formations.html\n", t)
        # une 2ᵉ séance n'ajoute rien
        banque._ajouter(self.d, self.f, [{"k": "cloture", "seance": banque.journal(self.f)[-1]["seance"],
                                          "date": J.isoformat(), "score": 0}])
        self._seance()
        self.assertEqual(g.read_text(encoding="utf-8"), t)

    def test_v7_concurrence_multi_process_aucun_clic_perdu(self):
        import multiprocessing as mp
        o = self._seance()
        ctx = mp.get_context("spawn")
        ps = [ctx.Process(target=_ecrire, args=(self.d, k, 15, o["seance"])) for k in range(3)]
        for p in ps:
            p.start()
        for p in ps:
            p.join(60)
        self.assertEqual(sum(x["k"] == "comprehension" for x in banque.journal(self.f)), 45)

if __name__ == "__main__":
    unittest.main()
