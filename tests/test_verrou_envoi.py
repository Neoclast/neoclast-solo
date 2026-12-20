"""Le verrou d'envoi (scripts/hooks/verrou_envoi.py) : C-086 A (20/12/2026) — le nom d'un droit choisi à la création
d'une clé (« Sending access ») n'est pas un envoi ; tout le reste du verrou tient."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verrou_envoi", ROOT / "scripts/hooks/verrou_envoi.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

CLIC = "mcp__claude-in-chrome__computer"
PW = "mcp__playwright__browser_click"


def chrome(resume):
    return v.decider(CLIC, {"action": "left_click", "action_summary": resume})


class NomDeDroit(unittest.TestCase):
    def test_le_droit_sending_access_se_choisit(self):
        for r in ("Select the « Sending access » permission radio", "Choisir le droit Sending access",
                  "click Sending access option"):
            with self.subTest(r):
                self.assertIsNone(chrome(r))
        self.assertIsNone(v.decider(PW, {"element": "radio Sending access", "target": "e12"}))

    def test_temoins_un_vrai_envoi_reste_refuse(self):
        for r in ("Click Send", "Cliquer sur Envoyer", "Submit the form", "click Send access",
                  "click Sending access request", "Sending access link to the team", "Postuler",
                  "Sending access · then click Send"):                         # un envoi après le droit : vu
            with self.subTest(r):
                self.assertIsNotNone(chrome(r), r)
        self.assertIsNotNone(v.decider(PW, {"element": "button Send", "target": "e3"}))

    def test_la_negation_et_le_raccourci_tiennent(self):
        self.assertIsNone(chrome("read the page without sending"))
        self.assertIsNotNone(v.decider(CLIC, {"action": "key", "text": "cmd+Enter"}))


if __name__ == "__main__":
    unittest.main()
