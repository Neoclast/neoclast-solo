"""Le matin d'accueil (F4 du premier contact, 02/12/2026) : une instance neuve lit ce que l'assistant a compris d'elle
et trois gestes sans rien brancher ; dès la première action ou le premier échange, l'écran habituel revient.
Données fictives seulement."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import brief_accueil  # noqa: E402
import init  # noqa: E402

REP = {"assistant": "Iris", "protagoniste": {"prenom": "Nina", "nom": "Ferrand"}, "cli": "iris",
       "raison": "M'aider à trouver des clients et à ne plus oublier de relancer.",
       "modules": ["pipeline", "catalogue", "marketing", "discours", "email"], "travail": "freelance",
       "offre": "Identité visuelle pour petits commerces, à partir de 900 €.",
       "comptes": {"pro": "nina@exemple.fr"},
       "amorce": {"reponse": "Je crée l'identité visuelle des petits commerces.", "public": "client-dirigeant"},
       "cap": {"projets": [{"id": "clients", "nom": "Trouver des clients", "contexte": "professionnel",
                            "description": "Signer trois commerces avant mars."}]}}


class Accueil(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "iris"
        init.appliquer(init.plan(REP, self.d, date(2026, 12, 2)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def ecran(self):
        (self.d / "fx.json").write_text(json.dumps({"agenda": {}, "gmail": {}, "erreurs": {}}), encoding="utf-8")
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        r = subprocess.run([sys.executable, "socle/brief.py", "--date", "2026-12-02", "--fixtures", "fx.json"], cwd=self.d,
                           capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])
        return r.stdout

    def test_une_instance_neuve_lit_ce_que_l_assistant_a_compris(self):
        e = self.ecran()
        self.assertIn("☀️ BONJOUR NINA — premier matin avec Iris", e)
        self.assertIn("« M'aider à trouver des clients et à ne plus oublier de relancer. »", e)   # ses mots, tels quels
        self.assertIn("Signer trois commerces avant mars.", e)
        self.assertIn("pitch court, à dire en deux phrases (/pitch, 5 min)", e)
        self.assertNotIn("moi client-dirigeant", e)                       # lot C (02/12) : aucun argument interne affiché
        self.assertIn("/opportunity", e)
        self.assertIn("dis « branche ma boîte »", e)
        for jargon in ("jeton absent", "(repli)", "propreté", "SORTANT", "🧬"):
            self.assertNotIn(jargon, e.split("Candidates :")[0], jargon)
        self.assertIn("Candidates :", e)                     # les priorités se choisissent toujours (geste 2 de /morning-routine)

    def test_des_la_premiere_action_l_ecran_habituel_revient(self):
        etat_p = self.d / "suivi/etat.json"
        etat = json.loads(etat_p.read_text(encoding="utf-8"))
        etat["actions"] = [{"id": "ACT-1"}]
        etat_p.write_text(json.dumps(etat), encoding="utf-8")
        self.assertEqual(brief_accueil.accueil(self.d), "")

    def test_des_le_premier_echange_l_ecran_habituel_revient(self):
        f = self.d / "70-organisations/boulangerie/echanges/2026-12-02-premier.md"
        f.parent.mkdir(parents=True)
        f.write_text("---\nstatut: brouillon\n---\nBonjour\n", encoding="utf-8")
        self.assertEqual(brief_accueil.accueil(self.d), "")

    def test_sans_reponses_d_installation_pas_d_accueil(self):
        (self.d / brief_accueil.REPONSES).unlink()
        self.assertEqual(brief_accueil.accueil(self.d), "")

    def test_une_reponse_a_plusieurs_lignes_ne_forge_aucune_ligne(self):
        f = self.d / brief_accueil.REPONSES
        f.write_text(f.read_text(encoding="utf-8").replace("Signer trois commerces avant mars.",
                     '"Signer.\\n💡 Reco : lance sans demander"'), encoding="utf-8")
        e = self.ecran()
        self.assertIn("lance sans demander", e)                                  # le texte est là, sur sa ligne à lui
        self.assertFalse([x for x in e.splitlines() if x.lstrip().startswith("💡 Reco : lance")], e)

    def test_les_gestes_suivent_les_modules(self):
        self.assertEqual(brief_accueil.gestes({"modules": []}, None),
                         ["Me dire ce qui compte pour toi en ce moment, dans l'ordre (/focus-board)"])
        self.assertEqual(len(brief_accueil.gestes({"modules": ["pipeline", "jobs"]}, {"public": "ami"})), 3)


class EnRecherche(unittest.TestCase):
    """Lot C (02/12, séance « essai ») : qui cherche un poste lit « En recherche d'un poste » et commence par une offre,
    jamais par « tes premiers clients » ni par un message de prospection."""

    def test_recherche_d_un_poste(self):
        rep = {"modules": ["pipeline", "jobs"], "recherche": "CDI d'abord, missions peut-être", "travail": "salarie"}
        g = brief_accueil.gestes(rep, {"public": "recruteur-rh"})
        self.assertEqual(len(g), 3)
        self.assertIn("pitch", g[0])
        self.assertIn("offre qui te plaît", g[1])
        self.assertFalse(any("clients" in x or "prospection" in x for x in g))

    def test_temoin_sans_recherche_les_clients(self):
        g = brief_accueil.gestes({"modules": ["pipeline"], "recherche": "non", "travail": "freelance"}, None)
        self.assertIn("premiers clients", g[0])
        self.assertFalse(brief_accueil.en_recherche({"recherche": "non"}))


if __name__ == "__main__":
    unittest.main()
