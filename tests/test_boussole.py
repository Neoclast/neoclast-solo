"""La boussole : la table des familles (moteur) et le format du cap (instance) — socle/boussole.py, 28/11/2026."""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import boussole  # noqa: E402

CAP = {"projets": [{"id": "atelier", "nom": "Mon atelier", "description": "je veux former des équipes", "dit_le": "2026-11-30",
                    "famille": "revenus", "sous": "clients"},
                   {"id": "livre", "nom": "Mon livre", "famille": "connaissances", "sous": "ecrire"},
                   {"id": "oral", "nom": "Mon oral"}],
       "cap": []}
LUNDI, MARDI, MERCREDI_9H, MERCREDI_15H, DIMANCHE, LUNDI_SUIVANT = (
    datetime(2026, 11, 30, 9), datetime(2026, 12, 1, 9), datetime(2026, 12, 2, 9), datetime(2026, 12, 2, 15),
    datetime(2026, 12, 6, 20), datetime(2026, 12, 7, 9))


def ids(cap, quand):
    return [p["id"] for p in boussole.ordre_projets(cap, quand)]


def avec(*passages):
    c = copy.deepcopy(CAP)
    c["cap"] = [dict(p) for p in passages]
    boussole.valider(c)
    return c


class Table(unittest.TestCase):
    def test_la_table_du_moteur_est_coherente(self):
        self.assertEqual(boussole.coherence(boussole.table()), [])

    def test_les_sept_familles_du_document(self):
        t = boussole.table()["boussole"]["familles"]
        self.assertEqual(list(t), ["revenus", "financement", "communiquer", "reseau", "projets", "formation", "connaissances"])

    def test_non_outillee_dite_et_sans_candidate(self):
        sp = boussole.sous_priorites(boussole.table())
        for cle in (("financement", "perso"), ("financement", "amortissement"), ("connaissances", "ecrire")):
            self.assertFalse(boussole.outillee(sp[cle]), cle)
        self.assertTrue(boussole.outillee(sp[("revenus", "clients")]))
        self.assertTrue(boussole.outillee(sp[("formation", "ecole")]))          # lot 2, T5 (28/11) : solo ecole

    def casser(self, chemin, valeur):
        t = copy.deepcopy(boussole.table())
        f, s, *reste = chemin
        d = t["boussole"]["familles"][f]["sous"][s]
        for k in reste[:-1]:
            d = d.setdefault(k, {})
        d[reste[-1]] = valeur
        return boussole.coherence(t)

    def test_temoins_une_table_fausse_est_refusee(self):
        self.assertIn("commande 'nexiste-pas' absent", " ".join(self.casser(("revenus", "clients", "sert", "commandes"), ["nexiste-pas"])))
        self.assertIn("agent 'personne' absent", " ".join(self.casser(("revenus", "clients", "sert", "agents"), ["personne"])))
        self.assertIn("module 'inconnu' inconnu", " ".join(self.casser(("revenus", "clients", "modules"), ["inconnu"])))
        # C-068 A7 (17/12) : « cles » et « publics » retirées de la table — une colonne revenue est refusée
        self.assertEqual(boussole.coherence(boussole.table()), [])
        self.assertIn("colonne 'cles' retirée", " ".join(self.casser(("revenus", "clients", "cles"), ["sortant"])))
        self.assertIn("colonne 'publics' retirée", " ".join(self.casser(("revenus", "clients", "publics"), ["recruteur-rh"])))
        # une commande qui existe mais que les modules demandés n'installent pas : l'utilisateur ne l'aurait pas
        self.assertIn("n'est installé par aucun des modules demandés", " ".join(self.casser(("revenus", "clients", "sert", "commandes"), ["video"])))
        # une sous-priorité sans rien pour la servir ne demande aucun module (le défaut des 4 clés vides, 28/11)
        self.assertIn(boussole.PAS_OUTILLEE, " ".join(self.casser(("financement", "perso", "modules"), ["objectif"])))


