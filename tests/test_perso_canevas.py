"""Le canevas d'abord, pour tout outil (contribution C-039, GO du 11/12/2026) : avant d'écrire un skill, une commande ou
un agent — personnel, prototype compris — l'assistant construit son canevas avec l'utilisateur, puis seulement le
fichier, qu'il inscrit en le rattachant. Le fondateur, le 10/12 : « que la méthode de solo puisse toujours prendre en
compte de créer un canvas lorsqu'on crée une commande ou un skills ».

1. la règle, sans exception, dans les consignes que solo pose (Claude ET Codex, le même texte) ;
2. le déclencheur du skill `canevas` élargi aux demandes d'outil ;
3. `perso inscrire` AVERTIT sans canevas rattaché (jamais un refus) ; `--canevas` rattache ; `perso canevas` après coup ;
4. le rattrapage : une entrée sans canevas est signalée UNE fois, `perso canevas <chemin> non` la tait.

Instance, noms et textes fictifs. Chaque banc a son témoin négatif."""
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import gabarit  # noqa: E402

REGLE = "son canevas d'abord, sans exception"
TITRE = "Ce qui est à {prenom}"


def bloc(doc: str, texte: str | None = None) -> str:
    t = texte if texte is not None else (ROOT / "templates" / doc).read_text(encoding="utf-8")
    return next(b for _, titre, b in gabarit.blocs(t) if titre == TITRE)


def porte_la_regle(b: str) -> bool:
    """La règle telle qu'on la veut : le canevas avant le fichier, par le skill `canevas`, et l'inscription rattachée."""
    return REGLE in b and "skill `canevas`" in b and "--canevas <nom-court>" in b and "prototype compris" in b


