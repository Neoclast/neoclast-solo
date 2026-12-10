"""Les garde-fous de l'installation (séance d'essai du 04/12/2026, lot 1 du canevas, point 6).

- les réponses passent par l'entrée standard : aucun fichier (avec ses adresses) ne reste dans le dossier du moteur ;
- un fichier de réponses rangé dans le moteur est refusé, rien n'est écrit (témoin : le même fichier hors du moteur passe) ;
- `/installer` porte les deux règles de conduite : le moteur ne se modifie pas pendant une installation, et aucune
  capacité n'est annoncée sans avoir été essayée. Ces deux-là ne se prouvent qu'au rejeu : ce test n'épingle que la règle."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import test_init  # noqa: E402

INIT = ROOT / "socle/init.py"
INSTALLER = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")


def lancer(cible: Path, source: str, entree: str | None = None):
    return subprocess.run([sys.executable, str(INIT), str(cible), "--reponses", source],
                          input=entree, capture_output=True, text=True)


class Reponses(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        self.texte = yaml.safe_dump(test_init.REP, allow_unicode=True)

    def tearDown(self):
        self.t.cleanup()

    def test_les_reponses_passent_par_l_entree_standard(self):
        r = lancer(self.d, "-", self.texte)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.d / "00-boussole/reponses-installation.yml").is_file())   # la copie gardée par l'instance

    def test_un_fichier_dans_le_moteur_est_refuse_et_rien_n_est_ecrit(self):
        f = ROOT / ".reponses-essai-garde.yml"
        f.write_text(self.texte, encoding="utf-8")
        try:
            r = lancer(self.d, str(f))
        finally:
            f.unlink()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("dossier du moteur", r.stderr)
        self.assertIn("--reponses -", r.stderr)
        self.assertFalse(self.d.exists())

    def test_temoin_le_meme_fichier_hors_du_moteur_passe(self):
        f = Path(self.t.name) / "r.yml"
        f.write_text(self.texte, encoding="utf-8")
        r = lancer(self.d, str(f))
        self.assertEqual(r.returncode, 0, r.stderr)


class Regles(unittest.TestCase):
    def test_l_installation_passe_les_reponses_sans_fichier(self):
        self.assertIn("--reponses -", INSTALLER)
        self.assertNotIn("dans le dossier de travail du moteur", INSTALLER)

    def test_les_deux_regles_de_conduite_sont_ecrites(self):
        for repere in ("Le moteur ne se modifie pas pendant une installation", "/contribute",
                       "Aucune capacité annoncée sans avoir été essayée", "pas encore essayé"):
            self.assertIn(repere, INSTALLER, repere)

    def test_les_relances_de_la_seance_du_05_12(self):
        """La veille, ce qu'on lui impose, qui crée ; proposer n'est pas « une capacité jamais essayée »."""
        for repere in ("**sa veille**", "**ce qu'on lui impose**", "**qui crée**", "garde le numéro de sa question",
                       "Proposer, rédiger, mettre en forme à partir de ce qu'il donne n'en fait pas partie"):
            self.assertIn(repere, INSTALLER, repere)

    def test_chaque_question_dans_son_cadre_et_une_seule_chose_d_abord(self):
        for repere in ("Chaque question dans son", "n'apparaissent **qu'une fois**", "ni second bloc de choix, ni légende",
                       "une seule question par cadre", "trois au plus", "la liste vit **dans le cadre**", "une dernière fois à la fin", "une seule chose d'abord"):
            self.assertIn(repere, INSTALLER, repere)
        self.assertIn("le cadre de chaque question en tient lieu", (ROOT / "AGENTS.md").read_text(encoding="utf-8"))


class Canaux(unittest.TestCase):
    """Google for Jobs (demande du 04/12) : un site consulté le vendredi ; ses alertes mail, jamais essayées,
    ne sont pas au catalogue (rien n'est promis qui n'a pas été essayé)."""

    def test_google_for_jobs_se_choisit_comme_site(self):
        import init
        _, _, canaux = init.bloc_jobs({"jobs": {"canaux": ["googlejobs-site"]}})
        self.assertEqual(len(canaux), 1)
        self.assertIn("Google for Jobs", str(canaux[0]))
        self.assertIn("Google for Jobs", INSTALLER)
        self.assertIn("pas encore mesuré", (ROOT / ".claude/agents/radar.md").read_text(encoding="utf-8"))

    def test_temoin_ses_alertes_mail_ne_sont_pas_au_catalogue(self):
        import init
        with self.assertRaises(init.Refus):
            init.bloc_jobs({"jobs": {"canaux": ["googlejobs-alertes"]}})


if __name__ == "__main__":
    unittest.main()
