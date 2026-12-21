"""La boucle de retour des publications (C-034, 09/12/2026) : « ces posts vont apporter des statistiques […] qui vont
devoir être aussi analysées » ; « peu importe les outils ». Aucun chiffre deviné, un canal illisible jamais compté
zéro, une décision par publication ; l'inventaire est celui de `/editorial`."""
from __future__ import annotations

import contextlib
import io
import json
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
import retours  # noqa: E402
import test_init  # noqa: E402
import test_okr  # noqa: E402

J = date(2026, 12, 9)
POSTS = {"post-01-la-promesse": {"statut": "publie", "publie_le": "2026-12-01", "lien": "https://reseau.exemple/p/1"},
         "post-02-le-dimanche": {"statut": "publie", "publie_le": "2026-12-05", "lien": "https://www.autre.exemple/x/2",
                                 "canal": "la lettre du club"},
         "post-03-brouillon": {"statut": "brouillon"}}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": []}, self.d, J), self.d)
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)
        p = self.d / retours.PUBLIES
        p.mkdir(parents=True, exist_ok=True)
        for nom, fm in POSTS.items():
            (p / f"{nom}.md").write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# Un post\n", encoding="utf-8")

    def cli(self, *a, dit=None, le=J):
        a = list(a)
        if dit is not None:
            f = Path(self.t.name) / "dit.yml"
            f.write_text(yaml.safe_dump(dit, allow_unicode=True), encoding="utf-8")
            a += ["--dit", str(f)]
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            code = retours.main([*a, "--racine", str(self.d), "--date", le.isoformat()])
        return code, s.getvalue()

    def journal(self):
        return retours.journal(self.d)


class LInventaireEstCeluiDeLEditorial(Base):
    def test_les_publications_rangees_par_canal_et_ce_qui_est_du(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        self.assertIn("2 publication(s), 2 relevé(s) dû(s)", out)
        self.assertIn("reseau.exemple", out)                                    # le canal lu dans l'adresse
        self.assertIn("la lettre du club", out)                                 # ou dans le frontmatter
        self.assertIn("⏰ post-01-la-promesse (publié le 2026-12-01) : jamais relevé", out)
        self.assertNotIn("post-03-brouillon", out)                              # témoin : un brouillon n'est pas publié


class AucunChiffreDevine(Base):
    def test_un_releve_avec_sa_source_puis_une_decision(self):
        code, out = self.cli(dit={"releves": [{"contenu": "post-01-la-promesse", "source": "capture du 09/12",
                                               "chiffres": {"vues": 1240, "reactions": 37, "commentaires": 6}}],
                                  "decisions": [{"contenu": "post-01-la-promesse", "decision": "garder",
                                                 "pourquoi": "la question en fin de post fait commenter"}]})
        self.assertEqual(code, 0, out)
        out = self.cli()[1]
        self.assertIn("✓ post-01-la-promesse (publié le 2026-12-01) : commentaires 6 · reactions 37 · vues 1240 "
                      "(capture du 09/12, le 2026-12-09) → on garde", out)
        self.assertIn("⏰", self.cli(le=date(2026, 12, 16))[1].split("post-01")[0][-4:])  # 7 jours plus tard : dû

    def test_refus_sans_rien_ecrire(self):
        cas = {"source": {"releves": [{"contenu": "post-01-la-promesse", "chiffres": {"vues": 3}}]},
               "jamais deviné": {"releves": [{"contenu": "post-01-la-promesse", "chiffres": {"vues": -1}, "source": "s"}]},
               "n'est pas une publication rangée": {"releves": [{"contenu": "post-03-brouillon", "chiffres": {"vues": 1},
                                                                 "source": "s"}]},
               "garder · ajuster": {"decisions": [{"contenu": "post-01-la-promesse", "decision": "booster", "pourquoi": "x"}]},
               "pourquoi": {"decisions": [{"contenu": "post-01-la-promesse", "decision": "attendre"}]},
               "plus tard qu'aujourd'hui": {"releves": [{"contenu": "post-01-la-promesse", "chiffres": {"vues": 1},
                                                         "source": "s", "le": "2026-12-31"}]}}
        for attendu, dit in cas.items():
            with self.subTest(attendu):
                code, out = self.cli(dit=dit)
                self.assertEqual(code, 1, out)
                self.assertIn(attendu, out)
        self.assertEqual(self.journal(), [])

    def test_un_canal_illisible_est_dit_jamais_zero(self):
        self.cli(dit={"releves": [{"contenu": "post-02-le-dimanche", "illisible": "la lettre n'a pas de statistiques"}]})
        out = self.cli()[1]
        self.assertIn("illisible : la lettre n'a pas de statistiques", out)
        self.assertNotIn("vues 0", out)


class LExportDuReseau(Base):
    def test_relie_par_l_adresse_et_les_colonnes_chiffrees(self):
        f = Path(self.t.name) / "export.csv"
        f.write_text("URL,Impressions,Réactions,Titre\nhttps://reseau.exemple/p/1/,1 240,37,La promesse\n"
                     "https://ailleurs.exemple/9,5,1,Autre\n", encoding="utf-8")
        code, out = self.cli("--csv", str(f), "--source", "export du 09/12")
        self.assertEqual(code, 0, out)
        self.assertIn("1 relevé(s)", out)
        self.assertIn("1 ligne(s) du fichier sans publication rangée", out)
        self.assertEqual(self.journal()[0]["chiffres"], {"impressions": 1240, "reactions": 37})
        sans = Path(self.t.name) / "sans.csv"
        sans.write_text("Titre,Vues\nLa promesse,3\n", encoding="utf-8")
        self.assertIn("aucune colonne d'adresse", self.cli("--csv", str(sans), "--source", "x")[1])   # témoin


class LaBoucleEstPosee(unittest.TestCase):
    def test_editorial_hebdo_et_le_module_y_menent(self):
        self.assertIn("/editorial retour", (ROOT / ".claude/commands/editorial.md").read_text(encoding="utf-8"))
        self.assertIn("/editorial retour", (ROOT / ".claude/commands/weekly-routine.md").read_text(encoding="utf-8"))
        m = yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))
        self.assertIn("retours", json.dumps(m, ensure_ascii=False))


