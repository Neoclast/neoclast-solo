"""Séance d'essai du 07/12/2026, partie A (débrief neutre dans le chantier canevas) : les constats relevés à la lecture
entière, corrigés sans rien remplacer. Données fictives seulement."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import brief_accueil  # noqa: E402
import tracking  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts/hooks"))
import verrou_fichiers  # noqa: E402

TRAVAIL = "Je vends mes confitures sur deux marchés, mais le samedi ne suffit plus, je veux vendre aussi en ligne cet hiver."
RYTHME = ("Alors, en fait, je veux y passer une heure par jour, mais une heure où je n'écris pas, voilà, juste pour répondre "
          "à tout le monde et regarder ce qui se passe, soit très tôt le matin, soit en début d'après-midi.")


class EcranDuPremierMatin(unittest.TestCase):
    def ecran(self, travail=TRAVAIL, description=None, rythme=RYTHME) -> str:
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = Path(t.name)
        (d / tracking.STATE).parent.mkdir(parents=True, exist_ok=True)
        (d / tracking.STATE).write_text(json.dumps({"actions": []}), encoding="utf-8")
        projet = {"id": "boutique", "nom": "Ma boutique en ligne", "description": description or f"{travail} Et la suite.",
                  "rythme": rythme}
        rep = {"assistant": "Iris", "protagoniste": {"prenom": "Nina"}, "travail": travail, "cap": {"projets": [projet]}}
        (d / brief_accueil.REPONSES).parent.mkdir(parents=True, exist_ok=True)
        (d / brief_accueil.REPONSES).write_text(yaml.safe_dump(rep, allow_unicode=True), encoding="utf-8")
        return brief_accueil.accueil(d)

    def test_la_dictee_du_rythme_tient_sur_une_ligne(self):
        quand = [x for x in self.ecran().splitlines() if x.strip().startswith("quand :")]
        self.assertEqual(len(quand), 1)
        self.assertLessEqual(len(quand[0]), len("    quand : ") + brief_accueil.COURT + 6)
        self.assertTrue(quand[0].endswith("[…]"), quand[0])
        court = self.ecran(rythme="Le mardi soir, une heure.")                       # témoin : un rythme court reste entier
        self.assertIn("    quand : Le mardi soir, une heure.", court)

    def test_sa_phrase_de_travail_ne_revient_pas_deux_fois(self):
        e = self.ecran()
        debut = TRAVAIL[:60]
        self.assertEqual(e.count(debut), 1, e)
        self.assertIn("  · Ma boutique en ligne\n", e + "\n")                        # le projet reste, nommé

    def test_temoins_une_description_differente_reste(self):
        e = self.ecran(description="Ouvrir la boutique avant Noël, avec les dix pots les plus vendus.")
        self.assertIn("Ma boutique en ligne : Ouvrir la boutique avant Noël", e)
        e = self.ecran(travail="salarie", description="Salarié en reconversion, j'ouvre ma boutique au printemps.")
        self.assertIn("Ma boutique en ligne : Salarié en reconversion", e)           # un mot court au début ne l'efface pas



class VerrouLecture(unittest.TestCase):
    """Le premier tour de la séance : `sed -n` sur le contrat de fin, refusé sans dire quoi faire. Le refus reste (on ne
    l'assouplit pas sans GO) ; il dit maintenant la voie de lecture."""

    def test_le_refus_d_une_lecture_dit_la_voie_de_lecture(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "config").mkdir()
            (d / "config/instance.yml").write_text("assistant: Iris\n", encoding="utf-8")
            r = verrou_fichiers.lecture_privee("sed -n 1,200p socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md", d, d)
            self.assertIsNotNone(r)                                                  # toujours refusé
            self.assertIn("(Read)", r)
            r = verrou_fichiers.lecture_privee("python3 -c 'open(\"socle/x.py\",\"w\")'", d, d)
            if r:                                                                    # témoin : un interprète, pas de voie de lecture
                self.assertNotIn("(Read)", r)



class OuIlLeRegarde(unittest.TestCase):
    """R1, R2 (ses mots) : où regarder la page, comment parler à l'assistant, une icône par ligne ; les faits de Remote
    Control tels que la documentation les dit (vérifiés le 07/12), jamais un réglage affirmé sans l'avoir vu."""

    def test_le_skill_canevas_porte_les_trois_lignes_et_le_choix(self):
        s = (ROOT / ".claude/skills/canevas/SKILL.md").read_text(encoding="utf-8")
        for repere in ("💻✖️ **Ordinateur éteint**", "📱 **Sur ton téléphone**", "🗣️ **Parle-moi plutôt que d'écrire**",
                       "`/remote-control`", "pas une clé d'API", "l'ordinateur reste allumé", "rien n'oblige à parler",
                       "c'est clair, dans mon navigateur", "c'est clair, sur\nmon téléphone", "N'affirme jamais qu'un réglage est actif"):
            self.assertIn(repere, s, repere)
        self.assertIn("`🥾 1️⃣ c'est clair · 2️⃣ explique-moi\nune case`", s)       # témoin : la question d'avant reste



class Lettres(unittest.TestCase):
    """R5 (ses mots : « qu'on parte sur des lettres dans ces propositions ») — GO 🔁 b et c du 07/12 : une liste de
    propositions en lettres, les keycaps pour la fin seulement ; ⓟ jamais seul."""

    def test_les_listes_de_propositions_sont_en_lettres(self):
        lire = lambda f: (ROOT / f).read_text(encoding="utf-8")  # noqa: E731
        c, i = lire(".claude/skills/canevas/SKILL.md"), lire(".claude/commands/installer.md")
        self.assertIn("une ou plusieurs lettres (ex. « A et C »)", c)
        self.assertIn("**ⓟ ne s'écrit jamais seul**", c)
        self.assertIn("une lettre de la\n     liste", i)
        for g in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            self.assertIn("s'écrivent **en lettres**", lire(g), g)
            self.assertIn("**Un contenu attendu ne se choisit pas**", lire(g), g)     # séance 10
        for f, t in ((".claude/skills/canevas/SKILL.md", c), (".claude/commands/installer.md", i)):
            self.assertNotIn("un numéro de la liste", t, f)                          # témoin : l'ancienne règle est partie
        self.assertNotIn("en lignes numérotées", i)

    def test_l_ecran_du_canevas_garde_le_p_entoure_avec_son_mot(self):
        import canevas
        self.assertEqual(canevas.ORIGINES["proposition"], "ⓟ proposition")


if __name__ == "__main__":
    unittest.main()
