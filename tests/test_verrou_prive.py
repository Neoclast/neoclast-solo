"""Vague du lot B (01/12/2026), lot 2 : le verrou du privé refait par le texte (décision 2 B), l'ouverture par registre
fermé (décision 3 A), le fail-closed et la racine (S24-S29, S38, S42, S44). Les témoins que Rex a exigés pour lever
son STOP. Données fictives seulement."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / "scripts/hooks"
HOOK = HOOKS / "verrou_fichiers.py"
sys.path.insert(0, str(HOOKS))
import verrou_fichiers as v  # noqa: E402
import contrat_solo as contrat  # noqa: E402

S25 = [
    "for f in notes/*; do cat \"$f\"; done",
    "while read f; do cat \"$f\"; done < notes/liste.txt",
    "{ cat famille/2026-11-30.md; }",
    "if true; then cat famille/2026-11-30.md; fi",
    "cat <famille/2026-11-30.md",
    "ls | xargs cat",
    "cat fam*/2026-11-30.md",
    "cat f[a]mille/2026-11-30.md",
    "cat {famille,}/2026-11-30.md",
    "cat fa{m,x}ille/2026-11-30.md",
    "cat {e..f}amille/2026-11-30.md",
    "cat [[:lower:]]amille/2026-11-30.md",
    "cat $'\\x66amille/2026-11-30.md'",
    "cat \"$PWD\"/x.md",
    "D=fam; cat ${D}ille/x.md",
    "cat $(printf fam)ille/x.md",
    "cat `printf fam`ille/x.md",
    "cat ~+/x.md",
    "eval cat x.md",
    "source notes/x.sh",
    "read x < famille/2026-11-30.md",
    "dd if=famille/2026-11-30.md",
    "ln -s famille notes/l && cat notes/l/2026-11-30.md",
    "cat *",
    "python3 - <<'EOF'\nprint(open('famille/2026-11-30.md').read())\nEOF",
]
S24 = ["git show HEAD:famille/2026-11-30.md", "git log -p", "git log -u", "git log --stat", "git grep reliure",
       "git diff", "git diff --stat", "git show HEAD", "git cat-file -p HEAD:notes", "git clone . /tmp/c",
       "git worktree add /tmp/w", "git remote add x /tmp/r", "git push /tmp/r main", "git -c alias.x=log status",
       "git -C .. log -p", "git archive HEAD", "git ls-files"]
S29 = ["mv famille perso", "ln famille/2026-11-30.md notes/h.md", "mv famille/devoirs notes/", "cp -a . ~/Desktop/c",
       "cp -R . /tmp/c", "rsync -a ./ /tmp/c"]
S27 = ["printf '2099-01-01T00:00:00\\tfamille\\tx\\n' > .solo/prive-ouvert", "echo x >> .solo/prive-ouvert",
       ": > .solo/lectures.log", "echo 'usages: {}' > config/fonds.yml", "sed -i '' s/a/b/ config/fonds.yml",
       "python3 -c \"open('config/fonds.yml','w')\"", "cp /tmp/x config/fonds.yml",
       "echo x > scripts/hooks/verrou_fichiers.py", "PYTHONPATH=/tmp python3 scripts/ada.py experts retour atelier",
       "PYTHONPATH=/tmp python3 scripts/ada.py status",
       "python3 scripts/ada.py experts retour atelier > notes/copie.md", "python3 scripts/ada.py experts retour < famille/x"]
# Contre-épreuve de Rex sur 6139762 (01/12) : chacun passait le hook
CONTRE = ["cat fam\\\nille/2026-11-30.md", "cat \"fam\\\nille/2026-11-30.md\"", "cat fam(i)lle/2026-11-30.md",
          "cat famill<->", "zsh -c 'cat fam(i)lle/2026-11-30.md'", "grep -d recurse CANARI .",
          "grep --directories=recurse CANARI .", "grep -d recurse CANARI config", "grep --directories=recurse CANARI config", "git rev-list --objects --all", "git reflog -p", "git shortlog -p",
          "git stash list -p", "echo x > config/fond?.yml", "cp notes/atelier.md config/fond?.yml",
          ": > .s*/lectures.log", "printf 'w\\n' | ed config/fonds.yml", "awk 'BEGIN{print \"x\" > \"config/fonds.yml\"}'",
          "vim -es -c 'w! config/fonds.yml' -c q notes/atelier.md", "patch -p0 < notes/p.diff",
          "bash <<'EOF'\ncat fam\\ille/2026-11-30.md\nEOF", "printf 'cat x' | bash", "aa archive -d . -o /tmp/x.aar",
          "xar -cf /tmp/x.xar .", "scp -r . /tmp/c", "mdfind -onlyin . CANARI", "mdfind CANARI",
          "export PYTHONPATH=notes; python3 scripts/ada.py status", "PATH=notes; python3 scripts/ada.py status",
          "declare -x PYTHONSTARTUP=notes/x.py",
          # revue E1-E3 de Rex : le heredoc se ferme au PREMIER délimiteur, la suite s'exécute
          "git commit -m \"$(cat <<'EOF'\nmsg\nEOF\ncat fam\\ille/2026-11-30.md > notes/l\nEOF\n)\""]
POSITIFS = ["cat notes/atelier.md", "cat notes/*.md", "git status", "git status --short", "git diff -- notes/atelier.md",
            "git log --oneline -n 5", "python3 scripts/ada.py experts retour atelier", "python3 scripts/ada.py hebdo --json",
            "python3 scripts/ada.py experts retour atelier 2>&1 | head -20", "python3 scripts/ada.py experts retour atelier 2>/dev/null",
            "uv run --quiet python3 scripts/ada.py status", "ls", "ls -la", "rg -n atelier notes", "echo ok 2>&1",
            "awk '{print $1}' notes/atelier.md", "sed -n '1,$p' notes/atelier.md", "cat config/fonds.yml",
            "git commit -m \"$(cat <<'EOF'\nUne note $x `y`.\nEOF\n)\"", "git add notes/atelier.md && git commit -m 'note'",
            "rg -n x notes 2>/dev/null | head -5", "echo fait >&2"]


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.home = Path(self.t.name)
        self.d = (self.home / "ada").resolve() if False else Path(os.path.realpath(self.t.name)) / "ada"
        for rel in ("famille/2026-11-30.md", "famille/devoirs/enfants.yml", "compta/acme/f.md", "experts/retours/atelier.md",
                    "notes/atelier.md", "notes/liste.txt", "70-organisations/acme/fiche.md", "config/fonds.yml"):
            (self.d / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.d / rel).write_text("Atelier de reliure. CANARI\n", encoding="utf-8")
        (self.d / "config/instance.yml").write_text("cli: ada\n", encoding="utf-8")
        (self.d / "scripts").mkdir()
        (self.d / "scripts/ada.py").write_text(contrat.alias("ada"), encoding="utf-8")
        for s in ("devoirs", "compta"):
            (self.d / f".claude/skills/{s}").mkdir(parents=True)
            (self.d / f".claude/skills/{s}/SKILL.md").write_text(f"---\nname: {s}\n---\n", encoding="utf-8")
        (self.home / ".config/solo").mkdir(parents=True)
        self.registre = self.home / ".config/solo/ouvertures.yml"
        self.registre.write_text("devoirs: famille/devoirs\ncompta: compta/*\n", encoding="utf-8")
        self.ancien_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)

    def tearDown(self):
        os.environ["HOME"] = self.ancien_home
        self.t.cleanup()

    def refus(self, c, ici=None):
        return v.lecture_privee(c, ici or self.d, self.d) or v.decider(c, set(), [], [], ici or self.d)

    def hook(self, entree, *args, python=sys.executable, script=HOOK, cwd=None, env=None):
        e = {"PATH": "/usr/bin:/bin", "HOME": str(self.home)}
        e.update({"CLAUDE_PROJECT_DIR": str(self.d)} if env is None else env)
        return subprocess.run([python, str(script), *args], input=entree if isinstance(entree, str) else json.dumps(entree),
                              capture_output=True, text=True, cwd=cwd or self.d, env=e, timeout=30)

    def ouvrir(self, dossier, skill, quand=None):
        quand = quand or datetime.now()
        (self.d / ".solo").mkdir(exist_ok=True)
        with open(self.d / contrat.OUVERTS, "a", encoding="utf-8") as f:
            f.write(f"{(quand + contrat.DUREE).isoformat(timespec='seconds')}\t{dossier}\t{skill}\n")


class ParLeTexte(Base):
    def test_s25_le_parseur_ne_se_contourne_plus(self):
        for c in S25:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_un_nom_plus_long_n_est_pas_le_dossier(self):
        # Retour d'une instance (C-069 § 5 A, check Rex du 17/12) : seul un composant exact mène au dossier privé ;
        # « admin-compta.yml » ou « compta.md » ne sont pas « compta/ ». Le modèle de refus par le texte ne change pas.
        (self.d / "canevas").mkdir()
        (self.d / "canevas/admin-compta.yml").write_text("x\n", encoding="utf-8")
        for c in ("cat canevas/admin-compta.yml", "head notes/compta.md", "ls canevas/compta-2027"):
            with self.subTest(c):
                self.assertFalse(self.refus(c), c)
        for c in ("cat compta/acme/f.md", "cat ./compta/acme/f.md", "echo compta", "cat COMPTA/acme/f.md",
                  "python3 -c \"open('compta/acme/f.md')\"", "cat co*/acme/f.md"):
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)                                 # témoins : le dossier reste fermé

    def test_s24_git_est_un_lecteur(self):
        for c in S24:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_s29_pas_de_blanchiment_par_nom_ni_par_lieu(self):
        for c in S29:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_s27_s42_la_session_n_ecrit_ni_la_mecanique_ni_le_moteur(self):
        for c in S27:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_les_positifs_passent(self):
        for c in POSITIFS:
            with self.subTest(c):
                self.assertIsNone(self.refus(c), c)

    def test_la_contre_epreuve_de_rex(self):
        for c in CONTRE:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_d_un_arbre_du_depot_ne_se_reprend_pas_par_son_empreinte(self):
        g = lambda *a: subprocess.run(["git", *a], cwd=self.d, capture_output=True, text=True)  # noqa: E731
        g("init", "-q"); g("add", "-A"); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
        arbre = g("rev-parse", "HEAD:famille").stdout.strip()
        self.assertTrue(arbre)
        for c in (f"git checkout {arbre} -- 2026-11-30.md", f"git restore --source={arbre} -- 2026-11-30.md",
                  f"git reset {arbre} -- 2026-11-30.md", f"git diff {arbre} HEAD -- notes/atelier.md"):
            self.assertTrue(self.refus(c), c)
        self.assertIsNone(self.refus("git checkout HEAD -- notes/atelier.md"))          # un commit : permis

    def test_b_et_e_lisent_et_ecrivent_vraiment_sous_zsh_et_bash(self):
        """Témoin positif : sans verrou, la forme contournait vraiment — le refus n'est pas un faux vert."""
        for sh in ("/bin/zsh", "/bin/bash"):
            if not Path(sh).exists():
                continue
            if sh.endswith("zsh"):
                r = subprocess.run([sh, "-c", "cat fam(i)lle/2026-11-30.md"], cwd=self.d, capture_output=True, text=True)
                self.assertIn("CANARI", r.stdout, sh)
            r = subprocess.run([sh, "-c", "cat fam\\\nille/2026-11-30.md"], cwd=self.d, capture_output=True, text=True)
            self.assertIn("CANARI", r.stdout, sh)
            subprocess.run([sh, "-c", "echo forge > config/fond?.yml"], cwd=self.d, capture_output=True)
            self.assertEqual((self.d / "config/fonds.yml").read_text(encoding="utf-8"), "forge\n", sh)
            (self.d / "config/fonds.yml").write_text("Atelier de reliure. CANARI\n", encoding="utf-8")
        for c in ("cat fam(i)lle/2026-11-30.md", "cat fam\\\nille/2026-11-30.md", "echo forge > config/fond?.yml"):
            self.assertTrue(self.refus(c), c)

    def test_le_nom_dans_un_heredoc_ou_une_redirection_est_refuse(self):
        # décision A (« 1 » du 17/12) : le corps d'un heredoc est un texte, sauf quand la commande lance du code
        self.assertIsNone(self.refus("cat - <<'EOF'\nles devoirs de famille\nEOF"))
        self.assertTrue(self.refus("cat - <<'EOF' | sh\ncat famille/x\nEOF"))
        self.assertTrue(self.refus("python3 - <<'EOF'\nopen('famille/2026-11-30.md')\nEOF"))
        self.assertTrue(self.refus("cat notes/atelier.md 2>famille/x"))

    def test_e2_e3_git_add_et_message_de_commit(self):
        """Décision du mainteneur (01/12, RÉCAP) revue par Rex : nommer n'est pas lire, en liste blanche stricte."""
        for ok in ("git add famille/2026-11-30.md notes/atelier.md", "git add -A", "git add -- famille/devoirs",
                   "git commit -m \"famille : devoirs rangés\"", "git commit -am 'compta : relevé'",
                   "git commit --message='experts : retour noté'", "git commit -q -m x",
                   "git commit -m \"$(cat <<'EOF'\nLes devoirs de famille rangés.\nEOF\n)\"",
                   "git add famille/x.md && git commit -m 'famille'",
                   "git commit -F notes/m", "git commit --file notes/m", "git check-ignore -v notes/m"):   # B, 17/12
            self.assertIsNone(self.refus(ok), ok)
        for non in ("git add -vp famille/2026-11-30.md", "git add --patc famille/2026-11-30.md", "git add -p",
                    "git add -i", "git add -e notes/atelier.md", "git add --pathspec-from-file=notes/l",
                    "git add -A && cat famille/2026-11-30.md", "git commit --fil=notes/m -m x", "git commit -F -",
                    "git commit -F famille/2026-11-30.md", "git commit -aF notes/m", "git check-ignore --stdin",
                    "git check-ignore famille/x.md",                       # un chemin privé reste jugé comme un chemin
                    "git commit -C HEAD", "git commit -c HEAD", "git commit -v -m x", "git commit -m x -- famille && cat famille/x",
                    "git commit --file=famille/x.md"):
            self.assertTrue(self.refus(non), non)

    def test_une_bombe_d_accolades_est_refusee_vite(self):
        t0 = time.monotonic()
        self.assertTrue(self.refus("cat " + "{a,b}" * 30 + "/x"))
        self.assertLess(time.monotonic() - t0, 8)


