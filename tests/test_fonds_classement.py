"""Lot B du fonds, FB-2 (01/12/2026) : le classement de `fonds pour`. Cause : à l'essai réel (T5), une requête large
rendait mal (carnet L12, sécurisation S17) — mots du chemin comptés dans chaque section, rareté mesurée sur les seuls
passages trouvés, aucune normalisation de longueur, aucun plafond par fichier. Un témoin par point ; la règle
verrouillée « un envoi avant un brouillon » tient toujours. Données fictives seulement."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonds  # noqa: E402
import fonds_classement  # noqa: E402
import test_fonds_pour as base  # noqa: E402

PRO = base.PRO


class Classement(base.Pour):
    def ecrire(self, rel, texte):
        f = self.d / PRO / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")

    def test_le_chemin_compte_une_fois_par_fichier(self):
        """Un dossier qui porte le nom cherché ne rend pas chacune de ses sections pour ce seul nom."""
        self.ecrire("zorglub/notes.md", "".join(f"## Point {i}\nRien à voir ici, numéro {i}.\n\n" for i in range(6)))
        r = fonds.pour(self.d, "zorglub")
        self.assertEqual([p["chemin"] for p in r["passages"]], [f"{PRO}/zorglub/notes.md"], r["passages"])

    def test_le_chemin_va_a_la_meilleure_section(self):
        self.ecrire("zorglub/notes.md", "## Intro\nRien.\n\n## Le tarif\nLe tarif horaire.\n")
        r = fonds.pour(self.d, "zorglub tarif")
        self.assertEqual(r["passages"][0]["ancre"], "le-tarif")

    def test_la_rarete_se_mesure_sur_tout_le_parcours(self):
        """Le nombre de passages sans rapport compte : sur un grand fonds, deux mots peu courants l'emportent sur un
        seul mot unique ; mesurée sur les seuls passages trouvés, la rareté donnait l'inverse."""
        self.ecrire("a.md", "## Seul\nqwarx.\n")
        self.ecrire("b.md", "## Deux\nbelvo cradu.\n")
        self.ecrire("c.md", "".join(f"## Autre {i}\nbelvo cradu.\n\n" for i in range(3)))
        self.ecrire("remplissage.md", "".join(f"## Section {i}\nTexte sans rapport, {i}.\n\n" for i in range(60)))
        r = fonds.pour(self.d, "qwarx belvo cradu")
        rangs = [p["chemin"].rsplit("/", 1)[-1] for p in r["passages"]]
        self.assertLess(rangs.index("b.md"), rangs.index("a.md"), rangs)

    def test_un_passage_qui_n_a_que_le_chemin_passe_apres_le_contenu(self):
        """S31 : un mot absent de tout contenu prenait la rareté maximale ; 40 notes d'un dossier « acme » sans le mot
        cherché passaient devant la seule grille qui le porte."""
        for i in range(40):
            self.ecrire(f"acme/note-{i}.md", f"## Note {i}\nRien à voir, numéro {i}.\n")
        self.ecrire("grille/prix.md", "## Grille\nLe tarif de la demi-journée.\n")
        for i in range(5):
            self.ecrire(f"divers/t-{i}.md", f"## Point {i}\nUn tarif parmi d'autres, {i}.\n")
        chemins = [p["chemin"] for p in fonds.pour(self.d, "acme tarif")["passages"]]
        self.assertIn(f"{PRO}/grille/prix.md", chemins)
        premier_acme = next(i for i, c in enumerate(chemins) if "/acme/" in c)
        self.assertTrue(all("/acme/" in c for c in chemins[premier_acme:]), chemins)   # tout le contenu d'abord
        self.assertLess(chemins.index(f"{PRO}/grille/prix.md"), premier_acme)
        seul = [p["chemin"] for p in fonds.pour(self.d, "acme")["passages"]]
        self.assertTrue(seul and all("/acme/" in c for c in seul), seul)      # le chemin seul trouve toujours

    def test_un_fichier_rend_au_plus_trois_passages(self):
        self.ecrire("long.md", "".join(f"## Partie {i}\nvelpor numéro {i}.\n\n" for i in range(7)))
        self.ecrire("court.md", "## Seule\nvelpor aussi.\n")
        r = fonds.pour(self.d, "velpor")
        chemins = [p["chemin"] for p in r["passages"]]
        self.assertEqual(chemins.count(f"{PRO}/long.md"), fonds_classement.MAX_PAR_FICHIER)
        self.assertIn(f"{PRO}/court.md", chemins)
        self.assertEqual(r["autres"], 7 - fonds_classement.MAX_PAR_FICHIER)

    def test_a_mots_egaux_la_section_courte_passe_devant(self):
        self.ecrire("longue.md", "## Longue\nmirdak " + "texte de remplissage sans rapport " * 40 + "\n")
        self.ecrire("zcourte.md", "## Courte\nmirdak en bref.\n")
        r = fonds.pour(self.d, "mirdak")
        self.assertEqual(r["passages"][0]["chemin"], f"{PRO}/zcourte.md")
        self.assertEqual(r["passages"][0]["score"], r["passages"][1]["score"])   # même score : départagés, pas classés

    def test_un_envoi_plus_long_reste_devant_le_brouillon(self):
        """La règle verrouillée prime la longueur : à mots égaux, l'envoi passe devant."""
        self.ecrire("x/envoi.md", base.fiche(base.RELANCE, "## Proposition\nfrindol " + "détail " * 60 + "\n"))
        self.ecrire("x/projet.md", base.fiche(base.BROUILLON, "## Proposition\nfrindol.\n"))
        r = fonds.pour(self.d, "frindol")
        self.assertEqual([p["etat"] for p in r["passages"][:2]], ["envoyé", "brouillon"])

    def test_le_plafond_garde_le_compte_des_autres(self):
        self.ecrire("long.md", "".join(f"## Partie {i}\nvelpor {i}.\n\n" for i in range(5)))
        with mock.patch.object(fonds, "MAX_PASSAGES", 2):
            r = fonds.pour(self.d, "velpor")
        self.assertEqual((len(r["passages"]), r["autres"]), (2, 3))


# les témoins de base tournent déjà dans test_fonds_pour : ici, seuls ceux du classement
for _n in dir(base.Pour):
    if _n.startswith("test_"):
        setattr(Classement, _n, None)


if __name__ == "__main__":
    unittest.main()
