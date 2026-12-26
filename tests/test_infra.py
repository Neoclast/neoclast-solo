"""Le registre des comptes et des services (C-036, 09/12/2026) : « Tu dois connaître parfaitement mon infrastructure
globale » ; « je ne veux plus jamais voir d'hésitation » ; « que les datas soient toujours au bon endroit ».
Jamais un secret, aucun fait deviné, un trou posé une fois, lu avant d'agir ; le scan ne lit aucune valeur et n'écrit
rien. Fixtures fictives."""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import infra  # noqa: E402
import infra_scan  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 9)
ENVOI = {"service": "Postal", "sert_a": "l'envoi des e-mails", "compte": "équipe « fabrique »", "offre": "payante, 20 € par mois",
         "projets": [{"projet": "atelier", "sous": "le domaine envoi.atelier.exemple"}, {"projet": "boutique"}],
         "source": "sa console, sur capture d'écran", "certitude": "vu"}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": []}, self.d, J), self.d)
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)

    def cli(self, *a, dit=None, le=J):
        a = list(a)
        if dit is not None:
            f = Path(self.t.name) / "dit.yml"
            f.write_text(yaml.safe_dump(dit, allow_unicode=True), encoding="utf-8")
            a += ["--dit", str(f)]
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            code = infra.main([*a, "--racine", str(self.d), "--date", le.isoformat()])
        return code, s.getvalue()

    def registre(self):
        return infra.lire(self.d)


class LeRegistre(Base):
    def test_vide_il_demande_les_projets_en_cours(self):
        code, out = self.cli()
        self.assertEqual(code, 0, out)
        self.assertIn("le registre est vide", out)
        self.assertIn("s'il a des projets en cours", out)

    def test_un_compte_ses_projets_et_ses_trous_poses_une_fois(self):
        self.assertEqual(self.cli(dit={"comptes": {"envoi-emails": ENVOI}})[0], 0)
        out = self.cli()[1]
        self.assertIn("1 compte(s) · 2 question(s) à poser", out)
        self.assertIn("Postal — l'envoi des e-mails  [envoi-emails]", out)
        self.assertIn("projets : atelier (le domaine envoi.atelier.exemple) · boutique", out)
        self.assertIn("vu dans sa console, le 2026-12-09 (sa console, sur capture d'écran)", out)
        self.assertIn("❓ à poser, une fois : le compte Postal (équipe « fabrique ») est-il au nom de ta société ?", out)
        self.assertNotIn("offre est-elle", out)                                  # témoin : un champ dit n'est pas un trou
        self.cli(dit={"demandes": [{"compte": "envoi-emails", "champ": "titulaire"}]})
        out = self.cli(le=date(2026, 12, 20))[1]
        self.assertIn("1 question(s) à poser", out)                              # celle du contrat de données reste
        self.assertIn("❓ déjà posée le 2026-12-09, réponse attendue : le compte Postal", out)
        self.cli(dit={"comptes": {"envoi-emails": {"titulaire": "La Fabrique d'Ada", "source": "sa réponse du 20/12"}}},
                 le=date(2026, 12, 20))
        c = self.registre()["comptes"]["envoi-emails"]
        self.assertEqual((c["titulaire"], c["vu_le"], c["offre"]), ("La Fabrique d'Ada", "2026-12-20", "payante, 20 € par mois"))
        self.assertNotIn("demande", c)                                           # la réponse écrite éteint sa question
        self.assertIn("au nom de La Fabrique d'Ada", self.cli()[1])

    def test_refus_sans_rien_ecrire(self):
        cas = {"champs inconnus": {"comptes": {"envoi-emails": {**ENVOI, "mot_de_passe": "x"}}},
               "source, d'où vient": {"comptes": {"envoi-emails": {"service": "Postal"}}},
               "service, le nom du service": {"comptes": {"envoi-emails": {"offre": "gratuite", "source": "lui"}}},
               "vu · declare · a_confirmer": {"comptes": {"envoi-emails": {**ENVOI, "certitude": "sûr"}}},
               "plus tard qu'aujourd'hui": {"comptes": {"envoi-emails": {**ENVOI, "vu_le": "2027-01-01"}}},
               "en minuscules et tirets": {"comptes": {"Envoi Emails": ENVOI}},
               "n'est pas au registre": {"retirer": ["inconnu"]},
               "signe | a_ranger": {"comptes": {"envoi-emails": {**ENVOI, "contrat_donnees": {"etat": "ok"}}}}}
        for attendu, dit in cas.items():
            with self.subTest(attendu):
                code, out = self.cli(dit=dit)
                self.assertEqual(code, 1, out)
                self.assertIn(attendu, out)
        self.assertFalse((self.d / infra.CONFIG).exists())

    def test_un_compte_ferme_se_retire(self):
        self.cli(dit={"comptes": {"envoi-emails": ENVOI}})
        self.assertEqual(self.cli(dit={"retirer": ["envoi-emails"]})[0], 0)
        self.assertEqual(self.registre()["comptes"], {})


