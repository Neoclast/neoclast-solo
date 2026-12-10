"""La vidéo, niveau découverte (20/11/2026) : un sujet tiré de l'instance, un script contrôlé (accroche d'abord,
scènes courtes), validé par l'utilisateur seulement ; jamais publié par l'assistant."""
import base64
import json
import os
import wave
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import outils  # noqa: E402
import test_init  # noqa: E402
import video  # noqa: E402
import video_fiche  # noqa: E402
import video_fournisseurs  # noqa: E402
import video_rendu  # noqa: E402

J = date(2026, 11, 20)
JPEG = b"\xff\xd8\xff\xe0fausse-image"
PNG = b"\x89PNG\r\n\x1a\nfausse-image"
BON = {"titre": "Pourquoi je note tout", "format": "vertical_9_16", "fps": 30,
       "scenes": [{"role": "accroche", "duree": 2.5, "texte": "J'ai perdu un client pour un mail oublié."},
                  {"role": "corps", "duree": 4, "texte": "Depuis, chaque échange a sa fiche."},
                  {"role": "corps", "duree": 4, "texte": "Et une relance datée."},
                  {"role": "appel", "duree": 3, "texte": "Et toi, où notes-tu tes relances ?"}]}


class Base(unittest.TestCase):
    MODULES = ["video"]

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan({**test_init.REP, "modules": self.MODULES, "priorites": ["projets"],
                                  "comptes": test_init.REP["comptes"] if "pipeline" in self.MODULES else None},
                                 self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.l = video_fiche.loi(self.d)

    def tearDown(self):
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def script(self, slug, m):
        (self.d / "videos" / slug / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")

    def issues(self, *e, jour=J):
        return video.appliquer(self.d, list(e), jour)


class Manifest(Base):
    def test_le_bon_passe(self):
        self.assertEqual(video_fiche.valider_manifest(BON, self.l), [])
        self.assertEqual(video_fiche.duree(BON), 13.5)

    def test_temoin_scene_de_six_secondes(self):
        m = json.loads(json.dumps(BON))
        m["scenes"][1]["duree"] = 6
        self.assertTrue(any("6 s" in e for e in video_fiche.valider_manifest(m, self.l)))

    def test_temoin_scene_un_sans_accroche(self):
        m = json.loads(json.dumps(BON))
        m["scenes"][0]["role"] = "corps"
        self.assertTrue(any("accroche" in e for e in video_fiche.valider_manifest(m, self.l)))

    def test_temoins_texte_format_couleur_total(self):
        m = json.loads(json.dumps(BON))
        m["scenes"][2]["texte"] = "x" * 91
        m["format"] = "cinema"
        m["couleurs"] = {"fond": "noir"}
        m["scenes"] += [{"role": "corps", "duree": 4, "texte": "encore"}] * 13          # 13,5 + 52 > 60 s
        err = " | ".join(video_fiche.valider_manifest(m, self.l))
        for motif in ("91 caractères", "format", "couleur", "au total"):
            self.assertIn(motif, err)
        self.assertEqual(video_fiche.valider_manifest({"format": "carre", "scenes": []}, self.l), ["`scenes` : au moins une scène"])


class Parcours(Base):
    def test_du_sujet_au_script_valide(self):
        d = video.nouvelle(self.d, "note-tout", "Pourquoi je note tout", "linkedin", J)
        fm, _ = video_fiche.lire(d / "video.md")
        self.assertEqual((fm["statut"], fm["format"], fm["niveau"]), ("brouillon", "vertical_9_16", "decouverte"))
        self.assertEqual(video.verifier(self.d, J)[0], [])                         # brouillon sans script : réserve
        self.assertTrue(video.verifier(self.d, J)[1])
        self.script("note-tout", BON)
        self.assertEqual(self.issues({"slug": "note-tout", "issue": "script_valide"}), ["note-tout"])
        self.assertEqual(video_fiche.lire(d / "video.md")[0]["statut"], "script_valide")
        self.assertEqual(video.verifier(self.d, J), ([], [], {"videos": 1, "publiees": 0}))

    def test_temoin_script_refuse_rien_n_est_ecrit(self):
        d = video.nouvelle(self.d, "note-tout", "Pourquoi je note tout", "linkedin", J)
        avant = (d / "video.md").read_text(encoding="utf-8")
        with self.assertRaisesRegex(video.Refus, "manifest.json absent"):
            self.issues({"slug": "note-tout", "issue": "script_valide"})
        mauvais = json.loads(json.dumps(BON))
        mauvais["scenes"][0]["duree"] = 6
        self.script("note-tout", mauvais)
        with self.assertRaisesRegex(video.Refus, "6 s"):
            self.issues({"slug": "note-tout", "issue": "script_valide"})
        self.assertEqual((d / "video.md").read_text(encoding="utf-8"), avant)
        self.assertEqual(video.main(["valider", "note-tout", "--racine", str(self.d)]), 1)

    def test_temoin_jamais_publiee_par_l_assistant(self):
        video.nouvelle(self.d, "note-tout", "Pourquoi je note tout", "linkedin", J)
        self.script("note-tout", BON)
        self.issues({"slug": "note-tout", "issue": "script_valide"})
        with self.assertRaisesRegex(video.Refus, "rendue"):                       # pas rendue : pas publiable
            self.issues({"slug": "note-tout", "issue": "publiee", "date": "2026-11-21", "lien": "https://x"}, jour=date(2026, 11, 21))

    def test_done_voit_un_script_valide_abime(self):
        video.nouvelle(self.d, "note-tout", "Pourquoi je note tout", "x", J)
        self.script("note-tout", BON)
        self.issues({"slug": "note-tout", "issue": "script_valide"})
        abime = json.loads(json.dumps(BON))
        abime["scenes"][0]["role"] = "corps"
        self.script("note-tout", abime)
        self.assertTrue(any("accroche" in b for b in video.verifier(self.d, J)[0]))

    def test_temoins_nouvelle(self):
        video.nouvelle(self.d, "a", "Un", "linkedin", J)
        for args, motif in ((("a", "Un", "linkedin"), "existe déjà"), (("B C", "Un", "linkedin"), "minuscules"),
                            (("b", "Un", "myspace"), "canal"), (("b", " ", "linkedin"), "titre")):
            with self.assertRaisesRegex(video.Refus, motif):
                video.nouvelle(self.d, *args, J)
        with self.assertRaisesRegex(video.Refus, "source"):
            video.nouvelle(self.d, "c", "Un", "linkedin", J, source="40-catalogue/rien.md")

    def test_abandon_exige_une_raison(self):
        video.nouvelle(self.d, "a", "Un", "linkedin", J)
        with self.assertRaisesRegex(video.Refus, "raison"):
            self.issues({"slug": "a", "issue": "abandonnee"})
        self.issues({"slug": "a", "issue": "abandonnee", "raison": "ne tient pas en 15 s"})
        self.assertEqual(video.verifier(self.d, J)[0], [])

    def test_les_outils_de_la_video(self):
        self.assertEqual(outils.usages(self.d, "video"), ["rendu", "voix"])
        v = {x["thematique"]: x for x in outils.veille(self.d, J)}                # /video installée : rendu et voix suivis
        self.assertEqual((list(v), v["rendu"]["due"], v["voix"]["due"]), (["rendu", "voix"], False, False))
        self.assertTrue(outils.veille(self.d, date(2026, 12, 21))[0]["due"])       # 31 j après le relevé du moteur
        self.assertEqual(outils.resume_matin(outils.veille(self.d, J)), "")         # rien de dû : aucune ligne au matin
        self.assertEqual(outils.choisir(self.d, "rendu", "initier", J)["outils"][0]["id"], "remotion")


class Rendu(Base):
    """Le rendu est simulé ici (aucun Node, aucun réseau dans les bancs) ; le vrai MP4 se prouve sur une instance jetable."""

    def setUp(self):
        super().setUp()
        self.appels = []
        video.nouvelle(self.d, "note-tout", "Pourquoi je note tout", "linkedin", J)
        self.script("note-tout", BON)

    def faux(self, node="v24.14.1", installe=True, rendu_ok=True):
        def lancer(cmd, cwd):
            self.appels.append(cmd)
            if cmd[0] == "node":
                if node is None:
                    raise FileNotFoundError("node")
                return 0, node
            if cmd[0] == "npm":
                installer_faux(self.d)
                return 0, "added"
            if rendu_ok:
                Path(cmd[5]).write_bytes(b"\x00\x00\x00\x18ftypmp42")
            return (0 if rendu_ok else 1), "rendu"
        if installe:
            installer_faux(self.d)
        return lancer

    def valider(self):
        self.issues({"slug": "note-tout", "issue": "script_valide"})

    def test_du_script_valide_au_mp4(self):
        self.valider()
        s = video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        self.assertEqual(s, self.d / "videos/note-tout/video.mp4")
        fm, _ = video_fiche.lire(self.d / "videos/note-tout/video.md")
        self.assertEqual((fm["statut"], fm["rendu"], fm["duree_rendue"]), ("rendue", "videos/note-tout/video.mp4", 13.5))
        p = json.loads((self.d / "videos/note-tout/props.json").read_text(encoding="utf-8"))
        self.assertEqual((p["largeur"], p["hauteur"], p["couleurs"]["accent"]), (1080, 1920, "#F2B705"))
        self.assertTrue((self.d / video_rendu.RENDU / "src/ShortVertical.tsx").is_file())
        self.assertIn("rendu-video/node_modules/", (self.d / ".gitignore").read_text(encoding="utf-8"))
        self.assertEqual(video.verifier(self.d, J)[0], [])
        self.assertEqual(outils.agregat(self.d)["rendu"]["remotion"]["unites"], {"secondes rendues": 13.5})   # mesuré
        self.issues({"slug": "note-tout", "issue": "publiee", "date": "2026-11-21", "lien": "https://exemple.org/p"},
                    jour=date(2026, 11, 21))
        self.assertEqual(video.verifier(self.d, J)[2]["publiees"], 1)

    def test_temoin_script_non_valide_rien_n_est_lance(self):
        with self.assertRaisesRegex(video.Refus, "script validé"):
            video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        self.assertEqual(self.appels, [])

    def test_temoin_manifest_invalide_rien_n_est_lance(self):
        self.valider()
        mauvais = json.loads(json.dumps(BON))
        mauvais["scenes"][0]["duree"] = 6
        self.script("note-tout", mauvais)
        with self.assertRaisesRegex(video.Refus, "6 s"):
            video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        self.assertEqual(self.appels, [])
        self.assertFalse((self.d / "videos/note-tout/video.mp4").exists())

    def test_temoin_sans_node(self):
        self.valider()
        for node in (None, "v18.20.0"):
            with self.assertRaisesRegex(video.Refus, "Node.js"):
                video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux(node=node, installe=False))
        self.assertFalse(any(c[0] in ("npm", "npx") for c in self.appels))

    def test_temoin_premier_rendu_sans_accord_aucun_telechargement(self):
        self.valider()
        with self.assertRaisesRegex(video.Refus, "--installer"):
            video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux(installe=False))
        self.assertFalse(any(c[0] in ("npm", "npx") for c in self.appels))
        video_rendu.rendu(self.d, "note-tout", J, installer=True, lancer=self.faux(installe=False))
        self.assertEqual([c[0] for c in self.appels if c[0] != "node"], ["npm", "npx"])
        self.assertEqual([c[:2] for c in self.appels if c[0] == "npm"], [["npm", "ci"]])   # le lockfile du gabarit fige tout
        self.assertTrue((self.d / video_rendu.RENDU / "package-lock.json").is_file())

    def test_temoin_rendu_rate_l_etat_ne_bouge_pas(self):
        self.valider()
        with self.assertRaisesRegex(video.Refus, "aucun MP4"):
            video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux(rendu_ok=False))
        self.assertEqual(video_fiche.lire(self.d / "videos/note-tout/video.md")[0]["statut"], "script_valide")

    def test_done_refuse_rendue_sans_mp4(self):
        self.valider()
        video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        (self.d / "videos/note-tout/video.mp4").unlink()
        self.assertTrue(any("video.mp4" in b for b in video.verifier(self.d, J)[0]))

    def test_le_gabarit_retouche_n_est_jamais_ecrase(self):
        self.valider()
        video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        p = self.d / video_rendu.RENDU / "src/ShortVertical.tsx"
        p.write_text("// ma charte", encoding="utf-8")
        g = video_rendu.poser_gabarit(self.d)
        self.assertEqual((g["gardes"], p.read_text(encoding="utf-8")), (["src/ShortVertical.tsx"], "// ma charte"))

    def test_le_gabarit_intact_suit_le_moteur(self):
        from unittest import mock
        self.valider()
        video_rendu.rendu(self.d, "note-tout", J, lancer=self.faux())
        with tempfile.TemporaryDirectory() as autre:                               # un moteur plus récent
            neuf = Path(autre) / "gabarit"
            import shutil
            shutil.copytree(video_rendu.GABARIT, neuf)
            (neuf / "src/ShortVertical.tsx").write_text("// version suivante du moteur", encoding="utf-8")
            with mock.patch.object(video_rendu, "GABARIT", neuf):
                g = video_rendu.poser_gabarit(self.d)
        self.assertEqual(g["mis_a_jour"], ["src/ShortVertical.tsx"])
        self.assertEqual((self.d / video_rendu.RENDU / "src/ShortVertical.tsx").read_text(encoding="utf-8"), "// version suivante du moteur")


