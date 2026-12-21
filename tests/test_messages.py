"""T5 (28/11/2026) : Promoter à l'occasion, Plume pour tous. Le projet nommé à la boussole est reconnu sans fiche ; une
intention ne devient pas une réalisation ; une question remise à plus tard se tait jusque-là et ne revient que si son
occasion attend ; un brouillon local se retrouve le lendemain, et son rappel s'arrête à l'envoi confirmé."""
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
import init  # noqa: E402

ATELIER = {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": "je veux former des équipes"}


class Messages(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        # ni boîte, ni prospection : une instance neuve, Promoter réduit à la réponse d'amorce
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure et j'écris un livre.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)
        (self.d / "vide.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def refus(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 1, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def fichier(self, nom, donnees):
        (self.d / nom).write_text(donnees if isinstance(donnees, str) else yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
        return nom

    def atelier(self):
        self.ok("socle/boussole.py", "--issues", self.fichier("dit.yml", {"issue": "appliquer", "projets": [ATELIER]}), "--quand", "2026-11-30T09:00")

    def pour(self, public, type_, jour="2026-11-30", sujet="atelier"):
        return json.loads(self.ok("socle/promoter.py", "pour", sujet, public, "--type", type_, "--date", jour))

    def action_oral(self, statut="prete"):
        p = self.d / "suivi/etat.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        a = {"id": "ACT-ATELIER-ORAL", "title": "Oral de vendredi", "status": statut, "owner": "Lou", "source": "dit le 30/11",
             "project_id": "atelier", "domain": "projet", "priority": 50, "execution_policy": e["execution_policy"],
             "next_step": "répéter", "review": {"trigger": "prochaine_routine"}, "due": {"text": "vendredi", "date": "2026-12-04"}}
        if statut == "terminee":
            self.fichier("preuve.md", "fait\n")
            a["evidence"] = [{"kind": "decision_humaine", "reference": "preuve.md", "verified_at": "2026-12-03T10:00:00+01:00", "verified_by": e["operator_id"]}]
        e["actions"] = [a]
        p.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")

    # ── l'installation ──
    def test_plume_et_greffier_sont_la_sans_boite_ni_prospection(self):
        self.assertEqual(sorted(p.stem for p in (self.d / ".claude/agents").iterdir()),
                         ["atout", "concierge", "dix", "facteur", "greffier", "passeur", "plume", "radar", "souffleur"])
        self.assertTrue((self.d / "config/lint.yml").is_file())
        self.assertTrue((self.d / "journal/brouillons").is_dir())
        self.assertTrue((self.d / "70-organisations").is_dir())             # le suivi des relances, natif (19/12)
        self.assertTrue((self.d / ".claude/commands/opportunity.md").exists())    # 21/12 : la prospection est native
        self.assertFalse((self.d / "config/jobs.yml").exists())                   # sans recherche dite, aucune veille d'offres

    def test_plume_ne_porte_le_metier_de_personne(self):
        """Décision de l'utilisateur (28/11) : les règles d'une instance vivent dans SON dossier, pas dans le moteur."""
        import re
        plume = (ROOT / ".claude/agents/plume.md").read_text(encoding="utf-8")
        trouve = re.findall(r"(?i)AI Product Builder|BUILD, LEARN|machine à cash|C-level|cockpit|\bMalt\b|Collective|Indeed|WTTJ|OdooBot|Claude Code", plume)
        self.assertEqual(trouve, [])
        self.assertIn("10-<prénom>/plume/regles-propres.md", plume)
        self.assertIn("Ses règles propres priment", plume)
        self.assertIn("Lues par Plume avant chaque message", (self.d / "10-lou/plume/regles-propres.md").read_text(encoding="utf-8"))

    def test_aucune_piece_ne_porte_la_situation_d_une_personne(self):
        """21/12 : un agent posé chez quelqu'un d'autre ne travaille pas avec l'objectif d'argent ni les mots d'un autre."""
        import re
        motif = r"(?i)machine à cash|\d[\d  ]*€ encaissés|mois de trésorerie|sur mes lauriers|BUILD, LEARN"
        self.assertTrue(re.search(motif, "il vise **3 000 € encaissés par mois**"))               # témoin : le motif mord
        for f in sorted(x for x in (ROOT / ".claude").rglob("*.md") if x.is_file()):   # un lien du socle commun : assemblé
            self.assertEqual(re.findall(motif, f.read_text(encoding="utf-8")), [], f.relative_to(ROOT))
        for nom in ("agents/radar.md", "skills/prospecting/recherche-offres.md"):   # posés chez tous depuis le 21/12
            t = (ROOT / ".claude" / nom).read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"Label_\d+|P4\.[ab]|migration/|_archive/20|[Dd]ouble fonctionnement", t), [], nom)

    def test_greffier_ne_porte_le_metier_de_personne(self):
        """Décision de l'utilisateur (28/11, lot 2) : comme Plume, Greffier lit les règles propres de l'instance."""
        import re
        greffier = (ROOT / ".claude/agents/greffier.md").read_text(encoding="utf-8")
        trouve = re.findall(r"(?i)AI Product Builder|décrocher des missions|17/09|14/09|28/10|cadrage|développeur|ingénieur|« disponible »", greffier)
        self.assertEqual(trouve, [])
        self.assertIn("10-<prénom>/plume/regles-propres.md", greffier)
        self.assertIn("elles priment sur les tiennes", greffier)
        self.assertIn("par Greffier avant de nommer une règle", (self.d / "10-lou/plume/regles-propres.md").read_text(encoding="utf-8"))

    # ── le projet nommé est reconnu, ses mots reviennent ──
    def test_le_projet_de_la_boussole_est_un_sujet_sans_fiche(self):
        self.assertIn("sujet inconnu", self.refus("socle/promoter.py", "pour", "atelier", "ami"))   # témoin : avant de le nommer
        self.atelier()
        ecole, ami = self.pour("organisme-formation", "proposition"), self.pour("ami", "nouvelles")
        for r in (ecole, ami):
            self.assertEqual(r["intentions"][0]["texte"], "je veux former des équipes")      # mot pour mot, sans redemander
            self.assertIn("jamais comme une réalisation", r["consigne_intentions"])
        self.assertFalse((self.d / "20-ventures").exists())                                  # aucune fiche préparée à la main
        self.assertEqual([(x["sujet"], x["texte"]) for x in ecole["deja_dit"]],               # l'amorce de l'installation suit
                         [("moi", "J'anime un atelier de reliure et j'écris un livre.")])

    def test_meme_projet_deux_publics_deux_services(self):
        self.atelier()
        ecole, ami = self.pour("organisme-formation", "proposition"), self.pour("ami", "nouvelles")
        self.assertNotEqual(ecole["persona"], ami["persona"])
        self.assertEqual(ecole["a_qui"]["nom"], "École, centre de formation")
        self.assertEqual(ami["a_qui"]["nom"], "Ami, proche")
        self.assertEqual(ecole["questions"][0]["cle"], "apprenants-sauront")                 # une seule, et pas la même
        self.assertEqual(ami["questions"][0]["cle"], "en-mots-simples")
        self.assertEqual(len(ecole["questions"]), 1)
        persona = Path(ecole["persona"]).read_text(encoding="utf-8")
        self.assertIn("ce que les apprenants sauront faire", persona)
        self.assertIn("pas comme un acquis", persona)

    # ── le sens des mots ──
    def brouillon(self, corps, *plus, jour="2026-11-30"):
        return self.jouer("socle/brouillon.py", "ecrire", "--a", "la responsable pédagogique", "--objet", "Proposition d'atelier",
                          "--corps", self.fichier("corps.txt", corps), "--projet", "atelier", "--public", "organisme-formation",
                          "--date", jour, *plus)

    def test_une_intention_guide_mais_ne_devient_pas_une_realisation(self):
        self.atelier()
        r = self.brouillon("Bonjour,\n\nJ'ai formé des équipes à la reliure. Auriez-vous vingt minutes jeudi ?\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("tu as dit vouloir « je veux former des équipes », pas l'avoir fait", r.stdout)
        self.assertEqual(list((self.d / "journal/brouillons").glob("*.md")), [])            # rien n'est écrit
        r = self.brouillon("Bonjour,\n\nJe propose de former vos équipes à la reliure, en deux séances. Auriez-vous vingt minutes jeudi ?\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])                        # l'intention, dite comme une proposition

    def test_j_ai_forme_passe_avec_une_realisation_verifiee_sur_le_bon_projet(self):
        self.atelier()
        faits = self.d / "10-lou/faits.md"
        entete = "# Les faits validés de Lou\n\n| Chiffre | Source | Validé le | Id | Périmètre | Période |\n|---|---|---|---|---|---|\n"
        ligne = "| 3 équipes formées à la reliure | attestation de l'association | 2026-10-02 | equipes-formees | {} | 2026 |\n"
        faits.write_text(entete + ligne.format("livre") + "\n## À confirmer\n", encoding="utf-8")
        texte = "Bonjour,\n\nJ'ai formé des équipes à la reliure cette année.\n"
        self.assertEqual(self.brouillon(texte).returncode, 1)                                # vérifiée, mais sur un AUTRE projet
        faits.write_text(entete + ligne.format("atelier") + "\n## À confirmer\n", encoding="utf-8")
        self.assertEqual(self.brouillon(texte).returncode, 0)                                # le bon projet : la phrase tient

    def test_la_boussole_ne_se_cite_pas_comme_preuve(self):
        self.atelier()
        f = self.fichier("pitch.yml", {"sujet": "atelier", "public": "organisme-formation", "propositions": [
            {"format": "courte", "issue": "appliquer", "apres": "Je forme des équipes à la reliure. [p:00-boussole/cap.md#mon-atelier]"}]})
        self.assertIn("jamais la preuve d'un fait", self.refus("socle/promoter.py", "--issues", f, "--date", "2026-11-30"))

    # ── plus tard, vendredi ──
    def reporter(self, occasion=None):
        q = {"cle": "deja-transmis", "question": "As-tu déjà transmis ce savoir à un groupe ?", "plus_tard": "2026-12-04"}
        if occasion:
            q["occasion"] = occasion
        f = self.fichier("report.yml", {"sujet": "atelier", "public": "organisme-formation", "questions": [
            {"cle": "apprenants-sauront", "question": "…", "reponse": "Relier un carnet seuls, du pliage à la couture."},
            {"cle": "format-propose", "question": "…", "reponse": "Deux séances de trois heures, douze personnes."}, q]})
        self.ok("socle/promoter.py", "--issues", f, "--date", "2026-11-30")

    def test_plus_tard_vendredi_muette_jeudi_rendue_vendredi(self):
        self.atelier()
        self.action_oral()
        self.reporter("ACT-ATELIER-ORAL")
        self.assertEqual(self.pour("organisme-formation", "proposition", "2026-12-03")["questions"], [])     # jeudi : silence
        v = self.pour("organisme-formation", "proposition", "2026-12-04")["questions"]
        self.assertEqual([q["cle"] for q in v], ["deja-transmis"])                                           # vendredi : elle, et elle seule
        self.assertIn("rien à écrire", self.refus("socle/promoter.py", "--issues", self.fichier("vide.yml", {
            "sujet": "atelier", "public": "organisme-formation"}), "--date", "2026-11-30"))

    def test_une_question_reportee_ne_revient_pas_si_l_occasion_est_passee(self):
        self.atelier()
        self.action_oral()
        self.reporter("ACT-ATELIER-ORAL")
        self.action_oral("terminee")                                                                         # l'oral a eu lieu
        self.assertEqual(self.pour("organisme-formation", "proposition", "2026-12-04")["questions"], [])
        self.assertEqual(self.pour("organisme-formation", "proposition", "2026-12-10")["questions"], [])

    def test_temoin_plus_tard_exige_une_date_future(self):
        self.atelier()
        f = self.fichier("r.yml", {"sujet": "atelier", "public": "ami", "questions": [
            {"cle": "pourquoi-toi", "question": "…", "plus_tard": "2026-11-29"}]})
        self.assertIn("plus_tard exige une date future", self.refus("socle/promoter.py", "--issues", f, "--date", "2026-11-30"))

    # ── le brouillon local : retrouvé le lendemain, rappel arrêté à l'envoi ──
    def test_les_deux_suites_du_brouillon_de_lundi(self):
        self.atelier()
        p = self.d / "suivi/etat.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        e["actions"] = [{"id": "ACT-ATELIER-PROPOSITION", "title": "Proposition pour l'école", "status": "prete", "owner": "Lou",
                         "source": "dit le 30/11", "project_id": "atelier", "domain": "projet", "priority": 50,
                         "execution_policy": e["execution_policy"], "next_step": "écrire la proposition",
                         "review": {"trigger": "prochaine_routine"}, "due": {"text": "jeudi", "date": "2026-12-03"}}]
        p.write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
        r = self.brouillon("Bonjour,\n\nJe propose de former vos équipes à la reliure, en deux séances.\n", "--action-id", "ACT-ATELIER-PROPOSITION")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-600:])
        self.assertIn("rappelé chaque matin tant qu'il attend un envoi", r.stdout)

        def matin(jour):
            return self.ok("socle/brief.py", "--date", jour, "--heure", "09:00", "--fixtures", "vide.json")
        mardi = matin("2026-12-01")                                                           # suite 1 : encore à envoyer
        self.assertIn("✍️ BROUILLONS  1 à envoyer : « Proposition d'atelier » pour la responsable pédagogique (écrit hier)", mardi)
        self.assertIn("Proposition pour l'école — échéance jeudi 3/12 (J-2)", mardi)
        fichier = next((self.d / "journal/brouillons").glob("*.md")).relative_to(self.d)
        self.assertIn("Je propose de former vos équipes", (self.d / fichier).read_text(encoding="utf-8"))   # retrouvé, tel quel
        sortie = self.ok("socle/brouillon.py", "envoye", str(fichier), "--date", "2026-12-01")              # suite 2 : envoi confirmé
        self.assertIn("action ACT-ATELIER-PROPOSITION terminée", sortie)
        mercredi = matin("2026-12-02")
        self.assertNotIn("BROUILLONS", mercredi)
        self.assertNotIn("Proposition", mercredi)
        self.assertIn("déjà envoye", self.refus("socle/brouillon.py", "envoye", str(fichier), "--date", "2026-12-02"))
        self.assertEqual(self.ok("scripts/ada.py", "check").count("⛔"), 0)                                 # le suivi reste sain

    def test_reecrire_remplace_et_retirer_arrete_le_rappel(self):
        self.atelier()
        self.assertEqual(self.brouillon("Bonjour,\n\nJe propose un atelier chaque jour.\n").returncode, 0)
        self.assertEqual(self.brouillon("Bonjour,\n\nJe propose un atelier.\n", jour="2026-12-01").returncode, 0)   # corrigé le lendemain
        fichiers = list((self.d / "journal/brouillons").glob("*.md"))
        self.assertEqual(len(fichiers), 1)                                                   # une seule version attend
        texte = fichiers[0].read_text(encoding="utf-8")
        self.assertIn("Je propose un atelier.", texte)
        self.assertNotIn("chaque jour", texte)
        self.assertIn("cree: '2026-11-30'", texte)                                           # son âge reste celui du premier jet
        self.ok("socle/brouillon.py", "retirer", str(fichiers[0].relative_to(self.d)), "--date", "2026-12-01")
        self.assertNotIn("BROUILLONS", self.ok("socle/brief.py", "--date", "2026-12-02", "--fixtures", "vide.json"))

    # ── vendredi : l'oral, selon sa propre consigne ──
    def test_l_oral_recoit_sa_consigne_et_les_mots_deja_donnes(self):
        self.atelier()
        consigne = "Cinq minutes, sans notes, devant trois personnes du jury : pourquoi cet atelier."
        r = json.loads(self.ok("socle/promoter.py", "pour", "atelier", "organisme-formation", "--type", "oral",
                               "--occasion", consigne, "--date", "2026-12-04"))
        self.assertEqual(r["occasion"]["texte"], consigne)                                    # sa consigne, mot pour mot
        self.assertEqual(r["a_qui"]["durees"]["courte"], "30 secondes, deux phrases")
        self.assertEqual(r["intentions"][0]["texte"], "je veux former des équipes")


if __name__ == "__main__":
    unittest.main()
