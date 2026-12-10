"""Lot 3 de la boussole, T2 (30/11/2026) : « sur quoi je m'appuie », en lecture seule dans le périmètre déclaré.
Le compteur d'ouvertures instrumente `os.open`, `os.scandir` et `open` : une collection privée qui porte les mêmes mots
n'est ni parcourue ni ouverte, ni nommée. Données fictives seulement."""
import builtins
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import fonds  # noqa: E402
import frontmatter  # noqa: E402
import init  # noqa: E402

PRO = "60-strategie/discours"
OFFRE = """# Offre d'atelier

## Ce que feront les apprenants
Les apprenants relient un carnet cousu main pendant l'atelier de reliure, en deux heures, à l'école.

## Tarifs
Deux formules pour les écoles.
"""
RELANCE = {"statut": "envoye", "envoye_le": "2026-11-28", "preuve": "copie archivée de l'envoi", "auteur": "Lou",
           "sources": [f"{PRO}/offre.md", f"{PRO}/absente.md"]}
BROUILLON = {"statut": "brouillon", "auteur": "Lou"}
MOTS = "atelier de reliure apprenants école"


def fiche(fm, corps):
    return "---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n" + corps


class Pour(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.d = base / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        pro = self.d / PRO
        (pro / "echanges").mkdir(parents=True)
        (pro / "offre.md").write_text(OFFRE, encoding="utf-8")
        (pro / "echanges/relance.md").write_text(fiche(RELANCE, "# Relance\n\nJe propose un atelier de reliure de deux "
                                                 "heures ; 120 élèves formés l'an dernier.\n"), encoding="utf-8")
        (pro / "echanges/brouillon.md").write_text(fiche(BROUILLON, "# Relance\n\nJe propose un atelier de reliure de deux "
                                                   "heures, à relire.\n"), encoding="utf-8")
        # le privé, SUIVI par git, avec les mêmes mots
        self.prive = self.d / "famille/devoirs"
        self.prive.mkdir(parents=True)
        (self.prive / "seance.md").write_text("# Séance\n\nAtelier de reliure, apprenants, école : la séance du soir.\n",
                                              encoding="utf-8")
        (self.prive / "copie-physique.md").write_text("Atelier de reliure école apprenants (privé).\n", encoding="utf-8")
        self.dehors = base / "dehors.md"
        self.dehors.write_text("Atelier de reliure école apprenants (hors instance).\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.d, check=True)
        subprocess.run(["git", "add", "-f", "famille"], cwd=self.d, check=True)   # le pire cas : une instance d avant le 01/12
        self.assertEqual(self.autoriser().returncode, 0)

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def autoriser(self, geste="autoriser"):
        (self.d / "issues.yml").write_text(yaml.safe_dump({"issue": "appliquer", "geste": geste, "usage": "pro", "chemin": PRO}),
                                          encoding="utf-8")
        return self.jouer("socle/fonds.py", "--issues", "issues.yml", "--date", "2026-11-30")

    def pieges(self):
        """Dans la collection autorisée : des liens vers le privé et vers le dehors, une copie physique d'un fichier
        privé, des fichiers cachés ou de clé — tous avec les mots cherchés."""
        pro = self.d / PRO
        (pro / "lien-fichier.md").symlink_to(self.prive / "seance.md")
        (pro / "lien-dossier").symlink_to(self.d / "famille")
        (pro / "lien-dehors.md").symlink_to(self.dehors)
        os.link(self.prive / "copie-physique.md", pro / "copie-physique.md")
        (pro / "secret.key").write_text(MOTS, encoding="utf-8")
        (pro / ".env.local").write_text(MOTS, encoding="utf-8")
        (pro / "casse.md").write_bytes(b"\xff\xfe atelier reliure")

    @contextmanager
    def compteur(self):
        """Chaque chemin parcouru ou ouvert, par os.open, os.scandir, open et io.open."""
        vus = []
        vrai_open, vrai_scandir, vrai_bopen, vrai_iopen = os.open, os.scandir, builtins.open, io.open

        def note(p):
            try:
                vus.append(Path(os.fspath(p)))
            except TypeError:
                pass

        def o(p, *a, **k):
            note(p)
            return vrai_open(p, *a, **k)

        def s(p=".", *a, **k):
            note(p)
            return vrai_scandir(p, *a, **k)

        def bo(p, *a, **k):
            note(p)
            return vrai_bopen(p, *a, **k)

        def io_(p, *a, **k):
            note(p)
            return vrai_iopen(p, *a, **k)

        with mock.patch("os.open", o), mock.patch("os.scandir", s), mock.patch("builtins.open", bo), mock.patch("io.open", io_):
            yield vus

    def touche(self, vus, *cibles):
        res = [Path(os.path.realpath(v)) for v in vus]
        return [v for v in res for c in cibles if v == c or v.is_relative_to(c)]

    # ── le résultat ──

    def test_rend_les_passages_avec_leur_repere_auteur_et_etat(self):
        r = fonds.pour(self.d, MOTS)
        self.assertEqual(r["collections"], 1)
        reperes = [x["repere"] for p in r["passages"] for x in [p, *p.get("sous", [])]]   # S54 : sous sa parente
        self.assertTrue(any(x.startswith(f"{PRO}/offre.md#ce-que-feront-les-apprenants@") for x in reperes), reperes)
        relance = next(p for p in r["passages"] if p["chemin"].endswith("relance.md"))
        self.assertEqual((relance["auteur"], relance["etat"], relance["date"]), ("Lou", "envoyé", "2026-11-28"))
        self.assertEqual(relance["sources_indisponibles"], 1)                   # absente.md : dite, jamais inventée
        brouillon = next(p for p in r["passages"] if p["chemin"].endswith("brouillon.md"))
        self.assertEqual(brouillon["etat"], "brouillon")
        self.assertLess(r["passages"].index(relance), r["passages"].index(brouillon))   # l'envoi passe devant
        self.assertEqual(fonds.pour(self.d, MOTS), r)                           # stable : même entrée, même sortie
        self.assertEqual(r["commande"], "python3 scripts/ada.py")              # la commande de l'instance, pas « solo »
        with mock.patch.object(fonds, "MAX_PASSAGES", 1):
            court = fonds.pour(self.d, MOTS)
        self.assertEqual((len(court["passages"]), court["autres"]), (1, len(r["passages"]) - 1))
        self.assertIn("autre(s) passage(s)", fonds.ecran_pour(court))

    def test_un_retour_a_la_ligne_separe_les_mots_de_l_extrait(self):
        """S34 : le nettoyage retirait le retour à la ligne avant le découpage — « ## TarifsDeux formules »."""
        (self.d / PRO / "grille.md").write_text("# Grille\n\nIntro des formules.\n## Tarifs\nDeux formules NDA.\n",
                                                encoding="utf-8")
        p = next(x for x in fonds.pour(self.d, "grille formules")["passages"] if x["chemin"].endswith("grille.md"))
        self.assertNotIn("TarifsDeux", p["extrait"])
        self.assertIn("Tarifs Deux formules", p["extrait"])

    def test_un_second_lecteur_rouvre_le_passage(self):
        p = fonds.pour(self.d, MOTS)["passages"][0]
        x = fonds.rouvrir(self.d, p["repere"])
        self.assertTrue(x["trouve"])
        self.assertFalse(x["change"])
        self.assertIn(p["extrait"][:40], " ".join(x["texte"].split()))
        f = self.d / p["chemin"]
        f.write_text(f.read_text(encoding="utf-8").replace("deux heures", "trois heures"), encoding="utf-8")
        self.assertTrue(fonds.rouvrir(self.d, p["repere"])["change"])            # a bougé : dit, à relire
        r = self.jouer("socle/fonds.py", "rouvrir", p["repere"])
        self.assertIn("a changé", r.stdout)

    def test_la_section_precise_et_le_mot_rare_passent_devant(self):
        """Constat de l'essai réel (T5, 30/11) : un titre de fichier englobait tout le fichier et gagnait toujours ;
        un mot courant pesait autant que le nom d'un organisme."""
        pro = self.d / PRO
        (pro / "exemples.md").write_text("# Exemples de relances d'atelier pour une école\n\nIntro.\n\n## Un autre\n"
                                         "relance atelier école apprenants\n", encoding="utf-8")
        (pro / "kerlann.md").write_text("# Kerlann\n\n## Le rendez-vous\nKerlann demande une relance écrite.\n",
                                        encoding="utf-8")
        r = fonds.pour(self.d, "kerlann relance école")
        self.assertTrue(r["passages"][0]["repere"].startswith(f"{PRO}/kerlann.md#"), r["passages"][0]["repere"])
        h1 = [p for p in r["passages"] if p["repere"].startswith(f"{PRO}/exemples.md#exemples")]
        self.assertTrue(all(p["score"] < r["passages"][0]["score"] for p in h1))

    def test_l_ancre_est_celle_de_promoter(self):
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}):
            import fiches
        for t in ("Été à l’école — n°2", "  ", "Mon Offre!!", "x" * 90):
            self.assertEqual(frontmatter.ancre(t), fiches.slugify(t))

    # ── le périmètre, prouvé par le compteur ──

    def test_le_prive_n_est_ni_parcouru_ni_ouvert_ni_nomme(self):
        self.pieges()
        with self.compteur() as vus:
            r = fonds.pour(self.d, MOTS)
        self.assertTrue(r["passages"])                                           # le bon résultat pro reste là
        self.assertEqual(self.touche(vus, self.d / "famille", self.dehors), [])
        self.assertFalse(any(v.name in ("secret.key", ".env.local") for v in vus))
        sortie = json.dumps(r, ensure_ascii=False)
        for mot in ("famille", "devoirs", "seance", "dehors", "lien-", "copie-physique", "secret", ".env", "casse"):
            self.assertNotIn(mot, sortie)
        self.assertEqual(r["ecarts"]["illisibles"], 1)                           # casse.md : compté, jamais nommé
        cli = self.jouer("socle/fonds.py", "pour", MOTS)
        self.assertEqual(cli.returncode, 0, cli.stdout + cli.stderr)
        for mot in ("famille", "devoirs", "seance", "dehors"):
            self.assertNotIn(mot, cli.stdout + cli.stderr)

    def test_le_compteur_mord(self):
        """Canari : si la porte laissait passer le privé, le compteur le verrait."""
        with self.compteur() as vus, mock.patch.object(fonds, "collections", lambda r, u: [(self.d / "famille").resolve()]):
            r = fonds.pour(self.d, MOTS)
        self.assertTrue(self.touche(vus, self.d / "famille"))
        self.assertTrue(r["passages"])

    def test_un_lien_glisse_entre_le_parcours_et_l_ouverture(self):
        """Un outil de synchronisation remplace un dossier par un lien après le parcours : l'ouverture le refuse."""
        (self.d / PRO / "lien-dossier").symlink_to(self.d / "famille")
        glisse = self.d / PRO / "lien-dossier/devoirs/seance.md"
        with self.compteur() as vus, mock.patch.object(fonds, "_fichiers", lambda col, e: iter([glisse])):
            r = fonds.pour(self.d, MOTS)
        self.assertEqual(r["passages"], [])
        self.assertEqual(r["ecarts"]["ecartes"], 1)
        self.assertEqual(self.touche(vus, self.d / "famille"), [])

    def test_retirer_l_autorisation_fait_disparaitre_le_resultat(self):
        self.assertTrue(fonds.pour(self.d, MOTS)["passages"])
        self.assertEqual(self.autoriser("retirer").returncode, 0)
        with self.compteur() as vus:
            r = fonds.pour(self.d, MOTS)
        self.assertEqual((r["collections"], r["passages"]), (0, []))
        self.assertEqual(self.touche(vus, self.d / "60-strategie", self.d / "famille"), [])
        self.assertIn("Aucune source autorisée", self.jouer("socle/fonds.py", "pour", MOTS).stdout)

    def test_rouvrir_hors_perimetre_n_ouvre_rien(self):
        self.pieges()
        cache = self.d / PRO / ".trash"                       # la corbeille d'Obsidian, ignorée par git (S1, 30/11)
        cache.mkdir()
        (cache / "note.md").write_text(f"# Note\n\n{MOTS}\n", encoding="utf-8")
        (self.d / ".gitignore").write_text(".trash/\n", encoding="utf-8")
        for rep in ("famille/devoirs/seance.md#seance", f"{PRO}/lien-fichier.md#seance", f"{PRO}/../famille/devoirs/seance.md#seance",
                    f"{PRO}/.env.local#debut", f"{PRO}/secret.key#debut", f"{PRO}/copie-physique.md#debut",
                    f"{PRO}/.trash/note.md#note", f"{PRO}/lien-dossier/devoirs/seance.md#seance"):
            with self.compteur() as vus:
                x = fonds.rouvrir(self.d, rep)
            self.assertFalse(x["trouve"], rep)
            self.assertEqual(x["raison"], "source indisponible ou hors périmètre")
            self.assertEqual(self.touche(vus, self.d / "famille", self.dehors), [], rep)

    def test_un_dossier_prive_apparu_dans_la_collection_ferme_tout(self):
        (self.d / PRO / "compta").mkdir()
        (self.d / PRO / "compta/note.md").write_text(MOTS, encoding="utf-8")
        with self.compteur() as vus:
            r = fonds.pour(self.d, MOTS)
        self.assertEqual(r["passages"], [])
        self.assertFalse(any(v.name == "note.md" for v in vus))


if __name__ == "__main__":
    unittest.main()