class Initiation(Base):
    def test_la_premiere_video_ouvre_la_formation_une_seule_fois(self):
        f = self.d / "formations/video"
        self.assertFalse(f.exists())
        video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        fm, _ = video.formation.lire(f / "README.md")
        self.assertEqual((fm["sujet"], fm["niveau"], fm["statut"]), ("vidéo", "decouverte", "en_cours"))
        ex = (f / "exercices/01-exercice.md").read_text(encoding="utf-8")
        self.assertIn("videos/premiere/", ex)
        self.assertIn(video.formation.RESULTAT_VIDE, ex)
        avant = (f / "README.md").read_text(encoding="utf-8")
        video.nouvelle(self.d, "deuxieme", "Ma deuxième", "linkedin", J)          # témoin : jamais recréée
        self.assertEqual((f / "README.md").read_text(encoding="utf-8"), avant)
        self.assertIn("videos/premiere/", (f / "exercices/01-exercice.md").read_text(encoding="utf-8"))

    def rendre_premiere(self):
        if not (self.d / "videos/premiere").exists():
            video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        self.script("premiere", BON)
        self.issues({"slug": "premiere", "issue": "script_valide"})
        fm, corps = video_fiche.lire(self.d / "videos/premiere/video.md")                 # le rendu réel est prouvé à part
        (self.d / "videos/premiere/video.mp4").write_bytes(b"mp4")
        (self.d / "videos/premiere/video.md").write_text(video_fiche.rendre(fm | {"statut": "rendue"}, corps), encoding="utf-8")

    def test_monter_de_niveau_seulement_apres_seance_et_video(self):
        video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        with self.assertRaisesRegex(video.Refus, "séance notée.*vidéo rendue"):    # témoin : ni l'un ni l'autre
            video.monter(self.d, "guide", J)
        video.formation.seance(self.d, "video", 40, "pas encore", J, type_="exercice")
        self.rendre_premiere()
        with self.assertRaisesRegex(video.Refus, "60/100"):                        # témoin : séance trop faible
            video.monter(self.d, "guide", J)
        video.formation.seance(self.d, "video", 80, "accroche, scènes courtes", J, type_="exercice")
        with self.assertRaisesRegex(video.Refus, "un niveau à la fois"):
            video.monter(self.d, "autonome", J)
        self.assertIn("voix", video.monter(self.d, "guide", J))
        self.assertTrue(video_fiche.niveau_atteint(self.d, "guide"))
        self.assertFalse(video_fiche.niveau_atteint(self.d, "autonome"))
        e = video_fiche.etat_niveau(self.d)                                              # au niveau guide, tout est à refaire
        self.assertEqual((e["niveau"], e["suivant"], len(e["manque"])), ("guide", "autonome", 2))

    def test_les_videos_prennent_le_niveau_de_la_formation(self):
        video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        video.formation.seance(self.d, "video", 80, "accroche, scènes courtes", J, type_="exercice")
        self.rendre_premiere()
        video.monter(self.d, "guide", J)
        d = video.nouvelle(self.d, "deuxieme", "Ma deuxième", "linkedin", J)
        self.assertEqual(video_fiche.lire(d / "video.md")[0]["niveau"], "guide")
        d = video.nouvelle(self.d, "troisieme", "Ma troisième", "linkedin", J, niveau="decouverte")   # dit = gardé
        self.assertEqual(video_fiche.lire(d / "video.md")[0]["niveau"], "decouverte")

    def test_la_seance_se_note_et_done_formation_passe(self):
        video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        self.assertEqual(video.formation.seance(self.d, "video", 80, "l'accroche d'abord, des scènes de 4 s au plus", J,
                                                type_="exercice"), 1)
        self.assertEqual(video.formation.verifier(self.d, J)[0], [])


