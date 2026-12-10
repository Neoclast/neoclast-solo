"""Le moteur seul, sur une instance fictive : il ne nomme personne et trouve les données depuis la session."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOMS = re.compile(r"(?i)brieg|willvan|monsant")
# Les seuls noms que le moteur porte : la signature de son créateur et le titulaire des marques.
CONTRATS = [
    (r"TRADEMARK\.md", r"marques\*\* de Brieg Monsant", "titulaire des marques (licence MIT posée le 14/11/2026)"),
    (r"README\.md", r"Créé par Brieg Monsant\.", "signature du créateur (décision du 14/11/2026)"),
]


def fichiers():
    for motif in ("socle/**/*", "scripts/**/*.py", ".claude/**/*.md", "*.md", "*.yml", "schema/*", "templates/*"):
        for f in sorted(ROOT.glob(motif)):
            # produit.yml : la recette de l'atelier, elle ne part pas dans le produit (même exclusion que la garde des
            # noms au commit, produits/noms-exportes.sh) ; ses lignes `tolere:` citent par nécessité ce qu'elles lèvent.
            if (f.is_file() and "__pycache__" not in f.parts and f.suffix in (".py", ".md", ".json", ".yml")
                    and f.relative_to(ROOT).as_posix() != "produit.yml"):
                yield f.relative_to(ROOT).as_posix(), f.read_text(encoding="utf-8")


def mentions(rel, texte):
    for fichier, motif, _ in CONTRATS:
        if re.fullmatch(fichier, rel):
            texte = re.sub(motif, "", texte)
    return [f"{rel}:{texte.count(chr(10), 0, m.start()) + 1} « {m.group()} »" for m in NOMS.finditer(texte)]


class AucunNom(unittest.TestCase):
    def test_le_moteur_ne_nomme_personne(self):
        self.assertEqual([m for rel, t in fichiers() for m in mentions(rel, t)], [])

    def test_temoin(self):
        self.assertTrue(mentions("socle/x.py", 'print("Brieg")'))
        self.assertTrue(mentions("socle/demandes.py", "## Reçu de traitement — réservé à Willvan"))   # plus toléré
        self.assertFalse(mentions("README.md", "Créé par Brieg Monsant."))     # la signature, et elle seule
        self.assertTrue(mentions("README.md", "Brieg relit"))
        self.assertTrue(mentions("socle/x.py", "Créé par Brieg Monsant."))
        self.assertTrue(mentions("schema/venture.yml", "ce_que_willvan_fait: {}"))   # clé renommée le 14/11
        # témoins négatifs : les exceptions retirées (fichier CV, valeur d'etat.json) ne sont plus tolérées
        self.assertTrue(mentions(".claude/agents/atout.md", "`10-x/assets/brieg-monsant-cv-tech.pdf`"))
        self.assertTrue(mentions(".claude/agents/x.md", "preparation_seule_brieg_envoie"))
        self.assertTrue(mentions(".claude/commands/x.md", "`/emails-brieg-perso`"))   # commande renommée /emails-perso


PUBLICS = {"collective", "malt", "linkedin", "indeed", "welcome to the jungle", "free-work", "france travail",
           "station f", "google", "gmail", "qonto", "github", "freelance.com",
           "eleven labs", "elevenlabs", "fal.ai", "remotion"}   # plateformes et outils que le moteur sert (outils, 20/11)
COMMUNS = {"veille", "réussir", "confidentiel"}   # noms de fiche qui sont aussi des mots du moteur (« la veille »)
GARDES = ("tests/test_moteur.py", "tests/test_init.py")   # portent la garde NOMS et ses témoins : le protagoniste y est


def noms_de_l_instance(racine: Path) -> set[str]:
    """Les noms propres d'une instance (champ `nom:` des fiches, assistant, protagoniste), jamais écrits dans le dépôt."""
    import yaml
    noms = set()
    cfg = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
    p = cfg.get("protagoniste") or {}
    noms |= {cfg.get("assistant"), p.get("nom"), f"{p.get('prenom')} {p.get('nom')}"}
    for f in [*racine.glob("70-organisations/*/_fiche.md"), *racine.glob("80-personnes/*.md"),
              *racine.glob("20-ventures/*/_fiche.md")]:
        m = re.search(r"^nom:\s*[\"']?(.+?)[\"']?\s*$", f.read_text(encoding="utf-8"), re.M)
        if not m:
            continue
        nom = m.group(1).strip()
        noms.add(nom)
        if f.parent.name == "80-personnes" and " " in nom:
            noms.add(nom.split()[-1])           # le nom de famille seul ; un prénom seul est trop commun
    return {n for n in noms if n and len(n) >= 4 and n.lower() not in PUBLICS | COMMUNS
            and not n.lower().startswith("neoclast")}   # la marque et ses dépôts : nommables


