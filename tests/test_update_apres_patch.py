"""`update` juge l'état APRÈS le patch (12/12/2026, retour d'une instance, C-048 point 8).

Le cas réel : un dossier renommé ; une action pointait vers sa fiche par l'ancien chemin. `update <id>` avec le patch qui
corrige le champ `fiche` était refusé, parce que le contrôle de l'état courant passait avant le patch : la réparation
était impossible par la porte prévue. Désormais seul l'état après le patch compte ; une vue retouchée à la main reste
un arrêt (on ne l'écrase jamais en silence), et un patch qui ne répare pas reste refusé."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402

REPONSES = {"assistant": "Ada", "protagoniste": {"prenom": "Lou", "nom": "Martin"}, "cli": "ada",
            "raison": "tenir mes projets", "modules": [],
            "amorce": {"reponse": "Je suis relieuse.", "public": "ami"},
            "cap": {"projets": [{"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel"}]}}
JOUR = "2026-12-12"


class UpdateApresPatch(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(REPONSES, self.d, date(2026, 12, 1)), self.d)
        (self.d / "ventures/ancien").mkdir(parents=True)
        (self.d / "ventures/ancien/fiche.md").write_text("# fiche\n", encoding="utf-8")
        e = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))
        for i in ("A", "B"):
            self.ecrire("action.json", {"kind": "action", "id": f"ACT-{i}", "title": f"Action {i}", "status": "prete",
                                        "owner": "Lou", "source": "dit", "domain": "projet", "priority": 50,
                                        "project_id": "atelier", "next_step": "avancer", "due": {"text": "bientôt"},
                                        "execution_policy": e["execution_policy"], "review": {"trigger": "prochaine_routine"},
                                        **({"fiche": "ventures/ancien/fiche.md"} if i == "A" else {})})
            self.ok("add", "--file", "action.json")
        (self.d / "ventures/ancien").rename(self.d / "ventures/nouveau")       # le dossier renommé

    def tearDown(self):
        self.t.cleanup()

    def ecrire(self, nom, donnees):
        (self.d / nom).write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, "socle/tracking.py", "--date", JOUR, *args], cwd=self.d,
                              capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, f"{args}\n{r.stdout[-900:]}{r.stderr[-900:]}")
        return r.stdout

    def etat(self):
        return json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))

    def fiche_de(self, ident):
        return next(a for a in self.etat()["actions"] if a["id"] == ident).get("fiche")

    def test_le_patch_qui_repare_la_fiche_passe(self):
        self.assertNotEqual(self.jouer("check").returncode, 0)                 # l'état courant est bien cassé
        self.ecrire("patch.json", {"fiche": "ventures/nouveau/fiche.md"})
        self.ok("update", "ACT-A", "--file", "patch.json")
        self.assertEqual(self.fiche_de("ACT-A"), "ventures/nouveau/fiche.md")
        self.ok("check")                                                        # et il ne l'est plus

    def test_une_cle_mal_nommee_est_refusee_sans_rien_ecrire(self):
        """C-081 B : `evidence_add` s'écrivait tel quel et ne se retirait plus."""
        rev = self.etat()["revision"]
        self.ecrire("patch.json", {"fiche": "ventures/nouveau/fiche.md", "evidence_add": ["x"]})
        r = self.jouer("update", "ACT-A", "--file", "patch.json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Clé(s) inconnue(s) : evidence_add", r.stdout + r.stderr)
        self.assertEqual(self.etat()["revision"], rev)
        self.ecrire("patch.json", {"fiche": "ventures/nouveau/fiche.md"})          # témoin : sans la faute, ça passe
        self.ok("update", "ACT-A", "--file", "patch.json")

    def test_temoin_un_patch_qui_ne_repare_pas_reste_refuse(self):
        rev = self.etat()["revision"]
        self.ecrire("patch.json", {"fiche": "ventures/ailleurs/fiche.md"})
        r = self.jouer("update", "ACT-A", "--file", "patch.json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fiche introuvable", r.stdout + r.stderr)
        self.ecrire("patch.json", {"next_step": "autre chose"})                # une autre action, la fiche reste cassée
        self.assertNotEqual(self.jouer("update", "ACT-B", "--file", "patch.json").returncode, 0)
        self.assertEqual(self.etat()["revision"], rev)                          # rien n'a été écrit
        self.assertEqual(self.fiche_de("ACT-A"), "ventures/ancien/fiche.md")

    def test_temoin_une_vue_retouchee_reste_un_arret(self):
        vue = next(p for p in (self.d / "suivi").rglob("*.md") if p.is_file())
        vue.write_text(vue.read_text(encoding="utf-8") + "\nretouche à la main\n", encoding="utf-8")
        self.ecrire("patch.json", {"fiche": "ventures/nouveau/fiche.md"})
        r = self.jouer("update", "ACT-A", "--file", "patch.json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Vue périmée", r.stdout + r.stderr)
        self.assertIn("retouche à la main", vue.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
