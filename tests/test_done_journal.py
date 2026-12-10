"""`done` relancé dans la même minute n'écrit pas deux fois la même ligne de journal (doublons relevés dans la première instance
depuis le 29/10 : 7 lignes répétées dans journal/commandes.md, jusqu'à 4 fois « jobs 14:20 » le 13/11)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import done  # noqa: E402

L1 = "| 2026-11-13 14:20 | jobs | OK | alertes 64 |"
L2 = "| 2026-11-13 14:45 | opportunite | OK | x.md |"


class JournalSansDoublon(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def lignes(self, p):
        return [x for x in p.read_text(encoding="utf-8").splitlines() if x.startswith("| 2026")]

    def test_commandes_meme_ligne_deux_fois_ecrite_une_fois(self):
        p = self.tmp / "journal/commandes.md"
        for _ in range(4):
            done.ecrire_journal(p, L1)
        self.assertEqual(self.lignes(p), [L1])

    def test_routine_meme_ligne_deux_fois_ecrite_une_fois(self):
        p = self.tmp / "journal/routine.md"
        done.ecrire_journal_routine(p, L1)
        done.ecrire_journal_routine(p, L1)
        self.assertEqual(self.lignes(p), [L1])

    def test_temoin_lignes_differentes_toutes_ecrites(self):
        p = self.tmp / "journal/commandes.md"
        done.ecrire_journal(p, L1)
        done.ecrire_journal(p, L2)
        self.assertEqual(self.lignes(p), [L1, L2])

    def test_temoin_meme_ligne_non_consecutive_reecrite(self):
        # seule la répétition immédiate est un doublon : la même passe rejouée plus tard reste une trace
        p = self.tmp / "journal/commandes.md"
        for x in (L1, L2, L1):
            done.ecrire_journal(p, x)
        self.assertEqual(self.lignes(p), [L1, L2, L1])

    def test_en_tete_pose_une_seule_fois(self):
        p = self.tmp / "journal/commandes.md"
        done.ecrire_journal(p, L1)
        done.ecrire_journal(p, L2)
        self.assertEqual(p.read_text(encoding="utf-8").count("# Journal des commandes"), 1)


if __name__ == "__main__":
    unittest.main()
