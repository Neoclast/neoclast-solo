"""Lot 3 de la boussole, T4 (30/11/2026) : le fonds appelé par la consigne et par un skill personnel, sous Claude et
sous Codex. La règle « Sur quoi je m'appuie » est un bloc des deux gabarits (elle atteint une instance existante par le
registre des règles, C-014) ; un skill personnel parle au moteur par la CLI seulement ; la sortie de la CLI ne dépend
pas du harnais. Le skill de ce test est un ADAPTATEUR DE RECETTE : il n'existe que pour prouver le branchement.
Données fictives seulement."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fonds  # noqa: E402
import gabarit  # noqa: E402
import init  # noqa: E402

PRO = "60-strategie/discours"
TITRE = "Sur quoi je m'appuie"
REGLE = "Jamais de chiffre non mesuré dans une relance à un organisme."
MOTS = "atelier de reliure école apprenants"
SKILL = ".claude/skills/regle-relance"
ASSEMBLE = (ROOT / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh").is_file()   # une vraie instance Codex en a besoin


def instance(base: Path, nom: str, outil: str) -> Path:
    d = base / nom
    init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "outil": outil,
                              "raison": "écrire et transmettre", "modules": [], "priorites": ["projets"],
                              "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}}, d, date(2026, 11, 30)), d)
    (d / PRO).mkdir(parents=True, exist_ok=True)
    (d / PRO / "offre.md").write_text("# Offre\n\n## Ce que feront les apprenants\nUn carnet relié en atelier de reliure, "
                                      "à l'école.\n", encoding="utf-8")
    (d / PRO / "regles.md").write_text(f"# Mes règles\n\n## Relancer un organisme\n{REGLE}\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=d, check=True)
    (d / "issues.yml").write_text(yaml.safe_dump({"issue": "appliquer", "geste": "autoriser", "usage": "pro", "chemin": PRO}),
                                  encoding="utf-8")
    r = jouer(d, base, "socle/fonds.py", "--issues", "issues.yml", "--date", "2026-11-30")
    assert r.returncode == 0, r.stdout + r.stderr
    return d


def jouer(d: Path, home: Path, *args):
    e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(d), "HOME": str(home)}
    return subprocess.run([sys.executable, *args], cwd=d, capture_output=True, text=True, env=e)


class FondsPerso(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.base = Path(self.t.name).resolve()
        self.claude = instance(self.base, "ada-claude", "claude")
        if ASSEMBLE:
            self.codex = instance(self.base, "ada-codex", "codex")
        else:      # dans l'atelier : la même instance déclarée sous Codex (la CLI ne lit jamais le harnais)
            self.codex = instance(self.base, "ada-codex", "claude")
            f = self.codex / "config/instance.yml"
            f.write_text(f.read_text(encoding="utf-8").replace("outil: claude", "outil: codex"), encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    # ── la consigne ──

    def test_la_regle_est_dans_les_deux_gabarits_rendue_avec_la_commande_de_l_instance(self):
        for doc in gabarit.DOCS:
            titres = [t for _, t, _ in gabarit.blocs((ROOT / "templates" / doc).read_text(encoding="utf-8"))]
            self.assertIn(TITRE, titres, doc)
        self.assertIn('python3 scripts/ada.py fonds pour "', (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))
        if ASSEMBLE:
            self.assertIn('python3 scripts/ada.py fonds pour "', (self.codex / "AGENTS.md").read_text(encoding="utf-8"))
        corps = [dict((t, b) for _, t, b in gabarit.blocs((ROOT / "templates" / doc).read_text(encoding="utf-8")))[TITRE]
                 for doc in gabarit.DOCS]
        self.assertEqual(corps[0], corps[1])                                     # mot pour mot dans les deux

    def test_une_instance_existante_recoit_la_regle(self):
        doc = self.claude / "CLAUDE.md"
        texte = doc.read_text(encoding="utf-8")
        sans = "\n".join(l for l in texte.split("\n- **" + TITRE)[0].splitlines()) + "\n" + \
            "\n".join(texte.split("\n- **" + TITRE)[1].split("\n", 1)[1].split("\n- **", 1)[1:] and
                      ["- **" + texte.split("\n- **" + TITRE)[1].split("\n- **", 1)[1]] or [])
        self.assertNotIn(TITRE, sans)
        inst = yaml.safe_load((self.claude / "config/instance.yml").read_text(encoding="utf-8"))
        ajouts, _ = gabarit.manquants(sans, gabarit.rendre(ROOT, "CLAUDE.md", gabarit.valeurs(inst)), set())
        self.assertIn(TITRE, [t for _, t, _ in ajouts])
        ajouts, _ = gabarit.manquants(sans, gabarit.rendre(ROOT, "CLAUDE.md", gabarit.valeurs(inst)), {TITRE})
        self.assertNotIn(TITRE, [t for _, t, _ in ajouts])                       # retirée exprès : ne revient pas

    def test_l_installation_propose_sans_rien_poser(self):
        t = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")
        self.assertIn("sans aucune source autorisée", t)
        self.assertIn("issue: refuser", t)
        self.assertIn("sur le oui", t)
        self.assertNotIn("fonds.yml", (ROOT / "socle/init.py").read_text(encoding="utf-8"))

    # ── la même sortie sous les deux harnais ──

    def test_la_cli_rend_la_meme_liste_sous_claude_et_sous_codex(self):
        sorties = []
        for d in (self.claude, self.codex):
            r = jouer(d, self.base, "socle/fonds.py", "pour", MOTS, "--json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            sorties.append(json.loads(r.stdout))
        self.assertTrue(sorties[0]["passages"])
        self.assertEqual(sorties[0], sorties[1])
        self.assertIn("outil: codex", (self.codex / "config/instance.yml").read_text(encoding="utf-8"))
        self.assertFalse((self.codex / ".claude/settings.json").exists() and
                         "fonds" in (self.codex / ".claude/settings.json").read_text())   # aucun hook n'y est pour rien

    # ── l'adaptateur de recette : un skill personnel branché par la CLI ──

    def poser_adaptateur(self, d: Path) -> str:
        r = fonds.pour(d, "relancer organisme chiffre")
        repere = next(p["repere"] for p in r["passages"] if p["chemin"].endswith("regles.md"))
        s = d / SKILL
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: regle-relance\ndescription: Adaptateur de recette (lot 3, T4) — avant une "
                                    "relance à un organisme, rouvre la règle locale.\n---\n\n"
                                    "Avant d'écrire une relance à un organisme, rouvre la règle :\n\n"
                                    f"    python3 scripts/ada.py fonds rouvrir {repere}\n", encoding="utf-8")
        e = jouer(d, self.base, "socle/perso.py", "inscrire", SKILL, "--quoi", "adaptateur de recette du fonds",
                  "--pourquoi", "prouver le branchement d'un skill personnel (T4)")
        self.assertEqual(e.returncode, 0, e.stdout + e.stderr)
        return repere

    def appels(self, d: Path) -> list[list[str]]:
        f = d / SKILL / "SKILL.md"
        if not f.is_file():
            return []
        return [l.split()[2:] for l in f.read_text(encoding="utf-8").splitlines() if re.match(r"^\s+python3 scripts/ada\.py fonds ", l)]

    def test_le_skill_personnel_apporte_sa_regle_par_la_cli(self):
        for d in (self.claude, self.codex):
            self.poser_adaptateur(d)
            appels = self.appels(d)
            self.assertEqual(len(appels), 1)                                     # le geste d'adoption : une ligne
            self.assertNotIn("import", (d / SKILL / "SKILL.md").read_text(encoding="utf-8"))   # jamais d'import interne
            r = jouer(d, self.base, "socle/fonds.py", *appels[0][1:])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(REGLE, r.stdout)                                       # l'apport identifiable
            self.assertIn("regle-relance", jouer(d, self.base, "socle/perso.py").stdout)

    def test_skill_desactive_son_apport_disparait_les_preuves_restent(self):
        self.poser_adaptateur(self.claude)
        self.assertEqual(jouer(self.claude, self.base, "socle/perso.py", "retirer", SKILL).returncode, 0)
        shutil.rmtree(self.claude / SKILL)
        self.assertEqual(self.appels(self.claude), [])
        r = fonds.pour(self.claude, MOTS)
        self.assertTrue(any(p["chemin"].endswith("offre.md") for p in r["passages"]))          # les preuves restent
        self.assertFalse(any(REGLE[:20] in p["extrait"] for p in r["passages"]))               # la règle n'arrive plus


if __name__ == "__main__":
    unittest.main()