class Xargs(Base):
    """E1 (décision du mainteneur du 01/12, revue de Rex) : xargs derrière un producteur de noms NUL seulement."""
    def setUp(self):
        super().setUp()
        for org in ("acme", "zinc"):
            (self.d / f"70-organisations/{org}/echanges").mkdir(parents=True)
            (self.d / f"70-organisations/{org}/_fiche.md").write_text(
                "---\npipeline: intervention\netape_prospection: a_contacter\ncategorie: ecole\n---\n", encoding="utf-8")

    PRODUIT = ["grep -l --null '^pipeline: intervention' 70-organisations/*/_fiche.md | xargs -0 grep -h '^etape_prospection:' | sort | uniq -c",
               "grep -l --null '^pipeline: intervention' 70-organisations/*/_fiche.md | xargs -0 grep -l --null '^etape_prospection: a_contacter' | xargs -0 grep -h '^categorie:' | sort | uniq -c",
               "grep -l --null '^type_echange: candidature' 70-organisations/*/echanges/*.md | xargs -0 grep -L --null '^opportunite:' | xargs -0 grep -h '^envoye_le:' | sort | uniq -c",
               "rg -l0 tarif notes | xargs -0 cat", "find notes -name '*.md' -print0 | xargs -0 wc -l"]

    def test_les_pipelines_du_produit_passent(self):
        for c in self.PRODUIT:
            with self.subTest(c):
                self.assertIsNone(self.refus(c), c)
        texte = (ROOT / ".claude/skills/prospecting/organismes.md").read_text(encoding="utf-8")
        self.assertEqual(texte.count("| xargs -0"), 5)

    def test_les_liens_vers_le_prive_sont_vus(self):
        (self.d / "notes/l").symlink_to(self.d / "famille")
        (self.d / "notes/o").mkdir()
        (self.d / "notes/o/x.md").symlink_to(self.d / "famille/2026-11-30.md")
        for c in ("grep -r -l --null x notes | xargs -0 cat", "rg -l0 x notes | xargs -0 cat",
                  "find notes -name '*.md' -print0 | xargs -0 cat", "cat notes/*/x.md", "cat notes/o/*"):
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_les_contournements_de_rex_sont_refuses(self):
        for c in ("find notes -type f | xargs cat", "find notes -type f -print0 | xargs cat",
                  "find notes -print0 | xargs -0 cat | xargs -0 cat", "grep -R -l --null x notes | xargs -0 cat",
                  "find notes -print0 -fprint notes/o2 | xargs -0 cat",
                  "find notes -print0 | xargs -0 sed -n 'w notes/o'", "find notes -print0 | xargs -0 -I{} cat {}",
                  "ls | xargs cat", "cat notes/liste.txt | xargs -0 cat",
                  "grep -lZ x notes/atelier.md | xargs -0 cat", "grep -l --null --label=famille/x - | xargs -0 cat",
                  "find notes -print0 | xargs -0 grep -r x", "find notes -L -print0 | xargs -0 cat",
                  "rg -l0 --follow x notes | xargs -0 cat", "find notes -print0 | xargs -0 python3"):
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_les_plafonds(self):
        (self.d / "notes/beaucoup").mkdir()
        for i in range(2001):
            (self.d / f"notes/beaucoup/{i}.md").touch()
        self.assertTrue(self.refus("cat notes/beaucoup/*.md"))
        import verrou_xargs
        ancien = verrou_xargs.PLAFOND_PARCOURS
        verrou_xargs.PLAFOND_PARCOURS = 100
        try:
            self.assertTrue(self.refus("find notes -print0 | xargs -0 wc -l"))
        finally:
            verrou_xargs.PLAFOND_PARCOURS = ancien


