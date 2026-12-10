"""L'auto-formation d'office, accrochée aux sorties des outils (lot 1 du canevas, point 5, 04/12/2026).

En séance d'essai, la règle des consignes n'a pas joué : notions expliquées, aucune question à choix, rythme jamais
demandé. Désormais :
- `perso inscrire` d'un skill dit à la session de jouer la notion « le skill », la première fois seulement ;
- `formation jouer`, une fois des questions tirées, dit de demander le rythme tant qu'il n'est pas choisi.
Témoins : une instance sans les bases ne voit rien ; une notion déjà jouée ne revient pas ; une commande ou un agent
inscrit ne déclenche pas la notion du skill ; un rythme choisi ne se redemande pas."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import formation_fiche  # noqa: E402
import init  # noqa: E402
import perso  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 4)
BASES = formation_fiche.BASES_SLUG


class Invites(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def bases(self):
        self.assertEqual(formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()]), 0)

    def jouer(self, notion: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(formation.main(["jouer", BASES, "--notion", notion, "--mode", "qcm", "--terminal",
                                             "--racine", str(self.d), "--date", J.isoformat()]), 0)
        return out.getvalue()

    def inscrire(self, chemin: str, fichier: str) -> str:
        (self.d / chemin).mkdir(parents=True, exist_ok=True)
        (self.d / chemin / fichier).write_text("---\nname: x\ndescription: y\n---\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(perso.main(["inscrire", f"{chemin}/{fichier}" if fichier != "SKILL.md" else chemin,
                                         "--quoi", "mes séances", "--pourquoi", "propre à mon activité"]), 0)
        return out.getvalue()

    # — la notion « le skill » —
    def test_le_premier_skill_appelle_sa_notion(self):
        self.bases()
        sortie = self.inscrire(".claude/skills/seances", "SKILL.md")
        self.assertIn("📖 Notion rencontrée pour la première fois : « le skill »", sortie)
        self.assertIn(f'formation jouer {BASES} --notion "le skill" --mode qcm', sortie)

    def test_temoin_une_notion_deja_jouee_ne_revient_pas(self):
        self.bases()
        self.jouer("le skill")
        self.assertNotIn("📖", self.inscrire(".claude/skills/seances", "SKILL.md"))

    def test_temoin_sans_les_bases_rien(self):
        self.assertNotIn("📖", self.inscrire(".claude/skills/seances", "SKILL.md"))

    def test_temoin_une_commande_a_lui_n_appelle_pas_la_notion_du_skill(self):
        self.bases()
        self.assertNotIn("📖", self.inscrire(".claude/commands", "mes-seances.md"))

    # — le rythme —
    def test_apres_les_premieres_questions_le_rythme_se_demande(self):
        self.bases()
        sortie = self.jouer("le skill")
        self.assertIn("🕰️ Son rythme d'apprentissage n'est pas encore choisi", sortie)
        self.assertIn(f"formation cadence {BASES} --cadence", sortie)

    def test_temoin_un_rythme_choisi_ne_se_redemande_pas(self):
        self.bases()
        formation.cadence(self.d, BASES, "chaque-semaine", J)
        self.assertNotIn("🕰️", self.jouer("le skill"))

    def test_temoin_avant_toute_question_rien(self):
        self.bases()
        self.assertEqual(formation_fiche.invite_cadence(self.d), "")


if __name__ == "__main__":
    unittest.main()
