"""Vague du lot B (01/12/2026), S56 et décision 4 : la consigne « Sur quoi je m'appuie » ne s'exempte plus quand
l'utilisateur désigne la pièce (cause de D11 : aucune commande de rédaction n'appelait le fonds), son ancien texte va
au registre des règles antérieures, et /follow-up, /inbox et plume passent par `fonds pour`."""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def puce(nom):
    t = (ROOT / "templates" / nom).read_text(encoding="utf-8")
    return re.search(r"(?ms)^- \*\*Sur quoi je m'appuie\*\* :.*?(?=^- \*\*|^\{|\Z)", t).group(0)


class Consigne(unittest.TestCase):
    def test_plus_d_exemption_quand_la_piece_est_designee(self):
        for nom in ("CLAUDE.md", "AGENTS.md"):
            p = puce(nom)
            self.assertNotIn("Jamais imposé", p, nom)
            self.assertIn("même quand {prenom} désigne la pièce", p, nom)
            self.assertIn("--pour <skill>", p, nom)
        self.assertEqual(puce("CLAUDE.md"), puce("AGENTS.md"))

    def test_l_ancien_texte_est_au_registre(self):
        d = yaml.safe_load((ROOT / "templates/regles-anterieures.yml").read_text(encoding="utf-8"))
        for nom in ("CLAUDE.md", "AGENTS.md"):
            anciens = d[nom]["Sur quoi je m'appuie"]
            self.assertTrue(any("Jamais imposé quand {prenom} désigne déjà la pièce" in a for a in anciens), nom)
            self.assertFalse(any(a.strip() == puce(nom).strip() for a in anciens), nom)   # le texte d'aujourd'hui n'y est pas

    def test_les_commandes_de_redaction_passent_par_le_fonds(self):
        for f in ("skills/follow-up/SKILL.md", "skills/inbox/SKILL.md", "agents/plume.md"):
            self.assertIn("fonds pour", (ROOT / ".claude" / f).read_text(encoding="utf-8"), f)
        self.assertIn("hors `fonds pour` au geste 3", (ROOT / ".claude/skills/follow-up/SKILL.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
