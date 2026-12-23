"""La page du canevas (séance d'essai 4, 05/12/2026 : « c'est beaucoup mieux de l'avoir en visuel dans son
navigateur ») : le canevas d'une proposition de valeur se garde dans l'instance, se montre case par case à l'écran, et
s'écrit en page — en lien privé quand l'outil de pages existe (séance 6), en fichier local sinon ; aucun service
extérieur obligatoire, aucune donnée lue comme du HTML.
Témoins : un canevas refusé n'écrit rien ; un texte piégé reste du texte ; une instance sans canevas a quand même
l'exemple, et ses projets « attendent leur tour »."""
import contextlib
import io
import os
import re
import sys
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import canevas  # noqa: E402
import formation  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 12, 5)
CAP = {"projets": [{"id": "seances", "nom": "Mes séances", "contexte": "personnel", "description": "préparer mes séances"},
                   {"id": "emploi", "nom": "Trouver un emploi", "contexte": "professionnel", "description": "un CDI"}]}
DIT = {"projet": "seances", "nom": "Création de séances",
       "cases": {"apporte": ["Création de séances pour mes élèves"],
                 "pour_qui": [{"texte": "Mes élèves", "detail": "surtout des débutants"}],
                 "lien": [{"texte": "Un rendez-vous fixe chaque semaine", "origine": "proposition"}],
                 "par_ou": [{"texte": "La salle", "origine": "accepte"}]},
       "sans_objet": ["avec_qui"], "a_creuser": ["Les parents"]}
SKILL = (ROOT / ".claude/skills/canevas/SKILL.md").read_text(encoding="utf-8")
LIEN_OKR = 'if (!ADRESSE_OKR.test(adr || "")) return null;\n  const a = el("a", "", texte); a.href = adr;'


def sans_lien_okr(html: str) -> str:
    """C-031, C-035 : le seul lien de la page, une navigation vers la page de l'OKR ou de sa stratégie (jamais une
    ressource chargée), posé par UNE fonction gardée par une adresse fermée : la page locale `okr-<slug>.html` ou
    `strategie-<slug>.html`, ou le lien privé https gardé. Tout autre href reste interdit."""
    assert html.count("a.href") == 1 and LIEN_OKR in html, "le lien de l'OKR n'est plus gardé par ADRESSE_OKR"
    return html.replace(LIEN_OKR, "")


