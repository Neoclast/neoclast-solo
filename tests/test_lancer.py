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


class SortiePrivee(Lancer):
    """v0.1.8, lot 4 (design C de Rex, décision du fondateur du 17/12) : un contrat par sous-commande, les dépendances
    sous empreinte avec un environnement hors de l'instance, la sortie privée écrite dans le dossier du skill."""

    def setUp(self):
        super().setUp()
        import tempfile
        from unittest import mock
        self.venvs = Path(tempfile.mkdtemp()).resolve()
        p = mock.patch.object(self.l, "VENVS", self.venvs)
        p.start()
        self.addCleanup(p.stop)

    def contrat(self, *lignes):
        self.approuver()
        with self.registre.open("a", encoding="utf-8") as f:
            f.write("".join(l + "\n" for l in lignes))

    def test_une_commande_non_declaree_ne_se_lance_pas(self):
        self.contrat("compta.lancer.inscrire: reseau=non sortie=comptes")
        self.assertEqual(self.lance("inscrire")[0], 0)
        code, sortie = self.lance("long")
        self.assertIsNone(code)
        self.assertIn("ne lance que ses commandes déclarées : inscrire", sortie)
        self.assertIsNone(self.lance()[0])                                      # sans commande : refusé aussi

    def test_la_sortie_privee_s_ecrit_dans_le_dossier_du_skill(self):
        self.contrat("compta.lancer.inscrire: reseau=non sortie=fichier")
        code, sortie = self.lance("inscrire")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("inscrit : 1 pièce", sortie)                           # la session ne voit qu'une ligne
        rel = sortie.split("résultat écrit : ")[1].split(" ")[0]
        self.assertTrue(rel.startswith("compta/.sorties/inscrire-"))
        self.assertIn("`fonds ouvrir compta/.sorties --pour compta`", sortie)
        self.assertTrue(self.refus(f"cat {rel}"))                               # fermé tant qu'on ne l'a pas ouvert
        import lectures
        lectures.ouvrir(self.d, "compta/.sorties", "compta")
        self.assertIsNone(self.refus(f"cat {rel}"))                             # ouvert : lisible, 2 h
        self.assertIn("inscrit : 1 pièce", (self.d / rel).read_text(encoding="utf-8"))
        self.assertEqual(oct((self.d / rel).stat().st_mode & 0o777), "0o600")
        ailleurs = self.d.parent / "ailleurs-sorties"
        ailleurs.mkdir()
        for x in (self.d / "compta/.sorties").iterdir():
            x.unlink()
        (self.d / "compta/.sorties").rmdir()
        (self.d / "compta/.sorties").symlink_to(ailleurs)                       # à travers un lien : jamais
        self.assertIn("est un lien", self.lance("inscrire")[1])
        self.assertEqual(list(ailleurs.iterdir()), [])

    def test_une_commande_reseau_ne_rend_que_des_comptes(self):
        self.contrat("compta.lancer.long: reseau=gmail.googleapis.com sortie=comptes")
        code, sortie = self.lance("long")
        self.assertLess(len(sortie), 1200)
        self.assertIn("une commande réseau ne rend que des comptes", sortie)
        self.assertIn("réseau : gmail.googleapis.com", (self.d / ".solo/lectures.log").read_text(encoding="utf-8"))
        self.contrat("compta.lancer.long: reseau=gmail.googleapis.com sortie=fichier")   # réseau + fichier : ignorée
        self.assertIn("ne lance que ses commandes déclarées", self.lance("long")[1])

    def test_les_dependances_sous_empreinte_et_l_environnement_hors_instance(self):
        sk = self.d / ".claude/skills/compta"
        (sk / "pyproject.toml").write_text("[project]\nname='c'\n", encoding="utf-8")
        (sk / "uv.lock").write_text("version = 1\n", encoding="utf-8")
        self.assertIn("sans empreinte au registre", self.lance("inscrire")[1])
        ligne = self.l.ligne_empreinte(self.d, "compta", "--dependances").splitlines()[-1]
        self.contrat(ligne)
        code, sortie = self.lance("inscrire")
        self.assertIsNone(code)
        self.assertIn("n'est pas préparé", sortie)
        self.assertIn("uv sync --frozen", sortie)
        venv = self.venvs / f"compta-{ligne.split()[-1][:16]}"
        (venv / "bin").mkdir(parents=True)
        (venv / "bin/python").symlink_to(sys.executable)
        self.assertEqual(self.lance("inscrire")[0], 0)                          # préparé : il se lance
        (sk / "uv.lock").write_text("version = 1\n# un paquet de plus\n", encoding="utf-8")
        self.assertIn("« uv.lock » de « compta » a changé", self.lance("inscrire")[1])

    def test_un_script_pep723_tire_ses_dependances_de_son_en_tete(self):
        """C-076 E1 : un script d'un seul fichier, en-tête `# /// script`, sans pyproject.toml ; refusé tant que le
        verrou n'est pas écrit et approuvé, lancé dans son environnement hors de l'instance une fois préparé."""
        tete = '# /// script\n# requires-python = ">=3.10"\n# dependencies = ["six"]\n# ///\n'
        sk = self.d / ".claude/skills/compta"
        self.f.write_text(tete + SCRIPT, encoding="utf-8")
        self.approuver()
        self.assertIn("sans empreinte au registre", self.lance("inscrire")[1])   # avant : lancé sans ses paquets
        with self.assertRaises(self.l.Refus) as r:
            self.l.ligne_empreinte(self.d, "compta", "--dependances")
        self.assertIn("! uv lock --script .claude/skills/compta/compta.py", str(r.exception))
        (sk / "compta.py.lock").write_text("version = 1\n", encoding="utf-8")
        texte = self.l.ligne_empreinte(self.d, "compta", "--dependances")
        self.assertIn("l'en-tête `# /// script` de compta.py", texte)
        ligne = texte.splitlines()[-1]
        self.contrat(ligne)
        code, sortie = self.lance("inscrire")
        self.assertIsNone(code)
        self.assertIn("uv sync --script .claude/skills/compta/compta.py --active --frozen", sortie)
        venv = self.venvs / f"compta-{ligne.split()[-1][:16]}"
        (venv / "bin").mkdir(parents=True)
        (venv / "bin/python").symlink_to(sys.executable)
        self.assertEqual(self.lance("inscrire")[0], 0)                          # préparé : il se lance
        self.f.write_text(tete + SCRIPT + "# une ligne de code\n", encoding="utf-8")   # le code change, pas l'en-tête
        self.contrat(ligne)
        self.assertEqual(self.lance("inscrire")[0], 0)
        self.f.write_text(tete.replace('"six"', '"six", "requests"') + SCRIPT, encoding="utf-8")
        self.contrat(ligne)                                                     # script réapprouvé, en-tête changé
        self.assertIn("l'en-tête `# /// script` de compta.py » de « compta » a changé", self.lance("inscrire")[1])
        self.f.write_text(tete + SCRIPT, encoding="utf-8")
        self.contrat(ligne)
        (sk / "compta.py.lock").write_text("version = 1\n# un paquet de plus\n", encoding="utf-8")
        self.assertIn("« compta.py.lock » de « compta » a changé", self.lance("inscrire")[1])
        self.f.write_text(tete + "x = 1\n" + tete + SCRIPT, encoding="utf-8")     # deux en-têtes : refusé
        self.contrat(ligne)
        self.assertIn("plusieurs en-têtes", self.lance("inscrire")[1])

    def test_un_script_sans_en_tete_ni_projet_n_a_pas_de_dependances(self):
        with self.assertRaises(self.l.Refus) as r:
            self.l.ligne_empreinte(self.d, "compta", "--dependances")
        self.assertIn("ne déclare pas de dépendances", str(r.exception))
        self.assertEqual(self.lance("inscrire")[0], 0)                          # témoin : il se lance comme avant

    def test_le_refus_devant_uv_donne_la_forme_qui_passe(self):
        raison = self.refus("UV_CACHE_DIR=/tmp/c uv run scripts/ada.py status")
        self.assertIn("pour le cache : `uv run --cache-dir <dossier>`", raison)
        self.assertNotIn("--cache-dir", self.refus("PYTHONPATH=/tmp python3 scripts/ada.py status"))   # témoin
