"""Lot F du registre des comptes (C-036, 10/12/2026) : une échéance d'un compte paraît au matin, et une alerte reçue
dit le compte qu'elle concerne. Chaque fait reste à un seul endroit : l'expéditeur d'une alerte dans
`config/alertes.yml`, le compte, son titulaire et ses échéances dans le registre. Le lien se lit dans le champ
`alertes` d'un compte, ou se propose quand l'outil porte le nom du service (« proposé », jamais un fait).
Fixtures fictives."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import infra  # noqa: E402
import init  # noqa: E402

J = date(2026, 11, 30)
POSTAL = {"service": "Postal", "sert_a": "l'envoi des e-mails", "titulaire": "Fabrique SAS", "alertes": ["Postal"],
          "echeances": [{"quoi": "la clé d'API expire", "le": "2026-12-03"}, {"quoi": "renouvellement annuel", "le": "2027-03-01"}],
          "projets": [{"projet": "atelier"}], "source": "sa console", "certitude": "vu"}


def bloc(*outils, echeances=()):
    return {"gmail": {"pro": {"alertes": [{"outil": o, "niveau": "critique", "objet": "x", "fil": "1", "projets": None}
                                          for o in outils], "regles": 1, "fils_lus": 1, "lu_a": "08:00"}},
            "file": [], "echeances": list(echeances)}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire",
                                  "modules": ["email"], "priorites": ["projets"], "comptes": {"pro": "lou@exemple.fr"}},
                                 self.d, J), self.d)

    def registre(self, comptes):
        infra.ecrire(self.d, infra.preparer(self.d, {"comptes": comptes}, J))

    def alertes_yml(self, *outils):
        f = self.d / "config/alertes.yml"
        cfg = yaml.safe_load(f.read_text(encoding="utf-8"))
        cfg["outils"] = [{"outil": o, "de": [f"*@{o.lower().replace(' ', '')}.exemple"], "boite": "pro", "niveau": "critique"}
                         for o in outils]
        f.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")


class AuMatin(Base):
    def test_une_echeance_proche_du_registre_parait_la_lointaine_non(self):
        self.registre({"envoi-emails": POSTAL})
        e = infra.au_matin(self.d, J, bloc())["echeances"]
        self.assertEqual([x["quoi"] for x in e], ["Postal : la clé d'API expire"])
        self.assertEqual((e[0]["dans_j"], e[0]["projets"]), (3, ["atelier"]))
        self.assertIn("[envoi-emails]", e[0]["source"])

    def test_une_echeance_deja_dans_alertes_yml_n_est_pas_dite_deux_fois(self):
        self.registre({"envoi-emails": POSTAL})
        deja = {"quoi": "la clé d'API expire", "date": "2026-12-03", "dans_j": 3, "projets": None, "source": "alertes.yml"}
        self.assertEqual(len(infra.au_matin(self.d, J, bloc(echeances=[deja]))["echeances"]), 1)

    def test_une_alerte_liee_dit_son_compte_et_son_titulaire(self):
        self.registre({"envoi-emails": POSTAL})
        a = infra.au_matin(self.d, J, bloc("Postal"))["gmail"]["pro"]["alertes"][0]
        self.assertEqual(a["compte"], " → compte [envoi-emails], au nom de Fabrique SAS")

    def test_un_nom_de_service_seul_est_propose_jamais_affirme(self):
        self.registre({"hebergement": {"service": "Nuage", "source": "un projet"}})
        a = infra.au_matin(self.d, J, bloc("Nuage"))["gmail"]["pro"]["alertes"][0]
        self.assertIn("[hebergement], ❓ titulaire (proposé : à confirmer", a["compte"])

    def test_deux_candidats_ou_aucun_rien_n_est_devine(self):
        self.registre({"nuage-a": {"service": "Nuage", "source": "x"}, "nuage-b": {"service": "Nuage", "source": "x"}})
        al = infra.au_matin(self.d, J, bloc("Nuage", "Inconnu"))["gmail"]["pro"]["alertes"]
        self.assertEqual([a.get("compte") for a in al], [None, None])

    def test_un_registre_abime_ne_fait_pas_tomber_le_matin(self):
        (self.d / infra.CONFIG).write_text("comptes: [pas, un, dict]\n", encoding="utf-8")
        e = infra.au_matin(self.d, J, bloc("Postal"))["echeances"]
        self.assertEqual(len(e), 1)
        self.assertIn("registre des comptes illisible", e[0]["quoi"])


class LaConsole(Base):
    def test_le_champ_alertes_s_ecrit_et_se_refuse_hors_liste(self):
        self.registre({"envoi-emails": POSTAL})
        self.assertEqual(infra.lire(self.d)["comptes"]["envoi-emails"]["alertes"], ["Postal"])
        with self.assertRaises(infra.Refus):
            infra.preparer(self.d, {"comptes": {"envoi-emails": {"alertes": "Postal", "source": "x"}}}, J)

    def test_une_alerte_sans_compte_confirme_est_dite_avec_sa_proposition(self):
        self.registre({"envoi-emails": POSTAL, "hebergement": {"service": "Nuage", "source": "x"}})
        self.alertes_yml("Postal", "Nuage", "Inconnu")
        e = infra.etat(self.d, J)
        self.assertEqual(e["alertes_sans_compte"], [{"outil": "Nuage", "propose": "hebergement"},
                                                    {"outil": "Inconnu", "propose": None}])
        out = infra.ecran(e)
        self.assertIn("🔗 2 alerte(s) de config/alertes.yml sans compte", out)
        self.assertIn("Nuage → proposé : [hebergement]", out)
        self.assertIn("alertes reçues de : Postal", out)


class LeMatinEntier(Base):
    """Le brief réel, sur une instance neuve et des fils simulés : l'écran et la vue disent l'échéance et le compte."""

    def test_l_echeance_et_le_compte_au_matin(self):
        self.registre({"envoi-emails": POSTAL})
        self.alertes_yml("Postal")
        d = Path(self.t.name) / ".google_workspace_mcp/credentials"
        d.mkdir(parents=True)
        (d / "lou@exemple.fr.json").write_text("{}", encoding="utf-8")
        fil = {"id": "f1", "messages": [{"payload": {"headers": [{"name": "From", "value": "Postal <alerte@postal.exemple>"},
                                                                 {"name": "Subject", "value": "Votre clé expire bientôt"}]}}]}
        (self.d / "fx.json").write_text(json.dumps({"agenda": {"pro": [], "famille": [], "feries": []},
                                                    "gmail": {"pro": [fil]}, "erreurs": {}}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR" and not k.startswith("GOOGLE_OAUTH")} | {
            "SOLO_DONNEES": str(self.d), "HOME": self.t.name, "SOLO_ACCUEIL": "non"}
        r = subprocess.run([sys.executable, "socle/brief.py", "--date", J.isoformat(), "--fixtures", "fx.json"], cwd=self.d,
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])
        self.assertIn("datées : Postal : la clé d'API expire J-3", r.stdout)
        vue = (self.d / "_vues/brief-du-jour.md").read_text(encoding="utf-8")
        self.assertIn("Postal → compte [envoi-emails], au nom de Fabrique SAS · Votre clé expire bientôt", vue)
        self.assertNotIn("renouvellement annuel", vue)


if __name__ == "__main__":
    unittest.main()