class Instance(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": [], "priorites": [], "cap": CAP}, self.d, J), self.d)
        self.env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.t.cleanup()

    def cli(self, *args, dit=None) -> tuple[int, str]:
        if dit is not None:
            (Path(self.t.name) / "dit.yml").write_text(yaml.safe_dump(dit, allow_unicode=True), encoding="utf-8")
            args = (*args, "--dit", str(Path(self.t.name) / "dit.yml"))
        s = io.StringIO()
        with contextlib.redirect_stdout(s), contextlib.redirect_stderr(io.StringIO()):
            code = canevas.main([*args, "--racine", str(self.d), "--date", J.isoformat()])
        return code, s.getvalue()


class Poser(Instance):
    def test_la_reference_garde_sa_dimension(self):
        """C-080 A : 📌 la référence d'un projet qui est aussi un produit, sans perdre ◆."""
        self.assertEqual(self.cli("poser", "offre", dit={**DIT, "dimension": "produit", "reference": "oui"})[0], 0)
        self.assertEqual(self.cli("poser", "atelier", dit={**DIT, "dimension": "strategie"})[0], 0)
        c = {x["id"]: x for x in canevas.donnees(self.d, J)["canevas"]}
        self.assertEqual((c["offre"]["dimension"], c["offre"]["reference"], c["offre"]["icone"]), ("produit", True, "📌 ◆"))
        self.assertFalse(c["atelier"]["reference"])                                       # témoin : sans le champ
        ids = [x["id"] for x in canevas.poses(self.d) if x["projet"] == "seances"]
        self.assertEqual(ids[0], "offre")                                                 # en tête de ses canevas
        code, _ = self.cli("poser", "autre", dit={**DIT, "dimension": "reference"})
        self.assertNotEqual(code, 0)                                                      # une seule référence par projet
        code, _ = self.cli("poser", "double", dit={**DIT, "dimension": "reference", "reference": "oui"})
        self.assertNotEqual(code, 0)                                                      # le champ ne double pas la dimension

    def test_le_canevas_se_garde_et_ses_trous_se_comptent(self):
        code, sortie = self.cli("poser", "seances-eleves", dit=DIT)
        self.assertEqual(code, 0, sortie)
        c = yaml.safe_load((self.d / "canevas/seances-eleves.yml").read_text(encoding="utf-8"))
        self.assertEqual((c["projet"], c["nom"], c["maj"]), ("seances", "Création de séances", "2026-12-05"))
        self.assertEqual(c["cases"]["lien"], [{"texte": "Un rendez-vous fixe chaque semaine", "origine": "proposition"}])
        self.assertIn("4 trou(s) : fais, appui, coute, rapporte", sortie)          # « avec_qui » est sans objet : pas un trou
        self.assertIn("canevas page --ouvrir", sortie)
        self.assertIn("seances-eleves · « Création de séances » · projet seances · 4 trou(s)", self.cli()[1])

    def test_temoin_un_canevas_refuse_n_ecrit_rien(self):
        for nom, brut, mot in (("seances-eleves", {**DIT, "projet": "inconnu"}, "jamais le seul projet accepté par défaut"),
                               ("seances-eleves", {**DIT, "projet": "x", "hors_boussole": "ailleurs"}, "`hors_boussole`"),
                               ("seances-eleves", {**DIT, "cases": {"clients": ["x"]}}, "clés inconnues"),
                               ("seances-eleves", {**DIT, "cases": {"apporte": ["ligne 1\nligne 2"]}}, "une ligne"),
                               ("seances-eleves", {**DIT, "cases": {"apporte": [{"texte": "x", "origine": "sienne"}]}}, "origine"),
                               ("Séances", DIT, "nom court"), ("exemple", DIT, "réservé")):
            with self.subTest(mot=mot):
                code, sortie = self.cli("poser", nom, dit=brut)
                self.assertEqual(code, 2)
                self.assertIn("⛔ rien n'est écrit", sortie)
                self.assertIn(mot, sortie)
                self.assertFalse((self.d / "00-boussole/canevas").exists() or (self.d / "canevas").exists())


class Maison(Instance):
    """C-056, C-041 point 2 : la maison des canevas hors de la boussole, et le déménagement sans geste."""

    def test_un_canevas_hors_boussole_se_pose_sans_que_la_boussole_grossisse(self):
        cap = (self.d / "00-boussole/cap.md").read_text(encoding="utf-8") if (self.d / "00-boussole/cap.md").is_file() else None
        for hors in ("assistant", "savoir"):
            code, sortie = self.cli("poser", f"outil-{hors}", dit={**DIT, "projet": f"mon-{hors}", "hors_boussole": hors})
            self.assertEqual(code, 0, sortie)
            c = yaml.safe_load((self.d / f"canevas/outil-{hors}.yml").read_text(encoding="utf-8"))
            self.assertEqual((c["projet"], c["hors_boussole"]), (f"mon-{hors}", hors))
        self.assertEqual(cap, (self.d / "00-boussole/cap.md").read_text(encoding="utf-8") if cap is not None else None)
        code, sortie = self.cli("poser", "outil-x", dit={**DIT, "projet": "mon-assistant"})       # témoin : sans le dire, refusé
        self.assertEqual(code, 2)
        self.assertIn("A un projet du focus", sortie)

    def test_l_ancien_dossier_est_lu_puis_demenage_au_premier_geste(self):
        vieux = self.d / "00-boussole/canevas"
        vieux.mkdir(parents=True)
        (vieux / "ancien.yml").write_text(yaml.safe_dump({**DIT, "type": "canevas", "maj": "2026-12-01"}, allow_unicode=True), encoding="utf-8")
        (vieux / "double.yml").write_text(yaml.safe_dump({**DIT, "nom": "L'ancien double"}, allow_unicode=True), encoding="utf-8")
        (self.d / "canevas").mkdir()
        (self.d / "canevas/double.yml").write_text(yaml.safe_dump({**DIT, "nom": "Le nouveau double"}, allow_unicode=True), encoding="utf-8")
        self.assertEqual({c["id"]: c["nom"] for c in canevas.poses(self.d)},
                         {"ancien": "Création de séances", "double": "Le nouveau double"})      # lu avant tout geste
        code, sortie = self.cli("poser", "seances-eleves", dit=DIT)
        self.assertEqual(code, 0, sortie)
        self.assertTrue((self.d / "canevas/ancien.yml").is_file())
        self.assertFalse((vieux / "ancien.yml").exists())
        self.assertIn("00-boussole/canevas/double.yml : le même nom existe déjà", sortie)
        self.assertTrue((vieux / "double.yml").is_file())                                    # jamais écrasé
        self.assertIn("Le nouveau double", (self.d / "canevas/double.yml").read_text(encoding="utf-8"))


class Branches(Instance):
    """C-049 : la branche et la boussole de chaque canevas, dans les données de la page."""

    def test_chaque_canevas_dit_sa_branche_et_s_il_est_dans_la_boussole(self):
        import boussole
        from datetime import datetime
        boussole.appliquer(self.d, {"issue": "appliquer", "projets": [{"id": "seances", "branche": "pro"},
                                                                       {"id": "emploi", "boussole": "non"}]}, datetime(2026, 12, 5, 9))
        self.cli("poser", "seances-eleves", dit=DIT)
        self.cli("poser", "outil", dit={**DIT, "projet": "mon-assistant", "hors_boussole": "assistant"})
        self.cli("poser", "metier", dit={**DIT, "projet": "conseil", "hors_boussole": "savoir"})
        self.cli("poser", "cv", dit={**DIT, "projet": "emploi"})
        d = canevas.donnees(self.d, J)
        vu = {c["id"]: (c["branche"], c["dans_boussole"]) for c in d["canevas"]}
        self.assertEqual(vu, {"exemple": ("assistant", False), "seances-eleves": ("pro", True), "outil": ("assistant", False),
                              "metier": ("a-ranger", False), "cv": ("pro", False)})
        self.assertEqual([b["id"] for b in d["branches"]], ["pro", "perso", "famille", "a-ranger"])   # lot 6 (C-069) : l'assistant
        # n'est plus une branche ; ses canevas gardent `branche: assistant` et vont sur « Ma boîte à outils »
        html = canevas.page(self.d, J).read_text(encoding="utf-8")
        self.assertIn('id="rang-branches"', html)
        self.assertIn('id="seul-boussole"', html)


class Reference(Instance):
    """C-057 d5 et d12, C-058 r1, C-060 § 5.1 (16/12) : un canevas de référence par projet, affiché en premier."""

    def test_une_reference_par_projet_affichee_en_premier(self):
        self.cli("poser", "a-strategie", dit={**DIT, "dimension": "strategie"})
        self.cli("poser", "b-offre", dit={**DIT, "dimension": "produit"})
        code, _ = self.cli("poser", "z-metier", dit={**DIT, "dimension": "reference"})
        self.assertEqual(code, 0)
        self.assertEqual([c["id"] for c in canevas.poses(self.d)], ["z-metier", "b-offre", "a-strategie"])
        code, sortie = self.cli("poser", "y-autre", dit={**DIT, "dimension": "reference"})    # témoin : une seconde
        self.assertEqual(code, 2)
        self.assertIn("déjà son canevas de référence", sortie)
        self.assertTrue(canevas.ARGENT.search("les honoraires du cabinet"))
        self.assertFalse(canevas.ARGENT.search("le cabinet comptable"))


class LotB(Instance):
    """Lot B du plan v2 (16/12) : les savoirs lus dans la boussole, un parent qui n'attend jamais son tour, la branche de
    l'assistant à son nom, le pourquoi et les liens d'un canevas (lus des deux côtés), le récap de branche."""

    def test_savoirs_liens_et_attente(self):
        import boussole
        from datetime import datetime
        boussole.appliquer(self.d, {"issue": "appliquer", "projets": [
            {"id": "metier", "nom": "Métier", "contexte": "professionnel", "branche": "pro", "boussole": "non"},
            {"id": "seances", "sous_projet_de": "metier"}]}, datetime(2026, 12, 5, 9))
        self.cli("poser", "seances-ref", dit={**DIT, "dimension": "reference", "intro": "Ce que je fais pour mes élèves.",
                                              "commanditaire": "le club"})
        code, _ = self.cli("poser", "compta", dit={**DIT, "projet": "mon-assistant", "hors_boussole": "assistant",
                                                   "relie": [{"canevas": "seances-ref", "sens": "sert", "mot": "tient les comptes"}]})
        self.assertEqual(code, 0)
        d = canevas.donnees(self.d, J)
        par = {c["id"]: c for c in d["canevas"]}
        self.assertEqual(d["savoirs"], [{"id": "metier", "nom": "Métier", "branche": "pro"}])
        self.assertEqual(par["seances-ref"]["ancetres"], ["metier"])
        self.assertEqual(par["compta"]["liens"]["droite"][0]["nom"], "Création de séances")
        self.assertEqual(par["seances-ref"]["liens"]["gauche"][0]["canevas"], "compta")       # l'inverse, lu seul
        self.assertNotIn("Métier", [a["nom"] for a in d["attente"]])                       # un parent n'attend pas
        self.assertIn("Trouver un emploi", [a["nom"] for a in d["attente"]])               # témoin : un projet sans canevas
        self.assertEqual(d["mes_skills"]["assistant"], [{"canevas": "compta", "nom": par["compta"]["nom"]}])   # lot 6 : en tête
        self.assertEqual(par["compta"]["projet_nom"], canevas._assistant())         # C-057 d1 : il porte le nom de l'assistant
        code, sortie = self.cli("poser", "x", dit={**DIT, "relie": [{"canevas": "compta", "sens": "vers", "mot": "m"}]})
        self.assertEqual(code, 2)                                                           # témoin : un sens inconnu
        self.assertIn("relie[1].sens", sortie)
        html = canevas.page(self.d, J).read_text(encoding="utf-8")
        for attendu in ('id="rang-savoirs"', 'id="pourquoi"', 'id="liaisons"', 'id="pitchs"', 'id="aller"', '"📌 Récap "'):
            self.assertIn(attendu, html)


class Pitchs(unittest.TestCase):
    """C-057 d7 : le 🎤 d'une référence montre les publics de son projet (ou du savoir au-dessus), formats validés seuls."""

    def test_publics_herites_et_formats_valides_seuls(self):
        import types
        import canevas_liens
        cap = {"projets": [{"id": "metier", "publics": ["recruteur-rh"]}, {"id": "formateur", "sous_projet_de": "metier"}]}
        self.assertEqual(canevas_liens.publics_de(cap, "formateur"), ["recruteur-rh"])
        faux = types.SimpleNamespace(FORMATS=("courte", "longue"), publics=lambda r: {"recruteur-rh": {"titre": "Recruteur"}},
                                     lire_pitch=lambda r, s, p: ({}, {"courte": "Bonjour", "longue": "Pas encore"}),
                                     etat_format=lambda r, fm, t, f: {"etat": "valide" if f == "courte" else "manquant"})
        with mock.patch.dict(sys.modules, {"promoter": faux}):
            self.assertEqual(canevas_liens.pitchs(Path("."), "formateur", ["recruteur-rh"]),
                             [{"public": "recruteur-rh", "titre": "Recruteur", "formats": {"courte": "Bonjour"}}])
        self.assertEqual(canevas_liens.pitchs(Path("."), "formateur", []), [])            # témoin : sans public, rien


class LotC(Instance):
    """Lot C du plan v2 (16/12) : une ligne a un id, cite une ressource qui se déplie, cite un segment défini une fois ;
    le nom réel d'un segment privé reste hors de git et hors de la page à partager ; les partenaires sont typés."""

    def dire(self, action, dit):
        return self.cli(action, dit=dit)

    def test_lignes_segments_prive_et_partenaires(self):
        (self.d / "docs").mkdir(exist_ok=True)
        (self.d / "docs/reglement.md").write_text("# Règlement\n## Tarifs\n10 € la séance\n## Horaires\nle soir\n", encoding="utf-8")
        (self.d / "famille").mkdir(exist_ok=True)
        (self.d / "famille/x.md").write_text("secret\n", encoding="utf-8")
        dit = {**DIT, "cases": {**DIT["cases"],
               "pour_qui": [{"texte": "Mon fils", "segment": "enfant"}],
               "appui": [{"texte": "Le règlement", "id": "reglement", "ressource": "docs/reglement.md#tarifs"},
                         {"texte": "Ses notes", "ressource": "famille/x.md"}, {"texte": "Le site", "ressource": "https://exemple.fr"}],
               "avec_qui": [{"texte": "Le cabinet", "id": "cabinet", "type": "capacite"},
                            {"texte": "La mairie", "type": "acces", "proposition": "des commerces vivants"}, "Un ami"],
               "coute": [{"texte": "Les honoraires", "partenaire": "cabinet"}, "2 h par semaine"]}}
        code, sortie = self.cli("poser", "seances", dit=dit)
        self.assertEqual(code, 2)                                                  # témoin : un segment jamais défini
        self.assertIn("segment « enfant » inconnu", sortie)
        self.assertEqual(self.dire("segment", {"segments": {"enfant": {"nom": "Mon enfant", "prive": "oui"}}})[0], 0)
        self.assertEqual(self.dire("prive", {"segments": {"enfant": "Léo"}})[0], 0)
        ignores = (self.d / ".gitignore").read_text(encoding="utf-8").splitlines()
        for f in ("canevas/_prive.yml", "_vues/canevas.html", "_vues/canevas-lien.html"):
            self.assertIn(f, ignores)
        code, sortie = self.cli("poser", "seances", dit=dit)
        self.assertEqual(code, 0, sortie)
        self.assertIn("1 partenaire(s) sans type", sortie)
        self.assertNotIn("_segments", [c["id"] for c in canevas.poses(self.d)])
        lignes = {c["id"]: c for c in canevas.donnees(self.d, J)["canevas"]}["seances"]["cases"]
        self.assertEqual(lignes["appui"][0]["deplie"], {"etat": "ici", "texte": "## Tarifs\n10 € la séance"})
        self.assertEqual([x["deplie"]["etat"] for x in lignes["appui"][1:]], ["prive", "hors"])
        self.assertEqual(lignes["pour_qui"][0]["segment_nom"], "Léo (Mon enfant)")
        self.assertEqual(lignes["coute"][0]["partenaire_nom"], "Le cabinet")
        partage = {c["id"]: c for c in canevas.donnees(self.d, J, partage=True)["canevas"]}["seances"]["cases"]
        self.assertEqual(partage["pour_qui"][0]["segment_nom"], "Mon enfant")       # la page à partager : le rôle seul
        self.assertNotIn("Léo", canevas.page(self.d, J, partage=True).read_text(encoding="utf-8"))
        mauvais = {**dit, "cases": {**dit["cases"], "coute": [{"texte": "x", "partenaire": "mairie"}]}}
        self.assertIn("type capacite", self.cli("poser", "seances", dit=mauvais)[1])  # témoin : un coût rattaché à rien
        self.assertIn("n'est pas un segment privé", self.dire("prive", {"segments": {"autre": "Zoé"}})[1])

    def test_une_ressource_privee_exportee_se_deplie_sur_sa_page_seulement(self):
        """C-080 B : le skill exporte le texte (hors de git) ; la page de l'utilisateur le montre, la page à partager le tait.
        Plusieurs segments sur une ligne."""
        (self.d / "famille").mkdir(exist_ok=True)
        (self.d / "famille/maison.md").write_text("le vrai fichier, jamais lu par le moteur\n", encoding="utf-8")
        self.dire("segment", {"segments": {"aine": {"nom": "L'aîné", "prive": "oui"}, "cadet": {"nom": "Le cadet", "prive": "oui"}}})
        self.assertEqual(self.dire("prive", {"segments": {"aine": "Paul"}, "ressources": {"famille/maison.md": "Coucher 21 h"}})[0], 0)
        self.assertIn("Paul", (self.d / "canevas/_prive.yml").read_text(encoding="utf-8"))  # les deux clés gardées
        self.assertIn("chemin de famille/", self.dire("prive", {"ressources": {"docs/x.md": "t"}})[1])   # témoin : hors privé
        dit = {**DIT, "cases": {**DIT["cases"], "pour_qui": [{"texte": "Mes deux fils", "segment": ["aine", "cadet"]}],
                                "appui": [{"texte": "Le règlement", "ressource": "famille/maison.md"}]}}
        self.assertEqual(self.cli("poser", "maison", dit=dit)[0], 0)
        moi = {c["id"]: c for c in canevas.donnees(self.d, J)["canevas"]}["maison"]["cases"]
        self.assertEqual(moi["appui"][0]["deplie"], {"etat": "ici", "prive": True, "texte": "Coucher 21 h"})
        self.assertEqual(moi["pour_qui"][0]["segment_nom"], "Paul (L'aîné) · Le cadet")
        part = {c["id"]: c for c in canevas.donnees(self.d, J, partage=True)["canevas"]}["maison"]["cases"]
        self.assertEqual(part["appui"][0]["deplie"], {"etat": "prive"})                   # témoin : la page à partager
        self.assertEqual(part["pour_qui"][0]["segment_nom"], "L'aîné · Le cadet")
        html = canevas.page(self.d, J, partage=True).read_text(encoding="utf-8")
        self.assertNotIn("Coucher 21 h", html)
        self.assertNotIn("jamais lu par le moteur", canevas.page(self.d, J).read_text(encoding="utf-8"))
        bad = {**dit, "cases": {**dit["cases"], "pour_qui": [{"texte": "x", "segment": ["aine", "inconnu"]}]}}
        self.assertIn("segment « inconnu » inconnu", self.cli("poser", "maison", dit=bad)[1])

    def test_un_nom_prive_n_entre_jamais_dans_une_page_suivie_par_git(self):
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.d)], check=True)
        (self.d / "_vues").mkdir(exist_ok=True)
        (self.d / "_vues/canevas.html").write_text("x", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.d), "add", "-f", "_vues/canevas.html"], check=True)
        self.dire("segment", {"segments": {"enfant": {"nom": "Mon enfant", "prive": "oui"}}})
        code, sortie = self.dire("prive", {"segments": {"enfant": "Léo"}})
        self.assertEqual(code, 2)
        self.assertIn("git rm --cached _vues/canevas.html", sortie)
        self.assertFalse((self.d / "canevas/_prive.yml").exists())


