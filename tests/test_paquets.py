"""Le contrat des modules extractibles en paquet (vague /securiser-epic du 20/11/2026) : un module marqué `paquet: true`
dans modules.yml n'importe que la bibliothèque standard, PyYAML, le socle minimal et les modules qu'il déclare
(`requiert`) ; il lit ses ressources par une seule constante ; il ne réécrit pas la lecture des fiches.
Un paquet, ce sont `socle/<m>.py` et ses fichiers frères `socle/<m>_*.py` (VS-2, 20/11 : video découpé) : chacun tient le
même contrat et peut importer ses frères, rien de plus."""
import ast
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOCLE_MINIMAL = {"instance", "tracking", "cles", "frontmatter"}      # ce qu'un paquet emporte avec lui
TIERS = {"yaml"}


def paquets() -> dict:
    t = yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))["modules"]
    return {m: d for m, d in t.items() if d.get("paquet")}


def fichiers(m: str, socle: Path = ROOT / "socle") -> list[Path]:
    """Le module et ses frères `<m>_*.py` : ce qu'on extrait ensemble."""
    return [socle / f"{m}.py"] + sorted(socle.glob(f"{m}_*.py"))


def du_paquet(m: str, d: dict, socle: Path = ROOT / "socle") -> list[Path]:
    """Le module, ses frères, et ceux d'un module fondu dans le paquet (`paquet_avec`, 10/12/2026 : le registre des
    comptes, `infra`, est devenu une partie d'`outils` ; ses fichiers gardent le même contrat)."""
    return fichiers(m, socle) + [f for x in d.get("paquet_avec") or [] for f in fichiers(x, socle)]


def imports(p: Path) -> set[str]:
    out = set()
    for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.add(n.module.split(".")[0])
    return out - {"__future__"}


def ecarts(p: Path, permis: set[str]) -> list[str]:
    out = [f"import {m} hors contrat" for m in sorted(imports(p) - set(sys.stdlib_module_names) - TIERS - SOCLE_MINIMAL - permis)]
    t = p.read_text(encoding="utf-8")
    if 'find("\\n---\\n", 4)' in t and p.name != "frontmatter.py":
        out.append("lecture de frontmatter réécrite : frontmatter.lire")
    chemins = [c for ligne in t.splitlines() if not ligne.startswith("RESSOURCES = ")
               for c in re.findall(r'ROOT / "templates[^"]*"', ligne)]
    if chemins:
        out.append(f"ressources en dur hors de RESSOURCES : {chemins}")
    return out


class ContratDesPaquets(unittest.TestCase):
    def test_outils_et_video_sont_marques(self):
        self.assertTrue({"outils", "video"} <= set(paquets()))

    def test_chaque_paquet_tient_son_contrat(self):
        for m, d in paquets().items():
            freres = {f.stem for f in du_paquet(m, d)}
            for f in du_paquet(m, d):
                with self.subTest(module=m, fichier=f.name):
                    self.assertEqual(ecarts(f, set(d.get("requiert") or []) | freres), [])

    def test_aucun_frere_n_appartient_a_un_autre_module(self):
        """`video_x.py` est un frère de video ; il ne doit pas être un module déclaré à part (sinon deux contrats)."""
        declares = set(yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))["modules"])
        for m in paquets():
            with self.subTest(module=m):
                self.assertEqual([f.stem for f in fichiers(m)[1:] if f.stem in declares], [])

    def test_le_registre_des_comptes_reste_sous_contrat(self):
        """Témoin : `infra` n'est plus un module ; sans `paquet_avec`, ses fichiers sortiraient du contrat sans bruit."""
        vus = {f.name for f in du_paquet("outils", paquets()["outils"])}
        self.assertTrue({"outils.py", "infra.py", "infra_scan.py"} <= vus, vus)
        self.assertNotIn("infra.py", {f.name for f in du_paquet("outils", {})})

    def test_temoin_un_frere_hors_contrat_est_vu(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            socle = Path(d)
            (socle / "x.py").write_text("import x_a\n", encoding="utf-8")
            (socle / "x_a.py").write_text("import x\nimport jobs\n", encoding="utf-8")
            vus = {f.name: ecarts(f, {f2.stem for f2 in fichiers("x", socle)}) for f in fichiers("x", socle)}
        self.assertEqual(vus, {"x.py": [], "x_a.py": ["import jobs hors contrat"]})

    def test_le_socle_minimal_ne_tire_rien_du_moteur(self):
        for m in SOCLE_MINIMAL:
            with self.subTest(module=m):
                self.assertEqual(ecarts(ROOT / "socle" / f"{m}.py", set()), [])

    def test_aucun_module_du_socle_ne_reecrit_la_lecture_des_fiches(self):
        refaits = [p.name for p in sorted((ROOT / "socle").glob("*.py"))
                   if p.name != "frontmatter.py" and 'find("\\n---\\n", 4)' in p.read_text(encoding="utf-8")]
        self.assertEqual(refaits, [])

    # Sécurisation du 28/11/2026 (S1) : la garde ci-dessus ne voyait qu'une écriture ; `split("---\n")` l'avait contournée
    # et coupait un cap sur un « --- » écrit par l'utilisateur. Tout découpage de frontmatter passe par
    # frontmatter.fin_du_bloc / lire / lire_brut. Inventaire figé de ce qui précède la garde : il ne fait que rétrécir.
    ANTERIEURS = {"perso.py": 1, "projets.py": 1, "scan.py": 1, "transmettre.py": 2, "hebdo.py": 1}
    DECOUPE = re.compile(r"""\.(?:split|find|index|partition|rpartition)\(\s*["'](?:\\n)?---""")

    def test_aucun_decoupage_de_frontmatter_hors_du_lecteur(self):
        vus = {p.name: n for p in sorted((ROOT / "socle").glob("*.py")) if p.name != "frontmatter.py"
               and (n := len(self.DECOUPE.findall(p.read_text(encoding="utf-8"))))}
        nouveaux = {f: n for f, n in vus.items() if n > self.ANTERIEURS.get(f, 0)}
        self.assertEqual(nouveaux, {}, "découpage de frontmatter réécrit : frontmatter.fin_du_bloc / lire_brut")

    def test_temoin_un_split_de_frontmatter_est_vu(self):
        for ligne in ('t.split("---\\n")', "t.find('\\n---', 3)", 't.split("---", 2)'):
            with self.subTest(ligne=ligne):
                self.assertTrue(self.DECOUPE.search(ligne))
        self.assertFalse(self.DECOUPE.search('frontmatter.fin_du_bloc(t, nom)'))

    def test_temoin_un_import_non_declare_est_vu(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.py"
            p.write_text('import formation\nROOT = 1\nG = ROOT / "templates/a"\nt.find("\\n---\\n", 4)\n', encoding="utf-8")
            e = ecarts(p, {"outils"})
        self.assertEqual(len(e), 3, e)


if __name__ == "__main__":
    unittest.main()