class Cap(unittest.TestCase):
    def test_sans_passage_l_ordre_durable(self):
        self.assertEqual(ids(avec(), LUNDI), ["atelier", "livre", "oral"])

    def test_matinee_reservee_un_jour_date(self):
        c = avec({"projet": "livre", "portee": "jour", "date": "2026-12-02", "moment": "matin",
                  "pourquoi": "mercredi matin c'est mon livre", "dit_le": "2026-11-30"})
        self.assertEqual(ids(c, LUNDI), ["atelier", "livre", "oral"])            # dit lundi : rien ne bouge lundi
        self.assertEqual(ids(c, MARDI), ["atelier", "livre", "oral"])            # ni la veille
        self.assertEqual(ids(c, MERCREDI_9H), ["livre", "atelier", "oral"])      # mercredi matin : en tête
        self.assertEqual(ids(c, MERCREDI_15H), ["atelier", "livre", "oral"])     # l'après-midi : l'ordre habituel revient
        tete = boussole.ordre_projets(c, MERCREDI_9H)[0]
        self.assertEqual(boussole.raison_en_mots(tete["raison"]),
                         "matinée réservée (dit le 30/11) : « mercredi matin c'est mon livre »")

    def test_devant_un_autre_jusqu_a_une_date_puis_retour_seul(self):
        c = avec({"projet": "oral", "portee": "jusqu_au", "date": "2026-12-06", "devant": "livre", "pourquoi": "cette semaine"})
        self.assertEqual(ids(c, LUNDI), ["atelier", "oral", "livre"])            # devant le livre, pas devant tout
        self.assertEqual(ids(c, DIMANCHE), ["atelier", "oral", "livre"])         # dernier jour compris
        self.assertEqual(ids(c, LUNDI_SUIVANT), ["atelier", "livre", "oral"])    # périmé seul, sans geste

    def test_le_plus_precis_a_le_dernier_mot(self):
        c = avec({"projet": "oral", "portee": "durable", "pourquoi": "toujours d'abord"},
                 {"projet": "livre", "portee": "jour", "date": "2026-12-02", "pourquoi": "journée livre"})
        self.assertEqual(ids(c, LUNDI), ["oral", "atelier", "livre"])
        self.assertEqual(ids(c, MERCREDI_15H), ["livre", "oral", "atelier"])     # journée entière : l'après-midi aussi

    def refus(self, motif, projets=None, passages=()):
        c = {"projets": projets if projets is not None else copy.deepcopy(CAP["projets"]), "cap": list(passages)}
        with self.assertRaisesRegex(boussole.Refus, motif):
            boussole.valider(c)

    def test_temoins_un_cap_illisible_est_refuse(self):
        self.refus("projet 'roman' inconnu", passages=[{"projet": "roman", "portee": "durable", "pourquoi": "x"}])
        self.refus("portee 'aujourdhui'", passages=[{"projet": "livre", "portee": "aujourdhui", "pourquoi": "x"}])
        self.refus("exige une date", passages=[{"projet": "livre", "portee": "jour", "pourquoi": "x"}])
        self.refus("illisible", passages=[{"projet": "livre", "portee": "jour", "date": "mercredi", "pourquoi": "x"}])
        self.refus("pour une portee « jour » seulement", passages=[{"projet": "livre", "portee": "jusqu_au", "date": "2026-12-06", "moment": "matin", "pourquoi": "x"}])
        self.refus("pourquoi absent", passages=[{"projet": "livre", "portee": "durable"}])
        self.refus("doit nommer un autre projet", passages=[{"projet": "livre", "portee": "durable", "devant": "livre", "pourquoi": "x"}])
        self.refus("en double", projets=[{"id": "a", "nom": "A"}, {"id": "a", "nom": "B"}])
        self.refus("minuscules", projets=[{"id": "Mon Livre", "nom": "A"}])
        self.refus("sous-priorité 'poterie' inconnue", projets=[{"id": "a", "nom": "A", "famille": "revenus", "sous": "poterie"}])


