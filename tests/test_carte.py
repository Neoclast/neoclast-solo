"""`solo scan --carte` et `--depots` (26/11/2026) : mesurer avant de demander le périmètre ; ne proposer d'un dépôt de
code que ce que git ignore, ne suit pas, et qu'aucune application n'utilise."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import test_scan  # noqa: E402


class Carte(test_scan.Decor, unittest.TestCase):
    def setUp(self):
        super().setUp()
        import carte
        self.carte = carte
        self.maison = m = self.bureau.parent / "maison"
        self.app = m / "Code/app"
        for f, texte in (("Bureau/note.txt", "n" * 5000), ("Code/app/src/a.py", "code"), ("Code/app/.next/gros.bin", "x" * 9000),
                         ("Code/app/apps/web/.turbo/t.log", "t" * 3000), ("Code/app/node_modules/lib/i.js", "j" * 2000),
                         ("Code/app/build/sortie.txt", "b"), ("Code/app/.cache/garde.txt", "g"),
                         ("Code/app/.gitignore", ".next/\n.turbo/\nnode_modules/\n.cache/\n"),
                         ("Images/Albums.photoslibrary/x.db", "p"), ("Divers/vrac.txt", "v"), (".outil/reglage", "r"),
                         ("seul.txt", "s")):
            (m / f).parent.mkdir(parents=True, exist_ok=True)
            (m / f).write_text(texte, encoding="utf-8")
        git = lambda *a: subprocess.run(["git", "-C", str(self.app), *a], check=True, capture_output=True)  # noqa: E731
        git("init", "-q")
        git("add", "src", ".gitignore")
        git("add", "-f", ".cache/garde.txt")                                   # ignoré, mais suivi : jamais proposé
        self.regler(racines=[str(m / "Bureau")], carte={"maison": str(m)}, mise_de_cote=str(m / "À vérifier"))
        self.cfg = self.scan.config(self.d)

    def zone(self, c, nom):
        return next(z for z in c["zones"] if z["zone"].endswith(nom))

    def test_la_carte_lit_les_raisons_dites_et_la_racine_s_explique(self):    # 28/11, essai rejoué
        from datetime import date
        j = date(2026, 11, 28)
        self.scan.raison(self.d, str(self.maison / "Divers"), "mes papiers en vrac", j)
        self.scan.raison(self.d, "Fichiers à la racine", "des notes que je garde sous la main", j)
        c = self.carte.carte(self.cfg, j, self.scan.memoire(self.d))
        self.assertEqual(self.zone(c, "Divers")["chantier"], "expliqué : « mes papiers en vrac »")
        self.assertEqual(self.zone(c, "fichiers à la racine")["chantier"], "expliqué : « des notes que je garde sous la main »")
        sans = self.carte.carte(self.cfg, j)                                        # témoin : sans la mémoire, la question revient
        self.assertIn("à expliquer", self.zone(sans, "Divers")["chantier"])
        self.assertIn("à expliquer", self.zone(sans, "fichiers à la racine")["chantier"])
        out = __import__("io").StringIO()
        with __import__("contextlib").redirect_stdout(out):
            self.scan.main(["--carte", "--racine", str(self.d), "--date", j.isoformat()])
        self.assertIn("mes papiers en vrac", out.getvalue())                        # la commande passe la mémoire
        self.assertIn("des notes que je garde", out.getvalue())

    def test_une_zone_reportee_le_dit_jusqu_a_sa_date(self):
        from datetime import date
        self.scan.reporter(self.d, str(self.maison / "Divers"), "2026-12-05", "après les fêtes", date(2026, 11, 28))
        m = self.scan.memoire(self.d)
        self.assertEqual(self.zone(self.carte.carte(self.cfg, date(2026, 11, 28), m), "Divers")["chantier"],
                         "question reportée au 2026-12-05")
        self.assertIn("à expliquer", self.zone(self.carte.carte(self.cfg, date(2026, 12, 6), m), "Divers")["chantier"])

    def test_la_carte_dit_le_poids_et_le_chantier_de_chaque_zone(self):
        c = self.carte.carte(self.cfg)
        self.assertEqual(self.zone(c, "Bureau")["chantier"], "bureau et dossiers")
        self.assertEqual(self.zone(c, "Code")["nature"], "dépôts de code")      # reconnu seul : un enfant est un dépôt git
        self.assertEqual(self.zone(c, "Images")["nature"], "photos")
        self.assertIn("pourquoi", self.zone(c, "Divers")["chantier"])
        self.assertGreater(self.zone(c, "Code")["poids"], self.zone(c, "Divers")["poids"])
        self.assertEqual(c["zones"][0]["zone"], str(self.maison / "Code"))        # la plus lourde d'abord
        self.assertEqual({"dossiers cachés", "fichiers à la racine"} - {z["zone"] for z in c["zones"]}, set())
        self.assertEqual(len(c["phototheques"]), 1)

    @unittest.skipIf(os.geteuid() == 0, "root lit tout")
    def test_une_zone_illisible_est_dite_non_mesurable_jamais_zero(self):
        p = self.maison / "Images/Albums.photoslibrary"
        p.chmod(0)
        try:
            c = self.carte.carte(self.cfg)
            self.assertEqual((c["phototheques"][0]["poids"], c["phototheques"][0]["etat"]), (None, "refuse"))
            self.assertIn("non mesurable ici", self.carte.ecran_carte(c))
            self.assertEqual(self.zone(c, "Images")["etat"], "partiel")           # le parent est lu à moitié, et le dit
            self.assertIn("au moins", self.carte.ecran_carte(c))
        finally:
            p.chmod(0o755)

    def vieillir(self):
        """Les caches du décor naissent aujourd'hui : on les date d'avant, sinon ils sortent de la commande complète."""
        for f in self.maison.rglob("*"):
            os.utime(f, (1735689600, 1735689600), follow_symlinks=False)          # 2025-01-01

    def test_depots_ne_propose_que_ce_que_git_ignore_et_ne_suit_pas(self):
        self.vieillir()
        r = self.carte.depots(self.cfg, en_cours=[])
        (d,) = r["depots"]
        self.assertEqual(sorted(Path(c["chemin"]).name for c in d["caches"]), [".next", ".turbo"])
        self.assertEqual([Path(c["chemin"]).name for c in d["a_part"]], ["node_modules"])   # montré, hors de la commande
        raisons = {Path(c["chemin"]).name: c["raison"] for c in d["laisses"]}
        self.assertIn("ne l'ignore pas", raisons["build"])                        # témoin négatif : non ignoré
        self.assertIn("suit au moins un fichier", raisons[".cache"])              # témoin négatif : ignoré mais suivi
        for mot in ("node_modules", "build", ".cache", "src"):
            self.assertNotIn(mot, r["commande"])
        self.assertTrue(r["commande"].startswith("trash /" if self.carte.CORBEILLE else "rm -rf -- "))   # 27/11 : la Corbeille
        self.assertIn(str(self.app / ".next"), r["commande"])
        self.assertGreater(r["total"], 9000)

    def test_chaque_cache_est_explique_avant_d_etre_propose(self):
        """26/11 (« je veux comprendre ce qui peut me prendre 46 Go ») : rôle, fichiers, dates, contenu."""
        os.utime(self.app / ".next/gros.bin", (1727740800, 1727740800))          # octobre 2024
        r = self.carte.depots(self.cfg, en_cours=[])
        nxt = next(c for c in r["depots"][0]["caches"] if c["chemin"].endswith(".next"))
        self.assertEqual((nxt["fichiers"], nxt["poids"], nxt["depuis"]), (1, 9000, "2024-10-01"))
        self.assertIn("Next.js", nxt["role"])
        self.assertEqual(list(nxt["par_mois"]), ["2024-10"])
        e = self.carte.ecran_depots(r)
        V = "trash /" if self.carte.CORBEILLE else "rm -rf"
        self.assertLess(e.index("La garantie"), e.index(V))                 # la garantie avant toute commande
        self.assertIn("ni une erreur ni un risque", e)
        self.assertIn("un indice, pas une preuve", e)
        self.assertIn("Turborepo", e)
        self.assertLess(e.index("La garantie"), e.index("Ce que coûte"))           # 26/11 : la lenteur dite en chiffres
        self.assertLess(e.index("Ce que coûte"), e.index(V))
        for chiffre in ("5 s", "14 s", "dès le build suivant", "dès la deuxième visite"):
            self.assertIn(chiffre, e)
        self.assertIn("`.turbo` : le premier build refait", e)                    # chaque outil présent a sa ligne
        self.assertNotIn("`__pycache__`", e)                                      # témoin : un outil absent n'en a pas
        self.assertIn("Après l'étape 1", e)
        self.assertNotIn("aucune application ne tourne", e)                       # 26/11 : on ne promet pas ce qu'on ne voit pas
        self.assertIn("ne se voit pas", e)
        self.assertLess(e.index("dans le Terminal, pas dans la conversation"), e.index(V))
        self.assertIn("rien n'est effacé : chaque dossier va à la Corbeille", e)

    def test_la_commande_se_propose_par_etapes_morceaux_exacts_de_la_complete(self):
        r = self.carte.depots(self.cfg, en_cours=[])
        et = r["etapes"]
        self.assertEqual(sorted(c for e in et for c in e["chemins"]),
                         sorted(c["chemin"] for x in r["depots"] for c in x["caches"]))   # chaque cache, une seule fois
        complete = r["commande"]
        self.assertEqual(complete, "\n".join(e["commande"] for e in et if not e["aujourdhui"]))   # 27/11 : source unique
        for e in et:
            for c in e["chemins"]:
                (self.assertNotIn if e["aujourdhui"] else self.assertIn)(c, complete)   # le cache du jour hors de la complète
            self.assertEqual(e["commande"].count("trash " if self.carte.CORBEILLE else "rm -rf"), 1)
        gros = [dict(chemin=f"/x/{n}", depot="/x", poids=p, dernier=d) for n, p, d in
                (("a", 9e9, "2026-11-01"), ("b", 2e8, "2026-11-20"), ("c", 5e9, "2026-10-01"), ("d", 10, "2026-11-25"))]
        et = self.carte.etapes(gros)
        gros.append(dict(chemin="/y/e", depot="/y", poids=20, dernier="2026-11-25"))
        gros[0]["dernier"] = __import__("datetime").date.today().isoformat()
        et = self.carte.etapes(gros)
        V = "trash" if self.carte.CORBEILLE else "rm -rf --"
        self.assertEqual(et[2]["commande"].splitlines(), [f"{V} /x/d", f"{V} /y/e"])   # les miettes : une ligne par dépôt
        self.assertEqual([e["aujourdhui"] for e in et], [False, False, False, True])   # un cache qui a servi aujourd'hui est signalé…
        self.assertEqual([e["chemins"] for e in et], [["/x/c"], ["/x/b"], ["/x/d", "/y/e"], ["/x/a"]])   # …et passe en dernier (27/11)
        self.assertEqual(et[0]["dernier"], "2026-10-01")
        self.assertIn("Ordre : du cache qui n'a pas servi depuis le plus longtemps", self.carte.ecran_depots(r))   # essai sur le plus petit qui pèse, puis le plus ancien ; les miettes en dernier
        e = self.carte.ecran_depots(r)
        self.assertLess(e.index("1. "), e.index("La commande complète"))           # les étapes avant le bloc entier

    def test_un_cache_sans_outil_reconnu_et_un_environnement_python_ne_sont_jamais_proposes(self):
        for f in ("donnees/.cache/x", ".venv-atelier/pyvenv.cfg", ".venv-atelier/lib/__pycache__/m.pyc"):
            (self.app / f).parent.mkdir(parents=True, exist_ok=True)
            (self.app / f).write_text("x", encoding="utf-8")
        (self.app / ".gitignore").write_text(".next/\n.turbo/\nnode_modules/\n.cache/\n.venv-atelier/\n", encoding="utf-8")
        r = self.carte.depots(self.cfg, en_cours=[])
        self.assertIn("donnees/.cache", " ".join(c["chemin"] for c in r["depots"][0]["a_part"]))
        self.assertNotIn(".cache", r["commande"])
        self.assertNotIn(".venv-atelier", json.dumps(r))                           # on n'y entre pas

    def test_une_application_en_marche_retire_son_depot_de_la_commande(self):
        r = self.carte.depots(self.cfg, en_cours=[(str(self.app / "apps/web"), "node /x/bin/next dev")])
        (d,) = r["depots"]
        self.assertTrue(d["en_marche"])
        self.assertEqual((d["caches"], r["commande"], r["total"]), ([], "", 0))
        self.assertTrue(all("tourne" in c["raison"] for c in d["laisses"] if Path(c["chemin"]).name in (".next", ".turbo")))
        ailleurs = self.carte.depots(self.cfg, en_cours=[(str(self.maison / "Divers"), "node next dev"),
                                                         (str(self.app), "vim src/a.py")])
        self.assertEqual(len(ailleurs["depots"][0]["caches"]), 2)                 # un autre dossier, un éditeur : sans effet

    def test_sans_liste_des_applications_rien_n_entre_dans_la_commande(self):
        """26/11 : une lecture des processus qui échoue ne vaut pas « rien ne tourne »."""
        r = self.carte.depots(self.cfg, en_cours=None)
        (d,) = r["depots"]
        self.assertEqual((d["caches"], r["commande"], r["total"], r["processus_verifies"]), ([], "", 0, False))
        self.assertTrue(any("non vérifié" in c["raison"] for c in d["laisses"]))
        self.assertIn("ouvre un Terminal", self.carte.ecran_depots(r))
        from unittest import mock
        with mock.patch.object(self.carte.subprocess, "run", side_effect=OSError("refusé")):
            self.assertIsNone(self.carte.processus())

    def test_la_cli_montre_la_carte_garde_la_derniere_et_ne_touche_a_rien(self):
        avant = sorted(str(p) for p in self.maison.rglob("*"))
        cli = lambda *a: subprocess.run([sys.executable, "scripts/ada.py", "scan", *a], cwd=self.d, text=True,  # noqa: E731
                                        capture_output=True, env={**os.environ, "SOLO_DONNEES": str(self.d)})
        r = cli("--carte")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("CARTE DE L'ORDINATEUR", r.stdout)
        self.assertEqual(json.loads((self.d / "journal/scan/carte.json").read_text(encoding="utf-8"))["maison"], str(self.maison))
        r = cli("--depots")
        self.assertIn("à lancer par l'utilisateur lui-même", r.stdout)
        self.assertIn("trash /" if self.carte.CORBEILLE else "rm -rf -- ", r.stdout)
        self.assertEqual(sorted(str(p) for p in self.maison.rglob("*")), avant)   # rien créé, rien retiré
        self.assertFalse(list((self.d / "journal/scan").glob("2026-*.json")))     # la carte n'est pas un scan


if __name__ == "__main__":
    unittest.main()
