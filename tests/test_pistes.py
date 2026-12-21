"""La carte du jour de `/opportunity` (21/12/2026) : après deux essais réels, ce que la session devinait est calculé.
Quels organismes, dans quel ordre, ce que « j'y vais B » désigne après un clear, et quand l'inscription attend son oui."""
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
_INST = tempfile.TemporaryDirectory()                                       # `fiches` lit l'instance dès l'import
(Path(_INST.name) / "config").mkdir()
(Path(_INST.name) / "config/instance.yml").write_text("assistant: Ada\ncli: ada\nprotagoniste:\n  prenom: Lou\n", encoding="utf-8")
with mock.patch.dict(os.environ, {"SOLO_DONNEES": _INST.name}):          # le temps de l'import seulement
    import pistes  # noqa: E402

JOUR = date(2026, 12, 21)


class Pistes(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "config").mkdir()
        (self.d / "config/instance.yml").write_text("assistant: Ada\ncli: ada\nprotagoniste:\n  prenom: Lou\n", encoding="utf-8")
        (self.d / "config/relances.yml").write_text("candidatures_ouvertes:\n  par_jour: 2\n  zone: Lyon\n", encoding="utf-8")
        self.e = mock.patch.dict(os.environ, {"SOLO_DONNEES": str(self.d)})
        self.e.start()
        self.addCleanup(self.e.stop)
        self.addCleanup(self.t.cleanup)
        for slug, cree, zone, etape, phrase in (("atelier-nord", "2026-10-01", "Lille", "a_contacter", "forme des artisans"),
                                                ("campus-lyon", "2026-11-20", "Lyon 7e", "a_contacter", "« accueille des porteurs de projet »"),
                                                ("vieux-reseau", "2026-09-01", "Paris", "a_contacter", "anime un réseau"),
                                                ("sans-phrase", "2026-08-01", "Lyon", "a_contacter", ""),
                                                ("pas-pret", "2026-08-01", "Lyon", "a_qualifier", "cherche encore")):
            self.fiche(f"70-organisations/{slug}/_fiche.md", type="organisation", nom=slug, categorie="incubateur", zone=zone,
                       etape_prospection=etape, phrase_vraie=phrase, cree=cree)
        self.fiche("70-organisations/vieux-reseau/echanges/20261218_candidature.md", type="echange", type_echange="candidature",
                   statut="brouillon", cree="2026-12-18")          # déjà une candidature préparée : la montrer ferait un doublon
        (self.d / "journal/veille-offres").mkdir(parents=True)
        (self.d / "journal/veille-offres/selection.md").write_text("# Sélection\n\n### 1. Formatrice — Maison A\n\n### 2. Chargée de projet — Maison B\n",
                                                                   encoding="utf-8")

    def fiche(self, rel, **fm):
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in fm.items()) + "---\n", encoding="utf-8")

    def test_les_organismes_sont_choisis_par_la_regle_jamais_devines(self):
        o = pistes.organismes(self.d)
        self.assertEqual([(x["lettre"], x["nom"]) for x in o], [("A", "campus-lyon"), ("B", "atelier-nord")])   # sa zone d'abord, puis l'ancienneté
        self.assertNotIn("vieux-reseau", [x["nom"] for x in o])           # témoin : le plus ancien, mais déjà une candidature
        (self.d / "70-organisations/vieux-reseau/echanges/20261218_candidature.md").unlink()
        self.assertEqual([x["nom"] for x in pistes.organismes(self.d)], ["campus-lyon", "vieux-reseau"])   # sans elle, il revient

    def test_la_carte_garde_les_numeros_des_offres_et_se_dit_en_deux_blocs(self):
        c = pistes.carte(self.d, JOUR)
        self.assertEqual([(x["n"], x["titre"]) for x in c["offres"]], [(1, "Formatrice — Maison A"), (2, "Chargée de projet — Maison B")])
        e = pistes.ecran(c)
        for repere in ("OFFRES (2)", "  2 · Chargée de projet — Maison B", "ORGANISMES (2)", "  A · campus-lyon — incubateur · Lyon 7e",
                       "non notés", "python3 scripts/ada.py pistes jy-vais", "« accueille des porteurs de projet »",
                       "✉️ 1 autre(s) ont déjà leur candidature préparée"):
            self.assertIn(repere, e, repere)
        self.assertNotIn("« «", e)                                        # une phrase déjà entre guillemets dans la fiche

    def test_l_inscription_attend_son_oui_les_trois_premieres_fois(self):
        self.assertIn("🔒 inscription des offres : 0 sur 3", pistes.ecran(pistes.carte(self.d, JOUR)))
        j = self.d / "journal/courrier/jobs-journal.jsonl"
        j.parent.mkdir(parents=True)
        j.write_text("".join(json.dumps({"quand": f"2026-12-{d}T09:00:00+01:00", "geste": "lu"}) + "\n" for d in (15, 15, 16, 17)), encoding="utf-8")
        self.assertEqual(pistes.inscriptions(self.d), 3)                 # trois jours, pas quatre lignes
        self.assertNotIn("🔒", pistes.ecran(pistes.carte(self.d, JOUR)))

    def test_j_y_vais_une_lettre_survit_au_clear_et_ne_vaut_que_pour_son_jour(self):
        self.assertEqual(pistes.jy_vais(self.d, "B", JOUR)[0], 1)         # témoin : sans carte du jour, rien à désigner
        (self.d / pistes.CARTE).write_text(json.dumps(pistes.carte(self.d, JOUR), ensure_ascii=False), encoding="utf-8")
        code, texte = pistes.jy_vais(self.d, "b", JOUR)
        self.assertEqual(code, 0)
        self.assertIn("70-organisations/atelier-nord/_fiche.md", texte)
        self.assertIn("fiche new echange organisation=atelier-nord type_echange=candidature statut=brouillon", texte)
        self.assertEqual(pistes.jy_vais(self.d, "Z", JOUR)[0], 1)
        code, texte = pistes.jy_vais(self.d, "B", date(2026, 12, 22))
        self.assertEqual(code, 1)
        self.assertIn("lettres ne valent que pour leur jour", texte)
        code, texte = pistes.jy_vais(self.d, "2", JOUR)
        self.assertEqual(code, 0)
        self.assertIn("jobs jy-vais 2", texte)
        self.assertIn("la lire et la rejuger d'abord", texte)
        self.assertEqual(pistes.jy_vais(self.d, "9", JOUR)[0], 1)         # témoin : un numéro absent de la carte est refusé aussi
        self.assertEqual(pistes.jy_vais(self.d, "2", date(2026, 12, 22))[0], 1)


if __name__ == "__main__":
    unittest.main()
