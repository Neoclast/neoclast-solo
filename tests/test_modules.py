"""Le module absent (critère 2 du chantier vidéo, 20/11/2026) : « mets-toi à la vidéo » dans une instance qui n'a pas
le module trouve celui qui y répond et propose de l'activer en un geste — jamais « je ne sais pas faire »."""
import os
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import modules  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 20)


class ModuleAbsent(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": ["famille"], "priorites": ["projets"], "comptes": None},
                                 self.d, J), self.d)
        conf = self.d / "config/instance.yml"                     # une instance d'avant le chantier : ni outils ni video
        conf.write_text(re.sub(r"(?m)^modules:.*$", "modules: core, famille, formation", conf.read_text(encoding="utf-8")),
                        encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_mets_toi_a_la_video_propose_l_activation(self):
        e = modules.etat(self.d, "Mets-toi à la VIDÉO !")
        self.assertEqual([x["module"] for x in e["modules"]], ["video"])
        x = e["modules"][0]
        self.assertFalse(x["actif"])
        self.assertEqual(x["a_activer"], ["outils", "video"])                     # le prérequis d'abord
        self.assertEqual(x["activer"], "python3 scripts/ada.py init . --ajouter outils,video")
        self.assertIn("pas encore activé", modules.ecran(e))

    def test_l_activation_en_un_geste_puis_le_module_repond(self):
        ops, ajoutes, _ = init.plan_ajout(self.d, ["outils", "video"])
        self.assertEqual(ajoutes, ["messages", "pipeline", "discours", "alignement", "email", "objectif", "outils", "video"])   # infra fondu dans outils (10/12) · messages : pour tous (28/11) · objectif, discours (/pitch) : pour tous (21/11) · 19/12 : alignement et courrier natifs, le ménage sur demande
        init.appliquer_ajout(ops, self.d)
        self.assertTrue((self.d / ".claude/commands/video.md").exists())
        self.assertIn("Modules actifs : core, messages, pipeline, discours, alignement, email, formation, objectif, outils, video. Commande",   # famille : plus un module (19/12)
                      (self.d / "CLAUDE.md").read_text(encoding="utf-8"))           # la ligne suit l'activation
        x = modules.etat(self.d, "je veux me mettre à la vidéo")["modules"][0]
        self.assertEqual((x["actif"], x["activer"]), (True, None))                 # témoin : actif, rien à proposer
        self.assertIn("✅ video est actif : /video", modules.ecran(modules.etat(self.d, "fais-moi des reels")))

    def test_temoin_un_prerequis_actif_n_est_pas_repropose(self):
        init.appliquer_ajout(init.plan_ajout(self.d, ["outils"])[0], self.d)
        x = modules.etat(self.d, "mets-toi à la vidéo")["modules"][0]
        self.assertEqual((x["a_activer"], x["activer"]), (["video"], "python3 scripts/ada.py init . --ajouter video"))

    def test_temoin_demande_sans_module(self):
        e = modules.etat(self.d, "quel temps fera-t-il demain ?")
        self.assertEqual(e["modules"], [])
        self.assertIn("aucun module ne répond", modules.ecran(e))

    def test_temoin_un_mot_dans_un_autre_ne_declenche_pas(self):
        self.assertEqual(modules.etat(self.d, "je vais reposter ça")["modules"], [])   # « post » n'est pas dans « reposter »

    def test_la_liste_des_modules_a_activer(self):
        e = modules.etat(self.d)
        noms = [x["module"] for x in e["modules"]]
        self.assertIn("video", noms)
        self.assertNotIn("famille", noms)                                          # actif : pas proposé

    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle").is_dir(), "socle_commun/ absent : source non assemblée")
    def test_une_instance_existante_recoit_la_skill_par_maj_reglages(self):
        lien = self.d / ".claude/skills/modules"
        if os.path.lexists(lien):
            lien.unlink()                                                          # une instance d'avant la skill
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertIn(".claude/skills/modules", [o[1] for o in ops])
        init.appliquer_ajout(ops, self.d)
        self.assertTrue((lien / "SKILL.md").is_file())
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertNotIn(".claude/skills/modules", [o[1] for o in ops])           # témoin : déjà là, rien à poser


    @unittest.skipUnless((ROOT / "socle_commun/_METHODOLOGY/socle").is_dir(), "socle_commun/ absent : source non assemblée")
    def test_temoin_instance_codex_seule_aucune_skill_claude(self):
        conf = self.d / "config/instance.yml"
        conf.write_text(conf.read_text(encoding="utf-8").rstrip("\n") + "\noutil: codex\n", encoding="utf-8")
        lien = self.d / ".claude/skills/modules"
        if os.path.lexists(lien):
            lien.unlink()
        ops, _ = init.plan_maj_reglages(self.d)
        self.assertNotIn(".claude/skills/modules", [o[1] for o in ops])           # Codex seul : rien sous .claude/


if __name__ == "__main__":
    unittest.main()