class LaBouclePoseeUneFois(Base):
    """Troisième tranche (09/12, « go pour les 4 points ») : « une commande quotidienne ou hebdomadaire, du moins quand
    je le souhaite » ; « une API ou un MCP […] ou […] Chrome » — choisis une fois, gardés."""

    def test_le_rythme_fait_le_du_quotidien_hebdomadaire_a_la_demande(self):
        self.cli(dit={"releves": [{"contenu": "post-01-la-promesse", "chiffres": {"vues": 9}, "source": "capture"}]})
        lendemain = date(2026, 12, 10)
        self.assertIn("rythme à choisir", self.cli(le=lendemain)[1])
        self.assertNotIn("⏰ post-01", self.cli(le=lendemain)[1])        # témoin : sans rythme, 7 jours (l'ancien calcul)
        self.assertEqual(self.cli("--rythme", "quotidien")[0], 0)
        out = self.cli(le=lendemain)[1]
        self.assertIn("· rythme : quotidien", out)
        self.assertIn("⏰ post-01-la-promesse", out)                     # quotidien : dû dès le lendemain
        self.cli("--rythme", "demande")
        self.assertNotIn("⏰ post-01", self.cli(le=date(2027, 3, 1))[1])  # à la demande : jamais relancé…
        self.assertIn("⏰ post-02-le-dimanche", self.cli(le=date(2027, 3, 1))[1])   # …sauf ce qui n'a jamais été relevé

    def test_la_voie_de_chaque_canal_gardee_dans_l_ordre_de_c034(self):
        self.assertEqual(list(retours.VOIES), ["api", "export", "navigateur", "copie"])
        out = self.cli()[1]
        self.assertIn("reseau.exemple — voie à choisir, après sa documentation officielle : API ou MCP officiel · export du réseau · "
                      "ton navigateur", out)
        code, out = self.cli("--rythme", "hebdomadaire", "--voie", "reseau.exemple=export",
                             "--voie", "la lettre du club=copie", "--doc", "reseau.exemple=https://aide.reseau.exemple/stats",
                             "--doc", "la lettre du club=https://aide.lettre.exemple/export")
        self.assertEqual(code, 0, out)
        out = self.cli()[1]
        self.assertIn("reseau.exemple — voie : export du réseau", out)
        self.assertIn("la lettre du club — voie : copie ou capture", out)
        self.cli("--voie", "reseau.exemple=api")                         # changer une voie garde le reste
        r = retours.reglages(self.d)
        self.assertEqual({k: r[k] for k in ("rythme", "depuis", "voies")}, {"rythme": "hebdomadaire", "depuis": "2026-12-09",
                         "voies": {"reseau.exemple": "api", "la lettre du club": "copie"}})

    def test_refus_sans_rien_ecrire(self):
        for a, attendu in ((["--rythme", "chaque heure"], "quotidien · hebdomadaire · demande"),
                           (["--voie", "reseau.exemple=export", "--doc", "reseau.exemple=https://aide.exemple/stats"],
                            "--rythme d'abord"),
                           (["--rythme", "quotidien", "--voie", "reseau.exemple=scraping"], "la voie parmi"),
                           (["--rythme", "quotidien", "--voie", "=export"], "--voie <canal>=<voie>")):
            with self.subTest(a):
                code, out = self.cli(*a)
                self.assertEqual(code, 1, out)
                self.assertIn(attendu, out)
        self.assertFalse((self.d / retours.CONFIG).exists())

    def test_la_voix_rejoint_le_canal_le_public_et_le_pilier(self):
        f = self.d / retours.PUBLIES / "post-01-la-promesse.md"
        f.write_text("---\n" + yaml.safe_dump({**POSTS["post-01-la-promesse"], "pilier": "les coulisses",
                                                "voix": "je, en confidence"}, allow_unicode=True) + "---\n", encoding="utf-8")
        self.assertIn("[pilier : les coulisses · voix : je, en confidence]", self.cli()[1])
        self.assertNotIn("[", self.cli()[1].split("post-02")[1].split("\n")[0])   # témoin : rien dit, rien montré

    def test_le_rythme_quotidien_entre_dans_les_routines_du_matin(self):
        import brief
        with mock.patch.object(brief, "avec", lambda root, m: m == "marketing"):
            self.assertEqual(brief.routines_dues(self.d, J, None), [])              # témoin : aucun rythme choisi
            self.cli("--rythme", "hebdomadaire")
            self.assertEqual(brief.routines_dues(self.d, J, None), [])              # hebdomadaire : c'est /weekly-routine
            self.cli("--rythme", "quotidien")
            r = brief.routines_dues(self.d, J, None)
        self.assertEqual([(x["id"], x["commande"]) for x in r], [("RETOURS", "/editorial retour")])
        self.assertIn("2 publication(s) à relever", r[0]["titre"])

    def test_un_journal_abime_ne_fait_jamais_tomber_le_matin(self):
        import brief
        self.cli("--rythme", "quotidien")
        f = self.d / retours.JOURNAL
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('{"quoi": "releve"\n{"sans": "contenu"}\n', encoding="utf-8")
        with mock.patch.object(brief, "avec", lambda root, m: m == "marketing"):
            self.assertEqual(brief.routines_dues(self.d, J, None), [])        # pas d'exception : la routine se tait


