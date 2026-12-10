"""Lot 3 de la boussole, T1 (30/11/2026) : le périmètre déclaré du fonds. Une liste d'AUTORISATION par usage ;
sans déclaration, rien n'est ouvert ; tout cas dégénéré se lit « aucune source autorisée », jamais plus de lecture.
Données fictives seulement."""
import os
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
import init  # noqa: E402

PRO = "60-strategie/discours"


class Perimetre(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / PRO).mkdir(parents=True, exist_ok=True)
        (self.d / PRO / "offre.md").write_text("# Offre\n\nAtelier de reliure pour les écoles.\n", encoding="utf-8")
        (self.d / "famille/devoirs").mkdir(parents=True)          # privé, SUIVI par git : le cas du terrain
        (self.d / "famille/devoirs/seance.md").write_text("Atelier de reliure pour les écoles, séance du soir.\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.d, check=True)
        subprocess.run(["git", "add", "-f", "famille"], cwd=self.d, check=True)   # le pire cas : une instance d avant le 01/12

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def issues(self, **d):
        (self.d / "issues.yml").write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
        return self.jouer("socle/fonds.py", "--issues", "issues.yml", "--date", "2026-11-30")

    def autoriser(self, chemin=PRO, usage="pro", issue="appliquer"):
        return self.issues(issue=issue, geste="autoriser", usage=usage, chemin=chemin)

    # ── fermé par défaut ──

    def test_sans_declaration_rien_n_est_autorise(self):
        self.assertEqual(fonds.collections(self.d, "pro"), [])
        r = self.jouer("socle/fonds.py", "perimetre")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Aucune source autorisée", r.stdout)
        self.assertNotIn("famille", r.stdout)

    def test_cas_degeneres_fermes(self):
        f = self.d / fonds.FICHIER
        self.assertEqual(self.autoriser().returncode, 0)
        self.assertEqual(len(fonds.collections(self.d, "pro")), 1)             # témoin positif d'abord
        for texte in ("", "usages: {}\n", "version: 1\nusages: {}\n", "version: 2\nusages: {pro: [{chemin: x}]}\n",
                      "version: 1\nusages: [pro]\n", "{{{ pas du yaml", "version: 1\nusages: {pro: 60-strategie}\n",
                      f"version: 1\nusages: {{pro: [{{chemin: ../{self.d.name}}}]}}\n", "version: 1\nusages: {pro: [{chemin: .}]}\n"):
            f.write_text(texte, encoding="utf-8")
            self.assertEqual(fonds.collections(self.d, "pro"), [], texte)
        f.write_text(f"version: 1\nusages: {{pro: [{{chemin: {PRO}}}]}}\n", encoding="utf-8")
        self.assertEqual(fonds.collections(self.d, "perso"), [])                # usage inconnu
        self.assertEqual(fonds.collections(self.d, "../pro"), [])               # nom d'usage invalide

    # ── le geste, AVANT → APRÈS ──

    def test_autoriser_puis_retirer(self):
        r = self.autoriser(issue="refuser")
        self.assertIn("AVANT : rien", r.stdout)
        self.assertIn(f"APRÈS : {PRO}", r.stdout)
        self.assertFalse((self.d / fonds.FICHIER).exists())                     # refusé : rien d'écrit
        self.assertEqual(self.autoriser().returncode, 0)
        self.assertEqual(fonds.collections(self.d, "pro"), [(self.d / PRO).resolve()])
        r = self.jouer("socle/fonds.py", "perimetre")
        self.assertIn(f"✅ {PRO}", r.stdout)
        self.assertNotIn("famille", r.stdout)
        self.assertEqual(self.issues(issue="appliquer", geste="retirer", usage="pro", chemin=PRO).returncode, 0)
        self.assertEqual(fonds.collections(self.d, "pro"), [])

    def test_chemins_refuses(self):
        (self.d / "lien-dehors").symlink_to(self.t.name)
        (self.d / "60-strategie/lien-prive").symlink_to(self.d / "famille")
        for c in ("", ".", "..", "/etc", "~/x", "../ada", "60-strategie/../famille", ".git", "config", ".claude", "suivi",
                  "socle", "lien-dehors", "60-strategie/lien-prive", "absent", "60-strategie/discours/offre.md"):
            r = self.autoriser(chemin=c)
            self.assertEqual(r.returncode, 1, f"{c!r} : {r.stdout}")
            self.assertIn("rien n'est écrit", r.stdout)
        self.assertFalse((self.d / fonds.FICHIER).exists())

    def test_un_dossier_remplace_par_un_lien_n_est_plus_rendu(self):
        self.assertEqual(self.autoriser().returncode, 0)
        cible = self.d / PRO
        import shutil
        shutil.rmtree(cible)
        cible.symlink_to(self.d / "famille")                                     # après l'autorisation
        self.assertEqual(fonds.collections(self.d, "pro"), [])
        r = self.jouer("socle/fonds.py", "perimetre")
        self.assertIn("❌", r.stdout)
        self.assertIn("Aucune source autorisée", r.stdout)

    def test_registre_illisible_jamais_reecrit(self):
        f = self.d / fonds.FICHIER
        f.write_text("version: 7\nusages: {}\n", encoding="utf-8")
        r = self.autoriser()
        self.assertEqual(r.returncode, 1)
        self.assertEqual(f.read_text(encoding="utf-8"), "version: 7\nusages: {}\n")

    # ── le design check de Rex (30/11) : le sous-arbre, les noms, les diagnostics ──

    def test_un_sous_dossier_ignore_par_git_ferme_la_collection(self):
        (self.d / "60-strategie/notes-x").mkdir()
        (self.d / "60-strategie/notes-x/a.md").write_text("privé\n", encoding="utf-8")
        (self.d / ".gitignore").write_text("60-strategie/notes-x/\n", encoding="utf-8")
        r = self.autoriser(chemin="60-strategie")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(fonds.PRIVE, r.stdout)
        self.assertNotIn("notes-x", r.stdout + r.stderr)                         # le privé n'est jamais nommé
        self.assertFalse((self.d / fonds.FICHIER).exists())
        (self.d / ".gitignore").write_text(".DS_Store\n", encoding="utf-8")       # un caché ignoré ne ferme rien
        (self.d / PRO / ".DS_Store").write_text("x", encoding="utf-8")
        self.assertEqual(self.autoriser().returncode, 0)

    def test_un_dossier_prive_apparu_plus_tard_retire_la_collection(self):
        self.assertEqual(self.autoriser().returncode, 0)
        for nom in ("compta", "Famille", "Famille".upper(), "e\u0301t\u00e9/famille", ".git"):
            x = self.d / PRO / nom
            x.mkdir(parents=True)
            self.assertEqual(fonds.collections(self.d, "pro"), [], nom)
            r = self.jouer("socle/fonds.py", "perimetre")
            self.assertIn("Aucune source autorisée", r.stdout)
            self.assertNotIn(nom.split("/")[-1], r.stdout + r.stderr)
            for y in sorted(x.parent.rglob("*"), reverse=True) if nom.count("/") else []:
                y.rmdir()
            (x.rmdir() if x.exists() else None)
            if nom.count("/"):
                (self.d / PRO / nom.split("/")[0]).rmdir()
        self.assertEqual(len(fonds.collections(self.d, "pro")), 1)               # retiré, elle revient

    def test_un_dossier_cache_du_harnais_ou_un_nom_reserve_en_profondeur_ne_ferme_rien(self):
        """Essai T5 (30/11) : Claude Code crée `.claude/.cc-writes/` dans le dossier qu'il touche ; un dossier `scripts`
        de vidéos n'est pas la mécanique de l'instance. Seuls un dossier privé ou `.git` ferment en profondeur."""
        self.assertEqual(self.autoriser().returncode, 0)
        (self.d / PRO / ".claude/.cc-writes").mkdir(parents=True)
        (self.d / PRO / "scripts").mkdir()
        (self.d / PRO / "config").mkdir()
        self.assertEqual(fonds.collections(self.d, "pro"), [(self.d / PRO).resolve()])

    def test_autoriser_dans_un_dossier_prive_refuse(self):
        (self.d / "famille/projets").mkdir()
        for c in ("famille", "famille/projets", "Famille/projets"):
            self.assertEqual(self.autoriser(chemin=c).returncode, 1, c)
        self.assertFalse((self.d / fonds.FICHIER).exists())

    def test_registre_edite_a_la_main(self):
        f = self.d / fonds.FICHIER
        self.assertEqual(self.autoriser().returncode, 0)
        f.write_text(f"version: 1\nusages: {{pro: [{{chemin: {PRO}}}, {{chemin: ../ada/famille}}, {{chemin: famille}}]}}\n", encoding="utf-8")
        self.assertEqual(fonds.collections(self.d, "pro"), [(self.d / PRO).resolve()])
        r = self.jouer("socle/fonds.py", "perimetre")
        self.assertEqual(r.stdout.count("❌"), 2, r.stdout)
        f.write_text(f"version: 1\nusages: {{pro: [{{chemin: {PRO}}}, 42]}}\n", encoding="utf-8")   # mal formé : tout refusé
        self.assertEqual(fonds.collections(self.d, "pro"), [])

    def test_hors_d_un_depot_git_ferme(self):
        self.assertEqual(self.autoriser().returncode, 0)
        import shutil
        shutil.rmtree(self.d / ".git")
        self.assertEqual(fonds.collections(self.d, "pro"), [])

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file(),
                         "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_la_declaration_survit_a_la_mise_a_jour(self):
        self.assertEqual(self.autoriser().returncode, 0)
        avant = (self.d / fonds.FICHIER).read_bytes()
        ops, _ = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        self.assertEqual((self.d / fonds.FICHIER).read_bytes(), avant)
        self.assertEqual(fonds.collections(self.d, "pro"), [(self.d / PRO).resolve()])

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").is_file(),
                         "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_une_instance_mise_a_jour_reste_fermee(self):
        ops, _ = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        self.assertFalse((self.d / fonds.FICHIER).exists())
        self.assertEqual(fonds.collections(self.d, "pro"), [])

    def test_aucune_installation_ne_pose_le_registre(self):
        """Témoin joué dans l'atelier (la mise à jour réelle demande le moteur assemblé) : aucun module ne déclare la
        loi `fonds`, et ni init ni la mise à jour n'écrivent config/fonds.yml — le registre ne naît que du geste."""
        table = yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))
        self.assertFalse(any("fonds" in (m.get("configs") or []) for m in table["modules"].values()))
        self.assertNotIn("fonds.yml", (ROOT / "socle/init.py").read_text(encoding="utf-8"))
        self.assertFalse((ROOT / "templates/config/fonds.yml").exists())
        self.assertFalse((self.d / fonds.FICHIER).exists())                      # instance neuve : fermée


if __name__ == "__main__":
    unittest.main()
