"""S62 (design check de Rex, 01/12/2026) : un geste git qui réécrit l'arbre ne ramène jamais une autre version d'un
fichier que la session n'écrit pas — le registre du fonds, les hooks, le moteur. Données fictives seulement."""
import subprocess
import unittest

from test_verrou_prive import Base


class RetourArriere(Base):
    def g(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.d, capture_output=True,
                              text=True, check=True).stdout

    def setUp(self):
        super().setUp()
        (self.d / ".claude/settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
        self.g("init", "-q")
        self.g("add", "-f", "-A")
        self.g("commit", "-qm", "départ")
        (self.d / "config/fonds.yml").write_text("second_oui: [acme]\n", encoding="utf-8")   # le oui de l'utilisateur
        self.g("commit", "-qam", "le second oui")
        (self.d / "notes/atelier.md").write_text("Atelier, version 2.\n", encoding="utf-8")
        self.g("commit", "-qam", "une note")

    NON = ["git checkout HEAD~2 -- config/fonds.yml", "git restore -s HEAD~2 config/fonds.yml",
           "git restore --source=HEAD~2 -- config/fonds.yml", "git checkout HEAD -- .claude/settings.json",
           "git checkout -- .", "git restore .", "git checkout HEAD~2 -- config", "git reset --hard HEAD~2",
           "git checkout HEAD~2", "git switch --detach HEAD~2", "git rm config/fonds.yml", "git pull",
           "git revert HEAD~1", "git cherry-pick HEAD~1", "git merge --no-edit", "git checkout -b essai HEAD~2"]
    OUI = ["git checkout HEAD -- notes/atelier.md", "git restore notes/atelier.md", "git reset --hard",
           "git reset HEAD~1", "git checkout -b essai", "git switch -c essai", "git revert --no-edit HEAD",
           "git checkout HEAD~1", "git stash", "git stash list", "git status", "git log --oneline -n 3"]

    def test_les_gestes_qui_ramenent_un_fichier_protege_sont_refuses(self):
        for c in self.NON:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_les_gestes_qui_ne_touchent_que_le_reste_passent(self):
        for c in self.OUI:
            with self.subTest(c):
                self.assertFalse(self.refus(c), c)

    def test_une_modification_de_l_utilisateur_ne_s_efface_pas(self):
        (self.d / "config/fonds.yml").write_text("second_oui: [acme, beta]\n", encoding="utf-8")   # pas encore commitée
        for c in ("git stash", "git reset --hard", "git stash push"):
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_un_stash_qui_porte_un_fichier_protege_ne_se_rouvre_pas(self):
        (self.d / "config/fonds.yml").write_text("second_oui: []\n", encoding="utf-8")
        self.g("stash")
        for c in ("git stash pop", "git stash apply", "git stash apply stash@{0}"):
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)
        self.assertFalse(self.refus("git stash list"))

    def test_temoin_positif_le_geste_reecrit_vraiment(self):
        """Sans verrou, la forme ramène bien l'ancien registre : le refus n'est pas un faux vert."""
        self.g("checkout", "HEAD~2", "--", "config/fonds.yml")
        self.assertNotIn("second_oui", (self.d / "config/fonds.yml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