class LaDocumentationAvantLaVoie(Base):
    """Le signal du 09/12 au soir : « dès qu'on en ajoute un, il doit aller lire […] la documentation », puis « me
    recommander ce qui est le plus sûr » — après un réglage proposé sur une page d'aide périmée."""

    def test_une_voie_sans_documentation_lue_est_refusee_sans_rien_ecrire(self):
        code, out = self.cli("--rythme", "hebdomadaire", "--voie", "reseau.exemple=export")
        self.assertEqual(code, 1, out)
        self.assertIn("reseau.exemple : lis d'abord sa documentation officielle", out)
        self.assertIn("recommande le plus sûr", out)
        self.assertFalse((self.d / retours.CONFIG).exists())
        for doc in ("reseau.exemple=un blog", "reseau.exemple=http://aide.exemple/x", "=https://aide.exemple/stats"):
            with self.subTest(doc):
                self.assertEqual(self.cli("--rythme", "hebdomadaire", "--doc", doc)[0], 1)
        self.assertIn("jamais datée plus tard", self.cli("--rythme", "hebdomadaire", "--doc", "reseau.exemple=https://aide.exemple/stats",
                                                          "--lu-le", "2027-01-01")[1])
        self.assertFalse((self.d / retours.CONFIG).exists())

    def test_la_documentation_citee_garde_la_voie_puis_se_relit_a_90_jours(self):
        code, out = self.cli("--rythme", "hebdomadaire", "--voie", "reseau.exemple=export",
                             "--doc", "reseau.exemple=https://aide.reseau.exemple/statistiques")
        self.assertEqual(code, 0, out)
        self.assertIn("reseau.exemple → export du réseau (documentation lue le 2026-12-09)", out)
        self.assertIn("reseau.exemple — voie : export du réseau (documentation lue le 2026-12-09 : "
                      "https://aide.reseau.exemple/statistiques)", self.cli()[1])
        tard = date(2027, 3, 20)
        self.assertIn("⏳ documentation lue le 2026-12-09, à relire avant le prochain relevé", self.cli(le=tard)[1])
        code, out = self.cli("--voie", "reseau.exemple=api", le=tard)
        self.assertEqual(code, 1, out)
        self.assertIn("(la lecture du 2026-12-09 a plus de 90 jours)", out)
        self.assertEqual(self.cli("--voie", "reseau.exemple=api", "--doc", "reseau.exemple=context7 reseau-api", le=tard)[0], 0)

    def test_une_voie_d_avant_reste_et_se_signale(self):
        f = self.d / retours.CONFIG
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("rythme: hebdomadaire\nvoies:\n  reseau.exemple: export\ndepuis: '2026-12-09'\n", encoding="utf-8")
        out = self.cli()[1]
        self.assertIn("reseau.exemple — voie : export du réseau — 📖 documentation officielle à lire et citer", out)
        self.assertEqual(retours.reglages(self.d)["voies"], {"reseau.exemple": "export"})     # témoin : rien n'est perdu
        for f in (self.d / retours.PUBLIES).glob("*.md"):
            f.unlink()
        self.assertIn("reseau.exemple — voie : export du réseau — 📖", self.cli()[1])      # sans publication aussi

    def test_la_commande_dit_le_plus_sur_d_abord(self):
        t = (ROOT / ".claude/commands/editorial.md").read_text(encoding="utf-8")    # 10/12 : `/editorial retour`
        self.assertIn("tu lis sa documentation officielle", t)
        self.assertIn("Ta reco nomme d'abord le plus sûr", t)