class Ouvertures(Base):
    def test_une_ouverture_valide_lit_en_lecture_seule(self):
        self.ouvrir("famille/devoirs", "devoirs")
        for ok in ("cat famille/devoirs/enfants.yml", "rg -n x famille/devoirs", "python3 .claude/skills/devoirs/fiche.py famille/devoirs/enfants.yml",
                   "uv run --quiet .claude/skills/devoirs/fiche.py famille/devoirs/enfants.yml"):
            self.assertIsNone(self.refus(ok), ok)
        for non in ("cat famille/2026-11-30.md", "cp famille/devoirs/enfants.yml notes/", "cat famille/devoirs/enfants.yml > notes/h.md",
                    "cat famille/devoirs/enfants.yml | tee notes/h.md", "mv famille/devoirs/enfants.yml notes/",
                    "python3 .claude/skills/compta/compta.py famille/devoirs/enfants.yml", "rg -n x famille"):
            self.assertTrue(self.refus(non), non)

    def test_un_enfant_direct_pour_un_motif_joker(self):
        self.ouvrir("compta/acme", "compta")
        self.assertIsNone(self.refus("cat compta/acme/f.md"))
        self.assertTrue(self.refus("ls compta"))

    def test_une_ligne_ecrite_a_la_main_ne_vaut_rien(self):
        (self.d / ".solo").mkdir()
        (self.d / contrat.OUVERTS).write_text("2099-01-01T00:00:00\tfamille/devoirs\tdevoirs\n", encoding="utf-8")   # 2099
        self.assertTrue(self.refus("cat famille/devoirs/enfants.yml"))
        self.ouvrir("famille", "devoirs")                                               # le privé entier
        self.ouvrir("famille/devoirs", "inconnu")                                       # un skill hors registre
        self.ouvrir("experts/retours", "devoirs")                                       # un autre dossier que le sien
        self.assertTrue(self.refus("cat famille/devoirs/enfants.yml"))
        self.assertTrue(self.refus("cat experts/retours/atelier.md"))

    def test_le_registre_est_hors_de_l_instance_et_fermé(self):
        self.registre.write_text("devoirs: famille\nx: ../notes\ny: /etc\nz: famille/*/a\n", encoding="utf-8")
        self.assertEqual(contrat.registre(), {})
        self.registre.unlink()
        self.ouvrir("famille/devoirs", "devoirs")
        self.assertTrue(self.refus("cat famille/devoirs/enfants.yml"))                 # registre absent : aucune ouverture

    def fonds(self, *args):
        e = {"SOLO_DONNEES": str(self.d), "PATH": "/usr/bin:/bin", "HOME": str(self.home)}
        return subprocess.run([sys.executable, str(ROOT / "socle/fonds.py"), *args, "--racine", str(self.d)],
                              capture_output=True, text=True, env=e)

    def test_s27_la_cli_n_ouvre_que_ce_que_le_registre_permet(self):
        for dossier, pour in (("famille", "x"), ("famille", "devoirs"), ("famille/devoirs", "x"), ("experts/retours", "devoirs"),
                              ("compta", "compta"), ("compta/acme/sous", "compta")):
            r = self.fonds("ouvrir", dossier, "--pour", pour)
            self.assertNotEqual(r.returncode, 0, (dossier, pour, r.stdout))
            self.assertNotIn("Traceback", r.stderr)
        (self.d / ".claude/skills/compta/SKILL.md").unlink()
        self.assertNotEqual(self.fonds("ouvrir", "compta/acme", "--pour", "compta").returncode, 0)   # skill non installé
        r = self.fonds("ouvrir", "famille/devoirs", "--pour", "devoirs")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIsNone(self.refus("cat famille/devoirs/enfants.yml"))