def fuites(noms: set[str], textes) -> list[str]:
    if not noms:
        return []
    motif = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, noms), key=len, reverse=True)) + r")(?![\w-])",
                       re.I)
    return [f"{rel}:{t.count(chr(10), 0, m.start()) + 1} « {m.group()} »" for rel, t in textes for m in motif.finditer(t)]


def tout_le_depot():
    """Tous les fichiers suivis par git, tests compris, sauf la copie de la méthode (socle_commun/ : elle suit
    la règle de la méthode, qui signe ses décisions du prénom de son créateur ; décision du 12/09/2026, maintenue le 14/11)
    et les fichiers qui portent la signature ou les marques."""
    suivis = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    for rel in suivis:
        if rel.startswith("socle_commun/") or rel in ("LICENSE", "TRADEMARK.md", "uv.lock"):
            continue
        try:
            yield rel, re.sub(r"Créé par Brieg Monsant\.|authors = \[\{name = \"Brieg Monsant\"\}\]", "",
                              (ROOT / rel).read_text(encoding="utf-8"))
        except (UnicodeDecodeError, FileNotFoundError):
            continue


class AucunNomDeLInstance(unittest.TestCase):
    """`SOLO_GARDE=<instance> … unittest` : aucun nom propre de cette instance (organisations, personnes, ventures)
    dans le dépôt. Les noms sont lus dans l'instance, jamais recopiés ici. Sans SOLO_GARDE, le test est sauté."""

    def test_aucune_fuite(self):
        garde = os.environ.get("SOLO_GARDE")
        if not garde:
            self.skipTest("SOLO_GARDE non défini (chemin d'une instance réelle)")
        racine = Path(garde).expanduser()
        noms = noms_de_l_instance(racine)
        import yaml
        cfg = yaml.safe_load((racine / "config/instance.yml").read_text(encoding="utf-8")) or {}
        p = cfg.get("protagoniste") or {}
        temoins = {cfg.get("assistant"), p.get("nom"), f"{p.get('prenom')} {p.get('nom')}"}   # tolérés dans les GARDES
        trouve = fuites(noms, ((r, t) for r, t in tout_le_depot() if r not in GARDES))
        trouve += fuites(noms - temoins, ((r, t) for r, t in tout_le_depot() if r in GARDES))
        self.assertEqual(trouve, [])

    def test_temoin(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "config").mkdir()
            (d / "config/instance.yml").write_text(
                "assistant: Zed\nprotagoniste: {prenom: Lou, nom: Martineau}\n", encoding="utf-8")
            (d / "70-organisations/acme").mkdir(parents=True)
            (d / "70-organisations/acme/_fiche.md").write_text("---\nnom: Acme Conseil\n---\n", encoding="utf-8")
            (d / "70-organisations/malt").mkdir(parents=True)
            (d / "70-organisations/malt/_fiche.md").write_text("---\nnom: Malt\n---\n", encoding="utf-8")
            (d / "80-personnes").mkdir()
            (d / "80-personnes/jeanne-dupontel.md").write_text("---\nnom: \"Jeanne Dupontel\"\n---\n", encoding="utf-8")
            noms = noms_de_l_instance(d)
            self.assertTrue(fuites(noms, [("a.md", "Preuve du 29/10 : Acme Conseil a écrit")]))
            self.assertTrue(fuites(noms, [("a.md", "relancer Dupontel")]))          # le nom de famille seul
            self.assertTrue(fuites(noms, [("a.md", "Martineau relit")]))
            self.assertFalse(fuites(noms, [("a.md", "postuler sur Malt")]))         # plateforme : nommable
            self.assertFalse(fuites(noms, [("a.md", "acmes et martineaux-x")]))     # pas un mot entier


