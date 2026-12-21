"""Les pointeurs Codex d'une commande partie du moteur ne restent plus chez l'instance (10/12/2026, consolidation de
solo, préalable a). Le cas réel : après le renommage du 02/12 (`matin` → `routine-matin`), les pointeurs `matin` et
`soir` générés par `solo init` sont restés chez l'instance ; seuls les LIENS morts partaient, et ces pointeurs sont des
fichiers. Et la table `remplace:` de `modules.yml` (préalable b) : le démarrage dit « /courrier → /inbox » au lieu de
« retiré du moteur ».

Témoins négatifs : un pointeur d'une commande encore au moteur, un texte sans la marque, le miroir d'une commande
personnelle (même marque, même vérité), une commande du socle et un pointeur dont la vérité est ailleurs ne partent
jamais."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import codex  # noqa: E402
import liens  # noqa: E402

SOCLE = (ROOT / "socle_commun/_METHODOLOGY/socle/codex-pointeurs.sh").is_file()   # hors assemblage : absent


def pointeur(nom: str, verite: str | None = None, marque: bool = True) -> str:
    v = verite or f".claude/commands/{nom}.md"
    tete = f"<!-- {codex.MARQUE} — ne pas éditer : la vérité est {v} -->\n\n" if marque else ""
    return f"---\nname: \"{nom}\"\ndescription: \"x\"\n---\n{tete}# /{nom}\n"


class Orphelins(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        base = Path(self.t.name).resolve()
        self.moteur, self.inst = base / "moteur", base / "inst"
        (self.moteur / ".claude/commands").mkdir(parents=True)
        (self.moteur / ".claude/commands/weekly-routine.md").write_text("# hebdo\n", encoding="utf-8")
        (self.inst / ".claude/commands").mkdir(parents=True)

    def tearDown(self):
        self.t.cleanup()

    def poser(self, nom: str, texte: str) -> Path:
        f = self.inst / ".agents/skills" / nom / "SKILL.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texte, encoding="utf-8")
        return f

    def test_le_pointeur_genere_d_une_commande_partie_est_orphelin(self):
        self.poser("matin", pointeur("matin"))
        self.poser("soir", pointeur("soir"))
        self.assertEqual(codex.orphelins(self.moteur, self.inst),
                         [".agents/skills/matin/SKILL.md", ".agents/skills/soir/SKILL.md"])

    def test_temoins_negatifs_rien_d_autre_ne_part(self):
        self.poser("weekly-routine", pointeur("weekly-routine"))                                     # la commande est encore au moteur
        self.poser("a-moi", pointeur("a-moi", marque=False))                       # sans la marque : à l'utilisateur
        self.poser("demandes", pointeur("demandes"))                               # sa commande, vrai fichier, pas inscrite
        (self.inst / ".claude/commands/demandes.md").write_text("la mienne\n", encoding="utf-8")
        self.poser("mien", pointeur("mien"))                                       # miroir d'une entrée personnelle
        perso = [{"chemin": ".claude/commands/mien.md", "type": "commande"}]
        self.poser("problem", pointeur("problem"))                                 # commande du socle (lien mort à l'atelier)
        self.poser("ailleurs", pointeur("ailleurs", verite="perso/ailleurs.md"))   # sa vérité n'est pas une commande du moteur
        lien = self.inst / ".agents/skills/lie"
        os.symlink(self.moteur / ".claude/commands", lien)                         # un lien (skill du moteur), jamais suivi
        self.assertEqual(codex.orphelins(self.moteur, self.inst, ("problem", "contribute"), perso), [])
        self.poser("matin", pointeur("matin"))                                     # témoin positif : la sonde voit bien
        self.assertEqual(codex.orphelins(self.moteur, self.inst, ("problem", "contribute"), perso),
                         [".agents/skills/matin/SKILL.md"])

    def test_une_commande_au_moteur_par_un_lien_mort_n_est_pas_partie(self):
        """Dans l'atelier, `problem.md` est un lien vers le socle absent : `lexists`, jamais `exists`."""
        os.symlink("../../absent/problem.md", self.moteur / ".claude/commands/problem.md")
        self.poser("problem", pointeur("problem"))
        self.assertEqual(codex.orphelins(self.moteur, self.inst), [])

    def test_le_lien_mort_d_une_commande_de_l_instance_ne_protege_pas_son_pointeur(self):
        os.symlink(self.moteur / ".claude/commands/courrier.md", self.inst / ".claude/commands/courrier.md")
        self.poser("courrier", pointeur("courrier"))
        self.assertEqual(codex.orphelins(self.moteur, self.inst), [".agents/skills/courrier/SKILL.md"])


