"""Un ancien nom de commande encore CITÉ dans les textes de l'instance se dit au démarrage (12/12/2026, C-048 point 1).

Le cas réel : deux commandes fusionnées dans d'autres restaient citées dans des fichiers de discours et dans les
consignes, cinq semaines après ; aucun contrôle ne le voyait. Le démarrage réalignait les liens, jamais les mots.
Désormais il cherche les `` `/nom` `` des textes de l'instance qui figurent dans la table `remplace:` de
`modules.yml` (le seul registre de « qu'est devenue cette commande ») et dit « /ancienne → /nouvelle » avec les
fichiers. Il ne réécrit rien : un texte de l'utilisateur demande son oui. Témoins : une instance neuve est muette, un
nom d'aujourd'hui, un nom hors de la table, un lien vers le moteur et une vue générée ne sont jamais signalés."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402
import liens  # noqa: E402

REP = {"assistant": "Iris", "protagoniste": {"prenom": "Nina"}, "cli": "iris", "raison": "M'aider à lancer mon atelier.",
       "modules": [], "priorites": ["projets"]}


class NomsCites(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "iris"
        init.appliquer(init.plan(REP, self.d, date(2026, 12, 7)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def ajouter(self, rel, texte):
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(p.read_text(encoding="utf-8") + texte if p.is_file() else texte, encoding="utf-8")

    def test_un_ancien_nom_de_produit_dans_un_canevas(self):
        """C-058 r6 (17/12) : les anciens noms déclarés dans config/liens.yml se cherchent dans canevas/, mot entier."""
        self.ajouter("canevas/offre.yml", "nom: Atelier Lumen\ncases:\n  apporte: [Lumen pour les écoles]\n")
        self.ajouter("canevas/autre.yml", "nom: Lumenix\n")
        self.assertEqual(liens.anciens_noms(self.d), {})                              # rien de déclaré : rien
        self.ajouter("config/liens.yml", "anciens_noms:\n  Lumen: Clarté\n")
        self.assertEqual(liens.anciens_noms(self.d), {"Lumen": ["canevas/offre.yml"]})
        self.assertIn("« Lumen » → « Clarté »", liens.demarrage(self.d))

    def test_la_cli_les_compte_par_fichier(self):
        # C-068 B4 (17/12) : `alignement cites`, sans importer le socle (PyYAML absent de l'interpréteur système)
        import contextlib
        import io
        from unittest import mock

        import instance

        def cli():
            s = io.StringIO()
            with mock.patch.object(instance, "racine", return_value=self.d), contextlib.redirect_stdout(s):
                self.assertEqual(liens.main(["cites"]), 0)
            return s.getvalue()
        self.assertIn("aucun ancien nom", cli())                                      # témoin : rien de cité
        self.ajouter("CLAUDE.md", "\nLe soir, lance `/courrier`.\n")
        self.assertIn("- `courrier` : 1 mention(s) vivante(s), 1 fichier(s) — CLAUDE.md", cli())
        self.assertIn('if sys.argv[1:2] == ["alignement"]', (Path(liens.__file__).parents[1] / "scripts/solo.py").read_text(encoding="utf-8"))

    def test_une_instance_neuve_ne_cite_aucun_ancien_nom(self):
        self.assertEqual(liens.cites(self.d), {})
        self.assertEqual(liens.demarrage(self.d), "")

    def test_un_ancien_nom_cite_se_dit_avec_son_heritiere_et_ses_fichiers(self):
        self.ajouter("CLAUDE.md", "\nLe soir, lance `/courrier` puis `/matin`.\n")
        self.ajouter("60-strategie/discours/reponses.md", "\nVoir `/courrier tout` pour la boîte.\n")
        self.assertEqual(liens.cites(self.d), {"courrier": ["60-strategie/discours/reponses.md", "CLAUDE.md"],
                                               "matin": ["CLAUDE.md"]})
        texte = liens.demarrage(self.d)
        self.assertIn("📝 ANCIEN NOM CITÉ", texte)
        self.assertIn("/courrier → /inbox tout", texte)
        self.assertIn("/matin → /morning-routine", texte)
        self.assertIn("CLAUDE.md", texte)
        self.assertIn("sans son oui", texte)
        self.assertIn("`/courrier`", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))   # rien n'est réécrit

    def test_temoins_jamais_signales(self):
        self.ajouter("CLAUDE.md", "\nLance `/inbox` puis `/une-commande-a-moi`, et https://exemple.fr/courrier.\n")
        self.ajouter("suivi/actif.md", "\n`/courrier`\n")                    # une vue générée
        self.ajouter("_vues/en-attente.md", "\n`/courrier`\n")
        cible = Path(self.t.name) / "ailleurs.md"
        cible.write_text("`/courrier`\n", encoding="utf-8")
        os.symlink(cible, self.d / "lien.md")                                 # un lien : pas un texte de l'instance
        self.assertEqual(liens.cites(self.d), {})
        self.assertEqual(liens.demarrage(self.d), "")

    def test_une_mention_historique_ne_relance_pas(self):
        """C-054 (16/12) : le rappel revenait à chaque session pour des mentions qui disent l'histoire."""
        self.ajouter("journal/2026-12-01.md", "\nLancé `/courrier`.\n")                       # le journal
        self.ajouter("docs/plan-2026-11-20.md", "\n`/courrier` d'abord.\n")                   # un fichier daté
        self.ajouter("CLAUDE.md", "\n`/courrier` n'est plus qu'un renvoi vers `/inbox`.\n")   # la ligne nomme l'héritière
        self.ajouter("migration/plan.md", "\nPhase 2 : `/courrier`.\n")
        self.assertEqual(liens.cites(self.d), {"courrier": ["migration/plan.md"]})          # témoin : un chemin non déclaré
        self.ajouter("config/liens.yml", "historiques: [migration/]\n")
        self.assertEqual(liens.cites(self.d), {})
        self.ajouter("CLAUDE.md", "\nLe soir, lance `/courrier`.\n")                          # témoin : un renvoi vivant
        self.assertEqual(liens.cites(self.d), {"courrier": ["CLAUDE.md"]})

    def test_les_trois_trous_de_c067(self):
        """C-067 (17/12) : la date compacte d'un chemin, l'héritière sur la ligne d'avant, une ligne datée ou marquée."""
        self.ajouter("reunions/20261124_point-client.md", "\nOn a lancé `/courrier`.\n")              # 1. AAAAMMJJ
        self.ajouter("dossiers/preparation-20261116.md", "\n`/courrier` d'abord.\n")
        self.ajouter("CLAUDE.md", "\nJe propose `/inbox` (le tri de la boîte ;\n`/courrier` en est le renvoi).\n")   # 2. paragraphe
        self.ajouter("style/exemples.md", "\n- 20/10 : texte de Claude (`/courrier`)\n"                # 3. ligne datée
                                          "- l'ancien `/courrier` faisait le tri\n")                 #    ligne marquée
        self.assertEqual(liens.cites(self.d), {})
        self.ajouter("reunions/notes-2611.md", "\nLance `/courrier` le soir.\n")                      # témoins vivants :
        self.ajouter("style/exemples.md", "\n\nLe soir, lance `/courrier`.\n")                       # 4 chiffres, sans date
        self.assertEqual(liens.cites(self.d), {"courrier": ["reunions/notes-2611.md", "style/exemples.md"]})

    def test_le_rappel_compte_le_vivant_et_se_tait_sur_l_histoire(self):
        """C-067 point 4 (17/12) : le rappel dit combien de mentions il juge vivantes, et ne revient plus quand le
        fondateur a répondu « c'est de l'histoire » — posé une fois, sans réécrire le reste du fichier."""
        import contextlib
        import io
        from unittest import mock

        import instance
        self.ajouter("CLAUDE.md", "\nLe soir, lance `/courrier`.\n\nPuis `/courrier` encore.\n")
        self.ajouter("notes.md", "\nLance `/courrier`, puis `/matin`.\n")
        self.ajouter("config/liens.yml", "# mes réglages\nhistoriques: [migration/]\n")
        texte = liens.demarrage(self.d)
        self.assertIn("/courrier → /inbox tout (3 mention(s) vivante(s) : CLAUDE.md, notes.md)", texte)
        self.assertIn("`alignement cites --histoire <nom>`", texte)

        def cli(*a):
            s = io.StringIO()
            with mock.patch.object(instance, "racine", return_value=self.d), contextlib.redirect_stdout(s):
                code = liens.main(["cites", *a])
            return code, s.getvalue()
        self.assertIn("- `courrier` : 3 mention(s) vivante(s), 2 fichier(s)", cli()[1])
        self.assertEqual(cli("--histoire", "poterie")[0], 1)                         # pas un ancien nom : refusé
        self.assertEqual(cli("--histoire", "courrier"), (0, "✅ /courrier posé comme de l'histoire (config/liens.yml) : "
                                                           "le rappel ne revient plus pour ce nom\n"))
        self.assertEqual(cli("--histoire", "/matin")[0], 0)
        self.assertEqual((self.d / "config/liens.yml").read_text(encoding="utf-8"),
                         "# mes réglages\nhistoriques: [migration/]\nhistoire: [courrier, matin]\n")   # le reste ne bouge pas
        self.assertIn("déjà de l'histoire", cli("--histoire", "courrier")[1])
        self.assertEqual(liens.cites(self.d), {})
        self.assertEqual(liens.demarrage(self.d), "")
        self.assertIn("`/courrier`", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))   # rien d'autre n'est réécrit


if __name__ == "__main__":
    unittest.main()