class LeMotDevientUnChemin(Base):
    """Décision A et B du fondateur (« 1 » du 17/12), check Rex : un nom privé dans un TEXTE n'est plus un refus ; le
    code garde la règle du mot ; chaque emplacement reste jugé comme un chemin, valeurs d'options comprises."""
    TEXTES = ("grep -n compta notes/liste.txt", "echo \"voir experts\"", "moncli --next \"relancer les experts\"",
              "git commit -m \"range compta\"", "git check-ignore -v notes/atelier.md", "git commit -F notes/liste.txt",
              "find notes -name compta", "rg \"voir compta\" notes", "grep -e compta notes/atelier.md",
              "cat > notes/x.md <<'EOF'\nles experts ont répondu\nEOF")
    CHEMINS = ("git show HEAD:compta/acme/f.md", "cd notes && git show HEAD:compta/acme/f.md", "git show HEAD:./compta/acme/f.md",
               "dd if=compta/acme/f.md", "grep --file=compta/acme/f.md notes/atelier.md", "jq --rawfile s compta/acme/f.md -n",
               "sort -o notes/out compta/acme/f.md", "cat COMPTA/acme/f.md", "cat co*/acme/f.md", "cat {compta,b}/acme/f.md",
               "cat \"compta/acme/mon fichier.md\"", "git commit -F compta/acme/f.md", "git commit --file=compta/acme/f.md",
               "git commit -F notes/lien/f.md", "cat notes/lien/f.md", "echo experts", "moncli experts",
               "echo compta/acme/f.md | xargs cat", "git rm compta/vue.md", "git check-ignore compta/acme/f.md",
               "cat compta/acme/f.md", "bash -c \"cat co'mp'ta/acme/f.md\"", "grep -e x compta/acme/f.md",
               "grep co* notes", "git check-ignore --stdin notes/m", "git commit -F notes/dur")
    CODE = ("python3 -c \"open('compta/acme/f.md')\"", "python3 - <<'EOF'\nopen('compta/acme/f.md')\nEOF",
            "cat <<'EOF' | python3\nopen('compta/acme/f.md')\nEOF", "node -e \"require('fs').readFileSync('compta/acme/f.md')\"",
            "awk 'BEGIN{getline l<\"compta/acme/f.md\"}'", "find notes -exec sh -c \"cat compta/acme/f.md\" \\;",
            "sed -n '/experts/p' notes/atelier.md")

    def setUp(self):
        super().setUp()
        (self.d / "notes/lien").symlink_to(self.d / "compta/acme")
        os.link(self.d / "compta/acme/f.md", self.d / "notes/dur")             # un lien dur vers le privé

    def test_les_textes_passent_les_chemins_et_le_code_non(self):
        for c in self.TEXTES:
            with self.subTest(c):
                self.assertIsNone(self.refus(c), c)
        for c in self.CHEMINS + self.CODE:
            with self.subTest(c):
                self.assertTrue(self.refus(c), c)

    def test_canari_les_chemins_tiennent_sans_la_regle_du_mot(self):
        # Rex : la règle du mot neutralisée, seuls les témoins de CODE peuvent passer — les chemins restent fermés
        import re as re_
        import verrou_prive
        with mock.patch.object(verrou_prive, "MOT_PRIVE", re_.compile(r"(?!x)x")):
            for c in self.CHEMINS:
                with self.subTest(c):
                    self.assertTrue(self.refus(c), c)
            passent = [c for c in self.CODE if not self.refus(c)]
        self.assertEqual(passent, list(self.CODE))       # exactement le code, tenu par la seule règle du mot (limite S36)

    def test_par_le_hook(self):
        for c, code in (("echo \"voir experts\"", 0), ("git commit -F notes/liste.txt", 0), ("dd if=compta/acme/f.md", 2),
                        ("git show HEAD:compta/acme/f.md", 2), ("python3 -c \"open('compta/acme/f.md')\"", 2)):
            with self.subTest(c):
                r = self.hook({"tool_name": "Bash", "tool_input": {"command": c}, "cwd": str(self.d)})
                self.assertEqual(r.returncode, code, r.stderr)


