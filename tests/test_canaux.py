"""Les canaux d'une publication viennent de sa stratégie, jamais d'une liste du moteur (C-034, 09/12/2026) : « la liste
des canaux vient de la stratégie de l'utilisateur […] `/editorial` la reprend au rangement, `/retours` y attache la
voie ». Le schéma ne connaissait que deux réseaux ; un blog, une fiche, une newsletter s'écrivaient hors schéma."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 9)


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": []}, self.d, J), self.d)
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)
        global editorial, fiches                                   # fiches lit l'instance à l'import
        import editorial
        import fiches
        self.socle, self.types = fiches.charger_schema(self.d)

    def strategie(self, canaux, statut="active", slug="lancement"):
        fm = {"type": "strategie", "statut": statut, "nom": "Le lancement", "decision": "dit le 09/12", "resume": "x",
              "cree": "2026-12-09", "maj": "2026-12-09", "canaux": canaux}
        p = self.d / "60-strategie" / f"{slug}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# Le lancement\n", encoding="utf-8")

    def contenu(self, nom, canal=None):
        p = self.d / editorial.BROUILLONS / f"{nom}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        if canal is None:                                          # l'arrière : un brouillon sans frontmatter
            p.write_text(f"# {nom}\n\nUn texte.\n", encoding="utf-8")
            return
        fm = {"type": "contenu", "statut": "brouillon", "canal": canal, "resume": "x", "cree": "2026-12-09", "maj": "2026-12-09"}
        p.write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# Un texte\n", encoding="utf-8")

    def erreurs_canal(self, canal):
        fm = {"type": "contenu", "statut": "brouillon", "canal": canal, "resume": "x", "cree": "2026-12-09", "maj": "2026-12-09"}
        return [e for e in fiches.erreurs(fm, self.socle, self.types) if e.startswith("canal")]

    def ranger(self, *arriere):
        sem, _ = editorial.semaine_visee(J)
        return editorial.preparer(self.d, {"semaine": sem, "arriere": list(arriere), "sans_post": "un test"}, J)


class Canaux(Base):
    # ── le schéma : une liste ouverte, une forme gardée ──
    def test_un_blog_une_newsletter_passent(self):
        for c in ("blog-monsite", "fiche-monsite", "newsletter", "linkedin", "x"):
            self.assertEqual(self.erreurs_canal(c), [], c)

    def test_la_forme_reste_gardee(self):
        for c in ("Blog Site", "linkedin ", "LinkedIn", "linkedin/marque"):
            self.assertTrue(self.erreurs_canal(c), c)                # témoin : un nom mal formé fait un canal de plus

    # ── la stratégie nomme ses canaux ; sans elle, rien n'est refusé ──
    def test_sans_canaux_declares_rien_n_est_refuse(self):
        self.strategie(None)
        self.contenu("post-blog", "blog-monsite")
        self.assertIsNone(fiches.canaux_declares(self.d))
        self.assertNotIn("canal hors stratégie", fiches.controler(self.d))

    def test_check_signale_un_canal_hors_strategie(self):
        self.strategie(["linkedin", "newsletter"])
        self.strategie(["blog-monsite"], statut="obsolete", slug="ancienne")   # une stratégie obsolète ne compte pas
        self.contenu("post-lettre", "newsletter")
        self.contenu("post-blog", "blog-monsite")
        hors = fiches.controler(self.d).get("canal hors stratégie", [])
        self.assertEqual(len(hors), 1)
        self.assertIn("post-blog", hors[0])

    def test_un_seul_canal_ecrit_sans_crochets(self):
        self.strategie("newsletter")                               # forme naturelle d'une liste d'un seul nom
        self.contenu("post-lettre", "newsletter")
        self.assertEqual(fiches.canaux_declares(self.d), {"newsletter"})
        self.assertNotIn("canal hors stratégie", fiches.controler(self.d))

    def test_une_strategie_aux_canaux_mal_formes_est_dite(self):
        fm = {"type": "strategie", "statut": "active", "nom": "n", "decision": "d", "resume": "x", "cree": "2026-12-09",
              "maj": "2026-12-09", "canaux": ["LinkedIn", "newsletter"]}
        self.assertTrue([e for e in fiches.erreurs(fm, self.socle, self.types) if e.startswith("canaux")])
        fm["canaux"] = ["linkedin", "newsletter"]
        self.assertFalse([e for e in fiches.erreurs(fm, self.socle, self.types) if e.startswith("canaux")])

    def test_l_historique_garde_son_canal(self):
        self.strategie(["linkedin"])                               # le réseau d'hier n'est plus dans la stratégie
        p = self.d / editorial.PUBLIES / "post-hier.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        fm = {"type": "contenu", "statut": "publie", "canal": "x", "publie_le": "2026-11-05", "resume": "x",
              "cree": "2026-11-01", "maj": "2026-11-05"}
        p.write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# Hier\n", encoding="utf-8")
        self.assertNotIn("canal hors stratégie", fiches.controler(self.d))
        self.contenu("post-ancien")
        _, ecr = self.ranger({"contenu": "post-ancien", "statut": "publie", "canal": "x", "publie_le": "2026-10-01"})
        self.assertEqual(ecr["post-ancien"][1]["canal"], "x")       # l'arrière range un publié d'hier sans le refuser

    # ── /editorial reprend la liste au rangement ──
    def test_arriere_sans_canal_est_refuse(self):
        self.strategie(["linkedin", "newsletter"])
        self.contenu("post-ancien")
        with self.assertRaises(editorial.Refus) as r:
            self.ranger({"contenu": "post-ancien", "statut": "brouillon"})
        self.assertIn("canal", str(r.exception))
        self.assertIn("linkedin, newsletter", str(r.exception))     # la liste de sa stratégie, jamais deviné

    def test_arriere_prend_le_seul_canal_de_sa_strategie(self):
        self.strategie(["newsletter"])
        self.contenu("post-ancien")
        _, ecr = self.ranger({"contenu": "post-ancien", "statut": "brouillon"})
        self.assertEqual(ecr["post-ancien"][1]["canal"], "newsletter")

    def test_rangement_refuse_un_canal_que_la_strategie_ne_nomme_pas(self):
        self.strategie(["linkedin"])
        self.contenu("post-ancien")
        with self.assertRaises(editorial.Refus) as r:
            self.ranger({"contenu": "post-ancien", "statut": "brouillon", "canal": "blog-monsite"})
        self.assertIn("aucune stratégie active ne le nomme", str(r.exception))
        self.assertFalse((self.d / editorial.BROUILLONS / "post-ancien.md").read_text(encoding="utf-8").startswith("---"))

    def test_l_ecran_dit_les_canaux(self):
        self.strategie(["linkedin", "newsletter"])
        self.contenu("post-blog", "blog-monsite")
        e = editorial.ecran(editorial.releve(self.d, J, avec_git=False))
        self.assertIn("📣 CANAUX     linkedin, newsletter", e)
        self.assertIn("hors de sa stratégie : post-blog", e)


class LaSurchargeParChamp(Base):
    """Retour du 10/12 : l'instance gardait une copie ENTIÈRE des schémas, figée à sa migration ; aucun changement du
    moteur ne l'atteignait sans geste à la main."""

    def copie(self, nom, retouche=lambda s: s):
        d = self.d / "migration/schema"
        d.mkdir(parents=True, exist_ok=True)
        (d / nom).write_text(retouche((ROOT / "schema" / nom).read_text(encoding="utf-8")), encoding="utf-8")

    def test_une_copie_ancienne_recoit_les_champs_neufs_du_moteur(self):
        self.copie("strategie.yml", lambda s: "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("canaux:")))
        _, types = fiches.charger_schema(self.d)
        self.assertIn("canaux", types["strategie"]["champs"])          # absent de sa copie, venu du moteur
        fm = {"type": "strategie", "statut": "active", "nom": "n", "decision": "d", "resume": "x", "cree": "2026-12-09",
              "maj": "2026-12-09", "canaux": ["LinkedIn"]}
        socle, types = fiches.charger_schema(self.d)
        self.assertTrue([e for e in fiches.erreurs(fm, socle, types) if e.startswith("canaux")])

    def test_un_champ_qu_elle_nomme_prime_et_null_le_retire(self):
        self.copie("contenu.yml", lambda s: s.replace('  projet:     { requis: false,', '  projet:     { requis: false, valeurs: [appli],'))
        socle, types = fiches.charger_schema(self.d)
        fm = {"type": "contenu", "statut": "brouillon", "canal": "newsletter", "projet": "autre", "resume": "x",
              "cree": "2026-12-09", "maj": "2026-12-09"}
        self.assertTrue([e for e in fiches.erreurs(fm, socle, types) if e.startswith("projet")])   # sa liste prime
        d = self.d / "migration/schema"
        (d / "contenu.yml").write_text("type: contenu\nchamps:\n  projet: null\n", encoding="utf-8")   # elle ne garde que ça
        socle, types = fiches.charger_schema(self.d)
        self.assertNotIn("projet", types["contenu"]["champs"])
        self.assertIn("canal", types["contenu"]["champs"])             # le reste vient du moteur
        self.assertEqual(types["contenu"]["statut"]["valeurs"], ["brouillon", "planifie", "publie", "abandonne"])

    def test_une_strategie_pas_active_est_nommee(self):
        self.strategie(["newsletter"], statut="validee")
        e = editorial.ecran(editorial.releve(self.d, J, avec_git=False))
        self.assertIn("des canaux attendent dans une stratégie pas active : 60-strategie/lancement.md (statut : validee)", e)
        self.assertIn("(statut : validee, `active` attendu)", " ".join(fiches.pas_actives(self.d, "newsletter")))
        self.assertEqual(fiches.pas_actives(self.d, "x"), [])                 # témoin : un autre canal


class Alias(Base):
    """Retour du 09/12 (soir, 2) : un champ renommé par l'instance revenait du moteur en double, son `requis` criait ;
    l'allègement avait demandé un script maison."""

    def ecrit(self, nom, texte):
        d = self.d / "migration/schema"
        d.mkdir(parents=True, exist_ok=True)
        (d / nom).write_text(texte, encoding="utf-8")

    def test_un_champ_renomme_remplace_celui_du_moteur(self):
        self.ecrit("contenu.yml", "type: contenu\nchamps:\n  support: {requis: true, alias: canal}\n")
        _, types = fiches.charger_schema(self.d)
        self.assertNotIn("canal", types["contenu"]["champs"])
        self.assertIn("support", types["contenu"]["champs"])
        self.ecrit("contenu.yml", "type: contenu\nchamps:\n  support: {requis: true}\n")
        _, types = fiches.charger_schema(self.d)
        self.assertIn("canal", types["contenu"]["champs"])               # témoin : sans alias, les deux restent

    def test_alleger_garde_les_ecarts_et_redonne_le_meme_schema(self):
        moteur = lambda n: (ROOT / "schema" / n).read_text(encoding="utf-8")
        self.ecrit("strategie.yml", moteur("strategie.yml"))                                    # copie identique
        self.ecrit("contenu.yml", moteur("contenu.yml").replace("  projet:     { requis: false,", "  projet:     { requis: false, valeurs: [appli],"))
        self.ecrit("lettre.yml", "type: lettre\nchemin: x\nstatut: {valeurs: [a]}\nchamps: {}\n")   # propre à l'instance
        avant = fiches.charger_schema(self.d)
        plan = fiches.alleger(self.d, ecrire=False)
        self.assertIn("− migration/schema/strategie.yml : identique au moteur, retiré", plan)
        self.assertIn("~ migration/schema/contenu.yml : garde champs.projet", plan)
        self.assertIn("= migration/schema/lettre.yml : un type propre à l'instance, gardé tel quel", plan)
        self.assertTrue((self.d / "migration/schema/strategie.yml").is_file())                 # le plan n'écrit rien
        fiches.alleger(self.d, ecrire=True)
        self.assertFalse((self.d / "migration/schema/strategie.yml").exists())
        reste = yaml.safe_load((self.d / "migration/schema/contenu.yml").read_text(encoding="utf-8"))
        self.assertEqual(list(reste), ["champs"])
        self.assertEqual(list(reste["champs"]), ["projet"])
        self.assertEqual(fiches.charger_schema(self.d), avant)                                 # le même schéma, allégé


class AnnexeDeStrategie(Base):
    """Retour de pose du 10/12 (C-034) : le planning sorti en annexe ne tenait que par une ligne de renvoi, et check ne
    disait ni une annexe orpheline ni un renvoi vers un fichier absent ; le slug d'une stratégie n'était écrit nulle part."""
    SLUG = "2026-12-08_lancement"

    def annexe(self, nom):
        p = self.d / fiches.ANNEXES_STRATEGIE / nom
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("| Semaine | Post |\n|---|---|\n| 50 | le lancement |\n", encoding="utf-8")

    def renvoi(self, nom):
        p = self.d / "60-strategie" / f"{self.SLUG}.md"
        p.write_text(p.read_text(encoding="utf-8") + f"\nLe planning : [annexe](annexes/{nom}).\n", encoding="utf-8")

    def constats(self):
        c = fiches.controler(self.d)
        return c.get("annexe sans stratégie", []), c.get("renvoi vers une annexe absente", [])

    def test_une_annexe_reliee_ne_dit_rien(self):
        self.strategie(["linkedin"], slug=self.SLUG)
        self.annexe(f"{self.SLUG}-planning.md")
        self.renvoi(f"{self.SLUG}-planning.md")
        self.assertEqual(self.constats(), ([], []))

    def test_une_annexe_orpheline_est_dite(self):
        self.strategie(["linkedin"], slug=self.SLUG)
        self.annexe(f"{self.SLUG}-planning.md")                    # aucune ligne de renvoi dans la stratégie
        orphelines, absents = self.constats()
        self.assertEqual(len(orphelines), 1, orphelines)
        self.assertIn(f"60-strategie/annexes/{self.SLUG}-planning.md", orphelines[0])
        self.assertEqual(absents, [])

    def test_un_renvoi_vers_une_annexe_absente_est_dit(self):
        self.strategie(["linkedin"], slug=self.SLUG)
        self.renvoi(f"{self.SLUG}-planning.md")                    # le fichier n'existe pas
        orphelines, absents = self.constats()
        self.assertEqual(orphelines, [])
        self.assertEqual(absents, [f"60-strategie/{self.SLUG}.md : annexes/{self.SLUG}-planning.md"])

    def test_l_annexe_d_un_autre_dossier_n_est_pas_un_renvoi(self):
        self.strategie(["linkedin"], slug=self.SLUG)
        self.renvoi(f"{self.SLUG}-planning.md")
        self.annexe(f"{self.SLUG}-planning.md")
        p = self.d / "60-strategie" / f"{self.SLUG}.md"            # rejoué sur une copie de l'instance le 10/12
        p.write_text(p.read_text(encoding="utf-8") + "\nLa trame : (`20-ventures/atelier/annexes/trame.md`).\n",
                     encoding="utf-8")
        self.assertEqual(self.constats(), ([], []))
        p.write_text(p.read_text(encoding="utf-8") + "\nEt `60-strategie/annexes/manque.md`.\n", encoding="utf-8")
        self.assertEqual(self.constats()[1], [f"60-strategie/{self.SLUG}.md : annexes/manque.md"])

    def test_le_slug_est_le_nom_du_fichier(self):
        texte = (ROOT / "schema" / "strategie.yml").read_text(encoding="utf-8")
        self.assertIn("<slug> = le nom du fichier sans .md, date comprise", texte)
        self.assertIn("annexes/<slug>-planning.md", texte)


if __name__ == "__main__":
    unittest.main()
