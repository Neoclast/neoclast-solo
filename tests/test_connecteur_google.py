"""Le lanceur du connecteur Google (25/11/2026) : les clés viennent de `.env.local`, ne vont qu'au serveur, ne s'affichent
jamais ; la mise à jour d'une instance remplace l'entrée posée par le moteur et garde le reste."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import cles  # noqa: E402
import connecteur_google as cg  # noqa: E402
import init  # noqa: E402

ID, SECRET = "id-fictif-1234.apps.example", "secret-fictif-XYZ"
SANS_CLES = {k: v for k, v in os.environ.items() if k not in cg.CLES}


class Lanceur(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text("assistant: Ada\n", encoding="utf-8")
        (self.d / ".gitignore").write_text(".env*\n", encoding="utf-8")
        (self.d / "scripts").mkdir()
        os.symlink(ROOT / "scripts/connecteur_google.py", self.d / "scripts/connecteur_google.py")
        self.argv0 = str(self.d / "scripts/connecteur_google.py")

    def tearDown(self):
        self._t.cleanup()

    def env_local(self, texte, mode=0o600):
        p = self.d / ".env.local"
        p.write_text(texte, encoding="utf-8")
        p.chmod(mode)

    def lancer(self):
        """main() avec os.execvpe remplacé : (code, appel reçu par exec, stderr)."""
        recu = {}
        def faux_exec(prog, argv, env):
            recu.update(prog=prog, argv=argv, env=env)
        err = []
        with mock.patch.dict(os.environ, SANS_CLES, clear=True), mock.patch.object(cg.os, "execvpe", faux_exec), \
                mock.patch("sys.stderr") as e:
            e.write.side_effect = err.append
            code = cg.main(["uvx", *cg.ARGS], argv0=self.argv0)
        return code, recu, "".join(err)

    def test_racine_est_l_instance_appelee_pas_le_moteur(self):
        self.assertEqual(cg.racine_de(self.argv0), self.d)

    def test_cles_de_env_local_vont_au_seul_serveur(self):
        self.env_local(f"GOOGLE_OAUTH_CLIENT_ID={ID}\nGOOGLE_OAUTH_CLIENT_SECRET='{SECRET}'\n")
        code, recu, err = self.lancer()
        self.assertEqual(code, 0, err)
        self.assertEqual(recu["argv"], ["uvx", *cg.ARGS])                    # la commande du serveur, intacte
        self.assertIn("send_gmail_message", recu["argv"])                    # la barrière d'envoi passe telle quelle
        self.assertEqual((recu["env"]["GOOGLE_OAUTH_CLIENT_ID"], recu["env"]["GOOGLE_OAUTH_CLIENT_SECRET"]), (ID, SECRET))
        self.assertNotIn("GOOGLE_OAUTH_CLIENT_ID", os.environ)               # TÉMOIN : rien posé dans notre environnement

    def test_cle_manquante_ne_lance_rien_et_ne_montre_aucune_valeur(self):
        self.env_local(f"GOOGLE_OAUTH_CLIENT_ID={ID}\n")
        code, recu, err = self.lancer()
        self.assertEqual(code, 1)
        self.assertEqual(recu, {})                                           # aucun serveur lancé
        self.assertIn("GOOGLE_OAUTH_CLIENT_SECRET", err)
        self.assertIn(".env.local", err)
        self.assertNotIn(ID, err)                                            # TÉMOIN : la valeur présente n'est jamais dite

    def test_env_local_lisible_par_d_autres_refuse(self):
        self.env_local(f"GOOGLE_OAUTH_CLIENT_ID={ID}\nGOOGLE_OAUTH_CLIENT_SECRET={SECRET}\n", mode=0o644)
        code, recu, err = self.lancer()
        self.assertEqual(code, 1)
        self.assertEqual(recu, {})
        self.assertIn("chmod 600", err)
        self.assertNotIn(SECRET, err)

    def test_environnement_prime_doppler_en_option(self):
        env = cg.environnement(self.d, {"GOOGLE_OAUTH_CLIENT_ID": "env-id", "GOOGLE_OAUTH_CLIENT_SECRET": "env-s"})
        self.assertEqual(env["GOOGLE_OAUTH_CLIENT_ID"], "env-id")            # sans .env.local : l'environnement suffit

    def test_sans_commande_usage(self):
        self.assertEqual(cg.main([], argv0=self.argv0), 2)


class MiseAJour(unittest.TestCase):
    """--maj-reglages, partie connecteur (`init._maj_connecteur`) : le reste de --maj-reglages lit la copie du socle,
    absente de la source ; ce morceau se teste seul."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve()

    def tearDown(self):
        self._t.cleanup()

    def mcp(self, serveurs):
        (self.d / ".mcp.json").write_text(json.dumps({"mcpServers": serveurs}), encoding="utf-8")

    def jouer(self):
        gardes = []
        return init._maj_connecteur(self.d, gardes), gardes

    def test_ancienne_entree_remplacee_autres_serveurs_gardes(self):
        self.mcp({"workspace-mcp": {"command": "uvx", "args": cg.ARGS}, "autre": {"command": "npm", "args": ["x"]}})
        ops, gardes = self.jouer()
        self.assertEqual([o[:2] for o in ops], [("remplacer", ".mcp.json")])
        neuf = json.loads(ops[0][2])["mcpServers"]
        self.assertEqual(neuf["autre"], {"command": "npm", "args": ["x"]})  # le serveur de l'instance reste
        self.assertEqual(neuf["workspace-mcp"], cg.entree_mcp(self.d))
        self.assertEqual(gardes, [])

    def test_deja_a_jour_rien(self):
        self.mcp({"workspace-mcp": cg.entree_mcp(self.d)})
        self.assertEqual(self.jouer(), ([], []))

    def test_instance_deplacee_reecrite(self):
        self.mcp({"workspace-mcp": cg.entree_mcp(Path("/ailleurs/instance"))})
        ops, _ = self.jouer()
        self.assertEqual(json.loads(ops[0][2])["mcpServers"]["workspace-mcp"], cg.entree_mcp(self.d))

    def test_temoin_entree_de_l_utilisateur_gardee(self):
        self.mcp({"workspace-mcp": {"command": "bash", "args": ["mon-lanceur.sh"]}})
        ops, gardes = self.jouer()
        self.assertEqual(ops, [])                                            # jamais remplacée
        self.assertTrue(any(".mcp.json" in g for g in gardes))

    def test_absent_cree(self):
        ops, _ = self.jouer()
        self.assertEqual(ops[0][:2], ("fichier", ".mcp.json"))

    def test_cles_restees_dans_settings_local_signalees_sans_valeur(self):
        self.mcp({"workspace-mcp": cg.entree_mcp(self.d)})
        (self.d / ".claude").mkdir()
        (self.d / ".claude/settings.local.json").write_text(json.dumps({"env": {"GOOGLE_OAUTH_CLIENT_SECRET": SECRET}}),
                                                            encoding="utf-8")
        _, gardes = self.jouer()
        self.assertTrue(any("GOOGLE_OAUTH_CLIENT_SECRET" in g and ".env.local" in g for g in gardes))
        self.assertFalse(any(SECRET in g for g in gardes))                  # TÉMOIN : le nom, jamais la valeur
        self.assertIn(SECRET, (self.d / ".claude/settings.local.json").read_text(encoding="utf-8"))   # rien déplacé


if __name__ == "__main__":
    unittest.main()