class JamaisUnSecret(Base):
    def test_ce_qui_ressemble_a_une_cle_est_refuse_ou_qu_il_soit(self):
        cle = "sk_" + "live_" + "4eC39HqLyjWDarjtT1zdp7dc"
        for ou, valeur in (("compte", cle), ("offre", "Pro, jeton eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"),
                           ("region", "mot de passe : hiver2026"), ("sert_a", "postgres://ada:secret@base.exemple/prod"),
                           ("compte", "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8s9T0u1V2"),
                           # 09/12 : les préfixes que la garde d'export refuse en clair, construits ici par morceaux
                           ("compte", "wh" + "sec_" + "abc123"), ("compte", "AK" + "IA" + "ABCDEFGHIJKLMNOP"),
                           ("offre", "-" * 5 + "BEGIN" + " PRIVATE KEY")):
            with self.subTest(valeur[:12]):
                code, out = self.cli(dit={"comptes": {"envoi-emails": {**ENVOI, ou: valeur}}})
                self.assertEqual(code, 1, out)
                self.assertIn("ne garde jamais un secret", out)
                self.assertNotIn(valeur, out)                                    # la valeur n'est jamais réaffichée
        self.assertFalse((self.d / infra.CONFIG).exists())
        ok = {**ENVOI, "compte": "equipe_fEQ1xA1zNkLX11PyYR4T", "facturation": "La Fabrique d'Ada, TVA FR00 123456789"}
        self.assertEqual(self.cli(dit={"comptes": {"envoi-emails": ok}})[0], 0)  # témoin : un identifiant de compte passe