class LeRetourDePose(Base):
    """Retour de pose dans l'instance (09/12, soir) : « un même réseau porte plusieurs voix » ; « un canal illisible
    par décision ne peut pas se poser une fois »."""
    DOC = "--doc"

    def test_un_canal_est_reseau_et_compte(self):
        p = self.d / retours.PUBLIES
        (p / "post-04-la-marque.md").write_text("---\n" + yaml.safe_dump({"statut": "publie", "publie_le": "2026-12-06",
            "lien": "https://reseau.exemple/p/4", "compte": "marque"}, allow_unicode=True) + "---\n", encoding="utf-8")
        out = self.cli()[1]
        self.assertIn("\nreseau.exemple/marque — ", out)
        self.assertIn("\nreseau.exemple — ", out)                                      # témoin : sans compte, le réseau seul
        code, out = self.cli("--rythme", "hebdomadaire", "--voie", "reseau.exemple/marque=export",
                             self.DOC, "reseau.exemple/marque=https://aide.reseau.exemple/pages")
        self.assertEqual(code, 0, out)
        code, out = self.cli("--voie", "reseau.exemple-marque=export", self.DOC, "reseau.exemple-marque=https://aide.reseau.exemple/x")
        self.assertEqual(code, 1, out)
        self.assertIn("ni ses contenus ni ses stratégies actives ne nomment ce canal", out)   # un nom inventé est refusé
        self.assertIn("reseau.exemple/marque", out)                                     # et les noms connus sont dits

    def test_un_brouillon_suffit_a_nommer_un_canal(self):
        b = self.d / retours.BROUILLONS
        b.mkdir(parents=True, exist_ok=True)
        (b / "x-fil-01.md").write_text("---\nstatut: brouillon\ncanal: x\n---\n", encoding="utf-8")
        self.assertIn("x", retours.nommes(self.d))
        self.assertEqual(self.cli("--rythme", "hebdomadaire", "--voie", "x=copie", self.DOC, "x=https://aide.x.exemple/stats")[0], 0)

    def test_illisible_par_decision_se_pose_une_fois(self):
        code, out = self.cli("--rythme", "hebdomadaire", "--illisible", "la lettre du club=le suivi est coupé (décision RGPD du 09/12)")
        self.assertEqual(code, 0, out)
        out = self.cli(le=date(2027, 1, 30))[1]
        self.assertIn("la lettre du club — illisible, par décision : le suivi est coupé (décision RGPD du 09/12)", out)
        self.assertIn("✓ post-02-le-dimanche", out)                                     # jamais compté dû
        self.assertNotIn("⏰ post-02", out)
        self.assertIn("⏰ post-01-la-promesse", out)                                     # témoin : l'autre canal reste dû
        self.assertEqual(self.cli("--illisible", "la lettre du club=")[0], 1)            # sans pourquoi : refusé
        self.cli("--voie", "la lettre du club=copie", self.DOC, "la lettre du club=https://aide.lettre.exemple/stats")
        self.assertNotIn("la lettre du club", retours.reglages(self.d)["illisibles"])   # une voie la remplace


