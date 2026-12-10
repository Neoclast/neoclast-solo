"""Le verrou des fichiers protégés (rangement, 25/11/2026) : ni supprimés, ni déplacés, ni écrasés, ni convertis."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "scripts/hooks/verrou_fichiers.py"
sys.path.insert(0, str(ROOT / "scripts/hooks"))
import verrou_fichiers as v  # noqa: E402


class Verrou(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        (self.d / "config").mkdir()
        (self.d / "config/rangement.yml").write_text((ROOT / "templates/config/rangement.yml").read_text(encoding="utf-8")
                                                     .replace("chemins: []", f"chemins: [{self.d / 'Archives'}]"), encoding="utf-8")
        for f in ("Sons/set.wav", "Sons/notes.txt", "Vrac/a.txt", "Vrac/sous/b.txt", "Archives/2019/x.txt"):
            (self.d / f).parent.mkdir(parents=True, exist_ok=True)
            (self.d / f).write_text("x", encoding="utf-8")
        self.exts, self.chemins = v.proteges(self.d / "config/rangement.yml")

    def tearDown(self):
        self.t.cleanup()

    def juger(self, commande):
        return v.decider(commande, self.exts, self.chemins)

    def test_la_config_se_lit_sans_dependance_en_ligne_ou_en_bloc(self):
        self.assertIn("wav", self.exts)
        self.assertIn("dng", self.exts)
        self.assertEqual(self.chemins, [self.d / "Archives"])
        f = self.d / "bloc.yml"
        f.write_text("racines: []\nproteges:\n  extensions:\n    - .WAV   # son\n    - psd\n  chemins:\n    - ~/Musique\nseuils: {}\n", encoding="utf-8")
        exts, chemins = v.proteges(f)
        self.assertEqual(exts, {"wav", "psd"})
        self.assertEqual(chemins, [(Path.home() / "Musique").resolve()])
        self.assertEqual(v.proteges(self.d / "absent.yml")[0], set(v.DEFAUT))          # config absente : la liste par défaut

    def test_un_chemin_protege_accentue_l_est_sous_les_deux_formes_unicode(self):
        """27/11 (essai grandeur nature) : macOS rend les noms du disque en NFD, la config les écrit en NFC."""
        import unicodedata
        z = self.d / "Mes sons à garder"
        (z / "k.txt").parent.mkdir(parents=True, exist_ok=True); (z / "k.txt").write_text("x", encoding="utf-8")
        chemins = [Path(unicodedata.normalize("NFC", str(z)))]
        nfd = unicodedata.normalize("NFD", str(z / "k.txt"))
        self.assertNotEqual(nfd, unicodedata.normalize("NFC", nfd))               # le décor est bien sous les deux formes
        self.assertIsNotNone(v.decider(f"rm '{nfd}'", self.exts, chemins))       # lu du disque (NFD) : refusé
        self.assertIsNotNone(v.decider(f"trash '{z / 'k.txt'}'", self.exts, [Path(unicodedata.normalize("NFD", str(z)))]))
        self.assertIsNone(v.decider(f"rm '{self.d / 'Vrac/a.txt'}'", self.exts, chemins))   # témoin : hors zone, libre

    def test_refuse_supprimer_deplacer_ecraser_convertir(self):
        S = self.d / "Sons"
        for c in (f"rm {S}/set.wav", f"rm -f '{S}/set.wav'", f"rm {S}/*.wav", f"rm {S}/*.WAV", f"trash {S}/set.wav",
                  f"mv {S}/set.wav /tmp/", f"cd {S} && rm set.wav", f"ls {S}; sudo rm -rf {S}/set.wav",
                  f"find {S} -name '*.wav' -delete", f"find {S} -name '*.flac' -exec rm {{}} +",
                  f"ffmpeg -i {S}/set.wav -b:a 320k {S}/set.mp3", f"afconvert -f m4af -d aac {S}/set.wav out.m4a",
                  f"sox {S}/set.wav out.mp3", f"lame {S}/set.wav", "sips -s format jpeg photo.dng --out photo.jpg",
                  f"echo x > {S}/set.wav", f"dd if=/dev/zero of={S}/set.wav", f"truncate -s 0 {S}/set.wav",
                  f"bash -lc 'rm {S}/set.wav'", f"git rm {S}/set.wav",
                  f"rm -rf {S}", f"mv {S} /tmp/ailleurs",                              # le dossier qui en contient
                  f"rm -rf {self.d}/Archives/2019", f"rm {self.d}/Archives/2019/x.txt", f"rm -rf {self.d}"):   # chemin protégé, dedans ou au-dessus
            self.assertIsNotNone(self.juger(c), c)

    def test_temoin_le_reste_passe(self):
        S, V = self.d / "Sons", self.d / "Vrac"
        for c in (f"ls -la {S}", f"cp {S}/set.wav /tmp/copie.wav", f"file {S}/set.wav", f"du -sh {S}", f"rm {S}/notes.txt",
                  f"rm -rf {V}", f"mv {V}/a.txt {V}/sous/", f"find {S} -name '*.wav'", "ffmpeg -i clip.mov clip.mp4",
                  "python3 scripts/solo.py scan", "git status", "grep -r wav notes.md", "echo 'rm set.wav'",
                  f"shasum {S}/set.wav > empreintes.txt"):
            self.assertIsNone(self.juger(c), c)

    def test_dans_un_dossier_range_rien_ne_se_supprime_ni_ne_se_deplace_hors_de_ranger(self):
        """25/11 : le bac à sable écrit dans les dossiers rangés ; le verrou y refuse tout sauf créer et copier."""
        B, C = self.d / "Bureau", self.d / "Cote"
        (B / "Divers").mkdir(parents=True)
        (B / "devis.pdf").write_text("x", encoding="utf-8")
        (self.d / "ailleurs").mkdir(exist_ok=True)   # une destination vide à nous : /tmp porte les fichiers d'autres programmes (04/12)
        cfg = self.d / "config/rangement.yml"
        cfg.write_text(cfg.read_text(encoding="utf-8").replace("  - ~/Desktop\n  - ~/Downloads\n  - ~/Documents", f"  - {B}")
                       .replace('mise_de_cote: "~/À vérifier avant suppression"', f'mise_de_cote: "{C}"'), encoding="utf-8")
        lieux = v.zones(cfg)
        self.assertEqual(lieux, [B, C])
        juger = lambda c, ici=None: v.decider(c, self.exts, self.chemins, lieux, ici or self.d)   # noqa: E731
        for c in (f"rm {B}/devis.pdf", f"rm -rf {B}/Divers", f"mv {B}/devis.pdf {B}/Divers/", f"mv {B}/devis.pdf {self.d}/ailleurs/",
                  f"rm {B}/*.pdf", f"rm -rf {B}", f"cd {B} && rm devis.pdf", f"cd {B}; mv devis.pdf Divers/",
                  f"find {B} -name '*.tmp' -delete", f"echo vide > {B}/devis.pdf", f"rm -rf {C}", f"bash -c 'cd {B} && rm -rf Divers'",
                  f"rsync -a --delete /tmp/x/ {B}/", f"mv /tmp/x.txt {B}/devis.pdf"):
            self.assertIsNotNone(juger(c), c)
            self.assertIn("clean-ordinateur", juger(c), c)
        self.assertIsNotNone(juger("rm devis.pdf", B))                                 # le dossier courant de la session compte
        for c in (f"ls {B}", f"cp {B}/devis.pdf /tmp/copie.pdf", f"cp /tmp/x.txt {B}/", f"mkdir {B}/Factures", f"echo note > {B}/nouveau.txt",
                  f"du -sh {B}", "python3 scripts/solo.py ranger --executer", "python3 scripts/solo.py ranger --annuler",
                  "rm -rf .uv-cache/tmp", "rm notes-de-session.md", f"mv {self.d}/Vrac/a.txt {self.d}/Vrac/sous/", "git clean -n"):
            self.assertIsNone(juger(c), c)

    def test_le_hook_refuse_par_le_code_2_et_dit_pourquoi(self):
        def jouer(entree):
            return subprocess.run([sys.executable, str(HOOK)], input=entree, capture_output=True, text=True,
                                  env={"CLAUDE_PROJECT_DIR": str(self.d), "PATH": "/usr/bin:/bin"})
        r = jouer(json.dumps({"tool_name": "Bash", "tool_input": {"command": f"rm {self.d}/Sons/set.wav"}}))
        self.assertEqual(r.returncode, 2)
        self.assertIn("VERROU_FICHIERS", r.stderr)
        self.assertIn("il le fait lui-même", r.stderr)
        r = jouer(json.dumps({"tool_name": "Bash", "tool_input": {"command": ["rm", f"{self.d}/Sons/set.wav"]}}))   # Codex : liste
        self.assertEqual(r.returncode, 2)
        self.assertEqual(jouer(json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})).returncode, 0)
        self.assertEqual(jouer("pas du json").returncode, 2)                           # S26 : ce qui n'est pas jugé est refusé
        self.assertTrue((self.d / "Sons/set.wav").is_file())


if __name__ == "__main__":
    unittest.main()
