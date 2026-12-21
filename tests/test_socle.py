"""Socle commun méthode ↔ solo (Phase 2 du 13/11/2026) : copie livrée, réglages d'instance, version, échelle d'état.
La recopie du socle n'est plus dans le moteur (14/11) : l'assembleur de l'atelier la pose et la teste."""
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import doctor  # noqa: E402

FICHIERS = {
    "_METHODOLOGY/socle/MANIFESTE": "# essai\nversion: 9.9.9\n_METHODOLOGY/socle/MANIFESTE\n_METHODOLOGY/socle/A.md\n"
                                    "_METHODOLOGY/hooks/g.sh\n",
    "_METHODOLOGY/socle/A.md": "contrat\n",
    "_METHODOLOGY/hooks/g.sh": "#!/bin/bash\nexit 0\n",
}


def fausse_methode(racine: Path, fichiers=FICHIERS) -> Path:
    for rel, texte in fichiers.items():
        f = racine / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")
    (racine / "_METHODOLOGY/hooks/g.sh").chmod(0o755)
    return racine


def copier_socle(src: Path, cible: Path) -> None:
    """Ce que l'assemblage pose : chaque fichier du MANIFESTE, même chemin, bit exécutable gardé."""
    import shutil
    for c in doctor.manifeste_de(src)[1]:
        (cible / c).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / c, cible / c)


def contenu(d: Path) -> dict:
    return {p.relative_to(d).as_posix(): p.read_bytes() for p in d.rglob("*") if p.is_file()} if d.exists() else {}


class CopieDuMoteur(unittest.TestCase):
    def test_aucun_chemin_vers_le_depot_prive(self):
        self.assertNotIn("GLOBAL", (ROOT / "scripts/doctor.py").read_text(encoding="utf-8"))

    @requis
    def test_la_copie_du_moteur_est_le_manifeste(self):
        """socle_commun/ du moteur : exactement les fichiers de son MANIFESTE ; les gardes que le bloc Stop appelle
        sont exécutables (les voisins sourcés, comme retrait-moteur.sh, ne le sont pas dans la méthode non plus)."""
        import json
        import re
        version, chemins = doctor.manifeste_de(ROOT / "socle_commun")
        self.assertEqual(sorted(contenu(ROOT / "socle_commun")), sorted(chemins))
        bloc = json.loads((ROOT / "socle_commun/_METHODOLOGY/socle/hooks-socle.settings.json").read_text(encoding="utf-8"))
        appeles = [re.search(r"socle_commun/(\S+?\.sh)", h["command"]).group(1)
                   for e in bloc["hooks"]["Stop"] for h in e["hooks"]]
        self.assertEqual(len(appeles), 2)
        for c in appeles:
            self.assertTrue(os.access(ROOT / "socle_commun" / c, os.X_OK), c)


COMMANDES = ROOT / ".claude/commands"
CONTRAT = "socle_commun/_METHODOLOGY/socle/SHERPA-FORMAT.md"


def fins_hors_contrat(dossier: Path) -> list[str]:
    """Les commandes qui finissent par un bloc Sherpa sans renvoyer au contrat, ou qui portent la ligne de démo."""
    out = []
    for f in sorted(dossier.glob("*.md")):
        if f.resolve().is_relative_to((ROOT / "socle_commun").resolve()):
            continue            # commande du socle (/problem) : elle cite le contrat par son chemin dans le socle
        t = f.read_text(encoding="utf-8")
        if "aucune application web" in t:
            out.append(f"{f.name} : ligne ▶ RAS de la méthode de dev")
        if re.search(r"🥾|Sherpa", t) and CONTRAT not in t:
            out.append(f"{f.name} : bloc Sherpa sans renvoi au contrat")
        if re.search(r"Sherpa \(court\)|forme courte|Sherpa courte", t) or (CONTRAT in t and "forme longue" not in t):
            out.append(f"{f.name} : fin de commande hors forme longue (§ 3 du contrat)")
    return out


