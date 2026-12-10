"""Le questionnaire écoute (séance d'essai du 04/12/2026) : ce que l'utilisateur dit de sa priorité n° 1 est écrit par
l'installation elle-même, jamais « à la main après ».

- le rythme d'un projet (ses jours, ses heures) arrive dans le cap et à l'accueil du premier matin ;
- un statut de travail dit avec ses mots s'affiche tel quel ;
- les publics « pair » et « institution » existent ;
- la commande porte les règles d'écoute."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import boussole  # noqa: E402
import brief_accueil  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

RYTHME = "lundi et jeudi de 18 h à 19 h 30, environ 6 heures par semaine"
PROJET = {"id": "atelier", "nom": "Mon atelier", "contexte": "personnel", "description": "préparer mes séances"}


def creer(**rep):
    t = tempfile.TemporaryDirectory()
    d = Path(t.name).resolve() / "ada"
    init.appliquer(init.plan({**test_init.REP, **rep}, d, date(2026, 12, 4)), d)
    return t, d


class Rythme(unittest.TestCase):
    def test_le_rythme_dit_arrive_dans_le_cap_et_a_l_accueil(self):
        t, d = creer(cap={"projets": [{**PROJET, "rythme": RYTHME}]})
        with t:
            cap = boussole.lire_cap(d)
            self.assertEqual(cap["projets"][0]["rythme"], RYTHME)
            self.assertIn(f"rythme : {RYTHME}", (d / "00-boussole/cap.md").read_text(encoding="utf-8"))
            self.assertIn(f"quand : {RYTHME}", brief_accueil.accueil(d))

    def test_temoin_sans_rythme_rien_n_est_invente(self):
        t, d = creer(cap={"projets": [PROJET]})
        with t:
            self.assertNotIn("rythme", (d / "00-boussole/cap.md").read_text(encoding="utf-8"))
            self.assertNotIn("quand :", brief_accueil.accueil(d))

    def test_un_rythme_qui_n_est_pas_un_texte_est_refuse(self):
        t, d = creer(cap={"projets": [PROJET]})
        with t:
            p = d / "00-boussole/cap.md"
            p.write_text(p.read_text(encoding="utf-8").replace("  nom: Mon atelier\n", "  nom: Mon atelier\n  rythme: [lundi]\n"), encoding="utf-8")
            with self.assertRaisesRegex(boussole.Refus, "rythme"):
                boussole.lire_cap(d)


class SesMots(unittest.TestCase):
    def test_un_statut_dit_avec_ses_mots_s_affiche_tel_quel(self):
        t, d = creer(travail="sans emploi, en recherche ; encadrant bénévole à côté")
        with t:
            self.assertIn("sans emploi, en recherche ; encadrant bénévole à côté", brief_accueil.accueil(d))

    def test_temoin_un_statut_de_la_liste_garde_son_libelle(self):
        t, d = creer(travail="freelance")
        with t:
            self.assertIn("Freelance", brief_accueil.accueil(d))


class Publics(unittest.TestCase):
    def test_pair_et_institution_ouvrent_un_pitch(self):
        t, d = creer(amorce={"reponse": "J'encadre des séances.", "public": ["pair", "institution"]})
        with t:
            self.assertIn("public : pair\naussi : institution\n", (d / "60-strategie/discours/reponses.md").read_text(encoding="utf-8"))

    def test_chaque_public_du_moteur_est_nomme_par_la_commande(self):
        texte = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")
        for f in sorted((ROOT / "templates/discours/publics").glob("*.md")):
            self.assertIn(f"`{f.stem}`", texte, f.stem)


class Regles(unittest.TestCase):
    def test_la_commande_porte_les_regles_d_ecoute(self):
        # le premier skill naît au premier lancement (lot 1 du canevas, 04/12) : ses règles suivent le texte dans le skill natif
        texte = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8") + (ROOT / ".claude/skills/canevas/SKILL.md").read_text(encoding="utf-8")
        for repere in ("Le questionnaire écoute", "Dire le but d'abord", "Relire avant de demander", "Ses mots priment",
                       "`rythme`", "Dire franchement ce que le moteur ne porte pas", "Numéroter comme il les entend",
                       "sans emploi", "Parler sa langue", "rien n'est définitif", "Sept règles", "Son premier skill à lui", "tu viens de créer ton premier skill", "perso inscrire",
                       "se sert d'abord de ce qui existe", "si quelque chose ne fonctionne pas", "L'améliorer"):
            self.assertIn(repere, texte, repere)


if __name__ == "__main__":
    unittest.main()