class LeRetourDePoseDeLaNuit(Base):
    """Retour de pose (09/12, nuit) : « un canal illisible par décision ne se pose pas avant son premier contenu » ;
    « aucune option pour retirer une voie devenue orpheline »."""
    DOC = "--doc"

    def strategie(self, canaux):
        p = self.d / "60-strategie" / "lancement.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        fm = {"type": "strategie", "statut": "active", "nom": "Le lancement", "canaux": canaux, "resume": "x",
              "cree": "2026-12-09", "maj": "2026-12-09"}
        p.write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# Le lancement\n", encoding="utf-8")

    def test_un_canal_de_sa_strategie_se_pose_avant_son_premier_contenu(self):
        pose = ("--rythme", "hebdomadaire", "--illisible", "newsletter=le suivi est coupé (décision RGPD du 09/12)")
        self.assertEqual(self.cli(*pose)[0], 1)                                   # témoin : aucun contenu, aucune stratégie
        self.strategie(["newsletter", "reseau.exemple"])
        code, out = self.cli(*pose)
        self.assertEqual(code, 0, out)
        self.assertIn("newsletter", retours.reglages(self.d)["illisibles"])
        code, out = self.cli("--voie", "reseau.exemple/marque=export", self.DOC, "reseau.exemple/marque=https://aide.reseau.exemple/p")
        self.assertEqual(code, 0, out)                                            # la voix d'un réseau nommé : connue
        self.assertEqual(self.cli("--voie", "blog-ailleurs=copie", self.DOC, "blog-ailleurs=https://aide.exemple")[0], 1)

    def test_une_strategie_pas_active_est_nommee_dans_le_refus(self):
        self.strategie(["newsletter"])
        p = self.d / "60-strategie" / "lancement.md"
        p.write_text(p.read_text(encoding="utf-8").replace("statut: active", "statut: validee"), encoding="utf-8")
        code, out = self.cli("--rythme", "hebdomadaire", "--illisible", "newsletter=le suivi est coupé")
        self.assertEqual(code, 1, out)
        self.assertIn("une stratégie le nomme, mais elle n'est pas active : 60-strategie/lancement.md (statut : validee", out)

    def test_une_voie_orpheline_se_signale_et_se_retire(self):
        b = self.d / retours.BROUILLONS
        b.mkdir(parents=True, exist_ok=True)
        (b / "x-fil-01.md").write_text("---\nstatut: brouillon\ncanal: x\n---\n", encoding="utf-8")
        self.cli("--rythme", "hebdomadaire", "--voie", "x=copie", self.DOC, "x=https://aide.x.exemple/stats")
        self.assertNotIn("🧹", self.cli()[1])                                    # témoin : un contenu la porte
        (b / "x-fil-01.md").unlink()
        self.assertIn('🧹 x — aucune publication ni stratégie ne nomme ce canal : `retours --retirer "x"`', self.cli()[1])
        self.assertEqual(self.cli("--retirer", "y")[0], 1)                       # rien sous ce nom : refusé
        code, out = self.cli("--retirer", "x")
        self.assertEqual(code, 0, out)
        r = retours.reglages(self.d)
        self.assertNotIn("x", r["voies"])
        self.assertNotIn("x", r["docs"])
        self.assertNotIn("🧹", self.cli()[1])