class Commandes(unittest.TestCase):
    """Point 3 : les commandes renvoient au contrat commun ; aucune ne porte la ligne de démo de la méthode de dev."""

    @requis
    def test_toutes_au_contrat(self):
        # 21/12 : six commandes sont devenues des skills natifs ; elles ferment toujours au même contrat
        devenues = [ROOT / ".claude/skills" / k for k in ("inbox", "follow-up", "sent", "pitch", "interview", "handoff")]
        self.assertEqual([x for d in (COMMANDES, *devenues) for x in fins_hors_contrat(d)], [])
        self.assertGreaterEqual(sum(CONTRAT in f.read_text(encoding="utf-8")
                                    for d in (COMMANDES, *devenues) for f in d.glob("*.md")), 17)
        self.assertTrue((ROOT / CONTRAT).is_file())

    def test_temoin_ligne_de_demo_et_sherpa_nu(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "a.md").write_text("Fermeture : le bloc Sherpa (court), puis `▶ RAS — aucune application web à valider`.")
            (Path(t) / "b.md").write_text("Fermeture : `🥾 1️⃣ … · 2️⃣ …`.")
            (Path(t) / "c.md").write_text(f"Fermeture : le bloc Sherpa (court), au contrat `{CONTRAT}`.")
            self.assertEqual(len(fins_hors_contrat(Path(t))), 5)

    def test_le_gabarit_d_instance_renvoie_aux_contrats(self):
        t = (ROOT / "templates/CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn(CONTRAT, t)
        self.assertIn("socle_commun/_METHODOLOGY/socle/REPRISE.md", t)


class EchelleEtat(unittest.TestCase):
    """Point 4 : la propreté des boîtes (brief, ligne 📬) s'écrit ✅ ⚠️ ❌, jamais avec les couleurs d'importance."""

    @classmethod
    def setUpClass(cls):
        from datetime import date
        from unittest import mock
        sys.path.insert(0, str(ROOT / "socle"))
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        cls.t = tempfile.TemporaryDirectory()
        d = Path(cls.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):   # brief lit les noms de l'instance à l'import
            import brief
        cls.brief = brief
        cls.d = d

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def proprete(self, pro: bool, perso: bool, cash: int) -> str:
        from datetime import date
        from unittest import mock
        brief = self.brief
        jour = date(2026, 11, 13)
        passes = {"pro": "2026-11-13 08:00" if pro else None, "perso": "2026-11-13 08:05" if perso else None}
        with mock.patch.object(brief, "derniere_passe", lambda root, c: passes[c]), \
                mock.patch.object(brief.fiches, "controler", lambda root: {}):   # l'instance : ses boîtes pro et perso (28/11)
            return brief.boites(self.d, jour, [{"glyphe": "💰"}] * cash, [])["proprete"]

    def test_trois_etats(self):
        self.assertEqual(self.proprete(True, True, 0), "✅")
        self.assertEqual(self.proprete(True, False, 0), "⚠️")
        self.assertEqual(self.proprete(False, False, 0), "❌")
        self.assertEqual(self.proprete(False, False, 2), "❌")

    def test_temoin_aucune_couleur_d_importance_pour_un_etat(self):
        vus = {self.proprete(a, b, c) for a in (True, False) for b in (True, False) for c in (0, 1)}
        self.assertEqual(vus, {"✅", "⚠️", "❌"})
        self.assertFalse(vus & {"🟢", "🟡", "🔴", "🚨"})
        courrier = (ROOT / ".claude/skills/inbox/SKILL.md").read_text(encoding="utf-8")       # 10/12 : le courrier vit dans /inbox
        self.assertNotRegex(courrier, r"[🟢🟡🔴] \*\*rangée|Tant que ce n'est pas 🟢")


class Doctor(unittest.TestCase):
    """Point 5 : `solo doctor` dit la copie entière ; avec une méthode lue, il compare version et empreintes."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.r = Path(self.t.name)
        self.src = fausse_methode(self.r / "methode")
        self.cible = self.r / "socle_commun"
        copier_socle(self.src, self.cible)

    def tearDown(self):
        self.t.cleanup()

    def etat(self):
        return [e for e, _ in doctor.diagnostic_socle(self.src, self.cible)]

    def monter(self, version):
        m = self.src / "_METHODOLOGY/socle/MANIFESTE"
        m.write_text(m.read_text().replace("version: 9.9.9", f"version: {version}"))

    def test_a_jour(self):
        self.assertEqual(self.etat(), ["✅"])

    def test_en_retard(self):
        self.monter("9.10.0")                                              # 9.10 > 9.9 : comparaison numérique
        self.assertEqual(self.etat(), ["❌"])
        copier_socle(self.src, self.cible)
        self.assertEqual(self.etat(), ["✅"])

    def test_temoin_meme_version_contenu_different(self):
        (self.src / "_METHODOLOGY/socle/A.md").write_text("contrat modifié sans monter la version\n")
        self.assertEqual(self.etat(), ["❌"])

    def test_solopreneur_sans_methode(self):
        """Un moteur cloné seul depuis GitHub : la copie entière suffit, aucune alerte sur la méthode qu'il n'a pas."""
        etat = doctor.diagnostic_socle(self.r / "rien", self.cible)
        self.assertEqual([e for e, _ in etat], ["✅"])
        self.assertNotIn("méthode", etat[0][1])

    def test_sans_source_aucune_comparaison_puis_solo_methode(self):
        """14/11 : plus de méthode publiée d'office (elle peut retarder sur le socle assemblé) ; $SOLO_METHODE la rend."""
        self.monter("9.10.0")
        ancien = os.environ.pop("SOLO_METHODE", None)
        try:
            self.assertIsNone(doctor.source_par_defaut())
            self.assertEqual([e for e, _ in doctor.diagnostic_socle(doctor.source_par_defaut(), self.cible)], ["✅"])
            os.environ["SOLO_METHODE"] = str(self.src)
            self.assertEqual([e for e, _ in doctor.diagnostic_socle(doctor.source_par_defaut(), self.cible)], ["❌"])  # témoin
        finally:
            os.environ.pop("SOLO_METHODE", None)
            if ancien is not None:
                os.environ["SOLO_METHODE"] = ancien

    def test_temoin_solopreneur_copie_incomplete(self):
        (self.cible / "_METHODOLOGY/socle/A.md").unlink()
        etat = doctor.diagnostic_socle(self.r / "rien", self.cible)
        self.assertEqual([e for e, _ in etat], ["❌"])
        self.assertIn("git pull", etat[0][1])

    @requis
    def test_le_moteur_seul_est_sain(self):
        etat = doctor.diagnostic_socle(self.r / "rien")                 # la vraie copie du moteur, sans méthode
        self.assertEqual([e for e, _ in etat], ["✅"], etat)

    def test_jq_present_puis_temoin_absent(self):
        import shutil
        if not shutil.which("jq"):
            self.skipTest("jq absent de cette machine")
        bin_ = Path(self.t.name) / "bin"
        bin_.mkdir()
        (bin_ / "bash").symlink_to(shutil.which("bash"))
        self.assertEqual([e for e, _ in doctor.diagnostic_outils(str(bin_))], ["❌"])     # pas de jq
        (bin_ / "jq").symlink_to(shutil.which("jq"))
        self.assertEqual([e for e, _ in doctor.diagnostic_outils(str(bin_))], ["✅"])

    def test_commande_solo_doctor(self):
        env = {k: v for k, v in os.environ.items() if k != "SOLO_DONNEES"}
        r = subprocess.run([sys.executable, str(ROOT / "scripts/solo.py"), "doctor", "--source", str(self.src)],
                           capture_output=True, text=True, cwd=self.r, env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)             # le moteur (1.0.x) contre une méthode 9.9.9
        self.assertIn("❌ socle", r.stdout)


class MajReglages(unittest.TestCase):
    """Point 5 : `solo init <instance> --maj-reglages` pose le socle sur une instance d'avant le 13/11."""

    def setUp(self):
        import json
        from datetime import date
        sys.path.insert(0, str(ROOT / "socle"))
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        self.init = init
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, date(2026, 11, 8)), self.d)
        (self.d / "socle_commun").unlink()                                   # une instance d'avant le socle
        (self.d / ".claude/neoclast-profil").unlink()
        (self.d / ".claude/commands/problem.md").unlink()                    # ni la commande du socle 1.1.0
        (self.d / ".claude/neoclast-remontee").unlink()                      # ni la route de /problem
        s = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))
        s["hooks"]["Stop"] = [{"hooks": [{"type": "command", "command": "echo propre-a-l-instance"}]}]
        (self.d / ".claude/settings.json").write_text(json.dumps(s, ensure_ascii=False, indent=2))

    def tearDown(self):
        self.t.cleanup()

    def stop(self):
        import json
        s = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))
        return [h["command"] for e in s["hooks"]["Stop"] for h in e["hooks"]]

    @requis
    def test_pose_puis_idempotent(self):
        self.assertEqual(doctor.diagnostic_instance(self.d)[0][0], "❌")   # témoin : avant, doctor le voit
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(doctor.diagnostic_instance(self.d)[0][0], "✅")
        self.assertEqual((self.d / ".claude/neoclast-profil").read_text(), "socle\n")
        self.assertFalse((self.d / ".claude/neoclast-jetons").exists())
        self.assertEqual(self.stop()[0], "echo propre-a-l-instance")         # l'entrée de l'instance reste
        self.assertEqual(len(self.stop()), 4)                                # la sienne, deux du socle, celle du moteur (19/11)
        self.assertTrue(self.stop()[-1].endswith('/scripts/hooks/ras_attente.py"'))
        avant = (self.d / ".claude/settings.json").read_text()
        self.assertEqual(self.init.plan_maj_reglages(self.d), ([], []))
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual((self.d / ".claude/settings.json").read_text(), avant)
        self.assertEqual(len(self.stop()), 4)

    @requis
    def test_le_verrou_des_fichiers_arrive_par_la_mise_a_jour(self):
        """25/11/2026 (rangement) : une instance d'avant reçoit le verrou des fichiers protégés, une seule fois, sans
        perdre ses propres verrous avant outil."""
        import json
        f = self.d / ".claude/settings.json"
        s = json.loads(f.read_text(encoding="utf-8"))
        s["hooks"]["PreToolUse"] = [{"matcher": "Write", "hooks": [{"type": "command", "command": "echo le-mien"}]}]
        f.write_text(json.dumps(s), encoding="utf-8")
        def avant_outil():
            return [h["command"] for e in json.loads(f.read_text(encoding="utf-8"))["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertFalse([c for c in avant_outil() if "verrou_fichiers.py" in c])      # témoin : absent avant
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(avant_outil()[0], "echo le-mien")
        self.assertEqual(len([c for c in avant_outil() if "verrou_fichiers.py" in c]), 3)  # commandes, lectures (FB-6), écriture (3 A)
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(len(avant_outil()), 4)                                        # idempotent

    @requis
    def test_le_verrou_de_lecture_arrive_chez_une_instance_qui_a_deja_le_verrou(self):
        """Lot B du fonds, FB-6 (30/11/2026) : une instance qui a le verrou des commandes reçoit celui de Read, Grep et
        Glob, une seule fois."""
        import json
        f = self.d / ".claude/settings.json"
        s = json.loads(f.read_text(encoding="utf-8"))
        s["hooks"]["PreToolUse"] = [e for e in s["hooks"]["PreToolUse"] if "--lecture" not in e["hooks"][0]["command"]]
        f.write_text(json.dumps(s), encoding="utf-8")
        def lecture():
            return [e["matcher"] for e in json.loads(f.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
                    if "--lecture" in e["hooks"][0]["command"]]
        self.assertEqual(lecture(), [])                                                # témoin : absent avant
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(lecture(), ["Read|Grep|Glob"])
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(lecture(), ["Read|Grep|Glob"])                                # idempotent

    @requis
    def test_le_bac_a_sable_ecrit_dans_les_dossiers_ranges_et_nulle_part_ailleurs(self):
        """25/11/2026 (« ouvrir + verrou durci ») : les racines et la mise de côté de config/rangement.yml, ajoutées par
        la mise à jour sans rien ôter ; une racine que l'utilisateur ajoute suit."""
        import json
        f = self.d / ".claude/settings.json"
        s = json.loads(f.read_text(encoding="utf-8"))
        s["sandbox"] = {"enabled": True, "filesystem": {"allowWrite": ["./sortie"]}}      # une instance d'avant, avec la sienne
        f.write_text(json.dumps(s), encoding="utf-8")
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        ecrit = json.loads(f.read_text(encoding="utf-8"))["sandbox"]["filesystem"]["allowWrite"]
        self.assertEqual(ecrit, ["./sortie", "~/Desktop", "~/Downloads", "~/Documents", "~/À vérifier avant suppression",
                                 "~/NeoClast"])                               # 06/12 (B) : le dossier des projets
        self.assertNotIn("~", ecrit)                                                   # témoin : jamais tout le dossier personnel
        cfg = self.d / "config/rangement.yml"
        cfg.write_text(cfg.read_text(encoding="utf-8").replace("  - ~/Documents", "  - ~/Documents\n  - ~/Musique/À trier"), encoding="utf-8")
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["sandbox"]["filesystem"]["allowWrite"][-1], "~/Musique/À trier")
        self.assertEqual(self.init.plan_maj_reglages(self.d), ([], []))               # idempotent

    @requis
    def test_un_module_pour_tous_ne_apres_l_instance_arrive_par_la_mise_a_jour(self):
        """25/11/2026 : une instance d'avant le rangement reçoit /scan et /clean-bureau, leur config et la ligne des
        modules, par la seule mise à jour ; ce qu'elle a déjà n'est pas réécrit."""
        import re
        conf = self.d / "config/instance.yml"
        conf.write_text(re.sub(r"(?m)^(modules:.*), alignement", r"\1", conf.read_text(encoding="utf-8")), encoding="utf-8")
        self.assertNotIn("alignement", conf.read_text(encoding="utf-8"))               # témoin : retiré
        for f in (".claude/commands/align.md", "config/objectifs.yml"):            # 19/12 : l'alignement, natif
            (self.d / f).unlink()
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertIn("alignement", conf.read_text(encoding="utf-8"))
        self.assertTrue((self.d / ".claude/commands/align.md").is_symlink())
        self.assertIn("objectifs:", (self.d / "config/objectifs.yml").read_text(encoding="utf-8"))
        self.assertEqual(self.init.plan_maj_reglages(self.d), ([], []))               # idempotent

    @requis
    def test_une_commande_nee_dans_un_module_deja_actif_arrive_par_la_mise_a_jour(self):
        """26/11/2026 : /clean-computer naît dans le module rangement, que l'instance a déjà."""
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        lien = self.d / ".claude/commands/clean-computer.md"
        lien.unlink()
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertTrue(lien.is_symlink())

    @requis
    def test_un_ecart_ancien_de_prerequis_ne_bloque_pas_la_mise_a_jour(self):
        """25/11/2026, mesuré sur une vraie instance : un module actif sans son prérequis (marketing sans catalogue)
        faisait échouer toute la mise à jour. Elle passe ; `--ajouter` reste strict (témoin). 02/12 : marketing n'exige plus
        catalogue (F8) ; l'exemple devient media sans marketing."""
        import re
        conf = self.d / "config/instance.yml"
        conf.write_text(re.sub(r"(?m)^modules:.*$", "modules: core, media", conf.read_text(encoding="utf-8")), encoding="utf-8")
        ops, _ = self.init.plan_maj_reglages(self.d)
        ligne = [o[2] for o in ops if o[1] == "config/instance.yml"]
        self.assertTrue(ligne and "alignement" in ligne[0] and "media" in ligne[0], ops)   # 19/12 : un natif, l'alignement
        with self.assertRaises(self.init.Refus):
            self.init.plan_ajout(self.d, ["video"])

    @requis
    def test_temoin_du_moteur(self):
        """15/11/2026 : le contrôle de démarrage vit dans les réglages de l'instance, pas derrière un lien. Posé à la
        création et par --maj-reglages ; muet si le moteur est là, il parle dès qu'un lien pend."""
        import json, subprocess
        def demarrage():
            s = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))
            return [h["command"] for e in s["hooks"].get("SessionStart", []) for h in e["hooks"]]
        def temoin():
            return [c for c in demarrage() if "MOTEUR INTROUVABLE" in c]
        def accueil():                                                        # le tout premier mot (06/12/2026)
            return [c for c in demarrage() if "premier-contact" in c]
        self.assertEqual((len(temoin()), len(accueil())), (1, 1))             # posés à la création
        s = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))
        del s["hooks"]["SessionStart"]                                        # une instance d'avant le témoin
        (self.d / ".claude/settings.json").write_text(json.dumps(s, ensure_ascii=False, indent=2))
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual((len(temoin()), len(accueil())), (1, 1))
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        self.assertEqual((len(temoin()), len(accueil())), (1, 1))             # idempotent
        def joue():
            return subprocess.run(["bash", "-c", temoin()[0]], capture_output=True, text=True,
                                  env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.d)}).stdout
        self.assertEqual(joue(), "")                                          # moteur en place : silence
        (self.d / "socle_commun").unlink()
        (self.d / "socle_commun").symlink_to("../nulle-part/socle_commun")    # le lien pend (autre machine)
        self.assertIn("MOTEUR INTROUVABLE", joue())
        self.assertIn("../nulle-part/socle_commun", joue())                   # et il dit où le moteur est attendu

    @requis
    def test_problem_posee_et_route_gardee(self):
        """Socle 1.1.0 : --maj-reglages livre /problem à une instance existante, mais ne lui impose aucune route
        (celle du mainteneur dépose dans la boîte de la méthode) ; une instance neuve, elle, remonte sur GitHub."""
        self.assertIn("commande /problem", doctor.diagnostic_instance(self.d)[0][1])    # témoin : doctor le voit
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 0)
        cmd = self.d / ".claude/commands/problem.md"
        self.assertTrue(cmd.is_file())
        self.assertIn("# Commande : /problem", cmd.read_text(encoding="utf-8"))
        self.assertFalse(os.path.lexists(self.d / ".claude/neoclast-remontee"))
        from datetime import date
        import test_init
        neuve = Path(self.t.name).resolve() / "neuve"
        self.init.appliquer(self.init.plan(test_init.REP, neuve, date(2026, 11, 14)), neuve)
        self.assertEqual((neuve / ".claude/neoclast-remontee").read_text(), "github: Neoclast/neoclast-solo\ncontact: contact@neoclast.com\n")
        self.assertTrue((neuve / ".claude/commands/problem.md").is_file())

    @requis
    def test_plan_n_ecrit_rien(self):
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages", "--plan"]), 0)
        self.assertFalse((self.d / ".claude/neoclast-profil").exists())
        self.assertEqual(self.stop(), ["echo propre-a-l-instance"])

    @requis
    def test_refus_sans_rien_ecrire(self):
        self.assertEqual(self.init.main([str(Path(self.t.name)), "--maj-reglages"]), 1)       # pas une instance
        (self.d / ".claude/settings.json").write_text("{ illisible")
        self.assertEqual(self.init.main([str(self.d), "--maj-reglages"]), 1)
        self.assertFalse((self.d / ".claude/neoclast-profil").exists())
        self.assertFalse(os.path.lexists(self.d / "socle_commun"))