class Remplace(unittest.TestCase):
    TABLE = {"courrier": "inbox tout", "matin": "morning-routine"}

    def test_un_ancien_nom_se_dit_avec_son_nouveau_nom(self):
        m = liens.message([".claude/commands/courrier.md", ".agents/skills/courrier/SKILL.md",
                           ".agents/skills/matin/SKILL.md", ".claude/commands/vieux.md"], [], 0, self.TABLE)
        self.assertIn("renommé : /courrier → /inbox tout, $matin → $morning-routine (Codex)", m)   # la porte, mode compris
        self.assertIn("retiré du moteur : /vieux", m)
        self.assertIn("fais ce que fait le nouveau", m)

    def test_une_commande_devenue_skill_sous_le_meme_nom(self):
        """21/12 : `/inbox` quitte les commandes et revient en skill natif. Ni « renommé », ni « retiré »."""
        m = liens.message([".claude/commands/inbox.md", ".claude/commands/relance.md"], [], 0,
                          {"inbox": "inbox", "relance": "follow-up"})
        self.assertIn("renommé : /relance → /follow-up", m)
        self.assertIn("devenu un skill, se tape pareil : /inbox", m)
        self.assertNotIn("→ /inbox", m)
        self.assertNotIn("retiré du moteur", m)
        self.assertIn("retiré du moteur : /inbox", liens.message([".claude/commands/inbox.md"], [], 0, {}))   # témoin

    def test_un_nouveau_nom_deja_dit_n_est_pas_redit(self):
        m = liens.message([".claude/commands/relance.md"], [".claude/skills/follow-up", ".agents/skills/follow-up", ".claude/skills/neuf"],
                          0, {"relance": "follow-up"})
        self.assertIn("renommé : /relance → /follow-up", m)
        self.assertIn("nouveau : skill neuf.", m)
        self.assertNotIn("skill follow-up", m)

    def test_temoin_sans_la_table_rien_n_est_renomme(self):
        m = liens.message([".claude/commands/courrier.md"], [], 0, {})
        self.assertIn("retiré du moteur : /courrier", m)
        self.assertNotIn("renommé :", m)

    def test_la_table_du_moteur_se_lit(self):
        t = liens.remplace()
        self.assertEqual(t.get("matin"), "morning-routine")
        for ancien, nouveau in t.items():
            with self.subTest(ancien=ancien):
                self.assertFalse(os.path.lexists(ROOT / ".claude/commands" / f"{ancien}.md"), "un ancien nom revenu au moteur")
                n = nouveau.split()[0]                       # 21/12 : la porte d'aujourd'hui est une commande ou un skill natif
                self.assertTrue(os.path.lexists(ROOT / ".claude/commands" / f"{n}.md")
                                or (ROOT / ".claude/skills" / n / "SKILL.md").is_file(), "le nouveau nom n'existe pas")


