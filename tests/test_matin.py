"""Le premier matin (28/11/2026) : `/morning-routine` tient debout pour qui n'a ni boîte mail, ni prospection, ni rien de planifié.

Deux échecs rejoués sur des instances neuves avant le correctif : zéro boîte → `config/comptes.yml` introuvable ; une
seule boîte pro → `KeyError: 'perso'`. Et, avec des sources simulées, un auteur sans prospection lisait « /inbox
d'abord », « sortant » et « passe perso jamais ». Ces tests lisent les MOTS affichés, pas seulement le code de retour.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402

JOUR = "2026-11-30"                      # un lundi
BASE = {"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire mon livre"}
PRO = {"pro": "lou@exemple.fr"}
DEUX = {"pro": "lou@exemple.fr", "perso": "lou.m@exemple.fr"}
# Ce qu'une personne sans boîte ni prospection ne doit jamais lire le matin.
MOTS_DES_AUTRES = re.compile(r"(?i)sortant|/inbox|prospection|bo[iî]te|relance|perso\b|famille")

# L'écran d'avant le 28/11 pour deux boîtes et la prospection, relevé sur l'ancien code : il ne doit pas bouger.
TEMOIN = """☀️ MATIN — lundi 30 novembre 2026
📅 AGENDA      pro : 10:00 Point atelier · famille : rien (lu à HH:MM)
🎯 PRIORITÉS   à choisir parmi 3 candidates (session)
🔐 ALERTES     pro : aucune règle d'alerte · perso : aucune règle d'alerte
🔁 RELANCES    0 dues · 0 à J+3
⏳ EN ATTENTE  0 revues dues · 0 liaisons ouvertes · suivi OK
📬 BOÎTES      ⭐ 0 · brouillons prêts 0 · passe pro jamais · passe perso jamais · propreté ❌ · 🧬 0
🧭 ROUTINES    /inbox pro (passe de la boîte pro (dernière : jamais)) · /inbox --compte perso (passe de la boîte perso (dernière : jamais)) · sortant (le sortant du jour (dernier : jamais)) — dues aujourd'hui, à proposer dans la liste de fin
🤝 SORTANT     ? j sans sortant (dernier : jamais)
💡 Reco : /inbox d'abord (dernière passe pro : jamais), puis la priorité 1

Candidates :
  2 · SORTANT · le sortant du jour (dernier : jamais)
  routine · BOITE-PRO · passe de la boîte pro (dernière : jamais)
  routine · BOITE-PERSO · passe de la boîte perso (dernière : jamais)
