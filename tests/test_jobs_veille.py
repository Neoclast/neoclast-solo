"""Veille des offres (19/11/2026) : fraîcheur fixée à l'installation, date de publication et note sur 10 justifiée
sur chaque offre proposée, garde des canaux (chaque canal dû passé ou nommé avec sa raison)."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

JOBS = {"fraicheur": {"a_saisir": 2, "max": 5},
        "canaux": ["linkedin-alertes", "wttj-site", {"cle": "freework-site", "quand": "jour"}]}


class Installation(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"

    def tearDown(self):
        self.t.cleanup()

    def cfg(self, jobs=None):
        rep = {**test_init.REP, "recherche": "CDI ou missions", **({"jobs": jobs} if jobs is not None else {})}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)
        return yaml.safe_load((self.d / "config/jobs.yml").read_text(encoding="utf-8"))

    def test_fraicheur_et_canaux_choisis_a_l_installation(self):
        c = self.cfg(JOBS)
        self.assertEqual(c["fraicheur"], {"a_saisir_jours": 2, "max_jours": 5})
        self.assertEqual([(x["cle"], x["acces"], x["quand"]) for x in c["canaux"]],
                         [("linkedin-alertes", "mail", "jour"), ("wttj-site", "web", "vendredi"),
                          ("freework-site", "web", "jour")])

    def test_temoin_sans_reponse_le_conseil_3_et_7(self):
        c = self.cfg()
        self.assertEqual(c["fraicheur"], {"a_saisir_jours": 3, "max_jours": 7})
        self.assertEqual(c["canaux"], [])

    def test_refus_canal_inconnu_et_seuils_inverses(self):
        with self.assertRaisesRegex(init.Refus, "canal 'monster-site' inconnu"):
            self.cfg({"canaux": ["monster-site"]})
        with self.assertRaisesRegex(init.Refus, "à saisir"):
            self.cfg({"fraicheur": {"a_saisir": 9, "max": 7}})


class Veille(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "recherche": "CDI ou missions", "jobs": JOBS}, d, date(2026, 11, 8)), d)
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
            import jobs
        cls.jobs = jobs
        cls.cfg = jobs.lire_config(d)

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def passe(self, jour="2026-11-19", mails=()):
        return {"date": jour, "mails": [{"id": f"m{i}", "compte": "perso", "format": f, "cles": []} for i, f in enumerate(mails)],
                "offres": {"indeed:a": {"cle": "indeed:a", "statut": "a_lire", "plateforme": "indeed", "entreprise": "Acme",
                                        "titre": "Formateur IA", "lieu": "Paris", "carte": "", "age": 1}},
                "session": []}

    def go(self, **x):
        return {"verdict": "GO", "raison": "8 lignes vertes", "contrat": "freelance", "publiee": "2026-11-18", "note": 8,
                "note_pourquoi": "formation IA prouvée (cv-intervenant) ; manque le secteur bancaire", **x}

    def refus(self, verdict, jour="2026-11-19", canaux=None):
        p = self.passe(jour)
        return self.jobs.appliquer_verdicts(p, {"verdicts": {"indeed:a": verdict},
                                                "canaux": canaux if canaux is not None else {"freework-site": "passé"}},
                                            self.d, self.cfg)

    def test_offre_proposee_complete_acceptee(self):
        self.assertEqual(self.refus(self.go()), [])
        self.assertEqual(self.refus(self.go(publiee="inconnue")), [])

    def test_offre_proposee_sans_date_ni_note_refusee(self):
        r = self.refus(self.go(publiee=None, note=None, note_pourquoi=""))
        self.assertTrue(any("date de publication" in x for x in r))
        self.assertTrue(any("note sur 10" in x for x in r))
        self.assertTrue(any("sans justification" in x for x in r))
        self.assertTrue(any("hors de 0-10" in x for x in self.refus(self.go(note=11))))

    def test_contrat_non_precise_est_a_discuter_jamais_go(self):
        # C-022 (02/12) : une annonce qui ne disait que « hybride » n'avait aucune valeur de contrat possible
        self.assertEqual(self.refus(self.go(verdict="A_DISCUTER", contrat="non_precise")), [])
        r = self.refus(self.go(contrat="non_precise"))
        self.assertTrue(any("GO sur un contrat non précisé" in x for x in r), r)
        self.assertEqual(self.refus(self.go()), [])                     # témoin : un GO au contrat écrit passe

    def test_jy_vais_sur_un_contrat_non_precise_le_laisse_a_confirmer(self):
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)
        import fiches
        cle = "indeed:ad-0123456789ab"
        p = self.passe()
        p["offres"] = {cle: {**p["offres"]["indeed:a"], "cle": cle, "verdict": "A_DISCUTER", "contrat": "non_precise"}}
        sel = self.d / self.jobs.SELECTION
        sel.parent.mkdir(parents=True, exist_ok=True)
        sel.write_text(f"## Sélection\n\n### 1. Formateur IA — Acme\n\n📡 `{cle}`\n", encoding="utf-8")
        # C-084 A (20/12) : les verdicts l'acceptent, le « j'y vais » aussi ; le contrat reste à confirmer
        f = self.jobs.jy_vais(self.d, p, 1, date(2026, 11, 19))
        fm = fiches.lire(f)[0]
        self.assertEqual(fm["contrat"], "a_confirmer")
        self.assertTrue(fm["prochaine_action"].startswith("confirmer le contrat"))
        p["offres"][cle]["contrat"] = "stage"                                            # témoin : une valeur inconnue
        f.unlink()
        with self.assertRaises(fiches.Refus) as e:
            self.jobs.jy_vais(self.d, p, 1, date(2026, 11, 19))
        self.assertIn("'stage' inconnu", str(e.exception))

    def test_offre_trop_vieille_jamais_proposee(self):
        r = self.refus(self.go(publiee="2026-11-10"))                  # 9 j > max 5
        self.assertTrue(any("PASSE de fraîcheur" in x for x in r), r)
        self.assertEqual(self.refus({"verdict": "PASSE", "raison": "publiée il y a 9 j"}), [])   # témoin : un PASSE sans note

    def test_date_inconnue_reprise_de_l_alerte(self):
        p = self.passe()
        v = {"verdicts": {"indeed:a": self.go(publiee="inconnue")}, "canaux": {"freework-site": "passé"}}
        self.assertEqual(self.jobs.appliquer_verdicts(p, v, self.d, self.cfg), [])
        self.assertEqual(p["offres"]["indeed:a"]["publiee"], "2026-11-18")      # l'alerte disait « il y a 1 j »
        p = self.passe()
        p["offres"]["indeed:a"]["age"] = None                                  # témoin : sans date d'alerte, reste inconnue
        self.jobs.appliquer_verdicts(p, v, self.d, self.cfg)
        self.assertEqual(p["offres"]["indeed:a"]["publiee"], "inconnue")

    def test_garde_des_canaux(self):
        r = self.refus(self.go(), canaux={})
        self.assertTrue(any("freework-site" in x for x in r), r)       # canal web quotidien omis
        self.assertFalse(any("wttj-site" in x for x in r))             # jeudi : le canal du vendredi n'est pas dû
        self.assertFalse(any("linkedin-alertes" in x for x in r))      # canal mail : passé par le script
        self.assertTrue(any("wttj-site" in x for x in self.refus(self.go(), "2026-11-20", {"freework-site": "passé"})))
        self.assertEqual(self.refus(self.go(), "2026-11-20",
                                    {"freework-site": "passé", "wttj-site": "non passé : Chrome fermé"}), [])
        self.assertTrue(self.refus(self.go(), canaux={"freework-site": "non passé"}))   # raison absente

    def test_canal_mail_compte_ses_alertes(self):
        auto = self.jobs.canaux_auto(self.passe(mails=["linkedin", "linkedin", "indeed"]), self.cfg)
        self.assertEqual(auto, {"linkedin-alertes": "passé (2 alerte(s) lue(s))"})
        self.assertIn("0 alerte", self.jobs.canaux_auto(self.passe(), self.cfg)["linkedin-alertes"])

    def test_recapitulatif_a_lire_sur_la_page_vivante_et_l_adresse_morte_dite(self):
        # C-022 (02/12) : l'ancienne page redirigeait vers la recherche, le récapitulatif restait « non lu » chaque tour
        p = self.passe(mails=("collective_recap",))
        p["mails"][0].update({"jour": "2026-11-19", "annonce": 3})
        from datetime import datetime
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            texte = self.jobs.ecrire_candidates(p, self.d, datetime(2026, 11, 19, 9), self.cfg).read_text(encoding="utf-8")
        self.assertIn("app.collective.work/talent/projects-activity/opportunities/overview", texte)
        self.assertNotIn("my-personal-space", texte)
        self.assertIn("« adresse morte »", texte)

    def test_recapitulatif_relu_rien_de_nouveau_se_ferme(self):
        """C-084 C (20/12) : la page ne listait pas les offres annoncées, 7 récapitulatifs revenaient à chaque tour."""
        p = self.passe(mails=("collective_recap",))
        p["mails"][0].update({"jour": "2026-11-19", "annonce": 3})
        m = p["mails"][0]
        self.assertFalse(self.jobs.recap_lu(p, m))
        v = {"session": [{"mail": "m0", "offres": []}], "canaux": {"freework-site": "passé"}}
        self.jobs.appliquer_verdicts(p, v, self.d, self.cfg)
        self.assertFalse(self.jobs.recap_lu(p, m))                                       # témoin : vide sans « relu »
        v["session"][0]["relu"] = "rien de nouveau : la liste s'arrête il y a un mois"
        self.jobs.appliquer_verdicts(p, v, self.d, self.cfg)
        self.assertTrue(self.jobs.recap_lu(p, m))

    def test_radar_cherche_l_offre_chez_l_employeur_avant_de_la_dire_bloquee(self):
        # C-022 (02/12) : l'agrégateur demandait une vérification, l'offre était ouverte sur l'outil de l'employeur
        radar = (ROOT / ".claude/agents/radar.md").read_text(encoding="utf-8")
        coupe = radar[radar.index("🛑 **Coupe-circuit**"):radar.index("### 2. Trier")]
        self.assertIn("Avant de dire une offre « bloquée »", coupe)
        self.assertIn("site carrières de l'employeur", coupe)
        self.assertIn("Ce n'est pas un contournement", coupe)                   # la règle « tu ne contournes rien » tient

    def test_a_saisir_en_tete_avec_la_date(self):
        p = self.passe()
        p["offres"] = {f"indeed:{k}": {"cle": f"indeed:{k}", "statut": "a_lire", "plateforme": "indeed", "entreprise": k,
                                       "titre": "PM IA", "lieu": "", "carte": "", "age": a}
                       for k, a in (("vieille", 4), ("inconnue", None), ("fraiche", 1))}
        from datetime import datetime
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            texte = self.jobs.ecrire_candidates(p, self.d, datetime(2026, 11, 19, 9), self.cfg).read_text(encoding="utf-8")
        ordre = [k for k in ("fraiche", "inconnue", "vieille") if f"| {k} |" in texte]
        self.assertEqual(sorted(ordre, key=texte.index), ["fraiche", "inconnue", "vieille"])
        self.assertIn("18/11 (il y a 1 j) ⚡ à saisir", texte)
        self.assertIn("date non précisée", texte)
        self.assertIn("`freework-site` (web)", texte)

    def test_la_fraicheur_de_l_installation_ecarte_mecaniquement(self):
        self.assertEqual(self.jobs.fraicheur(self.cfg), {"a_saisir": 2, "max": 5})
        self.assertEqual(self.jobs.fraicheur({"passe_mecanique": {"age_max_jours": 7}}), {"a_saisir": 3, "max": 7})


class Carte(unittest.TestCase):
    def test_done_jobs_exige_date_et_note_sur_chaque_carte_go(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import done
        with tempfile.TemporaryDirectory() as t:
            reperes = done.reperes_carte(Path(t))
        self.assertIn("🗓️", reperes)
        self.assertIn("⭐", reperes)


if __name__ == "__main__":
    unittest.main()


class PlancherCdiVide(unittest.TestCase):
    """F9 (02/12, persona niveau 1) : `cdi_salaire_min: null` (gabarit, jamais rempli par init) arrêtait toute la passe."""

    def test_carte_cdi_avec_salaire_sans_plancher(self):
        import jobs
        regles = {"age_max_jours": 30, "hors_france": [], "remote": [], "cdi_salaire_min": None,
                  "titres_dev": [], "sauf_titre": []}
        o = {"titre": "Designer UI/UX", "lieu": "Paris", "carte": "CDI · 45 000 € par an", "age": 2}
        self.assertIsNone(jobs.passe_mecanique(o, regles))
        regles["cdi_salaire_min"] = 50000
        self.assertIn("CDI", jobs.passe_mecanique(o, regles))
