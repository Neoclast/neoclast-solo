"""`/morning-routine` suit le cap (T4, 28/11/2026) : le projet qui passe devant, la matinée réservée, l'échéance qui remonte par
sa date et reste visible tant qu'elle attend, le projet sans action, la formation due. On lit les mots affichés."""
import json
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
import init  # noqa: E402

PROJETS = [{"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": "je veux former des équipes"},
           {"id": "livre", "nom": "Mon livre", "contexte": "artistique"}]


class MatinEtCap(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada",
                                  "raison": "écrire mon livre", "modules": [], "priorites": ["projets"]},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / "vide.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def dire(self, donnees, quand="2026-11-30T09:00"):
        (self.d / "dit.yml").write_text(yaml.safe_dump({**donnees, "issue": "appliquer"}, allow_unicode=True), encoding="utf-8")
        r = self.jouer("socle/boussole.py", "--issues", "dit.yml", "--quand", quand)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])

    def actions(self, *actions):
        p = self.d / "suivi/etat.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        base = {"status": "prete", "owner": "Lou", "source": "dit le 30/11", "domain": "projet", "priority": 50,
                "execution_policy": e["execution_policy"], "review": {"trigger": "prochaine_routine"}, "due": {"text": "—"}}
        e["actions"] = [{**base, **a} for a in actions]
        p.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")

    def matin(self, jour, heure="09:00"):
        r = self.jouer("socle/brief.py", "--date", jour, "--heure", heure, "--fixtures", "vide.json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-900:])
        return r.stdout

    def candidates(self, jour, heure="09:00"):
        return [l.strip() for l in self.matin(jour, heure).split("Candidates :")[-1].splitlines() if l.strip()]

    PROPOSITION = {"id": "ACT-ATELIER-PROPOSITION", "title": "Proposition pour l'école", "project_id": "atelier",
                   "next_step": "écrire la proposition", "due": {"text": "jeudi", "date": "2026-12-03"}}
    CHAPITRE = {"id": "ACT-LIVRE-CH3", "title": "Chapitre 3", "project_id": "livre", "next_step": "reprendre le chapitre 3",
                "review": {"date": "2026-11-30"}}
    SITE = {"id": "ACT-ATELIER-SITE", "title": "Refaire le site", "project_id": "atelier", "next_step": "choisir trois photos",
            "review": {"date": "2026-11-30"}}

    def test_le_cap_departage_deux_actions_de_la_meme_famille(self):
        self.dire({"projets": PROJETS})
        self.actions(self.CHAPITRE, self.SITE)
        self.assertEqual(self.candidates("2026-11-30"), ["1 · ACT-ATELIER-SITE · Refaire le site", "1 · ACT-LIVRE-CH3 · Chapitre 3"])
        self.dire({"passages": [{"projet": "livre", "portee": "durable", "pourquoi": "désormais, d'abord mon livre"}]})
        self.assertEqual(self.candidates("2026-11-30"), ["1 · ACT-LIVRE-CH3 · Chapitre 3", "1 · ACT-ATELIER-SITE · Refaire le site"])

    def test_la_semaine_matinee_reservee_et_echeance(self):
        self.dire({"projets": PROJETS, "passages": [{"projet": "livre", "portee": "jour", "date": "2026-12-02", "moment": "matin",
                                                     "pourquoi": "mercredi matin c'est mon livre"}]})
        self.actions(self.PROPOSITION, {**self.CHAPITRE, "review": {"trigger": "prochaine_routine"}})
        # lundi : l'échéance de jeudi remonte par sa date, sans avoir été classée ; le livre n'est pas réservé
        lundi = self.matin("2026-11-30")
        self.assertIn("1 · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance jeudi 3/12 (J-3)", lundi)
        self.assertNotIn("réservée", lundi)
        self.assertNotIn("🧭 CAP", self.matin("2026-12-01"))       # ni la veille
        # mercredi matin : le livre en tête, avec ses mots ; la proposition reste visible (échéance demain)
        mercredi = self.matin("2026-12-02")
        self.assertIn("🧭 CAP         Mon livre — matinée réservée (dit le 30/11) : « mercredi matin c'est mon livre »", mercredi)
        self.assertIn("💡 Reco : Mon livre d'abord — matinée réservée", mercredi)
        self.assertEqual(self.candidates("2026-12-02"),
                         ["cap · ACT-LIVRE-CH3 · Mon livre — reprendre le chapitre 3",
                          "échéance · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance demain"])
        # mercredi après-midi : l'ordre habituel revient, l'échéance est toujours là
        apres_midi = self.matin("2026-12-02", "15:00")
        self.assertNotIn("🧭 CAP", apres_midi)
        self.assertNotIn("Mon livre d'abord", apres_midi)
        self.assertEqual(self.candidates("2026-12-02", "15:00"),
                         ["échéance · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance demain"])
        # jeudi : elle attend toujours → rappelée ; vendredi : en retard, dite telle quelle
        self.assertIn("échéance · ACT-ATELIER-PROPOSITION · Proposition pour l'école — échéance aujourd'hui", self.matin("2026-12-03"))
        self.assertIn("Proposition pour l'école — en retard de 1 j", self.matin("2026-12-04"))
        # envoi confirmé (l'action est terminée) : le rappel disparaît
        self.actions({**self.PROPOSITION, "status": "terminee"})
        self.assertNotIn("Proposition", self.matin("2026-12-03"))

    def test_un_projet_du_cap_sans_action_n_est_jamais_un_vide(self):
        self.dire({"projets": PROJETS})
        ecran = self.matin("2026-11-30")
        self.assertIn("1 · PROJET-atelier · Mon atelier — premier geste à dire", ecran)
        self.assertIn("1 · PROJET-livre · Mon livre — premier geste à dire", ecran)
        self.assertNotIn("rien n'est planifié", ecran)
        r = self.jouer("socle/brief.py", "--date", "2026-11-30", "--priorites", "PROJET-atelier,PROJET-livre")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-400:])
        self.assertIn("✅ matin fini", self.jouer("scripts/done.py", "matin", "--date", "2026-11-30").stdout)

    def test_la_seance_de_formation_due_est_une_candidate(self):
        import types
        from unittest import mock
        d = self.d.parent / "bea"
        init.appliquer(init.plan({"assistant": "Bea", "protagoniste": {"prenom": "Lou"}, "cli": "bea", "raison": "me former",
                                  "modules": [], "priorites": ["projets", "formation"]}, d, date(2026, 11, 30)), d)
        faux = types.SimpleNamespace(etat=lambda racine, aujourd: [
            {"slug": "compta", "sujet": "la comptabilité", "statut": "en_cours", "due": True, "depuis": 5,
             "matin": "séance de formation : la comptabilité (5 j sans séance)"},     # le titre vient de formation.etat (29/11)
            {"slug": "anglais", "sujet": "l'anglais", "statut": "en_cours", "due": False, "depuis": 1},
            {"slug": "git", "sujet": "git", "statut": "acquise", "due": False, "depuis": 40}])
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}), mock.patch.dict(sys.modules, {"formation": faux}):
            import brief
            etat = brief.tracking.read_json(d / "suivi/etat.json")
            c = brief.candidates(d, date(2026, 11, 30), etat, [], [], None)
            self.assertEqual([(x["rang"], x["id"], x["titre"]) for x in c],
                             [(2, "FORM-compta", "séance de formation : la comptabilité (5 j sans séance)")])
            with mock.patch.dict(sys.modules, {"formation": types.SimpleNamespace(etat=lambda *a: 1 / 0)}):
                self.assertEqual(brief.candidates(d, date(2026, 11, 30), etat, [], [], None), [])   # illisible : le matin tient

    def test_temoin_sans_cap_rien_ne_change(self):
        self.actions({**self.CHAPITRE, "project_id": "livre"}, self.SITE)   # projets inconnus du cap : l'ancien tri (priorité, date, id)
        self.assertEqual(self.candidates("2026-11-30"), ["1 · ACT-ATELIER-SITE · Refaire le site", "1 · ACT-LIVRE-CH3 · Chapitre 3"])
        self.assertNotIn("🧭 CAP", self.matin("2026-11-30"))

    def test_un_cap_illisible_arrete_le_matin(self):
        (self.d / "00-boussole/cap.md").write_text("---\nprojets:\n  - {id: livre, nom: Livre}\ncap:\n  - {projet: roman, portee: durable, pourquoi: x}\n---\n", encoding="utf-8")
        r = self.jouer("socle/brief.py", "--date", "2026-11-30", "--fixtures", "vide.json")
        self.assertEqual(r.returncode, 1)
        self.assertIn("⛔ 00-boussole/cap.md : cap[1] : projet 'roman' inconnu", r.stdout)


if __name__ == "__main__":
    unittest.main()
