"""Le premier projet verrouillé (23/12/2026) : comprendre la page de son assistant, valider son projet, y greffer le
premier skill — dans cet ordre, relancé à chaque ouverture, sans jamais gêner un assistant déjà au travail."""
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
import canevas  # noqa: E402
import init  # noqa: E402
import perso  # noqa: E402
import premier_contact  # noqa: E402
import premier_projet as pp  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 23)
CAP = {"projets": [{"id": "recueil", "nom": "Mon recueil", "contexte": "professionnel", "description": "publier un recueil"},
                   {"id": "ateliers", "nom": "Mes ateliers", "contexte": "professionnel", "description": "x"}]}


class Parcours(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], "cap": CAP}, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def dire(self, f, *a):
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(s):
            code = f(list(a))
        return code, s.getvalue()

    def skill(self, nom, *plus):
        (self.d / ".claude/skills" / nom).mkdir(parents=True, exist_ok=True)
        (self.d / ".claude/skills" / nom / "SKILL.md").write_text(f"---\nname: {nom}\ndescription: x\n---\n", encoding="utf-8")
        return self.dire(perso.main, "inscrire", f".claude/skills/{nom}", "--quoi", "q", "--pourquoi", "p", *plus)

    def cases(self, **plus):
        return {k: ["une ligne"] for k in canevas.CLES} | {
            "coute": ["2 heures par semaine, 0 €"],
            "fais": [{"texte": "Comparer les versions", "execute": pp.A_CREER, "origine": "proposition"}]} | plus

    def poser(self, **plus):
        canevas.poser(self.d, "recueil", {"projet": "recueil", "nom": "Mon recueil", "intro": "Finir ce recueil",
                                          "dimension": "reference", "cases": self.cases(**plus)}, J)

    def test_de_bout_en_bout(self):
        code, s = self.skill("comparer")                                    # le défaut du 22/12 : le skill d'abord
        self.assertEqual(code, 1)
        self.assertIn("étape 1 sur 3 d'abord", s)
        self.assertEqual(perso.lire(self.d), [])                            # rien n'est écrit
        self.assertTrue((self.d / ".claude/skills/comparer/SKILL.md").is_file())   # et rien n'est perdu
        _, s = self.dire(pp.main)
        self.assertIn("étape 1 sur 3", s)
        self.assertLess(s.index("pose la première vue de son projet"), s.index("canevas page --ouvrir"))   # la page montre les deux
        self.assertEqual(self.dire(pp.main, "compris", "B", "A")[0], 2)     # la page n'a pas été montrée
        self.assertEqual(self.dire(pp.main, "valider")[0], 2)               # une étape ne se saute pas
        canevas.page(self.d, J)
        code, s = self.dire(pp.main, "compris", "A", "a")                   # une erreur s'explique, elle ne bloque pas
        self.assertEqual(code, 0)
        self.assertIn("1. Pas tout à fait (la bonne : B)", s)
        self.assertIn("2. ✅", s)
        self.assertIn("étape 2 sur 3", s)
        self.assertIn("PREMIÈRE VUE", s)

        self.poser(par_ou=[], lien=[{"texte": "Une lettre par mois", "origine": "proposition"}])
        code, s = self.dire(pp.main, "valider")
        self.assertEqual(code, 2)
        self.assertIn("case vide : « Par où »", s)
        self.assertIn("proposition à trancher, « Le lien » : Une lettre par mois", s)
        canevas.poser(self.d, "recueil", {"projet": "recueil", "nom": "Mon recueil", "cases": self.cases()}, J)
        s = self.dire(pp.main, "valider")[1]
        self.assertIn("pourquoi ce projet", s)
        self.assertIn("dimension: reference", s)
        self.poser(appui=[{"texte": "Deux traductions de référence : lesquelles ?", "origine": "a_preciser"}])
        self.assertIn("à préciser, « Ce sur quoi je m'appuie »", self.dire(pp.main, "valider")[1])
        self.poser(fais=["Écrire"])
        self.assertIn("le premier skill n'est pas visible", self.dire(pp.main, "valider")[1])
        self.assertIn("étape 2 sur 3", self.skill("comparer", "--canevas", "recueil")[1])
        self.poser()
        c = next(x for x in canevas.poses(self.d))
        self.assertNotIn("a-creer", canevas.signaux(c, self.d))             # en attente : pas « non installé »
        page = canevas.page(self.d, J).read_text(encoding="utf-8")
        self.assertIn("en attente, à créer ensemble", page)
        self.assertIn(".okr[hidden] { display:none; }", page)               # un cadre « Son OKR » vide s'affichait
        self.assertNotIn("skill cité sans canevas", self.dire(canevas.main, "check")[1])
        code, s = self.dire(pp.main, "valider")
        self.assertEqual(code, 0, s)
        self.assertIn("étape 3 sur 3", s)

        code, s = self.skill("comparer")
        self.assertEqual(code, 1)
        self.assertIn("--canevas recueil", s)
        code, s = self.skill("comparer", "--canevas", "recueil")
        self.assertEqual(code, 0, s)
        self.assertIn("greffé à son projet", s)
        c = next(x for x in canevas.poses(self.d))
        self.assertEqual((c["cases"]["fais"][0]["execute"], c["cases"]["fais"][0]["origine"]), ("skill:comparer", "accepte"))

        with self.assertRaisesRegex(canevas.Refus, "décrocherait le skill « comparer »"):
            self.poser()                                                    # le fichier de travail de l'étape 2, périmé
        import brief_accueil
        a = brief_accueil.accueil(self.d)                                   # le lendemain part de ce qu'ils ont construit
        self.assertIn("ta première vraie routine du matin", a)
        self.assertIn("1. Avancer « Mon recueil » avec ton skill « comparer »", a)
        self.assertNotIn("premier matin avec", a)

        _, s = self.dire(premier_contact.main)                              # la suite, à l'ouverture suivante
        self.assertIn("🌿 LA SUITE", s)
        self.assertIn("première vraie routine du matin", s)
        self.assertIn("Dernière décision enregistrée : le projet validé le", s)
        self.assertIn("Mes ateliers", s)
        self.assertEqual(self.skill("second")[0], 0)                        # plus de verrou
        self.assertNotIn("LA SUITE", self.dire(premier_contact.main)[1])

    def test_sous_codex_la_page_se_propose_sans_l_outil_de_pages(self):
        f = self.d / "canevas-dit.yml"
        import yaml
        f.write_text(yaml.safe_dump({"projet": "recueil", "nom": "Mon recueil", "cases": self.cases()}), encoding="utf-8")
        for outil, attendu in ((False, "→ sa page : `python3 scripts/ada.py canevas page --lien`"),
                               (True, "→ sa page : `python3 scripts/ada.py canevas page --ouvrir`")):
            with mock.patch.object(canevas, "_sous_codex", return_value=outil):
                self.assertIn(attendu, self.dire(canevas.main, "poser", "recueil", "--dit", str(f))[1])

    def test_relance_a_chaque_ouverture_meme_apres_une_action(self):
        import json
        self.assertIn("🔒 PREMIER PROJET", self.dire(premier_contact.main)[1])
        p = self.d / "suivi/etat.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        e["actions"] = {"a1": {"titre": "x"}}
        p.write_text(json.dumps(e), encoding="utf-8")
        s = self.dire(premier_contact.main)[1]
        self.assertIn("🔒 PREMIER PROJET", s)
        self.assertNotIn("PREMIER CONTACT", s)

    def test_le_sortant_ne_s_impose_pas_pour_faire_trois(self):
        import brief
        d = lambda *i: {"candidates": [{"id": x} for x in i]}   # noqa: E731
        self.assertEqual(brief.choisir(d("A", "B", "SORTANT"), ["A", "B"], None)["priorites"], ["A", "B"])
        self.assertEqual(len(brief.choisir(d("A", "B", "SORTANT"), ["A", "B", "SORTANT"], None)["priorites"]), 3)
        for cand, ids in ((("A", "B", "C"), ["A", "B"]), (("A", "B", "SORTANT"), ["A"]), (("SORTANT",), [])):   # témoins
            with self.assertRaises(brief.Refus):
                brief.choisir(d(*cand), ids, None)

    def test_un_projet_dit_professionnel_est_range_dans_pro(self):
        import boussole
        self.assertEqual([p["branche"] for p in boussole.lire_cap(self.d)["projets"]], ["pro", "pro"])

    def test_le_projet_reste_celui_du_depart(self):
        pp.commencer(self.d)
        f = self.d / "00-boussole/cap.md"
        t = f.read_text(encoding="utf-8")
        with mock.patch("brief_accueil._projets", return_value=list(reversed(CAP["projets"]))):
            self.assertEqual(pp.etat(self.d)["projet"], "recueil")
        self.assertEqual(f.read_text(encoding="utf-8"), t)

    def test_temoin_un_assistant_deja_au_travail_n_est_pas_touche(self):
        import json
        p = self.d / "suivi/etat.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        e["actions"] = {"a1": {"titre": "x"}}
        p.write_text(json.dumps(e), encoding="utf-8")
        self.assertIsNone(pp.etat(self.d))
        self.assertEqual(self.dire(premier_contact.main), (0, ""))
        self.assertEqual(self.skill("libre")[0], 0)
        self.assertFalse((self.d / pp.REPERE).exists())
        self.assertIn("🔒 PREMIER PROJET", self.dire(pp.main, "reprendre")[1])   # sur demande, il peut le prendre en route

    def test_sur_sa_demande_il_se_tait(self):
        self.assertEqual(self.dire(pp.main, "taire")[0], 0)
        self.assertNotIn("🔒", self.dire(premier_contact.main)[1])
        self.assertEqual(self.skill("libre")[0], 0)

    def test_le_quiz_a_une_seule_bonne_reponse_par_question(self):
        self.assertEqual(len(pp.QUIZ), 2)
        for q, choix, bon, _ in pp.QUIZ:
            self.assertIn(bon, choix)
            self.assertIn(choix[bon], [c[1] for c in canevas.CASES])        # le nom exact d'une case de la page


if __name__ == "__main__":
    unittest.main()
