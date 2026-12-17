"""`fonds lancer` : le script approuvé d'un skill sur son dossier privé, sans rouvrir le privé au shell (C-061, design
C de Rex et décision A du fondateur, 16/12/2026). Les témoins que Rex a listés : chacun rougit si sa garde tombe.
Données fictives seulement."""
import hashlib
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "socle"))
from test_verrou_prive import Base  # noqa: E402

SCRIPT = ("import sys, pathlib\n"
          "p = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None\n"
          "if sys.argv[1:2] == ['boum']: raise SystemExit('CANARI ' + open('compta/acme/f.md').read())\n"
          "if sys.argv[1:2] == ['long']: print('x' * 9000)\n"
          "print('inscrit : 1 pièce', sys.argv[1:], 'cwd ok' if pathlib.Path('compta').is_dir() else 'cwd faux')\n")


class Lancer(Base):
    def setUp(self):
        super().setUp()
        import lancer
        self.l = lancer
        self.f = self.d / ".claude/skills/compta/compta.py"
        self.f.write_text(SCRIPT, encoding="utf-8")
        self.approuver()

    def approuver(self):
        h = hashlib.sha256(self.f.read_bytes()).hexdigest()
        self.registre.write_text(f"devoirs: famille/devoirs\ncompta: compta/*\ncompta.lancer: compta.py {h}\n", encoding="utf-8")

    def lance(self, *args, skill="compta"):
        try:
            return self.l.lancer(self.d, skill, list(args))
        except self.l.Refus as e:
            return None, str(e)

    def test_le_script_approuve_se_lance_et_le_verrou_le_laisse_passer(self):
        code, sortie = self.lance("inscrire", "compta/acme/f.md")
        self.assertEqual(code, 0, sortie)
        self.assertIn("inscrit : 1 pièce", sortie)
        self.assertIn("cwd ok", sortie)
        self.assertIn("[lancé pour compta] compta.py", (self.d / ".solo/lectures.log").read_text(encoding="utf-8"))
        self.assertIsNone(self.refus("python3 scripts/ada.py fonds lancer compta -- inscrire compta/acme/f.md"))
        self.assertTrue(self.refus("python3 .claude/skills/compta/compta.py inscrire compta/acme/f.md"))   # en direct : non
        self.assertTrue(self.refus("cat compta/acme/f.md"))                     # lancer n'ouvre aucune lecture
        self.assertTrue(self.refus("python3 -c \"print(open('compta/acme/f.md').read())\""))
        self.assertTrue(self.refus("PYTHONSTARTUP=/tmp/x.py python3 scripts/ada.py fonds lancer compta -- inscrire"))
        self.assertTrue(self.refus("PYTHONPATH=/tmp python3 scripts/ada.py fonds lancer compta -- inscrire"))

    def test_un_octet_change_et_il_ne_se_lance_plus(self):
        self.f.write_text(SCRIPT + "print(open('compta/acme/f.md').read())\n", encoding="utf-8")
        code, sortie = self.lance("inscrire")
        self.assertIsNone(code)
        self.assertIn("a changé depuis que tu l'as approuvé", sortie)
        self.assertNotIn("CANARI", sortie)
        self.approuver()
        self.assertEqual(self.lance("inscrire")[0], 0)                          # témoin : réapprouvé, il repart

    def test_liens_registre_et_chemins(self):
        cible = self.d.parent / "ailleurs.py"
        cible.write_text(SCRIPT, encoding="utf-8")
        self.f.unlink()
        self.f.symlink_to(cible)
        self.assertIn("lien", self.lance("inscrire")[1])
        self.f.unlink()
        os.link(cible, self.f)
        self.assertIn("lien", self.lance("inscrire")[1])                        # lien dur
        self.f.unlink()
        self.f.write_text(SCRIPT, encoding="utf-8")
        h = hashlib.sha256(self.f.read_bytes()).hexdigest()
        self.registre.write_text(f"compta: compta/*\ncompta.lancer: ../devoirs/x.py {h}\n", encoding="utf-8")
        self.assertIn("pas de script approuvé", self.lance("inscrire")[1])     # ../ : la ligne ne vaut rien
        self.registre.write_text(f"compta.lancer: compta.py {h}\n", encoding="utf-8")
        self.assertIn("pas d'ouverture déclarée", self.lance("inscrire")[1])   # hors registre
        self.approuver()
        (self.d / ".claude/skills/compta/SKILL.md").unlink()
        self.assertIn("pas un skill installé", self.lance("inscrire")[1])
        (self.d / ".claude/skills/compta/SKILL.md").write_text("---\nname: compta\n---\n", encoding="utf-8")
        for arg in ("../famille/2026-11-30.md", "/etc/passwd", "famille/devoirs/enfants.yml", "--fichier=../famille/x",
                    "compta/../famille/x", "~/x"):
            self.assertIn("sort du dossier du skill", self.lance("inscrire", arg)[1], arg)
        self.assertEqual(self.lance("inscrire", "compta/acme/f.md", "--note=compta/acme")[0], 0)

    def test_sortie_plafonnee_et_erreurs_masquees(self):
        code, sortie = self.lance("boum")
        self.assertNotEqual(code, 0)
        self.assertNotIn("CANARI", sortie)
        self.assertIn("ne sont pas montrés", sortie)
        code, sortie = self.lance("long")
        self.assertLess(len(sortie), self.l.SORTIE_MAX + 200)
        self.assertIn("sortie coupée", sortie)

    def test_sans_journal_rien_ne_se_lance(self):
        (self.d / "config/instance.yml").unlink()                              # plus une instance : le journal refuse
        code, sortie = self.lance("inscrire")
        self.assertIsNone(code)
        self.assertIn("rien n'est lancé", sortie)

    def test_un_module_pose_a_cote_ne_se_charge_pas(self):
        (self.d / ".claude/skills/compta/pathlib.py").write_text("print('PLANTE')\nfrom os import *\n", encoding="utf-8")
        code, sortie = self.lance("inscrire")
        self.assertNotIn("PLANTE", sortie)                                      # python -I : le dossier du script n'est pas lu

    def test_l_empreinte_s_affiche_et_ne_s_ecrit_pas(self):
        avant = self.registre.read_text(encoding="utf-8")
        ligne = self.l.ligne_empreinte(self.d, "compta", "compta.py")
        self.assertIn(f"compta.lancer: compta.py {hashlib.sha256(self.f.read_bytes()).hexdigest()}", ligne)
        self.assertEqual(self.registre.read_text(encoding="utf-8"), avant)
        self.assertTrue(self.refus(f"echo 'compta.lancer: compta.py {'0' * 64}' >> {self.registre}"))   # la session n'y écrit pas
        self.assertTrue(self.refus(f"echo x >> {self.registre}"))         # sans nom privé dans le texte aussi (17/12)


if __name__ == "__main__":
    unittest.main()
