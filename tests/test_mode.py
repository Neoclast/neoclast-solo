"""Économe ou rapide (lot 6 du tri de la coquille, 21/12/2026) : un réglage à lui, lu par la porte `/opportunity` et
par la page ; économe par défaut, et toujours sous Codex."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import mode  # noqa: E402


class Mode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name).resolve()
        (self.d / "config").mkdir()
        self.instance("claude")
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.addCleanup(os.environ.pop, "SOLO_DONNEES", None)

    def instance(self, outil):
        (self.d / "config/instance.yml").write_text(f"assistant: Ada\ncli: ada\noutil: {outil}\nprotagoniste:\n  prenom: Lou\n",
                                                    encoding="utf-8")

    def test_econome_par_defaut_et_pour_toute_valeur_inconnue(self):
        self.assertEqual(mode.lire(self.d), "econome")
        (self.d / "config/mode.yml").write_text("mode: turbo\n", encoding="utf-8")
        self.assertEqual(mode.lire(self.d), "econome")
        with self.assertRaises(ValueError):
            mode.poser(self.d, "turbo")

    def test_rapide_se_pose_se_lit_et_se_retire(self):
        mode.poser(self.d, "rapide", date(2026, 12, 21))
        self.assertEqual((mode.lire(self.d), mode.effectif(self.d)), ("rapide", "rapide"))
        self.assertIn("depuis: 2026-12-21", (self.d / "config/mode.yml").read_text(encoding="utf-8"))
        self.assertIn("python3 scripts/ada.py mode econome", mode.ecran(self.d))
        mode.poser(self.d, "econome")
        self.assertEqual(mode.effectif(self.d), "econome")
        self.assertEqual(mode.main(["turbo"]), 1)                          # témoin : la CLI refuse un mode inconnu

    def test_sous_codex_la_porte_reste_econome_et_le_dit(self):
        mode.poser(self.d, "rapide")
        self.instance("codex")
        self.assertEqual((mode.lire(self.d), mode.effectif(self.d)), ("rapide", "econome"))
        self.assertIn("Sous Codex", mode.ecran(self.d))
        self.instance("les-deux")                                           # témoin : sous Claude Code, rapide joue
        self.assertEqual(mode.effectif(self.d), "rapide")
        self.assertNotIn("Sous Codex", mode.ecran(self.d))

    def test_la_demonstration_se_propose_une_fois_apres_le_premier_matin(self):
        (self.d / "suivi").mkdir()
        (self.d / "suivi/etat.json").write_text('{"actions": []}', encoding="utf-8")
        self.assertEqual(mode.demo(self.d), "")                             # témoin : premier matin, une seule chose
        (self.d / "suivi/etat.json").write_text('{"actions": [{"id": "A"}]}', encoding="utf-8")
        self.assertIn("🎬 À MONTRER UNE FOIS", mode.demo(self.d))
        self.assertIn("ada.py mode demo vue", mode.demo(self.d))
        self.instance("codex")
        self.assertEqual(mode.demo(self.d), "")                             # témoin : jamais sous Codex
        self.instance("claude")
        mode.poser(self.d, "rapide")
        self.assertEqual(mode.demo(self.d), "")                             # témoin : il travaille déjà ainsi
        mode.poser(self.d, "econome", date(2026, 12, 20))
        mode.demo_vue(self.d, date(2026, 12, 22))
        self.assertEqual(mode.demo(self.d), "")                             # montré : ne revient plus
        t = (self.d / "config/mode.yml").read_text(encoding="utf-8")
        self.assertIn("mode: econome\ndepuis: 2026-12-20\ndemo: 2026-12-22", t)   # le mode posé n'a pas bougé
        mode.poser(self.d, "rapide")
        self.assertIn("demo: 2026-12-22", (self.d / "config/mode.yml").read_text(encoding="utf-8"))   # changer de mode le garde
        self.assertEqual(mode.main(["demo", "encore"]), 1)

    def test_la_page_montre_les_sub_agents_en_rapide_seulement(self):
        import canevas_boite
        (self.d / ".claude/agents").mkdir(parents=True)
        for n in ("radar", "passeur", "plume", "buzz", "facteur"):          # ni plume (par piste) ni facteur (sa boîte)
            (self.d / f".claude/agents/{n}.md").write_text("---\nname: x\ndescription: y\n---\n", encoding="utf-8")
        self.assertEqual(canevas_boite._sub_agents(self.d, {}), [])         # témoin : économe, aucun
        mode.poser(self.d, "rapide")
        self.assertEqual([x["nom"] for x in canevas_boite._sub_agents(self.d, {"radar": "Trie."})], ["radar", "passeur", "buzz"])
        self.instance("codex")
        self.assertEqual(canevas_boite._sub_agents(self.d, {}), [])

    def test_la_porte_et_les_regles_le_disent_l_installation_ne_le_demande_pas(self):
        porte = (ROOT / ".claude/commands/opportunity.md").read_text(encoding="utf-8")
        for repere in ("### Le mode rapide", "jamais sous Codex", "Jamais posé à l'installation", "avant de l'activer pour cela seul", "dans le même message", "Jamais un sub-agent par piste retenue", "un agent par domaine, en fond",
                       "rien de rédigé avant son « j'y vais »", "se rejoue en\néconome"):
            self.assertIn(repere, porte, repere)
        matin = (ROOT / ".claude/commands/morning-routine.md").read_text(encoding="utf-8")
        for repere in ("## Le matin en fond (mode rapide)", "toujours sur son oui", "un sub-agent par domaine", "trois au plus",
                       "dans le même message", "5 lignes au plus", "trois\n  décisions au plus", "une par une", "jamais sous Codex",
                       "Un agent de fond\n  prépare, il n'applique rien", "Il ne lance lui-même aucun sub-agent",
                       "Ses boîtes ne partent jamais en fond", "s'il refuse la démonstration elle-même", "quand la ligne `🧭 ROUTINES` du brief le porte",
                       "dans l'ordre de la ligne `🧭 ROUTINES`", "On attend le GO",
                       "À sa demande, un domaine part en fond même s'il n'est pas dû", "l'agent s'arrête avant sa réponse",
                       "**Le montrer une fois**", "mode demo`", "L'option se marque **⚡**", "**Jamais un chiffre**",
                       "**Tu rends la carte telle qu'elle est**",
                       "**une question, seule dans sa\nréponse**", "ni mot du harnais", "**S'il n'a rien commencé**",
                       "on ne retient jamais une carte derrière une question",
                       "**une séance de\nformation, toujours**", "le sub-agent", "sans changer son mode**", "mode demo vue`"):   # la règle d'avant reste
            self.assertIn(repere, matin, repere)
        for texte in (matin, porte):                                       # 21/12 : un seul essai, donc aucun taux annoncé
            for chiffre in ("un cinquième", "un dixième", "deux fois plus court", "moitié plus",
                            "trois fois"):
                self.assertNotIn(chiffre, texte, chiffre)
        inst = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")
        for repere in ("13 ter.", "mode rapide", "forfait"):               # 21/12 : plus de question à l'installation,
            self.assertNotIn(repere, inst, repere)                         # économe d'office, rapide à sa demande
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            self.assertIn("mode rapide", (ROOT / g).read_text(encoding="utf-8"), g)


if __name__ == "__main__":
    unittest.main()
