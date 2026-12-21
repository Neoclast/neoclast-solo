"""`solo init` : une instance neuve depuis les réponses de /installer, sans nom de personne, verrous compris."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)

import yaml
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402

NOMS = re.compile(r"(?i)brieg|willvan|monsant")
TOUS = ["pipeline", "catalogue", "marketing", "discours", "media", "veille", "email",   # 19/12 : jobs → pipeline ;
        "admin", "ventures", "alignement", "video", "rangement"]                          # famille n'est plus un module
REP = {"assistant": "Ada", "protagoniste": {"prenom": "Lou", "nom": "Martin"}, "cli": "ada",
       "raison": "être carrée et trouver des clients", "modules": TOUS,
       "comptes": {"pro": "lou@exemple.fr", "perso": "lou.martin@exemple.fr"},
       "priorites": ["projets", "retours_offres", {"cle": "cash", "titre": "Clients de Lou"}]}


def noms_dans(racine: Path) -> list[str]:
    """Les mentions de la première instance dans les fichiers écrits (les liens vers le moteur ne sont pas suivis)."""
    out = []
    for dossier, _, noms in os.walk(racine):                 # os.walk ne descend pas dans les liens de dossier
        for n in sorted(noms):
            f = Path(dossier) / n
            if not f.is_symlink():
                out += [f"{f.relative_to(racine)} « {m.group()} »" for m in NOMS.finditer(f.read_text(encoding="utf-8"))]
    return out


class Init(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"

    def tearDown(self):
        self.t.cleanup()

    def creer(self, rep=REP):
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)

    @requis
    def test_instance_complete(self):
        self.creer()
        e = {k: v for k, v in os.environ.items() if k not in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR")}
        r = subprocess.run([sys.executable, "scripts/ada.py", "check"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        table = init.charger_modules()
        attendues = {c for m in table["modules"].values() for c in m["commandes"]} | {"problem", "contribute"}   # + le socle (1.1.0 ; /contribute : T7, 25/11)
        self.assertEqual({p.stem for p in (self.d / ".claude/commands").iterdir()}, attendues)
        self.assertNotIn("emails-perso.md", os.listdir(self.d / ".claude/commands"))   # héritage jamais installé
        self.assertTrue(all(p.is_symlink() for p in (self.d / ".claude/agents").iterdir()))
        self.assertTrue((self.d / "10-lou/faits.md").is_file())
        prio = (self.d / "00-boussole/priorites.md").read_text(encoding="utf-8")
        self.assertIn('{rang: 3, cle: cash, titre: "Clients de Lou", sources: [file_💰]}', prio)
        self.assertEqual(noms_dans(self.d), [])
        self.assertFalse([p for p in self.d.parent.iterdir() if p.name.startswith(".ada-init-")])

    def test_le_prive_hors_de_git_des_init(self):      # 01/12/2026 : une instance neuve ne versionne ni famille ni compta
        self.creer()
        for f in ("famille/devoirs/n.md", "compta/pieces/facture.pdf", "notes/n.md"):
            (self.d / f).parent.mkdir(parents=True, exist_ok=True); (self.d / f).write_text("x\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.d, check=True)
        subprocess.run(["git", "add", "-A"], cwd=self.d, check=True)
        suivis = subprocess.run(["git", "ls-files"], cwd=self.d, capture_output=True, text=True).stdout.splitlines()
        self.assertIn("notes/n.md", suivis)                                # témoin : le reste est bien versionné
        self.assertFalse([s for s in suivis if s.startswith(("famille/", "compta/"))], suivis)

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def test_les_commandes_des_modules_tournent(self):  # hors réseau : agenda et Gmail non lus, jamais un plantage
        self.creer({**REP, "modules": [m for m in TOUS if m not in ("email", "veille")], "priorites": ["projets", "retours_offres"],
                    "recherche": "CDI ou missions"})                    # 19/12 : la veille des offres, pour qui cherche
        (self.d / "vide.json").write_text("{}", encoding="utf-8")
        (self.d / "b.md").write_text(
            "---\ntype: echange\nstatut: brouillon\nresume: x\ncree: 2026-11-08\nmaj: 2026-11-08\n"
            "type_echange: proposition\ncanal: email\nexpediteur: lou@exemple.fr\ndestinataire: jeanne@acme.fr\n---\n"
            "Bonjour Jeanne,\n\nAuriez-vous 20 minutes mardi ?\n\nBelle journée,\nLou Martin\n", encoding="utf-8")
        for args in (["socle/fiches.py", "check"], ["socle/fiches.py", "index"], ["socle/relance.py"],
                     ["socle/editorial.py"], ["socle/interview.py"], ["socle/medias.py"], ["socle/presse.py"],
                     ["socle/demandes.py"], ["socle/outils.py"], ["socle/video.py"], ["socle/video.py", "brief"], ["socle/hebdo.py"], ["socle/soir.py"], ["socle/prospection.py"],
                     ["socle/jobs.py", "--fixtures", "vide.json"], ["socle/lint.py", "b.md"]):
            r = self.jouer(*args)
            self.assertEqual(r.returncode, 0, f"{args} : {r.stdout[-400:]}{r.stderr[-800:]}")
        self.assertIn("🧹 MÉNAGE     pas encore relevé", self.jouer("socle/hebdo.py").stdout)   # le courrier, natif (19/12)

    def test_temoin_loi_absente_le_lint_echoue(self):
        self.creer()
        (self.d / "config/lint.yml").unlink()
        (self.d / "b.md").write_text("---\ntype: echange\n---\nBonjour\n", encoding="utf-8")
        self.assertNotEqual(self.jouer("socle/lint.py", "b.md").returncode, 0)

    def test_la_prospection_native_ne_demande_plus_de_comptes(self):
        """21/12 : native, posée chez tous ; l'adresse d'où partent les brouillons se demande au premier brouillon."""
        self.creer({**REP, "modules": [], "comptes": None, "priorites": ["projets"], "recherche": "non"})
        self.assertTrue((self.d / ".claude/commands/opportunity.md").is_symlink())
        self.assertTrue((self.d / ".claude/skills/prospecting/recherche-offres.md").is_file())
        self.assertFalse((self.d / "config/comptes.yml").exists())
        self.assertFalse((self.d / "config/jobs.yml").exists())             # un côté sans cible ne part pas

    def releve(self, sauf=0):
        import re as _re
        noms = _re.findall(r'^  ([a-z_]+): "(.+)"$', (self.d / "config/libelles.yml").read_text(encoding="utf-8"), _re.M)
        fx = {b: [{"id": f"L_{b}_{k}", "name": n} for k, n in noms[sauf:]] for b in ("pro", "perso")}
        f = self.d / "labels.json"
        f.write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")
        return f

    def test_courrier_libelles_puis_tri(self):
        with mock.patch.dict(os.environ, {"GOOGLE_OAUTH_CLIENT_ID": "id-fictif", "GOOGLE_OAUTH_CLIENT_SECRET": "secret-fictif"}):   # F6 : le connecteur s'inscrit avec les clés
            self.creer({**REP, "recherche": "CDI ou missions"})          # les alertes d'offres : pour qui cherche (19/12)
        sys.path.insert(0, str(ROOT / "scripts"))
        import libelles
        import tri
        for fichier in ("tri.yml", "tri-perso.yml"):            # avant le relevé : le tri refuse
            with self.assertRaisesRegex(tri.ConfigErreur, "solo libelles"):
                tri.charger_config(self.d / "config" / fichier)
        self.assertNotEqual(self.jouer("socle/jobs.py").returncode, 0)
        self.assertNotEqual(self.jouer("socle/veille.py").returncode, 0)
        avant = (self.d / "config/tri.yml").read_text(encoding="utf-8")
        self.assertNotEqual(libelles.main(["--racine", str(self.d), "--fixtures", str(self.releve(sauf=3)), "--ecrire"]), 0)
        self.assertEqual((self.d / "config/tri.yml").read_text(encoding="utf-8"), avant)   # un manque : rien d'écrit
        self.assertEqual(libelles.main(["--racine", str(self.d), "--fixtures", str(self.releve()), "--ecrire"]), 0)
        self.assertFalse([p.name for p in (self.d / "config").glob("*.yml")
                          if libelles.JETON.search(p.read_text(encoding="utf-8"))])
        cfg = tri.charger_config(self.d / "config/tri-perso.yml")
        self.assertEqual(cfg["etiquettes"]["securite"], "L_perso_securite")
        mcp = json.loads((self.d / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["workspace-mcp"]["args"]
        self.assertIn("send_gmail_message", mcp)                              # l'envoi est désactivé dans le connecteur
        self.assertEqual(mcp[0], str(self.d.resolve() / "scripts/connecteur_google.py"))   # 25/11 : clés par le lanceur
        self.assertTrue(os.path.lexists(self.d / "scripts/connecteur_google.py"))
        msg = lambda de, objet: {"labelIds": ["INBOX", "UNREAD"], "snippet": "", "payload": {"headers": [  # noqa: E731
            {"name": "From", "value": f"X <{de}>"}, {"name": "To", "value": "lou.martin@exemple.fr"},
            {"name": "Subject", "value": objet}]}}
        d = tri.decider(tri.fil_depuis_api({"id": "f", "messages": [msg("no-reply@service.fr", "Votre code de vérification")]}),
                        cfg, set())
        self.assertIn("L_perso_securite", d.ajouter)
        d = tri.decider(tri.fil_depuis_api({"id": "g", "messages": [msg("rh@acme.fr", "Votre candidature chez Acme")]}),
                        cfg, set())
        self.assertNotIn("L_perso_securite", d.ajouter)                       # témoin : une réponse RH n'est pas sécurité
        # règles de départ (premier passage réel du 08/11 : 70 fils, 0 rangé) : alertes de compte, liens, automates
        fil = lambda i, de, objet: tri.decider(tri.fil_depuis_api({"id": i, "messages": [msg(de, objet)]}), cfg, set())  # noqa: E731
        self.assertIn("L_perso_securite", fil("h", "no-reply@accounts.google.com", "Alerte de sécurité").ajouter)
        self.assertIn("L_perso_securite", fil("i", "noreply@send.app.fr", "Nouvelle connexion à votre compte").ajouter)
        self.assertIn("L_perso_securite",                                     # l'alerte passe avant l'automate
                      fil("j", "noreply@github.com", "[GitHub] A third-party OAuth application has been added").ajouter)
        lien = fil("k", "noreply@mail.app.supabase.io", "Your sign-in link")
        self.assertIn("L_perso_notifications", lien.ajouter)
        self.assertIn("INBOX", lien.retirer)                                  # archivé
        self.assertIn("L_perso_notifications", fil("l", "noreply@github.com", "Your GitHub launch code").ajouter)
        temoin = fil("m", "rh@acme.fr", "Nouvelle offre : product manager")
        self.assertNotIn("L_perso_securite", temoin.ajouter)                  # témoin : un mail humain reste au jugement
        self.assertNotIn("L_perso_notifications", temoin.ajouter)
        (self.d / "fils.json").write_text("[]", encoding="utf-8")
        (self.d / "alertes.json").write_text("{}", encoding="utf-8")
        for f in ("tri.yml", "tri-perso.yml"):
            r = self.jouer("scripts/tri.py", "--config", f"config/{f}", "--fixtures", "fils.json")
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertEqual(self.jouer("socle/jobs.py", "--fixtures", "alertes.json").returncode, 0)

    def test_branchement_courrier_dans_claude_md(self):
        self.creer()
        texte = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("settings.local.json", texte)                     # 25/11 : plus de clés dans les réglages
        for attendu in ("GOOGLE_OAUTH_CLIENT_ID", ".env.local", "chmod 600", "connecteur_google.py", "Utilisateurs tests",
                        "! python3 scripts/ada.py libelles", "! uv run -q --python 3.12 scripts/tri.py", "Tri à blanc"):
            self.assertIn(attendu, texte)
        self.assertLess(texte.index("Tri à blanc"), texte.index("`/inbox`"))   # le tri à blanc avant /inbox
        self.assertLess(texte.index("Clés Google"), texte.index("**Connexion**"))
        self.assertFalse((self.d / ".claude/settings.local.json").exists())    # aucun secret écrit par init
        self.assertNotIn("{", texte)                                          # gabarit entièrement rempli

    def test_temoin_sans_courrier_pas_de_branchement(self):
        self.creer({**REP, "modules": [], "comptes": None, "priorites": ["projets"]})
        texte = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("GOOGLE_OAUTH", texte)
        self.assertNotIn("{courrier}", texte)

    def test_une_seule_boite_l_installation_passe_et_la_veille_attend(self):   # F1 (02/12) : jamais un refus d'installer
        self.creer({**REP, "comptes": {"pro": "lou@exemple.fr"}})
        self.assertTrue((self.d / "config/instance.yml").is_file())
        self.assertFalse((self.d / "config/veille.yml").exists())
        self.assertNotIn("digest", (self.d / "config/instance.yml").read_text(encoding="utf-8").split("modules:")[-1].split("\n")[0])

    def test_une_seule_boite_l_ecran_dit_que_la_veille_attend(self):
        import contextlib, io
        r = self.d.parent / "r.yml"
        r.write_text(yaml.safe_dump({**REP, "comptes": {"pro": "lou@exemple.fr"}}, allow_unicode=True), encoding="utf-8")
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            self.assertEqual(init.main([str(self.d), "--reponses", str(r)]), 0)
        self.assertIn("veille mise de côté", sortie.getvalue())

    def test_temoin_un_nom_plante_est_vu(self):
        self.creer()
        (self.d / "10-lou/faits.md").write_text("Brieg", encoding="utf-8")
        self.assertEqual(len(noms_dans(self.d)), 1)

    def test_verrous_de_l_instance(self):
        self.creer()
        deny = json.loads((self.d / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
        self.assertIn("mcp__workspace-mcp__send_gmail_message", deny)
        for outil, refuse in (("search_gmail_messages", False), ("send_gmail_message", True)):
            entree = json.dumps({"tool_name": f"mcp__workspace-mcp__{outil}",
                                 "tool_input": {"user_google_email": "lou@exemple.fr"}})
            out = subprocess.run([sys.executable, str(self.d / "scripts/hooks/verrou_gmail.py")], input=entree,
                                 capture_output=True, text=True, env={"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin"}).stdout
            self.assertEqual('"deny"' in out, refuse, outil)

    def test_seulement_les_modules_actifs(self):
        self.creer({**REP, "modules": [], "comptes": None, "priorites": ["projets"]})
        self.assertEqual(sorted(p.stem for p in (self.d / ".claude/commands").iterdir()),
                         ["align", "contribute", "evening-routine", "focus-board",
                          "morning-routine", "okr", "opportunity", "problem", "training", "update-assistant",
                          "weekly-routine"])   # 21/12 : la prospection native   # 19/12 : le tri de la coquille (aligner, envoye, relance, inbox, transmettre natifs ; clean-ordinateur sur demande)   # 10/12 : scan, clean-bureau et infra fondus · update-assistant : pour tous (07/12) · scan : pour tous (25/11) · problem : socle 1.1.0 · contribute : T7 (25/11) · formation : pour tous (18/11) · outils : pour tous (20/11) · objectif, promoter : pour tous (21/11)
        self.assertEqual(sorted(p.stem for p in (self.d / ".claude/agents").iterdir()),
                         ["atout", "concierge", "dix", "facteur", "greffier", "passeur", "plume", "radar", "souffleur"])   # 21/12
        self.assertFalse((self.d / "config/jobs.yml").exists())             # aucune veille d'offres sans recherche (19/12)
        self.assertFalse((self.d / "config/comptes.yml").exists())

    def test_refus_rien_n_est_ecrit(self):
        cas = [({**REP, "modules": ["media"]}, "requiert"),
               ({**REP, "cli": "solo"}, "pas « solo »"),
               ({**REP, "assistant": ""}, "requis")]
        for rep, motif in cas:
            with self.assertRaisesRegex(init.Refus, motif):
                self.creer(rep)
            self.assertFalse(self.d.exists())

    def test_refus_dossier_non_vide_et_dans_le_moteur(self):
        self.d.mkdir()
        (self.d / "a").write_text("x")
        with self.assertRaisesRegex(init.Refus, "pas vide"):
            self.creer()
        self.assertEqual(os.listdir(self.d), ["a"])
        with self.assertRaisesRegex(init.Refus, "dans le moteur"):
            init.verifier_cible(ROOT / "essai")

    def lancer_init(self, env_plus=None):
        env = {k: v for k, v in os.environ.items() if k not in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR")} | (env_plus or {})
        return subprocess.run([sys.executable, str(ROOT / "socle/init.py"), str(self.d), "--reponses", "-"],
                              input=yaml.safe_dump(REP, allow_unicode=True), capture_output=True, text=True, env=env)

    def test_l_installation_prend_sa_premiere_sauvegarde(self):   # séance d'essai du 05/12 : « 99 fichiers » au premier soir
        r = self.lancer_init()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("première sauvegarde faite", r.stdout)
        self.assertNotRegex(r.stdout, r"\d+ fichier")                # jamais un nombre de fichiers dit à l'utilisateur
        log = subprocess.run(["git", "log", "--format=%s"], cwd=self.d, capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(log[0], "solo : l'installation")
        reste = subprocess.run(["git", "status", "--porcelain"], cwd=self.d, capture_output=True, text=True).stdout
        self.assertEqual(reste, "")

    def test_temoin_sans_identite_git_l_installation_passe_quand_meme(self):
        r = self.lancer_init({"HOME": self.t.name, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                              "GIT_AUTHOR_NAME": "", "GIT_COMMITTER_NAME": "", "EMAIL": ""})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("première sauvegarde non faite", r.stdout)
        self.assertIn("instance créée", r.stdout)

    def test_echec_au_milieu_ne_laisse_rien(self):
        with mock.patch.object(init.tracking, "render", side_effect=RuntimeError("panne")):
            with self.assertRaises(RuntimeError):
                self.creer()
        self.assertEqual(os.listdir(self.d.parent), [])

    def test_plan_n_ecrit_rien(self):
        r = subprocess.run([sys.executable, str(ROOT / "socle/init.py"), str(self.d), "--reponses", "/dev/null", "--plan"],
                           capture_output=True, text=True, env={**os.environ})
        self.assertNotEqual(r.returncode, 0)                 # réponses vides : refus, et rien d'écrit
        self.assertFalse(self.d.exists())
        self.assertEqual(init.plan(REP, self.d, date(2026, 11, 8)), init.plan(REP, self.d, date(2026, 11, 8)))   # déterministe
        self.assertFalse(self.d.exists())


if __name__ == "__main__":
    unittest.main()


class BoitesInbox(unittest.TestCase):
    """C-054 (16/12) : `/inbox` sans argument passe toutes les boîtes ; chaque boîte a sa porte à elle."""

    def test_chaque_boite_a_sa_commande(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            init.appliquer(init.plan(REP, d, date(2026, 11, 8)), d)
            c = yaml.safe_load((d / "config/comptes.yml").read_text(encoding="utf-8"))["comptes"]
            self.assertEqual((c["pro"]["commande"], c["perso"]["commande"]), ("/inbox pro", "/inbox --compte perso"))
        texte = (ROOT / ".claude/skills/inbox/SKILL.md").read_text(encoding="utf-8")
        self.assertIn('argument-hint: "[vide = toutes les boîtes]', texte)
        self.assertIn("`pro`, la boîte pro seule", texte)


class Ajouter(unittest.TestCase):
    """`solo init <instance> --ajouter` : un module de plus, sans réinstaller, sans rien écraser, deux fois = une fois."""
    BASE = {**REP, "modules": ["pipeline"], "priorites": ["projets"]}

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(self.BASE, self.d, date(2026, 11, 8)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def ajouter(self, *mods):
        ops, ajoutes, gardes = init.plan_ajout(self.d, list(mods))
        init.appliquer_ajout(ops, self.d)
        return ops, ajoutes, gardes

    def modules(self):
        return (self.d / "config/instance.yml").read_text(encoding="utf-8")

    def test_ajoute_le_menage(self):                    # 19/12 : l'alignement est natif ; le ménage, sur demande
        self.assertFalse((self.d / ".claude/commands/clean-computer.md").exists())
        _, ajoutes, _ = self.ajouter("rangement")          # 21/12 : l'ancien nom du module se lit encore
        self.assertEqual(ajoutes, ["cleanup"])
        self.assertTrue((self.d / ".claude/commands/clean-computer.md").is_symlink())
        self.assertTrue((self.d / ".claude/commands/clean-computer.md").resolve().is_file())   # lien valide vers le moteur
        self.assertTrue((self.d / "config/rangement.yml").is_file())
        self.assertRegex(self.modules(), r"(?m)^modules: .*cleanup")

    def test_idempotent(self):
        self.ajouter("rangement")
        avant = self.modules()
        ops, ajoutes, _ = self.ajouter("rangement")
        self.assertEqual((ops, ajoutes), ([], []))
        self.assertEqual(self.modules(), avant)

    def test_temoin_fichier_de_l_instance_garde(self):  # une commande locale déjà là n'est jamais remplacée
        p = self.d / ".claude/commands/clean-computer.md"
        self.assertFalse(os.path.lexists(p))                # jamais écrire à travers un lien : il mène au moteur (19/12)
        p.write_text("ma version\n", encoding="utf-8")
        _, _, gardes = self.ajouter("rangement")
        self.assertIn(".claude/commands/clean-computer.md", gardes)
        self.assertEqual(p.read_text(encoding="utf-8"), "ma version\n")
        self.assertFalse(p.is_symlink())

    def test_prerequis_manquant_refuse_sans_rien_ecrire(self):
        avant = self.modules()
        with self.assertRaises(init.Refus):
            init.plan_ajout(self.d, ["media"])                  # requiert marketing, inactif
        self.assertEqual(self.modules(), avant)
        self.assertFalse((self.d / "config/veille.yml").exists())

    def test_module_inconnu_et_dossier_non_instance(self):
        with self.assertRaises(init.Refus):
            init.plan_ajout(self.d, ["inconnu"])
        with self.assertRaises(init.Refus):
            init.plan_ajout(Path(self.t.name), ["alignement"])

    def test_le_check_passe_apres_ajout(self):
        self.ajouter("jobs", "alignement")
        e = {k: v for k, v in os.environ.items() if k not in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR")}
        r = subprocess.run([sys.executable, "scripts/ada.py", "check"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.d / ".claude/agents/radar.md").is_symlink())


class CoquilleTriee(unittest.TestCase):
    """19/12/2026 (tri de la coquille, C-075 A) : jobs a rejoint pipeline, famille n'est plus un module, le catalogue
    vient avec la prospection, la veille des offres seulement pour qui cherche. Instance fictive seulement."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"

    def tearDown(self):
        self.t.cleanup()

    def creer(self, **rep):
        init.appliquer(init.plan({**REP, "priorites": ["projets"], **rep}, self.d, date(2026, 12, 19)), self.d)

    def ligne(self):
        return re.search(r"(?m)^modules: (.*)$", (self.d / "config/instance.yml").read_text(encoding="utf-8")).group(1)

    def test_une_instance_d_avant_garde_ses_agents_et_son_dossier_famille(self):
        self.creer(modules=["pipeline"])
        conf = self.d / "config/instance.yml"
        conf.write_text(re.sub(r"(?m)^modules: .*$", "modules: core, messages, pipeline, jobs, famille", conf.read_text(encoding="utf-8")),
                        encoding="utf-8")
        (self.d / "famille/agenda.md").write_text("une note\n", encoding="utf-8")
        import modules
        self.assertEqual(modules.actifs(self.d)[:3], ["core", "messages", "pipeline"])   # lue au nouveau nom
        ops, ajoutes, _ = init.plan_ajout(self.d, [])
        init.appliquer_ajout(ops, self.d)
        mods = [m.strip() for m in self.ligne().split(",")]
        self.assertIn("pipeline", mods)
        self.assertNotIn("jobs", mods)
        self.assertNotIn("famille", mods)
        for a in ("radar", "souffleur", "dix", "atout", "passeur"):
            self.assertTrue((self.d / f".claude/agents/{a}.md").is_symlink(), a)
        self.assertEqual((self.d / "famille/agenda.md").read_text(encoding="utf-8"), "une note\n")   # jamais touché
        self.assertIn("alignement", ajoutes)                                       # les natifs arrivent à la mise à jour

    def test_les_reponses_d_avant_jobs_et_famille_s_installent(self):
        self.creer(modules=["jobs", "famille"])
        self.assertIn("pipeline", self.ligne())
        self.assertTrue((self.d / "famille").is_dir())                              # le dossier reste, pour tous
        self.assertTrue((self.d / ".claude/agents/radar.md").is_symlink())

    def test_famille_reste_privee_sans_module_a_son_nom(self):
        self.creer(modules=["pipeline"])
        (self.d / "famille/agenda.md").write_text("une note\n", encoding="utf-8")
        sys.path.insert(0, str(ROOT / "scripts/hooks"))
        import verrou_fichiers as v
        c = "cat famille/agenda.md"
        self.assertTrue(v.lecture_privee(c, self.d, self.d) or v.decider(c, set(), [], [], self.d), c)
        self.assertIn("famille/", (self.d / ".gitignore").read_text(encoding="utf-8"))   # hors de git, comme avant
        self.assertFalse(v.lecture_privee("cat 00-boussole/cap.md", self.d, self.d)
                         or v.decider("cat 00-boussole/cap.md", set(), [], [], self.d))      # témoin : le reste se lit

    @requis
    def test_une_instance_d_avant_recoit_le_skill_neuf_d_un_module_deja_actif(self):
        self.creer(modules=["pipeline"])
        conf = self.d / "config/instance.yml"                           # une instance née avant le 19/12 :
        conf.write_text(re.sub(r"(?m)^modules: .*$", "modules: core, messages, pipeline, jobs, famille", conf.read_text(encoding="utf-8")),
                        encoding="utf-8")                               # l'ancienne ligne, et pas encore le skill neuf
        lien = self.d / ".claude/skills/prospecting"
        lien.unlink()
        ops, _ = init.plan_maj_reglages(self.d)                          # la mise à jour (/update-assistant)
        self.assertIn((".claude/skills/prospecting"), [o[1] for o in ops if o[0] == "lien"])
        ligne = re.search(r"(?m)^modules: (.*)$", next(o[2] for o in ops if o[1] == "config/instance.yml")).group(1).split(", ")
        self.assertTrue({"pipeline", "portfolio", "alignement", "email"} <= set(ligne), ligne)   # le portfolio par vient_avec
        self.assertFalse({"jobs", "famille"} & set(ligne), ligne)

    @requis
    def test_temoin_la_prospection_native_non_choisie_n_amene_pas_le_portfolio_a_la_mise_a_jour(self):
        """21/12 : posée chez tous, elle est dans la ligne de chacun ; seul celui qui l'a choisie reçoit ce qui vient avec."""
        self.creer(modules=[], comptes=None, recherche="non")
        self.assertEqual(init.plan_maj_reglages(self.d)[0], [])             # une instance neuve n'a rien à refaire
        self.assertEqual(init.plan_ajout(self.d, [])[1], [])

    def test_qui_cherche_des_clients_et_dit_chercher_un_emploi_recoit_le_bon_geste(self):
        self.creer(modules=["pipeline"], recherche="non")
        import modules
        x = next(x for x in modules.etat(self.d, "je veux chercher un emploi")["modules"] if x["module"] == "pipeline")
        self.assertFalse(x["actif"])
        self.assertTrue(x["activer"].endswith("init . --ajouter jobs"))
        y = next(x for x in modules.etat(self.d, "trouver des clients")["modules"] if x["module"] == "pipeline")
        self.assertTrue(y["actif"])                                         # témoin : côté clients, rien à ajouter
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, "scripts/ada.py", "jobs"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("python3 scripts/ada.py init . --ajouter jobs --plan", r.stderr)
        (self.d / "config/jobs.yml").write_text("canaux: []\n", encoding="utf-8")   # témoin : qui cherche, depuis un sous-dossier
        e.pop("SOLO_DONNEES")
        r = subprocess.run([sys.executable, str(self.d / "scripts/ada.py"), "jobs", "--aide"], cwd=self.d / "journal",
                           capture_output=True, text=True, env=e)
        self.assertNotIn("pas de veille des offres", r.stdout + r.stderr)

    def test_qui_cherche_sans_boite_dite_passe_sa_recherche_sans_planter(self):
        """21/12 : la prospection native ne demande plus d'adresse ; une recherche sans boîte collecte zéro alerte, et le dit."""
        self.creer(modules=[], comptes=None, recherche="non")
        init.appliquer_ajout(init.plan_ajout(self.d, ["jobs"])[0], self.d)
        self.assertTrue((self.d / "config/jobs.yml").is_file())
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}
        r = subprocess.run([sys.executable, "scripts/ada.py", "jobs"], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        self.assertIn("radar lit", r.stdout)

    def test_le_catalogue_vient_avec_la_prospection(self):
        self.creer(modules=["pipeline"])
        self.assertIn("portfolio", self.ligne())            # 21/12 : ex-catalogue
        self.assertTrue((self.d / ".claude/agents/vitra.md").is_symlink())
        self.assertTrue((self.d / ".claude/skills/prospecting/SKILL.md").is_file())   # un seul parcours, deux agents

    def test_temoin_sans_prospection_ni_catalogue_ni_veille_des_offres(self):
        self.creer(modules=[], comptes=None, recherche="non")
        self.assertNotIn("catalogue", self.ligne())
        self.assertIn("pipeline", self.ligne())             # 21/12 : native, posée chez tous ; sans cible, elle ne lance rien
        self.assertNotIn("portfolio", self.ligne())
        self.assertFalse((self.d / "config/jobs.yml").exists())
        self.assertTrue((self.d / ".claude/commands/align.md").is_symlink())
        for k in ("sent", "follow-up", "inbox", "handoff", "pitch", "interview"):   # natifs, même sans prospection ; des skills depuis le 21/12
            self.assertTrue((self.d / f".claude/skills/{k}").is_symlink() and (self.d / f".claude/skills/{k}/SKILL.md").is_file(), k)
        self.assertTrue((self.d / "config/relances.yml").is_file())               # ce que /follow-up lit
        self.assertTrue((self.d / "70-organisations").is_dir())
        self.assertFalse((self.d / ".claude/commands/clean-computer.md").exists())

    def test_qui_cherche_des_clients_n_a_pas_la_veille_des_offres_jusqu_a_ce_qu_il_la_demande(self):
        self.creer(modules=["pipeline"], recherche="non")
        self.assertFalse((self.d / "config/jobs.yml").exists())
        ops, ajoutes, _ = init.plan_ajout(self.d, ["jobs"])                       # « je veux chercher un emploi »
        init.appliquer_ajout(ops, self.d)
        self.assertTrue((self.d / "config/jobs.yml").is_file())
        self.assertEqual(init.plan_ajout(self.d, ["jobs"])[:2], ([], []))          # deux fois = une fois
