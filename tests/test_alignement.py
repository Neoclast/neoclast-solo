"""`doctor` : dérive ou perso (25/11/2026). Une instance neuve est alignée ; ce que l'utilisateur déclare est perso ;
tout autre écart au moteur est une dérive nommée avec son geste — jamais une valeur de secret."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from unittest import mock
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import perso  # noqa: E402
import test_init  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import doctor  # noqa: E402

LIB = ROOT / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh"
SECRET = "secret-fictif-XYZ"


class Alignement(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name).resolve() / "ada"
        with mock.patch.dict(os.environ, {"GOOGLE_OAUTH_CLIENT_ID": "id-fictif", "GOOGLE_OAUTH_CLIENT_SECRET": "secret-fictif"}):   # F6 : le connecteur s'inscrit avec les clés
            init.appliquer(init.plan(test_init.REP, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self._t.cleanup()

    def derives(self):
        lignes = doctor.diagnostic_alignement(self.d)
        return [l for e, l in lignes if "dérive :" in l], lignes

    def ecrire(self, chemin, texte="x\n"):
        p = self.d / chemin
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte, encoding="utf-8")

    @requis
    def test_instance_neuve_alignee(self):
        d, lignes = self.derives()
        self.assertEqual(d, [], lignes)
        self.assertEqual(lignes[0][0], "✅")

    @requis
    def test_perso_declare_n_est_pas_une_derive(self):
        self.ecrire(".claude/skills/mes-recettes/SKILL.md")
        perso.inscrire(self.d, ".claude/skills/mes-recettes", "q", "p", date(2026, 11, 25))
        d, lignes = self.derives()
        self.assertEqual(d, [])
        self.assertIn("1 élément(s) perso", lignes[0][1])

    @requis
    def test_temoin_perso_non_declare_est_une_derive(self):
        self.ecrire(".claude/skills/mes-recettes/SKILL.md")
        d, _ = self.derives()
        self.assertEqual(len(d), 1)
        self.assertIn(".claude/skills/mes-recettes — à toi mais non déclaré", d[0])
        self.assertIn("perso inscrire .claude/skills/mes-recettes", d[0])

    @requis
    def test_fichier_du_moteur_remplace(self):
        (self.d / ".claude/commands/morning-routine.md").unlink()
        self.ecrire(".claude/commands/morning-routine.md", "ma version\n")
        d, _ = self.derives()
        self.assertEqual(len(d), 1)
        self.assertIn("remplace le fichier du moteur", d[0])
        self.assertIn("mv .claude/commands/morning-routine.md _avant-realignement/", d[0])
        # TÉMOIN (25/11, démo) : jamais mis de côté DANS .agents/skills — Codex y chargerait un second skill du même nom
        self.assertNotIn(".md.avant-realignement", d[0])

    def test_dossier_entier_lie_au_moteur(self):
        shutil.rmtree(self.d / ".claude/skills")
        os.symlink(ROOT / ".claude/skills", self.d / ".claude/skills")
        d, _ = self.derives()
        self.assertTrue(any(".claude/skills/ — dossier entier lié au moteur" in x for x in d))

    def test_lien_vers_ailleurs(self):
        autre = Path(self._t.name) / "autre.md"
        autre.write_text("x", encoding="utf-8")
        (self.d / ".claude/agents/plume.md").unlink()
        os.symlink(autre, self.d / ".claude/agents/plume.md")
        d, _ = self.derives()
        self.assertTrue(any(".claude/agents/plume.md — lien vers ailleurs" in x for x in d))

    def test_script_hors_zone(self):
        self.ecrire("scripts/mon_raccord.py")
        d, _ = self.derives()
        self.assertTrue(any("scripts/mon_raccord.py — hors de la zone personnelle" in x for x in d))
        x = next(x for x in d if "scripts/mon_raccord.py" in x)
        self.assertIn("s'il est à toi : le ranger", x)                     # à toi d'abord (25/11)
        self.assertIn("reste ton choix, jamais automatique", x)            # TÉMOIN : /contribute jamais poussé
        self.assertLess(x.index("perso inscrire"), x.index("/contribute"))

    @requis
    def test_alias_et_donnees_jamais_des_derives(self):
        self.ecrire("70-organisations/acme/_fiche.md")
        self.ecrire("config/ma-config.yml")
        self.assertEqual(self.derives()[0], [])                             # scripts/ada.py (alias) compris

    @requis
    def test_connecteur_ancienne_forme_puis_autre_forme(self):
        m = json.loads((self.d / ".mcp.json").read_text(encoding="utf-8"))
        m["mcpServers"]["workspace-mcp"] = {"command": "uvx", "args": __import__("connecteur_google").ARGS}
        (self.d / ".mcp.json").write_text(json.dumps(m), encoding="utf-8")
        self.assertIn("ancienne forme du moteur", self.derives()[0][0])
        m["mcpServers"]["workspace-mcp"] = {"command": "./.mcp/mon-lanceur.sh", "args": ["x"]}
        (self.d / ".mcp.json").write_text(json.dumps(m), encoding="utf-8")
        self.assertIn("lancé autrement que par le moteur", self.derives()[0][0])

    @requis
    def test_cles_dans_settings_local_sans_valeur(self):
        self.ecrire(".claude/settings.local.json", json.dumps({"env": {"GOOGLE_OAUTH_CLIENT_SECRET": SECRET}}))
        d, lignes = self.derives()
        self.assertEqual(len(d), 1)
        self.assertIn("GOOGLE_OAUTH_CLIENT_SECRET", d[0])
        self.assertNotIn(SECRET, " ".join(l for _, l in lignes))           # TÉMOIN : le nom, jamais la valeur

    def test_lecture_seule(self):
        self.ecrire(".claude/skills/mes-recettes/SKILL.md")
        avant = sorted(str(p) for p in self.d.rglob("*"))
        self.derives()
        self.assertEqual(sorted(str(p) for p in self.d.rglob("*")), avant)

    @unittest.skipUnless(LIB.is_file(), "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_geste_de_realignement_ramene_le_lien_du_moteur(self):
        (self.d / ".claude/commands/morning-routine.md").unlink()
        self.ecrire(".claude/commands/morning-routine.md", "ma version\n")
        (self.d / "_avant-realignement").mkdir()
        (self.d / ".claude/commands/morning-routine.md").rename(self.d / "_avant-realignement/matin.md")
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertIn((".claude/commands/morning-routine.md"), [o[1] for o in ops if o[0] == "lien"])
        init.appliquer_ajout(ops, self.d)
        self.assertTrue((self.d / ".claude/commands/morning-routine.md").is_symlink())
        self.assertTrue((self.d / "_avant-realignement/matin.md").is_file())   # l'ancien retrouvable
        self.assertFalse([x for x in self.derives()[0] if "_avant-realignement" in x])   # la mise de côté n'est pas une dérive


@unittest.skipUnless(LIB.is_file(), "moteur assemblé avec le socle commun requis (pointeurs Codex)")
class AlignementCodex(unittest.TestCase):
    def test_instance_codex_neuve_alignee_pointeurs_compris(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan({**test_init.REP, "outil": "les-deux"}, d, date(2026, 11, 8)), d)
            lignes = doctor.diagnostic_alignement(d)
            self.assertEqual([l for _, l in lignes if "dérive :" in l], [], lignes)


if __name__ == "__main__":
    unittest.main()


class CommandeRenommee(unittest.TestCase):
    """02/12 : /matin → /morning-routine. Le lien mort d'une instance existante part à --maj-reglages, le nouveau arrive."""

    @unittest.skipUnless(LIB.is_file(), "moteur assemblé avec le socle commun requis (--maj-reglages)")
    def test_lien_mort_retire_nouveau_pose(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
            nouveau = d / ".claude/commands/morning-routine.md"
            nouveau.unlink()
            mort = d / ".claude/commands/matin.md"
            mort.symlink_to(init.MOTEUR / ".claude/commands/matin.md")          # ce que porte une instance d'avant
            ops = [o for o in init.plan_maj_reglages(d)[0] if o[1] in (".claude/commands/matin.md",
                                                                      ".claude/commands/morning-routine.md")]
            self.assertEqual(sorted(o[0] for o in ops), ["lien", "retirer"])
            init.appliquer_ajout(ops, d)
            self.assertFalse(os.path.lexists(mort))
            self.assertTrue(nouveau.is_file())
