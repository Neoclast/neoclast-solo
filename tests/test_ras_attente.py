"""Pas de « 🥾 RAS » tant que quelque chose attend l'utilisateur (19/11/2026) : le hook de fin propre au moteur."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/hooks/ras_attente.py"
sys.path.insert(0, str(ROOT / "scripts/hooks"))
import ras_attente  # noqa: E402

FILE = """# File du courrier

## 💰 Cash

- [x] #1 · clos
- [ ] #27 · 💰 · Qui : « Fournil », boulangerie · Veut : son e-mail d'activation
- [ ] #30 · 💰 · Qui : « Atelier Nord »

## 📨 Candidatures

- [~] #50 · brouillon prêt pour Studio Bleu
- [ ] #51 · 📨 · Qui : Primeur Express · Veut : une date d'entretien

## ⚙️ Outils

- [ ] #60 · ⚙️ · clé d'API à renouveler
"""


class RasAttente(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text("assistant: Ada\nprotagoniste:\n  prenom: Lou\n  nom: Martin\n", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def joue(self, message, **plus):
        r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"last_assistant_message": message, "cwd": str(self.d), **plus}),
                           capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
        return r.returncode, r.stderr

    def remplir(self):
        (self.d / "journal/courrier").mkdir(parents=True)
        (self.d / "journal/courrier/a-traiter.md").write_text(FILE, encoding="utf-8")
        (self.d / "suivi").mkdir()
        (self.d / "suivi/etat.json").write_text(json.dumps({"actions": [
            {"id": "A1", "title": "Site vitrine", "status": "en_cours", "priority": 1, "review": {"date": "2026-11-10"}},
            {"id": "A2", "title": "Relance organisme", "status": "en_cours", "priority": 2, "review": {"date": "2026-11-18"}},
            {"id": "A3", "title": "Déjà finie", "status": "terminee", "priority": 1, "review": {"date": "2026-11-01"}},
            {"id": "A4", "title": "Plus tard", "status": "en_cours", "review": {"date": "2099-01-01"}}]}), encoding="utf-8")

    def test_ras_refuse_quand_des_choses_attendent(self):
        self.remplir()
        code, err = self.joue("Supabase : aucun nouveau signalement.\n\n🥾 RAS — les deux points sont traités.")
        self.assertEqual(code, 2)
        self.assertIn("attendent Lou", err)
        self.assertIn("1 brouillon(s) de réponse prêt(s) à relire", err)
        self.assertIn("2 courrier(s) à traiter dans « 💰 Cash » — le premier : #27", err)
        self.assertIn("1 courrier(s) à traiter dans « 📨 Candidatures »", err)
        self.assertIn("1 autre(s) courrier(s) ouvert(s)", err)
        self.assertIn("2 action(s) du suivi dont la revue est due — en tête : Site vitrine · Relance organisme", err)
        self.assertNotIn("Déjà finie", err)
        self.assertNotIn("Plus tard", err)
        self.assertEqual(self.joue("fini\n🥾 **RAS** — rien")[0], 2)          # le gras ne contourne pas

    def test_une_seule_option_refusee_quand_des_choses_attendent(self):
        """La forme réelle d une fin de Codex du 19/11 (neutralisée) : une seule option, et des courriers « Cash » en attente."""
        self.remplir()
        reel = ("Google Workspace demande le SIREN.\n\n🥾 SHERPA — et maintenant ? (Atelier)\n\n"
                "1️⃣ 🔴 Vérifier le SIREN dans Google Admin · 🔧 paiement.\n\n"
                "💡 Reco · 1️⃣ d'abord, pour confirmer.\n💬 Feedback ? 🩹 /oops · 🆘 /problem · ❓ « explique 1 »\n"
                "📖 Légende — 🔴 fait avancer le projet · 🔧 action de ta part.")
        code, err = self.joue(reel)
        self.assertEqual(code, 2)
        self.assertIn("Une seule option", err)
        self.assertIn("garde la suite du sujet en cours", err)
        self.assertIn("« 💰 Cash » — le premier : #27", err)
        self.assertEqual(self.joue("x\n🥾 1️⃣ Relire le brouillon")[0], 2)                  # forme courte à une option
        deux = reel.replace("💡 Reco", "2️⃣ 🔴 Répondre à Fournil (💰 Cash, #27) · ⚡\n\n💡 Reco")
        self.assertEqual(self.joue(deux)[0], 0)                                             # témoin : deux options passent
        self.assertEqual(self.joue("x\n🥾 1️⃣ Relire · 2️⃣ Répondre à Fournil\n💡 Reco : 1️⃣")[0], 0)
        self.assertEqual(self.joue(reel + "\n🥾 À toi.")[0], 2)                               # une ligne « 🥾 À toi » ne compte pas comme option

    def test_fin_sans_botte_recoit_ce_qui_attend(self):
        """Sans 🥾, la garde du socle refuse déjà ; ce hook ajoute ce qui attend dans le même refus (la réécriture est
        relancée avec stop_hook_active : sans ça, elle ne le verrait jamais)."""
        self.remplir()
        code, err = self.joue("Google Workspace demande le SIREN. Le champ est dans la console.")
        self.assertEqual(code, 2)
        self.assertIn("Fin sans suites", err)
        self.assertEqual(self.joue("pas de botte", stop_hook_active=True)[0], 0)

    def test_sous_codex_le_refus_est_court(self):
        """19/11 : sous Codex, le refus s'affiche à l'utilisateur en bulle « Hook feedback » ; il tient en quelques lignes."""
        self.remplir()
        code, err = self.joue("x\n🥾 1️⃣ Vérifier le SIREN", turn_id="t", model="gpt")
        self.assertEqual(code, 2)
        self.assertIn("ce qui attend Lou", err)
        self.assertIn("• 2 courrier(s) « 💰 Cash » — « Fournil » en tête", err)
        self.assertIn("• 1 brouillon(s) prêt(s) à relire", err)
        self.assertIn("• 2 revue(s) due(s) dans le suivi — Site vitrine en tête", err)
        self.assertLessEqual(len(err.strip().splitlines()), 6)
        for jargon in ("hook", "garde", "Corrige en silence", "SHERPA-FORMAT", "#27"):
            self.assertNotIn(jargon, err)
        rollout = {"transcript_path": "/h/.codex/sessions/2026/11/19/rollout-2026-11-19T14-00-00-abc.jsonl"}
        self.assertIn("« Fournil » en tête", self.joue("x\n🥾 RAS — y", **rollout)[1])       # reconnu aussi par le rollout
        self.assertIn("Corrige en silence", self.joue("x\n🥾 RAS — y", prompt_id="p")[1])  # témoin Claude : forme longue

    def test_temoins_ce_qui_passe(self):
        self.assertEqual(self.joue("bonjour\n🥾 RAS — conversation")[0], 0)   # instance où rien n'attend
        self.remplir()
        self.assertEqual(self.joue("fait\n🥾 1️⃣ Répondre à Fournil · 2️⃣ Relire le brouillon Studio Bleu\n💡 Reco : 1️⃣")[0], 0)
        self.assertEqual(self.joue("lancé\n⏳ EN COURS — le tri tourne · ~2 min")[0], 0)
        self.assertEqual(self.joue("x\n🥾 RAS — y", stop_hook_active=True)[0], 0)     # jamais deux refus de suite
        self.assertEqual(self.joue("« 🥾 RAS » est une fin possible.\n🥾 1️⃣ Continuer · 2️⃣ Relire\n💡 Reco : 1️⃣")[0], 0)   # cité plus haut, pas la fin
        r = subprocess.run([sys.executable, str(HOOK)], input="pas du json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)                                     # entrée illisible : jamais bloquant

    def test_fichiers_abimes_ne_bloquent_pas(self):
        (self.d / "suivi").mkdir()
        (self.d / "suivi/etat.json").write_text("{cassé", encoding="utf-8")
        self.assertEqual(ras_attente.attente(self.d, date(2026, 11, 19)), [])
        self.assertEqual(self.joue("x\n🥾 RAS — y")[0], 0)

    def test_branche_dans_les_reglages_claude(self):
        s = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))
        cmds = [h["command"] for e in s["hooks"]["Stop"] for h in e["hooks"]]
        self.assertTrue(cmds[-1].endswith('scripts/hooks/ras_attente.py"'))
        self.assertIn("cta-gate.sh", cmds[0])                                 # après les gardes du socle


if __name__ == "__main__":
    unittest.main()
