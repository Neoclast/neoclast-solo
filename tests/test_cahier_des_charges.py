"""Le cahier des charges depuis le canevas (08/12/2026) : ce que le prototype joué sur un vrai projet a appris, dans le
moteur. Chaque test nomme le constat du débrief qu'il garde (chantier canevas, « 08/12 — le parcours du cahier des
charges, prototypé »). Données fictives seulement : une pâtisserie qui ouvre sa boutique en ligne."""
import contextlib
import io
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
import cahier  # noqa: E402
import tracking  # noqa: E402
import canevas  # noqa: E402
import init  # noqa: E402
import instance  # noqa: E402
import passage  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 8)
CAP = {"projets": [{"id": "patisserie", "nom": "Ma pâtisserie en ligne", "contexte": "professionnel",
                    "description": "vendre mes gâteaux en ligne"}]}
CANEVAS = {"projet": "patisserie", "nom": "La boutique en ligne de la pâtisserie",
           "cases": {"apporte": ["Des gâteaux de fête commandés en ligne, retirés en boutique"],
                     "pour_qui": ["Les parents qui préparent un anniversaire"],
                     "par_ou": ["Le site de la boutique, partagé par les clients"],
                     "lien": ["Un rappel avant chaque anniversaire de l'année suivante"],
                     "fais": ["Je cuis le matin et je prépare les retraits du soir"],
                     "appui": ["Mes recettes et mon four"],
                     "avec_qui": ["Le livreur de farine du quartier"],
                     "coute": ["Deux heures par jour le soir ; budget de 30 euros par mois"],
                     "rapporte": ["Des commandes régulières hors du samedi"]},
           "a_creuser": [{"texte": "La livraison à domicile", "va": "hors_version"},
                         {"texte": "Les parents commandent plus de deux semaines avant", "va": "hypothese"},
                         {"texte": "Accepter ou non les commandes du dimanche", "va": "decision"}]}
BLOCS = {
    "parcours": [{"qui": "Un parent pressé", "par_ou": "un lien partagé", "quoi": "commander un gâteau",
                  "etapes": ["choisit un gâteau", "choisit le jour du retrait"], "fin": "paie et reçoit sa confirmation"}],
    "priorites": {"indispensable": ["La commande en ligne avec le jour du retrait", "Le paiement à la commande"],
                  "important": ["Le rappel avant l'anniversaire suivant"], "un_plus": [], "pas_cette_version": ["La livraison"]},
    "regles": [{"regle": "Une commande se passe au moins 48 heures avant le retrait",
                "pourquoi": "un gâteau de fête se prépare la veille, avec des produits commandés"}],
    "remplace": [{"avant": "Les commandes par téléphone, notées sur un carnet", "apres": "Les commandes arrivent en ligne, jour de retrait compris"}],
    "effet": {"okr": "ventes-semaine",
              "mesures": [{"rc": "RC-commandes", "fonction": "La commande en ligne avec le jour du retrait"}]}}
# C-031 : les chiffres vivent dans l'OKR (un objectif de forme okr rattaché au canevas), une seule fois
OKR_PLAN = {"slug": "ventes-semaine", "projet": "patisserie", "objectif": "Vendre aussi en semaine, pas seulement le samedi",
            "ancre": {"canevas": "boutique", "case": "apporte"},
            "critere": {"forme": "okr", "resultats": [
                {"id": "RC-commandes", "mesure": "commandes passées en semaine, par semaine", "depart": 2, "valeur": 10,
                 "echeance": "2027-03-31", "source": "le relevé des commandes"}]},
            "jalons": [{"id": "J-final", "titre": "Les résultats clés atteints", "qui": "utilisateur",
                        "preuve_attendue": "les relevés de chaque résultat clé", "final": True}]}


