"""La clôture du mois du suivi (C-066, solo v0.1.7) : `migrer` (schéma 1 → 2) puis `cloture AAAA-MM`.

Cadre : design check Rex du 17/12. Ce qui est prouvé ici : rien n'est supprimé (anciens fichiers déplacés intacts,
ancien état copié), l'index allégé garde ce que le contrôle relit (types de preuves, dépendances, note d'une liaison),
un mois clos ne se réécrit pas, une panne remet tout en place, `archive <id>` n'écrit plus."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import init  # noqa: E402
import tracking  # noqa: E402
import cloture  # noqa: E402

REPONSES = {"assistant": "Ada", "protagoniste": {"prenom": "Lou", "nom": "Martin"}, "cli": "ada",
            "raison": "tenir mes projets", "modules": [],
            "amorce": {"reponse": "Je suis relieuse.", "public": "ami"},
            "cap": {"projets": [{"id": "atelier", "nom": "Mon atelier", "contexte": "professionnel"}]}}
JOUR = "2026-12-17"
GIT = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@exemple.fr", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@exemple.fr"}


def preuve(jour, kind="livre"):
    return {"kind": kind, "reference": "https://exemple.fr/p", "verified_at": jour, "verified_by": "Lou"}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(REPONSES, self.d, date(2026, 12, 1)), self.d)
        env = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        env.start()
        self.addCleanup(env.stop)
        e = self.etat()
        self.pol = e["execution_policy"]
        base = {"owner": "Lou", "source": "dit", "domain": "projet", "project_id": "atelier", "next_step": "fait",
                "due": {"text": "—"}, "execution_policy": self.pol, "review": {"trigger": "prochaine_routine"}}
        (self.d / "demandes").mkdir(exist_ok=True)
        (self.d / "demandes/n1.md").write_text("# note\n", encoding="utf-8")
        (self.d / "journal").mkdir(exist_ok=True)
        (self.d / "journal/r1.md").write_text("# reçu\n", encoding="utf-8")
        self.anciens = {
            "ACT-SITE": ("action", {**base, "id": "ACT-SITE", "title": "Site", "status": "terminee",
                                    "evidence": [preuve("2026-11-20", "publication_verifiee")]}),
            "ACT-DEVIS": ("action", {**base, "id": "ACT-DEVIS", "title": "Devis", "status": "abandonnee",
                                     "evidence": [preuve("2026-12-05")]}),
            "LIA-1": ("liaison", {**base, "id": "LIA-1", "status": "traite", "note": "demandes/n1.md",
                                  "receipt": "journal/r1.md", "action_ids": ["ACT-SITE"]}),
        }
        for ident, (kind, objet) in self.anciens.items():      # des archives au schéma 1, comme chez une instance
            texte = tracking.json_text(objet)
            (self.d / f"suivi/archives/{ident}.json").parent.mkdir(parents=True, exist_ok=True)
            (self.d / f"suivi/archives/{ident}.json").write_text(texte, encoding="utf-8")
            r = {"id": ident, "kind": kind, "status": objet["status"], "project_id": "atelier",
                 "path": f"suivi/archives/{ident}.json", "sha256": hashlib.sha256(texte.encode()).hexdigest(),
                 "evidence": objet.get("evidence", []), "dependencies": []}
            if kind == "liaison":
                r["note"] = objet["note"]
            e["archives"].append(r)
        e["actions"].append({**base, "id": "ACT-SUITE", "title": "Suite", "status": "prete", "next_step": "annoncer",
                             "dependencies": [{"action_id": "ACT-SITE", "requirement": "publication_verifiee"}]})
        self.poser(e)
        self.git("init", "-q")
        self.commit()

    def tearDown(self):
        self.t.cleanup()

    def etat(self):
        return json.loads((self.d / "suivi/etat.json").read_text(encoding="utf-8"))

    def poser(self, e):
        tracking.save(self.d, e, date.fromisoformat(JOUR))

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.d), *args], check=True, capture_output=True, env={**os.environ, **GIT})

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "point de retour", "--allow-empty")

    def jouer(self, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        script = "socle/cloture.py" if args[:1] in (("migrer",), ("cloture",)) else "socle/tracking.py"
        return subprocess.run([sys.executable, script, "--date", JOUR, *args], cwd=self.d,
                              capture_output=True, text=True, env=e)

    def ok(self, *args):
        r = self.jouer(*args)
        self.assertEqual(r.returncode, 0, f"{args}\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
        return r.stdout

    def photo(self):
        return {str(p.relative_to(self.d)): p.read_bytes() for p in (self.d / "suivi").rglob("*") if p.is_file()}

    def jouer_le(self, jour, *args):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        return subprocess.run([sys.executable, "socle/cloture.py", "--date", jour, *args], cwd=self.d,
                              capture_output=True, text=True, env=e)


class Cloture(Base):
    def test_essai_n_ecrit_rien_et_range_par_mois(self):
        avant = self.photo()
        sortie = self.ok("migrer", "--essai")
        self.assertEqual(self.photo(), avant)
        self.assertIn("2026-11 : 1", sortie)
        self.assertIn("2026-12 : 1", sortie)
        self.assertIn("sans-date : 1", sortie)          # la liaison n'a ni preuve ni décision : aucune date inventée
        self.assertIn("identique ✅", sortie)

    def test_migrer_ne_supprime_rien_et_garde_le_controle(self):
        originaux = {i: (self.d / f"suivi/archives/{i}.json").read_bytes() for i in self.anciens}
        self.ok("migrer")
        e = self.etat()
        self.assertEqual(e["schema_version"], 2)
        self.assertEqual({f["path"] for f in e["archive_files"]},
                         {"suivi/archives/2026-11.json", "suivi/archives/2026-12.json", "suivi/archives/sans-date.json"})
        for i, octets in originaux.items():                 # déplacés intacts, jamais supprimés
            self.assertEqual((self.d / f"suivi/archives/v1/{i}.json").read_bytes(), octets)
            self.assertFalse((self.d / f"suivi/archives/{i}.json").exists())
        copie = [s for s in e["snapshots"] if s["purpose"] == "copie_avant_migration_schema2"][0]
        self.assertEqual(json.loads((self.d / copie["path"]).read_text())["schema_version"], 1)
        site = {r["id"]: r for r in e["archives"]}["ACT-SITE"]
        self.assertEqual((site["proof_kinds"], site["closed_on"], site["closed_on_source"]),
                         (["publication_verifiee"], "2026-11-20", "preuve"))
        self.assertNotIn("evidence", site)
        self.assertEqual({r["id"]: r for r in e["archives"]}["LIA-1"]["note"], "demandes/n1.md")
        self.ok("check", "--integrity")
        self.assertEqual(json.loads(self.ok("status"))["blocages"], {})   # la dépendance à preuve tient toujours
        self.assertEqual(json.loads(self.ok("show", "ACT-SITE", "--history")), self.anciens["ACT-SITE"][1])

    def test_temoins_de_l_index_allege(self):
        self.ok("migrer")
        e = self.etat()
        {r["id"]: r for r in e["archives"]}["ACT-SITE"]["proof_kinds"] = []
        (self.d / "suivi/etat.json").write_text(tracking.json_text(e), encoding="utf-8")
        r = self.jouer("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ACT-SUITE : action exécutable/terminée malgré dépendance non satisfaite", r.stderr)
        e = self.etat()
        {r["id"]: r for r in e["archives"]}["ACT-SITE"]["proof_kinds"] = ["publication_verifiee"]
        del {r["id"]: r for r in e["archives"]}["LIA-1"]["note"]
        (self.d / "suivi/etat.json").write_text(tracking.json_text(e), encoding="utf-8")
        r = self.jouer("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Note non indexée : demandes/n1.md", r.stderr)

    def test_une_archive_modifiee_est_vue_avant_d_etre_lue(self):
        self.ok("migrer")
        f = self.d / "suivi/archives/2026-11.json"
        f.write_text(f.read_text().replace("Site", "Sitre"), encoding="utf-8")
        r = self.jouer("show", "ACT-SITE", "--history")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Archive absente ou modifiée", r.stderr)

    def test_migrer_exige_un_point_de_retour(self):
        (self.d / "brouillon.md").write_text("en cours\n", encoding="utf-8")
        avant = self.photo()
        r = self.jouer("migrer")
        self.assertEqual(r.returncode, 1)
        self.assertIn("commite d'abord", r.stderr)
        self.assertEqual(self.photo(), avant)

    def test_une_panne_remet_tout_en_place(self):
        avant = self.photo()
        with mock.patch.object(tracking, "save", side_effect=tracking.Invalid("panne simulée")):
            with self.assertRaises(tracking.Invalid):
                cloture.migrer(self.d, today=date.fromisoformat(JOUR))
        self.assertEqual(self.photo(), avant)

    def test_cloture_un_mois_une_fois_avec_rattrapage(self):
        r = self.jouer("cloture", "2026-12")
        self.assertEqual(r.returncode, 1)
        self.assertIn("migrer --essai", r.stderr)               # schéma 1 : migrer d'abord
        self.ok("migrer")
        e = self.etat()
        [a for a in e["actions"] if a["id"] == "ACT-SUITE"][0].update(status="terminee", evidence=[preuve(JOUR)])
        self.poser(e)
        self.assertEqual([a for a in self.etat()["actions"] if a["id"] == "ACT-SUITE"][0]["closed_on"], JOUR)
        # C-073 A : la migration du 17 a rangé le début de décembre sans le clore ; sa vraie clôture le complète
        r = self.jouer_le("2026-12-31", "cloture", "2026-11")   # témoin : un mois fini avant la migration reste clos
        self.assertEqual(r.returncode, 1)
        self.assertIn("déjà clos", r.stderr)
        avant = self.photo()
        r = self.jouer_le("2026-12-31", "cloture", "2026-12", "--essai")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 à archiver", r.stdout)
        self.assertIn("1 déjà rangées par la migration", r.stdout)
        self.assertIn("🟢 1 terminées · ⚪ 1 abandonnées", r.stdout)            # le mois entier, pas sa seconde moitié
        self.assertEqual(self.photo(), avant)
        r = self.jouer_le("2026-12-31", "cloture", "2026-12")
        self.assertEqual(r.returncode, 0, r.stderr)
        dec = json.loads((self.d / "suivi/archives/2026-12.json").read_text(encoding="utf-8"))
        self.assertEqual((sorted(dec["objets"]), dec["fiche"]["terminees"]), (["ACT-DEVIS", "ACT-SUITE"], 1))
        self.assertEqual([f["count"] for f in self.etat()["archive_files"] if f["path"].endswith("2026-12.json")], [2])
        self.ok("check", "--integrity")
        r = self.jouer_le("2026-12-31", "cloture", "2026-12")   # clos pour de bon : écrit une fois
        self.assertEqual(r.returncode, 1)
        self.assertIn("déjà clos", r.stderr)
        e = self.etat()                                          # un règlement tardif de décembre
        base = {k: v for k, v in self.anciens["ACT-DEVIS"][1].items() if k not in ("evidence", "closed_on")}
        e["actions"].append({**base, "id": "ACT-TARD", "title": "Tard", "status": "terminee", "evidence": [preuve(JOUR)]})
        self.poser(e)
        self.assertEqual(self.jouer_le(JOUR, "cloture", "2027-01").returncode, 1)   # mois pas commencé
        avant = self.photo()
        r = self.jouer_le("2027-01-31", "cloture", "2027-01", "--essai")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1 à archiver", r.stdout)
        self.assertIn("dont 1 réglées avant 2027-01", r.stdout)
        self.assertEqual(self.photo(), avant)
        r = self.jouer_le("2027-01-31", "cloture", "2027-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        e = self.etat()
        self.assertEqual(e["actions"], [])
        rec = {x["id"]: x for x in e["archives"]}["ACT-TARD"]
        self.assertEqual((rec["path"], rec["rattrape_de"], rec["closed_on"]),
                         ("suivi/archives/2027-01.json", "2026-12", JOUR))
        self.ok("check", "--integrity")
        r = self.jouer_le("2027-01-31", "cloture", "2027-01")   # écrit une fois
        self.assertEqual(r.returncode, 1)
        self.assertIn("déjà clos", r.stderr)

    def test_la_commande_de_l_assistant_route_vers_la_cloture(self):
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        r = subprocess.run([sys.executable, "scripts/ada.py", "migrer", "--essai"], cwd=self.d, capture_output=True,
                           text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("Essai à blanc", r.stdout)

    def test_archive_a_l_unite_n_ecrit_plus(self):
        avant = self.photo()
        r = self.jouer("archive", "ACT-SUITE")
        self.assertEqual(r.returncode, 1)
        self.assertIn("clôture du mois", r.stderr)
        self.assertEqual(self.photo(), avant)


class FicheEtMatin(Base):
    """Lot 1b : la fiche du mois, la courbe, le rappel au /weekly-routine, les reportées depuis trois mois au matin."""

    def ajouter(self, ident, ouverte, statut="prete", **plus):
        e = self.etat()
        e["actions"].append({"owner": "Lou", "source": "dit", "domain": "projet", "project_id": "atelier",
                             "next_step": "avancer", "due": {"text": "—"}, "execution_policy": self.pol,
                             "review": {"trigger": "prochaine_routine"}, "id": ident, "title": f"Titre {ident}",
                             "status": statut, "opened_on": ouverte, **plus})
        self.poser(e)

    def test_fiche_du_mois_et_courbe(self):
        self.ok("migrer")
        for i, ouverte in enumerate(("2026-09-02", "2026-12-03", "2027-01-05")):
            self.ajouter(f"ACT-V{i}", ouverte)
        e = self.etat()
        [a for a in e["actions"] if a["id"] == "ACT-SUITE"][0].update(status="terminee", evidence=[preuve(JOUR)])
        [a for a in e["actions"] if a["id"] == "ACT-V2"][0].update(status="abandonnee", evidence=[preuve("2027-01-09")])
        e["actions"][-1]["closed_on"] = "2027-01-09"
        self.poser(e)
        self.ajouter("ACT-V3", "2026-12-10", statut="terminee", evidence=[preuve("2027-01-08")], closed_on="2027-01-08")
        r = self.jouer_le("2027-01-31", "cloture", "2027-01")
        self.assertEqual(r.returncode, 0, r.stderr)
        fm = json.loads((self.d / "suivi/archives/2027-01.json").read_text())["fiche"]
        self.assertEqual((fm["terminees"], fm["abandonnees"], fm["reportees"], fm["nouvelles"], fm["rattrapees"]),
                         (1, 1, 2, 1, 1))
        self.assertEqual(fm["reportees_3_mois"], ["ACT-V0"])          # ouverte en septembre, encore là fin janvier
        self.assertEqual(fm["ouvertes_debut"], 3)          # 2 reportées + 1 terminée + 1 abandonnée - 1 nouvelle
        courbe = self.jouer_le("2027-01-31", "cloture", "--bilan").stdout
        self.assertIn("2026-11 · 🟢 1 terminées", courbe)              # mois de la migration : reconstitué
        self.assertIn("2027-01 · 🟢 1 terminées · ⚪ 1 abandonnées · 🔴 2 reportées (dont 1 depuis 3 mois)", courbe)

    def test_rappel_au_premier_hebdo_du_mois(self):
        self.assertIn("migrer --essai", cloture.rappel(self.d, date(2027, 1, 4)))
        self.ok("migrer")
        self.assertIsNone(cloture.rappel(self.d, date(2027, 1, 4)))     # décembre écrit par la migration
        self.assertIn("2027-01 n'est pas clos : `python3 scripts/ada.py cloture 2027-01 --essai`",
                      cloture.rappel(self.d, date(2027, 2, 2)))
        import hebdo
        self.assertIn("📦 MOIS       2027-01 n'est pas clos", hebdo.ecran(hebdo.releve(self.d, date(2027, 2, 2), False)))

    def test_au_matin_les_trois_plus_anciennes_a_trancher(self):
        for i, ouverte in enumerate(("2026-08-01", "2026-09-01", "2026-09-02", "2026-09-03", "2026-12-01")):
            self.ajouter(f"ACT-M{i}", ouverte)
        self.ajouter("ACT-BLOQ", "2026-07-01", statut="bloquee")
        self.ajouter("ACT-SANS", None)
        bloc = cloture.au_matin(self.d, date(2026, 12, 18), {"echeances": []})
        quoi = [e["quoi"] for e in bloc["echeances"]]
        self.assertEqual(len(quoi), 4, quoi)
        self.assertIn("ouverte depuis 2026-08 : Titre ACT-M0 — faire ou abandonner", quoi[0])
        self.assertIn("et 1 autre(s) reportée(s) depuis trois mois", quoi[3])
        self.assertFalse(any("BLOQ" in q or "SANS" in q or "M4" in q for q in quoi))
        (self.d / "suivi/etat.json").write_text("{", encoding="utf-8")
        self.assertEqual(cloture.au_matin(self.d, date(2026, 12, 18), {"echeances": []}), {"echeances": []})

    def test_le_matin_recoit_les_reportees(self):
        # brief.py est gelé à 899 lignes : le crochet tient dans la ligne du bloc ③, après celui du registre (C-036 F).
        self.ajouter("ACT-VIEILLE", "2026-08-01")
        (self.d / "vide.json").write_text("{}", encoding="utf-8")
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d), "HOME": self.t.name}
        r = subprocess.run([sys.executable, "socle/brief.py", "--date", "2026-12-18", "--fixtures", "vide.json"],
                           cwd=self.d, capture_output=True, text=True, env=e)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertIn("ouverte depuis 2026-08 : Titre ACT-VIEILLE — faire ou abandonner", r.stdout)

    def test_une_adresse_web_n_est_pas_un_fichier_introuvable(self):
        self.ajouter("ACT-WEB", "2026-12-01", local_refs=["https://exemple.fr/page"])
        self.ok("check", "--integrity")


if __name__ == "__main__":
    unittest.main()
