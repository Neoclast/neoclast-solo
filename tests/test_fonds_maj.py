"""Lot 3 de la boussole, T5 (30/11/2026) : l'épreuve de mise à jour. Une instance à sa borne de départ (consignes
sans la règle du fonds, un repère déjà rendu) reçoit `--maj-reglages` : la règle « Sur quoi je m'appuie » arrive,
la révision change, le repère d'avant se rouvre sans réparation et la même tâche rend les mêmes passages. Une
révision inchangée déclare l'épreuve nulle. Données fictives seulement."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fonds  # noqa: E402
import gabarit as gabarit_md  # noqa: E402
import init  # noqa: E402

PRO = "60-strategie/discours"
TITRE = "Sur quoi je m'appuie"
REGLE = f"**{TITRE}**"
MOTS = "atelier de reliure apprenants école"
ASSEMBLE = (ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file()


def git(d, *args):
    return subprocess.run(["git", *args], cwd=d, check=True, capture_output=True, text=True).stdout.strip()


def epreuve(rev_avant: str, rev_apres: str) -> str:
    """La recette de T5 : une épreuve dont la révision n'a pas bougé ne prouve rien."""
    return "nulle" if rev_avant == rev_apres else "valable"


class EpreuveDeMiseAJour(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"], "outil": "les-deux" if ASSEMBLE else "claude",
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / PRO).mkdir(parents=True, exist_ok=True)
        (self.d / PRO / "offre.md").write_text("# Offre\n\n## Ce que feront les apprenants\nLes apprenants relient un "
                                               "carnet pendant l'atelier de reliure, à l'école.\n", encoding="utf-8")
        # La borne : une instance d'avant le fonds — ni le bloc dans ses consignes, ni son titre dans le registre.
        for doc in gabarit_md.DOCS:
            f = self.d / doc
            if f.is_file():
                texte = f.read_text(encoding="utf-8")
                for _, titre, bloc in gabarit_md.blocs(texte):
                    if TITRE in titre:
                        texte = texte.replace(bloc + "\n", "")
                f.write_text(texte, encoding="utf-8")
        reg = gabarit_md.registre(self.d) or {}
        (self.d / gabarit_md.REGISTRE).write_text(gabarit_md.texte_registre(
            {d: [t for t in ts if TITRE not in t] for d, ts in reg.items()}), encoding="utf-8")
        git(self.d, "init", "-q")
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "borne")
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        (self.d / "issues.yml").write_text(f"issue: appliquer\ngeste: autoriser\nusage: pro\nchemin: {PRO}\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "socle/fonds.py", "--issues", "issues.yml", "--date", "2026-11-30"],
                           cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (self.d / "issues.yml").unlink()
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "périmètre déclaré")

    def tearDown(self):
        self.t.cleanup()

    def regle_posee(self):
        return {doc: REGLE in (self.d / doc).read_text(encoding="utf-8") for doc in gabarit_md.DOCS if (self.d / doc).is_file()}

    def test_la_borne_n_a_pas_la_regle(self):
        """Témoin de départ, joué partout : sans mise à jour, aucune consigne ne nomme le fonds et la révision ne bouge
        pas — l'épreuve est nulle."""
        avant = git(self.d, "rev-parse", "HEAD")
        self.assertTrue(self.regle_posee())
        self.assertFalse(any(self.regle_posee().values()))
        self.assertEqual(epreuve(avant, git(self.d, "rev-parse", "HEAD")), "nulle")

    @unittest.skipUnless(ASSEMBLE, "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_le_repere_d_avant_tient_apres_la_mise_a_jour(self):
        avant = git(self.d, "rev-parse", "HEAD")
        r0 = fonds.pour(self.d, MOTS)
        self.assertTrue(r0["passages"])
        repere = r0["passages"][0]["repere"]
        ops, _ = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        self.assertTrue(all(self.regle_posee().values()), self.regle_posee())        # Claude et Codex : la règle arrive
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(self.d, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "mise à jour")
        self.assertEqual(epreuve(avant, git(self.d, "rev-parse", "HEAD")), "valable")
        x = fonds.rouvrir(self.d, repere)                                          # sans réparation
        self.assertTrue(x["trouve"])
        self.assertFalse(x["change"])
        r1 = fonds.pour(self.d, MOTS)
        self.assertEqual([(p["repere"], p["auteur"], p["etat"]) for p in r1["passages"]],
                         [(p["repere"], p["auteur"], p["etat"]) for p in r0["passages"]])
        self.assertEqual(fonds.collections(self.d, "pro"), [(self.d / PRO).resolve()])


if __name__ == "__main__":
    unittest.main()
