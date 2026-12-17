"""/objectif (21/11/2026) : un objectif vérifiable, des jalons à id stable, une validation reprenable, des preuves
contrôlées contre le critère, des détours et des trajectoires qui ne suspendent que ce qui en dépend, des notes
réutilisées, des prolongements proposés un à un. Fixtures fictives."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import objectif as o  # noqa: E402
import test_init  # noqa: E402
from objectif_plan import Refus  # noqa: E402

J = date(2026, 11, 21)
PLUS_TARD = date(2026, 12, 20)                                   # le jour où la preuve finale est posée
TERRAIN = {"forme": "terrain", "qui": "un entraîneur", "fait_quoi": "retrouve l'exercice dans la bibliothèque et l'ajoute à sa séance",
           "seul": True, "ou_on_observe": "sur l'environnement de test"}
CHIFFRE = {"forme": "chiffre", "mesure": "rendez-vous découverte", "valeur": 10, "echeance": "2026-12-15",
           "source": "agenda", "depart": 0}


def jalon(jid, titre, qui="assistant", deps=(), final=False):
    return {"id": jid, "titre": titre, "qui": qui, "preuve_attendue": f"constat : {titre}", "depend_de": list(deps),
            "final": final}


def plan(jalons=None, critere=None, slug="bibli"):
    return {"slug": slug, "projet": "atelier", "objectif": "Une bibliothèque d'exercices utilisable par un entraîneur",
            "critere": critere or TERRAIN,
            "jalons": jalons or [jalon("J-copie", "Copie datée du catalogue"),
                                 jalon("J-bilan", "Bilan des enseignements", deps=["J-copie"]),
                                 jalon("J-referentiel", "Référentiel complet", deps=["J-copie"]),
                                 jalon("J-parcours", "Parcours rejoués", "utilisateur", ["J-referentiel"]),
                                 jalon("J-final", "Un entraîneur s'en sert seul", "utilisateur", ["J-parcours"], True)]}


class Objectif(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        o._ecrire(self.d, J, lambda e: e["projects"].append({"id": "atelier", "name": "Atelier", "context": "professionnel"}))

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    # outils
    def ecrire(self, p, slug="bibli"):
        f = self.d / "objectifs" / slug / "objectif.yml"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(yaml.safe_dump(p, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def actions(self, slug="bibli"):
        return {a["id"].removeprefix(f"OBJ-{slug}-"): a for a in o._etat(self.d)["actions"]
                if a["id"].startswith(f"OBJ-{slug}-")}

    def statuts(self, slug="bibli"):
        return {k: a["status"] for k, a in self.actions(slug).items()}

    def valide(self, p=None):
        self.ecrire(p or plan())
        o.valider(self.d, "bibli", J)

    def prouve(self, jid, **kw):
        return o.prouver(self.d, "bibli", jid, J, **({"observation": f"{jid} constaté"} | kw))

    # ── forme du plan
    def test_module_pour_tous(self):
        self.assertTrue((self.d / ".claude/commands/objectif.md").exists())
        self.assertTrue((self.d / "objectifs").is_dir())

    def test_nouveau_depuis_le_gabarit_puis_controle(self):
        p = o.nouveau(self.d, "lancer", "atelier", "Ouvrir un compte et publier chaque jour")
        self.assertIn("Ouvrir un compte", p.read_text(encoding="utf-8"))
        o.brouillon(self.d, "lancer", o._etat(self.d))            # le gabarit est conforme tel quel
        with self.assertRaises(Refus):
            o.nouveau(self.d, "lancer", "atelier", "encore")
        with self.assertRaisesRegex(Refus, "pas un projet"):
            o.nouveau(self.d, "autre", "inconnu", "x")

    def test_critere_chiffre_ou_terrain_acceptes(self):
        for c in (TERRAIN, CHIFFRE):
            self.ecrire(plan(critere=c))
            self.assertEqual(o.brouillon(self.d, "bibli", o._etat(self.d))["critere"]["forme"], c["forme"])

    def test_formes_refusees(self):
        cas = {
            "preuve_attendue": plan(jalons=[{**jalon("J-final", "fin", final=True), "preuve_attendue": ""}]),
            "jamais sa place": plan(jalons=[jalon("J-3", "x"), jalon("J-final", "fin", deps=["J-3"], final=True)]),
            "cycle": plan(jalons=[jalon("J-a", "a", deps=["J-b"]), jalon("J-b", "b", deps=["J-a"]),
                                  jalon("J-final", "fin", deps=["J-b"], final=True)]),
            "jalon inconnu": plan(jalons=[jalon("J-final", "fin", deps=["J-x"], final=True)]),
            "en dernier": plan(jalons=[jalon("J-final", "fin", final=True), jalon("J-a", "a")]),
            "critere.forme": plan(critere={"forme": "intuition"}),
            "critere.valeur": plan(critere={**CHIFFRE, "valeur": "10"}),
            "critere.seul": plan(critere={**TERRAIN, "seul": "peut-être"}),
            "champ inconnu": plan(jalons=[{**jalon("J-final", "fin", final=True), "poids": 3}]),
            "assistant, utilisateur": plan(jalons=[jalon("J-final", "fin", qui="quelqu'un", final=True)]),
        }
        for attendu, p in cas.items():
            with self.subTest(attendu):
                self.ecrire(p)
                with self.assertRaisesRegex(Refus, attendu):
                    o.brouillon(self.d, "bibli", o._etat(self.d))
        self.ecrire({**plan(), "projet": "inconnu"})
        with self.assertRaisesRegex(Refus, "pas un projet du suivi"):
            o.brouillon(self.d, "bibli", o._etat(self.d))

    # ── validation
    def test_valider_inscrit_les_jalons_sans_doublon(self):
        self.valide()
        self.assertEqual(self.statuts(), {"J-copie": "prete", "J-bilan": "bloquee", "J-referentiel": "bloquee",
                                          "J-parcours": "bloquee", "J-final": "bloquee"})
        with self.assertRaisesRegex(Refus, "trajectoire"):
            o.valider(self.d, "bibli", J)
        self.assertEqual(len(self.actions()), 5)
        self.assertEqual(o.point(self.d, "bibli")["version"], 1)

    def test_validation_interrompue_avant_le_suivi_puis_reprise(self):
        self.ecrire(plan())
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.valider(self.d, "bibli", J)
        self.assertEqual(self.actions(), {})
        p = o.point(self.d, "bibli")
        self.assertIsNone(p["version"])
        self.assertEqual(p["validation_a_terminer"]["version"], 1)
        self.assertIn("--reprendre", o.resume(p))
        r = o.valider(self.d, "bibli", J)
        self.assertTrue(r["reprise"])
        self.assertEqual(len(self.actions()), 5)
        with self.assertRaises(Refus):
            o.valider(self.d, "bibli", J)
        self.assertEqual(len(self.actions()), 5)

    def test_validation_interrompue_apres_le_suivi_puis_reprise(self):
        self.ecrire(plan())
        vrai = o._journaliser

        def panne(d, entree, j):
            if any(x["quoi"] == "validation_terminee" for x in (entree if isinstance(entree, list) else [entree])):
                raise OSError("panne")
            vrai(d, entree, j)
        with mock.patch.object(o, "_journaliser", panne):
            with self.assertRaises(OSError):
                o.valider(self.d, "bibli", J)
        self.assertEqual(len(self.actions()), 5)
        self.assertIsNone(o.point(self.d, "bibli")["version"])          # rien de validé ne fait encore foi
        o.valider(self.d, "bibli", J)
        self.assertEqual(len(self.actions()), 5)
        self.assertEqual(o.point(self.d, "bibli")["version"], 1)

    def test_validation_interrompue_brouillon_change_refuse_sauf_reprendre(self):
        self.ecrire(plan())
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.valider(self.d, "bibli", J)
        p = plan()
        p["objectif"] = "autre chose"
        self.ecrire(p)
        with self.assertRaisesRegex(Refus, "--reprendre"):
            o.valider(self.d, "bibli", J)
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(o.point(self.d, "bibli")["objectif"], plan()["objectif"])

    def test_nouvelle_version_interrompue_la_precedente_fait_foi(self):
        self.valide()
        p = plan()
        p["jalons"][1]["titre"] = "Bilan écrit"
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le bilan devient écrit")
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "accepter")
        pt = o.point(self.d, "bibli")
        self.assertEqual(pt["version"], 1)
        self.assertEqual(pt["validation_a_terminer"]["version"], 2)
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)
        self.assertEqual(self.actions()["J-bilan"]["title"], "Bilan écrit")
        self.assertEqual(len(self.actions()), 5)

    def panne_journal(self, quoi):
        vrai = o._journaliser

        def panne(d, entree, j):
            if any(x["quoi"] == quoi for x in (entree if isinstance(entree, list) else [entree])):
                raise OSError("panne")
            vrai(d, entree, j)
        return mock.patch.object(o, "_journaliser", panne)

    def test_decision_interrompue_avant_le_journal_la_trajectoire_reste_a_trancher(self):
        self.valide()
        self.prouve("J-copie")
        self.trajectoire_parcours_plus_tot()
        with self.panne_journal("validation_commencee"):                   # entre la décision et la validation
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "accepter")
        pt = o.point(self.d, "bibli")
        self.assertEqual((pt["version"], pt["trajectoire"]["version"]), (1, 2))   # rien de perdu, rien d'à moitié
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)

    def test_decision_interrompue_avant_le_suivi_rend_les_statuts_d_avant(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-referentiel", etape=True)
        p = plan()
        p["jalons"][2]["preuve_attendue"] = "référentiel relu par un pair"  # touche le référentiel en cours
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le référentiel est relu")
        self.assertEqual(self.statuts()["J-referentiel"], "en_attente")
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "accepter")
        pt = o.point(self.d, "bibli")
        self.assertEqual((pt["version"], pt["trajectoire"], pt["validation_a_terminer"]["version"]), (1, None, 2))
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)
        self.assertEqual(self.statuts()["J-referentiel"], "en_cours")       # son statut d'avant, pas « prete »

    def test_reprise_n_ecrase_pas_un_jalon_prouve_entre_temps(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-referentiel", etape=True)
        p = plan()
        p["jalons"][2]["preuve_attendue"] = "référentiel relu par un pair"
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le référentiel est relu")
        with self.panne_journal("validation_terminee"):                    # le suivi est écrit, pas la fin
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "accepter")
        self.prouve("J-referentiel")                                       # le travail continue entre-temps
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(self.statuts()["J-referentiel"], "terminee")

    def test_refus_interrompu_se_rejoue(self):
        self.valide()
        self.prouve("J-copie")
        self.trajectoire_parcours_plus_tot()
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "refuser")
        self.assertIsNotNone(o.point(self.d, "bibli")["trajectoire"])
        o.trancher(self.d, "bibli", J, "refuser")
        self.assertIsNone(o.point(self.d, "bibli")["trajectoire"])
        self.assertEqual(self.statuts()["J-parcours"], "bloquee")

    def test_un_fichier_de_preuve_ne_s_ecrase_jamais(self):
        self.valide()
        reste = self.d / "objectifs/bibli/preuves/J-copie-1.md"           # laissé par un geste interrompu
        reste.parent.mkdir(parents=True, exist_ok=True)
        reste.write_text("preuve déjà citée ailleurs\n", encoding="utf-8")
        r = self.prouve("J-copie")
        self.assertEqual(r["reference"], "objectifs/bibli/preuves/J-copie-2.md")
        self.assertEqual(reste.read_text(encoding="utf-8"), "preuve déjà citée ailleurs\n")

    # ── preuves
    def test_preuves_et_dependances(self):
        self.valide()
        with self.assertRaisesRegex(Refus, "attend"):
            self.prouve("J-referentiel")
        with self.assertRaisesRegex(Refus, "--observation"):
            o.prouver(self.d, "bibli", "J-copie", J)
        vide = self.d / "objectifs/bibli/vide.md"
        vide.write_text("  \n", encoding="utf-8")
        with self.assertRaisesRegex(Refus, "vide"):
            o.prouver(self.d, "bibli", "J-copie", J, reference_="objectifs/bibli/vide.md")
        self.prouve("J-copie", etape=True)
        self.assertEqual(self.statuts()["J-copie"], "en_cours")
        self.prouve("J-copie")
        s = self.statuts()
        self.assertEqual((s["J-copie"], s["J-referentiel"], s["J-bilan"]), ("terminee", "prete", "prete"))
        with self.assertRaisesRegex(Refus, "déjà vérifié"):
            self.prouve("J-copie", etape=True)
        self.assertEqual(len(self.actions()["J-copie"]["evidence"]), 2)

    def tout_jusqu_au_final(self):
        for k in ("J-copie", "J-referentiel", "J-parcours"):
            self.prouve(k)

    def test_critere_terrain_observation_datee_et_qui(self):
        self.valide()
        self.tout_jusqu_au_final()
        for kw, attendu in (({"observation": "fait", "le": "2026-11-27"}, "--par"),
                            ({"observation": "", "le": "2026-11-27", "par": "un entraîneur du club A"}, "--observation"),
                            ({"observation": "fait", "le": "proposée", "par": "x"}, "--le")):
            with self.subTest(attendu):
                with self.assertRaisesRegex(Refus, attendu):
                    o.prouver(self.d, "bibli", "J-final", PLUS_TARD, **kw)
        r = o.prouver(self.d, "bibli", "J-final", PLUS_TARD, observation="cherche « main faible », ajoute la fiche à sa séance sans aide",
                      le="2026-11-27", par="un entraîneur du club A")
        self.assertTrue(r["final"])
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        b, _, c = o.verifier(self.d, J)
        self.assertEqual((b, c["atteints"]), ([], 1))
        self.assertIn("un entraîneur du club A", (self.d / r["reference"]).read_text(encoding="utf-8"))

    def test_critere_chiffre_valeur_contre_la_cible(self):
        self.valide(plan(critere=CHIFFRE))
        self.tout_jusqu_au_final()
        with self.assertRaisesRegex(Refus, "ne satisfait pas"):
            o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=7, source="agenda", le="2026-12-10")
        o.mesure(self.d, "bibli", PLUS_TARD, 7, "agenda", "2026-12-10")
        self.assertIn("observé 7", o.ecran(o.point(self.d, "bibli")))
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=11, source="agenda", le="2026-12-14")
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        self.assertIsNone(o.point(self.d, "bibli")["reserve"])

    # ── lot 1 de la sécurisation (21/11) : versions et preuves
    def test_valeur_infinie_ou_non_nombre_refusee(self):
        self.valide(plan(critere=CHIFFRE))
        self.tout_jusqu_au_final()
        for v in (float("inf"), float("nan"), 1e999):
            with self.subTest(v):
                with self.assertRaisesRegex(Refus, "fini"):
                    o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=v, source="agenda", le="2026-12-14")
                with self.assertRaisesRegex(Refus, "fini"):
                    o.mesure(self.d, "bibli", PLUS_TARD, v, "agenda", "2026-12-14")
        with self.assertRaisesRegex(Refus, "date"):
            o.mesure(self.d, "bibli", PLUS_TARD, 3, "agenda", "pas-une-date")
        self.assertFalse(o.point(self.d, "bibli")["atteint"])

    def test_date_de_preuve_ni_future_ni_avant_l_objectif(self):
        self.valide()
        self.tout_jusqu_au_final()
        for le, attendu in (("2099-12-31", "pas encore arrivé"), ("2026-12-21", "pas encore arrivé"),
                            ("1900-01-01", "précède")):
            with self.subTest(le):
                with self.assertRaisesRegex(Refus, attendu):
                    o.prouver(self.d, "bibli", "J-final", PLUS_TARD, observation="a retrouvé l'exercice seul", le=le, par="un entraîneur")
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, observation="a retrouvé l'exercice seul", le="2026-12-20", par="un entraîneur")

    def test_preuve_chiffree_apres_l_echeance_acceptee_avec_reserve(self):
        self.valide(plan(critere=CHIFFRE))                         # Q2 = B (21/11)
        self.tout_jusqu_au_final()
        o.prouver(self.d, "bibli", "J-final", date(2027, 1, 10), valeur=12, source="agenda", le="2027-01-05")
        p = o.point(self.d, "bibli")
        self.assertTrue(p["atteint"])
        self.assertIn("après l'échéance", p["reserve"])
        self.assertIn("après l'échéance", o.ecran(p))
        b, r, c = o.verifier(self.d, J)
        self.assertEqual((b, c["atteints"]), ([], 1))
        self.assertTrue(any("après l'échéance" in x for x in r), r)

    def test_point_n_annonce_pas_atteint_sans_preuve_du_critere(self):
        self.valide()
        self.tout_jusqu_au_final()

        def forcer(e):                                             # clos à la main, preuve d'une autre nature
            a = next(x for x in e["actions"] if x["id"] == "OBJ-bibli-J-final")
            a["status"] = "terminee"
            a["evidence"] = [{"kind": "observation", "reference": "objectifs/bibli/objectif.yml",
                              "verified_at": "2026-11-21T10:00:00", "verified_by": "assistant"}]
        o._ecrire(self.d, J, forcer)
        p = o.point(self.d, "bibli")
        self.assertFalse(p["atteint"])
        self.assertNotIn("objectif atteint", o.ecran(p))

    def test_trajectoire_reproposee_apres_un_refus_prend_un_nouveau_numero(self):
        self.valide()
        self.prouve("J-copie")
        self.trajectoire_parcours_plus_tot()
        o.trancher(self.d, "bibli", J, "refuser", "on garde l'ordre")
        r = self.trajectoire_parcours_plus_tot()
        self.assertEqual(r["version"], 3)
        self.assertEqual(o.point(self.d, "bibli")["trajectoire"]["version"], 3)
        self.assertEqual(self.statuts()["J-parcours"], "en_attente")
        o.trancher(self.d, "bibli", J, "accepter")
        p = o.point(self.d, "bibli")
        self.assertEqual(p["version"], 3)
        self.assertEqual([(v["version"], v["decision"]) for v in p["versions"]],
                         [(1, "validée"), (2, "refusée"), (3, "acceptée")])
        self.assertEqual(self.statuts()["J-parcours"], "prete")

    def test_critere_change_rouvre_la_preuve_finale(self):
        self.valide(plan(critere=CHIFFRE))
        self.tout_jusqu_au_final()
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=12, source="agenda", le="2026-12-14")
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        self.ecrire(plan(critere={**CHIFFRE, "valeur": 20}))
        o.trajectoire(self.d, "bibli", PLUS_TARD, "on vise 20 rendez-vous")
        self.assertTrue(o.point(self.d, "bibli")["atteint"])       # en attente de décision, la v1 fait foi
        o.trancher(self.d, "bibli", PLUS_TARD, "accepter")
        p = o.point(self.d, "bibli")
        self.assertEqual(p["version"], 2)
        self.assertFalse(p["atteint"])
        self.assertEqual(self.statuts()["J-final"], "prete")
        self.assertTrue(self.actions()["J-final"]["evidence"])     # la preuve d'avant reste, jugée contre l'ancien
        b, _, c = o.verifier(self.d, PLUS_TARD)
        self.assertEqual((b, c["atteints"]), ([], 0))
        with self.assertRaisesRegex(Refus, "ne satisfait pas"):
            o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=12, source="agenda", le="2026-12-14")
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=21, source="agenda", le="2026-12-19")
        self.assertTrue(o.point(self.d, "bibli")["atteint"])

    def test_critere_en_jeu_suspend_le_final_pendant_la_decision(self):
        self.valide(plan(critere=CHIFFRE))
        self.tout_jusqu_au_final()
        self.ecrire(plan(critere={**CHIFFRE, "valeur": 20}))
        r = o.trajectoire(self.d, "bibli", PLUS_TARD, "on vise 20 rendez-vous")
        self.assertIn("J-final", r["suspendus"])
        with self.assertRaisesRegex(Refus, "suspendu"):
            o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=25, source="agenda", le="2026-12-14")

    def test_done_refuse_une_preuve_jugee_contre_un_ancien_critere(self):
        self.valide(plan(critere=CHIFFRE))
        self.tout_jusqu_au_final()
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, valeur=12, source="agenda", le="2026-12-14")
        js = o.journal(self.d / "objectifs" / "bibli")             # contournement : le libellé jugé ne colle plus
        for x in js:
            if x["quoi"] == "preuve" and x["kind"] == "critere":
                x["critere"] = "rendez-vous découverte au_moins 5"
        (self.d / "objectifs/bibli/journal.jsonl").write_text(
            "".join(__import__("json").dumps(x, ensure_ascii=False) + "\n" for x in js), encoding="utf-8")
        b, _, _ = o.verifier(self.d, PLUS_TARD)
        self.assertTrue(any("critère qui fait foi" in x for x in b), b)
        self.assertFalse(o.point(self.d, "bibli")["atteint"])

    def test_mesure_refusee_sur_un_critere_de_terrain(self):
        self.valide()
        with self.assertRaisesRegex(Refus, "chiffré"):
            o.mesure(self.d, "bibli", J, 3, "agenda", None)

    def test_done_refuse_un_objectif_clos_sans_preuve_du_critere(self):
        self.valide()
        self.tout_jusqu_au_final()

        def forcer(e):
            a = next(x for x in e["actions"] if x["id"] == "OBJ-bibli-J-final")
            a["status"] = "terminee"
            a["evidence"] = [{"kind": "observation", "reference": "objectifs/bibli/objectif.yml",
                              "verified_at": "2026-11-21T10:00:00", "verified_by": "assistant"}]
        o._ecrire(self.d, J, forcer)                               # contournement du moteur, à la main
        b, _, _ = o.verifier(self.d, J)
        self.assertTrue(any("sans preuve du critère" in x for x in b), b)

    # ── détours et trajectoires
    def test_detour_note_et_relu(self):
        self.valide()
        with self.assertRaisesRegex(Refus, "appris"):
            o.detour(self.d, "bibli", J, "un terme régional", "", "on reprend la famille", False)
        o.detour(self.d, "bibli", J, "un terme régional", "même fiche que l'autre nom", "on reprend la famille", False)
        self.assertIn("même fiche", o.ecran(o.point(self.d, "bibli")))

    def trajectoire_parcours_plus_tot(self):
        p = plan()
        p["jalons"][3]["depend_de"] = ["J-copie"]                  # les parcours se vérifient au fil des lots
        self.ecrire(p)
        return o.trajectoire(self.d, "bibli", J, "les parcours se vérifient dès qu'un lot est utilisable")

    def test_suspension_selective_puis_refus(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-referentiel", etape=True)
        r = self.trajectoire_parcours_plus_tot()
        self.assertEqual(r["suspendus"], ["J-final", "J-parcours"])
        s = self.statuts()
        self.assertEqual((s["J-parcours"], s["J-final"], s["J-referentiel"], s["J-bilan"]),
                         ("en_attente", "en_attente", "en_cours", "prete"))
        with self.assertRaisesRegex(Refus, "suspendu"):
            self.prouve("J-parcours")
        self.prouve("J-bilan")                                     # indépendant : il avance
        s = self.statuts()                                         # D14 : prouver un autre jalon ne dégèle rien
        self.assertEqual((s["J-parcours"], s["J-final"]), ("en_attente", "en_attente"))
        with self.assertRaisesRegex(Refus, "trancher"):
            o.valider(self.d, "bibli", J)
        o.trancher(self.d, "bibli", J, "refuser", "on garde l'ordre")
        s = self.statuts()
        self.assertEqual((s["J-parcours"], s["J-referentiel"], s["J-bilan"]), ("bloquee", "en_cours", "terminee"))
        self.assertEqual(o.point(self.d, "bibli")["version"], 1)

    def test_trajectoire_acceptee(self):
        self.valide()
        self.prouve("J-copie")
        self.trajectoire_parcours_plus_tot()
        self.assertIn("⚖️", o.resume(o.point(self.d, "bibli")))
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)
        self.assertEqual(self.statuts()["J-parcours"], "prete")

    def test_jalon_verifie_deplace_plus_tot_garde_id_preuves_et_sources(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-referentiel")
        o.source(self.d, "bibli", "J-referentiel", J, "manuel fédéral", "p. 42, fig. 3", "fiche du geste")
        p = plan()
        p["jalons"][1], p["jalons"][2] = p["jalons"][2], p["jalons"][1]        # référentiel : 3ᵉ → 2ᵉ place
        self.ecrire(p)
        r = o.trajectoire(self.d, "bibli", J, "le référentiel passe avant le bilan")
        self.assertEqual((r["suspendus"], r["ecart"]["deplaces"]), ([], ["J-referentiel"]))   # D9 : un seul a bougé
        o.trancher(self.d, "bibli", J, "accepter")
        pt = o.point(self.d, "bibli")
        ref = next(j for j in pt["verifies"] if j["id"] == "J-referentiel")
        self.assertEqual(len(ref["preuves"]), 1)
        self.assertEqual(ref["sources"][0]["passage"], "p. 42, fig. 3")
        self.assertEqual(self.statuts()["J-referentiel"], "terminee")

    def test_jalon_verifie_deplace_derriere_un_travail_ouvert_est_rouvert(self):
        self.valide()
        self.prouve("J-copie")
        p = plan()
        p["jalons"] = [jalon("J-bilan", "Bilan des enseignements"),
                       jalon("J-copie", "Copie datée du catalogue", deps=["J-bilan"]),
                       *p["jalons"][2:]]
        self.ecrire(p)
        r = o.trajectoire(self.d, "bibli", J, "le bilan d'abord")
        self.assertEqual(r["ecart"]["rouverts"], ["J-copie"])
        self.assertIn("rouverts", o.ecran(o.point(self.d, "bibli")))
        o.trancher(self.d, "bibli", J, "accepter")
        a = self.actions()["J-copie"]
        self.assertEqual((a["status"], len(a["evidence"])), ("bloquee", 1))      # rouvert, sa preuve reste
        self.prouve("J-bilan")
        self.prouve("J-copie")
        self.assertEqual(len(self.actions()["J-copie"]["evidence"]), 2)

    def archiver_v1(self, jid, slug="bibli"):
        """Un jalon prouvé rangé aux archives au schéma 1, comme chez une instance d'avant la clôture du mois."""
        import hashlib
        import tracking
        e = o._etat(self.d)
        a = next(x for x in e["actions"] if x["id"] == f"OBJ-{slug}-{jid}")
        e["actions"].remove(a)
        texte = tracking.json_text(a)
        f = self.d / f"suivi/archives/{a['id']}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")
        e["archives"].append({"id": a["id"], "kind": "action", "status": a["status"], "project_id": a["project_id"],
                              "path": f"suivi/archives/{a['id']}.json", "sha256": hashlib.sha256(texte.encode()).hexdigest(),
                              "evidence": a.get("evidence", []), "dependencies": a.get("dependencies", [])})
        tracking.save(self.d, e, J)

    def test_un_jalon_archive_reste_archive_a_travers_une_trajectoire(self):
        # Retour d'une instance (C-070 A, 17/12) : la v2 recréait le jalon archivé, « Identifiant dupliqué », et la
        # validation restait interrompue. Un jalon prouvé et archivé reste aux archives ; ceux qui en dépendent le voient.
        self.valide()
        self.prouve("J-copie")
        self.archiver_v1("J-copie")
        self.ecrire(plan(critere={**TERRAIN, "ou_on_observe": "chez un club partenaire"}))
        o.trajectoire(self.d, "bibli", J, "l'endroit de l'observation seulement")
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)
        self.assertNotIn("J-copie", self.actions())                              # pas recréé
        self.assertIn("OBJ-bibli-J-copie", {r["id"] for r in o._etat(self.d)["archives"]})
        self.assertEqual(self.statuts()["J-bilan"], "prete")                    # sa dépendance archivée compte

    def test_la_validation_interrompue_par_ce_defaut_se_reprend(self):
        # L'état de l'instance en attendant le correctif : v2 acceptée au journal, suivi resté en v1.
        from unittest import mock
        import tracking
        self.valide()
        self.prouve("J-copie")
        self.archiver_v1("J-copie")
        self.ecrire(plan(critere={**TERRAIN, "ou_on_observe": "chez un club partenaire"}))
        o.trajectoire(self.d, "bibli", J, "l'endroit de l'observation seulement")
        vrai = o._appliquer

        def ancien(etat, *a, **k):                                              # le moteur d'avant : archives ignorées
            with mock.patch.object(tracking, "archive_index", return_value={}):
                return vrai(etat, *a, **k)
        with mock.patch.object(o, "_appliquer", ancien), self.assertRaisesRegex(tracking.Invalid, "dupliqué"):
            o.trancher(self.d, "bibli", J, "accepter")
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(o.point(self.d, "bibli")["version"], 2)
        self.assertNotIn("J-copie", self.actions())

    def test_trajectoire_qui_retire_un_jalon(self):
        self.valide()
        p = plan()
        del p["jalons"][1]                                        # plus de bilan
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le bilan sort de l'objectif")
        o.trancher(self.d, "bibli", J, "accepter")
        a = self.actions()["J-bilan"]
        self.assertEqual((a["status"], a["evidence"][0]["kind"]), ("abandonnee", "decision"))

    def test_le_point_raconte_les_versions(self):
        self.valide()
        self.prouve("J-copie")
        self.trajectoire_parcours_plus_tot()
        o.trancher(self.d, "bibli", J, "accepter")
        p = plan()
        p["jalons"][1]["titre"] = "Bilan écrit"
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le bilan devient écrit")
        o.trancher(self.d, "bibli", J, "refuser")
        v = o.point(self.d, "bibli")["versions"]
        self.assertEqual([(x["version"], x["decision"]) for x in v], [(1, "validée"), (2, "acceptée"), (3, "refusée")])
        self.assertIn("🗂 v2 (acceptée) : les parcours se vérifient", o.ecran(o.point(self.d, "bibli")))

    def test_un_objectif_dont_le_slug_prolonge_un_autre_garde_ses_jalons(self):   # C-051 : appartenance exacte
        self.valide()
        p2 = plan(slug="bibli-ados")
        self.ecrire(p2, "bibli-ados")
        o.valider(self.d, "bibli-ados", J)
        p = plan()
        del p["jalons"][1]
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le bilan sort de l'objectif")
        o.trancher(self.d, "bibli", J, "accepter")
        autres = {a["id"]: a["status"] for a in o._etat(self.d)["actions"] if a["id"].startswith("OBJ-bibli-ados-")}
        self.assertEqual(len(autres), 5)
        self.assertNotIn("abandonnee", autres.values())
        self.assertEqual(self.statuts()["J-bilan"], "abandonnee")          # témoin : le sien est bien abandonné

    def test_nouveau_refuse_un_slug_qui_en_prolonge_un_autre(self):          # C-051 : la garde en amont
        o.nouveau(self.d, "bibli", "atelier", "Une bibliothèque")
        o.nouveau(self.d, "club-ados", "atelier", "Un club")
        for s, voisin in (("bibli-ados", "bibli"), ("club", "club-ados")):    # il prolonge, ou il est prolongé
            with self.assertRaises(Refus) as e:
                o.nouveau(self.d, s, "atelier", "Une autre")
            self.assertIn(f"« {voisin} »", str(e.exception))
        o.nouveau(self.d, "biblio", "atelier", "Un voisin sans tiret")           # témoin : pas un prolongement
        o.nouveau(self.d, "bib", "atelier", "Un préfixe sans tiret")

    def test_trajectoire_identique_refusee(self):
        self.valide()
        with self.assertRaisesRegex(Refus, "identique"):
            o.trajectoire(self.d, "bibli", J, "rien")

    # ── notes, sources, prolongements
    def projet(self, pid):
        o._ecrire(self.d, J, lambda e: e["projects"].append({"id": pid, "name": pid, "context": "professionnel"}))

    def test_note_reutilisee_tant_que_ses_jalons_ne_changent_pas(self):
        self.valide()
        self.projet("projet-produit")
        n = lambda dep=None: o.note(self.d, "bibli", J, "projet-produit", ["J-parcours"], dep)  # noqa: E731
        self.assertEqual(n()["verdict"], "a_deposer")
        n("../produit/_INBOX/20261121-parcours.md")
        self.assertEqual(n()["verdict"], "reutilisee")
        with self.assertRaisesRegex(Refus, "déjà déposée"):
            n("../produit/_INBOX/20261122-parcours.md")
        p = plan()
        p["jalons"][1]["titre"] = "Bilan écrit"                    # ne touche pas la note
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "bilan écrit")
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(n()["verdict"], "reutilisee")
        self.trajectoire_parcours_plus_tot()                      # touche le jalon couvert
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(n()["verdict"], "a_deposer")

    def test_source_sur_un_jalon_inconnu_refusee(self):
        self.valide()
        with self.assertRaisesRegex(Refus, "pas un jalon"):
            o.source(self.d, "bibli", "J-inconnu", J, "s", "p", "o")

    def test_prolongements_un_a_la_fois_et_refus_definitif(self):
        self.valide()
        o.prolonger(self.d, "bibli", J, "proposer", "Ligne éditoriale")
        with self.assertRaisesRegex(Refus, "un seul à la fois"):
            o.prolonger(self.d, "bibli", J, "proposer", "Réponse aux commentaires")
        o.prolonger(self.d, "bibli", J, "refuser", "Ligne éditoriale", "le compte suffit")
        with self.assertRaisesRegex(Refus, "ne se repropose pas"):
            o.prolonger(self.d, "bibli", J, "proposer", "ligne EDITORIALE")
        o.prolonger(self.d, "bibli", J, "proposer", "Réponse aux commentaires")
        self.assertEqual(o.point(self.d, "bibli")["prolongement_en_attente"], "Réponse aux commentaires")
        o.prolonger(self.d, "bibli", J, "accepter", "Réponse aux commentaires")
        with self.assertRaisesRegex(Refus, "pas une proposition"):
            o.prolonger(self.d, "bibli", J, "accepter", "Réponse aux commentaires")

    # ── lot 2 de la sécurisation (21/11) : journal sain, un geste = un verrou, rien lu hors du verrou
    def entrees(self, quoi=None):
        js = o.journal(self.d / "objectifs/bibli")
        return [x for x in js if quoi is None or x["quoi"] == quoi]

    def ajouter_au_journal(self, entree):
        with (self.d / "objectifs/bibli/journal.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(entree, ensure_ascii=False) + "\n")

    def test_journal_de_forme_inattendue_refuse_sans_traceback(self):
        cas = {
            "preuve sans jalon": {"date": "2026-11-21", "quoi": "preuve", "kind": "observation", "reference": "x"},
            "version en texte": {"date": "2026-11-21", "quoi": "validation_terminee", "version": "2", "empreinte": "e"},
            "sans date": {"quoi": "detour", "declencheur": "a", "appris": "b", "reprise": "c", "change_plan": False},
            "trajectoire sans plan": {"date": "2026-11-21", "quoi": "trajectoire_proposee", "version": 2,
                                      "empreinte": "e", "explication": "x", "ecart": {}, "suspendus": {}},
            "plan faux": {"date": "2026-11-21", "quoi": "validation_commencee", "version": 2, "empreinte": "e",
                          "plan": {"slug": "bibli", "jalons": "tous"}},
            "décision inconnue": {"date": "2026-11-21", "quoi": "trajectoire_tranchee", "version": 2,
                                  "decision": "peut-etre", "raison": ""},
            "mesure infinie": {"date": "2026-11-21", "quoi": "mesure", "valeur": "Infinity", "source": "s",
                               "le": "2026-11-21"},
        }
        f = self.d / "objectifs/bibli/journal.jsonl"
        self.valide()
        sain = f.read_text(encoding="utf-8")
        args = ["--racine", str(self.d), "--date", "2026-11-21"]
        for nom, entree in cas.items():
            with self.subTest(nom):
                f.write_text(sain, encoding="utf-8")
                self.ajouter_au_journal(entree)
                with self.assertRaisesRegex(Refus, "journal.jsonl ligne 3"):
                    o.point(self.d, "bibli")
                self.assertEqual(o.main(["point", "bibli", *args]), 1)
                self.assertEqual(o.main(["--resume", *args]), 1)          # la ligne d'ouverture ne plante pas
                blocages, _, _ = o.verifier(self.d, J)
                self.assertTrue(any("ligne 3" in b for b in blocages), blocages)

    def test_dossier_au_nom_non_conforme_dit_sans_traceback(self):
        self.valide()
        mal = self.d / "objectifs/Mauvais_Nom"
        mal.mkdir()
        (mal / "objectif.yml").write_text("slug: x\n", encoding="utf-8")
        args = ["--racine", str(self.d), "--date", "2026-11-21"]
        self.assertEqual(o.main(["--resume", *args]), 1)
        self.assertEqual(o.main(args), 1)
        blocages, _, c = o.verifier(self.d, J)
        self.assertTrue(any("Mauvais_Nom" in b for b in blocages), blocages)
        self.assertEqual(c["objectifs"], 2)

    @contextlib.contextmanager
    def second_verrou_pris(self):
        """Un autre geste prend le verrou dès qu'on le relâche : un geste en deux temps échoue à moitié."""
        vrai, n = o.tracking.writer, []

        @contextlib.contextmanager
        def writer(r):
            n.append(1)
            if len(n) > 1:
                raise o.tracking.Invalid("Écriture déjà en cours")
            with vrai(r):
                yield
        with mock.patch.object(o.tracking, "writer", writer):
            yield n

    def test_un_geste_s_ecrit_sous_un_seul_verrou(self):
        self.ecrire(plan())
        with self.second_verrou_pris():
            o.valider(self.d, "bibli", J)
        self.assertEqual(o.point(self.d, "bibli")["version"], 1)
        with self.second_verrou_pris():
            self.prouve("J-copie")
        self.assertEqual(self.statuts()["J-copie"], "terminee")
        self.assertEqual([x["jalon"] for x in self.entrees("preuve")], ["J-copie"])   # la preuve n'est pas perdue
        p = plan()
        p["jalons"][1]["preuve_attendue"] = "bilan écrit et relu"
        self.ecrire(p)
        with self.second_verrou_pris():
            o.trajectoire(self.d, "bibli", J, "le bilan est relu")
        self.assertEqual(self.statuts()["J-bilan"], "en_attente")
        with self.second_verrou_pris():
            o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual((o.point(self.d, "bibli")["version"], self.statuts()["J-bilan"]), (2, "prete"))
        p["jalons"][1]["preuve_attendue"] = "bilan écrit, relu et daté"
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le bilan est daté")
        with self.second_verrou_pris():
            o.trancher(self.d, "bibli", J, "refuser", "inutile")
        self.assertEqual((self.statuts()["J-bilan"], len(self.entrees("trajectoire_tranchee"))), ("prete", 2))

    @contextlib.contextmanager
    def concurrent(self, autre):
        """`autre` s'exécute pendant que le geste attend le verrou : ce qu'il a écrit doit être vu."""
        vrai, fait = o.tracking.writer, []

        @contextlib.contextmanager
        def writer(r):
            if not fait:
                fait.append(1)
                autre()
            with vrai(r):
                yield
        with mock.patch.object(o.tracking, "writer", writer):
            yield

    def test_rien_ne_se_lit_hors_du_verrou(self):
        self.valide()
        self.projet("produit")
        depot = lambda chemin: o.note(self.d, "bibli", J, "produit", ["J-parcours"], chemin)  # noqa: E731
        with self.concurrent(lambda: depot("a.md")), self.assertRaisesRegex(Refus, "déjà déposée"):
            depot("b.md")
        self.assertEqual(len(self.entrees("note")), 1)

        o.prolonger(self.d, "bibli", J, "proposer", "Ligne éditoriale")
        trancher = lambda g: o.prolonger(self.d, "bibli", J, g, "Ligne éditoriale", "x")  # noqa: E731
        with self.concurrent(lambda: trancher("refuser")), self.assertRaisesRegex(Refus, "pas une proposition"):
            trancher("accepter")
        self.assertEqual([x["etat"] for x in self.entrees("prolongement")], ["propose", "refuse"])

        with self.concurrent(lambda: self.prouve("J-copie", etape=True, observation="premier lot")):
            self.prouve("J-copie", etape=True, observation="second lot")
        preuves = sorted((self.d / "objectifs/bibli/preuves").glob("J-copie-*.md"))
        self.assertEqual(len(preuves), 2)                                 # une preuve ne s'écrase jamais
        self.assertEqual(len({x["reference"] for x in self.entrees("preuve")}), 2)

        p = plan()
        p["jalons"][1]["preuve_attendue"] = "bilan écrit et relu"
        self.ecrire(p)
        trajet = lambda: o.trajectoire(self.d, "bibli", J, "le bilan est relu")  # noqa: E731
        with self.concurrent(trajet), self.assertRaisesRegex(Refus, "déjà en cours"):
            trajet()
        self.assertEqual(len(self.entrees("trajectoire_proposee")), 1)

    def test_aucun_geste_n_ecrit_hors_du_passage_unique(self):
        """Garde mécanique de D6 (Y19, à l'échelle du module) : le verrou ne se prend que dans `_geste` et `_ecrire`,
        le journal ne s'écrit que dans `_geste` — là où il vient d'être relu."""
        import ast
        arbre = ast.parse((ROOT / "socle/objectif.py").read_text(encoding="utf-8"))
        ou = {"writer": set(), "_journaliser": set()}
        for f in arbre.body:
            if isinstance(f, ast.FunctionDef):
                for n in ast.walk(f):
                    if isinstance(n, ast.Call):
                        nom = getattr(n.func, "attr", None) or getattr(n.func, "id", None)
                        if nom in ou:
                            ou[nom].add(f.name)
        self.assertEqual(ou["writer"], {"_geste", "_ecrire"})
        self.assertEqual(ou["_journaliser"], {"_geste"})
        lu = {f.name for f in arbre.body if isinstance(f, ast.FunctionDef)
              for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "journal"}
        self.assertEqual(lu, {"_geste", "point", "verifier"})                # D6 : aucun geste ne relit hors du verrou

    def test_preuve_finale_interrompue_ni_atteint_ni_perdue(self):
        """Le journal s'écrit avant le suivi : une panne entre les deux laisse une preuve au journal sans le statut ;
        un jalon final clos ensuite par un autre chemin n'est pas « atteint » (D11 par la panne), le rejeu l'est."""
        self.valide()
        for jid in ("J-copie", "J-referentiel", "J-parcours"):
            self.prouve(jid)
        finale = {"observation": "un entraîneur a réalisé le test seul", "par": "un entraîneur", "le": "2026-12-20"}
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.prouver(self.d, "bibli", "J-final", PLUS_TARD, **finale)
        self.assertEqual(self.statuts()["J-final"], "prete")

        def fermer(e):                                                    # clos hors d'`objectif`, sans le critère
            a = next(x for x in e["actions"] if x["id"] == "OBJ-bibli-J-final")
            a["status"] = "terminee"
            a["evidence"] = [{"kind": "observation", "reference": "objectifs/bibli/preuves/J-copie-1.md",
                              "verified_at": "2026-12-20T10:00:00", "verified_by": "utilisateur"}]
        o._ecrire(self.d, PLUS_TARD, fermer)
        self.assertFalse(o.point(self.d, "bibli")["atteint"])
        self.assertNotIn("✅ objectif atteint", o.ecran(o.point(self.d, "bibli")))
        self.assertTrue(o.verifier(self.d, PLUS_TARD)[0])

    def test_preuve_interrompue_se_rejoue(self):
        self.valide()
        for jid in ("J-copie", "J-referentiel", "J-parcours"):
            self.prouve(jid)
        finale = {"observation": "un entraîneur a réalisé le test seul", "par": "un entraîneur", "le": "2026-12-20"}
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.prouver(self.d, "bibli", "J-final", PLUS_TARD, **finale)
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, **finale)
        self.assertEqual(self.statuts()["J-final"], "terminee")
        self.assertEqual(len([x for x in self.entrees("preuve") if x["jalon"] == "J-final"]), 2)
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        self.assertEqual(o.verifier(self.d, PLUS_TARD)[0], [])

    def test_jalon_en_attente_d_une_validation_interrompue_ne_se_prouve_pas(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-referentiel", etape=True)
        p = plan()
        p["jalons"][2]["preuve_attendue"] = "référentiel relu par un pair"
        self.ecrire(p)
        o.trajectoire(self.d, "bibli", J, "le référentiel est relu")
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(self.statuts()["J-referentiel"], "en_attente")
        with self.assertRaisesRegex(Refus, "--reprendre"):
            self.prouve("J-referentiel")
        o.valider(self.d, "bibli", J, reprendre=True)
        self.assertEqual(self.statuts()["J-referentiel"], "en_cours")
        self.prouve("J-referentiel")
        self.assertEqual(self.statuts()["J-referentiel"], "terminee")

    def test_jalon_retire_puis_reintroduit_revit_avec_ses_preuves(self):
        self.valide()
        self.prouve("J-copie")
        self.prouve("J-bilan", etape=True)
        sans = plan()
        del sans["jalons"][1]
        self.ecrire(sans)
        o.trajectoire(self.d, "bibli", J, "le bilan sort")
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(self.statuts()["J-bilan"], "abandonnee")
        avec = plan()
        avec["jalons"][3]["depend_de"] = ["J-referentiel", "J-bilan"]   # et les parcours en dépendent désormais
        self.ecrire(avec)
        r = o.trajectoire(self.d, "bibli", J, "le bilan revient")
        self.assertEqual(r["ecart"]["ajoutes"], ["J-bilan"])
        o.trancher(self.d, "bibli", J, "accepter")
        a = self.actions()["J-bilan"]
        self.assertEqual(a["status"], "en_cours")                  # Y21 : son étape prouvée compte encore
        self.assertEqual([e["kind"] for e in a["evidence"]], ["etape", "decision"])    # ses preuves gardées
        self.assertIn("J-bilan", [j["id"] for j in o.point(self.d, "bibli")["restant"]])
        self.prouve("J-referentiel")
        self.assertEqual(self.statuts()["J-parcours"], "bloquee")             # il attend le bilan revenu
        self.prouve("J-bilan")
        self.assertEqual(self.statuts()["J-parcours"], "prete")

    def test_titre_et_echeance_ne_suspendent_rien(self):
        """Q1 = B (21/11) : seuls `preuve_attendue`, `qui`, `depend_de`, un retrait ou le critère suspendent."""
        self.valide()
        p = plan()
        p["jalons"][0]["echeance"] = "2026-12-01"
        p["jalons"][1]["titre"] = "Bilan écrit"
        self.ecrire(p)
        r = o.trajectoire(self.d, "bibli", J, "dates et libellés")
        self.assertEqual((r["suspendus"], sorted(r["ecart"]["modifies"])), ([], ["J-bilan", "J-copie"]))
        self.assertNotIn("en_attente", self.statuts().values())
        o.trancher(self.d, "bibli", J, "accepter")
        self.assertEqual(self.actions()["J-bilan"]["title"], "Bilan écrit")
        for champ, valeur in (("qui", "utilisateur"), ("preuve_attendue", "copie signée"), ("depend_de", ["J-bilan"])):
            with self.subTest(champ):
                q = deepcopy(p)
                q["jalons"][0 if champ != "depend_de" else 2][champ] = valeur
                self.ecrire(q)
                r = o.trajectoire(self.d, "bibli", J, champ)
                self.assertTrue(r["suspendus"], champ)
                o.trancher(self.d, "bibli", J, "refuser", "essai")

    # ── lot 3 de la sécurisation (21/11) : écart juste, gabarit sûr, note unique, vraie coupure, entrées
    def test_deplaces_ne_compte_que_ce_qui_a_bouge(self):
        """D9 : la plus longue sous-suite gardée dans l'ordre reste en place ; seul le reste est « déplacé »."""
        a = o._controler(plan(), "bibli", {"atelier"})
        b = deepcopy(a)
        b["jalons"] = [b["jalons"][1], b["jalons"][2], b["jalons"][3], b["jalons"][0], b["jalons"][4]]  # 1ʳᵉ → 4ᵉ
        self.assertEqual(o.ecart(a, b)["deplaces"], ["J-copie"])
        self.assertEqual(o.ecart(a, a)["deplaces"], [])
        c = deepcopy(a)
        c["jalons"] = [c["jalons"][3], c["jalons"][2], c["jalons"][1], c["jalons"][0], c["jalons"][4]]  # inversés
        self.assertEqual(len(o.ecart(a, c)["deplaces"]), 3)

    def test_nouveau_ne_laisse_rien_s_injecter_dans_le_plan(self):
        """D10 : l'objectif est une valeur, jamais du YAML ; une clé racine inconnue est refusée."""
        o.nouveau(self.d, "lancer", "atelier", "Publier\nslug: autre\nprojet: pirate\njalons: []")
        brut = yaml.safe_load((self.d / "objectifs/lancer/objectif.yml").read_text(encoding="utf-8"))
        self.assertEqual((brut["slug"], brut["projet"]), ("lancer", "atelier"))
        self.assertEqual(brut["objectif"], "Publier slug: autre projet: pirate jalons: []")
        o.brouillon(self.d, "lancer", o._etat(self.d))
        o.nouveau(self.d, "guillemets", "atelier", 'Dire « oui » \\ "non" # pas un commentaire')
        self.assertEqual(o.brouillon(self.d, "guillemets", o._etat(self.d))["objectif"],
                         'Dire « oui » \\ "non" # pas un commentaire')
        self.ecrire({**plan(), "poids": 3})
        with self.assertRaisesRegex(Refus, "clé inconnue"):
            o.brouillon(self.d, "bibli", o._etat(self.d))

    def test_note_jamais_dupliquee_ni_libre(self):
        """D13 : mêmes jalons ⇒ même note ; un projet connu ; un chemin relatif d'une ligne."""
        self.valide()
        self.projet("produit")
        n = lambda js, dep=None, projet="produit": o.note(self.d, "bibli", J, projet, js, dep)  # noqa: E731
        n(["J-copie"], "../produit/_INBOX/copie.md")
        self.assertEqual(n(["J-copie", "J-copie"])["verdict"], "reutilisee")
        with self.assertRaisesRegex(Refus, "déjà déposée"):
            n(["J-copie", "J-copie"], "../produit/_INBOX/copie-2.md")
        for projet in ("", "   ", "inconnu"):
            with self.subTest(projet=projet), self.assertRaisesRegex(Refus, "--projet"):
                n(["J-bilan"], projet=projet)
        for chemin in ("   ", "/etc/note.md", "~/note.md", "note\nautre.md"):
            with self.subTest(chemin=chemin), self.assertRaisesRegex(Refus, "--deposee"):
                n(["J-bilan"], chemin)
        self.assertEqual(len([x for x in self.entrees("note") if x["etat"] == "deposee"]), 1)

    def test_jalons_changes_designent_la_note_a_mettre_a_jour(self):
        """Y20 : « à déposer » nomme la note précédente des mêmes jalons."""
        self.valide()
        self.projet("produit")
        o.note(self.d, "bibli", J, "produit", ["J-parcours"], "../produit/_INBOX/parcours.md")
        self.trajectoire_parcours_plus_tot()
        o.trancher(self.d, "bibli", J, "accepter")
        r = o.note(self.d, "bibli", J, "produit", ["J-parcours"], None)
        self.assertEqual((r["verdict"], r["precedente"]), ("a_deposer", "../produit/_INBOX/parcours.md"))

    def tuer_pendant(self, geste):
        """Une vraie coupure (SIGKILL) au moment d'écrire le suivi : aucun `finally` ne tourne."""
        import subprocess
        code = (f"import os, signal, sys; sys.path.insert(0, {str(ROOT / 'socle')!r}); import objectif as o; "
                "from datetime import date; from pathlib import Path; "
                "o.tracking.save = lambda *a, **k: os.kill(os.getpid(), signal.SIGKILL); "
                f"{geste}")
        r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "SOLO_DONNEES": str(self.d)},
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, -9, r.stderr)

    def test_vraie_coupure_pendant_prouver_puis_reprise(self):
        """D14 + Y7 : tué entre le journal et le suivi, le verrou reste ; le point le dit, le rejeu ne perd rien."""
        self.valide()
        self.tuer_pendant(f"o.prouver(Path({str(self.d)!r}), 'bibli', 'J-copie', date(2026, 11, 21), "
                          "observation='copie ouverte')")
        verrou = self.d / "suivi/.writer-lock"
        self.assertTrue(verrou.is_dir())
        self.assertEqual(self.statuts()["J-copie"], "prete")
        self.assertEqual([x["jalon"] for x in self.entrees("preuve")], ["J-copie"])   # journal écrit avant le suivi
        pt = o.point(self.d, "bibli")                              # tout juste posé : peut-être un geste vivant
        self.assertEqual(pt["verrou"], "en_cours")
        self.assertIn("ne retire rien", o.ecran(pt))
        self.assertNotIn("retirer le dossier", o.ecran(pt))
        vieux = verrou.stat().st_mtime - 3600
        os.utime(verrou, (vieux, vieux))                           # une heure plus tard : personne ne l'a repris
        pt = o.point(self.d, "bibli")
        self.assertEqual(pt["verrou"], "residuel")
        self.assertIn("verrou résiduel", o.ecran(pt))
        self.assertIn("verrou résiduel", o.resume(pt))
        with self.assertRaises(o.tracking.Invalid):
            self.prouve("J-copie")
        verrou.rmdir()                                             # le geste que le point demande
        self.prouve("J-copie")
        self.assertEqual(self.statuts()["J-copie"], "terminee")
        self.assertIsNone(o.point(self.d, "bibli")["verrou"])

    def test_vraie_coupure_pendant_valider_puis_reprise(self):
        self.ecrire(plan())
        self.tuer_pendant(f"o.valider(Path({str(self.d)!r}), 'bibli', date(2026, 11, 21))")
        self.assertEqual(self.actions(), {})
        (self.d / "suivi/.writer-lock").rmdir()
        self.assertTrue(o.valider(self.d, "bibli", J)["reprise"])
        self.assertEqual(len(self.actions()), 5)

    def test_objectif_en_lien_symbolique_hors_instance_refuse(self):
        """Y1 : rien d'un objectif ne s'écrit hors de l'instance par un lien."""
        dehors = Path(self.t.name).resolve() / "dehors"
        dehors.mkdir()
        (self.d / "objectifs/pirate").symlink_to(dehors, target_is_directory=True)
        with self.assertRaisesRegex(Refus, "hors de l'instance"):
            o.nouveau(self.d, "pirate", "atelier", "x")
        self.valide()
        (self.d / "objectifs/bibli/preuves").symlink_to(dehors, target_is_directory=True)
        with self.assertRaisesRegex(Refus, "hors de l'instance"):
            self.prouve("J-copie")
        self.assertEqual(list(dehors.iterdir()), [])

    def test_reference_binaire_ou_http(self):
        """Y2 : une capture d'écran est une preuve ; une page en http:// est refusée par son nom."""
        self.valide()
        img = self.d / "objectifs/bibli/capture.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
        r = o.prouver(self.d, "bibli", "J-copie", J, reference_="objectifs/bibli/capture.png", etape=True)
        self.assertEqual(r["reference"], "objectifs/bibli/capture.png")
        with self.assertRaisesRegex(Refus, "https://"):
            o.prouver(self.d, "bibli", "J-copie", J, reference_="http://exemple.org/page")

    def test_prolongement_cle_et_raison(self):
        """Y4 + Y5 : un titre sans lettre latine a une clé ; « Export en PDF » est « Export PDF » ; un refus dit pourquoi."""
        self.valide()
        o.prolonger(self.d, "bibli", J, "proposer", "Export PDF")
        with self.assertRaisesRegex(Refus, "--raison"):
            o.prolonger(self.d, "bibli", J, "refuser", "Export PDF", "  ")
        o.prolonger(self.d, "bibli", J, "refuser", "Export PDF", "pas utile")
        with self.assertRaisesRegex(Refus, "ne se repropose pas"):
            o.prolonger(self.d, "bibli", J, "proposer", "Export en PDF")
        o.prolonger(self.d, "bibli", J, "proposer", "日本語の書き出し")
        with self.assertRaisesRegex(Refus, "un seul à la fois"):
            o.prolonger(self.d, "bibli", J, "proposer", "中文导出")
        with self.assertRaisesRegex(Refus, "--titre"):
            o.prolonger(self.d, "bibli", J, "proposer", "🙂 !")
        self.assertEqual(o.point(self.d, "bibli")["prolongement_en_attente"], "日本語の書き出し")
        self.ajouter_au_journal({"date": "2026-11-21", "quoi": "prolongement", "id": "autre-cle",   # clé d'avant le lot 3
                                 "titre": "日本語の書き出し", "etat": "refuse", "raison": "non"})
        self.assertIsNone(o.point(self.d, "bibli")["prolongement_en_attente"])     # point et prolonger lisent la même clé

    def test_preuve_finale_terrain_vide_dans_les_faits_refusee(self):
        """Y6 : « x » n'est pas une observation, « ? » n'est personne."""
        self.valide()
        self.tout_jusqu_au_final()
        for kw, attendu in (({"observation": "x", "par": "un entraîneur"}, "--observation"),
                            ({"observation": "un entraîneur a réalisé le test seul", "par": "?"}, "--par")):
            with self.subTest(attendu), self.assertRaisesRegex(Refus, attendu):
                o.prouver(self.d, "bibli", "J-final", PLUS_TARD, le="2026-12-20", **kw)

    def test_preuve_horodatee_avec_son_fuseau(self):
        """Y8 : `verified_at` porte son décalage horaire."""
        self.valide()
        self.prouve("J-copie")
        from datetime import datetime
        self.assertIsNotNone(datetime.fromisoformat(self.actions()["J-copie"]["evidence"][-1]["verified_at"]).tzinfo)

    def test_fichier_de_preuve_retire_si_le_journal_echoue(self):
        """Y9 : une preuve que le journal ne cite pas ne reste pas sur le disque."""
        self.valide()
        with self.panne_journal("preuve"), self.assertRaises(OSError):
            self.prouve("J-copie")
        self.assertEqual(list((self.d / "objectifs/bibli/preuves").glob("J-copie-*.md")), [])

    # ── reprise et ligne de commande
    def test_point_verifie_prochain_restant(self):
        self.valide()
        self.prouve("J-copie")
        pt = o.point(self.d, "bibli")
        self.assertEqual([j["id"] for j in pt["verifies"]], ["J-copie"])
        self.assertEqual(pt["prochain"]["id"], "J-bilan")
        self.assertEqual(len(pt["restant"]), 4)
        self.assertIn("1 vérifié(s)", o.resume(pt))
        e = o.ecran(pt)
        self.assertIn("▶ prochain geste", e)
        self.assertIn("Chemin restant (4)", e)

    def test_prochain_geste_est_executable_meme_s_il_n_est_pas_premier(self):
        self.valide(plan(jalons=[jalon("J-tard", "Vient après", deps=["J-avant"]), jalon("J-avant", "D'abord"),
                                 jalon("J-final", "fin", deps=["J-tard"], final=True)]))
        self.assertEqual(o.point(self.d, "bibli")["prochain"]["id"], "J-avant")

    def test_cli(self):
        self.ecrire(plan())
        args = ["--racine", str(self.d), "--date", "2026-11-21"]
        self.assertEqual(o.main(["controler", "bibli", *args]), 0)
        self.assertEqual(o.main(["valider", "bibli", *args]), 0)
        self.assertEqual(o.main(["prouver", "bibli", "J-copie", "--observation", "copie ouverte", *args]), 0)
        self.assertEqual(o.main(["prouver", "bibli", "J-final", *args]), 1)
        self.assertEqual(o.main(["--resume", *args]), 0)
        self.assertEqual(o.main(["trancher", "bibli", "peut-etre", *args]), 1)


    # ── oublier (L2, Q4 = A) ──────────────────────────────────────────────────────────────────────────────────────

    NOM = "Odile Fictive"

    def fichiers(self):
        """Tout ce que l'objectif et le suivi écrivent chez l'utilisateur, en octets."""
        out = {}
        for base in ("objectifs/bibli", "suivi", "_vues"):
            for f in sorted((self.d / base).rglob("*")):
                if f.is_file() and ".writer-lock" not in f.parts:
                    out[str(f.relative_to(self.d))] = f.read_bytes()
        return out

    def objectif_nomme(self):
        """Un objectif atteint où un nom fictif est recopié partout : critère, jalon, preuves, détour, source,
        prolongements (dont un refus et sa raison), note déposée."""
        p = plan(critere=TERRAIN | {"qui": f"{self.NOM}, entraîneuse du club"})
        p["jalons"][3]["preuve_attendue"] = f"{self.NOM} rejoue les parcours"
        p["jalons"][1]["titre"] = f"Bilan avec {self.NOM}"
        self.valide(p)
        self.prouve("J-copie", observation=f"copie montrée à {self.NOM}", par=self.NOM)
        o.detour(self.d, "bibli", J, f"{self.NOM} a signalé un doublon", "une fiche par geste", "on reprend", False)
        o.source(self.d, "bibli", "J-referentiel", J, "manuel fédéral", f"p. 42, cité par {self.NOM}", "fiche du geste")
        self.projet("projet-produit")
        o.note(self.d, "bibli", J, "projet-produit", ["J-parcours"], "../produit/_INBOX/20261121-parcours.md")
        o.prolonger(self.d, "bibli", J, "proposer", f"Démo pour {self.NOM}")
        o.prolonger(self.d, "bibli", J, "refuser", f"Démo pour {self.NOM}", f"{self.NOM} n'en a pas besoin")
        o.prolonger(self.d, "bibli", J, "proposer", f"Atelier avec {self.NOM}")
        for jid in ("J-referentiel", "J-parcours"):
            self.prouve(jid)
        o.prouver(self.d, "bibli", "J-final", PLUS_TARD, observation=f"{self.NOM} a réalisé le test seule",
                  par=self.NOM, le="2026-12-20")

    def decisions(self):
        pt = o.point(self.d, "bibli")
        return (pt["atteint"], pt["version"], self.statuts(), [(v["version"], v["decision"]) for v in pt["versions"]],
                [j["id"] for j in pt["verifies"]], len(pt["detours"]), bool(pt["prolongement_en_attente"]),
                o.verifier(self.d, PLUS_TARD)[:2],
                o.note(self.d, "bibli", J, "projet-produit", ["J-parcours"], None)["verdict"])

    def test_oublier_efface_partout_sans_rien_changer_aux_decisions(self):
        self.objectif_nomme()
        decide = self.decisions()                                         # (journalise la note « réutilisée »)
        avant = self.fichiers()
        self.assertTrue(decide[0])                                        # atteint
        self.assertTrue(any(self.NOM.lower().encode() in b.lower() for b in avant.values()))
        b = o.oublier(self.d, "bibli", PLUS_TARD, "odile  FICTIVE")      # casse et espaces indifférents
        self.assertFalse(b["efface"])
        self.assertTrue(b["journal"] and b["plan"] and b["preuves"] and b["suivi"])
        self.assertEqual(self.fichiers(), avant)                          # l'aperçu n'écrit rien
        b = o.oublier(self.d, "bibli", PLUS_TARD, self.NOM, True)
        self.assertTrue(b["efface"])
        self.assertEqual(b["restent"], [])
        self.assertIn("../produit/_INBOX/20261121-parcours.md", b["hors"])
        apres = self.fichiers()
        for f, contenu in apres.items():
            self.assertNotIn(b"odile", contenu.lower(), f)
        self.assertIn("[effacé le 2026-12-20]", (self.d / "objectifs/bibli/journal.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(self.decisions(), decide)
        with self.assertRaisesRegex(Refus, "ne se repropose pas"):        # ⭐ : le refus effacé bloque encore
            o.prolonger(self.d, "bibli", J, "proposer", f"Démo pour {self.NOM}")
        with self.assertRaisesRegex(Refus, "un seul à la fois"):
            o.prolonger(self.d, "bibli", J, "proposer", "Réponse aux commentaires")
        with self.assertRaisesRegex(Refus, "identique"):                  # le plan et le journal concordent
            o.trajectoire(self.d, "bibli", J, "rien")
        self.assertEqual(o.oublier(self.d, "bibli", PLUS_TARD, self.NOM, True)["journal"], 0)   # rien de plus
        self.assertEqual(self.fichiers(), apres)

    def test_oublier_interrompu_se_rejoue(self):
        """Une panne après le journal : le rejeu finit le suivi, rien n'est perdu ni changé."""
        self.objectif_nomme()
        decide = self.decisions()
        with mock.patch.object(o.tracking, "save", side_effect=OSError("panne")):
            with self.assertRaises(OSError):
                o.oublier(self.d, "bibli", PLUS_TARD, self.NOM, True)
        self.assertIn(self.NOM, (self.d / "suivi/etat.json").read_text(encoding="utf-8"))
        o.oublier(self.d, "bibli", PLUS_TARD, self.NOM, True)
        for f, contenu in self.fichiers().items():
            self.assertNotIn(b"odile", contenu.lower(), f)
        self.assertEqual(self.decisions(), decide)

    def test_oublier_garde_la_structure(self):
        """Un mot qui est aussi un id ou un chemin : le texte libre s'efface, l'id et les chemins restent, dits."""
        self.valide()
        self.prouve("J-copie")
        b = o.oublier(self.d, "bibli", J, "copie", True)
        self.assertTrue(b["efface"])
        self.assertTrue(any(x.startswith(o.JOURNAL) for x in b["restent"]))   # son chemin de preuve
        self.assertTrue(any(x.startswith("suivi") for x in b["restent"]))       # OBJ-bibli-J-copie
        self.assertEqual(set(self.statuts()), {"J-copie", "J-bilan", "J-referentiel", "J-parcours", "J-final"})
        brut = yaml.safe_load((self.d / "objectifs/bibli/objectif.yml").read_text(encoding="utf-8"))
        self.assertEqual(brut["jalons"][0]["titre"], "[effacé le 2026-11-21] datée du catalogue")
        self.assertEqual(brut["jalons"][0]["id"], "J-copie")
        with self.assertRaisesRegex(Refus, "identique"):
            o.trajectoire(self.d, "bibli", J, "rien")

    def test_oublier_refuse_un_texte_trop_court_ou_la_marque(self):
        self.valide()
        for t in ("", " z ", "effacé", "[effacé le"):
            with self.subTest(t=t), self.assertRaises(Refus):
                o.oublier(self.d, "bibli", J, t, True)

    def test_oublier_un_texte_a_cheval_sur_le_critere_n_y_touche_pas(self):
        """Le libellé du critère recopié dans la preuve suit le plan, jamais un remplacement à part : un texte qui
        n'est que dans le libellé (à cheval sur deux champs) reste, dit, et l'objectif reste atteint."""
        self.objectif_nomme()
        b = o.oublier(self.d, "bibli", PLUS_TARD, "club · retrouve", True)
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        self.assertTrue(any(".critere" in x for x in b["restent"]))

    def test_oublier_ne_reecrit_pas_une_archive_du_suivi(self):
        self.objectif_nomme()

        def archiver(e):
            e["archives"].append({"id": "OBJ-bibli-J-ancien", "kind": "action", "status": "terminee",
                                  "project_id": "atelier", "path": "suivi/archives/OBJ-bibli-J-ancien.json",
                                  "sha256": "0" * 64, "evidence": [], "dependencies": []})
        o._ecrire(self.d, J, archiver)
        b = o.oublier(self.d, "bibli", PLUS_TARD, self.NOM)
        self.assertIn("suivi/archives/OBJ-bibli-J-ancien.json", b["hors"])

    def test_oublier_reconnait_espaces_et_accents_decomposes(self):
        import unicodedata
        self.valide()
        self.prouve("J-copie", observation="copie montrée à Odile   Fictive")              # espaces multiples
        nfd = unicodedata.normalize("NFD", "Hélène Fictive")
        o.detour(self.d, "bibli", J, f"{nfd} a signalé un doublon", "une fiche par geste", "on reprend", False)
        o.oublier(self.d, "bibli", J, "Odile Fictive", True)
        o.oublier(self.d, "bibli", J, unicodedata.normalize("NFC", "Hélène Fictive"), True)
        texte = (self.d / "objectifs/bibli/journal.jsonl").read_text(encoding="utf-8")
        texte += "".join(f.read_text(encoding="utf-8") for f in (self.d / "objectifs/bibli/preuves").glob("*.md"))
        self.assertNotIn("Odile", texte)
        self.assertNotIn("Fictive", unicodedata.normalize("NFC", texte))

    def test_oublier_dit_le_meme_texte_ailleurs_dans_l_instance(self):
        """Une autre action du suivi qui recopie le nom : elle n'est pas de cet objectif, elle est dite."""
        self.objectif_nomme()
        def relance(e):                                                   # la forme d'une action existante
            a = deepcopy(next(x for x in e["actions"] if x["id"] == "OBJ-bibli-J-copie"))
            a.update(id="ACT-relance", title=f"Relancer {self.NOM}", status="prete", dependencies=[], evidence=[])
            e["actions"].append(a)
        o._ecrire(self.d, J, relance)
        b = o.oublier(self.d, "bibli", PLUS_TARD, self.NOM, True)
        self.assertTrue(any("ACT-relance" in x or x.startswith("suivi") for x in b["ailleurs"]), b["ailleurs"])
        self.assertIn(self.NOM, (self.d / "suivi/etat.json").read_text(encoding="utf-8"))   # non touché
        self.assertNotIn(self.NOM, json.dumps(self.actions(), ensure_ascii=False))           # ses jalons, si

    def test_cli_oublier(self):
        self.objectif_nomme()
        args = ["--racine", str(self.d), "--date", "2026-12-20"]
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            self.assertEqual(o.main(["oublier", "bibli", "--texte", self.NOM, *args]), 0)
        self.assertIn("rien n'est effacé encore", sortie.getvalue())
        self.assertIn("historique git", sortie.getvalue())
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            self.assertEqual(o.main(["oublier", "bibli", "--texte", self.NOM, "--oui", *args]), 0)
        self.assertIn("✅ effacé", sortie.getvalue())
        self.assertIn("Hors du dossier", sortie.getvalue())


# ── C-031 (08/12/2026) : l'OKR, plusieurs résultats clés, rattaché à une case de son canevas ───────────────────────────
OKR = {"forme": "okr", "resultats": [
    {"id": "RC-inscrits", "mesure": "inscrits à la lettre", "depart": 0, "valeur": 40, "echeance": "2027-03-31",
     "source": "le tableau des inscrits"},
    {"id": "RC-ateliers", "mesure": "ateliers réservés", "depart": 1, "valeur": 6, "sens": "au_moins",
     "echeance": "2027-03-31", "source": "l'agenda"}]}
ANCRE = {"canevas": "atelier-du-jeudi", "case": "apporte"}


class Okr(unittest.TestCase):
    tearDown, ecrire, valide, prouve = Objectif.tearDown, Objectif.ecrire, Objectif.valide, Objectif.prouve

    def setUp(self):
        Objectif.setUp(self)
        f = self.d / "00-boussole/canevas/atelier-du-jeudi.yml"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(yaml.safe_dump({"projet": "atelier", "nom": "L'atelier du jeudi", "cases": {
            "apporte": ["Un atelier où l'on repart avec un objet fini"]}}, allow_unicode=True), encoding="utf-8")

    def okr(self, **kw):
        return {**plan(critere=deepcopy(OKR)), "ancre": dict(ANCRE)} | kw

    def test_okr_accepte_avec_son_ancre(self):
        self.ecrire(self.okr())
        p = o.brouillon(self.d, "bibli", o._etat(self.d))
        self.assertEqual([r["id"] for r in p["critere"]["resultats"]], ["RC-inscrits", "RC-ateliers"])
        self.assertEqual(p["ancre"], ANCRE)
        self.ecrire(self.okr(ancre={**ANCRE, "case": "rapporte"}))                          # 09/12 : la croissance
        self.assertEqual(o.brouillon(self.d, "bibli", o._etat(self.d))["ancre"]["case"], "rapporte")

    def test_okr_refuse(self):
        sans_ancre = plan(critere=deepcopy(OKR))
        courant = self.okr(critere={**OKR, "resultats": [{**OKR["resultats"][0], "actuel": 12}]})
        double = self.okr(critere={**OKR, "resultats": [OKR["resultats"][0]] * 2})
        sans_depart = self.okr(critere={**OKR, "resultats": [{k: v for k, v in OKR["resultats"][0].items() if k != "depart"}]})
        cas = {"un seul élément de son canevas": sans_ancre, "jamais de valeur courante": courant, "en double": double,
               "demandé, jamais deviné": sans_depart, "ancre.case": self.okr(ancre={**ANCRE, "case": "coute"}),
               "pas un canevas posé": self.okr(ancre={**ANCRE, "canevas": "inconnu"}),
               "au moins un résultat clé": self.okr(critere={"forme": "okr", "resultats": []})}
        for attendu, p in cas.items():
            with self.subTest(attendu):
                self.ecrire(p)
                with self.assertRaisesRegex(Refus, attendu):
                    o.brouillon(self.d, "bibli", o._etat(self.d))

    def test_releve_par_resultat_cle(self):
        self.valide(self.okr())
        with self.assertRaisesRegex(Refus, "--rc"):
            o.mesure(self.d, "bibli", PLUS_TARD, 12, "le tableau", "2026-12-10")
        with self.assertRaisesRegex(Refus, "RC-inscrits, RC-ateliers"):
            o.mesure(self.d, "bibli", PLUS_TARD, 12, "le tableau", "2026-12-10", "RC-inconnu")
        o.mesure(self.d, "bibli", PLUS_TARD, 12, "le tableau", "2026-12-10", "RC-inscrits")
        p = o.point(self.d, "bibli")
        self.assertEqual(p["mesures"][-1]["rc"], "RC-inscrits")
        e = o.ecran(p)
        self.assertIn("Résultat clé RC-inscrits : inscrits à la lettre — départ 0 → relevé 12 (le 2026-12-10) → visé ≥ 40", e)
        self.assertIn("RC-ateliers : ateliers réservés — départ 1 → relevé pas encore relevé", e)
        self.assertIn("Rattaché au canevas « atelier-du-jeudi », case apporte", e)
        self.assertNotIn("actuel", yaml.safe_dump(o.reference(o.journal(o.dossier(self.d, "bibli")))["plan"]))

    def test_rc_refuse_sur_un_critere_chiffre(self):
        self.valide(plan(critere=CHIFFRE))
        with self.assertRaisesRegex(Refus, "seulement pour un OKR"):
            o.mesure(self.d, "bibli", PLUS_TARD, 3, "agenda", "2026-12-10", "RC-inscrits")

    def _jusqu_au_final(self):
        for j in ("J-copie", "J-bilan", "J-referentiel", "J-parcours"):
            self.prouve(j)

    def test_final_okr_prouve_par_ses_releves(self):
        self.valide(self.okr())
        self._jusqu_au_final()
        o.mesure(self.d, "bibli", PLUS_TARD, 41, "le tableau", "2026-12-10", "RC-inscrits")
        with self.assertRaisesRegex(Refus, "RC-ateliers .*aucun relevé"):      # témoin négatif : un RC sans relevé
            o.prouver(self.d, "bibli", "J-final", PLUS_TARD)
        o.mesure(self.d, "bibli", PLUS_TARD, 4, "l'agenda", "2026-12-11", "RC-ateliers")
        with self.assertRaisesRegex(Refus, "RC-ateliers : 4 < 6"):           # témoin négatif : sous sa cible
            o.prouver(self.d, "bibli", "J-final", PLUS_TARD)
        self.assertFalse(o.point(self.d, "bibli")["atteint"])
        o.mesure(self.d, "bibli", PLUS_TARD, 6, "l'agenda", "2026-12-12", "RC-ateliers")
        r = o.prouver(self.d, "bibli", "J-final", PLUS_TARD)
        self.assertTrue(r["final"])
        self.assertTrue(o.point(self.d, "bibli")["atteint"])
        self.assertEqual(o.verifier(self.d, PLUS_TARD)[0], [])
        preuve = [x for x in o.journal(o.dossier(self.d, "bibli")) if x["quoi"] == "preuve" and x["kind"] == "critere"][-1]
        self.assertEqual([(x["rc"], x["valeur"]) for x in preuve["resultats"]], [("RC-inscrits", 41), ("RC-ateliers", 6)])

    def test_condition_dite_et_oubliee(self):
        self.valide(self.okr(critere={**OKR, "condition": "la stratégie de publication de Fictive Odile est posée"}))
        self.assertIn("À condition que : la stratégie", o.ecran(o.point(self.d, "bibli")))
        o.oublier(self.d, "bibli", PLUS_TARD, "Fictive Odile", True)
        self.assertNotIn("Fictive Odile", (self.d / "objectifs/bibli/objectif.yml").read_text(encoding="utf-8"))
        self.assertNotIn("Fictive Odile", (self.d / "objectifs/bibli/journal.jsonl").read_text(encoding="utf-8"))

    def test_rc_au_texte_oublie(self):
        self.valide(self.okr(critere={**OKR, "resultats": [{**OKR["resultats"][0], "source": "le carnet de Fictive Odile"}]}))
        o.oublier(self.d, "bibli", PLUS_TARD, "Fictive Odile", True)
        self.assertNotIn("Fictive Odile", (self.d / "objectifs/bibli/journal.jsonl").read_text(encoding="utf-8"))

    def test_changer_d_ancre_change_le_critere(self):
        from objectif_plan import controler, ecart
        a = controler(self.okr(), "bibli", {"atelier"})
        b = controler(self.okr(ancre={**ANCRE, "case": "fais"}), "bibli", {"atelier"})
        self.assertTrue(ecart(a, b)["critere_change"])

    def test_un_okr_sert_plusieurs_cases(self):
        # v0.1.7 lot 4 (C-065 point 2) : mesuré dans une case, il en sert d'autres du même canevas — sans rouvrir le critère
        from objectif_plan import CASES_CANEVAS, controler, ecart
        import canevas
        self.assertEqual([c for c, _ in CASES_CANEVAS], canevas.CLES)                        # épinglé : les mêmes cases
        self.assertEqual(dict(CASES_CANEVAS), {c[0]: c[1] for c in canevas.CASES})
        a = controler(self.okr(), "bibli", {"atelier"})
        b = controler(self.okr(ancre={**ANCRE, "aussi": ["lien", "par_ou"]}), "bibli", {"atelier"})
        self.assertEqual(b["ancre"]["aussi"], ["lien", "par_ou"])
        self.assertNotIn("aussi", a["ancre"])                                               # rien dit : la forme d'avant
        self.assertFalse(ecart(a, b)["critere_change"])                                     # il sert, il ne rouvre rien
        for faux in (["nulle-part"], [ANCRE["case"]], ["lien", "lien"], "lien"):
            with self.subTest(faux), self.assertRaisesRegex(Refus, "ancre.aussi"):
                controler(self.okr(ancre={**ANCRE, "aussi": faux}), "bibli", {"atelier"})
        import objectif_page
        self.assertEqual(objectif_page.ou(b["ancre"]), objectif_page.CASES_FR[ANCRE["case"]] + " · sert aussi : Le lien, Par où")
        self.assertEqual(objectif_page.ou(a["ancre"]), objectif_page.CASES_FR[ANCRE["case"]])

if __name__ == "__main__":
    unittest.main()