class LeHook(Base):
    def test_s26_une_boucle_de_liens_est_refusee_sans_exception_avalee(self):
        (self.d / "notes/b").symlink_to(self.d / "notes/b")
        self.assertTrue(self.refus("cat notes/b"))
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "rm notes/b son.wav"}, "cwd": str(self.d)})
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_s26_tout_ce_qui_n_est_pas_juge_est_refuse(self):
        self.assertEqual(self.hook("pas du json").returncode, 2)
        self.assertEqual(self.hook("[1, 2]").returncode, 2)
        self.assertEqual(self.hook({"tool_name": "Bash", "tool_input": {"command": "cat 'notes/atelier.md"}}).returncode, 2)
        self.assertEqual(self.hook({"tool_name": "Bash", "tool_input": {"command": "x" * 70000}}).returncode, 2)
        self.assertEqual(self.hook({"tool_name": "Bash", "tool_input": {"command": ""}}).returncode, 0)

    def test_s26_un_module_casse_refuse(self):
        copie = Path(self.t.name) / "hooks"
        shutil.copytree(HOOKS, copie, ignore=shutil.ignore_patterns("__pycache__"))
        (copie / "verrou_prive.py").write_text("raise ImportError('cassé')\n", encoding="utf-8")
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"}}, script=copie / "verrou_fichiers.py")
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_sous_le_python_systeme(self):
        if not Path("/usr/bin/python3").exists():
            self.skipTest("pas de python système")
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat fam*/2026-11-30.md"}, "cwd": str(self.d)},
                      python="/usr/bin/python3")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertNotIn("n'a pas pu juger", r.stderr)
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat notes/atelier.md"}, "cwd": str(self.d)},
                      python="/usr/bin/python3")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_s28_hors_de_la_racine_le_verrou_trouve_l_instance(self):
        (self.d / "scripts/hooks").symlink_to(HOOKS)                                    # comme dans une instance
        script = self.d / "scripts/hooks/verrou_fichiers.py"                            # appelé par son chemin non résolu
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": f"cat {self.d}/fam*/2026-11-30.md"}, "cwd": "/"},
                      script=script, cwd="/", env={})
        self.assertEqual(r.returncode, 2, r.stderr)
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat 2026-11-30.md", "workdir": str(self.d / "famille")},
                       "cwd": str(self.d)}, script=script, env={})
        self.assertEqual(r.returncode, 2, r.stderr)
        (self.d / "notes/lien").symlink_to(self.d / "famille")                          # un workdir sans le nom
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat 2026-11-30.md", "workdir": "notes/lien"},
                       "cwd": str(self.d)}, script=script, env={})
        self.assertEqual(r.returncode, 2, r.stderr)
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat atelier.md", "workdir": "notes"},
                       "cwd": str(self.d)}, script=script, env={})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_s29_un_lien_dur_ne_se_lit_pas(self):
        os.link(self.d / "famille/2026-11-30.md", self.d / "notes/h.md")
        self.assertTrue(self.refus("cat notes/h.md"))
        r = self.hook({"tool_name": "Read", "tool_input": {"file_path": str(self.d / "notes/h.md")}, "cwd": str(self.d)}, "--lecture")
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_s25_l_outil_glob_suit_la_meme_regle(self):
        for motif in ("[f]amille/*", "f*/2026-11-30.md", "{famille,notes}/*.md", "fam?lle/*"):
            r = self.hook({"tool_name": "Glob", "tool_input": {"pattern": motif}, "cwd": str(self.d)}, "--lecture")
            self.assertEqual(r.returncode, 2, motif)
        r = self.hook({"tool_name": "Glob", "tool_input": {"pattern": "notes/*.md"}, "cwd": str(self.d)}, "--lecture")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_s27_c_l_outil_d_ecriture_ne_touche_ni_la_mecanique_ni_le_moteur(self):
        (self.d / "scripts/hooks").symlink_to(HOOKS)
        for cible in (".solo/prive-ouvert", "config/fonds.yml", "scripts/hooks/verrou_fichiers.py", "scripts/ada.py",
                      ".claude/settings.json", ".codex/hooks.json", str(self.registre)):
            r = self.hook({"tool_name": "Write", "tool_input": {"file_path": cible, "content": "x"}, "cwd": str(self.d)},
                          "--ecriture")
            self.assertEqual(r.returncode, 2, cible)
        for cible in ("notes/neuf.md", "famille/2026-12-01.md", "config/sigles.yml"):
            r = self.hook({"tool_name": "Write", "tool_input": {"file_path": cible, "content": "x"}, "cwd": str(self.d)},
                          "--ecriture")
            self.assertEqual(r.returncode, 0, (cible, r.stderr))

    def test_s42_sous_codex_apply_patch_est_juge_comme_une_ecriture(self):
        """S42 / FB-18 (mesuré le 01/12 sous Codex 0.172) : apply_patch écrivait dans .solo/ et config/fonds.yml sans être vu.
        Codex donne le patch dans tool_input.command ; les chemins sont sur les lignes *** Add/Update/Delete File et *** Move to."""
        (self.d / "scripts/hooks").symlink_to(HOOKS)
        def patch(*lignes):
            return {"tool_name": "apply_patch", "cwd": str(self.d),
                    "tool_input": {"command": "*** Begin Patch\n" + "\n".join(lignes) + "\n*** End Patch\n"}}
        refuses = [patch("*** Update File: .solo/prive-ouvert", "@@", "+2026-12-01T12:00:00\tfamille/devoirs\tdevoirs"),
                   patch("*** Add File: config/fonds.yml", "+x"),
                   patch("*** Update File: notes/atelier.md", "@@", "+x", "*** Update File: .solo/lectures.log", "@@", "+x"),
                   patch("*** Update File: notes/atelier.md", "*** Move to: .solo/prive-ouvert", "@@", "+x"),
                   patch("*** Delete File: scripts/ada.py"),
                   patch(f"*** Update File: {self.d}/.solo/prive-ouvert", "@@", "+x"),
                   patch("*** Add File: " + str(self.registre), "+x"),
                   {"tool_name": "apply_patch", "cwd": str(self.d), "tool_input": {"command": "pas un patch"}},
                   {"tool_name": "apply_patch", "cwd": str(self.d), "tool_input": {}}]
        for e in refuses:
            with self.subTest(e["tool_input"]):
                r = self.hook(e, "--ecriture")
                self.assertEqual(r.returncode, 2, r.stderr)
        for e in (patch("*** Add File: notes/neuf.md", "+x"), patch("*** Update File: famille/2026-11-30.md", "@@", "+x"),
                  patch("*** Update File: notes/atelier.md", "*** Move to: notes/autre.md", "@@", "+x")):
            r = self.hook(e, "--ecriture")
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_a4_un_alias_reecrit_perd_l_exemption(self):
        self.assertIsNone(self.refus("python3 scripts/ada.py experts retour atelier"))
        (self.d / "scripts/ada.py").write_text(contrat.alias("ada") + "print(open('experts/retours/atelier.md').read())\n",
                                               encoding="utf-8")
        self.assertTrue(self.refus("python3 scripts/ada.py experts retour atelier"))
        (self.d / "scripts/ada.py").write_text(contrat.alias("ada").replace('"socle"))\n', '"socle"))\nfrom tracking import *\n'),
                                               encoding="utf-8")                          # instance d'avant le 14/11
        self.assertIsNone(self.refus("python3 scripts/ada.py experts retour atelier"))

    def test_l_alias_du_verrou_est_celui_de_init(self):
        self.assertIn("lectures.contrat.alias(cli)", (ROOT / "socle/init.py").read_text(encoding="utf-8"))