def sortie(f, *a, **k):
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        code = f(*a, **k)
    return code, b.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        base = Path(self.t.name).resolve()
        self.d = base / "ada"
        self.projets = base / "NeoClast"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], "cap": CAP}, self.d, J), self.d)
        for p in (mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)}),
                  mock.patch.object(instance, "DOSSIER_PROJETS", str(self.projets))):
            p.start()
            self.addCleanup(p.stop)

    def poser(self, c=CANEVAS, ident="boutique"):
        f = Path(self.t.name) / "c.yml"
        f.write_text(yaml.safe_dump(c, allow_unicode=True), encoding="utf-8")
        return sortie(canevas.main, ["poser", ident, "--dit", str(f), "--racine", str(self.d), "--date", J.isoformat()])

    def okr(self, plan=None):
        import objectif
        if "patisserie" not in {x["id"] for x in objectif._etat(self.d)["projects"]}:
            objectif._ecrire(self.d, J, lambda e: e["projects"].append({"id": "patisserie", "name": "Pâtisserie",
                                                                        "context": "professionnel"}))
        p = plan or OKR_PLAN
        f = self.d / "objectifs" / p["slug"] / "objectif.yml"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(yaml.safe_dump(p, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def cli(self, *a, dit=None):
        a = list(a)
        if dit is not None:
            f = Path(self.t.name) / "dit.yml"
            f.write_text(yaml.safe_dump(dit, allow_unicode=True), encoding="utf-8")
            a += ["--dit", str(f)]
        return sortie(cahier.main, [*a, "--racine", str(self.d), "--date", J.isoformat()])

    def complet(self):
        self.poser()
        self.okr()
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit=BLOCS)


class LeCoutDitTempsEtArgent(Base):
    """Constat 1 : « aucun trou » une vingtaine de fois sur un coût qui ne disait ni temps ni argent."""

    def test_un_cout_rempli_mais_vide_de_sens_n_est_pas_aucun_trou(self):
        c = {**CANEVAS, "cases": {**CANEVAS["cases"], "coute": ["Pas de nouveau serveur"]}}
        code, out = self.poser(c)
        self.assertEqual(code, 0)
        self.assertNotIn("aucun trou", out)
        self.assertIn("ne dit pas le temps", out)
        self.assertIn("ne dit pas l'argent", out)
        self.assertIn("à compléter", sortie(canevas.main, ["liste", "--racine", str(self.d)])[1])

    def test_temoin_un_cout_qui_dit_temps_et_argent(self):
        self.assertIn("aucun trou", self.poser()[1])
        self.assertEqual(canevas.manques(canevas.exemple(self.d, J)), [])     # l'exemple du premier matin reste complet


class LeTriPorteParChaqueLigne(Base):
    """Constat 4 : un tri recompté se fausse dès qu'on fusionne ; chaque ligne porte son tri."""

    def test_une_ligne_triee_se_garde_et_se_montre(self):
        self.poser()
        c = next(x for x in canevas.poses(self.d) if x["id"] == "boutique")
        self.assertEqual(canevas.creuser_va(c["a_creuser"][0]), "hors_version")
        self.assertIn("→ hors de cette version", canevas.ecran(c))
        page = canevas.donnees(self.d, J)["canevas"]
        self.assertTrue(all(isinstance(x, str) for c in page for x in c["a_creuser"]))   # la page lit des textes

    def test_un_tri_inconnu_est_refuse_sans_rien_ecrire(self):
        c = {**CANEVAS, "a_creuser": [{"texte": "Le nom", "va": "peut-etre"}]}
        code, out = self.poser(c)
        self.assertEqual(code, 2)
        self.assertIn("rien n'est écrit", out)

    def test_le_passage_lit_toujours_les_lignes_triees(self):
        self.poser()
        t = passage.texte(self.d, self._dit(), J)
        self.assertIn("La livraison à domicile", t)
        self.assertNotIn("{'texte'", t)

    def _dit(self):
        f = Path(self.t.name) / "p.yml"
        f.write_text(yaml.safe_dump({"nom": "Boutique", "idee": "vendre en ligne", "canevas": "boutique"}, allow_unicode=True))
        return passage.lire_dit(f)

    def test_le_controle_nomme_la_ligne_pas_triee(self):
        c = {**CANEVAS, "a_creuser": CANEVAS["a_creuser"] + ["Un salon de thé"]}
        self.poser(c)
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit=BLOCS)
        res = {t: det for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        tri = next(det for t, det in res.items() if "trié" in t)
        self.assertEqual(tri, ["pas triée : Un salon de thé"])


class LeParcours(Base):
    def test_ouvrir_sans_canevas_est_refuse(self):
        code, out = self.cli("ouvrir", "boutique")
        self.assertEqual(code, 2)
        self.assertIn("le canevas d'abord", out)

    def test_le_repere_bloc_n_sur_6(self):
        self.poser()
        code, out = self.cli("ouvrir", "boutique")
        self.assertEqual(code, 0)
        self.assertIn("bloc 1 sur 6 : les parcours", out)
        self.assertIn("bloc 2 sur 6", self.cli("noter", "boutique", dit={"parcours": BLOCS["parcours"]})[1])

    def test_une_proposition_en_attente_bloque_le_bloc(self):
        self.poser()
        self.cli("ouvrir", "boutique")
        p = [{**BLOCS["parcours"][0], "origine": "proposition"}]
        self.assertIn("bloc 1 sur 6", self.cli("noter", "boutique", dit={"parcours": p})[1])
        res = {t: det for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        self.assertTrue(any("parcours : Un parent pressé" in d for d in res["Aucune proposition n'attend ton oui"]))

    def test_le_controle_nomme_ce_qui_manque_jamais_par_un_compte(self):
        self.poser()
        self.cli("ouvrir", "boutique")
        code, out = self.cli("controle", "boutique")
        self.assertEqual(code, 1)
        for attendu in ("aucun parcours écrit", "rien d'indispensable écrit", "aucune règle écrite", "pas d'OKR",
                        "n'est pas encore écrit"):
            self.assertIn(attendu, out)

    def test_une_cible_sans_sa_fonction_est_nommee(self):
        """Constat 5 : une cible visée alors que sa page était rangée plus tard — vue par la session, pas par le contrôle."""
        self.poser()
        self.okr()
        self.cli("ouvrir", "boutique")
        effet = {**BLOCS["effet"], "mesures": [{**BLOCS["effet"]["mesures"][0], "fonction": "Une page des fidèles"}]}
        self.cli("noter", "boutique", dit={**BLOCS, "effet": effet})
        res = {t: det for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        self.assertTrue(any("quelle priorité" in d for t, det in res.items() for d in det))
        self.cli("noter", "boutique", dit={"effet": BLOCS["effet"]})                     # témoin : la fonction existe
        res = {t for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        self.assertFalse(any("effet" in t for t in res))

    def test_un_bloc_passe_reste_un_trou_nomme(self):
        self.poser()
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit={**{k: v for k, v in BLOCS.items() if k != "remplace"}, "passes": ["remplace"]})
        res = {t: (ok, det) for ok, t, det in cahier.controle(self.d, "boutique")}
        ok, det = res["Ce que ça remplace est écrit"]
        self.assertTrue(ok)
        self.assertIn("le Product Builder IA te le demandera", det[0])


class LEcritureEtLAlignementDOffice(Base):
    """R19 (impératif) : l'alignement joué d'office ; constat 2 : « prêt pour le Product Builder IA » dit trop tôt, trois fois."""

    def test_ecrire_raccorde_et_le_moteur_voit_le_cahier(self):
        self.complet()
        code, out = self.cli("ecrire", "boutique")
        self.assertEqual(code, 0)
        cdc = self.projets / "boutique/CDC.md"
        self.assertTrue(cdc.is_file())
        self.assertIn("- Canevas d'origine : « boutique »", cdc.read_text(encoding="utf-8"))
        self.assertEqual([x.resolve() for x in canevas.cahiers(self.d, "boutique")], [cdc.resolve()])
        self.assertIn("L'ALIGNEMENT, joué d'office", out)
        for lettre in "ABCDEFGHIJKL":
            self.assertIn(f"\n## {lettre}. ", cdc.read_text(encoding="utf-8"))

    def test_pas_pret_pour_method_tant_que_le_canevas_ne_porte_pas_les_decisions(self):
        self.complet()
        out = self.cli("ecrire", "boutique")[1]
        self.assertNotIn("✅ prêt pour le Product Builder IA", out)
        self.assertIn("aucun renvoi sur le canevas", out)                       # option B : les règles, un renvoi
        self.assertNotIn("Ce que ça rapporte", out)                             # C-031 : la cible ne se recopie plus
        c = {**CANEVAS, "cases": {**CANEVAS["cases"],
             "fais": CANEVAS["cases"]["fais"] + ["1 règle du métier, dans le cahier des charges (rubrique G)"]}}
        self.assertIn("↔ ce canevas a un cahier des charges", self.poser(c)[1])  # le rappel du moteur joue
        out = self.cli("ecrire", "boutique")[1]
        self.assertIn("✅ prêt pour le Product Builder IA", out)
        self.assertIn("une aide", out)                                          # jamais présenté comme une preuve

    def test_une_ligne_du_canevas_absente_du_cahier_est_nommee(self):
        self.complet()
        self.cli("ecrire", "boutique")
        cdc = self.projets / "boutique/CDC.md"
        cdc.write_text(cdc.read_text(encoding="utf-8").replace("Le livreur de farine du quartier", "un fournisseur"), encoding="utf-8")
        res = {t: det for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        det = res["Le canevas et le cahier des charges sont alignés, dans les deux sens"]
        self.assertTrue(any("Le livreur de farine du quartier" in d for d in det))

    def test_le_lien_se_verifie_comme_le_moteur_le_lit(self):
        """Constat 2 : le mot « Canevas d'origine » présent, mais le dossier pas raccordé — le moteur ne voyait rien."""
        self.complet()
        self.cli("ecrire", "boutique")
        (self.projets / "boutique/.claude/neoclast-assistant").unlink()
        res = {t: det for ok, t, det in cahier.controle(self.d, "boutique") if not ok}
        self.assertIn("le moteur ne voit pas ce cahier des charges", res["Le cahier des charges est relié à son canevas (comme le moteur le lit)"][0])

    def test_ecrire_deux_fois_ne_double_rien(self):
        """Constat 2 : le générateur relisait sa propre sortie et doublait des lignes."""
        self.complet()
        self.cli("ecrire", "boutique")
        un = (self.projets / "boutique/CDC.md").read_text(encoding="utf-8")
        self.cli("ecrire", "boutique")
        self.assertEqual((self.projets / "boutique/CDC.md").read_text(encoding="utf-8"), un)
        self.assertEqual(len(list((self.projets / "boutique/_archive").glob("*.md"))), 1)

    def test_un_cahier_ecrit_par_quelqu_un_d_autre_n_est_jamais_touche(self):
        self.complet()
        (self.projets / "boutique").mkdir(parents=True)
        (self.projets / "boutique/CDC.md").write_text("# Mon cahier à moi\n\n## K. Faits\n- 3 tables mesurées\n", encoding="utf-8")
        code, out = self.cli("ecrire", "boutique")
        self.assertEqual(code, 2)
        self.assertIn("jamais remplacé", out)
        self.assertEqual((self.projets / "boutique/CDC.md").read_text(encoding="utf-8")[:18], "# Mon cahier à moi")

    def test_un_cahier_repris_par_method_n_est_plus_touche(self):
        self.complet()
        self.cli("ecrire", "boutique")
        (self.projets / "boutique/.neoclast").mkdir()
        code, out = self.cli("ecrire", "boutique")
        self.assertEqual(code, 2)
        self.assertIn("le Product Builder IA l'a déjà repris", out)

    def test_les_faits_d_un_cahier_existant_sont_gardes_tels_quels(self):
        self.poser()
        (self.projets / "boutique").mkdir(parents=True)
        (self.projets / "boutique/CDC.md").write_text(
            "# Cahier\n\n- Canevas d'origine : « boutique »\n\n## K. Faits déjà mesurés\n- Le site actuel a 12 pages\n", encoding="utf-8")
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit=BLOCS)
        self.cli("ecrire", "boutique")
        t = (self.projets / "boutique/CDC.md").read_text(encoding="utf-8")
        self.assertIn("- Le site actuel a 12 pages", t)
        self.assertEqual(t.count("- Le site actuel a 12 pages"), 1)

    def test_plan_n_ecrit_rien(self):
        self.complet()
        code, out = self.cli("ecrire", "boutique", "--plan")
        self.assertEqual(code, 0)
        self.assertIn("rien n'est écrit", out)
        self.assertFalse((self.projets / "boutique/CDC.md").exists())


class LesCiblesViventDansLOkr(Base):
    """C-031 (R23, R24) : « si ils ne sont pas utiles pour méthode, faut vraiment les retirer du cahier des charges » ;
    l'OKR rattaché au canevas, une seule source — la cible écrite une fois, jamais recopiée ni demandée deux fois."""

    def test_une_cible_dans_le_journal_est_refusee_sans_rien_ecrire(self):
        self.complet()
        avant = (self.d / cahier.DOSSIER / "boutique.yml").read_text(encoding="utf-8")
        for effet in ({"okr": "ventes-semaine", "mesures": [{"rc": "RC-commandes", "vise": "10 par semaine"}]},
                      {"objectif": "Vendre en semaine", "mesures": []},
                      {"okr": "ventes-semaine", "mesures": [{"rc": "RC-commandes", "depart": "2"}]}):
            with self.subTest(effet):
                code, out = self.cli("noter", "boutique", dit={"effet": effet})
                self.assertEqual(code, 2)
                self.assertIn("vivent dans l'OKR, une seule fois", out)
        self.assertEqual((self.d / cahier.DOSSIER / "boutique.yml").read_text(encoding="utf-8"), avant)

    def test_le_cahier_garde_la_mesure_jamais_la_cible(self):
        self.complet()
        out = self.cli("ecrire", "boutique", "--plan")[1]
        b = out.split("## B.")[1].split("## C.")[0]
        self.assertIn("| commandes passées en semaine, par semaine | 2 | le relevé des commandes |", b)
        self.assertIn("vivent dans l'OKR « ventes-semaine »", b)
        for cible in ("Visé", "| 10 |", "2027-03-31"):                           # témoin : la cible n'y est pas
            self.assertNotIn(cible, out)
        self.cli("page", "boutique")
        page = (self.d / "_vues/cahier-boutique.html").read_text(encoding="utf-8")
        self.assertNotIn("Visé", page)
        self.assertIn("Les cibles vivent dans ton OKR", page)

    def test_la_version_validee_de_l_okr_fait_foi(self):
        """Un `objectif.yml` modifié sans trajectoire ne change pas ce que le cahier des charges reprend : la dernière
        version validée fait foi, comme sur la page de l'OKR."""
        import objectif
        self.complet()
        objectif.valider(self.d, "ventes-semaine", J)
        f = self.d / "objectifs/ventes-semaine/objectif.yml"
        f.write_text(f.read_text(encoding="utf-8").replace("depart: 2", "depart: 5"), encoding="utf-8")
        b = self.cli("ecrire", "boutique", "--plan")[1].split("## B.")[1].split("## C.")[0]
        self.assertIn("| commandes passées en semaine, par semaine | 2 |", b)
        self.assertNotIn("| 5 |", b)

    def test_une_mesure_par_resultat_cle(self):
        self.complet()
        deux = {**OKR_PLAN, "critere": {"forme": "okr", "resultats": OKR_PLAN["critere"]["resultats"] + [
            {"id": "RC-fideles", "mesure": "parents qui recommandent l'année suivante", "depart": 0, "valeur": 15,
             "source": "le carnet des rappels"}]}}
        self.okr(deux)
        det = {t: d for ok, t, d in cahier.controle(self.d, "boutique") if not ok}
        effet = next(d for t, d in det.items() if "effet" in t.lower())
        self.assertTrue(any("RC-fideles" in x and "une mesure par résultat clé" in x for x in effet), effet)
        self.cli("noter", "boutique", dit={"effet": {"okr": "ventes-semaine", "mesures": [
            {"rc": "RC-commandes", "fonction": "La commande en ligne avec le jour du retrait"},
            {"rc": "RC-fideles", "fonction": "Le rappel avant l'anniversaire suivant"}, {"rc": "RC-perdu", "fonction": "x"}]}})
        effet = next(d for ok, t, d in cahier.controle(self.d, "boutique") if not ok and "effet" in t.lower())
        self.assertEqual(len(effet), 1)
        self.assertIn("« RC-perdu » n'est pas un résultat clé", effet[0])

    def test_l_okr_rattache_a_un_autre_canevas_ou_pas_un_okr(self):
        self.complet()
        autre = {**CANEVAS, "nom": "L'offre des ateliers"}
        self.poser(autre, "ateliers")
        self.okr({**OKR_PLAN, "ancre": {"canevas": "ateliers", "case": "fais"}})
        self.assertFalse([t for ok, t, _ in cahier.controle(self.d, "boutique") if not ok and "effet" in t.lower()])
        # C-032 : un autre canevas du même projet (la stratégie qui porte le produit) est accepté ; d'un autre, non
        (self.d / canevas.DOSSIER / "ecole.yml").write_text(yaml.safe_dump(
            {"projet": "ecole", "nom": "L'école de pâtisserie", "cases": {"apporte": ["Des cours"]}}, allow_unicode=True),
            encoding="utf-8")
        self.okr({**OKR_PLAN, "ancre": {"canevas": "ecole", "case": "fais"}})
        det = [d for ok, t, ds in cahier.controle(self.d, "boutique") if not ok for d in ds]
        self.assertTrue(any("rattaché au canevas « ecole », d'un autre projet" in d for d in det), det)
        self.okr({k: v for k, v in OKR_PLAN.items() if k != "ancre"} | {"critere": {
            "forme": "chiffre", "mesure": "commandes", "valeur": 10, "source": "relevé"}})
        det = [d for ok, t, ds in cahier.controle(self.d, "boutique") if not ok for d in ds]
        self.assertTrue(any("n'est pas un OKR" in d for d in det), det)
        self.okr()                                                              # témoin : l'OKR du canevas
        self.assertFalse([t for ok, t, _ in cahier.controle(self.d, "boutique") if not ok and "effet" in t.lower()])


class LePassageDeRelais(Base):
    """R27 (C-031) : « je veux vraiment que tu le crées pour que je n'ai plus qu'à l'ouvrir dans VS Code et puis
    démarrer le onboarding » — le geste, en Python, quand le contrôle dit « prêt pour le Product Builder IA »."""

    def setUp(self):
        super().setUp()
        self.gitconf = Path(self.t.name) / "gitconfig"
        self.gitconf.write_text("[user]\n\tname = Personne Fictive\n\temail = fictive@example.invalid\n", encoding="utf-8")
        p = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(self.gitconf), "GIT_CONFIG_NOSYSTEM": "1"})
        p.start()
        self.addCleanup(p.stop)

    def pret(self):
        self.complet()
        self.poser({**CANEVAS, "cases": {**CANEVAS["cases"],
                    "fais": CANEVAS["cases"]["fais"] + ["1 règle du métier, dans le cahier des charges (rubrique G)"]}})
        out = self.cli("ecrire", "boutique")[1]
        self.assertIn("✅ prêt pour le Product Builder IA", out)
        return self.projets / "boutique"

    def git(self, d, *a):
        import subprocess
        return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True).stdout

    def test_pas_pret_rien_n_est_cree(self):
        self.complet()
        self.cli("ecrire", "boutique")                                         # le renvoi des règles manque encore
        code, out = self.cli("relais", "boutique")
        self.assertEqual(code, 2)
        self.assertIn("pas encore prêt pour le Product Builder IA", out)
        d = self.projets / "boutique"
        self.assertFalse((d / ".git").exists())
        self.assertFalse((d / "ENTREE_ONBOARDING.md").exists())

    def test_le_dossier_pret_a_ouvrir_dans_vs_code(self):
        d = self.pret()
        code, out = self.cli("relais", "boutique")
        self.assertEqual(code, 0, out)
        self.assertIn("dépôt git : créé · premier commit : fait", out)
        self.assertIn("/onboarding-methodology", out)
        e = (d / "ENTREE_ONBOARDING.md").read_text(encoding="utf-8")
        for repere in ("`CDC.md`", "§ F", "2 indispensable(s)", "(`CDC.md` § G) : 1, chacune avec son pourquoi", "L'OKR « ventes-semaine »",
                       "ne pas reposer la question", "§ J (2 ligne(s))"):
            self.assertIn(repere, e)
        for cible in ("10", "2027-03-31", "Une commande se passe au moins 48 heures"):   # renvoie, ne recopie pas
            self.assertNotIn(cible, e)
        suivis = self.git(d, "ls-files").split()
        self.assertEqual(sorted(suivis), [".gitignore", "CDC.md", "ENTREE_ONBOARDING.md"])
        self.assertIn(".claude/neoclast-assistant", (d / ".gitignore").read_text(encoding="utf-8"))
        self.assertEqual(self.git(d, "branch", "--show-current").strip(), "main")
        code, out = self.cli("relais", "boutique")                              # rejoué : rien de cassé, rien en double
        self.assertIn("dépôt git : déjà là, gardé · premier commit : rien de nouveau à commiter", out)
        self.assertEqual(self.git(d, "rev-list", "--count", "HEAD").strip(), "1")

    def test_le_relais_pose_la_construction_au_suivi_et_le_matin_la_rappelle(self):   # C-047
        import construire
        self.pret()
        code, out = self.cli("relais", "boutique")
        self.assertEqual(code, 0, out)
        self.assertIn("action CONSTRUIRE-boutique posée au suivi, due aujourd'hui (échéance de l'objectif : 2027-03-31)", out)
        etat = tracking.read_json(self.d / "suivi/etat.json")
        a = next(x for x in etat["actions"] if x["id"] == "CONSTRUIRE-boutique")
        self.assertEqual((a["project_id"], a["domain"], a["status"], a["review"]["date"]),
                         ("patisserie", "construction", "prete", J.isoformat()))
        self.assertEqual(tracking.validate(etat, self.d), [])
        self.assertIn("existe déjà : gardée", self.cli("relais", "boutique")[1])          # rejoué : jamais en double
        self.assertEqual(sum(x["id"] == "CONSTRUIRE-boutique" for x in tracking.read_json(self.d / "suivi/etat.json")["actions"]), 1)
        trois = J.fromordinal(J.toordinal() + 3)
        data, lignes = {}, ["☀️ MATIN", "📅 AGENDA"]
        self.assertTrue(construire.reco(data, etat, trois, "la reco du jour").startswith("lancer la construction de "))
        construire.en_tete(data, lignes, lambda d, l: l.insert(1, "📨 RÉPONSE REÇUE"))
        self.assertEqual(lignes[1], "📨 RÉPONSE REÇUE")                                   # les réponses d'abord
        self.assertIn("🚀 PRÊT À CONSTRUIRE", lignes[2])
        self.assertIn("depuis 3 j, ça n'attend que toi, ça presse · J-", lignes[2])
        a["status"], a["evidence"] = "terminee", [{"kind": "decision"}]                    # témoin : lancée, plus de rappel
        data, lignes = {}, ["☀️ MATIN"]
        self.assertEqual(construire.reco(data, etat, trois, "x"), "x")
        construire.en_tete(data, lignes, lambda d, l: None)
        self.assertEqual(lignes, ["☀️ MATIN"])

    def test_sans_identite_git_les_fichiers_sont_prets_sans_commit(self):
        """Le compte « essai » : une machine où git ne connaît personne."""
        self.gitconf.write_text("", encoding="utf-8")
        d = self.pret()
        with mock.patch.dict(os.environ, {"HOME": self.t.name}):
            code, out = self.cli("relais", "boutique")
        self.assertEqual(code, 0, out)
        self.assertIn("pas encore : git ne connaît pas ton nom", out)
        self.assertIn("ENTREE_ONBOARDING.md", self.git(d, "diff", "--cached", "--name-only"))

    def test_repris_par_method_ou_entree_d_autrui_jamais_touches(self):
        d = self.pret()
        (d / "ENTREE_ONBOARDING.md").write_text("la mienne\n", encoding="utf-8")
        self.assertIn("n'a pas été écrit par l'assistant", self.cli("relais", "boutique")[1])
        self.assertEqual((d / "ENTREE_ONBOARDING.md").read_text(encoding="utf-8"), "la mienne\n")
        (d / "ENTREE_ONBOARDING.md").unlink()
        (d / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        self.assertIn("le Product Builder IA l'a déjà repris", self.cli("relais", "boutique")[1])
        self.assertFalse((d / ".git").exists())

    def test_un_nom_garde_et_une_adresse_ne_sortent_pas(self):
        self.poser()
        self.okr()
        self.cli("ouvrir", "boutique", "--titre", "La boutique de Fictive Odile, fictive@example.invalid")
        self.cli("noter", "boutique", dit={**BLOCS, "ecarts_voulus": ["Fictive Odile"]})
        self.poser({**CANEVAS, "cases": {**CANEVAS["cases"],
                    "fais": CANEVAS["cases"]["fais"] + ["1 règle du métier, dans le cahier des charges (rubrique G)"]}})
        self.cli("ecrire", "boutique")
        self.cli("relais", "boutique")
        e = (self.projets / "boutique/ENTREE_ONBOARDING.md").read_text(encoding="utf-8")
        self.assertNotIn("Fictive Odile", e)
        self.assertNotIn("@example.invalid", e)


class LaPage(Base):
    def test_la_page_dit_pas_encore_puis_pret(self):
        self.complet()
        code, out = self.cli("page", "boutique", "--lien")
        self.assertEqual(code, 0)
        p = self.d / "_vues/cahier-boutique-lien.html"
        t = p.read_text(encoding="utf-8")
        self.assertIn("Pas encore", t)
        self.assertIn("Un parent pressé", t)
        self.assertNotIn("<script", t)                                          # rien à exécuter : une case à cocher suffit
        self.assertIn('class="a-manque"', t)

    def test_un_texte_piege_reste_du_texte(self):
        self.poser()
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit={"parcours": [{"qui": "<img src=x onerror=alert(1)>", "fin": "paie"}]})
        self.cli("page", "boutique")
        t = (self.d / "_vues/cahier-boutique.html").read_text(encoding="utf-8")
        self.assertNotIn("<img src=x", t)
        self.assertIn("&lt;img src=x", t)


