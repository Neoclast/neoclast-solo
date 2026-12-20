"""La réponse arrivée sur une action en attente (C-048 point 5, décidé le 12/12/2026).

Le cas réel : un expert avait répondu dans un fil ; l'action de suivi disait encore « en attente de sa réponse » sept
jours plus tard. Désormais une action en attente d'un tiers peut porter son fil Gmail (`fil`, facultatif) ; le brief du
matin relit chaque fil en attente, quel que soit son âge, et monte en tête « réponse reçue, à traiter » quand le
dernier message ne vient plus de la boîte elle-même. Gmail seulement, dit comme tel. Données fictives seulement."""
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
import init  # noqa: E402

REP = {"assistant": "Iris", "protagoniste": {"prenom": "Nina", "nom": "Ferrand"}, "cli": "iris",
       "raison": "Ne plus oublier de relancer.", "modules": ["pipeline", "email"], "travail": "freelance",
       "offre": "Identité visuelle pour petits commerces.", "comptes": {"pro": "nina@exemple.fr"},
       "amorce": {"reponse": "Je crée des identités visuelles.", "public": "client-dirigeant"},
       "cap": {"projets": [{"id": "clients", "nom": "Trouver des clients", "contexte": "professionnel"}]}}
JOUR = "2026-12-14"


def fil(*expediteurs):
    """Un fil Gmail fictif (format metadata) : un message par expéditeur, dans l'ordre."""
    return {"id": "f1", "messages": [{"payload": {"headers": [
        {"name": "From", "value": f"<{de}>"}, {"name": "Subject", "value": "Votre devis"},
        {"name": "Date", "value": "Mon, 14 Dec 2026 08:12:00 +0100"}]}} for de in expediteurs]}


class FilAttente(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "iris"
        init.appliquer(init.plan(REP, self.d, date(2026, 12, 1)), self.d)
        self.politique = json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))["execution_policy"]

    def tearDown(self):
        self.t.cleanup()

    def env(self):
        return {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}

    def action(self, ident="ACT-DEVIS", **extra):
        a = {"kind": "action", "id": ident, "title": "Devis envoyé à la boulangerie", "status": "en_attente",
             "owner": "nina", "source": "envoi du devis", "domain": "commercial", "priority": 50, "project_id": "clients",
             "next_step": "Attendre la réponse de la boulangerie ; relance le 21/12", "due": {"text": "relance le 21/12"},
             "execution_policy": self.politique, "review": {"date": "2026-12-21"}, **extra}
        (self.d / "a.json").write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        return subprocess.run([sys.executable, "socle/tracking.py", "--date", JOUR, "add", "--file", "a.json"],
                              cwd=self.d, capture_output=True, text=True, env=self.env())

    def brief(self, fils_attente=None):
        fx = {"agenda": {}, "gmail": {"pro": []}, "erreurs": {}}
        if fils_attente is not None:
            fx["fils_attente"] = fils_attente
        (self.d / "fx.json").write_text(json.dumps(fx), encoding="utf-8")
        r = subprocess.run([sys.executable, "socle/brief.py", "--date", JOUR, "--heure", "08:30", "--fixtures", "fx.json"],
                           cwd=self.d, capture_output=True, text=True, env=self.env())
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])
        return r.stdout

    def test_le_suivi_accepte_un_fil_bien_forme_et_refuse_le_reste(self):
        self.assertEqual(self.action(fil={"compte": "pro", "id": "18c2f0a9"}).returncode, 0)
        r = self.action("ACT-B", fil={"compte": "pro"})
        self.assertNotEqual(r.returncode, 0)                               # ⭐ témoin : un fil sans identifiant
        self.assertIn("fil invalide", r.stdout + r.stderr)
        self.assertNotEqual(self.action("ACT-C", fil="18c2f0a9").returncode, 0)      # ⭐ témoin : pas un objet

    def test_la_reponse_arrivee_monte_en_tete_avec_la_reco(self):
        self.assertEqual(self.action(fil={"compte": "pro", "id": "18c2f0a9"}).returncode, 0, "action refusée")
        e = self.brief({"ACT-DEVIS": fil("nina@exemple.fr", "contact@boulangerie.example")})
        lignes = e.splitlines()
        self.assertTrue(lignes[1].startswith("📨 RÉPONSE REÇUE  ACT-DEVIS"), e[:500])     # juste sous le titre du matin
        self.assertIn("contact@boulangerie.example a répondu", lignes[1])
        self.assertIn("traiter d'abord la réponse reçue sur ACT-DEVIS", e)

    def test_le_dernier_message_vient_de_la_boite_rien_ne_monte(self):
        self.action(fil={"compte": "pro", "id": "18c2f0a9"})
        e = self.brief({"ACT-DEVIS": fil("contact@boulangerie.example", "nina@exemple.fr")})   # ⭐ témoin : on a écrit en dernier
        self.assertNotIn("RÉPONSE REÇUE", e)
        self.assertNotIn("FILS EN ATTENTE", e)

    def test_un_fil_que_le_matin_n_a_pas_lu_se_dit(self):
        self.action(fil={"compte": "pro", "id": "18c2f0a9"})
        e = self.brief({})                                                  # boîte non lue : jamais un zéro silencieux
        self.assertIn("📨 FILS EN ATTENTE  1 fil(s) non vérifié(s) ce matin (ACT-DEVIS) : sa boîte n'a pas été lue", e)
        self.assertNotIn("non relu", e)                                     # C-081 C : jamais lu comme un message non lu

    def test_le_matin_relit_chaque_fil_en_attente_et_dit_celui_qu_il_ne_lit_pas(self):
        from unittest import mock
        import fils_attente
        self.action(fil={"compte": "pro", "id": "18c2f0a9"})
        self.action("ACT-B", fil={"compte": "pro", "id": "99bad"})
        self.action("ACT-C", fil={"compte": "perso", "id": "77aa"})        # une autre boîte : pas lue ici

        class Fils:
            def get(self, userId, id, format, metadataHeaders):
                if id == "99bad":
                    raise RuntimeError("fil supprimé")
                return mock.Mock(execute=lambda num_retries: fil("contact@boulangerie.example") | {"id": id})

        class G:
            creds = None
            def fils_24h(self):
                return ["courrier du jour"]
        service = mock.Mock(); service.users.return_value.threads.return_value = Fils()
        src = {"erreurs": {}}
        faux = mock.Mock(build=mock.Mock(return_value=service))           # le paquet Google n'est pas requis par la suite
        with mock.patch.dict(sys.modules, {"googleapiclient": mock.Mock(discovery=faux), "googleapiclient.discovery": faux}):
            jour = fils_attente.relire(G(), self.d, "pro", src)
        self.assertEqual(jour, ["courrier du jour"])                       # la lecture du jour est rendue telle quelle
        self.assertEqual(list(src["fils_attente"]), ["ACT-DEVIS"])        # seul le fil de cette boîte, lisible
        self.assertIn("fil ACT-B", src["erreurs"])                         # ⭐ un fil illisible se dit, sans tout arrêter

    def test_sans_fil_rien_ne_change(self):
        self.action()
        e = self.brief()
        self.assertNotIn("📨", e)


if __name__ == "__main__":
    unittest.main()