class Greffe(Instance):
    """Lot G (16/12, C-060) : un skill déclare ce qu'il lui faut par sorte d'entité ; la greffe propose, ne pose que les
    questions qui manquent, nomme depuis les réponses, écrit sur `--appliquer` seulement, et une même structure se greffe
    une fois."""

    def setUp(self):
        super().setUp()
        d = self.d / ".claude/skills/compta"
        d.mkdir(parents=True, exist_ok=True)
        (d / "greffe.yml").write_text((ROOT / "templates/greffe.yml").read_text(encoding="utf-8"), encoding="utf-8")
        self.cli("poser", "seances", dit=DIT)
        self.cli("poser", "stages", dit={**DIT, "nom": "Mes stages"})

    def greffer(self, ident, *plus, reponses=None):
        args = ["greffer", ident, "--skill", "compta", "--entite", "societe", *plus]
        if reponses is not None:
            f = Path(self.t.name) / "rep.yml"
            f.write_text(yaml.safe_dump(reponses, allow_unicode=True), encoding="utf-8")
            args += ["--reponses", str(f)]
        return self.cli(*args)

    def test_proposer_puis_appliquer(self):
        avant = (self.d / "canevas/seances.yml").read_text(encoding="utf-8")
        code, sortie = self.greffer("seances")
        self.assertEqual(code, 0, sortie)
        self.assertIn("+ fais : Tenir la comptabilité", sortie)
        self.assertIn("? banques", sortie)
        self.assertIn("? comptable — Qui est un cabinet d'expertise comptable ?", sortie)
        self.assertEqual((self.d / "canevas/seances.yml").read_text(encoding="utf-8"), avant)       # rien d'écrit
        code, sortie = self.greffer("seances", "--porteur", "ma-societe", "--appliquer",
                                    reponses={"banques": "deux banques", "comptable": "Cabinet Alpha"})
        self.assertEqual(code, 0, sortie)
        c = next(x for x in canevas.poses(self.d) if x["id"] == "seances")
        self.assertIn({"texte": "Cabinet Alpha", "origine": "proposition", "type": "capacite",
                       "detail": "Un cabinet d'expertise comptable"}, c["cases"]["avec_qui"])
        self.assertEqual(c["greffes"][0]["reponses"], {"banques": "deux banques", "comptable": "Cabinet Alpha"})
        self.assertNotIn("Questions qui manquent", self.greffer("seances")[1])                     # plus rien à demander
        self.assertEqual(sum(x["texte"] == "Tenir la comptabilité" for x in c["cases"]["fais"]), 1)
        code, sortie = self.greffer("stages", "--porteur", "ma-societe", "--appliquer")             # même structure
        self.assertNotIn("? banques", sortie)                                # lot F : déjà répondu pour cette structure
        stages = next(x for x in canevas.poses(self.d) if x["id"] == "stages")
        self.assertEqual(stages["relie"], [{"canevas": "seances", "sens": "servi", "mot": "son « compta » est porté par"}])
        self.assertNotIn("Cabinet Alpha", str(stages["cases"].get("avec_qui")))

    def test_hors_compta_le_partenaire_deja_la_se_complete(self):
        """G bis (17/12, C-062) : « Le club » déjà dans Avec qui est le partenaire de rôle `club` ; le titre des portes
        vient du skill (ou un titre neutre), jamais « les pièces » de la comptabilité."""
        d = self.d / ".claude/skills/seance"
        d.mkdir(parents=True)
        (d / "greffe.yml").write_text(yaml.safe_dump({"activite": "Préparer et mener les séances", "entites": {"personne": {
            "partenaires": [{"texte": "Le club qui accueille", "type": "acces", "role": "club"}],
            "portes": ["mes carnets", "les vidéos"]}}}, allow_unicode=True), encoding="utf-8")
        self.cli("poser", "danse", dit={**DIT, "projet": "seances", "nom": "Danse", "sans_objet": [],
                                        "cases": {**DIT["cases"], "avec_qui": [{"texte": "Le club"}]}})
        code, sortie = self.cli("greffer", "danse", "--skill", "seance", "--entite", "personne", "--appliquer")
        self.assertEqual(code, 0, sortie)
        self.assertNotIn("? club", sortie)                                   # déjà là : pas de question
        c = next(x for x in canevas.poses(self.d) if x["id"] == "danse")
        self.assertEqual(c["cases"]["avec_qui"], [{"texte": "Le club", "origine": "mots", "type": "acces",
                                                   "detail": "Le club qui accueille"}])
        self.assertIn("Où je trouve ce qu'il me faut : mes carnets · les vidéos", [x["texte"] for x in c["cases"]["par_ou"]])
        self.assertIn("+ par_ou : Où aller chercher les pièces", self.greffer("seances")[1])   # témoin : le titre du skill compta

    def test_temoins(self):
        f = self.d / ".claude/skills/compta/greffe.yml"
        f.write_text(f.read_text(encoding="utf-8").replace("Le registre des pièces", "Le forfait de 120 €"), encoding="utf-8")
        self.assertIn("aucun montant", self.greffer("seances")[1])
        self.assertIn("--entite", self.cli("greffer", "seances", "--skill", "inconnu", "--entite", "x")[1] + "--entite")
        self.assertIn("ne déclare rien", self.cli("greffer", "seances", "--skill", "inconnu", "--entite", "societe")[1])


class QuiExecute(Instance):
    """Lot H (17/12, C-062, C-064, C-065) : une ligne dit qui l'exécute (skill, routine, OKR, manuel ; hybride quand le
    dernier geste est à l'utilisateur) ; la marque prime sur l'origine, survit au oui, et la page compte les trous."""

    def poser(self, ident, **cases):
        return self.cli("poser", ident, dit={**DIT, "dimension": "reference", "cases": {**DIT["cases"], **cases}})

    def test_le_champ_la_marque_et_les_trous(self):
        self.assertIn("📌 1 proposition(s) en attente sur une référence", self.poser("seances")[1])   # celle de DIT
        self.assertNotIn("en attente sur une référence", self.cli("poser", "seances", dit=DIT)[1])   # témoin : pas une référence
        self.assertEqual(self.poser("seances", fais=[{"texte": "Préparer", "execute": "robot"}])[0], 2)
        self.assertEqual(self.poser("seances", fais=[{"texte": "Préparer", "hybride": "peut-être"}])[0], 2)
        self.assertEqual(self.poser("seances", fais=[{"texte": "Préparer", "hybride": "oui"}])[0], 0)    # C-078 D : seul
        self.assertIn("✋ manuel · hybride", self.cli("montrer", "seances")[1])                         # = execute: manuel
        code, sortie = self.poser("seances", fais=[{"texte": "Préparer les séances", "execute": "skill:seance", "origine": "accepte"},
                                                   {"texte": "Écrire aux parents", "execute": "manuel", "hybride": "oui"},
                                                   {"texte": "Ranger la salle"}],
                                  lien=[{"texte": "Un rendez-vous fixe", "execute": "routine"}, {"texte": "Les stages d'été"}])
        self.assertEqual(code, 0, sortie)
        self.assertIn("1 activité(s) sans exécutant", sortie)
        self.assertIn("1 ligne(s) du lien sans routine ni OKR", sortie)
        self.assertNotIn("en attente sur une référence", sortie)                  # aucune proposition ici
        self.assertIn("le skill « seance » n'est pas installé", sortie)
        ecran = self.cli("montrer", "seances")[1]
        self.assertIn("🧩 skill seance", ecran)
        self.assertIn("✋ manuel · hybride", ecran)
        self.assertNotIn("✅", next(l for l in ecran.splitlines() if "Préparer les séances" in l))
        plat = lambda: " ".join(self.cli("montrer", "seances")[1].split())   # noqa: E731 — l'écran coupe les lignes
        self.assertIn("le skill « seance » n'est pas installé", plat())                 # témoin du témoin : il se voit
        (self.d / ".claude/commands").mkdir(parents=True, exist_ok=True)
        (self.d / ".claude/commands/seance.md").write_text("---\ndescription: d\n---\n", encoding="utf-8")
        self.assertNotIn("n'est pas installé", plat())                    # C-070 B : une commande exécute aussi
        (self.d / ".claude/commands/seance.md").unlink()
        (self.d / ".claude/skills/seance").mkdir(parents=True)
        (self.d / ".claude/skills/seance/SKILL.md").write_text("---\nname: seance\n---\n", encoding="utf-8")
        self.assertNotIn("n'est pas installé", plat())                                            # témoin : installé, silence
        self.cli("poser", "atelier-seance", dit={"projet": "seances", "nom": "Le skill séance", "skill": "seance",
                                                 "cases": {"apporte": ["Des séances prêtes"]}})
        c = {x["id"]: x for x in canevas.donnees(self.d, J)["canevas"]}["seances"]
        x = c["cases"]["fais"][0]
        self.assertEqual((x["execute_nom"], x.get("execute_vers")), ("🧩 skill seance", "atelier-seance"))

    def test_la_greffe_pose_la_marque_et_elle_survit_au_oui(self):
        d = self.d / ".claude/skills/compta"
        d.mkdir(parents=True, exist_ok=True)
        (d / "greffe.yml").write_text((ROOT / "templates/greffe.yml").read_text(encoding="utf-8"), encoding="utf-8")
        self.poser("seances")
        self.cli("greffer", "seances", "--skill", "compta", "--entite", "societe", "--appliquer")
        c = next(x for x in canevas.poses(self.d) if x["id"] == "seances")
        ligne = next(x for x in c["cases"]["fais"] if x["texte"] == "Tenir la comptabilité")
        self.assertEqual(ligne["execute"], "skill:compta")
        f = self.d / "canevas/seances.yml"
        brut = yaml.safe_load(f.read_text(encoding="utf-8"))
        brut["cases"]["fais"][-1]["origine"] = "accepte"                    # son oui
        f.write_text(yaml.safe_dump(brut, allow_unicode=True), encoding="utf-8")
        ligne = next(l for l in self.cli("montrer", "seances")[1].splitlines() if "Tenir la comptabilité" in l)
        self.assertIn("🧩 skill compta", ligne)
        self.assertNotIn("ⓟ", ligne)
        self.assertNotIn("✅", ligne)


