"""Sécurisation du lot 2 de la boussole, L1 (29/11/2026) : une instance existante reçoit les blocs du gabarit qui lui
manquent (`--maj-reglages`), à la fin de leur section ; ce qu'elle a reste à l'octet près ; une règle qu'elle a
supprimée exprès ne revient pas (le registre `config/regles-posees.yml`, décision du 29/11)."""
import os
import subprocess
import sys
import tempfile
import unittest
from socle_requis import requis  # noqa: E402  (le socle commun n'existe que dans le produit assemblé)
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import gabarit  # noqa: E402
import init  # noqa: E402
import droits  # noqa: E402

ECHEANCE = "Une échéance dite en une phrase"
STYLE = "« Ça me ressemble, garde-le »"


class Gabarit(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({"assistant": "Ada", "protagoniste": {"prenom": "Lou"}, "cli": "ada", "raison": "écrire",
                                  "modules": [], "priorites": ["projets"], "outil": "les-deux",
                                  "amorce": {"reponse": "J'anime un atelier de reliure.", "public": "ami"}},
                                 self.d, date(2026, 11, 30)), self.d)

    def tearDown(self):
        self.t.cleanup()

    def ancienne(self, *titres):
        """Une instance d'avant le correctif : sans registre, et sans les blocs nommés."""
        (self.d / gabarit.REGISTRE).unlink()
        for doc in gabarit.DOCS:
            f = self.d / doc
            garde = [b for _, t, b in gabarit.blocs(f.read_text(encoding="utf-8")) if t in titres]
            texte = f.read_text(encoding="utf-8")
            for b in garde:
                texte = texte.replace(b + "\n", "")
            f.write_text(texte, encoding="utf-8")

    def maj(self):
        ops, gardes = init.plan_maj_reglages(self.d)
        init.appliquer_ajout(ops, self.d)
        return ops, gardes

    def regles(self, doc):
        return [o for o in init.plan_maj_reglages(self.d)[0] if o[1] in (doc, gabarit.REGISTRE)]

    def titres(self, doc="CLAUDE.md"):
        return [t for _, t, _ in gabarit.blocs((self.d / doc).read_text(encoding="utf-8"))]

    @requis
    def test_la_creation_inscrit_les_regles_et_rien_n_est_a_refaire(self):
        self.assertIn(ECHEANCE, (self.d / gabarit.REGISTRE).read_text(encoding="utf-8"))
        self.assertEqual(self.regles("CLAUDE.md") + self.regles("AGENTS.md"), [])     # une instance neuve est à jour

    @requis
    def test_une_ancienne_instance_recoit_les_blocs_a_la_fin_de_leur_section(self):
        self.ancienne(ECHEANCE, STYLE)
        avant = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn(ECHEANCE, self.titres())                                       # témoin : il manque
        self.maj()
        apres = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        for doc in gabarit.DOCS:
            self.assertIn(ECHEANCE, self.titres(doc))
            self.assertIn(STYLE, self.titres(doc))
        self.assertIn("python3 scripts/ada.py echeance poser --dit", apres)             # rendu avec la commande de l'instance
        regles = apres.split("## Règles permanentes", 1)[1].split("\n## ", 1)[0]
        self.assertIn(ECHEANCE, regles)                                                  # dans sa section
        self.assertTrue(apres.startswith(avant.split("## Règles permanentes", 1)[0]))    # le début : intact
        self.assertEqual(self.regles("CLAUDE.md") + self.regles("AGENTS.md"), [])       # un 2ᵉ passage : rien

    @requis
    def test_un_bloc_reecrit_reste_mot_pour_mot(self):
        f = self.d / "CLAUDE.md"
        bloc = next(b for _, t, b in gabarit.blocs(f.read_text(encoding="utf-8")) if t == ECHEANCE)
        mien = f"- **{ECHEANCE}** : à ma façon, une ligne."
        f.write_text(f.read_text(encoding="utf-8").replace(bloc, mien), encoding="utf-8")
        (self.d / gabarit.REGISTRE).unlink()
        self.maj()
        texte = f.read_text(encoding="utf-8")
        self.assertIn(mien, texte)
        self.assertEqual(texte.count(f"- **{ECHEANCE}**"), 1)

    @requis
    def test_une_regle_supprimee_expres_ne_revient_pas(self):
        f = self.d / "CLAUDE.md"
        bloc = next(b for _, t, b in gabarit.blocs(f.read_text(encoding="utf-8")) if t == ECHEANCE)
        f.write_text(f.read_text(encoding="utf-8").replace(bloc + "\n", ""), encoding="utf-8")
        self.assertEqual(self.regles("CLAUDE.md"), [])                                   # inscrite : elle ne revient pas
        (self.d / gabarit.REGISTRE).unlink()
        self.assertTrue([o for o in self.regles("CLAUDE.md") if o[1] == "CLAUDE.md"])   # témoin : sans registre, elle revient

    @requis
    def test_une_section_absente_pose_le_bloc_dans_le_repli(self):
        """C-014 (30/11) : des consignes réécrites à la main n'ont plus « Règles permanentes ». Avant, le bloc était
        gardé et rien n'était écrit : l'instance ne recevait aucune règle. Il va dans « Règles de solo »."""
        self.ancienne(ECHEANCE)
        f = self.d / "CLAUDE.md"
        f.write_text(f.read_text(encoding="utf-8").replace("## Règles permanentes", "## Mes règles"), encoding="utf-8")
        debut = f.read_text(encoding="utf-8")
        ops, gardes = self.maj()
        texte = f.read_text(encoding="utf-8")
        self.assertTrue(texte.startswith(debut.rstrip("\n")))                           # le texte de l'instance : intact
        repli = texte.split(f"## {gabarit.REPLI}", 1)[1]
        self.assertIn(f"- **{ECHEANCE}**", repli)
        self.assertEqual(texte.count(f"## {gabarit.REPLI}"), 1)
        notes = [g for g in gardes if isinstance(g, gabarit.Note) and ECHEANCE in g]
        self.assertTrue(notes and "« Règles permanentes » n'existe pas" in notes[0], gardes)
        self.assertEqual(self.regles("CLAUDE.md"), [])                                   # un 2ᵉ passage : rien

    @requis
    def test_le_repli_est_reutilise_et_une_regle_retiree_ne_revient_pas(self):
        self.ancienne(ECHEANCE, STYLE)
        f = self.d / "CLAUDE.md"
        f.write_text(f.read_text(encoding="utf-8").replace("## Règles permanentes", "## Mes règles"), encoding="utf-8")
        self.maj()
        texte = f.read_text(encoding="utf-8")
        bloc = next(b for _, t, b in gabarit.blocs(texte) if t == STYLE)
        f.write_text(texte.replace(bloc + "\n", ""), encoding="utf-8")                    # retirée exprès
        self.assertEqual(self.regles("CLAUDE.md"), [])
        self.assertEqual(f.read_text(encoding="utf-8").count(f"## {gabarit.REPLI}"), 1)

    @requis
    def test_un_bloc_jamais_pose_n_est_pas_inscrit_au_registre(self):
        """Avant le 30/11, le registre inscrivait tous les titres du gabarit, posés ou non : un bloc retenu (valeur
        absente) n'aurait plus jamais été posé, même la valeur revenue."""
        self.ancienne(ECHEANCE)
        reg = {"CLAUDE.md": [], "AGENTS.md": []}
        ops = []
        gabarit.ops_regles(self.d, ROOT, {"assistant": "Ada", "prenom": "Lou"}, ["CLAUDE.md"], ops, gardes := [])
        poses = [o for o in ops if o[1] == gabarit.REGISTRE][0][2]
        self.assertNotIn(ECHEANCE, poses)                                                 # sa commande ({cli}) manque
        self.assertTrue([g for g in gardes if isinstance(g, gabarit.Note) and "non posée" in g and "cli" in g], gardes)

    @requis
    def test_doctor_compte_les_regles_absentes_puis_se_tait(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import doctor
        self.ancienne(ECHEANCE)
        lignes = doctor.diagnostic_regles(self.d, ROOT)
        self.assertEqual(len(lignes), 1)
        self.assertIn("2 règle(s) de solo absente(s)", lignes[0][1])                      # CLAUDE.md et AGENTS.md
        self.maj()
        self.assertEqual(doctor.diagnostic_regles(self.d, ROOT), [])

    @requis
    def test_la_ligne_des_modules_et_les_blocs_vont_dans_une_seule_operation(self):
        self.ancienne(ECHEANCE)
        texte = (self.d / "CLAUDE.md").read_text(encoding="utf-8")
        ops = [("remplacer", "CLAUDE.md", gabarit.modules_actifs(texte, ["core", "rangement"]))]
        gabarit.ops_regles(self.d, ROOT, gabarit.valeurs({"assistant": "Ada", "cli": "ada", "protagoniste": {"prenom": "Lou"}}),
                           ["CLAUDE.md"], ops, [])
        doc = [o for o in ops if o[1] == "CLAUDE.md"]
        self.assertEqual(len(doc), 1)
        self.assertIn("Modules actifs : core, rangement. Commande", doc[0][2])
        self.assertIn(f"- **{ECHEANCE}**", doc[0][2])

    @requis
    def test_le_plan_n_ecrit_rien(self):
        self.ancienne(ECHEANCE)
        avant = (self.d / "CLAUDE.md").read_bytes()
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"HOME": self.t.name}
        r = subprocess.run([sys.executable, str(ROOT / "socle/init.py"), str(self.d), "--maj-reglages", "--plan"],
                           capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("CLAUDE.md", r.stdout)
        self.assertEqual((self.d / "CLAUDE.md").read_bytes(), avant)
        self.assertFalse((self.d / gabarit.REGISTRE).exists())

    # S23 (30/11/2026) : une règle restée au texte d'une version passée du moteur reçoit le texte d'aujourd'hui.
    FONDS = "Sur quoi je m'appuie"

    def vieillir(self, titre=FONDS, retouche=""):
        """Remet le bloc `titre` au premier texte passé du moteur (+ `retouche`), dans les deux documents."""
        v = gabarit.valeurs({"assistant": "Ada", "cli": "ada", "protagoniste": {"prenom": "Lou"}})
        for doc in gabarit.DOCS:
            textes = sorted(gabarit.anterieures(ROOT, doc, v)[titre])
            ancien = next((x for x in textes if "fonds lectures" not in x), textes[0]) + retouche   # le plus ancien
            f = self.d / doc
            bloc = next(b for _, t, b in gabarit.blocs(f.read_text(encoding="utf-8")) if t == titre)
            f.write_text(f.read_text(encoding="utf-8").replace(bloc, ancien), encoding="utf-8")
        return ancien

    @requis
    def test_une_regle_restee_a_l_ancien_texte_du_moteur_est_mise_a_jour(self):
        ancien = self.vieillir()
        self.assertNotIn("fonds lectures", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))   # témoin
        ops, gardes = self.maj()
        for doc in gabarit.DOCS:
            texte = (self.d / doc).read_text(encoding="utf-8")
            self.assertIn("même quand Lou désigne la pièce", texte)                     # S56 : le texte d'aujourd'hui
            self.assertNotIn(ancien, texte)
            self.assertEqual(texte.count(f"- **{self.FONDS}**"), 1)
        self.assertTrue([g for g in gardes if isinstance(g, gabarit.Note) and "mise à jour" in g and self.FONDS in g], gardes)
        self.assertEqual(self.regles("CLAUDE.md") + self.regles("AGENTS.md"), [])       # un 2ᵉ passage : rien

    @requis
    def test_une_regle_ancienne_retouchee_par_l_utilisateur_reste_mot_pour_mot(self):
        mien = self.vieillir(retouche=" Et je préfère qu'on me demande avant.")
        avant = {d: (self.d / d).read_bytes() for d in gabarit.DOCS}
        ops, gardes = self.maj()
        for doc in gabarit.DOCS:
            self.assertEqual((self.d / doc).read_bytes(), avant[doc])                     # à l'octet près
        self.assertIn(mien, (self.d / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertFalse([g for g in gardes if "mise à jour" in g])

    @requis
    def test_doctor_compte_une_regle_restee_a_l_ancien_texte(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import doctor
        self.vieillir()
        self.assertEqual(len(doctor.diagnostic_regles(self.d, ROOT)), 1)
        self.maj()
        self.assertEqual(doctor.diagnostic_regles(self.d, ROOT), [])


class Atelier(unittest.TestCase):
    def test_atelier_chaque_texte_passe_d_une_regle_est_liste(self):
        """Garde de l'atelier : une règle modifiée dans un gabarit sans son ancien texte dans
        `templates/regles-anterieures.yml` n'atteindrait aucune instance existante (S23). Hors de l'atelier : sautée."""
        racine = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        rel = f"produits/{ROOT.name}/templates"
        if racine.returncode or not (Path(racine.stdout.strip()) / rel).is_dir():
            self.skipTest("hors de l'atelier : pas d'historique des gabarits")
        top = racine.stdout.strip()
        connus = __import__("yaml").safe_load((ROOT / gabarit.ANTERIEURES).read_text(encoding="utf-8")) or {}
        manque = []
        for doc in gabarit.DOCS:
            courant = {t: b for _, t, b in gabarit.blocs((ROOT / "templates" / doc).read_text(encoding="utf-8"))}
            shas = subprocess.run(["git", "-C", top, "log", "--format=%H", "--", f"{rel}/{doc}"],
                                  capture_output=True, text=True).stdout.split()
            for s in shas:
                passe = subprocess.run(["git", "-C", top, "show", f"{s}:{rel}/{doc}"], capture_output=True, text=True).stdout
                for _, t, b in gabarit.blocs(passe):
                    if t in courant and b != courant[t] and b not in ((connus.get(doc) or {}).get(t) or []):
                        manque.append(f"{doc} · {t} · {s[:7]}")
        self.assertEqual(sorted(set(manque)), [], "ajoute l'ancien texte de ces règles à templates/regles-anterieures.yml")


if __name__ == "__main__":
    unittest.main()


class DroitsEtDefauts(unittest.TestCase):
    setUp, tearDown, ancienne, titres = Gabarit.setUp, Gabarit.tearDown, Gabarit.ancienne, Gabarit.titres

    """Contributions du 01/12/2026 (un assistant créé à partir de solo) : `--maj-reglages` vérifie ses droits avant d'écrire, annonce les réglages du
    harnais, pose la règle du dossier sans la clé écrite ; `doctor` nomme le module manquant."""

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "socle/init.py"), str(self.d), "--maj-reglages", *args],
                              capture_output=True, text=True)

    @requis
    def test_c021_f1_la_regle_du_dossier_se_pose_sans_la_cle_ecrite(self):
        f = self.d / "config/instance.yml"
        f.write_text("\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if "dossier:" not in l) + "\n",
                     encoding="utf-8")
        titre = next(t for t in self.titres() if t.startswith("Le dossier de"))
        self.ancienne(titre)
        ops, gardes = init.plan_maj_reglages(self.d)
        self.assertFalse([g for g in gardes if "valeur absente" in str(g)], gardes)
        self.assertIn("CLAUDE.md", [o[1] for o in ops])
        init.appliquer_ajout(ops, self.d)
        self.assertIn("(`10-lou/`)", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))

    @requis
    def test_c020_une_ecriture_fermee_s_annonce_et_rien_n_est_ecrit(self):
        self.ancienne(ECHEANCE)
        avant = {d: (self.d / d).read_text(encoding="utf-8") for d in ("CLAUDE.md", "AGENTS.md", gabarit.REGISTRE)
                 if (self.d / d).exists()}
        (self.d / "AGENTS.md").chmod(0o444)                  # l'opération fermée n'est pas la première
        try:
            p = self.cli("--plan")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("refusé    AGENTS.md", p.stdout)
            self.assertIn("! python3 scripts/ada.py init . --maj-reglages", p.stdout)
            r = self.cli()
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("rien n'est écrit", r.stderr)
            for d, texte in avant.items():                     # témoin négatif : rien d'écrit, CLAUDE.md compris
                self.assertEqual((self.d / d).read_text(encoding="utf-8"), texte, d)
        finally:
            (self.d / "AGENTS.md").chmod(0o644)
        r = self.cli()                                          # ouvert : la même pose passe
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(ECHEANCE, (self.d / "AGENTS.md").read_text(encoding="utf-8"))

    @requis
    def test_c021_f2_les_reglages_du_harnais_s_annoncent(self):
        lignes, refus = droits.lignes_de_droits([("remplacer", ".codex/hooks.json", "{}")], self.d, "--maj-reglages")
        self.assertEqual(refus, [])
        self.assertTrue(any("réglages de ton assistant" in l and ".codex/hooks.json" in l for l in lignes), lignes)
        self.assertEqual(droits.lignes_de_droits([("remplacer", "CLAUDE.md", "x")], self.d, "--maj-reglages"), ([], []))

    @requis
    def test_c020_doctor_nomme_le_module_manquant(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import doctor
        from unittest import mock
        garde = sys.modules.get("yaml")
        sys.modules["yaml"] = None                             # un Python sans yaml
        try:
            # 07/12 : doctor compte alors par la CLI et son cache (`alignement regles`), sans relance à taper
            with mock.patch.object(doctor.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="2\n")) as lance:
                compte = doctor.diagnostic_regles(self.d, ROOT)
            self.assertEqual(lance.call_args[0][0][-2:], ["alignement", "regles"])
            self.assertEqual(len(compte), 1)
            self.assertIn("2 règle(s)", compte[0][1])
            self.assertIn("/update-assistant", compte[0][1])
            with mock.patch.object(doctor.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="0\n")):
                self.assertEqual(doctor.diagnostic_regles(self.d, ROOT), [])
            with mock.patch.object(doctor.subprocess, "run", return_value=mock.Mock(returncode=1, stdout="")):   # témoin : la CLI échoue
                r = doctor.diagnostic_regles(self.d, ROOT)
        finally:
            sys.modules["yaml"] = garde
        self.assertEqual(len(r), 1)
        self.assertIn("module `yaml` absent", r[0][1])
        self.assertIn("uv run --python 3.12 python scripts/ada.py doctor", r[0][1])
        self.assertNotIn("0 absente", r[0][1])
