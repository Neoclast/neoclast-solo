"""Mise à jour d'un moteur installé depuis une archive, sans git (socle/moteur_maj.py, 10/12/2026, fiche C-037).

Chaque comportement a son témoin qui DOIT échouer : empreinte fausse, archive abîmée, chemin qui sort, fichier du moteur
modifié chez l'utilisateur, clone git, moteur d'atelier, version plus ancienne. L'instance et les fichiers de
l'utilisateur restent identiques octet pour octet. Les archives sont fabriquées ici (la forme de produits/archive-produit.py
de l'atelier, qui ne part pas dans le produit) : un dossier racine, un manifeste `.solo-version.json`.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "scripts"))
import doctor  # noqa: E402
import moteur_maj  # noqa: E402

M = moteur_maj.MANIFESTE


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def manifeste(fichiers: dict, version: str, rang: int) -> dict:
    """fichiers : {chemin: bytes | ("lien", cible)}."""
    return {"produit": "solo", "version": version, "commit": version[-7:] * 5, "rang": rang,
            "horodatage": f"2026-12-10T{rang:02d}:00:00+00:00",
            "fichiers": {p: sha(c[1].encode()) if isinstance(c, tuple) else sha(c) for p, c in fichiers.items()}}


def archive(chemin: Path, fichiers: dict, version: str, rang: int, *, man: dict | None = None,
            extra: list[tarfile.TarInfo] | None = None) -> Path:
    with tarfile.open(chemin, "w:gz") as t:
        for p, c in sorted(fichiers.items()):
            i = tarfile.TarInfo(f"neoclast-solo/{p}")
            if isinstance(c, tuple):
                i.type, i.linkname = tarfile.SYMTYPE, c[1]
                t.addfile(i)
            else:
                i.size, i.mode = len(c), 0o755 if p.endswith(".sh") else 0o644
                t.addfile(i, io.BytesIO(c))
        corps = json.dumps(man or manifeste(fichiers, version, rang)).encode()
        i = tarfile.TarInfo(f"neoclast-solo/{M}")
        i.size = len(corps)
        t.addfile(i, io.BytesIO(corps))
        for i in extra or []:
            t.addfile(i, io.BytesIO(b"x" * i.size) if i.isfile() else None)
    return chemin


def poser_moteur(moteur: Path, fichiers: dict, version: str, rang: int) -> None:
    for p, c in fichiers.items():
        (moteur / p).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(c, tuple):
            os.symlink(c[1], moteur / p)
        else:
            (moteur / p).write_bytes(c)
    (moteur / M).write_text(json.dumps(manifeste(fichiers, version, rang)), encoding="utf-8")


def empreinte_arbre(d: Path) -> dict:
    out = {}
    for p in sorted(d.rglob("*")):
        rel = str(p.relative_to(d))
        out[rel] = ("lien", os.readlink(p)) if p.is_symlink() else sha(p.read_bytes()) if p.is_file() else "dossier"
    return out


V1 = {"README.md": b"v1\n", "scripts/lancer.sh": b"#!/bin/sh\necho 1\n", "ancien.md": b"part\n",
      ".claude/commands/vraie.md": b"cmd\n", ".claude/commands/lien.md": ("lien", "vraie.md")}
V2 = {"README.md": b"v2\n", "scripts/lancer.sh": b"#!/bin/sh\necho 2\n", "neuf.md": b"arrive\n",
      ".claude/commands/vraie.md": b"cmd\n", ".claude/commands/lien.md": ("lien", "vraie.md")}
A1, A2 = "20261210-090000-fffffff", "20261210-090000-aaaaaaa"     # même heure dans le nom : le nom n'ordonne jamais


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)
        self.moteur = self.d / "neoclast-solo"
        self.moteur.mkdir()
        poser_moteur(self.moteur, V1, A1, 5)
        (self.moteur / ".venv").mkdir()
        (self.moteur / ".venv/k").write_bytes(b"cache")
        (self.moteur / "mes-notes.md").write_bytes(b"a moi")     # hors manifeste : jamais touche
        self.instance = self.d / "assistant"
        (self.instance / ".claude/commands").mkdir(parents=True)
        os.symlink(self.moteur / ".claude/commands/vraie.md", self.instance / ".claude/commands/vraie.md")
        (self.instance / "suivi.md").write_bytes(b"mes donnees")
        self.arch = archive(self.d / "v2.tar.gz", V2, A2, 6)

    def tearDown(self):
        self._t.cleanup()

    def maj(self, source=None, **kw):
        return moteur_maj.mettre_a_jour(str(source or self.arch), self.moteur, **kw)

    def refus(self, source=None, **kw):
        avant = empreinte_arbre(self.moteur)
        with self.assertRaises(moteur_maj.Refus) as e:
            self.maj(source, **kw)
        self.assertEqual(empreinte_arbre(self.moteur), avant, "un refus n'écrit rien")
        return str(e.exception)


class Installation(Base):
    def test_trois_installations(self):
        self.assertEqual(moteur_maj.installation(self.moteur), "archive")
        atelier = self.d / "atelier"
        atelier.mkdir()
        self.assertEqual(moteur_maj.installation(atelier), "atelier")
        (atelier / ".git").mkdir()
        self.assertEqual(moteur_maj.installation(atelier), "git")

    def test_le_geste_suit_l_installation(self):
        self.assertIn("solo maj-moteur", moteur_maj.geste(self.moteur))
        self.assertIn("git pull", moteur_maj.geste(self.d))        # atelier : le texte d'avant, inchangé

    def test_temoin_clone_git_refuse(self):
        (self.moteur / ".git").mkdir()
        self.assertIn("git pull", self.refus())

    def test_temoin_moteur_d_atelier_refuse(self):
        (self.moteur / M).unlink()
        self.assertIn("pas été installé depuis une archive", self.refus())


class Pose(Base):
    def test_mise_a_jour_complete(self):
        inst = empreinte_arbre(self.instance)
        texte = self.maj()
        self.assertIn(f"{A1} → {A2}", texte)
        self.assertEqual((self.moteur / "README.md").read_bytes(), b"v2\n")
        self.assertTrue(os.access(self.moteur / "scripts/lancer.sh", os.X_OK), "le bit d exécution suit")
        self.assertFalse((self.moteur / "ancien.md").exists(), "retiré de la version")
        self.assertEqual((self.moteur / "neuf.md").read_bytes(), b"arrive\n")
        self.assertTrue((self.moteur / ".claude/commands/lien.md").is_symlink())
        self.assertEqual(moteur_maj.lire_manifeste(self.moteur)["version"], A2)
        # ce qui n'est pas au moteur publié : intact
        self.assertEqual((self.moteur / "mes-notes.md").read_bytes(), b"a moi")
        self.assertEqual((self.moteur / ".venv/k").read_bytes(), b"cache")
        self.assertEqual(empreinte_arbre(self.instance), inst, "l'instance est identique octet pour octet")
        # l'ancienne version des fichiers changés est gardée
        sauve = self.moteur / moteur_maj.SAUVEGARDES / f"avant-{A1}"
        self.assertEqual((sauve / "README.md").read_bytes(), b"v1\n")
        self.assertEqual((sauve / "ancien.md").read_bytes(), b"part\n")
        self.assertIn("PROCHAINE MARCHE", texte)

    def test_apercu_n_ecrit_rien(self):
        avant = empreinte_arbre(self.moteur)
        self.assertIn("rien n'est écrit", self.maj(ecrire=False))
        self.assertEqual(empreinte_arbre(self.moteur), avant)

    def test_meme_version_rien_a_faire(self):
        self.maj()
        avant = empreinte_arbre(self.moteur)
        self.assertIn("déjà à jour", self.maj())
        self.assertEqual(empreinte_arbre(self.moteur), avant)

    def test_le_nom_n_ordonne_jamais(self):
        # A2 a un sha « aaaaaaa » < « fffffff » : un ordre par nom refuserait cette vraie mise à jour
        self.assertIn("mis à jour", self.maj())

    def test_meme_seconde_le_rang_departage(self):
        man = manifeste(V2, A2, 6)
        man["horodatage"] = manifeste(V1, A1, 5)["horodatage"]
        self.assertIn("mis à jour", self.maj(archive(self.d / "s.tar.gz", V2, A2, 6, man=man)))

    def test_historique_neuf_le_rang_retombe(self):
        # le dépôt publié repart d'un historique neuf : rang 1, mais publié plus tard → c'est bien une mise à jour
        man = manifeste(V2, A2, 1)
        man["horodatage"] = "2026-12-11T08:00:00+00:00"
        self.assertIn("mis à jour", self.maj(archive(self.d / "h.tar.gz", V2, A2, 1, man=man)))

    def test_temoin_version_plus_ancienne_refusee(self):
        vieux = archive(self.d / "v0.tar.gz", V1, "20261209-080000-0000000", 4)
        self.assertIn("plus ancienne", self.refus(vieux))
        self.assertIn("mis à jour", self.maj(vieux, arriere=True))

    def test_pose_coupee_puis_rejouee(self):
        vrai = moteur_maj._poser_un
        appels = {"n": 0}

        def coupe(src, dst):
            appels["n"] += 1
            if appels["n"] == 2:
                raise OSError("coupure")
            vrai(src, dst)
        with mock.patch.object(moteur_maj, "_poser_un", coupe):
            with self.assertRaises(OSError):
                self.maj()
        self.assertEqual(moteur_maj.lire_manifeste(self.moteur)["version"], A1, "manifeste écrit en dernier")
        self.assertIn("mis à jour", self.maj())                      # le rejeu ne prend pas ses propres fichiers pour des retouches
        self.assertEqual((self.moteur / "README.md").read_bytes(), b"v2\n")
        self.assertEqual((self.moteur / moteur_maj.SAUVEGARDES / f"avant-{A1}" / "README.md").read_bytes(), b"v1\n")


class Temoins(Base):
    def test_empreinte_annoncee_fausse(self):
        self.assertIn("empreinte", self.refus(sha256="0" * 64))

    def test_empreinte_annoncee_juste(self):
        self.assertIn("mis à jour", self.maj(sha256=sha(self.arch.read_bytes())))

    def test_archive_tronquee(self):
        abime = self.d / "abime.tar.gz"
        abime.write_bytes(self.arch.read_bytes()[:-40])
        self.assertIn("arch", self.refus(abime))

    def test_fichier_different_de_son_manifeste(self):
        man = manifeste(V2, A2, 6)
        man["fichiers"]["README.md"] = sha(b"autre chose")
        self.assertIn("abîmée", self.refus(archive(self.d / "faux.tar.gz", V2, A2, 6, man=man)))

    def test_chemin_qui_sort(self):
        i = tarfile.TarInfo("neoclast-solo/../evil.txt")
        i.size = 3
        self.assertIn("hors du dossier", self.refus(archive(self.d / "evil.tar.gz", V2, A2, 6, extra=[i])))
        self.assertFalse((self.d / "evil.txt").exists())

    def test_lien_qui_sort(self):
        i = tarfile.TarInfo("neoclast-solo/sortie.md")
        i.type, i.linkname = tarfile.SYMTYPE, "../../etc/passwd"
        self.assertIn("lien qui sort", self.refus(archive(self.d / "lien.tar.gz", V2, A2, 6, extra=[i])))

    def test_manifeste_qui_vise_hors_du_moteur(self):
        man = manifeste(V2, A2, 6)
        man["fichiers"]["../dehors.md"] = sha(b"x")
        self.assertIn("hors du moteur", self.refus(archive(self.d / "m.tar.gz", V2, A2, 6, man=man)))

    def test_fichier_du_moteur_modifie_chez_l_utilisateur(self):
        (self.moteur / "README.md").write_bytes(b"ma retouche")
        texte = self.refus()
        self.assertIn("README.md", texte)
        self.assertEqual((self.moteur / "README.md").read_bytes(), b"ma retouche")

    def test_fichier_de_l_utilisateur_a_la_place_d_un_neuf(self):
        (self.moteur / "neuf.md").write_bytes(b"le mien")
        self.assertIn("neuf.md", self.refus())

    def test_http_refuse(self):
        self.assertIn("https", self.refus("http://exemple.invalid/a.tar.gz"))

    def test_cli(self):
        with mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(moteur_maj.main([str(self.arch), "--moteur", str(self.moteur), "--plan"]), 0)
            self.assertEqual(moteur_maj.main([str(self.d / "absente.tar.gz"), "--moteur", str(self.moteur)]), 1)


class DerniereVersion(Base):
    """Sans source : la release « Latest » du dépôt public, son empreinte lue dans son latest.json (décision « 1 », 10/12).
    Le réseau est un faux : une adresse → des octets ; toute autre adresse échoue."""

    def servir(self, pages: dict):
        vus = []

        def ouvrir(url, timeout=None):
            vus.append(url)
            if url not in pages:
                raise OSError(f"hors réseau : {url}")
            return io.BytesIO(pages[url])
        self.vus = vus
        return mock.patch.object(moteur_maj.urllib.request, "urlopen", side_effect=ouvrir)

    def pointeur(self, h: str) -> bytes:
        return json.dumps({"version": A2, "fichier": "neoclast-solo.tar.gz", "sha256": h}).encode()

    def test_adresses_fixes(self):
        self.assertTrue(moteur_maj.DERNIERE.endswith("/releases/latest/download/neoclast-solo.tar.gz"))
        self.assertTrue(moteur_maj.POINTEUR.endswith("/releases/latest/download/latest.json"))

    def test_sans_source_la_derniere_version_et_son_empreinte(self):
        corps = self.arch.read_bytes()
        with self.servir({moteur_maj.POINTEUR: self.pointeur(sha(corps)), moteur_maj.DERNIERE: corps}):
            with mock.patch("sys.stdout", new=io.StringIO()) as out:
                self.assertEqual(moteur_maj.main(["--moteur", str(self.moteur)]), 0)
        self.assertIn("mis à jour", out.getvalue())
        self.assertEqual(self.vus, [moteur_maj.POINTEUR, moteur_maj.DERNIERE], "l'empreinte d'abord, l'archive ensuite")
        self.assertEqual((self.moteur / "README.md").read_bytes(), b"v2\n")

    def test_temoin_empreinte_publiee_differente(self):
        corps = self.arch.read_bytes()
        with self.servir({moteur_maj.POINTEUR: self.pointeur("0" * 64), moteur_maj.DERNIERE: corps}):
            self.assertIn("empreinte", self.refus(moteur_maj.DERNIERE))

    def test_temoin_pointeur_illisible_rien_n_est_telecharge(self):
        with self.servir({moteur_maj.POINTEUR: b'{"version": "x"}'}):
            self.assertIn("empreinte de la dernière version illisible", self.refus(moteur_maj.DERNIERE))
        self.assertEqual(self.vus, [moteur_maj.POINTEUR])

    def test_temoin_hors_reseau(self):
        with self.servir({}):
            self.assertIn("connexion", self.refus(moteur_maj.DERNIERE))

    def test_une_empreinte_donnee_prime_sur_le_pointeur(self):
        corps = self.arch.read_bytes()
        with self.servir({moteur_maj.DERNIERE: corps}):
            self.assertIn("mis à jour", self.maj(moteur_maj.DERNIERE, sha256=sha(corps)))
        self.assertEqual(self.vus, [moteur_maj.DERNIERE])


class ProchaineMarche(Base):
    def test_doctor_dit_la_version_et_le_geste_jamais_la_marche(self):
        lignes = [l for _, l in doctor.diagnostic_installation(self.moteur)]
        self.assertTrue(any(A1 in l and "maj-moteur" in l for l in lignes))
        self.assertFalse(any("PROCHAINE MARCHE" in l for l in lignes), "doctor se lance à tout moment : pas la marche")
        self.assertEqual(doctor.diagnostic_installation(self.d), [], "moteur d'atelier : rien")
        (self.moteur / ".git").mkdir()
        self.assertEqual(doctor.diagnostic_installation(self.moteur), [], "clone git : rien")

    def test_jamais_au_premier_contact_ni_au_matin(self):
        for f in ("premier_contact.py", "brief_accueil.py", "brief.py"):
            texte = (ROOT / "socle" / f).read_text(encoding="utf-8")
            self.assertNotIn("PROCHAINE_MARCHE", texte, f)
            self.assertNotIn("moteur_maj", texte, f)
        # doctor se sert du module pour le geste, jamais de la marche
        self.assertNotIn("PROCHAINE_MARCHE", (ROOT / "scripts/doctor.py").read_text(encoding="utf-8"))

    def test_le_texte_guide_vers_github_puis_method(self):
        t = moteur_maj.PROCHAINE_MARCHE
        for mot in ("GitHub", "Product Builder IA", "contact@neoclast.com"):
            self.assertIn(mot, t)
        self.assertNotIn("lien", t, "solo est public : plus aucun lien à recevoir de NeoClast pour se mettre à jour")


if __name__ == "__main__":
    unittest.main()
