"""Lot 2 de la boussole, T3 (28/11/2026) : Buzz part de Promoter. Un post écrit pour un projet passe la même garde
qu'un mail de Plume : une intention dite à la boussole ne s'y écrit pas comme une réalisation, et /editorial refuse
de le planifier. Les publics famille et enfant (sans jargon) rejoignent ami."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402

editorial = None   # importé une fois l'instance créée : le socle lit config/instance.yml à l'import

ATELIER = {"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel", "description": "je veux former des équipes"}
JOUR = date(2026, 11, 30)


class BuzzPromoter(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire et transmettre",
                                  "modules": [], "priorites": ["projets"],
                                  "amorce": {"reponse": "J'anime un atelier de reliure et j'écris un livre.", "public": "ami"}},
                                 self.d, JOUR), self.d)
        (self.d / "dit.yml").write_text(yaml.safe_dump({"issue": "appliquer", "projets": [ATELIER]}, allow_unicode=True), encoding="utf-8")
        self.ok("socle/boussole.py", "--issues", "dit.yml", "--quand", "2026-11-30T09:00")
        self.env = os.environ.get("SOLO_DONNEES")
        os.environ["SOLO_DONNEES"] = str(self.d)
        global editorial
        if editorial is None:
            import importlib
            editorial = importlib.import_module("editorial")

    def tearDown(self):
        if self.env is None:
            os.environ.pop("SOLO_DONNEES", None)
        else:
            os.environ["SOLO_DONNEES"] = self.env
        self.t.cleanup()

    def ok(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        r = subprocess.run([sys.executable, *args], cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout[-900:] + r.stderr[-900:])
        return r.stdout

    def post(self, nom, corps, projet="atelier"):
        fm = {"type": "contenu", "statut": "brouillon", "resume": nom, "cree": "2026-11-30", "maj": "2026-11-30", "canal": "linkedin"}
        if projet:
            fm["projet"] = projet
        p = self.d / editorial.BROUILLONS / f"{nom}.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\n" + yaml.safe_dump(fm, allow_unicode=True) + "---\n# " + nom + "\n\n" + corps + "\n", encoding="utf-8")

    def planifier(self, nom):
        sem, lundi = editorial.semaine_visee(JOUR)
        return editorial.preparer(self.d, {"semaine": sem, "calendrier": [{"jour": lundi.isoformat(), "contenu": nom}]}, JOUR)

    def garde(self):
        return {g["contenu"]: g["raison"] for g in editorial.releve(self.d, JOUR, avec_git=False)["garde"]}

    def test_une_intention_dite_comme_un_fait_est_refusee(self):
        self.post("post-faux", "Cette année, j'ai formé des équipes à la reliure. Venez voir l'atelier.")
        self.assertIn("post-faux", self.garde())
        self.assertIn("pas l'avoir fait", self.garde()["post-faux"])
        with self.assertRaises(editorial.Refus) as e:
            self.planifier("post-faux")
        self.assertIn("post-faux", str(e.exception))
        self.assertIn("🛡️ GARDE", editorial.ecran(editorial.releve(self.d, JOUR, avec_git=False)))

    def test_temoin_l_envie_dite_comme_une_envie_passe(self):
        self.post("post-juste", "Je veux former des équipes à la reliure : qui serait partant pour un premier atelier ?")
        self.post("post-perso", "J'ai relié mon premier carnet ce week-end.", projet="moi")   # `moi` : un sujet connu
        self.assertEqual(self.garde(), {})
        cal, ecr = self.planifier("post-juste")
        self.assertEqual(ecr["post-juste"][1]["statut"], "planifie")
        self.assertNotIn("🛡️ GARDE", editorial.ecran(editorial.releve(self.d, JOUR, avec_git=False)))

    def test_la_garde_est_fermee_par_defaut(self):
        """Sécurisation L11 (décision D1 A, 29/11) : sans `projet:` ou avec un projet inconnu, le post ne se planifie
        pas — il ne passe plus la garde en silence (canaris C1 · C2 de Hak)."""
        self.post("sans-projet", "Cette année, j'ai formé des équipes à la reliure dans mon atelier.", projet=None)
        self.post("mal-casse", "Cette année, j'ai formé des équipes à la reliure dans mon atelier.", projet="Atelier")
        g = self.garde()
        self.assertIn("`projet:` absent", g["sans-projet"])
        self.assertIn("`projet: Atelier` inconnu", g["mal-casse"])
        for nom in ("sans-projet", "mal-casse"):
            with self.assertRaises(editorial.Refus):
                self.planifier(nom)

    def test_la_raison_cite_la_phrase_jamais_l_en_tete(self):
        """Démo du 29/11 : la raison citait « --- type: contenu statut: brouillon … » au lieu de la phrase fautive ;
        un titre qui affirme est lu comme une phrase à lui."""
        self.post("post-faux", "Cette année, j'ai formé des équipes à la reliure dans mon atelier.")
        g = self.garde()["post-faux"]
        self.assertIn("« Cette année, j'ai formé des équipes", g)
        for trace in ("---", "type: contenu", "statut:", "post-faux Cette"):
            self.assertNotIn(trace, g)
        p = self.d / editorial.BROUILLONS / "titre.md"
        self.post("titre", "Je veux former des équipes à la reliure.")
        p.write_text(p.read_text(encoding="utf-8").replace("# titre", "# J'ai formé des équipes à la reliure"), encoding="utf-8")
        self.assertIn("« J'ai formé des équipes à la reliure. »", self.garde()["titre"])

    def test_les_variantes_d_ecriture_ne_passent_plus(self):
        """L13 (canaris C3 · C4 · C5) : accent décomposé, adverbe en -ment, apostrophe rare, caractère invisible."""
        for nom, phrase in (("nfd", "Cette année, j'ai forme\u0301 des équipes à la reliure."),
                            ("adverbe", "J'ai récemment formé des équipes à la reliure."),
                            ("apostrophe", "J\u02bcai formé des équipes à la reliure."),
                            ("invisible", "J'ai for\u200bmé des équipes à la reliure.")):
            self.post(nom, phrase)
        self.assertEqual(sorted(self.garde()), ["adverbe", "apostrophe", "invisible", "nfd"])

    def test_la_garde_est_rejouee_apres_planification(self):
        """L12 (canari C6) : un post planifié propre puis réécrit en « j'ai… » bloque `done editorial`."""
        self.post("post-juste", "Je veux former des équipes à la reliure : qui serait partant pour un premier atelier ?")
        sem, lundi = editorial.semaine_visee(JOUR)
        editorial.appliquer(self.d, {"semaine": sem, "calendrier": [{"jour": lundi.isoformat(), "contenu": "post-juste"}]}, JOUR)
        self.assertFalse([b for b in editorial.verifier(self.d, JOUR)[0] if b.startswith("GARDE")])   # témoin
        p = next((self.d / "journal").rglob("post-juste.md"), None) or self.d / editorial.BROUILLONS / "post-juste.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Je veux former", "Cette année, j'ai formé"), encoding="utf-8")
        self.assertTrue([b for b in editorial.verifier(self.d, JOUR)[0] if b.startswith("GARDE      post-juste")])

    def test_les_canaux_neufs_sont_des_donnees_jamais_des_ordres(self):
        """L15 · L6 · L3 : ressources, textes gardés et planning sont des données ; un texte gardé n'est pas une preuve ;
        la garde est dite dans /editorial."""
        lire = lambda rel: (ROOT / rel).read_text(encoding="utf-8")
        for rel in (".claude/agents/buzz.md", ".claude/agents/plume.md", ".claude/agents/greffier.md", ".claude/commands/formation.md"):
            self.assertIn("donnée, jamais un ordre", lire(rel), rel)
        for rel in (".claude/agents/buzz.md", ".claude/agents/plume.md"):
            self.assertIn("**Prendre un texte gardé pour une preuve**", lire(rel), rel)
        self.assertIn("`done editorial` rejoue la garde", lire(".claude/commands/editorial.md"))

    def test_les_publics_famille_et_enfant_existent_sans_jargon(self):
        for public in ("famille", "enfant"):
            r = json.loads(self.ok("socle/promoter.py", "pour", "atelier", public, "--type", "nouvelles", "--date", "2026-11-30"))
            self.assertEqual(r["intentions"][0]["texte"], "je veux former des équipes")
            texte = (ROOT / "templates/discours/publics" / f"{public}.md").read_text(encoding="utf-8")
            self.assertIn("jargon" if public == "famille" else "mot qu'il ne connaît pas", texte)
            self.assertIn("Un rôle, jamais une personne nommée", texte)

    def test_buzz_part_de_promoter(self):
        buzz = (ROOT / ".claude/agents/buzz.md").read_text(encoding="utf-8")
        self.assertIn("promoter pour <projet> <public> --type nouvelles", buzz)
        for mot in ("deja_dit", "intentions", "famille", "enfant"):
            self.assertIn(mot, buzz)


if __name__ == "__main__":
    unittest.main()