@unittest.skipUnless(SOCLE, "le socle commun n'est posé que dans le moteur assemblé")
class InstanceSousLesDeuxOutils(unittest.TestCase):
    """Le bout en bout : une instance sous Claude et Codex, ses pointeurs `matin` et `soir` d'avant le 02/12."""

    def setUp(self):
        import init
        self.init = init
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "duo"
        rep = {"assistant": "Iris", "protagoniste": {"prenom": "Nina"}, "cli": "duo", "outil": "les-deux",
               "raison": "M'aider à lancer mon atelier.", "modules": [], "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 12, 7)), self.d)
        modele = (self.d / ".agents/skills/morning-routine/SKILL.md").read_text(encoding="utf-8")
        for ancien in ("matin", "soir"):
            f = self.d / ".agents/skills" / ancien / "SKILL.md"
            f.parent.mkdir(parents=True)
            f.write_text(modele.replace("morning-routine", ancien), encoding="utf-8")

    def tearDown(self):
        self.t.cleanup()

    def test_qui_avait_le_cahier_des_charges_recoit_le_module_product(self):
        """21/12 : le skill natif devient un module à activer. L'instance qui le portait le garde, sous son nouveau nom."""
        import liens as l
        ligne = lambda: next(x for x in (self.d / "config/instance.yml").read_text(encoding="utf-8").splitlines() if x.startswith("modules:"))  # noqa: E731
        self.assertNotIn("product", ligne())
        self.assertFalse(os.path.lexists(self.d / ".claude/skills/cdc-requirements"))      # une installation neuve ne l'a pas
        self.assertEqual(l.heriter(self.d), [])                                             # témoin : sans l'ancien lien, rien
        (self.d / ".claude/skills/cahier-des-charges").symlink_to(l.MOTEUR / ".claude/skills/cahier-des-charges")   # lien mort
        l.realigner(self.d)
        self.assertIn("product", ligne())
        self.assertFalse(os.path.lexists(self.d / ".claude/skills/cahier-des-charges"))
        self.assertTrue((self.d / ".claude/skills/cdc-requirements/SKILL.md").is_file())
        self.assertTrue((self.d / ".agents/skills/cdc-requirements/SKILL.md").is_file())
        self.assertEqual(l.heriter(self.d), [])                                             # une fois
        self.assertIn("/cahier-des-charges → /cdc-requirements",
                      l.message([".claude/skills/cahier-des-charges"], [".claude/skills/cdc-requirements"], 0))

    def test_une_commande_devenue_skill_garde_sa_porte_codex_dans_le_meme_passage(self):
        """21/12 (essai réel) : `/inbox` devenue skill sous le même nom. Son pointeur Codex généré partait, et le lien du
        skill ne se posait qu'à la session suivante : une session entière sans `$inbox`."""
        import codex
        import liens as l
        porte = self.d / ".agents/skills/inbox"
        self.assertTrue(porte.is_symlink())
        porte.unlink()
        porte.mkdir()
        (porte / "SKILL.md").write_text(f"{codex.MARQUE} : la vérité est .claude/commands/inbox.md , relis-la.\n", encoding="utf-8")
        l.realigner(self.d)
        self.assertTrue(porte.is_symlink(), "le lien du skill n'est pas posé dans le même passage")
        self.assertTrue((porte / "SKILL.md").is_file())

    def test_le_demarrage_retire_les_orphelins_et_dit_leur_nouveau_nom(self):
        retires, poses, reste = liens.realigner(self.d)
        self.assertEqual(sorted(retires), [".agents/skills/matin/SKILL.md", ".agents/skills/soir/SKILL.md"])
        self.assertFalse(os.path.lexists(self.d / ".agents/skills/matin"))       # le dossier vide part avec
        self.assertTrue((self.d / ".agents/skills/morning-routine/SKILL.md").is_file())
        self.assertIn("$matin → $morning-routine (Codex)", liens.message(retires, poses, reste))
        self.assertEqual(liens.realigner(self.d)[:2], ([], []))                   # une fois : rien à refaire

    def test_la_mise_a_jour_les_retire_aussi_et_garde_la_zone_personnelle(self):
        import perso
        (self.d / ".claude/commands/mien.md").write_text("---\ndescription: \"à moi\"\n---\n# /mien\n", encoding="utf-8")
        e = perso.inscrire(self.d, ".claude/commands/mien.md", "à moi", "personnel")
        perso.miroir_poser(self.d, e, ROOT)
        miroir = self.d / ".agents/skills/mien/SKILL.md"
        self.assertIn(codex.MARQUE, miroir.read_text(encoding="utf-8"))           # même marque que les pointeurs du moteur
        ops, _ = self.init.plan_maj_reglages(self.d)
        retraits = sorted(op[1] for op in ops if op[0] == "retirer")
        self.assertEqual(retraits, [".agents/skills/matin/SKILL.md", ".agents/skills/soir/SKILL.md"])
        self.init.appliquer_ajout(ops, self.d)
        self.assertTrue(miroir.is_file())
        self.assertFalse(os.path.lexists(self.d / ".agents/skills/soir"))

    def test_un_module_sorti_du_moteur_ne_bloque_plus_la_mise_a_jour(self):
        """Banc de l'instance jetable (10/12) : `demandes` et `infra` restés sur la ligne `modules:` faisaient refuser toute
        la mise à jour (« module(s) inconnu(s) ») et rendaient le démarrage muet. Ils quittent la ligne ; `--ajouter` d'un
        module inconnu reste refusé (témoin)."""
        import re
        conf = self.d / "config/instance.yml"
        conf.write_text(re.sub(r"(?m)^modules: (.*)$", r"modules: \1, demandes, infra", conf.read_text(encoding="utf-8")),
                        encoding="utf-8")
        ops, _ = self.init.plan_maj_reglages(self.d)
        self.init.appliquer_ajout(ops, self.d)
        ligne = next(l for l in conf.read_text(encoding="utf-8").splitlines() if l.startswith("modules:"))
        self.assertNotIn("demandes", ligne)
        self.assertNotIn("infra", ligne)
        self.assertIn("outils", ligne)
        self.assertNotIn("Modules actifs : core, demandes", (self.d / "CLAUDE.md").read_text(encoding="utf-8"))
        with self.assertRaises(self.init.Refus):
            self.init.plan_ajout(self.d, ["demandes"])
        self.assertEqual(self.init.plan_ajout(self.d, [], prerequis=False)[0], [])   # une fois : rien à refaire


if __name__ == "__main__":
    unittest.main()