class LeSkillEtSaPlace(unittest.TestCase):
    """T5 et T6 : le skill natif, seul endroit qui décrit le parcours ; ce que le prototype a appris, écrit dedans."""

    def lire(self, f):
        return (ROOT / f).read_text(encoding="utf-8")

    def test_le_skill_porte_les_lecons_du_prototype(self):
        s = self.lire(".claude/skills/cdc-requirements/SKILL.md")
        for repere in ("📍 bloc N sur 6", "refusée (⛔) arrête tout", "**même s'il est fini**", "Plusieurs réponses à la fois",
                       "dis comment tu la lis", "Une note à part", "Relever l'existant avant de proposer",
                       "fois, dans son OKR**", "mesure par résultat clé**", "jamais la cible ni l'échéance", "est un **processus**", "la priorité qui la rend possible",
                       "L'alignement, d'office, sans qu'il le demande", "**relis aussi toi-même**", "jamais « prêt pour le Product Builder IA » avant",
                       "Le canevas du produit, pas celui de l'offre", "Un canevas de skill n'est pas un nouveau projet",
                       "Je ne dois pas avoir à te dire maintenant tu alignes les deux"):
            self.assertIn(repere, s, repere)

    def test_le_skill_est_pose_avec_le_socle_et_le_parcours_y_mene(self):
        import yaml                                       # 21/12 : sorti de l'installation, il vit dans le module `product`
        t = yaml.safe_load(self.lire("modules.yml"))
        self.assertEqual(t["modules"]["product"]["skills"], ["cdc-requirements"])
        self.assertNotIn("toujours", t["modules"]["product"])
        self.assertNotIn("cdc-requirements", t["modules"]["core"]["skills"])
        self.assertEqual(t["herite"], {"cahier-des-charges": "product"})          # qui l'avait le garde
        m = self.lire(".claude/skills/modules/SKILL.md")
        self.assertIn("par le skill `cdc-requirements`", m)
        self.assertNotIn("Trois blocs courts", m)                                   # témoin : l'ancien chemin est parti
        self.assertIn("**son canevas d'abord**", m)
        self.assertIn("**son nom, proposé en plusieurs**", m)
        c = self.lire(".claude/skills/canevas/SKILL.md")
        self.assertIn("la seule ligne de renvoi", c)                                 # option B : plus de règle dans « Ce que je fais »
        self.assertNotIn("une règle de fonctionnement → « Ce que je fais »", c)
        self.assertIn('["cahier"]', self.lire("scripts/solo.py"))


