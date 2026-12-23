"""`enregistrer.py` (28/11/2026) : le travail des commandes enregistré dans git par `done`, seulement les dossiers de la
commande ; jamais une pièce personnelle ; le soir montre et enregistre le reste sur l'accord ; rien n'est effacé."""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import enregistrer  # noqa: E402


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout


class Enregistrer(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = d = Path(self.t.name).resolve() / "instance"
        for f in ("config/instance.yml", "demandes/a.md", "70-organisations/b.md", "ressources/notes.md", "journal/x.md"):
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_text("v1\n", encoding="utf-8")
        (d / "config/instance.yml").write_text("assistant: ada\ncli: ada\nprotagoniste:\n  prenom: Lou\n", encoding="utf-8")
        git(d, "init", "-q")
        git(d, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(d, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "départ")
        git(d, "config", "user.name", "t")
        git(d, "config", "user.email", "t@t")

    def tearDown(self):
        self.t.cleanup()

    def ecrire(self, f, texte="neuf\n"):
        (self.d / f).parent.mkdir(parents=True, exist_ok=True)
        (self.d / f).write_text(texte, encoding="utf-8")

    def suivis(self):
        return set(git(self.d, "ls-files").split())

    # — les pièces personnelles ————————————————————————————————————————————————————————————
    def test_noms_sensibles(self):
        for oui in ("ressources/Passeport Lou.pdf", "ressources/carte-d'identité_recto.jpg", "papiers/RIB_2026.pdf",
                    "ressources/Titre de séjour.png", "x/permis-de-conduire.pdf", "Pièces d'identité/scan.png",
                    "ressources/attestation carte vitale.pdf", "admin/Avis d'imposition 2025.pdf"):
            self.assertTrue(enregistrer.sensible(oui), oui)
        for non in ("demandes/contribution.md", "70-organisations/ribambelle.md", "journal/permission.md",
                    "ressources/cartes-de-visite.md", "notes/identite-visuelle.md"):
            self.assertFalse(enregistrer.sensible(non), non)

    def test_ubuntu_neuf_sans_identite_git_le_travail_s_enregistre(self):
        vierge = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        with mock.patch.dict(os.environ, vierge):
            enregistrer.enregistrer(self.d, "x", ["demandes"])
            self.assertEqual(git(self.d, "config", "user.email").strip(), "t@t")          # témoin : la sienne reste
            git(self.d, "config", "--unset", "user.email")
            git(self.d, "config", "--unset", "user.name")
            git(self.d, "config", "user.useConfigOnly", "true")                          # comme une machine sans nom d'hôte
            self.ecrire("demandes/nouvelle.md")
            faits, _, note = enregistrer.enregistrer(self.d, "essai", ["demandes"])
            self.assertEqual((faits, note), (["demandes/nouvelle.md"], ""))
            self.assertEqual(git(self.d, "log", "-1", "--format=%an %ae").strip(), "Lou solo@localhost")

    # — done : seulement les dossiers de la commande ——————————————————————————————————————————
    def test_done_enregistre_les_dossiers_de_la_commande_seulement(self):
        self.ecrire("demandes/nouvelle.md")
        self.ecrire("demandes/a.md", "v2\n")
        self.ecrire("70-organisations/autre.md")                 # dossier d'un autre module : il attend
        self.ecrire("journal/commandes.md")
        ligne = enregistrer.apres_commande(self.d, "demandes")
        self.assertIn("3 fichier(s) de ce travail", ligne)
        self.assertIn("demandes/nouvelle.md", self.suivis())
        self.assertEqual(enregistrer.en_attente(self.d), ["70-organisations/autre.md"])
        self.assertIn("/demandes", git(self.d, "log", "-1", "--format=%s"))

    def test_jamais_une_piece_personnelle(self):
        self.ecrire("demandes/Passeport Lou.pdf", "scan")        # exclue par le .gitignore posé au passage
        self.ecrire("demandes/scan CNI recto.png", "scan")       # nom qui échappe aux motifs : la garde du code la retient
        self.ecrire("demandes/c.md")
        ligne = enregistrer.apres_commande(self.d, "demandes")
        self.assertIn("🔒 laissé hors de git (pièce personnelle) : demandes/scan CNI recto.png", ligne)
        self.assertNotIn("demandes/Passeport Lou.pdf", self.suivis())
        self.assertNotIn("demandes/scan CNI recto.png", self.suivis())
        self.assertIn("demandes/c.md", self.suivis())

    def test_gitignore_pose_dans_une_instance_existante(self):
        self.ecrire("demandes/c.md")
        enregistrer.apres_commande(self.d, "demandes")
        self.assertIn("enregistrer.py", (self.d / ".gitignore").read_text(encoding="utf-8"))
        self.assertIn(".gitignore", self.suivis())
        self.ecrire("ressources/Carte Identité Lou.jpg", "scan")    # même « tout commiter » à la main ne la prend plus
        git(self.d, "add", "-A")
        self.assertNotIn("ressources/Carte Identité Lou.jpg", git(self.d, "diff", "--cached", "--name-only"))

    def test_ne_prend_jamais_ce_qui_est_prepare_ailleurs(self):
        self.ecrire("70-organisations/prepare.md")
        git(self.d, "add", "70-organisations/prepare.md")       # préparé par l'utilisateur pour son propre commit
        self.ecrire("demandes/c.md")
        enregistrer.apres_commande(self.d, "demandes")
        self.assertNotIn("70-organisations/prepare.md", git(self.d, "show", "--name-only", "--format=", "HEAD"))
        self.assertIn("70-organisations/prepare.md", git(self.d, "diff", "--cached", "--name-only"))

    def test_rien_n_est_efface(self):
        self.ecrire("demandes/c.md")
        enregistrer.apres_commande(self.d, "demandes")
        self.assertTrue((self.d / "demandes/c.md").is_file())
        self.assertTrue((self.d / "70-organisations/b.md").is_file())

    def test_hors_depot_rien(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(enregistrer.apres_commande(Path(t), "demandes"), "")

    def test_commande_inconnue_journal_seul(self):
        self.assertEqual(enregistrer.dossiers(self.d, "inconnue"), ["journal"])

    # — le soir : montrer, puis enregistrer sur l'accord ———————————————————————————————————————
    def test_soir_liste_puis_tout(self):
        self.ecrire("70-organisations/autre.md")
        self.ecrire("ressources/RIB_Lou.pdf", "scan")
        out = io.StringIO()
        with redirect_stdout(out):
            enregistrer.main(["--liste", "--racine", str(self.d)])
        self.assertIn("pas encore enregistré", out.getvalue())
        self.assertNotIn("70-organisations/autre.md", self.suivis())     # --liste n'enregistre rien
        with redirect_stdout(io.StringIO()):
            enregistrer.main(["--tout", "--racine", str(self.d)])
        self.assertIn("70-organisations/autre.md", self.suivis())
        self.assertNotIn("ressources/RIB_Lou.pdf", self.suivis())

    def test_deja_suivie_le_dit_sans_effacer(self):
        self.ecrire("ressources/passeport.pdf", "scan")
        git(self.d, "add", "-f", "ressources/passeport.pdf")
        git(self.d, "commit", "-q", "-m", "avant")
        out = io.StringIO()
        with redirect_stdout(out):
            enregistrer.main(["--liste", "--racine", str(self.d)])
        self.assertIn("git rm --cached", out.getvalue())
        self.assertIn("ressources/passeport.pdf", self.suivis())       # jamais retirée à sa place

    # — done branché ——————————————————————————————————————————————————————————————————————————
    def test_done_appelle_l_enregistrement(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            import importlib
            import done
            importlib.reload(done)
            with mock.patch.object(done, "_main", return_value=0), \
                 mock.patch("enregistrer.apres_commande", return_value="📦 témoin") as ap, redirect_stdout(io.StringIO()) as out:
                done.main(["demandes"])
        ap.assert_called_once()
        self.assertIn("📦 témoin", out.getvalue())


if __name__ == "__main__":
    unittest.main()