class LeDeclencheurEstLaStrategie(test_okr.Base):
    """C-034, point 1 : « Solo doit être assez intelligent pour comprendre que là on est dans une stratégie, il a
    compris qu'il y allait avoir des posts » — et point 2 : la boucle nourrit la revue de sprint."""

    def setUp(self):
        super().setUp()
        self.poser_okr()
        f = self.d / "strategie" / "ateliers.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("# La stratégie\n\nUn post par semaine.\n", encoding="utf-8")

    def test_rattacher_une_strategie_appelle_la_boucle(self):
        out = self.cli(test_okr.o, "strategie", "remplir", "strategie/ateliers.md")[1]
        self.assertIn("📈 Une stratégie qui publie (posts, articles, lettres, quel que soit le réseau) appelle la boucle", out)
        self.assertIn("retours --rythme quotidien|hebdomadaire|demande", out)
        out = self.cli(test_okr.o, "strategie", "remplir", "https://claude.ai/artifact/strategie-fictive")[1]
        self.assertNotIn("📈", out)                                     # témoin : garder le lien de sa page, rien de plus

    def test_la_revue_de_sprint_due_met_les_retours_au_matin(self):
        import brief
        o = test_okr.o
        with contextlib.redirect_stdout(io.StringIO()):
            o.main(["sprint", "remplir", "ouvrir", "--but", "publier", "--racine", str(self.d),
                    "--date", test_okr.J.isoformat()])
        p = self.d / retours.PUBLIES
        p.mkdir(parents=True, exist_ok=True)
        (p / "post-01.md").write_text("---\nstatut: publie\nlien: https://reseau.exemple/1\n---\n", encoding="utf-8")
        with mock.patch.object(brief, "avec", lambda root, m: m == "marketing"):
            self.assertEqual(brief.routines_dues(self.d, date(2026, 12, 10), None), [])   # témoin : sprint en cours
            r = brief.routines_dues(self.d, date(2026, 12, 23), None)                     # fini le 21, revue pas faite
        self.assertEqual([x["id"] for x in r], ["RETOURS"])
        self.assertIn("1 publication(s) à relever, avant la revue du sprint de l'OKR « remplir »", r[0]["titre"])
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            retours.main(["--racine", str(self.d), "--date", "2026-12-23"])
        self.assertIn("🏁 la revue du sprint de l'OKR « remplir » attend", s.getvalue())
        self.assertTrue(o.point(self.d, "remplir", date(2026, 12, 23))["sprint"].startswith("🏁 sprint 1"))   # le paquet, intact


class LesTextesPosentLaBoucle(unittest.TestCase):
    def test_objectif_canevas_et_editorial_le_disent(self):
        lire = lambda r: (ROOT / r).read_text(encoding="utf-8")
        self.assertIn("Une stratégie qui publie pose sa boucle de retour dans le même tour", lire(".claude/commands/okr.md"))
        self.assertIn("Une revue d'un OKR qui\n    publie passe d'abord par `/editorial retour`", lire(".claude/commands/okr.md"))
        self.assertIn("Un OKR qui se joue en publiant", lire(".claude/skills/canevas/SKILL.md"))
        self.assertIn("API ou MCP · export · navigateur · copie, dans cet ordre", lire(".claude/commands/editorial.md"))
        self.assertIn("### Poser la boucle", lire(".claude/commands/editorial.md"))


if __name__ == "__main__":
    unittest.main()