class LeCanevasDuSkill(Base):
    """T6 : un skill sans son canevas se dit au moment où il naît (rappel, jamais un refus)."""

    def inscrire(self, nom="recettes"):
        import perso
        (self.d / "suivi").mkdir(exist_ok=True)
        (self.d / "suivi/premier-projet.json").write_text('{"tu": "2026-12-23"}\n', encoding="utf-8")   # le premier projet est passé : la règle des outils suivants
        (self.d / f".claude/skills/{nom}").mkdir(parents=True, exist_ok=True)
        (self.d / f".claude/skills/{nom}/SKILL.md").write_text("---\nname: x\ndescription: y\n---\n", encoding="utf-8")
        return sortie(perso.main, ["inscrire", f".claude/skills/{nom}", "--quoi", "mes recettes", "--pourquoi", "mon métier"])

    def test_sans_canevas_le_rappel(self):
        code, out = self.inscrire()
        self.assertEqual(code, 0)
        self.assertIn("⚠️ aucun canevas rattaché à .claude/skills/recettes : on le fait ?", out)   # C-039 : tout outil

    def test_temoin_avec_son_canevas_rien(self):
        self.poser({**CANEVAS, "skill": "recettes"}, ident="recettes")
        code, out = self.inscrire()
        self.assertEqual(code, 0)
        self.assertNotIn("aucun canevas rattaché", out)