def installer_faux(d: Path):
    """Ce que `npm install` laisse quand il va au bout : le paquet et le lockfile écrit en dernier."""
    nm = d / video_rendu.RENDU / "node_modules"
    (nm / "remotion").mkdir(parents=True, exist_ok=True)
    (nm / "remotion/package.json").write_text("{}", encoding="utf-8")
    (nm / ".package-lock.json").write_text("{}", encoding="utf-8")


def wav(p: Path, secondes: float):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
        w.writeframes(b"\x00\x00" * int(8000 * secondes))


# La forme de la réponse documentée (elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps, lue le
# 20/11/2026) : alignement PAR CARACTÈRE. Fixture du format documenté ; l'appel réel se prouve avec un compte.
def reponse_elevenlabs(texte: str, pas: float = 0.06) -> dict:
    return {"audio_base64": base64.b64encode(b"ID3fausse-voix").decode(),
            "alignment": {"characters": list(texte),
                          "character_start_times_seconds": [round(i * pas, 3) for i in range(len(texte))],
                          "character_end_times_seconds": [round((i + 1) * pas, 3) for i in range(len(texte))]},
            "normalized_alignment": {}}


class Voix(Base):
    def setUp(self):
        super().setUp()
        video.nouvelle(self.d, "premiere", "Ma première", "linkedin", J)
        self.script("premiere", BON)

    def guide(self):
        video.formation.seance(self.d, "video", 80, "accroche, scènes courtes", J, type_="exercice")
        fm, corps = video_fiche.lire(self.d / "videos/premiere/video.md")
        (self.d / "videos/premiere/video.mp4").write_bytes(b"mp4")
        (self.d / "videos/premiere/video.md").write_text(video_fiche.rendre(fm | {"statut": "rendue"}, corps), encoding="utf-8")
        video.monter(self.d, "guide", J)
        video.nouvelle(self.d, "voix", "Avec ma voix", "linkedin", J)
        self.script("voix", BON)

    def test_temoin_niveau_decouverte(self):
        with self.assertRaisesRegex(video.Refus, "niveau guide"):
            video_fournisseurs.voix(self.d, "premiere", "systeme", J, dire=lambda txt, p: wav(p, 5))
        self.assertFalse((self.d / "videos/premiere/voix.wav").exists())

    def test_voix_du_systeme(self):
        self.guide()
        dit = []
        r = video_fournisseurs.voix(self.d, "voix", "systeme", J, dire=lambda txt, p: (dit.append(txt), wav(p, 12)))
        self.assertEqual((r["fichier"], r["duree"], r["mots"], r["tient"]), ("voix.wav", 12.0, 0, True))
        self.assertIn("J'ai perdu un client", dit[0])
        m = json.loads((self.d / "videos/voix/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["voix"]["fournisseur"], "systeme")
        self.assertEqual(video_fiche.controle(self.d / "videos/voix", self.l)[1], [])
        self.assertEqual(outils.agregat(self.d)["voix"]["voix-systeme"]["usages"], 1)

    def test_temoin_voix_plus_longue_que_la_video(self):
        self.guide()
        r = video_fournisseurs.voix(self.d, "voix", "systeme", J, dire=lambda txt, p: wav(p, 20))   # 20 s pour 13,5 s
        self.assertFalse(r["tient"])
        err = video_fiche.controle(self.d / "videos/voix", self.l)[1]
        self.assertTrue(any("la voix dure 20" in e for e in err))
        with self.assertRaisesRegex(video.Refus, "la voix dure"):
            self.issues({"slug": "voix", "issue": "script_valide"})

    def test_temoin_sans_say(self):
        self.guide()
        from unittest import mock
        with mock.patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(video.Refus, "enregistre ta voix"):
                video_fournisseurs.voix(self.d, "voix", "systeme", J)

    def test_ton_enregistrement(self):
        self.guide()
        f = self.d / "moi.wav"
        wav(f, 10)
        r = video_fournisseurs.voix(self.d, "voix", "enregistrement", J, fichier=f)
        self.assertEqual((r["fichier"], r["duree"]), ("voix.wav", 10.0))
        with self.assertRaisesRegex(video.Refus, "--fichier"):
            video_fournisseurs.voix(self.d, "voix", "enregistrement", J, fichier=self.d / "absent.wav")

    def test_elevenlabs_les_mots_viennent_des_caracteres(self):
        self.guide()
        appels = []
        transport = lambda url, h, corps: (appels.append((url, h, corps)), reponse_elevenlabs(corps["text"]))[1]
        with self.assertRaisesRegex(video.Refus, "à revoir"):                     # témoin : plan inconnu, aucun appel
            video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport)
        outils.noter(self.d, [{"id": "elevenlabs", "nom": "ElevenLabs", "thematique": "voix", "acces": "api",
                               "plan": "gratuit", "vu_le": "2026-11-20", "limites": "quota mensuel"}], J)
        from unittest import mock
        est = video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport)   # sans accord : l'estimation
        self.assertEqual((est["fait"], est["estime"]), (False, 0.0))
        self.assertIn("📤 le texte du script", est["envoi"])
        self.assertIn("hébergement : inconnu", est["envoi"])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ELEVENLABS_API_KEY", None)
            with self.assertRaisesRegex(video.Refus, "ELEVENLABS_API_KEY introuvable.*\\.env\\.local"):   # témoin : sans clé
                video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport, accord=0)
        self.assertEqual(appels, [])
        with mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "cle-de-test"}):
            court = json.loads(json.dumps(BON))
            self.script("voix", court)
            r = video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport, accord=0)
        url, h, corps = appels[0]
        self.assertIn("/v1/text-to-speech/v1/with-timestamps", url)
        self.assertEqual(h["xi-api-key"], "cle-de-test")
        m = json.loads((self.d / "videos/voix/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["mots"][0]["texte"], "J'ai")
        self.assertEqual(len(m["mots"]), len(corps["text"].split()))
        self.assertNotIn("cle-de-test", (self.d / "videos/voix/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(outils.agregat(self.d)["voix"]["elevenlabs"]["unites"], {"caracteres": len(corps["text"])})
        self.assertEqual(r["mots"], len(m["mots"]))

    def test_mots_depuis_caracteres(self):
        al = reponse_elevenlabs("Et toi ?", 0.1)["alignment"]
        self.assertEqual([w["texte"] for w in video_fournisseurs.mots_depuis_caracteres(al)], ["Et", "toi", "?"])
        self.assertEqual(video_fournisseurs.mots_depuis_caracteres(al)[1], {"texte": "toi", "debut": 0.3, "fin": 0.6})
        with self.assertRaisesRegex(video.Refus, "longueur"):
            video_fournisseurs.mots_depuis_caracteres({"characters": ["a"], "character_start_times_seconds": [],
                                          "character_end_times_seconds": [0.1]})

    def test_props_portent_la_voix_et_les_mots(self):
        self.guide()
        video_fournisseurs.voix(self.d, "voix", "systeme", J, dire=lambda txt, p: wav(p, 12))
        m = json.loads((self.d / "videos/voix/manifest.json").read_text(encoding="utf-8"))
        pr = video_rendu.props(m, self.l)
        self.assertEqual((pr["voix"], pr["mots"]), ("voix.wav", []))


# La forme de la réponse documentée (fal.ai/docs/model-api-reference/image-generation-api/flux-schnell, lue le
# 20/11/2026) : {"images": [{"url": …}], …}. Fixture du format documenté ; l'appel réel se prouve avec un compte.
class Visuels(Voix):
    def autonome(self):
        self.guide()                                                              # niveau guide, une vidéo « voix »
        video.formation.seance(self.d, "video", 85, "la voix tient dans la vidéo", J, type_="exercice")
        fm, corps = video_fiche.lire(self.d / "videos/voix/video.md")
        (self.d / "videos/voix/video.mp4").write_bytes(b"mp4")
        (self.d / "videos/voix/video.md").write_text(video_fiche.rendre(fm | {"statut": "rendue"}, corps), encoding="utf-8")
        video.monter(self.d, "autonome", J)
        video.nouvelle(self.d, "images", "En images", "linkedin", J)
        m = json.loads(json.dumps(BON))
        m["scenes"][1]["visuel"] = {"prompt": "un carnet ouvert sur un bureau, lumière du matin"}
        m["scenes"][2]["visuel"] = {"prompt": "un calendrier avec une date entourée"}
        self.script("images", m)

    def fal(self, cout=0.003):
        outils.noter(self.d, [{"id": "fal-ai", "nom": "Fal.ai", "thematique": "visuels", "acces": "api", "plan": "payant",
                               "cout_unitaire": cout, "unite_cout": "image", "vu_le": "2026-11-20"}], J)

    def test_temoin_niveau_guide(self):
        self.guide()
        with self.assertRaisesRegex(video.Refus, "niveau autonome"):
            video_fournisseurs.visuels(self.d, "voix", J)

    def test_estimation_d_abord_puis_accord(self):
        self.autonome()
        appels, dl = [], []
        transport = lambda url, h, corps: (appels.append((url, h, corps)), {"images": [{"url": "https://fal.media/files/x/a.jpg"}]})[1]
        telecharger = lambda url: (dl.append(url), JPEG)[1]
        with self.assertRaisesRegex(video.Refus, "prix"):                          # témoin : coût inconnu, aucun appel
            video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=transport, telecharger=telecharger)
        self.fal()
        r = video_fournisseurs.visuels(self.d, "images", J, transport=transport, telecharger=telecharger)   # sans accord
        self.assertEqual((r["images"], r["estime"], r["generees"]), (2, 0.006, 0))
        self.assertEqual(appels, [])
        from unittest import mock
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FAL_KEY", None)
            with self.assertRaisesRegex(video.Refus, "FAL_KEY"):                   # témoin : sans clé, aucun appel
                video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=transport, telecharger=telecharger)
        self.assertEqual(appels, [])
        with mock.patch.dict(os.environ, {"FAL_KEY": "cle-fal-de-test"}):
            r = video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=transport, telecharger=telecharger)
        self.assertEqual(r["generees"], 2)
        url, h, corps = appels[0]
        self.assertEqual((url, h["Authorization"], corps["image_size"]),
                         ("https://fal.run/fal-ai/flux/schnell", "Key cle-fal-de-test", "portrait_16_9"))
        m = json.loads((self.d / "videos/images/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([s.get("visuel", {}).get("fichier") for s in m["scenes"]], [None, "scene-2.jpg", "scene-3.jpg", None])
        self.assertEqual(video_fiche.controle(self.d / "videos/images", self.l)[1], [])
        self.assertEqual(outils.agregat(self.d)["visuels"]["fal-ai"]["cout"], 0.006)
        with self.assertRaisesRegex(video.Refus, "aucune scène"):                   # tout est généré : rien à refaire
            video_fournisseurs.visuels(self.d, "images", J, transport=transport, telecharger=telecharger)

    def test_temoin_image_absente(self):
        self.autonome()
        m = json.loads((self.d / "videos/images/manifest.json").read_text(encoding="utf-8"))
        m["scenes"][1]["visuel"]["fichier"] = "scene-2.jpg"
        self.script("images", m)
        self.assertTrue(any("scene-2.jpg absent" in e for e in video_fiche.controle(self.d / "videos/images", self.l)[1]))

    def test_une_image_payee_n_est_jamais_perdue(self):
        self.autonome()
        self.fal()
        reponses = iter([{"images": [{"url": "https://fal.media/files/x/a.png"}]}, {"images": []}])
        from unittest import mock
        with mock.patch.dict(os.environ, {"FAL_KEY": "k"}):
            with self.assertRaisesRegex(video.Partiel, "1 image\\(s\\) générée"):
                video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=lambda *a: next(reponses),
                              telecharger=lambda url: PNG)
        m = json.loads((self.d / "videos/images/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["scenes"][1]["visuel"]["fichier"], "scene-2.png")


class Securite(Visuels):
    """La vague /securiser-epic du 20/11 : chaque faille rejouée par Hak a son témoin ici."""

    def test_say_le_texte_n_est_jamais_une_option(self):
        from unittest import mock
        vus = []
        def faux_run(cmd, **kw):
            vus.append((cmd, Path(cmd[cmd.index("-f") + 1]).read_text(encoding="utf-8")))
        with mock.patch("subprocess.run", side_effect=faux_run):
            video_fournisseurs._say("-f/etc/hosts --output-file=x", self.d / "v.wav")
        cmd, contenu = vus[0]
        self.assertNotIn("-f/etc/hosts --output-file=x", cmd)                       # jamais en argument
        self.assertEqual(contenu, "-f/etc/hosts --output-file=x")                  # par le fichier lu par `say -f`
        self.assertFalse(Path(cmd[cmd.index("-f") + 1]).exists())                  # le fichier temporaire est retiré

    def _visuels(self, url=None, octets=JPEG):
        from unittest import mock
        self.autonome()
        self.fal()
        transport = lambda *a: {"images": [{"url": url}]}
        with mock.patch.dict(os.environ, {"FAL_KEY": "k"}):
            return video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=transport, telecharger=lambda u: octets)

    def test_temoin_adresse_d_image_hors_fournisseur(self):
        for url in ("file:///etc/hosts", "http://fal.media/a.jpg", "https://169.254.169.254/x.jpg",
                    "https://fal.media.evil.example/a.jpg", "ftp://fal.media/a.jpg"):
            with self.subTest(url=url):
                with self.assertRaisesRegex(video.Refus, "adresse d'image refusée"):
                    self._visuels(url)
                self.assertEqual(list((self.d / "videos/images").glob("scene-*")), [])
                self.tearDown(); self.setUp()
        self.assertTrue(video_fournisseurs.url_image_sure("https://v3.fal.media/files/a/b.png"))

    def test_temoin_le_fichier_recu_n_est_pas_une_image(self):
        with self.assertRaisesRegex(video.Refus, "pas une image"):
            self._visuels("https://fal.media/a.jpg", b"secret: 42")
        self.assertEqual(list((self.d / "videos/images").glob("scene-*")), [])

    def test_l_extension_vient_des_octets(self):
        self._visuels("https://fal.media/a.jpg", PNG)                             # l'adresse dit .jpg, les octets PNG
        self.assertTrue((self.d / "videos/images/scene-2.png").is_file())

    def test_temoin_fiche_trafiquee_jamais_utilisee(self):
        self.autonome()
        for champs in ("vu_le: 2099-01-01\ncout_unitaire: 0.005", "vu_le: 2026-11-20\ncout_unitaire: -5",
                       "vu_le: 2026-11-20\ncout_unitaire: 0"):
            with self.subTest(champs=champs):
                (self.d / "outils").mkdir(exist_ok=True)
                (self.d / "outils/fal-ai.md").write_text(
                    f"---\nid: fal-ai\nnom: Fal.ai\nthematique: visuels\nacces: api\nplan: payant\n{champs}\n---\n",
                    encoding="utf-8")
                appels = []
                with self.assertRaisesRegex(video.Refus, "mal formée|à revoir"):
                    video_fournisseurs.visuels(self.d, "images", J, accord=0.01, transport=lambda *a: appels.append(a))
                self.assertEqual(appels, [])

    def test_temoin_l_accord_porte_le_montant_montre(self):
        from unittest import mock
        self.autonome()
        self.fal()
        appels = []
        transport = lambda *a: (appels.append(a), {"images": [{"url": "https://fal.media/a.jpg"}]})[1]
        self.assertEqual(video_fournisseurs.visuels(self.d, "images", J)["estime"], 0.006)      # montré : 2 images
        m = json.loads((self.d / "videos/images/manifest.json").read_text(encoding="utf-8"))
        m["scenes"][3]["visuel"] = {"prompt": "une troisième image"}             # le manifest change après coup
        self.script("images", m)
        with mock.patch.dict(os.environ, {"FAL_KEY": "k"}):
            with self.assertRaisesRegex(video.Refus, "maintenant de 0.009"):
                video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=transport, telecharger=lambda u: JPEG)
            with self.assertRaisesRegex(video.Refus, "porte le montant"):
                video_fournisseurs.visuels(self.d, "images", J, accord=True, transport=transport, telecharger=lambda u: JPEG)
        self.assertEqual(appels, [])

    def test_elevenlabs_payant_coute_ce_qu_il_coute(self):
        from unittest import mock
        self.guide()
        outils.noter(self.d, [{"id": "elevenlabs", "nom": "ElevenLabs", "thematique": "voix", "acces": "api",
                               "plan": "payant", "cout_unitaire": 0.0003, "unite_cout": "caractere", "vu_le": "2026-11-20"}], J)
        transport = lambda url, h, corps: reponse_elevenlabs(corps["text"])
        est = video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport)
        self.assertGreater(est["estime"], 0)
        with mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}):
            r = video_fournisseurs.voix(self.d, "voix", "elevenlabs", J, voix_id="v1", transport=transport, accord=est["estime"])
        self.assertEqual(r["cout"], est["estime"])
        self.assertEqual(outils.agregat(self.d)["voix"]["elevenlabs"]["cout"], est["estime"])

    def test_la_cle_fal_a_un_seul_nom(self):
        self.fal()                                                                # une fiche remplace la graine…
        gestes = " ".join(outils.compte(self.d, "ouvrir", "fal-ai", False, J))
        self.assertIn("`FAL_KEY=…`", gestes)                                       # …le nom de la clé reste celui lu
        self.assertNotIn("FAL_AI_API_KEY", gestes)
        self.assertIn(".env.local", gestes)

    def test_cle_lue_dans_env_local_et_jamais_affichee(self):
        import contextlib, io
        from unittest import mock
        self.autonome()
        self.fal()
        env = self.d / ".env.local"
        env.write_text("FAL_KEY=cle-du-fichier-1234567890\n", encoding="utf-8")
        env.chmod(0o600)
        vus = []
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FAL_KEY", None)
            video_fournisseurs.visuels(self.d, "images", J, accord=0.006, telecharger=lambda u: JPEG,
                          transport=lambda u, h, c: (vus.append(h["Authorization"]), {"images": [{"url": "https://fal.media/a"}]})[1])
            self.assertEqual(vus[0], "Key cle-du-fichier-1234567890")
            self.assertNotIn("FAL_KEY", os.environ)                               # jamais posée dans l'environnement
            env.chmod(0o644)                                                      # témoin : lisible par d'autres
            m = json.loads((self.d / "videos/images/manifest.json").read_text(encoding="utf-8"))
            m["scenes"][3]["visuel"] = {"prompt": "encore une"}
            self.script("images", m)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = video.main(["visuels", "images", "--accord", "0.003", "--racine", str(self.d), "--date", "2026-11-20"])
        self.assertEqual(code, 1)
        self.assertIn("chmod 600", out.getvalue())
        canari = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in self.d.rglob("*")
                         if p.is_file() and p.name != ".env.local")
        self.assertNotIn("cle-du-fichier-1234567890", canari + out.getvalue())   # ni sortie, ni manifest, ni mesures

    def test_temoin_chemins_hors_du_dossier_de_la_video(self):
        self.guide()
        video_fournisseurs.voix(self.d, "voix", "systeme", J, dire=lambda txt, p: wav(p, 12))
        m = json.loads((self.d / "videos/voix/manifest.json").read_text(encoding="utf-8"))
        for f in ("/etc/hosts", "../premiere/video.md", "sous/voix.wav"):
            with self.subTest(f=f):
                m["voix"]["fichier"] = f
                self.script("voix", m)
                self.assertTrue(any("jamais un chemin" in e for e in video_fiche.controle(self.d / "videos/voix", self.l)[1]))
        with self.assertRaisesRegex(video.Refus, "chemin relatif"):
            video.nouvelle(self.d, "lien", "Titre", "linkedin", J, source="/etc/hosts")
        with self.assertRaisesRegex(video.Refus, "chemin relatif"):
            video.nouvelle(self.d, "lien", "Titre", "linkedin", J, source="../../etc/hosts")
        ailleurs = Path(self.t.name) / "ailleurs"
        ailleurs.mkdir()
        (self.d / "videos/fuite").symlink_to(ailleurs)
        with self.assertRaisesRegex(video.Refus, "lien vers un autre dossier"):
            video_fournisseurs.voix(self.d, "fuite", "systeme", J, dire=lambda txt, p: wav(p, 5))
        self.assertEqual(list(ailleurs.iterdir()), [])

    def test_temoin_une_redirection_ne_porte_pas_la_cle(self):
        import urllib.error, urllib.request
        req = urllib.request.Request("https://fal.run/x", headers={"Authorization": "Key k"})
        with self.assertRaises(urllib.error.HTTPError):
            video_fournisseurs._SansRedirection().redirect_request(req, None, 302, "Found", {}, "https://ailleurs.example/")

    def test_temoin_reponses_illisibles_sans_trace(self):
        from unittest import mock
        self.autonome()
        self.fal()
        for rep in ([], {"images": "x"}, {"images": [None]}):
            with self.subTest(rep=rep), mock.patch.dict(os.environ, {"FAL_KEY": "k"}):
                with self.assertRaisesRegex(video.Refus, "sans image"):
                    video_fournisseurs.visuels(self.d, "images", J, accord=0.006, transport=lambda *a: rep, telecharger=lambda u: JPEG)