class LuAvantDAgir(Base):
    def setUp(self):
        super().setUp()
        self.cli(dit={"comptes": {"envoi-emails": {**ENVOI, "titulaire": "La Fabrique d'Ada"}}})

    def test_pour_un_service_ou_un_projet_part_de_l_existant(self):
        for mots in ("envoi e-mails", "Postal", "boutique", "atelier envoi"):
            with self.subTest(mots):
                out = self.cli("pour", *mots.split())[1]
                self.assertIn(f"✅ 1 compte(s) déjà là pour « {mots} » — pars de l'existant, ne propose pas d'en ouvrir un", out)
                self.assertIn("au nom de La Fabrique d'Ada", out)

    def test_le_branchement_se_choisit_une_fois_et_se_relit(self):
        """C-082 A, C : le branchement le plus simple, choisi une fois ; la clé dit où vit le geste."""
        out = self.cli("pour", "envoi", "e-mails")[1]
        self.assertIn("❔ branchement à choisir, une fois : ① connecteur officiel", out)          # témoin : pas encore choisi
        code, out = self.cli(dit={"comptes": {"envoi-emails": {"branchement": {"par": "cle", "ou": "le coffre de secrets"},
                                                               "session": "le profil pro, compte de l'atelier",
                                                               "source": "dit en séance"}}})
        self.assertEqual(code, 0, out)
        out = self.cli("pour", "envoi", "e-mails")[1]
        self.assertIn("branchement : ③ clé d'API à droits minimaux, dans le coffre de secrets (le coffre de secrets)", out)
        self.assertIn("une session sans courrier", out)
        self.assertIn("session : le profil pro, compte de l'atelier", out)
        self.assertNotIn("❔ branchement", out)
        code, out = self.cli(dit={"comptes": {"envoi-emails": {"branchement": {"par": "robot"}, "source": "x"}}})
        self.assertNotEqual(code, 0)                                                     # une valeur hors liste : refusée
        self.assertIn("connecteur | cli | cle | navigateur", out)

    def test_rien_au_registre_n_est_pas_la_preuve_qu_aucun_compte_n_existe(self):
        code, out = self.cli("pour", "paiement")
        self.assertEqual(code, 0, out)
        self.assertIn("❓ Rien au registre pour « paiement ». Ce n'est pas la preuve qu'aucun compte n'existe", out)
        self.assertIn("question fermée", out)
        self.assertIn("fais le geste de bout en bout sur son seul oui", out)   # 26/12 : le registre ne retarde pas le geste
        self.assertLess(out.index("fais le geste"), out.index("question fermée"))
        self.assertEqual(self.cli("pour")[0], 1)                                 # témoin : sans mot, rien à chercher

    def test_la_regle_est_dans_les_consignes_de_l_instance(self):
        for doc in ("templates/CLAUDE.md", "templates/AGENTS.md"):
            self.assertIn('infra pour "<le service ou le projet>"', (ROOT / doc).read_text(encoding="utf-8"))
        self.assertIn("Ses comptes et ses services", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue((self.d / ".claude/skills/outillage/registre.md").exists())        # pour tous : `/outillage compte` (10/12)


class LaRegleDuTitulaire(Base):
    def test_un_compte_qui_facture_sous_un_autre_nom_est_un_ecart(self):
        self.cli(dit={"titulaire_attendu": "La Fabrique d'Ada", "comptes": {
            "paiement": {"service": "Caisse", "titulaire": "La Fabrique d'Ada", "facturation": "ADA DEV", "source": "console"},
            "hebergement": {"service": "Nuage", "facturation": "la fabrique d'ada, TVA renseignée", "source": "console"},
            "paiement-client": {"service": "Caisse", "titulaire": "Le client", "hors_regle": "le compte de son client",
                                "source": "sa réponse"}}})
        out = self.cli()[1]
        self.assertIn("1 écart(s)", out)
        self.assertIn("⚠️ écart à sa règle : facturation « ADA DEV » ne porte pas « La Fabrique d'Ada »", out)
        self.assertIn("hors de sa règle : le compte de son client", out)         # témoin : dit, donc pas un écart
        self.assertIn("est-il au nom de La Fabrique d'Ada ?", out)               # la question reprend sa règle
        self.cli(dit={"comptes": {"paiement": {"facturation": "LA FABRIQUE D'ADA", "source": "console, après correction"}}})
        self.assertIn("0 écart(s)", self.cli()[1])


class CeQuiApproche(Base):
    def test_une_echeance_des_30_jours_et_un_releve_ancien(self):
        self.cli(dit={"comptes": {"modele": {"service": "Modèles", "source": "son courrier", "echeances": [
            {"quoi": "la clé d'API expire", "le": "2026-12-14"}, {"quoi": "renouvellement", "le": "2027-06-01"}]}}})
        out = self.cli()[1]
        self.assertIn("1 échéance(s) proche(s)", out)
        self.assertIn("⏰ la clé d'API expire : le 2026-12-14", out)
        self.assertNotIn("renouvellement", out)                                  # témoin : au-delà de 30 jours
        self.assertNotIn("relevé ancien", out)
        self.assertIn("⏳ relevé ancien, à refaire", self.cli(le=date(2027, 7, 1))[1])


class LeScan(Base):
    def setUp(self):
        super().setUp()
        self.p = Path(self.t.name).resolve() / "projets"
        a = self.p / "atelier"
        (a / "docs").mkdir(parents=True)
        (a / ".git").mkdir()
        (a / "node_modules").mkdir()
        (a / "INFRA.md").write_text("# Infra\n\n| Service | Rôle |\n|---|---|\n| Postal | envoi |\n", encoding="utf-8")
        (a / "docs/RUNBOOK.md").write_text("# Runbook\n", encoding="utf-8")
        (a / ".env.example").write_text("POSTAL_API_KEY=valeur-exemple-123\nexport POSTAL_FROM=a@b\n"
                                        "NEXT_PUBLIC_BASE_URL=https://x\n# COMMENTE=1\n", encoding="utf-8")
        (a / ".env.local").write_text("CAISSE_SECRET_KEY=tres-secret\n", encoding="utf-8")
        (a / ".git/config").write_text('[remote "origin"]\n\turl = https://ada:jeton-prive@forge.exemple/ada/atelier.git\n',
                                       encoding="utf-8")
        (self.p / "ailleurs").mkdir()
        (self.p / "ailleurs/INFRA-prive.md").write_text("hors du dossier désigné", encoding="utf-8")
        (a / "INFRA-lien.md").symlink_to(self.p / "ailleurs/INFRA-prive.md")
        (self.p / "boutique").mkdir()

    def photo(self):
        return sorted((str(f), f.stat().st_mtime_ns) for f in self.p.rglob("*"))

    def test_voila_ce_que_j_ai_vu_sans_lire_une_valeur_ni_rien_ecrire(self):
        avant = self.photo()
        code, out = self.cli("scan", str(self.p / "atelier"), str(self.p / "boutique"))
        self.assertEqual(code, 0, out)
        self.assertIn("🔎 CE QUE J'AI VU — 2 dossier(s), en lecture seule", out)
        self.assertIn("déclarations : INFRA.md (modifiée le", out)
        self.assertIn("docs/RUNBOOK.md", out)
        self.assertIn("BASE (1) · POSTAL (2)", out)                              # les noms, par préfixe
        self.assertIn("jamais ouverts (ils peuvent porter des valeurs) : .env.local", out)
        self.assertIn("dépôt : forge.exemple/ada", out)
        for interdit in ("valeur-exemple-123", "tres-secret", "CAISSE", "jeton-prive", "a@b", "node_modules"):
            self.assertNotIn(interdit, out, interdit)                            # ni valeur, ni contenu d'un fichier fermé
        declarations = next(l for l in out.splitlines() if "déclarations : INFRA.md" in l)
        self.assertNotIn("INFRA-lien.md", declarations)                          # un lien qui sort du dossier n'est pas suivi
        self.assertIn("déclarations : aucune", out)                              # boutique : dit, jamais deviné
        self.assertEqual(self.photo(), avant)
        self.assertFalse((self.d / infra.CONFIG).exists())                       # rien n'est écrit avant son oui

    def test_le_registre_garde_les_dossiers_et_nomme_les_declarations_qui_ont_change(self):
        source = str(self.p / "atelier/INFRA.md")
        self.cli(dit={"dossiers": [str(self.p / "atelier")], "comptes": {"envoi-emails": {
            **ENVOI, "projets": [{"projet": "atelier", "source": source}]}}})
        vieux = datetime(2026, 12, 1, 12).timestamp()
        os.utime(source, (vieux, vieux))
        out = self.cli("scan")[1]
        self.assertIn("1 dossier(s)", out)
        self.assertIn("déjà au registre : envoi-emails", out)
        self.assertNotIn("🔁", out)                                              # témoin : modifiée avant le relevé
        neuf = datetime(2026, 12, 15, 12).timestamp()
        os.utime(source, (neuf, neuf))
        self.assertIn(f"🔁 à relire : {source} a changé le 2026-12-15, après le relevé du compte « envoi-emails » (2026-12-09)",
                      self.cli("scan", le=date(2026, 12, 16))[1])

    def test_un_infra_d_avant_le_gabarit_se_lit_a_la_main(self):
        out = self.cli("scan", str(self.p / "atelier"))[1]
        self.assertIn("INFRA.md : d'avant le gabarit du Product Builder IA (pas de table « Comptes ») — à lire toi-même", out)

    def test_la_table_comptes_du_gabarit_se_lit_telle_quelle(self):
        # 10/12 : le Product Builder IA rend INFRA.md obligatoire dès P1, deux tables aux en-têtes fixes (C-036, lot E)
        (self.p / "atelier/INFRA.md").write_text(
            "# INFRA.md — Atelier\n\n> **Palier : P1**\n\n## Comptes\n\n"
            "| Service | Rôle | Identifiant | Titulaire | Offre | DPA | Région |\n|---|---|---|---|---|---|---|\n"
            "| Postal | Envoi des e-mails | atelier-envoi | ❓ | Pro | oui · 2026-11-02 | UE |\n"
            "| Hébergeur | Hébergement · domaine atelier.fr | ❓ | Ada SAS | ❓ | — | ❓ |\n"
            "| Fuite | test | " + "sk_" + "live_" + "4eC39HqLyjWDarjtT1zdp7dc | ❓ | ❓ | ❓ | ❓ |\n\n"
            "## Clés\n\n| Service | Clé prod | Où vit le secret | Dernière rotation | Ticket OPS |\n|---|---|---|---|---|\n"
            "| Postal | ✅ | `doppler:atelier/prd` | — | OPS P1 ✅ |\n", encoding="utf-8")
        avant = self.photo()
        code, out = self.cli("scan", str(self.p / "atelier"))
        self.assertEqual(code, 0, out)
        self.assertIn("INFRA.md, table « Comptes » lue telle quelle — 3 compte(s), 1 case(s) masquée(s)", out)
        self.assertIn("    · Postal — rôle Envoi des e-mails · identifiant atelier-envoi · offre Pro · dpa oui · 2026-11-02"
                      " · région UE  ❓ titulaire", out)
        self.assertIn("    · Hébergeur — rôle Hébergement · domaine atelier.fr · titulaire Ada SAS  ❓ identifiant, offre, région",
                      out)                                                       # « — » : sans objet, pas un trou
        self.assertNotIn("4eC39HqLyjWDarjtT1zdp7dc", out)                        # une case qui ressemble à une clé
        self.assertNotIn("doppler:atelier/prd", out)                             # la table Clés n'est pas rendue
        self.assertEqual(self.photo(), avant)                                    # rien n'est écrit

    def test_seulement_les_dossiers_designes(self):
        self.assertIn("les dossiers de projets qu'il a désignés", self.cli("scan")[1])
        code, out = self.cli("scan", str(self.p / "absent"))
        self.assertEqual(code, 1, out)
        self.assertIn("un dossier qui existe", out)


class LeRetourDePose(Base):
    """Retour de pose dans l'instance (09/12, soir) : 16 comptes, 32 questions ; une question sur un projet refusée ;
    des comptes hors de sa règle questionnés quand même ; le représentant confondu avec le titulaire."""

    def test_une_question_sur_un_projet_a_sa_place_puis_s_eteint(self):
        q = "quelle organisation, quelle région, quel coffre de secrets ?"
        code, out = self.cli(dit={"questions": [{"projet": "application", "question": q}]})
        self.assertEqual(code, 0, out)
        out = self.cli()[1]
        self.assertIn("1 question(s) sur tes projets", out)
        self.assertIn(f"❓ application : {q} (posée le 2026-12-09, réponse attendue)", out)
        self.cli(dit={"questions": [{"projet": "application", "question": q}]})
        self.assertEqual(len(self.registre()["questions"]), 1)                   # jamais posée deux fois
        self.assertEqual(self.cli(dit={"repondues": ["une autre"]})[0], 1)        # témoin : texte exact exigé
        self.assertEqual(self.cli(dit={"repondues": [q]})[0], 0)
        self.assertNotIn("questions", self.registre())
        self.assertEqual(self.cli(dit={"questions": [{"projet": "x"}]})[0], 1)

    def test_hors_de_sa_regle_la_question_du_titulaire_se_tait(self):
        self.cli(dit={"titulaire_attendu": "La Fabrique d'Ada", "comptes": {
            "captcha": {"service": "Barrière", "offre": "gratuite", "hors_regle": "un service gratuit, sans facture",
                        "contrat_donnees": {"etat": "sans_objet"}, "source": "sa console"},
            "base": {"service": "Base", "offre": "gratuite", "contrat_donnees": {"etat": "sans_objet"}, "source": "sa console"}}})
        out = self.cli()[1]
        self.assertIn("1 question(s) à poser", out)
        self.assertNotIn("le compte Barrière est-il au nom", out)
        self.assertIn("le compte Base est-il au nom de La Fabrique d'Ada ?", out)  # témoin : sans hors_regle, la question reste
        self.assertNotIn("Barrière\n  ❓ titulaire", out)

    def test_le_representant_n_est_pas_le_titulaire(self):
        self.cli(dit={"titulaire_attendu": "La Fabrique d'Ada", "comptes": {"paiement": {
            "service": "Caisse", "representant": "Ada, à titre personnel", "offre": "à la transaction",
            "contrat_donnees": {"etat": "signe"}, "source": "sa console"}}})
        out = self.cli()[1]
        self.assertIn("0 écart(s)", out)                                         # une personne n'est pas un écart
        self.assertIn("représenté par Ada, à titre personnel", out)
        self.assertIn("❓ à poser, une fois : le compte Caisse est-il au nom de La Fabrique d'Ada ?", out)   # l'entité, à confirmer


class LeRetourDePoseDeLaNuit(Base):
    """Retour de pose (09/12, nuit) : « un champ ne se vide pas par --dit » ; « le regroupement des questions a très
    bien marché […] à faire par la commande elle-même » ; « les réponses données ainsi sont du declare, jamais du vu »."""

    def test_un_champ_faux_s_efface_sans_retirer_le_compte(self):
        self.cli(dit={"comptes": {"envoi-emails": ENVOI | {"titulaire": "Ada, à titre personnel"}}})
        code, out = self.cli(dit={"comptes": {"envoi-emails": {"titulaire": None, "source": "sa réponse du 09/12"}}})
        self.assertEqual(code, 0, out)
        c = self.registre()["comptes"]["envoi-emails"]
        self.assertNotIn("titulaire", c)
        self.assertEqual(c["effaces"], [{"champ": "titulaire", "valait": "Ada, à titre personnel", "le": "2026-12-09",
                                         "source": "sa réponse du 09/12"}])
        self.assertEqual(c["offre"], ENVOI["offre"])                              # le reste de la ligne est gardé
        self.assertIn("❓ titulaire à confirmer", self.cli()[1])                   # redevenu un trou
        self.assertEqual(self.cli(dit={"comptes": {"envoi-emails": {"service": None, "source": "x"}}})[0], 1)   # témoin
        self.assertEqual(self.cli(dit={"comptes": {"envoi-emails": {"offre": ""}}})[0], 1)   # sans source : refusé

    def test_la_commande_groupe_les_questions_par_sujet(self):
        self.cli(dit={"titulaire_attendu": "La Fabrique d'Ada", "comptes": {
            "base": {"service": "Base", "source": "un projet"}, "envoi": {"service": "Postal", "source": "un projet"},
            "caisse": {"service": "Caisse", "offre": "à la transaction", "source": "un projet"}}})
        out = self.cli()[1]
        self.assertIn("❓ À POSER — en une seule fois", out)
        self.assertIn("  1. Au nom de qui ? (sa règle : « La Fabrique d'Ada »)", out)
        self.assertIn("     · Base [base] → proposé : …", out)
        self.assertIn("  2. Gratuite ou payante ?", out)
        self.assertIn("  3. Reçoit-il des données de personnes ?", out)
        self.assertNotIn("  4.", out)                                            # 8 trous, 3 questions
        bloc = out.split("  2. Gratuite ou payante ?")[1].split("  3.")[0]
        self.assertNotIn("Caisse", bloc)                                         # son offre est dite : pas de ligne
        self.cli(dit={"demandes": [{"compte": c, "champ": k} for c in ("base", "envoi", "caisse")
                                   for k in ("titulaire", "offre", "contrat_donnees")
                                   if not (c == "caisse" and k == "offre")]})
        self.assertNotIn("❓ À POSER", self.cli()[1])                             # posées une fois : rien n'est reposé

    def test_une_reponse_sur_parole_n_abaisse_pas_un_compte_vu(self):
        self.cli(dit={"comptes": {"envoi-emails": {k: v for k, v in ENVOI.items() if k != "offre"}}})
        code, out = self.cli(dit={"comptes": {"envoi-emails": {"offre": "payante", "source": "sa réponse", "certitude": "declare"}}})
        self.assertEqual(code, 0, out)
        c = self.registre()["comptes"]["envoi-emails"]
        self.assertEqual((c["certitude"], c["declares"], c["offre"]), ("vu", ["offre"], "payante"))
        out = self.cli()[1]
        self.assertIn("vu dans sa console (sur parole : offre)", out)
        self.assertIn(": envoi-emails (offre).", out)
        self.cli(dit={"comptes": {"envoi-emails": {"certitude": "vu", "source": "sa console, relue"}}})
        self.assertNotIn("declares", self.registre()["comptes"]["envoi-emails"])   # relu : toute la ligne est vue
        self.cli(dit={"comptes": {"envoi-emails": {"certitude": "a_confirmer", "source": "un doute"}}})
        self.assertEqual(self.registre()["comptes"]["envoi-emails"]["certitude"], "a_confirmer")   # baisse dite : acceptée

    def test_un_compte_declare_est_a_relire_en_vu(self):
        self.cli(dit={"comptes": {"envoi-emails": ENVOI, "base": {"service": "Base", "source": "sa réponse",
                                                                    "certitude": "declare"}}})
        out = self.cli()[1]
        self.assertIn("👁️ 1 compte(s) à relire dans sa console (déclaré, ou un champ dit sur parole) : base.", out)   # ENVOI est vu
        self.cli(dit={"comptes": {"base": {"certitude": "vu", "source": "sa console"}}})
        self.assertNotIn("👁️", self.cli()[1])


class LesTextes(unittest.TestCase):
    def test_le_module_est_pour_tous_et_extractible(self):
        t = yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))
        m = t["modules"]["outils"]                                 # 10/12 : le registre est une partie d'`outils`
        self.assertTrue(m["toujours"] and m["paquet"])
        self.assertEqual((m["commandes"], m["skills"], m["paquet_avec"]), ([], ["outillage"], ["infra"]))   # 21/12 : /outils rentre dans le skill
        self.assertNotIn("infra", t["modules"])
        self.assertEqual(t["remplace"]["infra"], "outillage compte")
        self.assertIn("## Les comptes et les services : `/outillage compte`", (ROOT / ".claude/skills/outillage/registre.md").read_text(encoding="utf-8"))

    def test_l_installation_et_la_semaine_y_menent(self):
        lire = lambda r: (ROOT / r).read_text(encoding="utf-8")
        self.assertIn("As-tu déjà des projets en cours", lire(".claude/commands/installer.md"))
        self.assertIn("infra scan", lire(".claude/commands/weekly-routine.md"))
        c = lire(".claude/skills/outillage/registre.md")       # 10/12 : `/outillage compte`
        self.assertIn("sur une capture d'écran", c)                              # le piège du premier essai
        self.assertIn("Chaque fait vit à un seul endroit", c)


if __name__ == "__main__":
    unittest.main()
