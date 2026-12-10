"""FB-17 (S58 de la vague du lot B, 01/12/2026, reporté puis fait le 10/12) : la section « Ce que {assistant} fait »
de `templates/AGENTS.md` (Codex) nomme chaque verbe de la CLI et chaque commande que nomme celle de
`templates/CLAUDE.md` — `objectif --resume` et `/promoter` y manquaient, un utilisateur sous Codex ne les avait pas.
Une commande s'écrit `/nom` sous Claude, `$nom` sous Codex : les deux formes comptent."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def section(nom):
    t = (ROOT / "templates" / nom).read_text(encoding="utf-8")
    return t.split("## Ce que {assistant} fait", 1)[1].split("\n## ", 1)[0]


def verbes(s):
    return set(re.findall(r"scripts/\{cli\}\.py ([a-z-]+(?: --[a-z-]+)?)", s))


def commandes(s):
    return set(re.findall(r"[`(][/$]([a-z][a-z-]+)", s))


class Parite(unittest.TestCase):
    def test_codex_nomme_tout_ce_que_claude_nomme(self):
        c, a = section("CLAUDE.md"), section("AGENTS.md")
        self.assertEqual(verbes(c) - verbes(a), set(), "verbe de la CLI absent sous Codex")
        self.assertEqual(commandes(c) - commandes(a), set(), "commande absente sous Codex")

    def test_les_deux_gestes_de_fb17(self):
        a = section("AGENTS.md")
        self.assertIn("objectif --resume", verbes(a))
        self.assertIn("promoter", commandes(a))

    def test_le_detecteur_voit_un_manque(self):  # témoin du test lui-même
        a = section("AGENTS.md").replace("$promoter", "promoter").replace(" objectif --resume", "")
        self.assertNotIn("promoter", commandes(a))
        self.assertNotIn("objectif --resume", verbes(a))


if __name__ == "__main__":
    unittest.main()