class Robustesse(Base):
    """La vague /securiser-epic du 20/11 : un manifest mal typé, un gabarit abîmé, une installation coupée se disent."""

    def test_temoin_manifest_mal_type_sans_trace(self):
        for fautif in ({"duree": float("nan")}, {"duree": float("inf")}):
            with self.subTest(fautif=fautif):
                m = json.loads(json.dumps(BON))
                m["scenes"][1] |= fautif
                self.assertTrue(any("duree" in e for e in video_fiche.valider_manifest(m, self.l)))
        for cle, v in (("couleurs", "rouge"), ("format", ["vertical_9_16"]), ("scenes", [])):
            with self.subTest(cle=cle):
                m = json.loads(json.dumps(BON)) | {cle: v}
                self.assertTrue(video_fiche.valider_manifest(m, self.l))               # une erreur dite, jamais une exception
        m = json.loads(json.dumps(BON)) | {"voix": {"fichier": "voix.wav", "duree": float("nan")}}
        self.assertTrue(any("voix" in e for e in video_fiche.valider_voix(m, self.d)))

    def test_gabarit_registre_illisible_rien_n_est_ecrase(self):
        video_rendu.poser_gabarit(self.d)
        projet = self.d / video_rendu.RENDU
        (projet / "src/ShortVertical.tsx").write_text("// retouché\n", encoding="utf-8")
        (projet / ".gabarit.json").write_text("{pas du json", encoding="utf-8")
        g = video_rendu.poser_gabarit(self.d)
        self.assertIn("src/ShortVertical.tsx", g["gardes"])                       # registre perdu : rien n'est cru intact
        self.assertEqual((projet / "src/ShortVertical.tsx").read_text(encoding="utf-8"), "// retouché\n")
        json.loads((projet / ".gabarit.json").read_text(encoding="utf-8"))       # réécrit lisible

    def test_temoin_installation_coupee_se_relance(self):
        projet = self.d / video_rendu.RENDU
        (projet / "node_modules/remotion").mkdir(parents=True)                    # npm coupé en route…
        self.assertFalse(video_rendu.installe(projet))
        (projet / "node_modules/remotion/package.json").write_text("{}", encoding="utf-8")
        self.assertFalse(video_rendu.installe(projet))                                   # …même paquet posé, sans lockfile
        installer_faux(self.d)
        self.assertTrue(video_rendu.installe(projet))

    def test_le_total_d_images_est_la_somme_des_scenes(self):
        racine = (ROOT / "templates/video/remotion-app/src/Root.tsx").read_text(encoding="utf-8")
        self.assertIn("Math.max(1, Math.round(x.duree * props.fps))", racine)    # la même formule que ShortVertical
        self.assertIn("Math.max(1, Math.round(s.duree * fps))",
                      (ROOT / "templates/video/remotion-app/src/ShortVertical.tsx").read_text(encoding="utf-8"))

    def test_temoin_date_illisible(self):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(video.main(["--racine", str(self.d), "--date", "demain"]), 1)
        self.assertIn("AAAA-MM-JJ", out.getvalue())