class QuatreEtages(Instance):
    """Lot 6 de la v0.1.7 (retour d'une instance, C-069 § 4) : branche › savoir › projet ; un canevas `skill:` n'est jamais un projet de
    la grille, il est sur « Ma boîte à outils », branché sur les lignes qui le citent ; un moyen (`nature: moyen`) aussi ;
    l'assistant n'est plus une branche. Le fondateur : « là, c'est un gros fourre-tout »."""

    def poser_tout(self):
        self.cli("poser", "seances", dit={**DIT, "cases": {**DIT["cases"], "fais": [
            {"texte": "Préparer les séances", "execute": "skill:seance"}, {"texte": "Ranger la salle"}]}})
        self.cli("poser", "atelier-seance", dit={"projet": "seances", "nom": "Le skill séance", "skill": "seance",
                                                 "cases": {"apporte": ["Des séances prêtes"]}})
        self.cli("poser", "atelier-rdv", dit={"projet": "seances", "nom": "Le skill rdv", "skill": "rendez-vous",
                                              "cases": {"apporte": ["Des rendez-vous tenus"]}})
        self.cli("poser", "contenus", dit={"projet": "seances", "nom": "Mes contenus", "nature": "moyen",
                                           "relie": [{"canevas": "seances", "sens": "sert", "mot": "nourrit"},
                                                     {"canevas": "atelier-seance", "sens": "servi", "mot": "outil"}],
                                           "cases": {"apporte": ["Des posts"]}})
        (self.d / ".claude/skills/seance").mkdir(parents=True)
        (self.d / ".claude/skills/seance/SKILL.md").write_text("---\nname: seance\n---\n", encoding="utf-8")
        return canevas.donnees(self.d, J)

    def test_les_etages_et_mes_skills(self):
        d = self.poser_tout()
        par = {c["id"]: c for c in d["canevas"]}
        self.assertEqual({k: par[k]["sorte"] for k in ("seances", "atelier-seance", "contenus")},
                         {"seances": "projet", "atelier-seance": "skill", "contenus": "moyen"})
        self.assertNotIn("assistant", [b["id"] for b in d["branches"]])
        M = d["mes_skills"]
        self.assertEqual([f["skill"] for f in M["solo"]], ["rendez-vous"])       # le moteur a le skill rendez-vous
        moi = {f["skill"]: f for f in M["moi"]}
        self.assertEqual(moi["seance"]["origine"], "moi")
        self.assertEqual(moi["seance"]["branche_sur"],
                         [{"canevas": "seances", "projet": par["seances"]["projet_nom"], "case": "fais", "ligne": "fais:0",
                           "texte": "Préparer les séances"}])
        self.assertEqual(M["moyens"][0]["sert"], [{"canevas": "seances", "projet": par["seances"]["projet_nom"]}])
        perdus = {c["id"] for c in d["canevas"] if c["sorte"] == "skill"} - {f["canevas"] for f in M["solo"] + M["moi"]}
        self.assertEqual(perdus, set())                                          # aucun skill perdu
        self.assertEqual(par["atelier-seance"]["fil"], ["Ma boîte à outils", "seance"])
        self.assertEqual(par["seances"]["fil"][-1], par["seances"]["projet_nom"])

    def test_un_skill_introuvable_est_montre_et_nature_gardee(self):
        self.cli("poser", "atelier-x", dit={"projet": "seances", "nom": "Un skill parti", "skill": "parti",
                                            "cases": {"apporte": ["x"]}})
        f = canevas.donnees(self.d, J)["mes_skills"]["moi"]
        self.assertEqual([(x["skill"], x["origine"]) for x in f], [("parti", "introuvable")])
        self.assertEqual(self.cli("poser", "y", dit={"projet": "seances", "nom": "y", "nature": "projet",
                                                     "cases": {"apporte": ["x"]}})[0], 2)
        self.assertEqual(self.cli("poser", "z", dit={"projet": "seances", "nom": "z", "nature": "moyen", "skill": "rendez-vous",
                                                     "cases": {"apporte": ["x"]}})[0], 2)

    def test_la_page_porte_la_barre_et_la_vue(self):
        self.poser_tout()
        for partage in (False, True):
            html = canevas.page(self.d, J, partage=partage).read_text(encoding="utf-8")
            for morceau in ('id="vers-skills" data-cible="skills"', 'id="fil"', 'id="mes-skills"',
                            'const garde = c => c.exemple || (c.sorte === "projet" && ',
                            't.dataset.cible = "skills:" + x.execute_vers', 'li.dataset.ligne'):
                self.assertIn(morceau, html)


