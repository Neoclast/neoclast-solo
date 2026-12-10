"""/promoter (21/11/2026) : une fiche par sujet × public, trois formats, chaque affirmation reliée à une preuve précise
(valeur, période, périmètre), seule une preuve citée qui change fait relire, rien sans « appliquer ». Fixtures fictives."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

pr = interview = lint = None             # importés après la création de l'instance (fiches lit config/instance.yml)

J = date(2026, 11, 21)
FAITS = """# Les faits validés de Lou

| Chiffre | Source | Validé le | Id | Périmètre | Période |
|---|---|---|---|---|---|
| 40 k€ de chiffre d'affaires | comptes annuels | 2026-11-01 | ca-atelier | atelier-lou | 2025 |
| 12 clients récurrents | tableau de suivi | 2026-11-01 | clients-moi | moi | 2024-2026 |
| 300 utilisateurs actifs | statistiques | 2026-11-01 | usage-jardin | jardin-nord | octobre 2026 |
| 4 chefs d'équipe formés à l'outil de préparation, qui l'ont adopté | feuilles d'émargement | 2026-11-01 | formation-chefs | moi | 2025 |
| 8 ans d'expérience | CV | 2026-11-01 |  |  |  |

## À confirmer
"""
VENTURE = """---
type: venture
statut: actif
resume: {nom}
cree: '2026-11-01'
maj: '2026-11-01'
nom: {nom}
stade: clients
pitch: Deux phrases.
prochaine_etape: avancer
ce_que_l_assistant_fait: relances
{extra}---
# {nom}
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        rep = {**test_init.REP, "amorce": {"reponse": "J'aide les petites équipes à s'organiser, et j'aimerais le dire "
                                                      "à des recruteurs.", "public": "recruteur-rh"}}
        init.appliquer(init.plan(rep, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        global pr, interview, lint
        import interview as _i, lint as _l, promoter as _p
        pr, interview, lint = _p, _i, _l
        self.dossier = self.d / "10-lou"
        (self.dossier / "faits.md").write_text(FAITS, encoding="utf-8")
        self.venture("atelier-lou", "Atelier Lou")
        self.venture("jardin-nord", "Jardin Nord", "utilisateurs: les jardiniers amateurs\n")

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def venture(self, slug, nom, extra=""):
        p = self.d / "20-ventures" / slug / "_fiche.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(VENTURE.format(nom=nom, extra=extra), encoding="utf-8")

    def ecrire(self, sujet, public, texte, fmt="courte", issue="appliquer", questions=None, **kw):
        return pr.appliquer(self.d, {"sujet": sujet, "public": public, "questions": questions or [],
                                     "propositions": [{"format": fmt, "apres": texte, "issue": issue, **kw}]}, J)

    def refus(self, sujet, public, texte):
        with self.assertRaises(pr.Refus) as c:
            self.ecrire(sujet, public, texte)
        return str(c.exception)

    def changer_fait(self, avant, apres):
        f = self.dossier / "faits.md"
        f.write_text(f.read_text(encoding="utf-8").replace(avant, apres), encoding="utf-8")

    def photo(self):
        return {str(p.relative_to(self.d)): p.read_bytes() for p in sorted(self.d.rglob("*"))
                if p.is_file() and not p.is_symlink() and ".git" not in p.parts}

    def etat(self, sujet, public, fmt="courte"):
        return pr.etat_pitch(self.d, sujet, public)[fmt]["etat"]


class Preuves(Base):
    # critère 1
    def test_un_chiffre_d_un_projet_attribue_a_un_autre_est_refuse(self):
        r = self.refus("jardin-nord", "investisseur", "Jardin Nord a fait 40 k€ en 2025. [p:ca-atelier]")
        self.assertIn("ca-atelier", r)
        self.assertIn("atelier-lou", r)
        self.assertFalse((self.d / pr.chemin_pitch("jardin-nord", "investisseur")).exists())

    def test_temoin_le_meme_chiffre_dans_son_projet_passe(self):
        self.ecrire("atelier-lou", "investisseur", "L'atelier a fait 40 k€ en 2025. [p:ca-atelier]")
        self.assertEqual(self.etat("atelier-lou", "investisseur"), "valide")

    def test_dans_moi_un_chiffre_de_projet_doit_nommer_le_projet(self):
        r = self.refus("moi", "recruteur-rh", "J'ai fait 40 k€ en 2025. [p:ca-atelier]")
        self.assertIn("nommer ce projet", r)
        self.ecrire("moi", "recruteur-rh", "Avec Atelier Lou, j'ai fait 40 k€ en 2025. [p:ca-atelier]")   # témoin
        self.assertEqual(self.etat("moi", "recruteur-rh"), "valide")

    # critère 3
    def test_une_valeur_differente_de_la_preuve_est_refusee(self):
        r = self.refus("atelier-lou", "banquier", "L'atelier a fait 45 k€ en 2025. [p:ca-atelier]")
        self.assertIn("45000", r.replace(" ", ""))

    def test_une_periode_omise_est_refusee(self):
        r = self.refus("atelier-lou", "banquier", "L'atelier a fait 40 k€. [p:ca-atelier]")
        self.assertIn("2025", r)

    def test_un_chiffre_sans_preuve_est_refuse(self):
        self.assertIn("sans preuve", self.refus("moi", "ami", "J'ai 12 clients récurrents depuis 2024-2026."))

    def test_une_ligne_sans_id_n_est_pas_citable(self):
        self.assertIn("inconnue", self.refus("moi", "recruteur-rh", "J'ai 8 ans d'expérience. [p:8-ans]"))

    def test_le_lint_lit_toujours_les_chiffres_avec_les_colonnes_ajoutees(self):
        valides = lint.charger(self.d)["valides"]
        self.assertIn(("eur", 40000.0), valides)
        self.assertIn(("an", 8.0), valides)                   # une ligne ancienne (sans Id) reste un fait validé

    # critère 2
    def test_une_preuve_sans_rapport_laisse_le_pitch_a_jour(self):
        self.ecrire("moi", "recruteur-rh", "J'ai 12 clients récurrents sur 2024-2026. [p:clients-moi]")
        self.ecrire("atelier-lou", "banquier", "L'atelier a fait 40 k€ en 2025. [p:ca-atelier]")
        self.changer_fait("300 utilisateurs actifs", "320 utilisateurs actifs")      # cité par personne
        self.assertEqual(self.etat("moi", "recruteur-rh"), "valide")
        self.changer_fait("12 clients récurrents", "14 clients récurrents")          # cité par moi--recruteur-rh seul
        e = pr.etat_pitch(self.d, "moi", "recruteur-rh")["courte"]
        self.assertEqual((e["etat"], e["changees"]), ("a_relire", ["clients-moi"]))
        self.assertEqual(self.etat("atelier-lou", "banquier"), "valide")             # lui seul

    def test_un_texte_retouche_a_la_main_passe_a_relire(self):
        self.ecrire("moi", "ami", "J'aide les petites équipes à s'organiser.")
        p = self.d / pr.chemin_pitch("moi", "ami")
        p.write_text(p.read_text(encoding="utf-8").replace("petites", "grandes"), encoding="utf-8")
        self.assertEqual(self.etat("moi", "ami"), "a_relire")


class Ecriture(Base):
    # critère 7
    def test_rien_ne_s_ecrit_sans_appliquer(self):
        avant = self.photo()
        for issue, kw in (("refuser", {}), ("plus_tard", {"date": "2026-12-01"})):
            pr.appliquer(self.d, {"sujet": "moi", "public": "ami",
                                  "propositions": [{"format": "courte", "apres": "Un texte.", "issue": issue, **kw}]}, J)
        self.assertEqual(self.photo(), avant)

    def test_un_refus_n_ecrit_rien_pas_meme_les_reponses(self):
        avant = self.photo()
        with self.assertRaises(pr.Refus):
            self.ecrire("jardin-nord", "investisseur", "Jardin Nord a fait 40 k€ en 2025. [p:ca-atelier]",
                        questions=[{"cle": "traction", "question": "?", "reponse": "mot pour mot"}])
        self.assertEqual(self.photo(), avant)

    def test_temoin_appliquer_ecrit_la_fiche_et_ses_empreintes(self):
        self.ecrire("moi", "ami", "J'aide les petites équipes à s'organiser.")
        fm, textes = pr.lire_pitch(self.d, "moi", "ami")
        self.assertEqual(fm["formats"]["courte"]["valide_le"], "2026-11-21")
        self.assertEqual(textes["courte"], "J'aide les petites équipes à s'organiser.")

    def test_la_fiche_passe_le_controle_des_fiches(self):
        import fiches
        self.ecrire("moi", "ami", "J'aide les petites équipes à s'organiser.")
        constats = fiches.controler(self.d)
        lies = [x for v in constats.values() for x in v if "pitchs" in x]
        self.assertEqual(lies, [])

    def test_une_reponse_rangee_est_citable_dans_la_meme_ecriture(self):
        self.ecrire("jardin-nord", "journaliste", "Le jardin partagé est né d'un été sans eau. "
                    "[p:60-strategie/discours/reponses.md#2026-11-21-jardin-nord-histoire]",
                    questions=[{"cle": "histoire", "question": "Quel déclic ?", "reponse": "Un été sans eau, en 2022."}])
        self.assertEqual(self.etat("jardin-nord", "journaliste"), "valide")
        self.assertIn("Un été sans eau, en 2022.", (self.d / pr.REPONSES).read_text(encoding="utf-8"))


class Questions(Base):
    # critère 4
    def test_une_question_deja_couverte_par_une_preuve_n_est_pas_posee(self):
        cles = [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh")]
        self.assertNotIn("resultat-phare", cles)              # repondu_si fait:. et clients-moi vaut pour moi
        self.assertIn("poste-vise", cles)

    def test_une_question_couverte_par_un_champ_de_la_venture_n_est_pas_posee(self):
        self.assertNotIn("probleme-payeur", [t["cle"] for t in pr.trous(self.d, "jardin-nord", "investisseur")])
        self.assertIn("probleme-payeur", [t["cle"] for t in pr.trous(self.d, "atelier-lou", "investisseur")])   # témoin

    def test_une_question_qui_ne_change_rien_n_est_jamais_posee(self):
        d = self.d / pr.PUBLICS_INSTANCE
        d.mkdir(parents=True, exist_ok=True)
        (d / "ami.md").write_text("---\ntype: public\nstatut: actif\nresume: r\ncree: '2026-11-21'\nmaj: '2026-11-21'\n"
                                  "nom: Ami\nquestions:\n- {cle: decor, question: 'Ta couleur', change: ''}\n"
                                  "- {cle: utile, question: 'Pourquoi toi', change: angle}\n---\n# Ami\n", encoding="utf-8")
        self.assertEqual([t["cle"] for t in pr.trous(self.d, "moi", "ami")], ["utile"])

    def test_le_type_d_occasion_filtre_les_questions(self):
        cles = [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh", "candidature")]
        self.assertNotIn("point-a-defendre", cles)            # pour: [interview]
        self.assertIn("point-a-defendre", [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh", "interview")])

    def test_une_reponse_donnee_n_est_plus_reposee(self):
        self.ecrire("moi", "ami", "J'aide les petites équipes à s'organiser.",
                    questions=[{"cle": "pourquoi-toi", "question": "Pourquoi ?", "reponse": "Parce que j'ai galéré."}])
        self.assertNotIn("pourquoi-toi", [t["cle"] for t in pr.trous(self.d, "moi", "ami")])
        self.assertNotIn("pourquoi-toi", [t["cle"] for t in pr.trous(self.d, "moi", "client-dirigeant")])

    def test_une_question_couverte_par_l_occasion_n_est_pas_posee(self):
        sans = [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh", "candidature")]
        self.assertIn("poste-vise", sans)                                  # témoin : sans occasion, elle manque
        s = pr.pour(self.d, "moi", "recruteur-rh", occasion="Poste : chef de projet opérations.", type_occasion="candidature")
        self.assertNotEqual([q["cle"] for q in s["questions"]], ["poste-vise"])
        self.assertNotIn("poste-vise", [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh", "candidature", True)])

    def test_une_question_couverte_par_la_banque_de_reponses_n_est_pas_posee(self):
        self.assertIn("pourquoi-maintenant", [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh")])   # témoin
        b = self.dossier / "plume/exemples/reponses-formulaires.md"
        b.parent.mkdir(parents=True, exist_ok=True)
        b.write_text("# Banque\n\n## Pourquoi ce poste ?\nParce que.\n", encoding="utf-8")
        self.assertNotIn("pourquoi-maintenant", [t["cle"] for t in pr.trous(self.d, "moi", "recruteur-rh")])

    def test_l_occasion_peut_etre_un_texte(self):
        s = pr.pour(self.d, "moi", "recruteur-rh", occasion="On veut fidéliser des clients récurrents.")
        self.assertEqual(s["occasion"]["preuves_utiles"][0], "clients-moi")
        self.assertIn("texte", s["occasion"])

    def test_pour_ne_pose_qu_une_question_a_la_fois(self):
        self.assertEqual(len(pr.pour(self.d, "moi", "ami")["questions"]), 1)

    def test_une_question_passee_passe_en_tete_de_l_interview(self):
        self.ecrire("moi", "ami", "J'aide les petites équipes à s'organiser.",
                    questions=[{"cle": "pourquoi-toi", "question": "Pourquoi ?", "passe": True}])
        r = interview.releve(self.d, J, avec_lint=False)
        self.assertEqual(r["candidates"][0]["rang"], 0)
        self.assertIn("promoter-moi--pourquoi-toi", [c["cle"] for c in r["candidates"]])
        self.assertIn("questions des pitchs", interview.ecran(r))

    def test_une_reponse_d_interview_couvre_la_question(self):
        e = self.d / "10-lou/entretiens/2026-11-21.md"
        e.parent.mkdir(parents=True, exist_ok=True)
        e.write_text("---\ntype: entretien\ndate: '2026-11-21'\nquestions:\n- cle: promoter-moi--pourquoi-toi\n"
                     "  question: Pourquoi ?\n  reponse: Parce que.\n  propositions: []\n---\n# x\n", encoding="utf-8")
        self.assertNotIn("pourquoi-toi", [t["cle"] for t in pr.trous(self.d, "moi", "ami")])


class CarteEtAmorce(Base):
    # critère 5
    def test_l_amorce_propose_un_pitch_court_puis_il_sert(self):
        a = pr.amorce(self.d)
        self.assertEqual(a["public"], "recruteur-rh")
        self.ecrire("moi", "recruteur-rh", f"J'aide les petites équipes à s'organiser. [p:{a['preuve']}]")
        self.assertIsNone(pr.amorce(self.d))
        s = pr.pour(self.d, "moi", "recruteur-rh")
        self.assertEqual(s["formats"]["courte"]["etat"], "valide")
        self.assertIn("petites équipes", s["formats"]["courte"]["texte"])
        self.assertEqual([s["formats"][f]["etat"] for f in ("moyenne", "longue")], ["manquant", "manquant"])

    # critère 6
    def test_la_carte_distingue_les_trois_etats(self):
        self.ecrire("moi", "recruteur-rh", "J'ai 12 clients récurrents sur 2024-2026. [p:clients-moi]")
        self.ecrire("moi", "recruteur-rh", "J'aide les petites équipes à s'organiser, longuement.", fmt="longue")
        self.changer_fait("12 clients récurrents", "13 clients récurrents")
        c = pr.carte(self.d)
        self.assertEqual(c["cases"]["moi"]["recruteur-rh"], {"courte": "a_relire", "moyenne": "manquant", "longue": "valide"})
        self.assertEqual(c["cases"]["jardin-nord"]["ami"], {f: "manquant" for f in pr.FORMATS})
        self.assertEqual(len(c["publics"]), 14)                     # + pair, institution (04/12) ; + eleves, communaute (05/12)
        self.assertIn("⚠️ · ✅", pr.ecran_carte(c))


class Repli(Base):
    # critère 13 (contrat de `pour` ; la préparation de Souffleur elle-même se prouve au banc)
    def test_un_format_a_relire_ne_rend_jamais_son_texte(self):
        self.ecrire("moi", "recruteur-rh", "J'ai 12 clients récurrents sur 2024-2026. [p:clients-moi] "
                    "Avec Atelier Lou, j'ai fait 40 k€ en 2025. [p:ca-atelier]")
        self.changer_fait("12 clients récurrents", "15 clients récurrents")
        f = pr.pour(self.d, "moi", "recruteur-rh")["formats"]["courte"]
        self.assertEqual(f["etat"], "a_relire")
        self.assertNotIn("texte", f)
        self.assertNotIn("preuves", f)
        self.assertEqual(f["preuves_encore_valides"], ["ca-atelier"])
        self.assertIn("à relire", f["consigne"])
        self.assertIn("clients-moi", f["consigne"])
        self.assertIn("sources habituelles", f["consigne"])

    def test_un_pitch_absent_dit_de_continuer(self):
        f = pr.pour(self.d, "jardin-nord", "pro-tech")["formats"]["courte"]
        self.assertEqual(f["etat"], "manquant")
        self.assertIn("sources habituelles", f["consigne"])

    def test_pour_rend_les_passages_et_les_regles(self):
        self.ecrire("atelier-lou", "banquier", "L'atelier a fait 40 k€ en 2025. [p:ca-atelier]")
        s = pr.pour(self.d, "atelier-lou", "banquier")
        p = s["formats"]["courte"]["preuves"][0]
        self.assertEqual((p["ref"], p["chemin"]), ("ca-atelier", "10-lou/faits.md"))
        self.assertIn("comptes annuels", p["extrait"])
        self.assertIn("CLAUDE.md", s["regles"])

    def test_l_occasion_fait_remonter_les_preuves_qui_y_repondent(self):
        annonce = self.d / "annonce.md"
        annonce.write_text("Nous cherchons quelqu'un qui fidélise des clients récurrents et suit son chiffre.",
                           encoding="utf-8")
        s = pr.pour(self.d, "moi", "recruteur-rh", occasion=annonce, type_occasion="candidature")
        self.assertEqual(s["occasion"]["preuves_utiles"], ["clients-moi", "ca-atelier"])   # la plus pertinente d'abord
        self.assertNotIn("usage-jardin", s["occasion"]["preuves_utiles"])                   # sans rapport : absente


class Formulations(Base):
    # critère 8
    def test_une_formulation_datee_devient_citable_puis_n_est_plus_proposee(self):
        r = self.d / "70-organisations/exemple-sa/reunions/20261125_appel-rh.md"
        r.parent.mkdir(parents=True, exist_ok=True)
        r.write_text("---\ntype: reunion\nstatut: tenue\nresume: appel\ncree: '2026-11-25'\nmaj: '2026-11-25'\n"
                     "objet: Appel RH\ndate: 2026-11-25 10:00\nparticipants: [recruteuse]\n---\n# Appel\n\n## Préparation\nx\n\n"
                     "## Formulations\n\n### 2026-11-25 — l'équipe d'abord\n« Je commence toujours par écouter l'équipe. »\n"
                     "Ce que ça a clarifié : ma façon de prendre un poste.\n\n## Verbatim\ny\n", encoding="utf-8")
        fs = pr.formulations(self.d)
        self.assertEqual(len(fs), 1)
        self.ecrire("moi", "recruteur-rh", f"Je commence toujours par écouter l'équipe. [p:{fs[0]['ref']}]")
        self.assertEqual(self.etat("moi", "recruteur-rh"), "valide")
        self.assertEqual(pr.formulations(self.d), [])


class Installation(unittest.TestCase):
    def test_un_public_d_amorce_inconnu_est_refuse_sans_rien_creer(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            with self.assertRaises(init.Refus):
                init.plan({**test_init.REP, "amorce": {"reponse": "x", "public": "astronaute"}}, d, J)
            self.assertFalse(d.exists())

    def test_temoin_sans_amorce_aucune_reponse_rangee(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan(test_init.REP, d, J), d)
            self.assertFalse((d / "60-strategie/discours/reponses.md").exists())
            self.assertTrue((d / "60-strategie/discours/pitchs").is_dir())        # discours : pour tous


ANNONCE_NUIT = ("Chef de projet opérations. Missions : observer les équipes de préparation de commandes, concevoir des "
                "outils simples, conduire le changement auprès des chefs d'équipe de nuit.")


class Rapprochement(Base):
    """22/11/2026 : une exigence de l'annonce (« de nuit ») ne devient pas une expérience sans preuve, chiffre ou pas."""
    def ecrire_occ(self, texte, fmt="moyenne"):
        return pr.appliquer(self.d, {"sujet": "moi", "public": "recruteur-rh", "occasion": ANNONCE_NUIT,
                                     "propositions": [{"format": fmt, "apres": texte, "issue": "appliquer"}]}, J)

    def refus_occ(self, texte):
        with self.assertRaises(pr.Refus) as c:
            self.ecrire_occ(texte)
        return str(c.exception)

    def test_la_phrase_du_banc_est_refusee_sans_chiffre_ni_preuve(self):
        r = self.refus_occ("Observer les préparateurs, construire des outils simples avec eux, accompagner les chefs "
                           "d'équipe de nuit : c'est ce que je fais déjà.")
        self.assertIn("« nuit »", r)
        self.assertIn("aucune de tes sources", r)
        self.assertIn("garder la partie prouvée", r)

    def test_le_detail_doit_etre_dans_la_preuve_citee(self):
        r = self.refus_occ("J'ai formé quatre chefs d'équipe de nuit à l'outil de préparation, et ils l'ont adopté. "
                           "[p:formation-chefs]")
        self.assertIn("« nuit »", r)
        self.assertIn("aucune preuve citée", r)

    def test_la_partie_prouvee_passe(self):
        self.ecrire_occ("J'ai formé quatre chefs d'équipe à l'outil de préparation, et ils l'ont adopté. [p:formation-chefs]")
        self.assertEqual(self.etat("moi", "recruteur-rh", "moyenne"), "valide")

    def test_avec_une_preuve_de_nuit_le_pitch_peut_le_preciser(self):
        self.changer_fait("4 chefs d'équipe formés", "4 chefs d'équipe de nuit formés")
        self.ecrire_occ("J'ai formé quatre chefs d'équipe de nuit à l'outil de préparation, et ils l'ont adopté. "
                        "[p:formation-chefs]")
        self.assertEqual(self.etat("moi", "recruteur-rh", "moyenne"), "valide")

    def test_le_mot_ailleurs_dans_les_sources_ne_suffit_pas_si_la_preuve_citee_ne_le_dit_pas(self):
        b = self.dossier / "plume/exemples/reponses-formulaires.md"
        b.parent.mkdir(parents=True, exist_ok=True)
        b.write_text("# Banque\n\n## Horaires\nJe peux travailler de nuit.\n", encoding="utf-8")
        self.assertIn("aucune preuve citée", self.refus_occ(
            "J'ai formé quatre chefs d'équipe de nuit à l'outil de préparation. [p:formation-chefs]"))

    def test_un_compte_different_de_la_preuve_est_refuse(self):
        self.assertIn("nombre 5", self.refus_occ("J'ai formé cinq chefs d'équipe à l'outil de préparation. [p:formation-chefs]"))
        self.assertIn("nombre 6", self.refus_occ("J'ai formé 6 chefs d'équipe à l'outil de préparation. [p:formation-chefs]"))

    def test_un_compte_sans_preuve_est_refuse_comme_tel(self):
        self.assertIn("sans preuve", self.refus_occ("J'ai formé quatre chefs d'équipe à l'outil de préparation."))

    def test_temoin_sans_occasion_pas_de_controle_de_rapprochement(self):
        self.ecrire("moi", "recruteur-rh", "J'accompagne les équipes de nuit.", fmt="moyenne")
        self.assertEqual(self.etat("moi", "recruteur-rh", "moyenne"), "valide")

    def test_au_service_une_phrase_validee_sans_l_occasion_est_retiree(self):
        self.ecrire("moi", "recruteur-rh", "J'ai formé quatre chefs d'équipe à l'outil de préparation, et ils l'ont "
                    "adopté. [p:formation-chefs] Accompagner les chefs d'équipe de nuit : c'est ce que je fais déjà.",
                    fmt="moyenne")
        f = pr.pour(self.d, "moi", "recruteur-rh", "moyenne", occasion=ANNONCE_NUIT)["formats"]["moyenne"]
        self.assertNotIn("nuit", f["texte"])
        self.assertIn("ils l'ont adopté", f["texte"])                       # la partie prouvée reste
        self.assertEqual([r["detail"] for r in f["retirees"]], ["nuit"])
        self.assertIn("ne pas les dire", f["consigne"])
        sans = pr.pour(self.d, "moi", "recruteur-rh", "moyenne")["formats"]["moyenne"]                # témoin
        self.assertIn("nuit", sans["texte"])


class Cli(Base):
    def test_carte_et_issues_par_la_cli(self):
        f = self.d / "issues.yml"
        f.write_text("sujet: moi\npublic: ami\npropositions:\n- {format: courte, apres: \"J'aide les petites équipes.\", "
                     "issue: appliquer}\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(pr.main(["--racine", str(self.d), "--date", "2026-11-21", "--issues", str(f)]), 0)
            self.assertEqual(pr.main(["carte", "--racine", str(self.d), "--ecrire"]), 0)
        self.assertIn("✅", (self.d / "_vues/pitchs.md").read_text(encoding="utf-8"))
        f.write_text("sujet: jardin-nord\npublic: ami\npropositions:\n- {format: courte, apres: \"40 k€ en 2025. "
                     "[p:ca-atelier]\", issue: appliquer}\n", encoding="utf-8")
        with contextlib.redirect_stdout(out):
            self.assertEqual(pr.main(["--racine", str(self.d), "--date", "2026-11-21", "--issues", str(f)]), 1)
        self.assertIn("⛔ rien n'est écrit", out.getvalue())


if __name__ == "__main__":
    unittest.main()
