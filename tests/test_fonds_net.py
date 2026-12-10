"""Vague du lot B (01/12/2026), S35 et S52 : une seule règle d'ancre, une seule définition de chaque petite règle de
texte du fonds, et plus d'import circulaire `fonds_suivi` → `fonds`. Données fictives seulement."""
import ast
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOCLE = ROOT / "socle"
sys.path.insert(0, str(SOCLE))
import frontmatter  # noqa: E402
import fonds_net  # noqa: E402

AIDES = {"_net", "_champ", "_nom", "_cache", "_plat"}


class UneSeuleRegle(unittest.TestCase):
    def test_aucun_module_du_fonds_ne_redefinit_une_aide(self):
        for f in sorted(SOCLE.glob("fonds*.py")):
            if f.name == "fonds_net.py":
                continue
            noms = {n.name for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef)}
            with self.subTest(f.name):
                self.assertEqual(noms & AIDES, set(), "importer de fonds_net, pas recopier")

    def test_le_suivi_n_a_pas_sa_propre_ancre(self):
        """S35 : `fonds_suivi.ancre` était une 2ᵉ règle (sans troncature à 60 ni repli) — L7 récidivait."""
        texte = (SOCLE / "fonds_suivi.py").read_text(encoding="utf-8")
        self.assertNotIn("def ancre(", texte)
        self.assertIn("frontmatter.ancre(", texte)

    def test_le_suivi_s_importe_sans_le_fonds(self):
        code = ("import sys; sys.path.insert(0, %r); import fonds_suivi; "
                "print('fonds' in sys.modules)") % str(SOCLE)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "False", r.stderr[-400:])

    def test_fonds_net_n_importe_aucun_module_du_fonds(self):
        arbre = ast.parse((SOCLE / "fonds_net.py").read_text(encoding="utf-8"))
        mods = {a.name for n in ast.walk(arbre) if isinstance(n, ast.Import) for a in n.names} | \
               {n.module for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom)}
        self.assertFalse({m for m in mods if m and m.startswith("fonds")}, mods)


class DeuxSens(unittest.TestCase):
    def test_net_retire_controle_et_format(self):
        self.assertEqual(fonds_net.net("a\x1b[31mb‮c\nd"), "a[31mbcd")
        self.assertEqual(fonds_net.net("a\nb\tc\r", lignes=True), "a\nb\tc")

    def test_une_ligne_resserre(self):
        self.assertEqual(fonds_net.une_ligne("Comité\n  de\tpilotage\x00"), "Comité de pilotage")

    def test_l_ancre_d_un_long_identifiant_est_celle_du_socle(self):
        ident = "act-" + "relance-atelier-reliure-" * 4
        self.assertEqual(frontmatter.ancre(ident), frontmatter.ancre(ident)[:60])
        self.assertLessEqual(len(frontmatter.ancre(ident)), 60)


if __name__ == "__main__":
    unittest.main()
