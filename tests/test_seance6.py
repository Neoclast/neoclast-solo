"""Séance d'essai 6 (05/12/2026, métier : traduction de textes anciens, formations en ligne, blog) — lot 1 du débrief.

- les publics « élèves » et « communauté » existent, et l'installation ne redemande pas des publics déjà dits ;
- le matin de l'installation ne propose que ce qu'il a nommé ;
- les remarques faites pendant l'installation sont gardées mot pour mot et reviennent au premier matin ;
- `--objectif` et `--resultat` n'écrivent jamais un chemin de fichier à la place de ses mots.
Témoins : un public inconnu refusé ; sans remarque, aucune ligne ; un fichier hors du temporaire refusé, rien d'écrit."""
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
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import brief_accueil  # noqa: E402
import done  # noqa: E402
import init  # noqa: E402
import instance  # noqa: E402
import objectif  # noqa: E402
import perso  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 5)
CAP = {"projets": [{"id": "traductions", "nom": "Mes traductions", "contexte": "professionnel", "description": "traduire"}]}
INSTALLER = (ROOT / ".claude/commands/installer.md").read_text(encoding="utf-8")


def creer(**rep):
    t = tempfile.TemporaryDirectory()
    d = Path(t.name).resolve() / "ada"
    init.appliquer(init.plan({**test_init.REP, **rep}, d, J), d)
    return t, d


class Publics(unittest.TestCase):
    def test_eleves_et_communaute_ouvrent_un_pitch(self):
        t, d = creer(amorce={"reponse": "Je traduis des textes anciens.", "public": ["communaute", "eleves"]})
        with t:
            self.assertIn("public : communaute\naussi : eleves\n", (d / "60-strategie/discours/reponses.md").read_text(encoding="utf-8"))

    def test_temoin_un_public_inconnu_est_refuse(self):
        with self.assertRaisesRegex(init.Refus, "amorce.public"):
            creer(amorce={"reponse": "x", "public": ["lecteurs-du-blog"]})

    def test_l_installation_ne_redemande_pas_et_ne_propose_qu_une_chose(self):
        for repere in ("Ses publics déjà dits ne se redemandent pas", "`eleves`", "`communaute`",
                       "une seule chose d'abord", "question devient une confirmation", "jamais\n       en liste à valider"):
            self.assertIn(repere, INSTALLER, repere)


class Remarques(unittest.TestCase):
    def test_les_remarques_de_l_installation_reviennent_au_premier_matin(self):
        dites = ["Tu m'as reposé une question à laquelle j'avais répondu.", "Pourquoi trois priorités ?"]
        t, d = creer(modules=[], priorites=[], cap=CAP, remarques=dites)
        with t:
            ecran = brief_accueil.accueil(d)
            self.assertIn("📝 Tes remarques sur l'installation (2)", ecran)
            for x in dites:
                self.assertIn(f"« {x} »", ecran)
            self.assertIn("/contribute", ecran)

    def test_temoin_sans_remarque_aucune_ligne(self):
        t, d = creer(modules=[], priorites=[], cap=CAP)
        with t:
            self.assertNotIn("📝", brief_accueil.accueil(d))
        self.assertEqual(brief_accueil.remarques({"remarques": ["", "  "]}), [])

    def test_la_commande_ecrit_la_cle(self):
        self.assertIn('`remarques: ["…", "…"]`', INSTALLER)


class TexteDit(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.f = Path(self.t.name) / "dit.txt"
        self.f.write_text("Je verrai que c'est réussi\nquand ils commentent.", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_un_fichier_de_travail_se_lit_le_texte_reste_le_texte(self):
        self.assertEqual(instance.texte_dit(str(self.f), "--objectif"), "Je verrai que c'est réussi\nquand ils commentent.")
        self.assertEqual(instance.texte_dit("mes élèves progressent", "--objectif"), "mes élèves progressent")
        self.assertEqual(instance.texte_dit("/nulle/part.txt", "--objectif"), "/nulle/part.txt")   # pas un fichier : du texte

    def test_temoin_un_fichier_hors_du_temporaire_est_refuse(self):
        with self.assertRaisesRegex(PermissionError, "au lieu de ses mots"):
            instance.texte_dit("/etc/hosts", "--objectif")


class ObjectifEtFin(unittest.TestCase):
    def setUp(self):
        self.t, self.d = creer(modules=[], priorites=[], cap=CAP)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()
        self.f = self.d.parent / "objectif.txt"
        self.f.write_text("Ma communauté vit et commente.", encoding="utf-8")

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def nouveau(self, valeur):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            code = objectif.main(["nouveau", "communaute", "--projet", "traductions", "--objectif", valeur, "--racine", str(self.d)])
        return code, o.getvalue()

    def test_l_objectif_donne_par_fichier_garde_ses_mots(self):
        self.assertEqual(self.nouveau(str(self.f))[0], 0)
        plan = (self.d / "objectifs/communaute/objectif.yml").read_text(encoding="utf-8")
        self.assertIn('objectif: "Ma communauté vit et commente."', plan)
        self.assertNotIn(str(self.f), plan)

    def test_temoin_un_fichier_hors_du_temporaire_n_ecrit_rien(self):
        code, sortie = self.nouveau("/etc/hosts")
        self.assertEqual(code, 1, sortie)
        self.assertIn("au lieu de ses mots", sortie)
        self.assertFalse((self.d / "objectifs/communaute").exists())

    def test_la_fin_declaree_par_fichier_garde_ses_mots(self):
        s = self.d / ".claude/skills/traduire"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: traduire\ndescription: banc\n---\n", encoding="utf-8")
        perso.inscrire(self.d, ".claude/skills/traduire", "traduire", "propre à l'utilisateur")
        with contextlib.redirect_stdout(io.StringIO()) as o:
            code = done._main(["traduire", "--resultat", str(self.f), "--racine", str(self.d)])
        self.assertEqual(code, 0, o.getvalue())
        self.assertIn("fin déclarée · Ma communauté vit et commente.", o.getvalue())
        self.assertNotIn(str(self.f), (self.d / "journal/commandes.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