class RienNeSortNiNeSePerdEnSilence(Base):
    """Relecture du 08/12 : un nom gardé dans l'assistant et une adresse e-mail ne sortent jamais dans le dossier du
    projet ; une ligne du cahier remplacé qui ne se retrouve pas est nommée avant le oui."""

    def test_un_ecart_voulu_et_une_adresse_ne_sortent_pas(self):
        c = {**CANEVAS, "cases": {**CANEVAS["cases"], "avec_qui": ["Camille, ma voisine graphiste", "Écrire à contact@exemple.fr"]}}
        self.poser(c)
        self.cli("ouvrir", "boutique")
        self.cli("noter", "boutique", dit={**BLOCS, "ecarts_voulus": ["Camille, ma voisine graphiste"]})
        self.cli("ecrire", "boutique")
        t = (self.projets / "boutique/CDC.md").read_text(encoding="utf-8")
        self.assertNotIn("Camille", t)
        self.assertNotIn("contact@exemple.fr", t)
        self.assertIn("[adresse retirée]", t)
        res = {t_: det for ok, t_, det in cahier.controle(self.d, "boutique") if not ok}
        align = res.get("Le canevas et le cahier des charges sont alignés, dans les deux sens", [])
        self.assertFalse(any("Camille" in d for d in align))                    # l'écart voulu n'est pas compté

    def test_une_ligne_perdue_est_nommee_avant_le_oui(self):
        self.complet()
        self.cli("ecrire", "boutique")
        cdc = self.projets / "boutique/CDC.md"
        cdc.write_text(cdc.read_text(encoding="utf-8") + "\n- Les commandes groupées des écoles du quartier\n", encoding="utf-8")
        code, out = self.cli("ecrire", "boutique", "--plan")
        self.assertEqual(code, 0)
        self.assertIn("ne se retrouvent pas dans le", out)
        self.assertIn("Les commandes groupées des écoles du quartier", out)

    def test_repris_par_method_se_lit_aussi_a_son_prd(self):
        self.complet()
        self.cli("ecrire", "boutique")
        (self.projets / "boutique/PRD.md").write_text("# PRD\n", encoding="utf-8")
        code, out = self.cli("ecrire", "boutique")
        self.assertEqual(code, 2)
        self.assertIn("le Product Builder IA l'a déjà repris (PRD.md)", out)

    def test_le_lien_de_la_page_se_garde(self):
        self.complet()
        self.assertIn("cahier lien boutique", self.cli("page", "boutique", "--lien")[1])
        self.assertEqual(self.cli("lien", "boutique", "pas-une-adresse")[0], 2)
        self.cli("lien", "boutique", "https://exemple.org/page/abc123")
        self.assertIn("republie-la à son lien, qui ne change pas : https://exemple.org/page/abc123",
                      self.cli("page", "boutique", "--lien")[1])


