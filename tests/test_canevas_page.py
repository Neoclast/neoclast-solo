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
    def test_le_canevas_se_garde_et_ses_trous_se_comptent(self):
        code, sortie = self.cli("poser", "seances-eleves", dit=DIT)
        self.assertEqual(code, 0, sortie)
        c = yaml.safe_load((self.d / "00-boussole/canevas/seances-eleves.yml").read_text(encoding="utf-8"))
        self.assertEqual((c["projet"], c["nom"], c["maj"]), ("seances", "Création de séances", "2026-12-05"))
        self.assertEqual(c["cases"]["lien"], [{"texte": "Un rendez-vous fixe chaque semaine", "origine": "proposition"}])
        self.assertIn("4 trou(s) : fais, appui, coute, rapporte", sortie)          # « avec_qui » est sans objet : pas un trou
        self.assertIn("canevas page --ouvrir", sortie)
        self.assertIn("seances-eleves · « Création de séances » · projet seances · 4 trou(s)", self.cli()[1])

    def test_temoin_un_canevas_refuse_n_ecrit_rien(self):
        for nom, brut, mot in (("seances-eleves", {**DIT, "projet": "inconnu"}, "n'est pas dans la boussole"),
                               ("seances-eleves", {**DIT, "cases": {"clients": ["x"]}}, "clés inconnues"),
                               ("seances-eleves", {**DIT, "cases": {"apporte": ["ligne 1\nligne 2"]}}, "une ligne"),
                               ("seances-eleves", {**DIT, "cases": {"apporte": [{"texte": "x", "origine": "sienne"}]}}, "origine"),
                               ("Séances", DIT, "nom court"), ("exemple", DIT, "réservé")):
            with self.subTest(mot=mot):
                code, sortie = self.cli("poser", nom, dit=brut)
                self.assertEqual(code, 2)
                self.assertIn("⛔ rien n'est écrit", sortie)
                self.assertIn(mot, sortie)
                self.assertFalse((self.d / "00-boussole/canevas").exists())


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
        self.assertIn("le compte se lira quand ta formation sera créée", sans)     # témoin : pas de formation, pas de compte inventé
        formation.main(["bases", "--racine", str(self.d), "--date", J.isoformat()])
        e = self.cli("montrer", "exemple")[1]
        self.assertIn("0 sur 6 aujourd'hui", re.sub(r"\n\s+", " ", e))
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
        self.assertEqual(d["attente"], ["Trouver un emploi"])
        self.assertEqual((len(d["cases"]), d["jour"]), (9, "5 décembre 2026"))
        self.assertIn("Création de séances pour mes élèves", html)

    def test_temoin_sans_canevas_l_exemple_seul_et_tous_les_projets_attendent(self):
        self.assertEqual(self.cli("page")[0], 0)
        d = canevas.donnees(self.d, J)
        self.assertEqual(([c["id"] for c in d["canevas"]], d["attente"]), (["exemple"], ["Mes séances", "Trouver un emploi"]))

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
        self.assertIn("`dimension` : produit · strategie", sortie)
        self.assertFalse((self.d / "00-boussole/canevas/seances-x.yml").exists())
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
        self.assertNotIn("❔", sortie)

    def test_la_page_dit_projets_puis_canevas_et_la_puce_avant_son_detail(self):
        self.cli("poser", "seances-eleves", dit={**DIT, "dimension": "produit"})
        self.cli("page")
        html = (self.d / "_vues/canevas.html").read_text(encoding="utf-8")
        for attendu in ('el("span", "", "Tes projets"), bouton("Tous les projets"', 'el("span", "", "Ses canevas")',
                        'x.texte.length <= D.puce_max ? "essentiel" : "longue"', ".case li .essentiel { font-weight:600; }", '"puce_max": 80', 'id="legende-dim"',
                        '"dimensions": [{"icone": "◆", "nom": "produit"}'):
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
