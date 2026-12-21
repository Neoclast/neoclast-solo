"""Lot 2 de la boussole, T2 (28/11/2026) : « ça me ressemble, garde-le », après n'importe quelle action. Le texte se
garde mot pour mot ; rien n'est relevé sans ce geste ; les deux lois de style ne bougent jamais sans son accord."""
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

TEXTE = "Je relie des livres comme on répare une maison : lentement, et pour longtemps.\n\nC'est ça, mon atelier."


class Style(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        self.ex = self.d / "10-lou/plume/exemples"
        self.lois = {m: (self.d / f"10-lou/plume/{f}").read_bytes() for m, f in (("ecrit", "ton-de-voix.md"), ("oral", "expression-orale.md"))}
        (self.d / "texte.md").write_text(TEXTE, encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, "socle/style.py", *args, "--date", "2026-11-30"], cwd=self.d, capture_output=True, text=True, env=e)

    def garder(self, *extra, mode="oral", origine="boussole", sujet="mon atelier"):
        return self.jouer("garder", "--texte", "texte.md", "--mode", mode, "--origine", origine, "--sujet", sujet, *extra)

    def exemples(self):
        return sorted(p.name for p in self.ex.glob("*.md") if p.name != "README.md") if self.ex.is_dir() else []

    def test_un_texte_garde_l_est_mot_pour_mot_et_rien_d_autre_ne_bouge(self):
        avant = self.exemples()
        r = self.garder()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        neufs = sorted(set(self.exemples()) - set(avant))
        self.assertEqual(neufs, ["2026-11-30-boussole-oral-mon-atelier.md"])
        corps = (self.ex / neufs[0]).read_text(encoding="utf-8")
        self.assertIn(TEXTE, corps)                                                 # mot pour mot, retours à la ligne compris
        self.assertIn("plume/expression-orale.md", corps)                           # l'oral nourrit la loi de l'oral
        self.assertIn("greffier propose la règle", r.stdout)
        for m, f in (("ecrit", "ton-de-voix.md"), ("oral", "expression-orale.md")):  # les deux lois : intactes, octet pour octet
            self.assertEqual((self.d / f"10-lou/plume/{f}").read_bytes(), self.lois[m])
        liste = self.jouer()
        self.assertIn("2026-11-30-boussole-oral-mon-atelier.md · oral · boussole", liste.stdout)

    def test_temoin_sans_le_geste_rien_n_est_releve(self):
        self.jouer()                                                                # lister ne garde rien
        self.assertEqual(self.exemples(), [])

    def test_refus(self):
        for args, raison in ((dict(mode="chante"), "--mode"), (dict(origine="hasard"), "--origine"), (dict(sujet="!!"), "--sujet")):
            r = self.garder(**args)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(raison, r.stdout)
        (self.d / "texte.md").write_text("  \n", encoding="utf-8")
        self.assertIn("vide", self.garder().stdout)
        self.assertEqual(self.exemples(), [])                                       # aucun refus n'a écrit

    def test_le_meme_texte_ne_se_garde_pas_deux_fois(self):
        self.assertEqual(self.garder().returncode, 0)
        r = self.garder(mode="ecrit", origine="message", sujet="autre sujet")
        self.assertEqual(r.returncode, 1)
        self.assertIn("déjà gardé", r.stdout)
        self.assertEqual(len(self.exemples()), 1)

    def test_le_dossier_des_exemples_ne_sort_pas_de_l_instance(self):
        import shutil
        dehors = Path(self.t.name) / "dehors"
        dehors.mkdir()
        shutil.rmtree(self.ex, ignore_errors=True)
        self.ex.symlink_to(dehors)
        r = self.garder()
        self.assertEqual(r.returncode, 1)
        self.assertIn("sort de l'instance", r.stdout)
        self.assertEqual(list(dehors.iterdir()), [])

    def test_le_geste_est_dit_aux_deux_harnais_et_lu_par_ceux_qui_ecrivent(self):
        def bloc(f):
            t = (ROOT / "templates" / f).read_text(encoding="utf-8")
            return t[t.index("- **« Ça me ressemble, garde-le »**"):].split("\n- **", 1)[0]
        self.assertEqual(bloc("CLAUDE.md"), bloc("AGENTS.md"))
        self.assertIn("style garder", bloc("CLAUDE.md"))
        for f in (".claude/agents/plume.md", ".claude/agents/buzz.md", ".claude/skills/pitch/SKILL.md", ".claude/agents/greffier.md"):
            self.assertIn("ça me ressemble", (ROOT / f).read_text(encoding="utf-8").lower(), f)
        self.assertIn("expression-orale.md", (ROOT / ".claude/skills/pitch/SKILL.md").read_text(encoding="utf-8"))


    def test_une_reponse_deja_gardee_par_formation_ne_se_garde_pas_deux_fois(self):
        """Sécurisation L10 : /training et `style garder` écrivent au même endroit ; le doublon se voit des deux côtés."""
        self.ex.mkdir(parents=True, exist_ok=True)
        (self.ex / "2026-11-29-formation-oral-reliure-R1.md").write_text(
            "---\ntype: exemple\norigine: formation\nmode: oral\n---\n# Réponse de formation gardée\n\n"
            f"**La question** (x) : y\n\n**Sa réponse** (80/100) :\n\n{TEXTE}\n", encoding="utf-8")
        r = self.garder(origine="formation")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("déjà gardé", r.stdout)
        (self.d / "texte.md").write_text("Un autre texte, bien à moi.", encoding="utf-8")
        self.assertEqual(self.garder(origine="formation").returncode, 0)            # témoin : un texte neuf passe
        self.assertIn("déjà gardé", self.garder(origine="post").stdout)             # et lui, par son empreinte

    def test_un_texte_pris_dans_un_dossier_cache_est_refuse(self):
        """L17 : `--texte` ne recopie ni un fichier d'un dossier caché (~/.ssh…) ni un document de plus de 50 Ko."""
        cache = self.d / ".secret"
        cache.mkdir()
        (cache / "cle.md").write_text("ne pas garder", encoding="utf-8")
        r = self.jouer("garder", "--texte", ".secret/cle.md", "--mode", "ecrit", "--origine", "autre", "--sujet", "cle")
        self.assertIn("dossier caché", r.stdout)
        (self.d / "texte.md").write_text("x" * 50_001, encoding="utf-8")
        self.assertIn("50 Ko au plus", self.garder().stdout)
        self.assertEqual(self.exemples(), [])


if __name__ == "__main__":
    unittest.main()