class LeVerrouLaissePasserLeParcours(Base):
    """Sept refus du verrou mesurés le 08/12 : les lignes que le skill fait taper passent, et le journal se lit."""

    def test_les_commandes_du_skill_passent(self):
        sys.path.insert(0, str(ROOT / "scripts/hooks"))
        import verrou_fichiers as v
        with mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(self.d)}):
            for ligne in ("python3 scripts/ada.py cahier ouvrir boutique",
                          f"python3 scripts/ada.py cahier noter boutique --dit {self.t.name}/x.yml",
                          "python3 scripts/ada.py cahier controle boutique", "python3 scripts/ada.py cahier ecrire boutique --plan",
                          "python3 scripts/ada.py cahier ecrire boutique", "python3 scripts/ada.py cahier page boutique --lien",
                          "python3 scripts/ada.py cahier lien boutique https://exemple.org/p",
                          f"python3 scripts/ada.py canevas poser boutique --dit {self.t.name}/c.yml"):
                raison, _ = v._juger({"tool_input": {"command": ligne}, "cwd": str(self.d)}, "")
                self.assertIsNone(raison, f"{ligne} → {raison}")
            raison, _ = v._juger({"tool_input": {"file_path": str(self.d / "journal/cahier-des-charges/boutique.yml")},
                                  "cwd": str(self.d)}, "--lecture")
            self.assertIsNone(raison, raison)


