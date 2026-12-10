"""L'OKR lié au canevas (C-031, 08/12/2026, un assistant créé à partir de solo) : sa page, son lien cliquable depuis le canevas, ses sprints.

Ses mots : « lorsque je clique sur OKR, on puisse avoir accès directement à un artefact avec les OKR et les différents
sprints » ; « des sprints de 2 semaines […] ceux qui sont déjà passés, celui qui est en cours […] les futurs ».
Constat du prototype : l'OKR était une ligne de texte, non vue ; son lien posé en `detail` ne se cliquait pas.
Fixtures fictives."""
import contextlib
import io
import os
import re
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
import canevas  # noqa: E402
import init  # noqa: E402
import objectif as o  # noqa: E402
import objectif_page  # noqa: E402
import objectif_sprint  # noqa: E402
import test_init  # noqa: E402
from objectif_plan import Refus  # noqa: E402

J = date(2026, 12, 8)
CAP = {"projets": [{"id": "atelier", "nom": "L'atelier du jeudi", "contexte": "professionnel", "description": "des ateliers"}]}
CANEVAS = {"projet": "atelier", "nom": "Les ateliers du jeudi", "cases": {"apporte": ["On repart avec un objet fini"]}}
OKR = {"slug": "remplir", "projet": "atelier", "objectif": "Remplir les ateliers du jeudi",
       "ancre": {"canevas": "jeudi", "case": "apporte"},
       "critere": {"forme": "okr", "condition": "le calendrier des ateliers est publié", "resultats": [
           {"id": "RC-inscrits", "mesure": "inscrits par atelier", "depart": 2, "valeur": 10, "echeance": "2027-03-31",
            "source": "la liste des inscrits"},
           {"id": "RC-retours", "mesure": "participants qui reviennent", "depart": 0, "valeur": 5,
            "source": "le carnet de présence"}]},
       "jalons": [{"id": "J-calendrier", "titre": "Le calendrier publié", "qui": "utilisateur", "preuve_attendue": "le lien"},
                  {"id": "J-final", "titre": "Les résultats clés atteints", "qui": "utilisateur", "preuve_attendue": "les relevés",
                   "depend_de": ["J-calendrier"], "final": True}]}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], "cap": CAP}, self.d, J), self.d)
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)
        f = Path(self.t.name) / "c.yml"
        f.write_text(yaml.safe_dump(CANEVAS, allow_unicode=True), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            canevas.main(["poser", "jeudi", "--dit", str(f), "--racine", str(self.d), "--date", J.isoformat()])
        if "atelier" not in {x["id"] for x in o._etat(self.d)["projects"]}:
            o._ecrire(self.d, J, lambda e: e["projects"].append({"id": "atelier", "name": "Atelier", "context": "professionnel"}))

    def poser_okr(self, plan=OKR, valider=True):
        f = self.d / "objectifs" / plan["slug"] / "objectif.yml"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(yaml.safe_dump(plan, allow_unicode=True, sort_keys=False), encoding="utf-8")
        if valider:
            o.valider(self.d, plan["slug"], J)

    def cli(self, module, *a):
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = module.main([*a, "--racine", str(self.d), "--date", J.isoformat()])
        return code, s.getvalue()


class LaPageDeLOkr(Base):
    def test_la_page_montre_les_resultats_cles_et_rien_a_executer(self):
        self.poser_okr()
        o.mesure(self.d, "remplir", J, 6, "la liste", None, "RC-inscrits")
        code, out = self.cli(o, "page", "remplir")
        self.assertEqual(code, 0, out)
        t = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        for attendu in ("Remplir les ateliers du jeudi", "rattaché à <b>Ce que j&#x27;apporte</b> de ton canevas <b>Les ateliers du jeudi</b>",
                        "À condition que : le calendrier des ateliers est publié", "inscrits par atelier", "relevé <b>6</b>",
                        "visé <b>≥ 10</b>", 'style="width:50.0%"', "Le calendrier publié", "Version 1 validée"):
            self.assertIn(attendu, t)
        self.assertNotIn("<script", t)
        self.assertIn("Content-Security-Policy", t)

    def test_la_version_en_lien_et_son_adresse_gardee(self):
        self.poser_okr()
        code, out = self.cli(o, "page", "remplir", "--lien")
        self.assertIn("objectif lien remplir <adresse>", out)
        self.assertNotIn("Content-Security-Policy", (self.d / "_vues/okr-remplir-lien.html").read_text(encoding="utf-8"))
        self.assertEqual(self.cli(o, "lien", "remplir", "javascript:alert(1)")[0], 1)         # témoin : refusée
        self.assertEqual(objectif_page.lien_publie(self.d, "remplir"), "")
        self.assertEqual(self.cli(o, "lien", "remplir", "https://claude.ai/artifact/okr-fictif")[0], 0)
        self.assertEqual(objectif_page.lien_publie(self.d, "remplir"), "https://claude.ai/artifact/okr-fictif")
        self.assertIn("republie-la à son lien", self.cli(o, "page", "remplir", "--lien")[1])

    def test_pas_un_okr_pas_de_page(self):
        plan = {k: v for k, v in OKR.items() if k != "ancre"} | {"critere": {
            "forme": "terrain", "qui": "un participant", "fait_quoi": "revient", "seul": True, "ou_on_observe": "à l'atelier"}}
        self.poser_okr(plan, valider=False)
        with self.assertRaisesRegex(Refus, "n'est pas un OKR"):
            objectif_page.page(self.d, "remplir", J)

    def test_un_okr_pose_mais_pas_valide_se_montre_tel_quel(self):
        self.poser_okr(valider=False)
        objectif_page.page(self.d, "remplir", J)
        self.assertIn("Pas encore validé", (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8"))

    def test_un_okr_rattache_a_ce_que_ca_rapporte(self):
        """09/12 : « dans le revenu stream […] tu mettes mon premier OKR » — la case de la croissance d'une entreprise."""
        self.poser_okr({**OKR, "ancre": {"canevas": "jeudi", "case": "rapporte"}})
        code, out = self.cli(o, "page", "remplir")
        self.assertEqual(code, 0, out)
        html = (self.d / "_vues" / "okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn("Ce que ça rapporte", html)

    def test_la_page_de_l_okr_renvoie_au_canevas(self):
        """09/12 : « naviguer sur ma page OKR et Canvas qui sont liées » — dans les deux sens."""
        self.poser_okr()
        self.cli(o, "page", "remplir")
        t = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn('<a href="canevas.html">Ton canevas « Les ateliers du jeudi »</a>', t)
        self.cli(o, "page", "remplir", "--lien")
        t = (self.d / "_vues/okr-remplir-lien.html").read_text(encoding="utf-8")
        self.assertNotIn("<a href", t)                                                      # pas de lien gardé : aucun
        self.assertIn("publie sa page en lien pour y revenir", t)
        f = self.d / objectif_page.CANEVAS_PAGE
        f.write_text("url: javascript:alert(1)\n", encoding="utf-8")
        self.cli(o, "page", "remplir", "--lien")
        self.assertNotIn("<a href", (self.d / "_vues/okr-remplir-lien.html").read_text(encoding="utf-8"))  # témoin
        f.write_text("url: https://claude.ai/artifact/canevas-fictif\n", encoding="utf-8")
        self.cli(o, "page", "remplir", "--lien")
        self.assertIn('<a href="https://claude.ai/artifact/canevas-fictif">',
                      (self.d / "_vues/okr-remplir-lien.html").read_text(encoding="utf-8"))

    def test_un_texte_piege_reste_du_texte(self):
        self.poser_okr({**OKR, "objectif": "<img src=x onerror=alert(1)>"})
        objectif_page.page(self.d, "remplir", J)
        t = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        self.assertNotIn("<img src=x", t)
        self.assertIn("&lt;img src=x", t)


class LeBlocOkrDuCanevas(Base):
    def test_le_canevas_montre_son_okr_a_part_avec_un_lien_qui_mene_quelque_part(self):
        self.poser_okr()
        d = canevas.donnees(self.d, J)
        c = next(x for x in d["canevas"] if x["id"] == "jeudi")
        self.assertEqual([x["slug"] for x in c["okr"]], ["remplir"])
        self.assertEqual(c["okr"][0]["page"], "okr-remplir.html")
        self.assertEqual(c["okr"][0]["case"], "Ce que j'apporte")
        self.assertEqual(next(x for x in d["canevas"] if x["id"] == "exemple")["okr"], [])
        self.cli(canevas, "page")
        self.assertTrue((self.d / "_vues/okr-remplir.html").is_file())   # le lien relatif mène à une page qui existe
        self.assertIn('id="okr"', (self.d / "_vues/canevas.html").read_text(encoding="utf-8"))

    def test_en_lien_seulement_l_adresse_gardee(self):
        self.poser_okr()
        self.assertEqual(next(x for x in canevas.donnees(self.d, J, True)["canevas"] if x["id"] == "jeudi")["okr"][0]["page"], "")
        objectif_page.garder_lien(self.d, "remplir", "https://claude.ai/artifact/okr-fictif", J)
        self.assertEqual(next(x for x in canevas.donnees(self.d, J, True)["canevas"] if x["id"] == "jeudi")["okr"][0]["page"],
                         "https://claude.ai/artifact/okr-fictif")

    def test_un_okr_d_un_autre_canevas_n_y_est_pas(self):
        self.poser_okr({**OKR, "ancre": {"canevas": "jeudi", "case": "fais"}, "slug": "autre"})
        f = Path(self.t.name) / "c2.yml"
        f.write_text(yaml.safe_dump({**CANEVAS, "nom": "Le stage d'été"}, allow_unicode=True), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            canevas.main(["poser", "ete", "--dit", str(f), "--racine", str(self.d), "--date", J.isoformat()])
        self.assertEqual(objectif_page.du_canevas(self.d, "ete"), [])
        self.assertEqual([x["case"] for x in objectif_page.du_canevas(self.d, "jeudi")], ["Ce que je fais"])

    def test_l_ecran_du_canevas_le_dit(self):
        self.poser_okr()
        out = self.cli(canevas, "montrer", "jeudi")[1]
        self.assertIn("TON OKR · rattaché à « Ce que j'apporte » : Remplir les ateliers du jeudi", out)
        self.assertIn("inscrits par atelier — départ 2 → relevé — → visé ≥ 10", out)

    def test_l_adresse_du_lien_est_fermee(self):
        """Le gabarit ne pose un href que sur une adresse fermée : la page locale de l'OKR, ou un lien https."""
        g = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        js = re.search(r"const ADRESSE_OKR = /(.+?)/;", g).group(1).replace("\\/", "/")
        rx = re.compile(js)
        for bon in ("okr-remplir.html", "https://claude.ai/artifact/okr-fictif"):
            self.assertTrue(rx.fullmatch(bon), bon)
        for mauvais in ("javascript:alert(1)", "http://exemple.fr/page", "okr-x.html?y=1", "../okr-x.html", "data:text/html,x", ""):
            self.assertFalse(rx.fullmatch(mauvais), mauvais)



class LesSprints(Base):
    """« des sprints de 2 semaines […] ceux qui sont déjà passés, celui qui est en cours […] les futurs » ; NeoClast
    App : 1 à 12 semaines, une revue qui exige « ce qu'on a appris », un verdict, figée."""

    def sprint(self, *a, le=J):
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = o.main(["sprint", "remplir", *a, "--racine", str(self.d), "--date", le.isoformat()])
        return code, s.getvalue()

    def entrees(self, quoi):
        return [x for x in o.journal(o.dossier(self.d, "remplir")) if x["quoi"] == quoi]

    def test_un_sprint_s_ouvre_sur_un_plan_valide_et_un_seul_a_la_fois(self):
        self.poser_okr(valider=False)
        code, out = self.sprint("ouvrir", "--but", "publier le calendrier")
        self.assertEqual(code, 1)
        self.assertIn("plan validé", out)
        o.valider(self.d, "remplir", J)
        code, out = self.sprint("ouvrir", "--but", "publier le calendrier")
        self.assertEqual(code, 0, out)
        self.assertIn("sprint 1 ouvert, du 2026-12-08 au 2026-12-21", out)
        self.assertIn("encore ouvert", self.sprint("ouvrir", "--but", "autre chose")[1])     # témoin : un seul à la fois

    def test_une_duree_hors_de_1_a_12_semaines_est_refusee(self):
        self.poser_okr()
        for n in ("0", "13", "deux"):
            with self.subTest(n):
                code, out = self.sprint("ouvrir", "--but", "publier le calendrier", "--semaines", n)
                self.assertEqual(code, 1)
                self.assertIn("de 1 à 12", out)
        self.assertEqual(self.entrees("sprint_ouvert"), [])

    def test_la_revue_exige_ce_qu_on_a_appris_et_se_fige(self):
        self.poser_okr()
        self.sprint("ouvrir", "--but", "publier le calendrier")
        code, out = self.sprint("clore", "--verdict", "garder")
        self.assertEqual(code, 1)
        self.assertIn("seul champ obligatoire", out)                                          # témoin négatif
        self.assertIn("--verdict", self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "peut-être")[1])
        self.assertEqual(self.entrees("sprint_clos"), [])
        code, out = self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "affiner", le=date(2026, 12, 22))
        self.assertEqual(code, 0, out)
        self.assertIn("revue du sprint 1 écrite, figée : on affine le plan", out)
        self.assertEqual(self.entrees("sprint_clos")[0]["appris"], "les parents réservent le dimanche soir")
        self.assertIn("aucun sprint ouvert", self.sprint("clore", "--appris", "encore une fois ici", "--verdict", "garder")[1])
        code, out = self.sprint("ouvrir", "--but", "remplir les deux premiers ateliers", le=date(2026, 12, 22))
        self.assertIn("sprint 2 ouvert, du 2026-12-22 au 2027-01-04", out)                  # il suit le précédent

    def test_la_duree_se_choisit_une_fois_puis_se_reprend(self):
        """09/12 : la durée redemandée à chaque sprint était une question de trop ; redite, elle change."""
        self.poser_okr()
        self.sprint("ouvrir", "--but", "publier le calendrier", "--semaines", "3")
        self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "garder", le=date(2026, 12, 29))
        code, out = self.sprint("ouvrir", "--but", "remplir les ateliers", le=date(2026, 12, 29))
        self.assertIn("sprint 2 ouvert, du 2026-12-29 au 2027-01-18", out)                 # 3 semaines, reprises
        self.sprint("clore", "--appris", "deux ateliers pleins sur trois", "--verdict", "affiner", le=date(2027, 1, 19))
        code, out = self.sprint("ouvrir", "--but", "un atelier de plus", "--semaines", "1", le=date(2027, 1, 19))
        self.assertIn("sprint 3 ouvert, du 2027-01-19 au 2027-01-25", out)                 # témoin : redite, elle change

    def test_un_sprint_ne_chevauche_pas_le_precedent(self):
        self.poser_okr()
        self.sprint("ouvrir", "--but", "publier le calendrier")
        self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "garder", le=date(2026, 12, 22))
        code, out = self.sprint("ouvrir", "--but", "remplir les ateliers", "--le", "2026-12-20", le=date(2026, 12, 23))
        self.assertEqual(code, 1)
        self.assertIn("chevauche le sprint 1", out)

    def test_apres_une_pause_le_sprint_commence_aujourd_hui(self):
        """Ouvert trois semaines après la fin du précédent, il ne naît pas déjà en retard (« revue due »)."""
        self.poser_okr()
        self.sprint("ouvrir", "--but", "publier le calendrier")
        self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "garder", le=date(2026, 12, 22))
        code, out = self.sprint("ouvrir", "--but", "remplir les ateliers", le=date(2027, 1, 15))
        self.assertIn("sprint 2 ouvert, du 2027-01-15 au 2027-01-28", out)
        self.assertTrue(o.point(self.d, "remplir", date(2027, 1, 15))["sprint"].startswith("🏃"))

    def test_changer_de_cap_propose_sans_rien_ecrire_d_autre(self):
        self.poser_okr()
        plan = (self.d / "objectifs/remplir/objectif.yml").read_text(encoding="utf-8")
        self.sprint("ouvrir", "--but", "publier le calendrier")
        code, out = self.sprint("clore", "--appris", "personne ne vient le jeudi soir", "--verdict", "changer_de_cap")
        self.assertIn("propose la trajectoire (`objectif trajectoire`) ET le changement de son canevas", out)
        self.assertEqual((self.d / "objectifs/remplir/objectif.yml").read_text(encoding="utf-8"), plan)
        self.assertEqual(self.entrees("trajectoire_proposee"), [])

    def test_le_point_et_le_matin_disent_le_sprint_puis_sa_revue_due(self):
        self.poser_okr()
        self.sprint("ouvrir", "--but", "publier le calendrier")
        self.assertIn("🏃 sprint 1 — publier le calendrier · jour 3 sur 14 (revue le 2026-12-21)",
                      o.ecran(o.point(self.d, "remplir", date(2026, 12, 10))))
        p = o.point(self.d, "remplir", date(2026, 12, 23))
        self.assertIn("🏁 sprint 1 fini le 2026-12-21 : sa revue est due", o.resume(p))

    def test_la_frise_passes_en_cours_a_venir_avec_leurs_jalons(self):
        plan = {**OKR, "jalons": [{**OKR["jalons"][0], "echeance": "2026-12-30"}, OKR["jalons"][1]]}
        self.poser_okr(plan)
        self.sprint("ouvrir", "--but", "publier le calendrier")
        self.sprint("clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "garder", le=date(2026, 12, 22))
        self.sprint("ouvrir", "--but", "remplir les deux premiers ateliers", le=date(2026, 12, 22))
        objectif_page.page(self.d, "remplir", date(2026, 12, 23))
        t = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        f = t.split('<ol class="frise">')[1].split("</ol>")[0]
        self.assertEqual(re.findall(r'<li class="(\w+)">', f), ["passe", "cours"] + ["avenir"] * 7)   # jusqu'à l'échéance
        self.assertIn("Appris : les parents réservent le dimanche soir", f)
        self.assertIn("Sprint 2 · du 2026-12-22 au 2027-01-04</span><b>remplir les deux premiers ateliers</b>"
                      '<span class="verdict">en cours</span><small>Jalon : Le calendrier publié</small>', f)
        self.assertIn("Sprint 4 · du 2027-01-19 au 2027-02-01", f)
        self.assertIn("« fais la revue du sprint", t)
        self.assertIn("Sprint 9 · du 2027-03-30 au 2027-04-12", f)
        self.assertIn("⚑ l'échéance de l'OKR tombe dans ce sprint (2027-03-31)", f.split("Sprint 9")[1])
        self.assertIn("<summary>Le créer</summary><span class=\"phrase-sprint\">« ouvre le sprint 9 pour … »", f)
        self.assertNotIn("Sprint 10", f)
        sans = {**plan, "critere": {**OKR["critere"], "resultats": [
            {k: v for k, v in r.items() if k != "echeance"} for r in OKR["critere"]["resultats"]]},
            "jalons": [OKR["jalons"][0], OKR["jalons"][1]]}
        self.assertIsNone(objectif_sprint.echeance(sans))                                  # témoin : sans échéance, 2
        self.assertEqual(objectif_sprint.frise(o.journal(o.dossier(self.d, "remplir")), sans, date(2026, 12, 23))
                         .count('<li class="avenir">'), 2)

    def test_le_texte_d_un_sprint_s_oublie(self):
        self.poser_okr()
        self.sprint("ouvrir", "--but", "appeler Fictive Odile pour la salle")
        self.sprint("clore", "--appris", "Fictive Odile prête la salle le jeudi", "--verdict", "garder")
        o.oublier(self.d, "remplir", J, "Fictive Odile", True)
        self.assertNotIn("Fictive Odile", (self.d / "objectifs/remplir/journal.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(self.entrees("sprint_clos")[0]["verdict"], "garder")


if __name__ == "__main__":
    unittest.main()

class LaMigrationDUnPrototype(Base):
    """09/12 : l'OKR d'un prototype (un plan chiffré validé, ses cibles dans un fichier à part) passe au modèle du
    moteur, ancré sur le canevas de ce qu'il mesure — le chemin exact donné à coller, joué d'un bout à l'autre."""

    def test_du_plan_chiffre_valide_a_l_okr_ancre_sur_l_autre_canevas(self):
        f = Path(self.t.name) / "s.yml"
        f.write_text(yaml.safe_dump({"projet": "atelier", "nom": "Faire grandir l'atelier",
                                     "cases": {"apporte": ["Une communauté d'habitués"]}}, allow_unicode=True), encoding="utf-8")
        self.assertEqual(self.cli(canevas, "poser", "croissance", "--dit", str(f))[0], 0)
        chiffre = {k: v for k, v in OKR.items() if k not in ("ancre", "critere")} | {"critere": {
            "forme": "chiffre", "mesure": "inscrits", "valeur": 10, "echeance": "2027-03-31", "source": "la liste", "depart": 2}}
        self.poser_okr(chiffre)                                                              # validé, version 1
        okr = {**OKR, "ancre": {"canevas": "croissance", "case": "rapporte"}}
        (self.d / "objectifs" / "remplir" / "objectif.yml").write_text(
            yaml.safe_dump(okr, allow_unicode=True, sort_keys=False), encoding="utf-8")
        o.trajectoire(self.d, "remplir", J, "l'objectif devient un OKR, rattaché au canevas de la croissance")
        o.trancher(self.d, "remplir", J, "accepter")
        o.mesure(self.d, "remplir", J, 4, "la liste des inscrits", "2026-12-01", rc="RC-inscrits")   # un relevé daté d'avant
        code, out = self.sprint_ouvrir("--le", "2026-12-01", "--semaines", "2")
        self.assertEqual(code, 0, out)
        self.assertIn("du 2026-12-01 au 2026-12-14", out)
        self.assertEqual(self.cli(o, "page", "remplir")[0], 0)
        html = (self.d / "_vues" / "okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn("Ce que ça rapporte", html)
        self.assertEqual([x["slug"] for x in objectif_page.du_canevas(self.d, "croissance", False)], ["remplir"])
        self.assertEqual(objectif_page.du_canevas(self.d, "jeudi", False), [])               # témoin : plus sur l'autre

    def sprint_ouvrir(self, *a):
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = o.main(["sprint", "remplir", "ouvrir", "--but", "publier le calendrier", *a,
                           "--racine", str(self.d), "--date", J.isoformat()])
        return code, s.getvalue()


class LeCarnetEtLeBilan(Base):
    """C-033 : « un petit carnet qui va être lié aux OKR […] on l'a souvent sous le nez […] ce qu'on garde et ce qu'on
    supprime » ; débrief du 09/12 : un OKR manqué ou abandonné ne pouvait pas se clore."""

    def o(self, *a, le=J):
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = o.main([*a, "--racine", str(self.d), "--date", le.isoformat()])
        return code, s.getvalue()

    def entrees(self, quoi):
        return [x for x in o.journal(o.dossier(self.d, "remplir")) if x["quoi"] == quoi]

    def test_une_phrase_au_carnet_mot_pour_mot_avec_son_sprint_et_sur_la_page(self):
        self.poser_okr()
        self.o("sprint", "remplir", "ouvrir", "--but", "publier le calendrier")
        code, out = self.o("carnet", "remplir", "noter", "--texte", "Un atelier, c'est une promesse tenue",
                           "--sujet", "ce qu'on vend")
        self.assertEqual(code, 0, out)
        self.assertIn("phrase 1 au carnet de l'OKR (sprint 1)", out)
        self.assertEqual(self.entrees("phrase")[0]["texte"], "Un atelier, c'est une promesse tenue")
        self.assertIn("📓 carnet : 1 phrase(s), 1 à trier", o.point(self.d, "remplir", J)["sprint"])
        self.o("page", "remplir")
        html = (self.d / "_vues" / "okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn("Le carnet de réflexion", html)
        self.assertIn("« Un atelier, c&#x27;est une promesse tenue »", html)
        self.assertEqual(self.o("carnet", "remplir", "noter", "--texte", " ", "--sujet", "x")[0], 1)    # témoin : vide

    def test_la_revue_propose_le_tri_et_le_tri_se_fige(self):
        self.poser_okr()
        self.o("sprint", "remplir", "ouvrir", "--but", "publier le calendrier")
        self.o("carnet", "remplir", "noter", "--texte", "On vend un dimanche réussi", "--sujet", "la promesse")
        self.o("carnet", "remplir", "noter", "--texte", "Les parents réservent le soir", "--sujet", "le moment")
        out = self.o("sprint", "remplir", "clore", "--appris", "les parents réservent le dimanche soir",
                     "--verdict", "garder", le=date(2026, 12, 22))[1]
        self.assertIn("2 phrase(s) à trier", out)
        self.assertEqual(self.o("carnet", "remplir", "garder", "--phrase", "1")[0], 1)             # où ? demandé
        code, out = self.o("carnet", "remplir", "garder", "--phrase", "1", "--ou", "le canevas, Ce que j'apporte")
        self.assertEqual(code, 0, out)
        self.assertIn("l'y écrire est un autre geste", out)
        self.assertIn("déjà gardée", self.o("carnet", "remplir", "laisser", "--phrase", "1")[1])   # témoin : figé
        self.assertEqual(self.o("carnet", "remplir", "laisser", "--phrase", "2")[0], 0)
        self.assertEqual([x["sort"] for x in self.entrees("phrase_triee")], ["gardée", "laissée"])

    def test_un_okr_manque_se_clot_avec_ce_qu_on_a_appris_et_rien_ne_s_ouvre_apres(self):
        self.poser_okr()
        self.o("sprint", "remplir", "ouvrir", "--but", "publier le calendrier")
        self.o("carnet", "remplir", "noter", "--texte", "On vend un dimanche réussi", "--sujet", "la promesse")
        appris = ("--appris", "le jeudi ne convient pas aux parents qui travaillent")
        self.assertIn("encore ouvert", self.o("clore", "remplir", "--verdict", "manque", *appris)[1])
        self.o("sprint", "remplir", "clore", "--appris", "personne le jeudi", "--verdict", "changer_de_cap",
               le=date(2026, 12, 22))
        self.assertIn("1 phrase(s) à trier", self.o("clore", "remplir", "--verdict", "manque", *appris)[1])
        self.o("carnet", "remplir", "laisser", "--phrase", "1")
        self.assertIn("se prouve", self.o("clore", "remplir", "--verdict", "atteint", *appris)[1])  # témoin : pas atteint
        code, out = self.o("clore", "remplir", "--verdict", "manque", *appris)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.entrees("okr_clos")[0]["issue"], "manque")
        self.assertIn("cet OKR est clos", self.o("sprint", "remplir", "ouvrir", "--but", "encore", le=date(2026, 12, 23))[1])
        self.assertIn("déjà clos", self.o("clore", "remplir", "--verdict", "abandonne", *appris)[1])
        self.assertEqual(o.point(self.d, "remplir", J)["sprint"], "🏁 OKR clos : manqué")

    def test_un_ancien_carnet_se_reprend_avec_ses_dates_et_ses_sprints(self):
        """09/12 : le carnet d'un prototype passe au moteur sans perdre le jour ni le sprint de chaque phrase."""
        self.poser_okr()
        self.o("sprint", "remplir", "ouvrir", "--but", "publier le calendrier", "--le", "2026-12-08")
        self.o("sprint", "remplir", "clore", "--appris", "les parents réservent le dimanche soir", "--verdict", "garder",
               le=date(2026, 12, 22))
        self.o("sprint", "remplir", "ouvrir", "--but", "remplir les ateliers", le=date(2026, 12, 22))
        code, out = self.o("carnet", "remplir", "noter", "--texte", "On vend un dimanche réussi", "--sujet", "la promesse",
                           "--le", "2026-12-10", le=date(2026, 12, 23))
        self.assertIn("(sprint 1)", out)                                                    # son sprint, pas l'actuel
        self.o("carnet", "remplir", "garder", "--phrase", "1", "--ou", "le canevas, Ce que j'apporte", le=date(2026, 12, 23))
        self.assertEqual((self.entrees("phrase")[0]["le"], self.entrees("phrase_triee")[0]["sort"]), ("2026-12-10", "gardée"))
        self.o("page", "remplir", le=date(2026, 12, 23))
        self.assertIn("2026-12-10 · sprint 1 · la promesse", (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8"))
        self.assertIn("jamais plus tard", self.o("carnet", "remplir", "noter", "--texte", "x", "--sujet", "y",
                                                 "--le", "2027-01-01", le=date(2026, 12, 23))[1])     # témoin

    def test_poser_un_objectif_sur_un_canevas_rappelle_le_scan(self):
        """C-032 : « dès qu'un OKR ou un objectif s'y attache » — le scan d'abord."""
        self.poser_okr(valider=False)
        self.assertIn("`canevas scan jeudi`", self.o("controler", "remplir")[1])

    def test_le_texte_du_carnet_s_oublie(self):
        self.poser_okr()
        self.o("carnet", "remplir", "noter", "--texte", "Une phrase qui nomme quelqu'un", "--sujet", "un partenaire")
        o.oublier(self.d, "remplir", J, "nomme quelqu'un", True)
        self.assertNotIn("nomme quelqu'un", (o.dossier(self.d, "remplir") / "journal.jsonl").read_text(encoding="utf-8"))


class DesResultatsClesPlusJustes(Base):
    """Débrief du 09/12 : l'unité et « ce qui compte » d'un résultat clé (la question 5 a dû le définir à la main) ; le
    matin comptait les jalons (« 0/7 »), pas ce qu'on vise."""

    def test_unite_et_ce_qui_compte_sur_la_page_et_a_l_ecran(self):
        rc = {**OKR["critere"]["resultats"][0], "unite": "inscrits", "compte": "une inscription payée ; pas une option"}
        self.poser_okr({**OKR, "critere": {**OKR["critere"], "resultats": [rc, OKR["critere"]["resultats"][1]]}})
        self.cli(o, "page", "remplir")
        t = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn("visé <b>≥ 10</b> inscrits", t)
        self.assertIn("Ce qui compte : une inscription payée ; pas une option", t)
        self.assertIn("ce qui compte : une inscription payée", o.ecran(o.point(self.d, "remplir", J)))
        f = self.d / "objectifs/remplir/objectif.yml"
        f.write_text(f.read_text(encoding="utf-8").replace("unite: inscrits", "unite: ''"), encoding="utf-8")
        with self.assertRaisesRegex(Refus, "unite"):                                         # témoin : vide, refusé
            o.brouillon(self.d, "remplir", o._etat(self.d))

    def test_sans_unite_l_empreinte_d_un_plan_valide_ne_bouge_pas(self):
        self.poser_okr()
        self.assertIsNone(o.point(self.d, "remplir", J)["trajectoire"])
        self.assertNotIn("unite", o.brouillon(self.d, "remplir", o._etat(self.d))["critere"]["resultats"][0])

    def test_le_matin_compte_les_resultats_cles_a_leur_cible(self):
        self.poser_okr()
        o.mesure(self.d, "remplir", J, 12, "la liste", None, "RC-inscrits")
        o.mesure(self.d, "remplir", J, 1, "le carnet", None, "RC-retours")
        r = o.resume(o.point(self.d, "remplir", J))
        self.assertIn("1/2 résultat(s) clé(s) à leur cible (2 relevé(s))", r)
        self.assertNotIn("vérifié(s)", r)                                                     # témoin : plus « 0/7 »


class LaStrategieEtLesTroisPages(Base):
    """C-035 : « je veux pouvoir naviguer sur ma page OKR et Canvas qui sont liées » — et la stratégie dont l'OKR
    dépend ; son fichier reste le sien, sa page se génère avec celle de l'OKR, un fil relie les trois."""

    MD = ("---\ntype: strategie\n---\n# La stratégie des ateliers\n\nUn **atelier** par semaine, annoncé le lundi.\n\n"
          "## Les canaux\n\n- La lettre du club\n- Le panneau de la salle\n\n| Jour | Quoi |\n|---|---|\n| lundi | l'annonce |\n\n"
          "> Un atelier, c'est une promesse tenue.\n\n<script>alert(1)</script> [le site](https://exemple.org/ateliers)")

    def setUp(self):
        super().setUp()
        self.poser_okr()
        f = self.d / "strategie" / "ateliers.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(self.MD, encoding="utf-8")

    def test_rattachee_sa_page_et_le_fil_des_trois_pages(self):
        code, out = self.cli(o, "strategie", "remplir", "strategie/ateliers.md")
        self.assertEqual(code, 0, out)
        self.assertIn("ton fichier, jamais réécrit", out)
        self.cli(o, "page", "remplir")
        okr = (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8")
        self.assertIn('<a href="canevas.html">Ton canevas « Les ateliers du jeudi »</a> · <b>Ton OKR</b> · '
                      '<a href="strategie-remplir.html">Sa stratégie</a>', okr)
        st = (self.d / "_vues/strategie-remplir.html").read_text(encoding="utf-8")
        for attendu in ("<h1>La stratégie des ateliers</h1>", "<strong>atelier</strong>", "<li>La lettre du club</li>",
                        "<th>Jour</th>", "<blockquote>Un atelier, c'est une promesse tenue.</blockquote>",
                        '<a href="https://exemple.org/ateliers" rel="noopener">le site</a>',
                        '<a href="okr-remplir.html">Ton OKR</a> · <b>Sa stratégie</b>', "Content-Security-Policy"):
            self.assertIn(attendu, st)
        self.assertNotIn("<script>", st)                                                       # témoin : échappé
        self.assertNotIn("type: strategie", st)
        self.assertEqual(objectif_page.du_canevas(self.d, "jeudi")[0]["strategie"], "strategie-remplir.html")

    def test_en_lien_seulement_les_adresses_gardees(self):
        self.cli(o, "strategie", "remplir", "strategie/ateliers.md")
        self.cli(o, "page", "remplir", "--lien")
        st = (self.d / "_vues/strategie-remplir-lien.html").read_text(encoding="utf-8")
        self.assertIn("Ton OKR (publie sa page en lien pour y revenir", st)
        self.assertEqual(self.cli(o, "strategie", "remplir", "https://claude.ai/artifact/strategie-fictive")[0], 0)
        self.assertEqual(objectif_page.du_canevas(self.d, "jeudi", True)[0]["strategie"],
                         "https://claude.ai/artifact/strategie-fictive")

    def test_refus_hors_de_l_instance_pas_un_markdown_ou_un_lien_avant_le_fichier(self):
        self.assertIn("rattache d'abord le fichier",
                      self.cli(o, "strategie", "remplir", "https://claude.ai/artifact/strategie-fictive")[1])
        for cible, attendu in (("../ailleurs.md", "hors de l'instance"), ("strategie/ateliers.txt", "Markdown"),
                               ("javascript:alert(1)", "Markdown"), ("strategie/absente.md", "qui existe")):
            with self.subTest(cible):
                code, out = self.cli(o, "strategie", "remplir", cible)
                self.assertEqual(code, 1)
                self.assertIn(attendu, out)
        self.assertFalse((self.d / "objectifs/remplir/strategie.yml").exists())


class LesPointsDeFocusEtKR(Base):
    """C-035 : les 2 à 4 points de focus d'un sprint, perdus à la migration ; « KR » (key result), le mot anglais."""

    def test_un_sprint_s_ouvre_avec_ses_points_de_focus(self):
        self.poser_okr()
        code, out = self.cli(o, "sprint", "remplir", "ouvrir", "--but", "publier le calendrier",
                             "--focus", "Calendrier écrit ; Validé avec le club")
        self.assertEqual(code, 0, out)
        self.assertIn("focus : Calendrier écrit ; Validé avec le club", out)
        self.cli(o, "page", "remplir")
        self.assertIn("<small>◦ Validé avec le club</small>", (self.d / "_vues/okr-remplir.html").read_text(encoding="utf-8"))
        code, out = self.cli(o, "sprint", "remplir", "clore", "--appris", "le club valide le lundi", "--verdict", "garder")
        self.assertEqual(code, 0, out)
        self.assertIn("1 à 4 points", self.cli(o, "sprint", "remplir", "ouvrir", "--but", "x", "--focus", "a;b;c;d;e")[1])

    def test_un_resultat_cle_peut_s_appeler_kr(self):
        rc = [{**r, "id": r["id"].replace("RC-", "KR-")} for r in OKR["critere"]["resultats"]]
        self.poser_okr({**OKR, "critere": {**OKR["critere"], "resultats": rc}})
        o.mesure(self.d, "remplir", J, 6, "la liste", None, "KR-inscrits")
        self.assertIn("relevé 6", "\n".join(o.ecran(o.point(self.d, "remplir", J)).splitlines()))
        with self.assertRaisesRegex(Refus, "parmi KR-inscrits, KR-retours"):                    # témoin : autre id
            o.mesure(self.d, "remplir", J, 6, "la liste", None, "OK-inscrits")