class InstanceSocle(unittest.TestCase):
    """Point 2 : une instance neuve branche la garde Sherpa du socle, au profil `socle`, sans liste de jetons propre."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "socle"))
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        from datetime import date
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self.t.cleanup()

    @requis
    def test_reglages_poses(self):
        import json
        self.assertEqual((self.d / ".claude/neoclast-profil").read_text(), "socle\n")
        self.assertFalse((self.d / ".claude/neoclast-jetons").exists())      # décision A du 13/11 : jetons de la méthode
        self.assertTrue((self.d / "socle_commun").is_symlink())
        stop = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]["Stop"]
        for e in stop:
            for h in e["hooks"]:
                chemin = h["command"].replace("python3 ", "").replace("$CLAUDE_PROJECT_DIR", str(self.d)).replace('"', "")
                self.assertTrue(os.access(chemin, os.X_OK), chemin)
        self.assertFalse((self.d / ".codex").exists())                       # point 6 : rien de Codex sans `outil: codex` (18/11 : test_codex.py)
        self.assertFalse(list(self.d.rglob("hooks.json")))

    def garde(self, message: str, session: str = "banc") -> subprocess.CompletedProcess:
        import json
        import shutil
        if not shutil.which("jq"):
            self.skipTest("jq absent : la garde ne lit rien sans lui")
        entree = json.dumps({"last_assistant_message": message, "cwd": str(self.d), "session_id": session,
                             "permission_mode": "default", "stop_hook_active": False})
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NEOCLAST_", "CLAUDE_"))}
        env |= {"CLAUDE_CONFIG_DIR": str(Path(self.t.name) / "cfg"), "CLAUDE_PROJECT_DIR": str(self.d)}
        return subprocess.run([str(self.d / "socle_commun/_METHODOLOGY/hooks/cta-gate.sh")], input=entree,
                              capture_output=True, text=True, env=env, cwd=self.d)

    @requis
    def test_garde_sherpa_de_l_instance(self):
        r = self.garde("Voilà, c'est fait.")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)               # fin sans 🥾 : refusée
        self.assertIn("l’utilisateur", r.stderr)                             # profil socle : pas « le fondateur »
        self.assertEqual(self.garde("Fait.\n\n🥾 RAS — conversation pure").returncode, 0)

    @requis
    def test_les_fins_prescrites_par_les_commandes_passent(self):
        """Les fins que les commandes prescrivent (forme longue du § 3) et un rapport à glyphes d'importance avec sa légende,
        comme le gabarit CLAUDE.md le dit ; témoin : le même rapport sans légende est refusé (contrat § 5)."""
        longue = ("📅 AGENDA …\n\n🥾 SHERPA — et maintenant ? (ada)\n1️⃣ 🔴 GO /inbox — 3 fils attendent · ⚡\n"
                  "2️⃣ 🟡 priorité 1 directement — le devis · ⚡\n3️⃣ 🟢 une autre commande — au choix · ⚡\n"
                  "💡 Reco : 1️⃣ d'abord (les fils les plus anciens)\n💬 Feedback ? ❓ « explique N »\n"
                  "📖 Légende — 🚨 bloque le reste · 🔴 fait avancer · 🟡 améliore sans bloquer · 🟢 confort. "
                  "⚑ Zéro 🚨 et zéro 🔴 = rien d'important n'attend")
        self.assertEqual(self.garde(longue, "s1").returncode, 0)
        self.assertEqual(self.garde(longue.replace("💡 Reco", "Reco"), "s2").returncode, 2)   # témoin : sans 💡 Reco
        rapport = "Rapport :\n- 🚨 un vrai mail dans le spam\n\n🥾 1️⃣ le sortir du spam · 2️⃣ rien aujourd'hui"
        legende = "\n📖 Légende — 🚨 bloque le reste · 🔴 fait avancer · 🟡 améliore sans bloquer · 🟢 confort. " \
                  "⚑ Zéro 🚨 et zéro 🔴 = rien d'important n'attend"
        self.assertEqual(self.garde(rapport, "s3").returncode, 2)
        self.assertEqual(self.garde(rapport.replace("\n\n🥾", legende + "\n\n🥾"), "s4").returncode, 0)
        self.assertIn("📖 Légende", (ROOT / "templates/CLAUDE.md").read_text(encoding="utf-8"))

    @requis
    def test_temoin_sans_profil_la_garde_est_celle_de_la_methode(self):
        (self.d / ".claude/neoclast-profil").unlink()
        r = self.garde("Voilà, c'est fait.")
        self.assertEqual(r.returncode, 2)
        self.assertIn("le fondateur", r.stderr)
        self.assertNotIn("l’utilisateur", r.stderr)


if __name__ == "__main__":
    unittest.main()


class RoutinesDues(unittest.TestCase):
    """19/11 : la veille (rang 4) tombait sous le plafond des 8 candidates chaque matin, et une boîte en retard
    n'était qu'affichée. Une routine due a désormais une place hors plafond, pour CHAQUE boîte de `comptes.yml`."""

    @classmethod
    def setUpClass(cls):
        from datetime import date
        from unittest import mock
        sys.path.insert(0, str(ROOT / "socle"))
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        cls.t = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, d, date(2026, 11, 8)), d)
        (d / "config/comptes.yml").write_text(
            "version: 1\ncomptes:\n  pro: {adresse: lou@exemple.fr, commande: /inbox}\n"
            "  perso: {adresse: lou.martin@exemple.fr, commande: /inbox --compte perso}\n"
            "  asso: {adresse: lou@asso-exemple.fr}\n", encoding="utf-8")
        (d / "config/jobs.yml").write_text("version: 1\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"SOLO_DONNEES": str(d)}):
            import brief
        cls.brief = brief

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def test_chaque_boite_declaree_est_due_sans_passe_du_jour(self):
        from datetime import date
        from unittest import mock
        jour = date(2026, 11, 20)
        with mock.patch.object(self.brief.connecteur_google, "branchee", lambda root: False):   # F12 (02/12) : témoin
            self.assertEqual(self.brief.routines_dues(self.d, jour, "2026-11-20"), [])
        with mock.patch.object(self.brief.connecteur_google, "branchee", lambda root: True):
            r = {x["id"]: x for x in self.brief.routines_dues(self.d, jour, "2026-11-20")}
        self.assertEqual(set(r), {"VEILLE", "BOITE-PRO", "BOITE-PERSO", "BOITE-ASSO"})
        self.assertEqual(r["BOITE-PERSO"]["commande"], "/inbox --compte perso")
        self.assertEqual(r["BOITE-ASSO"]["commande"], "/inbox --compte asso")     # boîte sans commande : la déduite

    def test_temoin_passes_du_jour_et_veille_faite(self):
        from datetime import date
        from unittest import mock
        jour = date(2026, 11, 20)
        with mock.patch.object(self.brief, "derniere_passe", lambda root, c: "2026-11-20 08:00"), \
                mock.patch.object(self.brief.connecteur_google, "branchee", lambda root: True), \
                mock.patch.object(self.brief, "veille_du_jour", lambda root, j: True):
            self.assertEqual(self.brief.routines_dues(self.d, jour, "2026-11-19"), [])
        with mock.patch.object(self.brief.connecteur_google, "branchee", lambda root: True), \
                mock.patch.object(self.brief.brief_accueil, "sortant_voulu", lambda root: True), \
                mock.patch.object(self.brief, "derniere_passe", lambda root, c: "2026-11-19 18:00" if c == "perso" else "2026-11-20 08:00"), \
                mock.patch.object(self.brief, "veille_du_jour", lambda root, j: True):
            self.assertEqual([x["id"] for x in self.brief.routines_dues(self.d, jour, "2026-11-17")], ["BOITE-PERSO", "SORTANT"])

    def test_une_routine_n_est_jamais_coupee_par_le_plafond(self):
        from datetime import date
        from unittest import mock
        b = self.brief
        jour = date(2026, 11, 20)
        etat = b.tracking.read_json(self.d / "suivi/etat.json")
        routines = b.routines_dues(self.d, jour, None)
        with mock.patch.object(b, "MAX_CANDIDATES", 0):                     # plafond plein : rien d'autre ne passe
            sans = b.candidates(self.d, jour, etat, [], [], None)
            avec = b.candidates(self.d, jour, etat, [], [], None, routines)
        self.assertEqual(sans, [])                                          # témoin : l'ancien calcul coupait tout
        self.assertEqual([c["id"] for c in avec], [r["id"] for r in routines])
        self.assertTrue(all(c["rang"] == "routine" for c in avec))