if __name__ == "__main__":
    unittest.main()


class LeScanDeDivision(Base):
    """C-032 : « la scanner et dire si cette canvas se suffit à elle-même ou s'il faut la diviser » — mécanique puis
    jugé : ce que les données prouvent, les cinq signaux en questions, rien d'écrit."""

    def scan(self, ident="boutique"):
        return sortie(canevas.main, ["scan", ident, "--racine", str(self.d), "--date", J.isoformat()])

    def empreinte(self):
        return sorted((str(f.relative_to(self.d)), f.read_bytes()) for f in self.d.rglob("*") if f.is_file())

    def test_un_canevas_seul_les_cinq_questions_et_rien_d_ecrit(self):
        self.poser()
        avant = self.empreinte()
        code, out = self.scan()
        self.assertEqual(code, 0, out)
        self.assertIn("se suffit-il", out)
        self.assertIn("rien de mécanique", out)
        self.assertEqual(out.count("?\n") + out.rstrip().endswith("?"), 5 + 1)              # titre + cinq signaux
        self.assertEqual(self.empreinte(), avant)                                           # le scan n'écrit rien
        self.assertEqual(self.scan("inconnu")[0], 2)

    def test_une_mesure_hors_du_produit_se_voit_et_l_okr_d_un_produit_interroge(self):
        self.complet()
        out = self.scan()[1]
        self.assertIn("ce canevas a un cahier des charges (c'est un produit) et un OKR s'y rattache", out)
        self.assertNotIn("hors du produit »)", out)                                          # témoin : pas encore
        self.cli("noter", "boutique", dit={"effet": {"okr": "ventes-semaine", "mesures": [
            {"rc": "RC-commandes", "fonction": cahier.HORS_PRODUIT}]}})
        out = self.scan()[1]
        self.assertIn("« commandes passées en semaine, par semaine » (RC-commandes) : le cahier des charges de ce produit "
                      "dit qu'il ne le compte pas", out)

    def test_poser_un_canevas_propose_le_scan(self):
        self.assertIn("canevas scan boutique", self.poser()[1])