class InstanceFictive(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text(
            "version: 1\nassistant: Ada\nprotagoniste:\n  prenom: Lou\n  nom: Martin\ncli: ada\n", encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def py(self, code, cwd, env=None):
        e = {k: v for k, v in os.environ.items() if k not in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR")} | (env or {})
        return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'socle')!r}); "
                               f"import instance; {code}"], capture_output=True, text=True, cwd=cwd, env=e)

    def test_noms_lus_dans_l_instance(self):
        (self.d / "a/b").mkdir(parents=True)
        for cwd in (self.d, self.d / "a/b"):
            r = self.py("print(instance.racine(), instance.assistant(), instance.prenom(), instance.commande())", cwd)
            self.assertEqual(r.stdout.strip(), f"{self.d} Ada Lou ada")

    def test_recu_au_nom_de_l_assistant(self):  # nouveau reçu : nom de l'instance ; reçu existant : son en-tête gardé
        code = ("import demandes; print(demandes._recu('# Note\\n', 'J', ['x']));"
                "print(demandes._recu('# Note\\n\\n## Reçu de traitement — réservé à Zed\\n\\n- vieux\\n', 'J', ['y']))")
        r = self.py(code, self.d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("## Reçu de traitement — réservé à Ada\n\n- Dernière revue : J\n- x", r.stdout)
        self.assertIn("réservé à Zed\n\n- Dernière revue : J\n- y", r.stdout)
        self.assertNotIn("vieux", r.stdout)
        self.assertEqual(r.stdout.count("Reçu de traitement"), 2)    # témoin : pas de second en-tête ajouté

    def test_variable_prioritaire(self):
        r = self.py("print(instance.prenom())", ROOT, {"SOLO_DONNEES": str(self.d)})
        self.assertEqual(r.stdout.strip(), "Lou")

    def test_temoin_sans_instance_refus(self):  # le moteur seul n'a pas d'instance : il refuse, sans nom par défaut
        self.assertNotEqual(self.py("instance.prenom()", ROOT).returncode, 0)

    def fiche(self, *args, schema_moteur=None):
        code = ("import sys, runpy; sys.path.insert(0, %r); import fiches; " % str(ROOT / "socle")
                + (f"fiches.SCHEMA_MOTEUR = __import__('pathlib').Path({schema_moteur!r}); " if schema_moteur else "")
                + f"sys.exit(fiches.main({list(args)!r}))")
        e = {k: v for k, v in os.environ.items() if k not in ("SOLO_DONNEES", "CLAUDE_PROJECT_DIR")}
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=self.d, env=e)

    def test_fiche_creee_avec_les_schemas_du_moteur(self):  # instance vide : ni schema/ ni migration/schema/
        r = self.fiche("new", "organisation", "slug=acme", "nom=Acme", "categorie=entreprise", "statut=actif",
                       "resume=Une organisation fictive")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("nom: Acme", (self.d / "70-organisations/acme/_fiche.md").read_text(encoding="utf-8"))

    def test_temoin_sans_schema_du_moteur_refus(self):  # même appel, moteur privé de ses schémas : échec
        r = self.fiche("new", "organisation", "slug=acme", "nom=Acme", "categorie=entreprise", "statut=actif",
                       "resume=Une organisation fictive", schema_moteur=str(self.d / "vide"))
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.d / "70-organisations/acme/_fiche.md").exists())

    def test_schema_de_l_instance_prime(self):  # un fichier de l'instance remplace celui du moteur, les autres restent
        (self.d / "schema").mkdir()
        orga = (ROOT / "schema/organisation.yml").read_text(encoding="utf-8").replace("a_qualifier]", "a_qualifier, club]")
        (self.d / "schema/organisation.yml").write_text(orga, encoding="utf-8")
        r = self.fiche("new", "organisation", "slug=asc", "nom=ASC", "categorie=club", "statut=actif", "resume=Un club")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        r = self.py("import fiches; from pathlib import Path; f = fiches.fichiers_schema(Path('.').resolve()); "
                    "print(f['organisation.yml'].parent.name, f['personne.yml'].parent == fiches.SCHEMA_MOTEUR)",
                    self.d)
        self.assertEqual(r.stdout.strip(), "schema True", r.stderr)

    def test_presse_rangee_selon_le_genre(self):  # défaut du 06/11 : dossier « {communiques,dossiers} » créé tel quel
        (self.d / "20-ventures/acme").mkdir(parents=True)
        base = ["new", "presse", "cible=Le Journal, rubrique éco", "venture=[[acme]]", "strategie=medias",
                "auteur=session"]
        for genre, dossier in (("communique", "communiques"), ("pitch", "communiques"), ("dossier", "dossiers")):
            r = self.fiche(*base, f"genre={genre}", f"slug=2026-11-24-acme-{genre}", f"resume=Un {genre}")
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertTrue((self.d / f"60-strategie/presse/{dossier}/2026-11-24-acme-{genre}.md").is_file())
        self.assertEqual(sorted(x.name for x in (self.d / "60-strategie/presse").iterdir()), ["communiques", "dossiers"])

    def test_presse_a_verifier_avant_envoi_modifiable(self):  # défaut du 06/11 : « champ non modifiable »
        (self.d / "20-ventures/acme").mkdir(parents=True)
        self.fiche("new", "presse", "cible=x", "venture=[[acme]]", "strategie=medias", "auteur=session",
                   "genre=communique", "slug=c", "resume=Un communiqué")
        rel = "60-strategie/presse/communiques/c.md"
        r = self.fiche("set", rel, "a_verifier_avant_envoi=site en ligne")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("a_verifier_avant_envoi: site en ligne", (self.d / rel).read_text(encoding="utf-8"))
        self.assertNotEqual(self.fiche("set", rel, "a_verifer=typo").returncode, 0)   # témoin : un champ inconnu reste refusé

    def test_temoin_presse_genre_sans_dossier_refus(self):
        r = self.fiche("new", "presse", "cible=x", "venture=[[acme]]", "strategie=medias", "auteur=session",
                       "genre=tribune", "slug=x", "resume=x")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.d / "60-strategie").exists())

    def test_dossier_du_protagoniste(self):  # déduit du prénom, ou écrit dans l'instance
        self.assertEqual(self.py("print(instance.dossier())", self.d).stdout.strip(), "10-lou")
        y = self.d / "config/instance.yml"
        y.write_text(y.read_text(encoding="utf-8").replace("  nom: Martin\n", "  nom: Martin\n  dossier: 20-moi/\n"),
                     encoding="utf-8")
        self.assertEqual(self.py(f"print(instance.dossier(__import__('pathlib').Path({str(self.d)!r})))", ROOT)
                         .stdout.strip(), "20-moi")

    def test_type_ajoute_par_l_instance_sans_remplacer_le_socle(self):
        (self.d / "schema").mkdir()
        (self.d / "schema/recette.yml").write_text(
            'type: recette\nchemin: "30-recettes/<slug>.md"\nstatut: { valeurs: [essai, adoptee], ouvert: [] }\n'
            'champs:\n  plat: { requis: true }\n', encoding="utf-8")
        r = self.fiche("new", "recette", "slug=tarte", "plat=tarte", "resume=Une tarte")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertTrue((self.d / "30-recettes/tarte.md").is_file())
        self.assertNotEqual(self.fiche("new", "gateau", "slug=x", "resume=x").returncode, 0)   # témoin : type sans schéma

    def test_domaines_de_l_utilisateur_lus_dans_ses_comptes(self):  # plus de domaines de la première instance en dur
        (self.d / "config/comptes.yml").write_text(
            "version: 1\ncomptes:\n  pro:\n    adresse: lou@ada-conseil.fr\n    alias: [contact@ada.fr]\n"
            "\nrobots:\n  - ops@plateforme.fr\n", encoding="utf-8")
        sys.path.insert(0, str(ROOT / "scripts"))
        import tri
        self.assertEqual(tri.domaines_de_l_utilisateur(self.d), {"ada-conseil.fr", "ada.fr"})   # témoin : le robot reste dehors

    def test_verrou_gmail_ferme_sans_comptes(self):
        entree = json.dumps({"tool_name": "mcp__workspace-mcp__search_gmail_messages",
                             "tool_input": {"user_google_email": "lou@exemple.fr"}})
        out = subprocess.run([sys.executable, str(ROOT / "scripts/hooks/verrou_gmail.py")], input=entree,
                             capture_output=True, text=True,
                             env={"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin"}).stdout
        self.assertIn('"deny"', out)


if __name__ == "__main__":
    unittest.main()