class Commande(unittest.TestCase):
    """T3 : la carte, et la seule écriture — prise par /focus-board et par /weekly-routine, jamais sans « appliquer »."""

    def setUp(self):
        import init
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada",
                                  "raison": "écrire mon livre", "modules": [], "priorites": ["projets"]},
                                 self.d, date(2026, 11, 30)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def boussole(self, *args, quand="2026-11-30T09:00", code=0):
        r = self.jouer("socle/boussole.py", "--quand", quand, *args)
        self.assertEqual(r.returncode, code, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def dire(self, donnees, issue="appliquer", **kw):
        (self.d / "dit.yml").write_text(yaml.safe_dump({**donnees, "issue": issue}, allow_unicode=True), encoding="utf-8")
        return self.boussole("--issues", "dit.yml", **kw)

    def deux_projets(self):
        return self.dire({"projets": [
            {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": "je veux former des équipes"},
            {"id": "livre", "nom": "Mon livre", "contexte": "artistique", "famille": "connaissances", "sous": "ecrire"}]})

    def lignes(self, **kw):
        return [l for l in self.boussole(**kw).splitlines() if re.match(r"\d+\. ", l)]

    def cap(self):
        return (self.d / "00-boussole/cap.md").read_text(encoding="utf-8")

    def test_un_seul_premier_projet_partout(self):
        # C-068 A6 (17/12) : le brief d'accueil lisait les réponses d'installation, la page des canevas la liste brute ;
        # le matin, l'ordre calculé. Un seul calcul désormais : un passage devant en vigueur compte pour les trois.
        import brief_accueil
        import canevas
        self.deux_projets()
        self.dire({"passages": [{"projet": "livre", "portee": "jusqu_au", "date": "2099-06-30",
                                 "pourquoi": "le livre d'abord, longtemps"}]})
        self.assertLess(self.cap().index("id: atelier"), self.cap().index("id: livre"))   # la liste brute n'a pas bougé
        self.assertEqual([p["id"] for p in boussole.premiers(self.d)], ["livre", "atelier"])
        rep = {"cap": {"projets": [{"id": "atelier", "nom": "Mon atelier"}, {"id": "livre", "nom": "Mon livre"}]}}
        self.assertIn("« Mon livre »", brief_accueil.avant_le_matin(self.d, rep))
        self.assertIn("« Mon livre », ta priorité n° 1", brief_accueil.gestes(rep, None, self.d)[0])
        self.assertIn("« Mon atelier »", brief_accueil.gestes(rep, None)[0])          # témoin : sans racine, ses réponses
        for ident, projet in (("a-atelier", "atelier"), ("b-livre", "livre")):
            (self.d / "canevas").mkdir(exist_ok=True)
            (self.d / f"canevas/{ident}.yml").write_text(yaml.safe_dump(
                {"projet": projet, "nom": ident, "cases": {"apporte": ["x"]}}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            self.assertEqual([c["id"] for c in canevas.poses(self.d)], ["b-livre", "a-atelier"])
        self.assertEqual(boussole.premiers(self.d / "nulle-part"), [])
        self.assertIn("🔀 Le rang d'un projet départage seulement", self.boussole())     # A1 : dit au classement
        self.assertNotIn("🔀", boussole.ecran_carte({"quand": "2026-12-17T09:00", "projets": [], "matin": [],
                                                    "complet": {"n": 0, "m": 0}}))   # témoin : sans projet, rien

    def test_l_interview_prepare_la_boussole_ecrit(self):
        # C-068 A5 (17/12) : l'interview remplaçait du texte dans cap.md et priorites.md, sans contrôle ni historique
        self.deux_projets()
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            import interview
        cfg = self.d / interview.CONFIG
        if not cfg.is_file():
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("phase6: []\n", encoding="utf-8")
        q = lambda cible: {"questions": [{"cle": "q1", "question": "Ton ordre ?", "reponse": "le livre d'abord",   # noqa: E731
                                          "propositions": [{"cible": cible, "issue": "appliquer", "apres": "x"}]}]}
        for cible in ("00-boussole/cap.md", "00-boussole/priorites.md"):
            with self.subTest(cible), self.assertRaisesRegex(interview.Refus, "s'écrit par /focus-board"):
                with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
                    interview.preparer(self.d, q(cible), date(2026, 12, 17))
        (self.d / "00-boussole/notes.md").write_text("avant\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            try:
                interview.preparer(self.d, q("00-boussole/notes.md"), date(2026, 12, 17))
            except interview.Refus as e:
                self.assertNotIn("s'écrit par /focus-board", str(e))               # témoin : un autre fichier n'est pas visé

    def test_l_historique_sort_du_cap_ligne_pour_ligne(self):
        # C-066 C (17/12) : l'historique faisait la moitié de cap.md. Un cap d'avant le garde jusqu'à la première
        # écriture, qui le range dans les fichiers de ses mois — rien ne se perd.
        self.deux_projets()
        self.assertFalse((self.d / "00-boussole/cap.md").read_text(encoding="utf-8").count("historique:"))
        p = self.d / "00-boussole/cap.md"
        fm = yaml.safe_load(p.read_text(encoding="utf-8").split("---\n")[1])
        ancien = [{"date": "2026-10-03", "par": "boussole", "quoi": "vieux 1"}, {"date": "2026-11-20", "par": "hebdo", "quoi": "vieux 2"}]
        p.write_text(boussole.rendre_cap({**fm, "historique": ancien}), encoding="utf-8")     # un cap d'avant
        for f in (self.d / "00-boussole/historique").glob("*.yml"):
            f.unlink()
        self.assertEqual(boussole.lire_cap(self.d)["historique"], ancien)
        self.dire({"passages": [{"projet": "livre", "portee": "durable", "pourquoi": "le livre"}]}, quand="2026-12-04T10:00")
        self.assertNotIn("historique", yaml.safe_load(p.read_text(encoding="utf-8").split("---\n")[1]))
        self.assertEqual(sorted(f.name for f in (self.d / "00-boussole/historique").glob("*.yml")),
                         ["2026-10.yml", "2026-11.yml", "2026-12.yml"])
        tout = boussole.hist.lire(self.d)
        self.assertEqual([h["quoi"] for h in tout][:2], ["vieux 1", "vieux 2"])
        self.dire({"passages": [{"projet": "atelier", "portee": "durable", "pourquoi": "l'atelier"}]}, quand="2026-12-05T10:00")
        self.assertEqual(len(boussole.hist.lire(self.d)), len(tout) + 1)                    # rangé une fois, jamais doublé
        # une panne entre les fichiers du mois et le cap : rejouée, l'ancien n'est pas doublé
        p.write_text(boussole.rendre_cap({**boussole.lire_cap(self.d), "historique": ancien}), encoding="utf-8")
        self.dire({"passages": [{"projet": "livre", "portee": "durable", "pourquoi": "encore"}]}, quand="2026-12-06T10:00")
        self.assertEqual([h["quoi"] for h in boussole.hist.lire(self.d)].count("vieux 1"), 1)
        # une instance neuve : son historique d'installation naît dans le fichier du mois, pas dans le cap
        import init
        d = self.d.parent / "neuve"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "x",
                                  "modules": [], "priorites": ["projets"],
                                  "cap": {"projets": [{"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel"}]}},
                                 d, date(2026, 11, 30)), d)
        self.assertNotIn("historique:", (d / "00-boussole/cap.md").read_text(encoding="utf-8"))
        self.assertEqual([h["quoi"] for h in boussole.hist.lire(d)], ["nouveau projet : Mon atelier"])

    def test_clore_un_projet_range_sa_maison(self):
        # v0.1.7 lot 4 (C-050 point 4, C-052 R8) : clore un projet le retire ET range sa maison, d'un geste
        self.deux_projets()
        (self.d / "ateliers/poterie").mkdir(parents=True)
        (self.d / "ateliers/poterie/devis.md").write_text("# devis\n", encoding="utf-8")
        (self.d / "notes.md").write_text("Le devis : ateliers/poterie/devis.md\n", encoding="utf-8")
        (self.d / "famille/maison-x").mkdir(parents=True)
        self.assertIn("dossier introuvable", self.dire({"projets": [{"id": "atelier", "maison": "nulle-part"}]}, code=1))
        self.assertIn("chemin relatif", self.dire({"projets": [{"id": "atelier", "maison": "../ailleurs"}]}, code=1))
        self.assertIn("chemin relatif", self.dire({"projets": [{"id": "atelier", "maison": "suivi"}]}, code=1))
        self.dire({"projets": [{"id": "atelier", "maison": "ateliers/poterie"}, {"id": "livre", "maison": "famille"}]})
        self.assertIn("la zone privée famille/ elle-même", self.dire({"clore_projets": ["livre"]}, code=1))
        apercu = self.dire({"clore_projets": ["atelier"]}, issue="refuser")
        self.assertIn("projet clos : Mon atelier", apercu)
        self.assertIn("sa maison ateliers/poterie/ → ateliers/_archive/poterie-2026-11-30/", apercu)
        self.assertIn("1 fichier(s) citent encore ateliers/poterie/ : notes.md", apercu)
        self.assertTrue((self.d / "ateliers/poterie/devis.md").is_file())                    # l'aperçu ne bouge rien
        self.dire({"clore_projets": ["atelier"]})
        self.assertFalse((self.d / "ateliers/poterie").exists())
        self.assertEqual((self.d / "ateliers/_archive/poterie-2026-11-30/devis.md").read_text(encoding="utf-8"), "# devis\n")
        self.assertNotIn("atelier", [p["id"] for p in boussole.lire_cap(self.d)["projets"]])
        self.assertEqual((self.d / "notes.md").read_text(encoding="utf-8"), "Le devis : ateliers/poterie/devis.md\n")
        # une maison privée plus bas reste dans sa zone ; un projet sans maison se clôt sans rien déplacer
        self.dire({"projets": [{"id": "livre", "maison": "famille/maison-x"}]})
        self.dire({"clore_projets": ["livre"]})
        self.assertTrue((self.d / "famille/_archive/maison-x-2026-11-30").is_dir())

    def test_sans_cap_l_ordre_actuel_inchange(self):
        avant = (self.d / "00-boussole/priorites.md").read_bytes()
        ecran = self.boussole()
        self.assertIn("Aucun projet nommé pour l'instant : dis-moi ce qui compte pour toi", ecran)
        self.assertIn("📐 Ordre du matin (familles) : 1. Avancée des projets", ecran)
        self.assertFalse((self.d / "00-boussole/cap.md").exists())
        self.assertEqual((self.d / "00-boussole/priorites.md").read_bytes(), avant)

    def test_nommer_ses_projets_puis_la_carte(self):
        sortie = self.deux_projets()
        self.assertIn("nouveau projet : Mon atelier", sortie)
        self.assertEqual(self.lignes(), ["1. Mon atelier — son rang habituel", "2. Mon livre — son rang habituel"])
        self.assertIn("➜ prochain geste : à dire — par quoi commencer ?", self.boussole())
        etat = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))
        self.assertEqual([(p["id"], p["context"]) for p in etat["projects"]], [("atelier", "professionnel"), ("livre", "artistique")])
        self.assertIn("je veux former des équipes", self.cap())                 # ses mots, mot pour mot
        detail = self.boussole("--detail")
        self.assertIn("Acquérir, exploiter et créer des connaissances › Écrire mes propres contenus (cours, livre, chapitres) (pas encore outillée)", detail)
        self.assertIn("📊 Renseigné : 3/6", detail)                              # le compte est en détail, pas sur la carte
        self.assertNotIn("Renseigné", self.boussole())
        self.assertIn("✅ boussole fini", self.jouer("scripts/done.py", "boussole", "--date", "2026-11-30").stdout)

    def test_refuser_n_ecrit_rien_appliquer_inverse_jusqu_a_dimanche(self):
        self.deux_projets()
        avant = self.cap()
        passage = {"passages": [{"projet": "livre", "portee": "jusqu_au", "date": "2026-12-06", "devant": "atelier",
                                 "pourquoi": "mon livre passe devant mon atelier cette semaine"}]}
        sortie = self.dire(passage, issue="refuser")
        self.assertIn("AVANT\n  1. Mon atelier", sortie)
        self.assertIn("APRÈS\n  1. Mon livre — devant jusqu'au 06/12 (dit le 30/11) : « mon livre passe devant mon atelier cette semaine »", sortie)
        self.assertIn("rien n'est écrit", sortie)
        self.assertEqual(self.cap(), avant)                                      # témoin : sans « appliquer », octet pour octet
        self.dire(passage)
        self.assertEqual([l[:12] for l in self.lignes()], ["1. Mon livre", "2. Mon ateli"])
        self.assertEqual([l[:12] for l in self.lignes(quand="2026-12-06T20:00")], ["1. Mon livre", "2. Mon ateli"])
        self.assertEqual(self.lignes(quand="2026-12-07T09:00"),                  # lundi suivant : l'ordre d'avant, seul
                         ["1. Mon atelier — son rang habituel", "2. Mon livre — son rang habituel"])

    def test_durable_la_meme_ecriture_depuis_boussole_et_depuis_hebdo(self):
        changement = {"passages": [{"projet": "livre", "portee": "durable", "pourquoi": "désormais, d'abord mon livre"}]}

        def projets_et_historique():
            fm, h = yaml.safe_load(self.cap().split("---\n")[1]), boussole.hist.lire(self.d)   # C-066 C : hors du cap
            self.assertNotIn("historique", fm)
            return [p["id"] for p in fm["projets"]], fm["cap"], h[-1]["quoi"], h[-1]["par"]

        self.deux_projets()
        self.dire(changement)
        par_boussole = projets_et_historique()
        (self.d / "00-boussole/cap.md").unlink()
        etat = self.d / "suivi/etat.json"
        e = json.loads(etat.read_text(encoding="utf-8"))
        e["projects"] = []
        etat.write_text(json.dumps(e), encoding="utf-8")
        self.deux_projets()
        (self.d / "hebdo.yml").write_text(yaml.safe_dump({"ordre": changement, "weekend": "ok", "menage": {"vide": True},
                                                          "issues": []}, allow_unicode=True), encoding="utf-8")
        r = self.jouer("socle/hebdo.py", "--issues", "hebdo.yml", "--date", "2026-11-30", "--sans-agenda")
        self.assertEqual(r.returncode, 0, r.stdout[-900:] + r.stderr[-900:])
        par_hebdo = projets_et_historique()
        self.assertEqual(par_boussole[:3], par_hebdo[:3])                        # même ordre, même ligne d'historique
        self.assertEqual(par_boussole[0], ["livre", "atelier"])
        self.assertEqual((par_boussole[3], par_hebdo[3]), ("boussole", "hebdo"))
        note = next((self.d / "journal/hebdo").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("🧭 Ordre de passage : corrigé — Mon livre — devant, durablement", note)

    def test_hebdo_l_equilibre_par_l_execution_et_le_ressenti_en_une_touche(self):
        """C-083 B (20/12) : « pas par une séance de psychanalyse » ; le ressenti en une touche, la place d'en dire plus."""
        self.deux_projets()
        base = {"ordre": "confirme", "weekend": "ok", "menage": {"vide": True}, "issues": []}

        def jouer(**x):
            (self.d / "hebdo.yml").write_text(yaml.safe_dump({**base, **x}, allow_unicode=True), encoding="utf-8")
            return self.jouer("socle/hebdo.py", "--issues", "hebdo.yml", "--date", "2026-11-30", "--sans-agenda")
        r = jouer(ressenti="bof")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ok · moyen · pas_ok", r.stdout + r.stderr)                     # une touche, pas un essai
        self.assertNotEqual(jouer(ressenti_plus="fatigué").returncode, 0)            # ses mots sans la touche : refusé
        r = jouer()
        self.assertEqual(r.returncode, 0, r.stdout[-600:])
        note = next((self.d / "journal/hebdo").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("⚖️ Équilibre : rien en suspens · ressenti non demandé", note)  # témoin : sans ressenti
        self.assertNotIn("nouvelle organisation", r.stdout)
        r = jouer(ressenti="pas_ok", ressenti_plus="trop de projets ouverts")
        self.assertEqual(r.returncode, 0, r.stdout[-600:])
        note = next((self.d / "journal/hebdo").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("ressenti : pas ok — « trop de projets ouverts »", note)
        self.assertIn("propose une nouvelle organisation", r.stdout)

    def test_hebdo_refuse_un_ordre_que_la_boussole_refuse(self):
        self.deux_projets()
        avant = self.cap()
        (self.d / "hebdo.yml").write_text(yaml.safe_dump({"ordre": {"ordre": ["livre"]}, "weekend": "ok",
                                                          "menage": {"vide": True}, "issues": []}), encoding="utf-8")
        r = self.jouer("socle/hebdo.py", "--issues", "hebdo.yml", "--date", "2026-11-30", "--sans-agenda")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("il se donne complet", r.stdout)
        self.assertEqual(self.cap(), avant)
        self.assertFalse(list((self.d / "journal/hebdo").glob("2026-*.md")) if (self.d / "journal/hebdo").is_dir() else [])

    def test_le_prochain_geste_vient_du_suivi(self):
        self.deux_projets()
        etat = self.d / "suivi/etat.json"
        e = json.loads(etat.read_text(encoding="utf-8"))
        base = {"status": "prete", "owner": "Lou", "source": "dit le 30/11", "project_id": "atelier", "domain": "commercial",
                "execution_policy": e["execution_policy"]}
        e["actions"] = [{**base, "id": "ACT-ATELIER-SITE", "title": "Refaire le site", "next_step": "choisir trois photos",
                         "priority": 50, "review": {"date": "2026-12-10"}},
                        {**base, "id": "ACT-ATELIER-PROPOSITION", "title": "Proposition pour l'école",
                         "next_step": "écrire la proposition pour l'école", "priority": 10, "review": {"date": "2026-12-03"}}]
        etat.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        ecran = self.boussole()
        self.assertIn("1. Mon atelier — son rang habituel\n   ➜ prochain geste : écrire la proposition pour l'école", ecran)
        self.assertIn("2. Mon livre — son rang habituel\n   ➜ prochain geste : à dire — par quoi commencer ?", ecran)
        self.assertNotIn("🧩 Hors du focus", ecran)                              # témoin : tout est classé
        # C-068 A2 (17/12) : des actions ouvertes sous un projet que la boussole ne connaît pas — proposé, jamais refusé
        e["actions"] += [{**base, "id": "ACT-VIEUX-1", "title": "Vieux", "next_step": "x", "priority": 50,
                          "project_id": "ancien-nom"},
                         {**base, "id": "ACT-VIEUX-2", "title": "Fini", "next_step": "x", "priority": 50,
                          "project_id": "ancien-nom", "status": "terminee"}]
        etat.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        self.assertIn("🧩 Hors du focus : ancien-nom (1 action(s) ouverte(s))", self.boussole())
        e["actions"].append({**base, "id": "ACT-SANS", "title": "Sans", "next_step": "x", "priority": 50, "project_id": None})
        etat.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        self.assertIn("ancien-nom (1 action(s) ouverte(s)) · sans projet (1 action(s) ouverte(s))", self.boussole())

    def test_l_ordre_du_matin_se_corrige_par_la_meme_ecriture(self):
        import init
        d = self.d.parent / "bea"
        init.appliquer(init.plan({"assistant": "Bea", "protagoniste": {"prenom": "Lou"}, "cli": "bea", "raison": "des clients",
                                  "modules": ["email", "pipeline"], "comptes": {"pro": "lou@exemple.fr"},
                                  "priorites": ["projets", {"cle": "sortant", "titre": "Mes \"prospects\" du jour"}]},
                                 d, date(2026, 11, 30)), d)
        self.d = d
        p = d / "00-boussole/priorites.md"
        avant = p.read_text(encoding="utf-8")
        self.assertIn("il manque sortant", self.dire({"cles": ["projets"]}, code=1))          # l'ordre se donne complet
        self.assertIn("priorité 'poterie' inconnue", self.dire({"cles": ["projets", "sortant", "poterie"]}, code=1))
        self.assertIn("demande le module ventures, inactif", self.dire({"cles": ["projets", "sortant", "infra"]}, code=1))   # 19/12 : canaux suit pipeline
        self.assertEqual(p.read_text(encoding="utf-8"), avant)
        self.dire({"cles": ["sortant", "cash", "projets"]}, quand="2026-12-04T10:00")
        fm = yaml.safe_load(p.read_text(encoding="utf-8").split("---\n")[1])
        self.assertEqual([(o["rang"], o["cle"]) for o in fm["ordre"]], [(1, "sortant"), (2, "cash"), (3, "projets")])
        self.assertEqual(fm["ordre"][0]["titre"], 'Mes "prospects" du jour')                 # son titre est gardé
        self.assertEqual(fm["ordre"][1]["sources"], ["file_💰"])                             # la clé neuve vient de la table
        self.assertEqual(str(fm["maj"]), "2026-12-04")
        self.assertIn('1. **Mes "prospects" du jour**\n2. **Clients bloqués à l\'activation**\n3. **Avancée des projets**',
                      p.read_text(encoding="utf-8"))
        self.assertIn("Ses mots : *« des clients »*.", p.read_text(encoding="utf-8"))        # le reste du fichier ne bouge pas
        self.assertNotIn("🔢", p.read_text(encoding="utf-8"))                               # la liste se réécrit : rien à dire
        self.assertNotIn("⚠️ Famille", self.boussole("--detail"))                          # témoin : tout est connu et sourcé
        fm_txt = p.read_text(encoding="utf-8")                                              # C-068 A8 : sans source, nom inconnu
        p.write_text(fm_txt.replace("cle: cash, titre: \"Clients bloqués à l'activation\", sources: [file_💰]",
                                    "cle: ma-cash, titre: \"Mes clients\", sources: []"), encoding="utf-8")
        ecran = self.boussole("--detail")
        self.assertIn("⚠️ Famille(s) du matin sans source (elles n'amènent rien au matin, elles se lisent) : Mes clients", ecran)
        self.assertIn("⚠️ Famille(s) au nom inconnu du moteur (ses sources ne s'y ajoutent pas) : Mes clients", ecran)
        self.assertNotIn("⚠️ Famille", self.boussole())                                    # le détail seulement
        p.write_text(fm_txt, encoding="utf-8")
        # C-068 A3 : une liste commentée (« N. **Titre** — détail ») ne se réécrivait pas, en silence ; elle cite la liste
        p.write_text(re.sub(r"(?m)^(\d+\. \*\*.*\*\*)$", r"\1 — mon commentaire", p.read_text(encoding="utf-8")),
                     encoding="utf-8")
        self.dire({"cles": ["projets", "sortant", "cash"]}, quand="2026-12-05T10:00")
        texte = p.read_text(encoding="utf-8")
        self.assertIn("# L'ordre de passage du matin\n\n" + boussole.FAIT_FOI, texte)
        self.assertIn("— mon commentaire", texte)                                            # ses mots ne bougent pas
        self.dire({"cles": ["sortant", "projets", "cash"]}, quand="2026-12-05T11:00")
        self.assertEqual(p.read_text(encoding="utf-8").count("🔢"), 1)                       # dit une fois
        # une liste commentée en partie : rien n'est réécrit (l'ancienne expression remplaçait la première suite)
        t = re.sub(r"(?m)^(\d+\. \*\*.*\*\*) — mon commentaire$", r"\1", p.read_text(encoding="utf-8"), count=1)
        p.write_text(t.replace("\n" + boussole.FAIT_FOI + "\n", ""), encoding="utf-8")
        corps = t.split("---\n", 2)[2].replace("\n" + boussole.FAIT_FOI + "\n", "")
        self.dire({"cles": ["sortant", "cash", "projets"]}, quand="2026-12-05T12:00")   # l'ordre attendu plus bas
        self.assertEqual(p.read_text(encoding="utf-8").split("---\n", 2)[2].replace("\n" + boussole.FAIT_FOI + "\n", ""), corps)
        self.assertIn(boussole.FAIT_FOI, p.read_text(encoding="utf-8"))
        self.assertIn("ordre du matin : sortant › cash › projets", [h["quoi"] for h in boussole.hist.lire(self.d)])   # même historique
        (d / "vide.json").write_text("{}", encoding="utf-8")
        r = self.jouer("socle/brief.py", "--date", "2026-12-04", "--fixtures", "vide.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])                         # /morning-routine relit le fichier réécrit
        self.assertIn("1 · SORTANT", r.stdout)

    def test_temoins_refus_sans_ecriture(self):
        self.deux_projets()
        avant = self.cap()
        for donnees, motif in (({"passages": [{"projet": "livre", "portee": "jour", "date": "2026-11-20", "pourquoi": "x"}]}, "est passée"),
                               ({"projets": [{"id": "oral", "nom": "Mon oral"}]}, "contexte attendu"),
                               ({"ordre": ["livre"]}, "il se donne complet"),
                               ({"retirer": [{"projet": "livre", "portee": "jour", "date": "2026-12-02"}]}, "aucun passage"),
                               ({}, "rien à changer")):
            self.assertIn(motif, self.dire(donnees, code=1))
        self.assertIn("issue attendue", self.dire({"ordre": ["livre", "atelier"]}, issue="peut-etre", code=1))
        self.assertEqual(self.cap(), avant)


if __name__ == "__main__":
    unittest.main()


class Branches(unittest.TestCase):
    """C-049 (15/12/2026) : les branches au-dessus des projets, un parent facultatif, un projet hors boussole, et la
    migration des noms préfixés — proposée, jamais écrite seule. Les outils de `Commande`, sans ses tests."""
    setUp, tearDown, jouer, boussole, dire, lignes, cap = (Commande.setUp, Commande.tearDown, Commande.jouer, Commande.boussole,
                                                           Commande.dire, Commande.lignes, Commande.cap)

    def test_branche_parent_et_projet_qui_ne_prend_pas_de_rang(self):
        self.dire({"projets": [
            {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "branche": "pro"},
            {"id": "stages", "nom": "Mes stages", "contexte": "professionnel", "sous_projet_de": "atelier"},
            {"id": "contenus", "nom": "Contenus — skill mère", "contexte": "professionnel", "branche": "assistant", "boussole": "non"}]})
        cap = boussole.lire_cap(self.d)
        self.assertEqual((boussole.branche_de(cap, "stages"), boussole.branche_de(cap, "contenus")), ("pro", "assistant"))
        self.assertEqual(self.lignes(), ["1. Mon atelier — son rang habituel", "2. Mes stages — son rang habituel"])   # pas de rang
        self.dire({"projets": [{"id": "x", "nom": "X", "contexte": "personnel", "branche": "loisirs"}]}, code=1)       # inconnue
        (self.d / "config/branches.yml").write_text("branches:\n  loisirs: {titre: Loisirs}\n", encoding="utf-8")
        self.assertIn("nouveau projet : X", self.dire({"projets": [{"id": "x", "nom": "X", "contexte": "personnel", "branche": "loisirs"}]}))
        sortie = self.dire({"projets": [{"id": "atelier", "sous_projet_de": "stages"}]}, code=1)                    # témoin : une boucle
        self.assertIn("boucle", sortie)

    def test_les_noms_prefixes_redeviennent_courts_sur_proposition(self):
        self.dire({"projets": [
            {"id": "entreprise", "nom": "3 · Pro › Entrepreneur", "contexte": "professionnel"},
            {"id": "contenus", "nom": "Pro › Entrepreneur › Contenus", "contexte": "professionnel"},
            {"id": "livre", "nom": "Mon livre", "contexte": "artistique"}]})
        avant = self.cap()
        sortie = self.boussole("noms-courts")
        self.assertIn("- Pro › Entrepreneur › Contenus  →  Contenus · branche pro · sous entreprise", sortie)
        self.assertIn("- 3 · Pro › Entrepreneur  →  Entrepreneur · branche pro", sortie)
        self.assertNotIn("Mon livre  →", sortie)
        self.assertEqual(self.cap(), avant)                                       # rien n'est écrit d'ici
        props = yaml.safe_load(sortie.split("`boussole --issues` :\n", 1)[1])
        self.dire(props)
        cap = boussole.lire_cap(self.d)
        self.assertEqual([p["nom"] for p in cap["projets"]], ["Entrepreneur", "Contenus", "Mon livre"])
        self.assertEqual(boussole.branche_de(cap, "contenus"), "pro")
        self.assertIn("aucun nom préfixé", self.boussole("noms-courts"))


class SavoirsEtRetrait(unittest.TestCase):
    """C-057, C-059 (16/12/2026) : un savoir se lit dans les données, l'arbre ne se montre jamais à plat, un projet se
    retire par la CLI avec ce qui en dépend montré avant, `contrats` et `publics` sont des listes ordonnées."""
    setUp, tearDown, jouer, boussole, dire, lignes, cap = (Commande.setUp, Commande.tearDown, Commande.jouer, Commande.boussole,
                                                           Commande.dire, Commande.lignes, Commande.cap)

    def arbre_de_test(self):
        self.dire({"projets": [
            {"id": "metier", "nom": "Métier", "contexte": "professionnel", "branche": "pro", "boussole": "non",
             "contrats": ["freelance", "cdd", "cdi"]},
            {"id": "formateur", "nom": "Formateur", "contexte": "professionnel", "sous_projet_de": "metier", "publics": ["recruteur-rh"]},
            {"id": "ancien", "nom": "Ancien projet", "contexte": "personnel", "branche": "perso"}]})

    def test_le_savoir_et_l_arbre(self):
        self.arbre_de_test()
        cap = boussole.lire_cap(self.d)
        self.assertEqual([p["id"] for p in boussole.arbre.savoirs(cap)], ["metier"])
        self.assertEqual(cap["projets"][0]["contrats"], ["freelance", "cdd", "cdi"])
        ecran = self.boussole("arbre")
        self.assertIn("Pro\n  ├─ Métier · savoir · contrats : freelance › cdd › cdi\n    ├─ Formateur\nPerso\n  ├─ Ancien projet\nFamille — rien encore", ecran)
        sortie = self.dire({"projets": [{"id": "metier", "contrats": ["cdi", "cdi"]}]}, code=1)              # témoin
        self.assertIn("deux fois", sortie)

    def test_retirer_un_projet_montre_ce_qui_en_depend(self):
        self.arbre_de_test()
        self.dire({"passages": [{"projet": "ancien", "portee": "jusqu_au", "date": "2026-12-20", "pourquoi": "cette semaine"}]})
        self.assertIn("sous-projets (Formateur)", self.dire({"retirer_projets": ["metier"]}, code=1))   # témoin : un parent
        avant = self.cap()
        sortie = self.dire({"retirer_projets": ["ancien"]}, issue="refuser")
        self.assertIn("projet retiré du focus : Ancien projet", sortie)
        self.assertIn("ses passages retirés avec lui : 1", sortie)
        self.assertEqual(self.cap(), avant)                                        # refuser : rien n'est écrit
        self.dire({"retirer_projets": ["ancien"]})
        self.assertEqual([p["id"] for p in boussole.lire_cap(self.d)["projets"]], ["metier", "formateur"])
        self.assertIn("n'est pas un projet", self.dire({"retirer_projets": ["ancien"]}, code=1))