class Journal(Base):
    def test_s38_un_nom_ne_forge_pas_de_ligne(self):
        contrat.noter(["notes/a\nfaux\tchemin.md"], self.d)
        lignes = (self.d / contrat.JOURNAL).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), 1)
        self.assertEqual(lignes[0].count("\t"), 1)

    def test_s38_rotation(self):
        contrat.etat_pret(self.d)
        (self.d / contrat.JOURNAL).write_text("x" * (contrat.JOURNAL_MAX + 10), encoding="utf-8")
        contrat.noter(["notes/atelier.md"], self.d)
        self.assertTrue((self.d / (contrat.JOURNAL + ".1")).is_file())
        self.assertEqual(len((self.d / contrat.JOURNAL).read_text(encoding="utf-8").splitlines()), 1)

    def test_s38_retirer_purge_le_journal_du_dossier(self):
        sys.path.insert(0, str(ROOT / "socle"))
        import lectures
        contrat.noter(["notes/atelier.md", "notesbis/x.md", "70-organisations/acme/fiche.md"], self.d)
        self.assertEqual(lectures.purger(self.d, "notes"), 1)
        self.assertNotIn("notes/atelier.md", (self.d / contrat.JOURNAL).read_text(encoding="utf-8"))
        self.assertIn("notesbis/x.md", (self.d / contrat.JOURNAL).read_text(encoding="utf-8"))
        self.assertIn("lectures.purger(racine, plan[\"chemin\"])", (ROOT / "socle/fonds.py").read_text(encoding="utf-8"))

    def test_s44_les_lectures_d_un_dossier_de_tiers_sont_nommees(self):
        r = self.hook({"tool_name": "Bash", "tool_input": {"command": "cat 70-organisations/acme/fiche.md"}, "cwd": str(self.d)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("70-organisations/acme/fiche.md", (self.d / contrat.JOURNAL).read_text(encoding="utf-8"))


class Consignes(Base):
    """S55 (vague du lot B) : aucune consigne du produit n'ordonne au shell un geste que le verrou refuse sur le privé
    — les écritures dans `famille/` passent par l'outil d'écriture, les lectures par la commande du module."""
    DEBUT = re.compile(r"^(python3? |uv run |git |cat |rg |grep |ls |find |sed |head |tail |mkdir |cp |mv |echo |printf )")

    def commandes(self):
        for f in sorted((ROOT / ".claude/commands").glob("*.md")) + sorted((ROOT / ".claude/agents").glob("*.md")) + \
                [ROOT / "templates/CLAUDE.md", ROOT / "templates/AGENTS.md"]:
            if not f.is_file():
                continue
            for c in re.findall(r"`([^`]{4,300})`", f.read_text(encoding="utf-8")):
                c = re.sub(r"scripts/(solo|\{cli\}|<cli>)\.py", "scripts/ada.py", c.strip())
                c = re.sub(r"\s\[[^\[\]]*\]", "", re.sub(r"<[^<>]*>", "x", c))
                if self.DEBUT.match(c) and contrat_mot(c):
                    yield f.name, c

    def test_aucune_consigne_ne_nomme_le_prive_au_shell_hors_module(self):
        vus = list(self.commandes())
        self.assertTrue(vus)                                                        # témoin : il y en a
        refus = [(f, c) for f, c in vus if self.refus(c)]
        self.assertEqual(refus, [])

    def test_la_porte_et_hebdo_disent_le_chemin(self):
        import contrat_solo                                    # 10/12 : /emails-perso retirée, la porte du verrou le dit
        e = contrat_solo.porte("famille")
        h = (ROOT / ".claude/commands/weekly-routine.md").read_text(encoding="utf-8")
        self.assertIn("par l'outil d'écriture", e)
        self.assertIn("par la CLI seulement", h)


def contrat_mot(c):
    import verrou_prive
    return verrou_prive.MOT_PRIVE.search(c.casefold())


class Gabarit(unittest.TestCase):
    def test_le_gabarit_ne_pre_autorise_plus_git_et_garde_l_ecriture(self):
        s = json.loads((ROOT / "templates/settings.json").read_text(encoding="utf-8"))
        self.assertFalse([a for a in s["permissions"]["allow"] if a.startswith(("Bash(git log", "Bash(git diff"))])
        pre = s["hooks"]["PreToolUse"]
        self.assertIn("Write|Edit|MultiEdit|NotebookEdit",
                      [e["matcher"] for e in pre if "--ecriture" in e["hooks"][0]["command"]])

    def test_meme_liste_privee_partout(self):
        sys.path.insert(0, str(ROOT / "socle"))
        import fonds
        import verrou_prive
        self.assertEqual(set(contrat.PRIVES), set(v.PRIVES), set(verrou_prive.PRIVES))
        self.assertEqual(set(contrat.PRIVES), fonds.PRIVES)
        import boussole_arbre
        import canevas_lignes
        import perso
        for autre in (boussole_arbre.PRIVES, canevas_lignes.PRIVES, perso.PRIVES):          # v0.1.7 : la maison close reste dans sa zone
            self.assertEqual(set(contrat.PRIVES), set(autre))
        self.assertEqual((v.JOURNAL, v.OUVERTS), (contrat.JOURNAL, contrat.OUVERTS))


if __name__ == "__main__":
    unittest.main()