"""


class PremierMatin(unittest.TestCase):
    maxDiff = None
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"

    def tearDown(self):
        self.t.cleanup()

    def creer(self, modules=(), comptes=None, priorites=("projets",), **extra):
        rep = {**BASE, "modules": list(modules), "priorites": list(priorites), **extra}
        if comptes:
            rep["comptes"] = comptes
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 30)), self.d)

    def jouer(self, *args):
        # HOME jetable : aucun jeton Google n'est lu, donc aucun appel réseau (une boîte déclarée rend « jeton absent »).
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR" and not k.startswith("GOOGLE_OAUTH")} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name, "SOLO_ACCUEIL": "non"}   # l'écran habituel (l'accueil : test_brief_accueil)
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def brancher(self, *adresses):
        """Un jeton (illisible) par boîte : la boîte compte comme branchée (F12) ; sa lecture tombe en repli, sans réseau."""
        d = Path(self.t.name) / ".google_workspace_mcp/credentials"
        d.mkdir(parents=True, exist_ok=True)
        for a in adresses:
            (d / f"{a}.json").write_text("{}", encoding="utf-8")

    def brief(self, *args, sources=None):
        if sources is not None:
            (self.d / "fx.json").write_text(json.dumps(sources), encoding="utf-8")
            args = (*args, "--fixtures", "fx.json")
        r = self.jouer("socle/brief.py", "--date", JOUR, *args)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-900:])
        return r.stdout

    def fini(self):
        r = self.jouer("scripts/done.py", "matin", "--date", JOUR)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])
        return r.stdout

    # ── zéro boîte ──
    def test_zero_boite_rien_de_planifie(self):
        self.creer()
        ecran = self.brief()                                  # sources réelles : c'est ce chemin qui plantait
        self.assertIn("🎯 PRIORITÉS   rien n'est planifié pour aujourd'hui", ecran)
        self.assertIn("💡 Reco : dis-moi ce qui compte pour toi", ecran)
        self.assertNotIn("candidates", ecran.lower())
        self.assertIsNone(MOTS_DES_AUTRES.search(ecran), ecran)
        self.assertIn("✅ matin fini", self.fini())           # rien à choisir : le matin se ferme quand même

    def test_zero_boite_sources_simulees_memes_mots(self):
        self.creer()
        self.assertIsNone(MOTS_DES_AUTRES.search(self.brief(sources={})))

    def test_zero_boite_avec_une_chose_notee_la_veille(self):
        self.creer()
        (self.d / "journal/soir").mkdir(parents=True, exist_ok=True)
        (self.d / "journal/soir/2026-11-27.md").write_text(       # vendredi : vaut pour le lundi
            "---\ntype: soir\ndemain: reprendre le chapitre 3\n---\n", encoding="utf-8")
        ecran = self.brief()
        self.assertIn("DEMAIN · reprendre le chapitre 3", ecran)
        self.assertIn("💡 Reco : commencer par « reprendre le chapitre 3 »", ecran)          # la reco nomme l'action
        self.assertNotIn("ALERTES", ecran)                                        # rien à surveiller : pas de ligne
        self.assertIsNone(MOTS_DES_AUTRES.search(ecran), ecran)
        self.assertIn("1. reprendre le chapitre 3", self.brief("--priorites", "DEMAIN"))
        self.assertIn("✅ matin fini", self.fini())

    # ── une boîte ──
    def test_une_boite_pro(self):
        self.creer(modules=["email"], comptes=PRO)
        ecran = self.brief()                                  # sources réelles : `KeyError: 'perso'` avant le 28/11
        self.assertIn("pro (repli) pas encore branchée (lou@exemple.fr) — dis « branche ma boîte »", ecran)
        self.assertNotIn("BOITE-PRO", ecran)                  # F12 (02/12) : pas de passe proposée d'une boîte non branchée
        self.assertNotIn("Reco : /inbox", ecran)
        self.brancher("lou@exemple.fr")
        ecran = self.brief()
        self.assertIn("📬 BOÎTES      ⭐ 0 · brouillons prêts 0 · passe pro jamais · propreté ❌", ecran)
        self.assertIn("à choisir parmi 1 candidate (session)", ecran)
        self.assertIn("💡 Reco : /inbox d'abord (dernière passe pro : jamais)", ecran)
        for mot in ("perso", "famille", "sortant", "SORTANT", "RELANCES"):
            self.assertNotIn(mot, ecran)
        self.assertIn("routine · BOITE-PRO", ecran)
        self.brief("--priorites", "BOITE-PRO")
        self.assertIn("✅ matin fini", self.fini())

    def test_connexion_perdue_n_est_pas_un_premier_branchement(self):
        """02/12 : clés déjà posées, jeton perdu → reconnecter ; jamais renvoyer vers la création d'une clé Google."""
        self.creer(modules=["email"], comptes=PRO)
        (self.d / ".env.local").write_text("GOOGLE_OAUTH_CLIENT_ID=x\nGOOGLE_OAUTH_CLIENT_SECRET=y\n", encoding="utf-8")
        (self.d / ".env.local").chmod(0o600)
        ecran = self.brief()
        self.assertIn("pro (repli) jeton absent (lou@exemple.fr) — connexion à refaire (§ Courrier, pas 3)", ecran)
        self.assertNotIn("branche ma boîte", ecran)

    def test_une_boite_perso_seule(self):
        self.creer(modules=["email"], comptes={"perso": "lou.m@exemple.fr"})
        ecran = self.brief()
        self.assertIn("famille (repli) pas encore branchée", ecran)
        self.assertNotIn("Reco : /inbox", ecran)              # F12
        self.brancher("lou.m@exemple.fr")
        self.assertIn("💡 Reco : /inbox --compte perso d'abord", self.brief())
        self.assertNotIn("passe pro", ecran)

    def test_recherche_d_emploi_sans_sortant(self):
        """F15 (02/12, répétition du kit) : la prospection, prérequis de la recherche d'emploi, ne pousse plus le sortant."""
        self.creer(modules=["pipeline", "jobs"], comptes=PRO, recherche="CDI")   # 19/12 : la réponse 5, pas le module
        ecran = self.brief()
        self.assertNotIn("SORTANT", ecran)                    # ni la routine, ni la ligne d'état
        self.assertNotIn("sortant", ecran.lower())

    def test_temoin_recherche_avec_sortant_choisi(self):
        self.creer(modules=["pipeline", "jobs"], comptes=PRO, priorites=("projets", "sortant"), recherche="CDI")
        self.assertIn("SORTANT", self.brief())

    # ── deux boîtes ──
    def test_deux_boites_sans_prospection(self):
        self.creer(modules=["email"], comptes=DEUX)
        self.brancher(*DEUX.values())
        ecran = self.brief()
        self.assertIn("passe pro jamais · passe perso jamais", ecran)
        self.assertNotIn("sortant", ecran.lower())            # le sortant n'existe qu'avec la prospection
        self.brief("--priorites", "BOITE-PRO,BOITE-PERSO")
        self.assertIn("✅ matin fini", self.fini())

    def test_temoin_deux_boites_et_prospection_ecran_inchange(self):
        self.creer(modules=["email", "pipeline"], comptes=DEUX, priorites=("projets", "sortant"))
        self.brancher(*DEUX.values())
        sources = {"agenda": {"pro": [{"debut": "2026-11-30 10:00", "titre": "Point atelier"}], "famille": [], "feries": []},
                   "gmail": {"pro": [], "perso": []}, "erreurs": {}}
        ecran = re.sub(r"lu à \d\d:\d\d", "lu à HH:MM", self.brief(sources=sources))
        self.assertEqual(ecran, TEMOIN)

    def test_une_boite_manquante_bloque_toujours_la_fin(self):
        """Témoin : la fin vérifiée refuse encore un brief où une boîte suivie n'est ni lue ni en repli."""
        self.creer(modules=["email"], comptes=DEUX)
        self.brancher(*DEUX.values())
        self.brief()
        vue = self.d / "_vues/brief-du-jour.md"
        texte = vue.read_text(encoding="utf-8")
        fm = texte.split("---\n")[1]
        import yaml
        data = yaml.safe_load(fm)
        del data["alertes"]["gmail"]["perso"]
        vue.write_text("---\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=200) + "---\n", encoding="utf-8")
        self.brief("--priorites", "BOITE-PRO,BOITE-PERSO")
        r = self.jouer("scripts/done.py", "matin", "--date", JOUR)
        self.assertEqual(r.returncode, 1)
        self.assertIn("chaque boîte suivie doit être lue ou en repli (perso, pro)", r.stdout)


if __name__ == "__main__":
    unittest.main()
