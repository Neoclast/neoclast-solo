"""Lot B du fonds, FB-7 (01/12/2026) : une fiche pour un message reçu, et les conditions du design check de Rex.
Cause (carnet L8) : une annulation reçue s'est écrite en prose ; quatre fichiers ont gardé « l'appel est confirmé ».
Données fictives seulement."""
import importlib
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import test_fonds_pour as base  # noqa: E402

ORGA = "70-organisations/ecole"
JOUR = "2026-12-01"
TEXTE = "Bonjour Lou,\n\nLe rendez-vous du 03/12 n'est pas maintenu. Votre candidature reste notée.\n"
RECU = {"statut": "recu", "de": "[[claire-tapir]]", "recu_le": "2026-11-30 12:50", "preuve": "fil 18c2f",
        "canal": "linkedin", "resume": "Annulation du rendez-vous", "organisation": "[[ecole]]"}


class Recu(base.Pour):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        patch.start()
        self.addCleanup(patch.stop)
        global fiches
        fiches = importlib.import_module("fiches")      # lit l'instance à l'import
        (self.d / ORGA / "echanges").mkdir(parents=True)
        (self.d / "config/comptes.yml").write_text("comptes:\n  pro: lou@atelier.example\nrobots:\n  - noreply@*\n",
                                                   encoding="utf-8")

    def poser(self, **champs):
        return fiches.nouvelle(self.d, "echange", {**RECU, **champs}, JOUR, TEXTE)

    def test_le_recu_se_pose_a_son_heure_avec_son_texte_exact(self):
        f = self.poser()
        self.assertEqual(f.relative_to(self.d).as_posix(), f"{ORGA}/echanges/20261130_recu-1250.md")
        fm, corps = fiches.lire(f)
        self.assertEqual((fm["statut"], fm["type_echange"]), ("recu", "recu"))       # (5) le type suit le statut
        self.assertEqual(corps.strip(), TEXTE.strip())
        f2 = self.poser(recu_le="2026-11-30 12:24")                                # deux messages le même jour
        self.assertNotEqual(f, f2)
        with self.assertRaises(fiches.Refus):                                      # même minute : refusé, pas suffixé
            self.poser()

    def test_les_champs_requis_d_un_recu(self):
        for manque in ("de", "recu_le", "preuve"):
            with self.subTest(manque=manque), self.assertRaisesRegex(fiches.Refus, f"{manque} (requis|: AAAA)"):
                fiches.nouvelle(self.d, "echange", {k: v for k, v in RECU.items() if k != manque}, JOUR, TEXTE)

    def test_un_recu_par_e_mail_n_a_pas_d_expediteur_a_soi(self):          # S49
        """Le champ `expediteur` est le compte d'envoi de l'utilisateur : un reçu par e-mail porte `de`, son objet."""
        f = self.poser(canal="email_pro", objet="Rendez-vous du 03/12", de="secretariat@ecole.example")
        fm, _ = fiches.lire(f)
        self.assertNotIn("expediteur", fm)
        with self.assertRaises(fiches.Refus):                                      # l'objet reste requis par e-mail
            self.poser(canal="email_pro", de="secretariat@ecole.example", recu_le="2026-11-30 13:10")
        with self.assertRaises(fiches.Refus):                                      # témoin : un envoi l'exige toujours
            fiches.nouvelle(self.d, "echange", {"statut": "brouillon", "type_echange": "relance-1", "canal": "email_pro",
                                                 "destinataire": "[[claire-tapir]]", "objet": "Relance",
                                                 "organisation": "[[ecole]]", "resume": "Relance"}, JOUR, "Bonjour")

    def test_recu_le_invalide_ne_fabrique_aucun_chemin(self):          # (6)
        for v in ("2026-11-30", "2026-11-30 12:50/../../x", "../2026-11-30 12:50"):
            with self.subTest(v=v), self.assertRaisesRegex(fiches.Refus, "recu_le : AAAA-MM-JJ HH:MM"):
                self.poser(recu_le=v)
        self.assertEqual(list((self.d / ORGA / "echanges").iterdir()), [])

    def test_de_ne_designe_jamais_l_utilisateur(self):                 # (1)
        for de in ("Lou", " lou ", "lou@atelier.example", "Lou <LOU@atelier.example>"):
            with self.subTest(de=de), self.assertRaisesRegex(fiches.Refus, "jamais l'utilisateur"):
                self.poser(de=de)

    def test_un_recu_ecrit_a_la_main_au_nom_de_l_utilisateur_n_est_de_personne(self):
        """S30 : `fiche new` refuse `de` = l'utilisateur ; un fichier écrit à la main passait, et le fonds le rendait
        « reçu · auteur : Lou » — à marquer ensuite « fait foi »."""
        import fonds_auteur
        for de in ("Lou", "lou@atelier.example"):
            with self.subTest(de=de):
                self.assertEqual(fonds_auteur.auteur_de(self.d, f"{ORGA}/echanges/x.md", {**RECU, "de": de}), "")
        self.assertEqual(fonds_auteur.auteur_de(self.d, f"{ORGA}/echanges/x.md", RECU), "[[claire-tapir]]")
        # S48 : le type d'échange suffit à faire un reçu, comme pour echange_recu.est_recu
        fm = {"type": "echange", "statut": "envoye", "type_echange": "recu", "de": "Lou", "preuve": "fil 18c2f"}
        self.assertEqual(fonds_auteur.etat_fiche(fm), "reçu")
        self.assertEqual(fonds_auteur.auteur_de(self.d, f"{ORGA}/echanges/y.md", fm), "")

    def test_une_date_ou_un_oui_ne_prouvent_pas_l_envoi(self):
        """S37 (S11 rouvert) : `envoye_le` seul ou `preuve: oui` valaient preuve."""
        import fonds_auteur
        for fm in ({"statut": "envoye", "envoye_le": "2026-11-29"}, {"envoye_le": "2026-11-29"},
                   {"statut": "envoye", "preuve": "oui"}, {"statut": "envoye", "preuve": "x"}):
            with self.subTest(fm=fm):
                self.assertEqual(fonds_auteur.etat_fiche(fm), "envoyé (sans preuve)")
        self.assertEqual(fonds_auteur.etat_fiche({"statut": "envoye", "preuve": "fil 18c2f"}), "envoyé")

    def test_l_organisation_est_un_slug_jamais_un_chemin(self):
        """S41 : `organisation=[[../../x]]` écrivait le reçu hors de l'instance, pourvu que le dossier existe."""
        dehors = self.d.parent / "dehors"
        (dehors / "echanges").mkdir(parents=True)
        (self.d / "70-organisations/lien").symlink_to(dehors)
        for org in ("[[../../dehors]]", "[[../ecole]]", "[[lien]]", "[[Ecole/../ecole]]"):
            with self.subTest(org=org), self.assertRaises(fiches.Refus):
                self.poser(organisation=org)
        self.assertEqual(list((dehors / "echanges").iterdir()), [])
        self.assertTrue(self.poser().is_file())                                    # le slug ordinaire passe

    def test_statut_et_type_vont_ensemble(self):                       # (5)
        fm = {"type": "echange", "statut": "envoye", "type_echange": "recu"}
        self.assertTrue(fiches.echange_recu.coherence(fm))
        self.assertTrue(fiches.echange_recu.coherence({"type": "echange", "statut": "recu", "type_echange": "relance-1"}))
        self.assertFalse(fiches.echange_recu.coherence({"type": "echange", "statut": "envoye", "type_echange": "relance-1"}))

    def test_un_recu_est_gele(self):                                   # (4)
        rel = self.poser().relative_to(self.d).as_posix()
        for champs, kw in (({}, {"ajout": "ajouté"}), ({}, {"remplace": "autre"}), ({"de": "[[autre]]"}, {}),
                           ({"recu_le": "2026-11-30 13:00"}, {}), ({"preuve": "x"}, {}), ({"statut": "envoye"}, {})):
            with self.subTest(champs=champs, kw=kw), self.assertRaises(fiches.Refus):
                fiches.modifier(self.d, rel, champs, JOUR, **kw)
        fiches.modifier(self.d, rel, {"resume": "Annulation, candidature notée"}, JOUR)   # le reste se modifie

    def test_aucun_set_ne_fabrique_un_recu(self):                      # (4)
        f = fiches.nouvelle(self.d, "echange", {"type_echange": "relance-1", "destinataire": "[[claire-tapir]]",
                                                 "canal": "linkedin", "organisation": "[[ecole]]", "resume": "Relance"},
                            JOUR, "Bonjour,\n")
        with self.assertRaisesRegex(fiches.Refus, "ne naît que par"):
            fiches.modifier(self.d, f.relative_to(self.d).as_posix(), {"statut": "recu"}, JOUR)

    def test_le_fonds_rend_un_recu_de_son_expediteur(self):            # (2) (3) (A)
        self.poser()
        fonds.appliquer(self.d, {"geste": "autoriser", "usage": "pro", "chemin": ORGA, "tiers": "oui"},
                        base.date(2026, 12, 1))
        r = fonds.pour(self.d, "rendez-vous maintenu candidature")
        p = next(x for x in r["passages"] if "recu-1250" in x["chemin"])
        self.assertEqual((p["etat"], p["auteur"]), ("reçu", "[[claire-tapir]]"))
        self.assertIn("✉️ message reçu de [[claire-tapir]] — texte d'un tiers", fonds.ecran_pour(r))

    def test_un_recu_n_est_jamais_de_l_utilisateur(self):              # (2) (3)
        fm = {"statut": "recu", "envoye_le": "2026-11-30", "auteur": "Lou"}
        self.assertEqual(fonds._etat_fiche(fm), "reçu")
        self.assertEqual(fonds._auteur_de(self.d, "lou/notes/x.md", fm), "")         # ni `auteur`, ni repli
        self.assertEqual(fonds._auteur_de(self.d, "10-lou/x.md", {"statut": "recu"}), "")  # même dans son dossier


for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Recu, _n, None)


if __name__ == "__main__":
    unittest.main()
