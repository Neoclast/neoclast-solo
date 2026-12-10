"""Un quota Google dépassé se reprend seul (C-022, 01/12 et 02/12/2026) : `done inbox` s'arrêtait sur un 403
`rateLimitExceeded` qu'une relance à la main, 75 s plus tard, passait. La bibliothèque Google reprend d'elle-même les
réponses 429, 5xx et 403 de quota, avec une attente qui croît, quand l'appel lui passe `num_retries` : aucun appel à
l'API Google ne s'en passe. La bibliothèque n'est pas installée pour la suite : la garde lit le code."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SANS_REPRISE = re.compile(r"\.execute\(\s*\)")


class ReprisesGoogle(unittest.TestCase):
    def fichiers(self):
        return sorted(p for d in ("scripts", "socle") for p in (ROOT / d).rglob("*.py") if "__pycache__" not in p.parts)

    def test_aucun_appel_google_sans_reprise(self):
        fautifs = [f"{p.relative_to(ROOT)}:{n}" for p in self.fichiers()
                   for n, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if SANS_REPRISE.search(l)]
        self.assertEqual(fautifs, [], "un appel Google sans num_retries : .execute(num_retries=REPRISES)")

    def test_les_reprises_viennent_d_un_seul_endroit_qui_existe(self):
        import sys
        sys.path.insert(0, str(ROOT / "socle"))
        import instance
        self.assertIsInstance(instance.REPRISES, int)
        self.assertGreater(instance.REPRISES, 0)
        for p in self.fichiers():
            if p.name == "instance.py":                                 # elle déclare, elle n'appelle pas
                continue
            texte = p.read_text(encoding="utf-8")
            for valeur in re.findall(r"num_retries=([\w.]+)", texte):
                self.assertEqual(valeur, "instance.REPRISES", str(p.relative_to(ROOT)))
            if "num_retries=instance.REPRISES" in texte:
                self.assertRegex(texte, r"(?m)^import (?:[\w, ]+, )?instance\b", str(p.relative_to(ROOT)))

    def test_le_garde_fou_voit_un_appel_sans_reprise(self):
        self.assertTrue(SANS_REPRISE.search("rep = self._u.threads().list(userId='me').execute()"))   # témoin
        self.assertFalse(SANS_REPRISE.search("rep = self._u.threads().list(userId='me').execute(num_retries=instance.REPRISES)"))


if __name__ == "__main__":
    unittest.main()