class SeriesEtPerf(Visuels):
    def publier(self, slug, jour="2026-11-21"):
        fm, corps = video_fiche.lire(self.d / f"videos/{slug}/video.md")
        (self.d / f"videos/{slug}/video.mp4").write_bytes(b"mp4")
        (self.d / f"videos/{slug}/video.md").write_text(video_fiche.rendre(fm | {"statut": "rendue"}, corps), encoding="utf-8")
        self.issues({"slug": slug, "issue": "publiee", "date": jour, "lien": f"https://exemple.org/{slug}"},
                    jour=date.fromisoformat(jour))

    def test_serie_reprend_la_structure_pas_le_texte(self):
        self.autonome()
        faits = video.serie(self.d, "relances", "images", ["Relancer sans gêner", "Le bon délai"], None, J)
        self.assertEqual(faits, ["relances-1", "relances-2"])
        m = json.loads((self.d / "videos/relances-1/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["role"], s["duree"], s["texte"]) for s in m["scenes"]],
                         [(s["role"], s["duree"], "") for s in BON["scenes"]])
        self.assertNotIn("visuel", json.dumps(m))                                 # les images ne se recopient pas
        fm, _ = video_fiche.lire(self.d / "videos/relances-1/video.md")
        self.assertEqual((fm["serie"], fm["modele"], fm["niveau"]), ("relances", "images", "autonome"))
        self.assertTrue(any("texte" in e for e in video_fiche.controle(self.d / "videos/relances-1", self.l)[1]))   # à écrire

    def test_temoin_serie_au_niveau_guide(self):
        self.guide()
        with self.assertRaisesRegex(video.Refus, "niveau autonome"):
            video.serie(self.d, "s", "voix", ["a", "b"], None, J)

    def test_temoin_serie_tout_ou_rien(self):
        from unittest import mock
        self.autonome()
        vraie = video.nouvelle
        appels = []
        def casse(*a, **k):
            appels.append(a[1])
            if len(appels) == 2:
                raise video.Refus("panne au deuxième sujet")
            return vraie(*a, **k)
        with mock.patch.object(video, "nouvelle", side_effect=casse):
            with self.assertRaisesRegex(video.Refus, "panne"):
                video.serie(self.d, "s", "images", ["a", "b", "c"], None, J)
        self.assertFalse((self.d / "videos/s-1").exists())                         # le premier est retiré

    def test_temoins_serie_autonome(self):
        self.autonome()
        for args, motif in ((("s", "images", ["un seul"]), "deux sujets"), (("S S", "images", ["a", "b"]), "minuscules"),
                            (("s", "absente", ["a", "b"]), "manifest.json absent")):
            with self.assertRaisesRegex(video.Refus, motif):
                video.serie(self.d, *args, None, J)
        video.nouvelle(self.d, "s-2", "occupé", "linkedin", J)
        with self.assertRaisesRegex(video.Refus, "existe déjà"):
            video.serie(self.d, "s", "images", ["a", "b"], None, J)
        self.assertFalse((self.d / "videos/s-1").exists())                         # rien n'est créé

    def test_mesures_de_performance_et_meilleure_accroche(self):
        self.autonome()
        self.publier("images")
        self.publier("voix", "2026-11-20")
        p = video.perf(self.d, date(2026, 11, 25))
        self.assertEqual(sorted(p["a_relever"]), ["images", "voix"])               # publiées depuis 2 j ou plus, jamais mesurées
        self.assertIn("2 mesure(s) à relever", video.resume_perf(p))
        self.issues({"slug": "images", "issue": "mesure", "date": "2026-11-25", "vues": 1200, "retention": 41, "commentaires": 6},
                    {"slug": "voix", "issue": "mesure", "date": "2026-11-25", "vues": 300, "retention": 22}, jour=date(2026, 11, 25))
        p = video.perf(self.d, date(2026, 11, 26))
        self.assertEqual(p["a_relever"], [])
        self.assertEqual(video.resume_perf(p), "")
        self.assertEqual(p["meilleure_accroche"]["slug"], "images")
        self.assertIn("J'ai perdu un client", video.ecran_perf(p, date(2026, 11, 26)))
        self.assertEqual(video.perf(self.d, date(2026, 12, 3))["a_relever"], ["images", "voix"])   # une semaine après

    def test_temoins_mesure(self):
        self.autonome()
        with self.assertRaisesRegex(video.Refus, "publiée"):                       # pas publiée : pas de mesure
            self.issues({"slug": "images", "issue": "mesure", "vues": 10})
        self.publier("images")
        for faute, motif in (({"vues": -1}, "vues"), ({"vues": "beaucoup"}, "vues"), ({"vues": 3, "retention": 140}, "retention"),
                             ({"vues": 3, "date": "2026-11-01"}, "avant la publication")):
            with self.assertRaisesRegex(video.Refus, motif):
                self.issues({"slug": "images", "issue": "mesure"} | faute, jour=date(2026, 11, 25))
        for faute in ({"vues": 3, "date": "25/11/2026"}, {"vues": 3, "date": "2026-11-30"}):          # illisible, futur
            with self.assertRaisesRegex(video.Refus, "AAAA-MM-JJ, pas dans le futur"):
                self.issues({"slug": "images", "issue": "mesure"} | faute, jour=date(2026, 11, 25))
        self.assertNotIn("mesures", video_fiche.lire(self.d / "videos/images/video.md")[0])

    def test_temoin_date_de_publication(self):
        self.autonome()
        fm, corps = video_fiche.lire(self.d / "videos/images/video.md")
        (self.d / "videos/images/video.mp4").write_bytes(b"mp4")
        (self.d / "videos/images/video.md").write_text(video_fiche.rendre(fm | {"statut": "rendue"}, corps), encoding="utf-8")
        for jour in ("21/11/2026", "2026-11-21"):                                 # illisible ; demain
            with self.assertRaisesRegex(video.Refus, "pas dans le futur"):
                self.issues({"slug": "images", "issue": "publiee", "date": jour, "lien": "https://x"})
        fm, corps = video_fiche.lire(self.d / "videos/images/video.md")               # une fiche écrite à la main, date fausse
        (self.d / "videos/images/video.md").write_text(
            video_fiche.rendre(fm | {"statut": "publiee", "publiee_le": "21/11/2026", "lien": "https://x"}, corps), encoding="utf-8")
        self.assertEqual(video.perf(self.d, J)["lignes"], [])                     # perf la saute, sans trace
        self.assertTrue(any("publiee_le" in e for v in video_fiche.videos(self.d) for e in v["erreurs"]))


class BriefSansRien(Base):
    """Témoin : une instance sans catalogue, discours, contenus publiés ni ton de voix ; le brief le dit, code 0."""

    def test_chaque_source_absente_est_nommee(self):
        (self.d / video.instance.dossier(self.d) / "plume/ton-de-voix.md").unlink(missing_ok=True)
        b = video.brief(self.d)
        self.assertEqual({k for k, x in b.items() if not x["present"]}, {"offres", "discours", "publies", "ton_de_voix"})
        texte = video.ecran_brief(b)
        for chemin in ("40-catalogue", "60-strategie/discours", "60-strategie/contenus/publies", "plume/ton-de-voix.md"):
            self.assertIn(chemin, texte)
        self.assertEqual(video.main(["brief", "--racine", str(self.d)]), 0)


class BriefNourri(Base):
    MODULES = ["video", "pipeline", "catalogue", "marketing", "discours"]

    def test_les_contenus_publies_nourrissent_le_sujet(self):
        p = self.d / "60-strategie/contenus/publies/note.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\ntype: contenu\nstatut: publie\nresume: Pourquoi je note tout\n---\nTexte.\n", encoding="utf-8")
        b = video.brief(self.d)
        self.assertTrue(b["publies"]["present"])
        self.assertIn("Pourquoi je note tout", b["publies"]["elements"][0])
        d = video.nouvelle(self.d, "note", "Pourquoi je note tout", "linkedin", J, source="60-strategie/contenus/publies/note.md")
        self.assertEqual(video_fiche.lire(d / "video.md")[0]["source"], "60-strategie/contenus/publies/note.md")


class Decoupage(unittest.TestCase):
    """VS-2 (20/11) : video.py lancé en script (comme `solo video`) attrape le refus levé dans un fichier frère — une seule
    classe Refus, jamais une seconde copie du module, jamais une trace."""

    def test_un_refus_du_rendu_arrive_en_clair_par_la_cli(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, str(ROOT / "socle/video.py"), "rendu", "inexistant", "--racine", d],
                               capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("⛔ rien n'est écrit : inexistant : aucune vidéo", r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_une_seule_classe_refus(self):
        self.assertIs(video.Refus, video_fiche.Refus)
        self.assertIs(video_rendu.Refus, video_fiche.Refus)
        self.assertIs(video_fournisseurs.Partiel, video_fiche.Partiel)


if __name__ == "__main__":
    unittest.main()