class PagesHorsDeGit(Instance):
    """Retour d'une instance (C-069 C, 17/12) : `_vues/canevas-lien.html` était suivi par git, et `git rm --cached` ne
    se commitait pas sous un commit à chemin nommé. Le moteur pose les lignes et dit le geste exact."""

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.d), *a], capture_output=True, text=True)

    def test_les_pages_sortent_de_git(self):
        if not (self.d / ".git").exists():
            self.git("init", "-q")
        self.git("config", "user.email", "t@t"), self.git("config", "user.name", "t")
        (self.d / ".gitignore").write_text(".DS_Store\n", encoding="utf-8")       # une instance d'avant le lot C
        (self.d / "_vues").mkdir(exist_ok=True)
        (self.d / "_vues/canevas-lien.html").write_text("vieille page\n", encoding="utf-8")
        self.git("add", "-f", ".gitignore", "_vues/canevas-lien.html")
        self.git("commit", "-q", "-m", "avant")
        sortie = self.cli("page", "--lien")[1]
        self.assertIn("🧹 git suit encore _vues/canevas-lien.html", sortie)
        self.assertIn("SANS chemin nommé", sortie)
        self.assertIn("_vues/canevas.html", (self.d / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.git("rm", "-q", "--cached", "_vues/canevas-lien.html")
        self.git("commit", "-q", "-m", "pages hors de git")
        self.assertNotIn("🧹", self.cli("page", "--lien")[1])                   # témoin : sorti, silence
        self.assertEqual(self.git("status", "--porcelain", "--", "_vues/canevas-lien.html", "_vues/canevas.html").stdout, "")


class QuestionsDuSkill(unittest.TestCase):
    """C-052 point 7 (lot E, 17/12) : les questions de construction sont dans le skill, pas seulement appliquées par
    l'assistant d'une instance."""

    def test_les_questions_sont_ecrites(self):
        for x in ("boussole arbre", "une entreprise, ou un service d'une de tes entreprises ?", "qui le commande ?",
                  "À qui la valeur va-t-elle ?", "Ce segment existe-t-il déjà", "Avec quels canevas communique-t-il ?",
                  "c'est une\n     ressource ; où vit-elle ?", "personnes privées", "**activités**", "**tâches**",
                  "ne garde pas de propositions en attente", "`canevas check`"):
            self.assertIn(x, SKILL, x)

    def test_un_skill_d_essai_se_promeut_et_un_brouillon_se_pose_d_une_ligne(self):
        # v0.1.7 lot 4 : C-063 E (la ligne `!` unique) et F (promouvoir un skill né en séance d'essai)
        plat = " ".join(SKILL.split())
        for x in ("perso inscrire .claude/skills/<nom> --depuis brouillons/<nom>", "UNE seule ligne `! python3 scripts/<cli>.py perso inscrire",
                  "un skill né en séance d'essai", "① son canevas", "② le skill et sa greffe", "③ ses corrections",
                  "④ ses fichiers de travail listés, proposés un à un", "rien ne se déplace seul"):
            self.assertIn(x, plat, x)


class FrictionsC063(Instance):
    """C-063 A et B (17/12) : un canevas de skill sans question de dimension ; un canevas se repose depuis son propre
    fichier ; un « : » dans un texte dit comment le corriger."""

    def test_a_et_b(self):
        code, sortie = self.cli("poser", "atelier", dit={"projet": "seances", "nom": "Le skill", "skill": "seance",
                                                         "cases": {"apporte": ["Des séances"]}})
        self.assertNotIn("sa dimension n'est pas dite", sortie)
        self.assertNotIn("sans introduction", sortie)                              # un savoir-faire : pas de commanditaire
        self.assertIn("sans introduction", self.cli("poser", "seances", dit=DIT)[1])           # C-052 : signalé
        self.assertNotIn("sans introduction", self.cli("poser", "seances", dit={**DIT, "intro": "Pour mes élèves."})[1])
        self.assertIn("sa dimension n'est pas dite", self.cli("poser", "seances", dit=DIT)[1])     # témoin : sans skill
        # C-072 (décision du fondateur : 500, la suite dans le détail) : une introduction longue se replie
        long = "Le soir, on range ensemble. " * 25
        self.assertIn("une ou deux phrases", self.cli("poser", "seances", dit={**DIT, "intro": long})[1])
        code, sortie = self.cli("poser", "seances", dit={**DIT, "intro": {"texte": "Pour que la règle tienne.", "detail": long}})
        self.assertEqual(code, 0, sortie)
        self.assertEqual(yaml.safe_load((self.d / "canevas/seances.yml").read_text(encoding="utf-8"))["intro"]["detail"], long)
        for faux in ({"texte": "x", "detail": 3}, {"texte": "x", "detail": "y" * 3001}, {"texte": "x", "suite": "y"}):
            with self.subTest(faux):
                self.assertIn("lire la suite", self.cli("poser", "seances", dit={**DIT, "intro": faux})[1])
        page = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        self.assertIn('el("summary", "", "lire la suite"), el("p", "", un.intro.detail)', page)
        f = self.d / "canevas/seances.yml"
        code, sortie = self.cli("poser", "seances", "--dit", str(f))
        self.assertEqual(code, 0, sortie)
        (Path(self.t.name) / "mal.yml").write_text("projet: seances\nnom: x\ncases:\n  lien: [{texte: Le club, detail: le mardi : 18 h}]\n",
                                                  encoding="utf-8")
        code, sortie = self.cli("poser", "seances", "--dit", str(Path(self.t.name) / "mal.yml"))
        self.assertEqual(code, 2)
        self.assertIn("entre guillemets", sortie)



class FrictionsC084(Instance):
    """C-084 D et F (20/12) : un canevas reposé tel quel ne se réécrit pas ; un « : » se cite seul ; un excès se chiffre."""

    def test_d_inchange_rien_ne_s_ecrit(self):
        self.cli("poser", "seances", dit={**DIT, "relie": []})
        f = self.d / "canevas/seances.yml"
        brut = f.read_text(encoding="utf-8")
        retourne = yaml.safe_dump(yaml.safe_load(brut), allow_unicode=True, sort_keys=True)
        f.write_text(retourne, encoding="utf-8")                                       # ses clés dans un autre ordre
        code, sortie = self.cli("poser", "seances", "--dit", str(f))
        self.assertEqual(code, 0, sortie)
        self.assertIn("inchangé, rien n'est réécrit", sortie)
        self.assertEqual(f.read_text(encoding="utf-8"), retourne)                      # pas une ligne déplacée
        code, sortie = self.cli("poser", "seances", dit={**DIT, "intro": "Pour mes élèves."})   # témoin : un vrai changement
        self.assertIn("posé (", sortie)
        self.assertNotEqual(f.read_text(encoding="utf-8"), retourne)

    def test_f_deux_points_cites_et_exces_chiffre(self):
        m = Path(self.t.name) / "dp.yml"
        m.write_text("projet: seances\nnom: Création de séances\ncases:\n  lien:\n    - texte: Le club\n"
                     "      detail: le mardi : 18 h\n", encoding="utf-8")
        code, sortie = self.cli("poser", "seances", "--dit", str(m))
        self.assertEqual(code, 0, sortie)
        lien = yaml.safe_load((self.d / "canevas/seances.yml").read_text(encoding="utf-8"))["cases"]["lien"][0]
        self.assertEqual(lien["detail"], "le mardi : 18 h")
        sortie = self.cli("poser", "seances", dit={**DIT, "cases": {**DIT["cases"], "lien": [{"texte": "x" * 312}]}})[1]
        self.assertIn("(312 caractères, 12 de trop)", sortie)

class Citations(Instance):
    """R9 (C-052, lot E, 17/12) : une citation cassée arrête la fabrication de la page, rien n'est écrit ; `check` les dit."""

    def test_une_citation_cassee_arrete_la_page(self):
        self.cli("poser", "seances", dit=DIT)
        self.assertEqual(self.cli("check")[0], 0)
        self.assertEqual(self.cli("page")[0], 0)                                  # témoin : tout tient, la page se fait
        vue = self.d / canevas.VUE
        avant = vue.read_text(encoding="utf-8")
        self.cli("poser", "stages", dit={**DIT, "nom": "Stages", "relie": [{"canevas": "seances", "sens": "sert", "mot": "nourrit"}],
                                         "cases": {**DIT["cases"], "appui": [{"texte": "Mes fiches", "ressource": "notes/fiches.md#seance"}]}})
        (self.d / "canevas/seances.yml").unlink()                                  # le canevas relié disparaît
        (self.d / "canevas/casse.yml").write_text("projet: seances\nnom: x\ncases: {inconnue: [a]}\n", encoding="utf-8")
        code, sortie = self.cli("check")
        self.assertEqual(code, 1)
        for attendu in ("relié à « seances », qui n'existe pas", "notes/fiches.md#seance, introuvable", "canevas/casse.yml : illisible — clés inconnues"):
            self.assertIn(attendu, sortie)
        code, sortie = self.cli("page")
        self.assertEqual(code, 2, sortie)
        self.assertIn("la page n'est pas fabriquée", sortie)
        self.assertEqual(vue.read_text(encoding="utf-8"), avant)                    # rien n'est écrit


class Ecran(Instance):
    def test_un_trait_entre_deux_cases_et_d_ou_vient_chaque_ligne(self):
        self.cli("poser", "seances-eleves", dit=DIT)
        e = self.cli("montrer", "seances-eleves")[1]
        trait = "─" * canevas.LARGEUR
        self.assertEqual(e.count(trait), 11)                                       # 9 cases, « à creuser », le trait de fin
        for repere in ("CE QUE J'APPORTE · Value proposition", "✅ tes mots", "ⓟ proposition", "✅ accepté", "    surtout des débutants",
                       "░ trou : à trouver", "— sans objet ici", "À CREUSER PLUS TARD\n  · Les parents"):
            self.assertIn(repere, e, repere)
        self.assertLessEqual(max(map(len, e.splitlines())), canevas.LARGEUR)
        court = self.cli("montrer", "seances-eleves", "--cases", "lien")[1]
        self.assertEqual((court.count(trait), "POUR QUI" in court, "À CREUSER" in court), (2, False, False))

    def test_l_exemple_lit_le_compte_des_notions_et_porte_les_lignes_du_skill(self):
        sans = re.sub(r"\n\s+", " ", self.cli("montrer", "exemple")[1])
        self.assertIn("objectif : savoir m'en servir seul, sans mode d'emploi", sans)
        for absent in ("notions comprises", "le compte se lira", "premières notions"):     # témoin : pas de formation, pas de compte
            self.assertNotIn(absent, sans, absent)
        formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()])
        e = self.cli("montrer", "exemple")[1]
        self.assertIn("sans mode d'emploi · 0 notions comprises sur 9 aujourd'hui", re.sub(r"\n\s+", " ", e))
        self.assertNotIn("tes mots", e)                                            # l'exemple n'est pas « ses mots »
        self.assertIn("ⓟ proposition", e)
        for lignes in canevas.exemple(self.d, J)["cases"].values():
            for x in lignes:
                self.assertIn(x["texte"].split(" : ")[-1].split(" (")[0][:38].lower(), SKILL.replace("\n" + " " * 40, " ").lower(), x["texte"])

    def test_temoin_un_canevas_inconnu_est_dit(self):
        code, sortie = self.cli("montrer", "rien")
        self.assertEqual(code, 2)
        self.assertIn("canevas inconnu", sortie)