class LaRegleDansLesConsignes(unittest.TestCase):
    def test_la_regle_dans_les_deux_gabarits(self):
        for doc in gabarit.DOCS:
            self.assertTrue(porte_la_regle(bloc(doc)), doc)

    def test_claude_et_codex_disent_la_meme_regle(self):
        """La parité de cette puce n'est gardée par aucun autre banc (test_consignes_parite ne lit que « Ce que … fait ») :
        les deux textes ne diffèrent que par la forme d'une commande (`/contribute` sous Claude, `$contribute` sous Codex)."""
        self.assertEqual(bloc("CLAUDE.md").replace("/contribute", "$contribute"), bloc("AGENTS.md"))

    def test_temoin_negatif_une_puce_sans_la_regle_est_vue(self):
        ancien = (ROOT / gabarit.ANTERIEURES).read_text(encoding="utf-8")
        passes = (yaml.safe_load(ancien) or {})["CLAUDE.md"][TITRE]
        self.assertTrue(passes)
        for b in passes:                                  # les textes d'avant ne la portaient pas : le détecteur le voit
            self.assertFalse(porte_la_regle(b))

    def test_l_ancien_texte_est_garde_pour_les_instances_existantes(self):
        """Une instance restée au texte d'avant reçoit le nouveau à la mise à jour (S23) : il faut l'ancien au registre."""
        passes = (yaml.safe_load((ROOT / gabarit.ANTERIEURES).read_text(encoding="utf-8")) or {})
        for doc in gabarit.DOCS:
            self.assertTrue(any("puis tu le commites (la commande donne la ligne) ; sa fin" in b and REGLE not in b
                                for b in passes[doc][TITRE]), doc)

    def test_une_instance_neuve_la_recoit(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve() / "ada"
            rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
            init.appliquer(init.plan(rep, d, date(2026, 11, 8)), d)
            c = (d / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn(REGLE, c)
            self.assertIn("python3 scripts/ada.py perso inscrire <chemin> --canevas <nom-court>", c)


DECLENCHEURS = ("crée-moi un skill / une commande / un agent pour X", "je voudrais que l'assistant sache faire X")


def description(texte: str) -> str:
    return str(yaml.safe_load(texte.split("---", 2)[1])["description"])


class LeDeclencheurDuCanevas(unittest.TestCase):
    SKILL = ROOT / ".claude/skills/canevas/SKILL.md"

    def test_une_demande_d_outil_reveille_le_canevas(self):
        d = description(self.SKILL.read_text(encoding="utf-8"))
        for x in DECLENCHEURS:
            self.assertIn(x, d)
        self.assertIn("prototype compris", d)
        self.assertLessEqual(len(d), 1024)                # la limite des descriptions de skill (Claude Code et Codex)

    def test_temoin_negatif_la_description_d_avant_ne_les_portait_pas(self):
        t = self.SKILL.read_text(encoding="utf-8")
        debut = t.index(" Aussi avant tout skill, commande ou agent")
        avant = t[:debut] + t[t.index(" N'écrit rien", debut):]
        self.assertFalse(any(x in description(avant) for x in DECLENCHEURS))

    def test_le_corps_dit_le_canevas_d_un_outil(self):
        t = self.SKILL.read_text(encoding="utf-8")
        s = t[t.index("## Un outil, pas une offre"):]
        s = s[:s.index("\n## ", 3)]
        for x in ("à qui il sert", "ce qu'il produit", "ce qui le déclenche", "ce qu'il lit", "ce qu'il ne fait jamais",
                  "skill: <nom>", "--canevas <nom-court>", "perso canevas <chemin> non"):
            self.assertIn(x, s.replace("\n", " "))

    def test_les_voies_qui_ecrivent_un_skill_le_rattachent(self):
        for f in (".claude/skills/canevas/SKILL.md", ".claude/skills/modules/SKILL.md"):
            t = (ROOT / f).read_text(encoding="utf-8")
            self.assertIn("perso inscrire .claude/skills/<nom> --canevas <nom-court>", t, f)


# --- 3 et 4 : l'inscription avertit, `perso canevas` rattache, le rattrapage se dit une fois -------------------------
JOUR = date(2026, 12, 11)
QP = ["--quoi", "mes fiches de dégustation", "--pourquoi", "propre à mon atelier"]


class Base(unittest.TestCase):
    def setUp(self):
        from unittest import mock
        sys.path.insert(0, str(ROOT / "tests"))
        import init
        import test_init
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.d = Path(self._t.name).resolve() / "ada"
        rep = {**test_init.REP, "modules": ["pipeline"], "comptes": {"pro": "lou@exemple.fr"}, "priorites": ["projets"]}
        init.appliquer(init.plan(rep, self.d, date(2026, 11, 8)), self.d)
        p = mock.patch.dict("os.environ", {"SOLO_DONNEES": str(self.d)})
        p.start()
        self.addCleanup(p.stop)

    def commande(self, nom="degustation"):
        f = self.d / f".claude/commands/{nom}.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("---\ndescription: mes fiches de dégustation\n---\n", encoding="utf-8")
        return f".claude/commands/{nom}.md"

    def canevas(self, nom="fiches-degustation", skill=None):
        f = self.d / "00-boussole/canevas" / f"{nom}.yml"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(yaml.safe_dump({"type": "canevas", "projet": "atelier", "nom": "Mes fiches",
                                     **({"skill": skill} if skill else {}), "cases": {}}, allow_unicode=True),
                     encoding="utf-8")
        return nom

    def cli(self, *args):
        import perso
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = perso.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def entree(self, chemin):
        import perso
        return next(e for e in perso.lire(self.d) if e["chemin"] == chemin)


class InscrireAvertit(Base):
    def test_sans_canevas_inscrit_et_avertit(self):
        c = self.commande()
        code, out, _ = self.cli("inscrire", c, *QP)
        self.assertEqual(code, 0)                                          # jamais un refus
        self.assertIn(f"✅ {c} inscrit", out)
        self.assertIn(f"⚠️ aucun canevas rattaché à {c} : on le fait ?", out)
        self.assertIn(f"perso canevas {c} <nom-court>", out)
        self.assertNotIn("canevas", self.entree(c))

    def test_temoin_avec_un_canevas_pose_aucun_avertissement_et_le_champ_ecrit(self):
        c, n = self.commande(), self.canevas()
        code, out, _ = self.cli("inscrire", c, "--canevas", n, *QP)
        self.assertEqual(code, 0)
        self.assertNotIn("aucun canevas rattaché", out)
        self.assertEqual(self.entree(c)["canevas"], n)

    def test_un_canevas_qui_nomme_l_outil_compte_comme_rattache(self):
        """Le lien d'avant (07/12) : un canevas posé avec `skill: <nom>` est son canevas — pas d'avertissement."""
        c = self.commande()
        self.canevas("degustation-outil", skill="degustation")
        code, out, _ = self.cli("inscrire", c, *QP)
        self.assertEqual(code, 0)
        self.assertNotIn("aucun canevas rattaché", out)

    def test_canevas_inexistant_refuse_et_rien_n_est_ecrit(self):
        c = self.commande()
        self.canevas()
        for faux in ("pas-pose", "../../config/instance", "exemple", "non", "Majuscules"):
            code, _, err = self.cli("inscrire", c, "--canevas", faux, *QP)
            self.assertEqual(code, 1, faux)
            self.assertIn("⛔", err)
            self.assertFalse((self.d / "config/perso.yml").exists(), faux)
        _, _, err = self.cli("inscrire", c, "--canevas", "pas-pose", *QP)
        self.assertIn("posés : fiches-degustation", err)                   # le refus dit ce qui existe

    def test_reinscrire_garde_son_canevas(self):
        c, n = self.commande(), self.canevas()
        self.cli("inscrire", c, "--canevas", n, *QP)
        code, out, _ = self.cli("inscrire", c, "--quoi", "mes fiches, version 2", "--pourquoi", "toujours à moi")
        self.assertEqual(code, 0)
        self.assertEqual(self.entree(c)["canevas"], n)
        self.assertEqual(self.entree(c)["quoi"], "mes fiches, version 2")
        self.assertNotIn("aucun canevas rattaché", out)

    def test_l_api_sans_canevas_garde_la_forme_d_avant(self):
        """Témoin de compatibilité : sans `canevas`, l'entrée a exactement ses champs d'avant (aucun champ vide ajouté)."""
        import perso
        e = perso.inscrire(self.d, self.commande(), "q", "p", JOUR)
        self.assertEqual(set(e), {"chemin", "type", "quoi", "pourquoi", "depuis"})


class RattacherApresCoup(Base):
    def test_perso_canevas_rattache(self):
        c, n = self.commande(), self.canevas()
        self.cli("inscrire", c, *QP)
        code, out, _ = self.cli("canevas", c, n)
        self.assertEqual(code, 0, out)
        self.assertIn(f"rattaché au canevas « {n} »", out)
        self.assertEqual(self.entree(c)["canevas"], n)
        _, out, _ = self.cli("inscrire", c, *QP)                           # réinscrit : plus d'avertissement
        self.assertNotIn("aucun canevas rattaché", out)

    def test_temoins_negatifs_refus_sans_ecrire(self):
        c = self.commande()
        self.cli("inscrire", c, *QP)
        avant = (self.d / "config/perso.yml").read_bytes()
        self.assertEqual(self.cli("canevas", c, "pas-pose")[0], 1)          # canevas absent
        self.assertEqual(self.cli("canevas", ".claude/commands/autre.md", "non")[0], 1)   # entrée absente
        self.assertEqual((self.d / "config/perso.yml").read_bytes(), avant)


class DetacherInforme(Base):
    def test_detacher_informe_sans_bloquer(self):
        self.assertTrue((self.d / ".claude/commands/relance.md").is_symlink())
        code, out, _ = self.cli("detacher", "relance", "--quoi", "mes relances", "--pourquoi", "je la garde")
        self.assertEqual(code, 0)
        self.assertIn("ℹ️ aucun canevas rattaché à .claude/commands/relance.md : c'est une copie du moteur", out)
        self.assertNotIn("⚠️ aucun canevas", out)

    def test_temoin_detachee_puis_dite_non_plus_rien(self):
        import perso
        self.cli("detacher", "relance", "--quoi", "mes relances", "--pourquoi", "je la garde")
        self.cli("canevas", ".claude/commands/relance.md", "non")
        self.assertEqual(perso.sans_canevas(self.d, self.entree(".claude/commands/relance.md"), detache=True), "")


class Rattrapage(Base):
    def test_signale_une_fois_puis_plus(self):
        c = self.commande()
        self.cli("inscrire", c, *QP)
        _, out, _ = self.cli()
        self.assertIn(f"🧩 {c} n'a pas de canevas : on le fait ?", out)
        self.assertEqual(sum(x.startswith("🧩 ") for x in out.splitlines()), 1)   # une ligne par entrée
        self.assertIn("canevas_propose", self.entree(c))
        _, out, _ = self.cli()                                                # une fois : la seconde liste se tait
        self.assertNotIn("n'a pas de canevas", out)
        self.assertIn(f"✅ {c}", out)                                          # l'usage n'est pas bloqué

    def test_non_le_tait_pour_toujours(self):
        import perso
        c = self.commande()
        self.cli("inscrire", c, *QP)
        code, out, _ = self.cli("canevas", c, "non")
        self.assertEqual(code, 0)
        self.assertIn("pas de canevas pour celui-ci", out)
        _, out, _ = self.cli()
        self.assertNotIn("n'a pas de canevas", out)
        self.assertIn("· pas de canevas", out)
        self.assertEqual(perso.rattrapage(self.d, JOUR), "")
        self.assertNotIn("canevas_propose", self.entree(c))

    def test_temoin_une_entree_avec_canevas_n_est_jamais_signalee(self):
        c, n = self.commande(), self.canevas()
        self.cli("inscrire", c, "--canevas", n, *QP)
        d = self.commande("autre-outil")
        self.cli("inscrire", d, *QP)
        _, out, _ = self.cli()
        self.assertNotIn(f"🧩 {c} ", out)
        self.assertIn(f"🧩 {d} n'a pas de canevas", out)                     # témoin positif dans la même liste
        self.assertNotIn("canevas_propose", self.entree(c))

    def test_la_mise_a_jour_le_dit_et_ne_marque_pas_sous_plan(self):
        """Le rapport de la mise à jour (`init.rapport_perso`) : sous `--plan`, la ligne se lit, rien n'est écrit ;
        hors `--plan`, elle se dit et se marque — puis plus rien."""
        import init
        c = self.commande()
        self.cli("inscrire", c, *QP)
        avant = (self.d / "config/perso.yml").read_bytes()
        self.assertEqual(init.rapport_perso(self.d), "")                       # le scan seul (sans `marquer`) : inchangé
        self.assertIn(f"🧩 {c} n'a pas de canevas", init.rapport_perso(self.d, False))
        self.assertEqual((self.d / "config/perso.yml").read_bytes(), avant)    # plan : rien n'est écrit
        out = init.rapport_perso(self.d, True)
        self.assertIn(f"python3 scripts/ada.py perso canevas {c} <nom-court>", out)
        self.assertEqual(init.rapport_perso(self.d, True), "")

    def test_par_la_cli_de_l_instance(self):
        """Le chemin que prend l'instance (`scripts/<cli>.py perso …`, sous-processus), pas seulement perso.main."""
        import os
        import subprocess
        c, n = self.commande(), self.canevas()
        e = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"} | {"SOLO_DONNEES": str(self.d)}

        def ada(*a):
            return subprocess.run([sys.executable, "scripts/ada.py", "perso", *a], cwd=self.d, capture_output=True,
                                  text=True, env=e)
        r = ada("inscrire", c, *QP)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("⚠️ aucun canevas rattaché", r.stdout)
        r = ada()
        self.assertIn(f"🧩 {c} n'a pas de canevas", r.stdout)
        self.assertIn("→ suivi :", r.stdout)                                 # la marque écrite se dit (commit)
        self.assertNotIn("n'a pas de canevas", ada().stdout)                 # une fois
        r = ada("canevas", c, n)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"canevas « {n} »", ada().stdout)
        self.assertEqual(ada("canevas", c, "pas-pose").returncode, 1)        # témoin : refus par le vrai chemin

    def test_ni_la_marque_ni_le_canevas_ne_touchent_garde(self):
        """`ressemblances()` lit `garde` : un rapprochement tranché reste tranché."""
        import perso
        c = self.commande()
        self.cli("inscrire", c, *QP)
        perso.garder(self.d, c)
        perso.rattrapage(self.d, JOUR)
        self.cli("canevas", c, "non")
        self.assertEqual(self.entree(c)["garde"], ["tout"])


if __name__ == "__main__":
    unittest.main()
