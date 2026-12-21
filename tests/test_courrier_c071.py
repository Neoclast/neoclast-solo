"""Les cinq frictions du courrier et de la CLI (C-071, solo v0.1.8, lot 1) : une réponse par formulaire ne prend
jamais ⏳ ; `/inbox stock` finit son lot par une seule question avant tout geste Gmail ; un arriéré plus grand qu'une
passe se dit d'avance ; la règle des expéditeurs de contenu passe avant les mots-clés de candidature ; deux refus qui
disent tout ce qui manque."""
import re
import sys
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "scripts"))
import objectif_carnet  # noqa: E402
import tracking  # noqa: E402
import tri  # noqa: E402

SKILLS = ROOT / ".claude/skills"                     # 21/12 : inbox et sent sont des skills natifs


def cfg_du_modele(contenu=None):
    """Le modèle de loi du moteur, ses jetons remplacés comme `solo libelles` le ferait."""
    texte = (ROOT / "templates/config/tri.yml").read_text(encoding="utf-8")
    texte = re.sub(r'"<id:([a-z_]+)>"', r'"L_\1"', texte).replace("<compte>", "pro").replace("<adresse>", "moi@exemple.fr")
    texte = texte.replace("<adresses>", "  - moi@exemple.fr")
    cfg = yaml.safe_load(texte)
    if contenu is not None:
        r = next(r for r in cfg["regles"] if r["id"] == "R2-contenu")
        r.update(actif=True, de=contenu)
    return cfg


def fil(de, objet):
    m = tri.Message(de=de, a=["moi@exemple.fr"], objet=objet, extrait="", libelles={"INBOX", "UNREAD"})
    return tri.Fil(id="f1", libelles={"INBOX", "UNREAD"}, messages=[m])


class FormulaireEtEtoiles(unittest.TestCase):
    def test_a_une_reponse_par_formulaire_ne_prend_jamais_l_attente(self):
        envoye = (SKILLS / "sent/SKILL.md").read_text(encoding="utf-8")
        ligne = next(l for l in envoye.splitlines() if l.startswith("| **Réponse par formulaire"))
        self.assertIn("2 - Réponses envoyées", ligne)
        self.assertIn("**jamais ⏳**", ligne)

    def test_b_le_lot_finit_par_une_seule_question(self):
        inbox = (SKILLS / "inbox/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("« je retire ⭐ et j'archive les N fils clos ? »", inbox)
        self.assertIn("**sans les marquer lus**", inbox)
        self.assertIn("Jamais de geste Gmail sur une ligne close sans ce oui.", inbox)


class Lots(unittest.TestCase):
    def test_c_un_arriere_se_dit_d_avance(self):
        ligne = tri.conseil_lots(200, 346, 200)
        self.assertIn("200 premiers fils sur ~346", ligne)
        self.assertIn("2 lots de 200", ligne)
        self.assertIn("`done` se lance à part", ligne)
        self.assertIn("-has:userlabels", ligne)                             # C-081 E : le second lot n'avance plus sinon
        self.assertIsNone(tri.conseil_lots(150, 150, 200))                 # témoin : une seule passe, rien à dire
        self.assertIsNone(tri.conseil_lots(200, None, 200))
        self.assertIn("4 lots", tri.conseil_lots(200, 601, 200))

    def test_c_le_plafond_atteint_garde_l_estimation(self):
        class Requete:
            def __init__(self, rep):
                self.rep = rep

            def execute(self, **_):
                return self.rep

        class Fils:
            def __init__(self, pages):
                self.pages = pages

            def list(self, **k):
                return Requete(self.pages.pop(0))

            def get(self, id, **_):
                return Requete({"id": id})

        g = tri.Gmail.__new__(tri.Gmail)
        g._t = Fils([{"threads": [{"id": str(i)} for i in range(100)], "nextPageToken": "p2", "resultSizeEstimate": 346},
                     {"threads": [{"id": str(i)} for i in range(100, 200)], "nextPageToken": "p3", "resultSizeEstimate": 346}])
        self.assertEqual(len(g.fils("in:inbox", 200)), 200)
        self.assertEqual(g.estimation, 346)
        g._t = Fils([{"threads": [{"id": "a"}], "resultSizeEstimate": 1}])
        g.fils("in:inbox", 200)
        self.assertIsNone(g.estimation)                                      # témoin : tout lu, aucune annonce

    def test_c_le_rapport_porte_l_annonce_en_tete(self):
        d = tri.Decision(fil="f1", regle="sans-regle", de="x@exemple.fr", objet="o")
        texte = tri.rapport([d], False, tri.conseil_lots(200, 346, 200))
        self.assertTrue(texte.splitlines()[1].startswith("⚠️ 200 premiers fils"))
        self.assertNotIn("premiers fils", tri.rapport([d], False))


class ExpediteursDeContenu(unittest.TestCase):
    def test_d_le_bloc_est_en_tete_et_ne_prend_rien_vide(self):
        cfg = cfg_du_modele()
        self.assertEqual(cfg["regles"][0]["id"], "R2-contenu")
        self.assertEqual((cfg["regles"][0]["actif"], cfg["regles"][0]["de"]), (False, []))
        r = dict(cfg["regles"][0], actif=True)                               # activé mais vide : ne prend rien
        self.assertFalse(tri._regle_correspond(r, fil("lettre@site-emploi.exemple", "x").dernier, set()))

    def test_d_un_article_qui_parle_de_candidature_va_aux_pubs(self):
        article = fil("lettre@site-emploi.exemple", "5 signaux dans votre candidature qui font fuir un recruteur")
        d = tri.decider(article, cfg_du_modele(["lettre@site-emploi.exemple"]), set())
        self.assertEqual((d.regle, d.ajouter), ("R2-contenu", ["L_pubs"]))
        cfg = cfg_du_modele(["lettre@site-emploi.exemple"])                 # témoin : la même règle placée en fin
        cfg["regles"].append(cfg["regles"].pop(0))
        self.assertEqual(tri.decider(article, cfg, set()).regle, "R2-mots-cles")
        inbox = (SKILLS / "inbox/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`R2-contenu`, **en tête des règles**", inbox)


class RefusQuiNomment(unittest.TestCase):
    def test_e_l_echeance_nomme_le_champ_et_sa_forme(self):
        erreurs = []
        for due in (None, "vendredi", {"date": "2026-12-19"}):
            etat = {"schema_version": 1, "projects": [], "actions": [{"id": "ACT-X", "due": due}], "liaisons": [],
                    "decisions": [], "archives": []}
            erreurs += [e for e in tracking.validate(etat, ROOT) if e.startswith("ACT-X : échéance")]
        self.assertEqual(len(erreurs), 3)
        for e in erreurs:
            self.assertIn('`due` attendu {"text": "…"}', e)
        self.assertIn('reçu "vendredi"', erreurs[1])

    def test_e_le_carnet_dit_tout_ce_qui_manque_en_un_refus(self):
        with self.assertRaises(objectif_carnet.Refus) as r:
            objectif_carnet.noter([], "", None, None, date(2026, 12, 17))
        self.assertIn("--texte", str(r.exception))
        self.assertIn("--sujet", str(r.exception))
        with self.assertRaises(objectif_carnet.Refus) as r:                 # témoin : seul ce qui manque
            objectif_carnet.noter([], "Une phrase.", "", None, date(2026, 12, 17))
        self.assertNotIn("--texte", str(r.exception))


if __name__ == "__main__":
    unittest.main()