class LaPage(Instance):
    def test_la_page_est_locale_et_porte_l_exemple_le_projet_et_ceux_qui_attendent(self):
        self.cli("poser", "seances-eleves", dit=DIT)
        code, sortie = self.cli("page")
        self.assertEqual(code, 0, sortie)
        self.assertIn("rien n'est envoyé", sortie)
        self.assertIn((self.d / "_vues/canevas.html").as_uri(), sortie)
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"""(?:src|href)\s*=|https?://|@import|url\(""", sans_lien_okr(html)), [])   # aucune ressource extérieure
        self.assertRegex(html, r"""Content-Security-Policy" content="default-src 'none'; script-src 'sha256-[A-Za-z0-9+/=]+'; style-src""")
        d = canevas.donnees(self.d, J)
        self.assertEqual([(c["id"], c["exemple"], c["projet_nom"]) for c in d["canevas"]],
                         [("exemple", True, "Maîtriser mon assistant (exemple)"), ("seances-eleves", False, "Mes séances")])
        self.assertEqual(d["canevas"][1]["trous"], ["fais", "appui", "coute", "rapporte"])
        self.assertEqual([a["nom"] for a in d["attente"]], ["Trouver un emploi"])
        self.assertEqual((len(d["cases"]), d["jour"]), (9, "5 décembre 2026"))
        self.assertIn("Création de séances pour mes élèves", html)

    def test_temoin_sans_canevas_l_exemple_seul_et_tous_les_projets_attendent(self):
        self.assertEqual(self.cli("page")[0], 0)
        d = canevas.donnees(self.d, J)
        self.assertEqual(([c["id"] for c in d["canevas"]], [a["nom"] for a in d["attente"]]), (["exemple"], ["Mes séances", "Trouver un emploi"]))

    def test_un_texte_piege_reste_du_texte(self):
        piege = '</script><script>alert(1)</script><img src=x onerror=alert(1)>'
        self.cli("poser", "seances-eleves", dit={**DIT, "nom": piege, "a_creuser": [piege]})
        self.cli("page")
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        self.assertNotIn(piege, html)
        self.assertNotIn("<img", html)
        self.assertEqual(len(re.findall(r"<script>", html)), 1)                    # le seul script reste celui du gabarit
        self.assertIn("\\u003c/script\\u003e", html)

    def test_le_gabarit_n_ecrit_jamais_une_donnee_comme_du_html(self):
        gabarit = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(", gabarit), [])


class LaFormeVoulue(Instance):
    """Séances 4, 5 et 6 (05/12/2026), demandé trois fois par le testeur : l'intro pleine largeur dit que tout part d'un
    canevas, « Comment le lire » est un schéma SOUS les canevas, « skill » est un label cliquable vers sa définition,
    adaptée à la priorité n° 1. Le moteur la génère : l'assistant n'a plus à la retoucher à la main."""

    def test_la_page_generee_porte_le_schema_sous_les_canevas_et_le_skill_etoile(self):
        self.assertEqual(self.cli("page")[0], 0)
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        self.assertIn("tout ce qu'il fait pour toi part d'un canevas", html)
        self.assertNotIn('<aside class="lire">', html)                           # l'ancien encadré à côté de l'intro
        self.assertLess(html.index('id="canevas"'), html.index('class="schema"'))  # le schéma vient sous les canevas
        self.assertLess(html.index('class="schema"'), html.index('id="def-skill"'))
        for repere in ("Comment tu crées ta proposition de valeur", "Les gens que tu veux toucher", "C'est un trou",
                       '"etoile"', "voir la définition en bas de la page", "* Un skill, c'est quoi ?"):
            self.assertIn(repere, html, repere)
        self.assertLess(html.index('id="def-skill"'), html.index('id="lexique"'))    # 20/12 : le lexique suit le skill
        for mot in ("🧭 focus", "⌨️ command", "🧩 skill", "🧳 module", "🎭 agent", "👥 sub-agent", "🛡️ hook"):   # 21/12 : la liste unique
            self.assertIn(f'id="lex-{mot.split()[1]}"><dt>{mot}</dt>', html, mot)    # la cible du clic depuis la matrice
        self.assertIn('"lex-" + m.id', html)
        ordre = [html.index(f'id="lex-{m}"') for m in ("focus", "command", "skill", "module", "agent", "sub-agent", "hook")]
        self.assertEqual(ordre, sorted(ordre))                    # 21/12 : l'ordre de l'enchaînement, le même partout
        self.assertIn('🧭 focus</b> → <b style="--k:var(--c2)">⌨️ command</b>', html)
        self.assertNotIn('id="lex-fiche"', html)                  # 21/12 : « la fiche » sort de la liste de base
        for idee in ("<b>Natif ou à toi.</b>", "<b>Le fichier .md.</b>", 'LEX[bout.toLowerCase()] ||'):   # « focus » finit par un s
            self.assertIn(idee, html, idee)
        self.assertIn("c.exemple ? MOTS_LEX", html)                # témoin : hors de l'exemple, « commande » reste un mot courant
        for lien in ("Comment elles s'enchaînent", "La command dit « vas-y », le skill dit « comment »", "c'est « qui » le fait",
                     "confie des morceaux à des <b>sub-agents</b>"):                # 20/12 : les liens entre les pièces
            self.assertIn(lien, html, lien)
        self.assertEqual(len(set(re.findall(r'style="--k:var\((--[a-z0-9]+)\)"', html))), 7)   # une couleur par mot
        self.assertEqual(canevas.donnees(self.d, J)["priorite"], "Mes séances")   # la définition parle de sa priorité n° 1

    def test_temoin_sans_projet_la_definition_reste_generale(self):
        (self.d / "00-boussole/cap.md").unlink()
        self.assertEqual(canevas.donnees(self.d, J)["priorite"], "")


class EnLien(Instance):
    """Séance 6 : « je veux avoir un lien […] plutôt que d'ouvrir un file HTML ». La version en lien est la même page, sans
    la CSP propre au fichier local (l'hôte des pages pose la sienne), toujours sans ressource extérieure ; son adresse se
    garde pour republier au même lien."""

    def test_la_version_en_lien_et_son_adresse_gardee(self):
        code, sortie = self.cli("page", "--lien")
        self.assertEqual(code, 0, sortie)
        self.assertIn("publie-la avec ton outil de pages", sortie)
        self.assertIn("canevas page --ouvrir", sortie)                             # le secours, sans outil de pages
        html = (self.d / "_vues/canevas-lien.html").read_text(encoding="utf-8")
        self.assertNotIn("Content-Security-Policy", html)
        self.assertEqual(re.findall(r"""(?:src|href)\s*=|https?://|@import|url\(""", sans_lien_okr(html)), [])
        self.assertIn('"lien": true', html)
        self.assertIn('class="schema"', html)
        self.assertEqual(self.cli("lien", "https://claude.ai/artifact/AbCdEf123")[0], 0)
        self.assertIn("https://claude.ai/artifact/AbCdEf123", self.cli("page", "--lien")[1])  # republier au même lien
        self.assertEqual(self.cli("page")[0], 0)
        self.assertIn("Content-Security-Policy", (self.d / "_vues/canevas.html").read_text(encoding="utf-8"))  # le local garde la sienne

    def test_le_lien_garde_n_est_pas_un_canevas_et_poser_y_renvoie(self):
        self.cli("poser", "seances-eleves", dit=DIT)
        avant = [c["id"] for c in canevas.poses(self.d)]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(self.cli("lien", "https://claude.ai/artifact/AbCdEf123")[0], 0)
            self.assertEqual([c["id"] for c in canevas.poses(self.d)], avant)      # aucun canevas fantôme
            self.assertEqual([c["id"] for c in canevas.donnees(self.d, J)["canevas"]], ["exemple", *avant])
        self.assertEqual(err.getvalue(), "")                                         # aucun « ignoré »
        sortie = self.cli("poser", "seances-eleves", dit=DIT)[1]
        self.assertIn("canevas page --lien", sortie)
        self.assertIn("https://claude.ai/artifact/AbCdEf123", sortie)

    def test_un_texte_piege_reste_du_texte_dans_la_version_en_lien(self):
        piege = '</script><script>alert(1)</script><img src=x onerror=alert(1)>'
        self.cli("poser", "seances-eleves", dit={**DIT, "nom": piege, "a_creuser": [piege]})
        self.cli("page", "--lien")
        html = (self.d / "_vues/canevas-lien.html").read_text(encoding="utf-8")
        self.assertNotIn(piege, html)
        self.assertNotIn("<img", html)
        self.assertEqual(len(re.findall(r"<script>", html)), 1)

    def test_temoin_une_adresse_douteuse_est_refusee(self):
        for mauvaise in ("", "http://exemple.fr/page", "javascript:alert(1)", "https://x y"):
            code, sortie = self.cli("lien", mauvaise)
            self.assertEqual(code, 2, mauvaise)
        self.assertFalse((self.d / canevas.PAGE_PUBLIEE).exists())


class LaPageDesProjets(Instance):
    """C-032, la page des canevas (09/12, confirmé par l'utilisateur fondateur) : « des petits bullet points […]
    percutants avec en dessous un petit peu de détails » ; « les filtres […] on est plutôt […] sur des projets » ;
    « l'icône sous forme de diamant […] un cerveau ». Fixtures fictives."""

    LONGUE = "Une phrase dite d'un trait, avec tout ce qui me passait par la tête ce jour-là, bien plus longue qu'une puce ne devrait l'être"

    def donnees(self):
        return canevas.donnees(self.d, J)

    def test_la_dimension_dite_donne_son_icone_jamais_deduite(self):
        self.assertEqual(self.cli("poser", "seances-eleves", dit={**DIT, "dimension": "produit"})[0], 0)
        self.assertEqual(self.cli("poser", "seances-cap", dit={**DIT, "nom": "Lancer les séances", "dimension": "strategie"})[0], 0)
        self.assertEqual(self.cli("poser", "seances-sans", dit={**DIT, "nom": "Un savoir-faire"})[0], 0)
        par = {c["id"]: c for c in self.donnees()["canevas"]}
        self.assertEqual((par["seances-eleves"]["icone"], par["seances-eleves"]["dimension_nom"]), ("◆", "produit"))
        self.assertEqual(par["seances-cap"]["icone"], "🧠")
        self.assertEqual(par["seances-sans"]["icone"], "")                               # témoin : rien dit, aucune icône
        self.assertEqual(par["exemple"]["icone"], "")
        liste = self.cli()[1]
        self.assertIn("- ◆ seances-eleves · « Création de séances »", liste)
        self.assertIn("- 🧠 seances-cap", liste)
        self.assertIn("- seances-sans", liste)
        code, sortie = self.cli("poser", "seances-x", dit={**DIT, "dimension": "marketing"})
        self.assertEqual(code, 2, sortie)
        self.assertIn("`dimension` : reference · produit · strategie", sortie)
        self.assertFalse((self.d / "canevas/seances-x.yml").exists())
        self.assertNotIn("💎", [i for i, _ in canevas.DIMENSIONS.values()])            # 💎 reste le repère de NeoClast

    def test_une_puce_longue_se_signale_jamais_refusee(self):
        dit = {**DIT, "cases": {**DIT["cases"], "fais": [self.LONGUE, {"texte": "Une puce courte", "detail": self.LONGUE}]}}
        code, sortie = self.cli("poser", "seances-eleves", dit=dit)
        self.assertEqual(code, 0, sortie)
        self.assertIn("✂️ 1 puce(s) de plus de 80 caractères", sortie)                   # le détail long ne compte pas
        self.assertIn("❔ sa dimension n'est pas dite", sortie)
        self.assertIn("✂️ 1 puce(s) longue(s)", self.cli()[1])
        self.assertIn("✂️ 1 puce(s)", self.cli("montrer", "seances-eleves")[1])
        ids = [c["id"] for c in self.donnees()["canevas"]]
        self.assertIn("seances-eleves", ids)                                             # témoin : toujours sur la page
        court = {**DIT, "dimension": "produit"}
        sortie = self.cli("poser", "seances-eleves", dit=court)[1]
        self.assertNotIn("✂️", sortie)
        self.assertNotIn("sa dimension n'est pas dite", sortie)                        # la dimension dite (l'intro, à part)

    def test_la_page_dit_projets_puis_canevas_et_la_puce_avant_son_detail(self):
        self.cli("poser", "seances-eleves", dit={**DIT, "dimension": "produit"})
        self.cli("page")
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        for attendu in ('el("span", "", "Tes projets"), bouton("Tous les projets"', 'el("span", "", "Ses canevas")',
                        'x.texte.length <= D.puce_max ? "essentiel" : "longue"', ".case li .essentiel { font-weight:600; }", '"puce_max": 80', 'id="legende-dim"',
                        '"dimensions": [{"icone": "📌", "nom": "référence"}, {"icone": "◆", "nom": "produit"}'):
            self.assertIn(attendu, html.replace("\\u25c6", "◆"))
        for ancien in ('"Tout ensemble"', 'el("span", "", "Canevas")', '"Proposition de valeur"'):
            self.assertNotIn(ancien, html)                                               # témoin : les anciens libellés
        self.assertNotIn("button.essentiel", html)                                       # .puce reste celle des filtres
        sans_lien_okr(html)                                                              # toujours un seul a.href, gardé


class Methode(unittest.TestCase):
    def test_le_skill_et_le_moteur_y_renvoient(self):
        for repere in ("canevas montrer <nom-court>", "canevas page --ouvrir", "canevas poser <nom-court> --dit", "rien n'est envoyé",
                       "recharge la page", "canevas page --lien", "canevas lien <adresse>", "au même lien",
                       "Sans outil de pages", "Elle ne se retouche jamais à la main"):
            self.assertIn(repere, SKILL, repere)
        self.assertIn('["canevas"]', (ROOT / "scripts/solo.py").read_text(encoding="utf-8"))

    def test_temoin_la_page_locale_n_est_plus_la_regle(self):
        self.assertNotIn("la page locale suffit", SKILL)


if __name__ == "__main__":
    unittest.main()


class LiensSortisDeLaRecette(Instance):
    """C-072 D1 à D3 et C-070 C (solo v0.1.8, lot 2) : un `groupe` de liens, un lien vers ce qui n'a pas de canevas,
    `poser --ajout` qui n'écrit que ses clés, une branche sans projet ni canevas qui ne s'affiche pas."""

    def setUp(self):
        super().setUp()
        self.assertEqual(self.cli("poser", "seances", dit=DIT)[0], 0)
        self.assertEqual(self.cli("poser", "emploi", dit={**DIT, "projet": "emploi", "nom": "Mon emploi"})[0], 0)

    def test_d1_d2_groupe_et_lien_sans_canevas(self):
        relie = [{"canevas": "emploi", "sens": "sert", "mot": "nourrit", "groupe": "Mes engagements"},
                 {"nom": "Un ancien métier", "sens": "servi", "mot": "d'où vient", "groupe": "Mes engagements"},
                 {"nom": "Les missions", "sens": "servi", "mot": "terrain d'essai"}]
        code, sortie = self.cli("poser", "seances", dit={**DIT, "relie": relie})
        self.assertEqual(code, 0, sortie)
        c = {x["id"]: x for x in canevas.donnees(self.d, J)["canevas"]}["seances"]
        self.assertEqual([(x["nom"], x["sans_canevas"], x["groupe"]) for x in c["liens"]["gauche"]],
                         [("Un ancien métier", True, "Mes engagements"), ("Les missions", True, None)])
        self.assertEqual((c["liens"]["droite"][0]["canevas"], c["liens"]["droite"][0]["groupe"]), ("emploi", "Mes engagements"))
        self.assertEqual(canevas.cassees(self.d), [])                           # un nom sans canevas n'est pas cassé
        for faux, attendu in (({"canevas": "emploi", "nom": "x", "sens": "sert", "mot": "m"}, "jamais les deux"),
                              ({"sens": "sert", "mot": "m"}, "jamais les deux"),
                              ({"nom": "x", "sens": "sert", "mot": "m", "groupe": "g" * 61}, "groupe"),
                              ({"nom": "X", "sens": "sert", "mot": "m"}, None)):
            with self.subTest(faux):
                deux = [faux, {"nom": "x", "sens": "sert", "mot": "m"}] if attendu is None else [faux]
                code, sortie = self.cli("poser", "seances", dit={**DIT, "relie": deux})
                self.assertIn(attendu or "écrit deux fois", sortie)          # « X » et « x » : le même lien
        page = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        self.assertIn('if (x.sans_canevas) li.append(el("span", "sans-canevas", x.nom));', page)
        self.assertIn('c.append(el("strong", "", x.groupe), el("ul"))', page)

    def test_d2_un_nom_qui_a_son_canevas_se_cite(self):
        code, sortie = self.cli("poser", "seances", dit={**DIT, "relie": [{"nom": "Mon emploi", "sens": "sert", "mot": "m"}]})
        self.assertEqual(code, 0, sortie)
        code, sortie = self.cli("check")
        self.assertIn("« Mon emploi » a un canevas (« emploi ») : cite-le par `canevas: emploi`", sortie)
        self.cli("poser", "seances", dit={**DIT, "relie": [{"nom": "Autre chose", "sens": "sert", "mot": "m"}]})
        self.assertNotIn("a un canevas", self.cli("check")[1])               # témoin : un nom sans canevas passe

    def test_d3_ajout_n_ecrit_que_ses_cles(self):
        f = self.d / "canevas/seances.yml"
        avant = f.read_text(encoding="utf-8")
        code, sortie = self.cli("poser", "seances", "--ajout", "intro,relie",
                                dit={"intro": "Pour mes élèves.", "relie": [{"canevas": "emploi", "sens": "sert", "mot": "nourrit"}],
                                     "cases": {"apporte": ["ne doit pas passer"]}})
        self.assertEqual(code, 0, sortie)
        apres = f.read_text(encoding="utf-8")
        self.assertTrue(apres.startswith(avant.rstrip("\n").split("\nmaj:")[0]))      # le début, octet pour octet
        lu = yaml.safe_load(apres)
        self.assertEqual((lu["intro"], lu["relie"][0]["canevas"], lu["cases"]["apporte"]),
                         ("Pour mes élèves.", "emploi", yaml.safe_load(avant)["cases"]["apporte"]))
        code, sortie = self.cli("poser", "seances", "--ajout", "intro", dit={"intro": "Autre phrase."})   # rejouable
        self.assertEqual(yaml.safe_load(f.read_text(encoding="utf-8"))["relie"], lu["relie"])
        for args, dit, attendu in ((("poser", "absent", "--ajout", "intro"), {"intro": "x"}, "n'existe pas"),
                                   (("poser", "seances", "--ajout", "cases"), {"cases": {}}, "--ajout : une ou plusieurs"),
                                   (("poser", "seances", "--ajout", "intro"), {"relie": []}, "porte les clés"),
                                   (("poser", "seances", "--ajout", "relie"), {"relie": [{"sens": "x"}]}, "relie[1]")):
            with self.subTest(args):
                tel = f.read_text(encoding="utf-8")
                self.assertIn(attendu, self.cli(*args, dit=dit)[1])
                self.assertEqual(f.read_text(encoding="utf-8"), tel)          # un refus n'écrit rien

    def test_c078_c_ajout_range_un_canevas_et_garde_l_ordre_des_cles(self):
        f = self.d / "canevas/seances.yml"
        cles = list(yaml.safe_load(f.read_text(encoding="utf-8")))
        code, sortie = self.cli("poser", "seances", "--ajout", "intro", dit={"intro": "Pour mes élèves."})
        self.assertEqual(code, 0, sortie)
        code, sortie = self.cli("poser", "seances", "--ajout", "intro,nature", dit={"intro": "Autre phrase.", "nature": "moyen"})
        self.assertEqual(code, 0, sortie)
        lu = yaml.safe_load(f.read_text(encoding="utf-8"))
        self.assertEqual((lu["intro"], lu["nature"]), ("Autre phrase.", "moyen"))
        self.assertEqual([k for k in lu if k in cles], [k for k in cles if k in lu])     # l'ordre d'avant tient
        self.assertEqual(list(lu)[-1], "nature")                                         # une clé neuve : à la fin
        self.assertEqual(self.cli("poser", "seances", "--ajout", "intro", dit={"intro": "Encore."})[0], 0)
        lu = yaml.safe_load(f.read_text(encoding="utf-8"))
        self.assertLess(list(lu).index("intro"), list(lu).index("nature"))               # intro reprise à sa place
        self.assertIn("--ajout : une ou plusieurs", self.cli("poser", "seances", "--ajout", "dimension", dit={"dimension": "x"})[1])

    def test_c078_a_un_skill_cite_sans_canevas_a_sa_fiche_et_son_canevas_par_defaut(self):
        self.cli("poser", "seances", dit={**DIT, "cases": {**DIT["cases"], "fais": [{"texte": "Trier", "execute": "skill:scoring"}]}})
        f = next(x for x in canevas.donnees(self.d, J)["mes_skills"]["solo"] if x["skill"] == "scoring")
        self.assertTrue(f["sans_canevas"])
        self.assertIn("canevas defaut scoring", self.cli("check")[1])
        code, sortie = self.cli("defaut", "scoring")
        self.assertEqual(code, 0, sortie)
        self.assertFalse((self.d / "canevas/scoring.yml").exists())                      # rien sans --oui
        code, sortie = self.cli("defaut", "scoring", "--oui")
        self.assertEqual(code, 0, sortie)
        lu = yaml.safe_load((self.d / "canevas/scoring.yml").read_text(encoding="utf-8"))
        self.assertEqual((lu["skill"], lu["cases"]["apporte"][0]["origine"]), ("scoring", "proposition"))
        self.assertNotIn("sans_canevas", next(x for x in canevas.donnees(self.d, J)["mes_skills"]["solo"] if x["skill"] == "scoring"))
        self.assertNotIn("canevas defaut scoring", self.cli("check")[1])                 # témoin : plus redit
        self.assertIn("existe déjà", self.cli("defaut", "scoring", "--oui")[1])
        self.assertIn("ni skill ni commande", self.cli("defaut", "inconnu")[1])

    def test_c079_la_vue_mes_skills_montre_le_canevas_choisi_et_la_page_porte_sa_balise(self):
        page = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        for attendu in ('id="skills-matrice"', "function skillChoisi()", '"skills:" + f.canevas', "sans projet (",
                        '<meta name="claude:search"'):
            self.assertIn(attendu, page)
        self.assertNotIn('bouton("Ouvrir son canevas"', page)                          # la vue ne se quitte plus
        self.assertEqual(self.cli("page", "--lien")[0], 0)
        self.assertIn('<meta name="claude:search"', (self.d / canevas.VUE_LIEN).read_text(encoding="utf-8"))

    def test_c074_a_la_couche_declaree_est_jointe_et_autorisee_par_son_empreinte(self):
        (self.d / "canevas/_couche.html").write_text('<div id="mon-schema"></div><script>window.x = 1;</script>', encoding="utf-8")
        self.assertEqual(self.cli("page")[0], 0)
        t = (self.d / canevas.VUE).read_text(encoding="utf-8")
        import base64, hashlib
        e = base64.b64encode(hashlib.sha256(b"window.x = 1;").digest()).decode()
        self.assertIn(f"'sha256-{e}'", t.split("</head>")[0])                            # la CSP l'autorise, lui seul
        self.assertIn('<div id="mon-schema"></div>', t)
        self.assertIn('id="instance-apres-liaisons"', t)
        self.assertEqual(self.cli("page", "--partage")[0], 0)
        self.assertNotIn("mon-schema", (self.d / canevas.VUE_PARTAGE).read_text(encoding="utf-8"))
        (self.d / "canevas/_couche.html").write_text('<section id="pitchs"></section>', encoding="utf-8")
        code, sortie = self.cli("page")
        self.assertNotEqual(code, 0)
        self.assertIn("reprend des ids de la page (pitchs)", sortie)

    def test_c077_e4_une_branche_du_modele_se_retire(self):
        import boussole
        from datetime import datetime
        self.assertIn("famille", boussole.branches(self.d))
        plan = boussole.appliquer(self.d, {"issue": "appliquer", "retirer_branches": ["famille"]}, datetime(2026, 12, 19, 9))
        self.assertIn("branche retirée du modèle : Famille", plan["lignes"])
        self.assertNotIn("famille", boussole.branches(self.d))
        self.assertIn("pro", boussole.branches(self.d))                                  # témoin : les autres restent
        with self.assertRaisesRegex(boussole.Refus, "pas une branche qui se retire"):
            boussole.appliquer(self.d, {"issue": "appliquer", "retirer_branches": ["assistant"]}, datetime(2026, 12, 19, 9))
        self.cli("poser", "maison", dit={**DIT, "projet": "maison", "hors_boussole": "savoir", "branche": "perso"})
        with self.assertRaisesRegex(boussole.Refus, "le canevas « maison »"):           # un canevas hors boussole la porte
            boussole.appliquer(self.d, {"issue": "appliquer", "retirer_branches": ["perso"]}, datetime(2026, 12, 19, 9))
        self.assertIn("perso", boussole.branches(self.d))

    def test_c070_c_une_branche_sans_projet_ne_s_affiche_pas(self):
        b = {x["id"]: x["projets"] for x in canevas.donnees(self.d, J)["branches"]}
        self.assertEqual(b["famille"], 0)
        self.assertEqual((b["pro"], b["perso"], b[canevas.A_RANGER]), (1, 1, 0))   # 23/12 : rangés par ce qu'il a dit à l'installation
        page = (ROOT / "templates/canevas/page.html").read_text(encoding="utf-8")
        self.assertIn('if (!n && (b.id === "a-ranger" || !b.projets)) continue;', page)


class BoiteAOutils(Instance):
    """Lot 4 du tri de la coquille (21/12/2026) : « 🧰 Ma boîte à outils » montre la rangée entière des pièces, lue dans
    l'instance — focus → commands → skills → agents → sub-agents, les hooks en garde, et les modules où le natif est rangé."""

    def boite(self):
        import canevas_boite
        b = canevas_boite.boite(self.d, ROOT)
        return b, {p["id"]: p for p in b["pieces"]}

    def test_la_rangee_dit_ce_que_l_instance_porte(self):
        b, p = self.boite()
        self.assertEqual([x["id"] for x in b["pieces"]], ["focus", "command", "skill", "agent", "sub-agent", "hook", "module"])
        self.assertEqual([x["nom"] for x in p["focus"]["items"]], ["Mes séances", "Trouver un emploi"])      # son ordre
        noms = {x["nom"] for x in p["command"]["items"]}
        self.assertTrue({"morning-routine", "focus-board", "okr"} <= noms, noms)
        self.assertEqual({x["nom"] for x in p["command"]["items"] if x["entretien"]}, {"problem", "contribute", "update-assistant"} & noms)
        self.assertTrue({"canevas", "follow-up", "inbox"} <= {x["nom"] for x in p["skill"]["items"]})
        self.assertNotIn("cdc-requirements", {x["nom"] for x in p["skill"]["items"]})    # à activer : le module product
        self.assertEqual(p["sub-agent"]["items"], [])
        self.assertTrue(all(x["origine"] == "solo" for x in p["skill"]["items"]))         # témoin : rien à lui encore
        # 21/12 : le module est le rangement du natif — chaque pièce native dit le sien, ceux de l'arrivée sont montrés
        self.assertEqual({x["nom"]: x.get("module") for x in p["command"]["items"]}["morning-routine"], "le cœur")
        self.assertEqual({x["nom"]: x.get("module") for x in p["skill"]["items"]}["canevas"], "le cœur")
        mods = {x["nom"]: x for x in p["module"]["items"]}
        self.assertTrue(mods["core"]["toujours"] and mods["core"]["actif"] and mods["core"]["phrase"])
        self.assertFalse(mods["product"]["toujours"] or mods["product"]["actif"])       # témoin : à activer
        self.assertTrue(all(m["phrase"] for m in mods.values()), [n for n, m in mods.items() if not m["phrase"]])
        self.assertEqual((mods["core"]["titre"], mods["pipeline"]["titre"]), ("le cœur", "la prospection"))
        self.assertEqual([n for n, m in mods.items() if m["titre"] == n], [])           # aucun nom du code montré tel quel

    def test_un_skill_a_lui_est_dit_a_moi_et_sa_phrase_se_lit_meme_avec_un_en_tete_que_yaml_refuse(self):
        f = self.d / ".claude/skills/mes-devis/SKILL.md"
        f.parent.mkdir(parents=True)
        f.write_text("---\nname: mes-devis\ndescription: Préparer un devis : à ma façon. Avec mes tarifs.\n---\nx\n", encoding="utf-8")
        _, p = self.boite()
        moi = [x for x in p["skill"]["items"] if x["origine"] == "moi"]
        self.assertEqual([(x["nom"], x["phrase"]) for x in moi], [("mes-devis", "Préparer un devis : à ma façon.")])

    def test_chaque_piece_native_a_sa_phrase_simple(self):
        """La description est écrite pour l'assistant ; la page dit une phrase à l'utilisateur. Aucune pièce native sans phrase."""
        import canevas_boite
        dit = canevas_boite.phrases(ROOT)
        natifs = {"commands": {f.stem for f in (ROOT / ".claude/commands").glob("*.md")} - {"installer"},
                  "skills": {d.name for d in (ROOT / ".claude/skills").iterdir() if (d / "SKILL.md").is_file()},
                  "agents": {f.stem for f in (ROOT / ".claude/agents").glob("*.md")}}
        for genre, noms in natifs.items():
            self.assertEqual(sorted(noms - set(dit[genre])), [], f"{genre} sans phrase simple")
            self.assertEqual(sorted(set(dit[genre]) - noms - {"problem", "contribute"}), [], f"{genre} : phrase d'une pièce disparue")
        for p in (x for v in dit.values() for x in v.values()):
            self.assertLessEqual(len(p), 110, p)
            self.assertFalse(re.search(r"l'utilisateur|`|\bscript|\bCLI\b|LLM", p), p)           # jamais la langue de l'atelier
        _, p = self.boite()
        m = {x["nom"]: x["phrase"] for x in p["command"]["items"]}
        self.assertEqual(m["morning-routine"], dit["commands"]["morning-routine"])
        self.assertNotEqual(canevas_boite._phrase(ROOT / ".claude/commands/morning-routine.md"), m["morning-routine"])   # témoin

    def test_la_prospection_a_une_seule_porte(self):
        """21/12 : /jobs est rentrée dans /opportunity ; sa passe est une page du skill, que la porte fait suivre."""
        self.assertFalse((ROOT / ".claude/commands/jobs.md").exists())
        for ancienne in ("create-opportunities", "rdv", "entretien"):       # 21/12 : le menu plié (tri § 36)
            self.assertFalse((ROOT / f".claude/commands/{ancienne}.md").exists(), ancienne)
        for page in ("prospecting/organismes.md", "rendez-vous/SKILL.md", "rendez-vous/entretien.md"):
            self.assertTrue((ROOT / ".claude/skills" / page).is_file(), page)
        self.assertIn(".claude/skills/prospecting/organismes.md", (ROOT / ".claude/commands/opportunity.md").read_text(encoding="utf-8"))
        self.assertIn("entretien.md", (ROOT / ".claude/skills/rendez-vous/SKILL.md").read_text(encoding="utf-8"))
        porte = (ROOT / ".claude/commands/opportunity.md").read_text(encoding="utf-8")
        page = ROOT / ".claude/skills/prospecting/recherche-offres.md"
        self.assertIn("python3 scripts/solo.py done jobs", page.read_text(encoding="utf-8"))     # la passe entière a suivi
        for repere in ("[vide = la recherche du jour]", str(page.relative_to(ROOT)), "jamais deux en parallèle",
                       "un côté sans cible ne part pas", "avant son « j'y vais »", "Aucune recherche nouvelle ici", "deux blocs",
                       "python3 scripts/solo.py pistes", "attend son oui", "Une **lettre** = un organisme",
                       "jamais une offre que `radar` déconseille", "N° · Offre · Publiée · Note · Ce qui coince"):
            self.assertIn(repere, porte, repere)
        cites = [f.relative_to(ROOT) for f in sorted((ROOT / ".claude").rglob("*.md")) if f.is_file() and f != page
                 and re.search(r"`/jobs`|\(/jobs\)|mode /jobs\b", f.read_text(encoding="utf-8").replace("sans `/jobs`", ""))]
        self.assertEqual([str(c) for c in cites if c.name != "radar.md"], [])                    # radar dit « ex-mode /jobs »

    def test_les_modules_a_choisir_disent_ce_qu_ils_posent(self):
        _, p = self.boite()
        m = {x["nom"]: x for x in p["module"]["items"]}
        self.assertTrue(m["core"]["toujours"])                        # 21/12 : ce que tout le monde a se montre, à part
        self.assertFalse(m["digest"]["toujours"])                     # témoin : un module à choisir n'est pas « là dès l'arrivée »
        self.assertFalse(m["digest"]["actif"])
        self.assertEqual(m["digest"]["pose"], {"commands": ["digest"], "skills": [], "agents": ["kiosque"]})
        self.assertEqual(m["product"]["pose"]["skills"], ["cdc-requirements"])
        conf = self.d / "config/instance.yml"
        conf.write_text(re.sub(r"(?m)^modules: (.*)$", r"modules: \1, veille", conf.read_text(encoding="utf-8")), encoding="utf-8")
        self.assertTrue({x["nom"]: x for x in self.boite()[1]["module"]["items"]}["digest"]["actif"])    # l'ancien nom se lit

    def test_les_gardes_sont_celles_qui_sont_branchees(self):
        import json
        _, p = self.boite()
        s = self.d / ".claude/settings.json"
        branchees = json.loads(s.read_text(encoding="utf-8")).get("hooks") or {}
        self.assertEqual(bool(p["hook"]["items"]), bool(branchees.get("PreToolUse") or branchees.get("Stop")))
        s.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"command": 'python3 "$CLAUDE_PROJECT_DIR/scripts/hooks/verrou_fichiers.py"'},
            {"command": "bash ma_garde.sh"}]}]}}), encoding="utf-8")
        g = self.boite()[1]["hook"]["items"]
        self.assertEqual([x["nom"] for x in g], ["verrou fichiers", "ma garde"])
        self.assertIn("ne supprime ni n'écrase", g[0]["phrase"])
        self.assertEqual(g[1]["phrase"], "Une garde ajoutée à ton assistant.")           # inconnue : montrée, jamais cachée
        s.unlink()
        self.assertEqual(self.boite()[1]["hook"]["items"], [])                            # témoin

    def test_la_page_porte_la_rangee_et_s_adapte_a_l_outil(self):
        self.assertEqual(self.cli("page")[0], 0)
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        for repere in ('id="boite-chaine"', "🧰 Ma boîte à outils — ce que ton assistant a en main", 'harnais === "codex" ? "$" : "/"',
                       '"boite": {"outil": "claude"', "Leurs canevas, et où ils sont branchés", "· rangés dans :", "Là dès l'arrivée",
                       'B.outil !== "les-deux"', "#mes-skills [hidden] { display:none !important; }", 'lis.length > 5 && !focusEntier'):
            self.assertIn(repere, html, repere)
        self.assertNotIn("Mes skills", html)
        conf = self.d / "config/instance.yml"
        conf.write_text(conf.read_text(encoding="utf-8") + "outil: codex\n", encoding="utf-8")
        import canevas_boite
        self.assertEqual(canevas_boite.boite(self.d, ROOT)["outil"], "codex")
        self.assertIn("« $ » au lieu de « / »", canevas_boite.CODEX["command"])
