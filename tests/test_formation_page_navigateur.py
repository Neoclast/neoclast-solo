"""/formation, la page jouée dans un vrai navigateur (sécurisation du 20/11/2026). Chez le mainteneur seulement :
`SOLO_PLAYWRIGHT=<dossier du paquet Node playwright>` et `node` installés, sinon le test se saute (solo n'embarque ni
navigateur ni dépendance Node). Ce qu'il joue : la bonne réponse nommée après une erreur, la correction annoncée,
le serveur coupé (message en français, boutons réactivés), la page rechargée qui reprend, la réponse ouverte vide
refusée puis validée (focus sur « Continuer »), la CSP qui laisse tourner le script du gabarit, les cibles ≥ 44 px."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import formation  # noqa: E402
import formation_banque as banque  # noqa: E402
import formation_page  # noqa: E402
import init  # noqa: E402
import test_init  # noqa: E402
from test_formation_banque import QUESTIONS, poser  # noqa: E402
from test_formation_cours import COURS, ecrire_cours  # noqa: E402

J = date(2026, 11, 20)
PW = os.environ.get("SOLO_PLAYWRIGHT", "")

SCRIPT = r"""
const { chromium } = require(process.argv[2]);
const [qcmUrl, ouvUrl] = [process.argv[3], process.argv[4]];
const bonnes = JSON.parse(process.argv[5]);
const out = {};
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport:{ width:375, height:740 }, hasTouch:true })).newPage();
  const csp = []; p.on('console', m => { if (/Content Security Policy/i.test(m.text())) csp.push(m.text()); });
  await p.goto(qcmUrl);
  out.titre = await p.textContent('#titre');
  const D = await p.evaluate(() => JSON.parse(document.getElementById('donnees').textContent));
  const q = D.questions[0], faux = bonnes[q.id] === 1 ? 2 : 1;
  await p.locator('.choix button').nth(faux - 1).click();
  await p.waitForSelector('.retour');
  out.retour = await p.textContent('.retour');
  out.retourRole = await p.getAttribute('.retour', 'role');
  out.marqueBonne = await p.locator('.choix button').nth(bonnes[q.id] - 1).textContent();
  out.focusApresQcm = await p.evaluate(() => document.activeElement.textContent);
  await p.reload();                                             // la page rechargée reprend à la question suivante
  out.rangApresRechargement = await p.textContent('#rang');
  await p.route('**/repondre', r => r.abort('connectionrefused'));
  await p.locator('.choix button').first().click();
  await p.waitForFunction(() => document.getElementById('erreur').textContent.length > 0);
  out.erreurCoupe = await p.textContent('#erreur');
  out.boutonsReactives = await p.evaluate(() => [...document.querySelectorAll('.choix button')].every(b => !b.disabled));
  await p.unroute('**/repondre');
  await p.goto(ouvUrl);
  await p.click('button.go');                                   // réponse vide
  out.erreurVide = await p.textContent('#erreur');
  out.cibles = await p.evaluate(() => [...document.querySelectorAll('label.coche, button.lien')].map(e => Math.round(e.getBoundingClientRect().height)));
  out.label = await p.evaluate(() => { const l = document.querySelector('label[for=zone]'); return l ? l.textContent : null; });
  await p.fill('textarea', 'On libère la ressource.');
  await p.click('button.go');
  await p.waitForSelector('.retour');
  out.focusApresOuverte = await p.evaluate(() => document.activeElement.textContent);
  out.csp = csp;
  await b.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


SCRIPT_COURS = r"""
const { chromium } = require(process.argv[2]);
const url = process.argv[3];
const out = {};
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport:{ width:375, height:740 }, hasTouch:true })).newPage();
  const csp = []; p.on('console', m => { if (/Content Security Policy/i.test(m.text())) csp.push(m.text()); });
  await p.goto(url);
  out.ecran1 = await p.evaluate(() => !!document.getElementById('cours-titre'));
  out.enonce1 = await p.evaluate(() => !!document.getElementById('enonce'));
  if (!out.ecran1) { await b.close(); console.log(JSON.stringify(out)); return; }   // témoin sans cours
  out.rang1 = await p.textContent('#rang');
  out.texte1 = await p.textContent('#carte');
  out.focus1 = await p.evaluate(() => document.activeElement.id);
  out.enonceAvantCours = await p.evaluate(() => !!document.getElementById('enonce'));
  out.notion1 = await p.textContent('.cours .notion');
  await p.locator('.bloc').first().locator('button.lien').click();      // pas de variante prête : la demande est notée
  await p.waitForSelector('.bloc .note');
  out.noteSansVariante = await p.textContent('.bloc .note');
  await p.reload();                                             // rechargé avant de lire : le cours revient
  out.coursApresRechargement = await p.evaluate(() => !!document.getElementById('cours-titre'));
  out.pasSurGarde = await p.evaluate(() => { const b = document.querySelector('.bloc button.pas_sur'); return b ? b.getAttribute('aria-pressed') : null; });
  await p.click('button.go');
  out.rang2 = await p.textContent('#rang');
  out.enonce2 = await p.evaluate(() => !!document.getElementById('enonce'));
  out.rappel = await p.evaluate(() => { const r = document.querySelector('.rappel'); return r ? r.textContent : null; });
  out.revoir = await p.evaluate(() => { const d = document.querySelector('details.revoir'); return d ? [d.open, d.querySelector('summary').getBoundingClientRect().height] : null; });
  await p.locator('.choix button').first().click();
  await p.waitForSelector('.retour');
  out.retourAvantRevoir = await p.evaluate(() => { const r = document.querySelector('.retour'), d = document.querySelector('details.revoir'); return !!(r.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING); });
  await p.click('.retour ~ .actions button.go');                // Continuer : la notion suivante ouvre SON cours
  out.rang3 = await p.textContent('#rang');
  out.cours3 = await p.evaluate(() => !!document.getElementById('cours-titre'));
  out.notion3 = await p.textContent('.cours .notion');
  out.etoile = await p.evaluate(() => document.getElementById('carte').textContent.includes('rendez-vous*'));
  out.glose = await p.evaluate(() => { const g = document.querySelector('.glose'); return g ? g.textContent : null; });
  await p.locator('.bloc').first().locator('button.pas_sur').click();
  await p.waitForFunction(() => document.querySelector('.bloc button.pas_sur').getAttribute('aria-pressed') === 'true');
  out.hauteurs = await p.evaluate(() => [...document.querySelectorAll('.reagir button')].map(b => Math.round(b.getBoundingClientRect().height)));
  await p.locator('.bloc').first().locator('button.lien').click();
  await p.waitForSelector('.autrement');
  out.autrement = await p.textContent('.autrement');
  const avant = await p.locator('.exemples li').count();
  await p.click('text=＋ Un autre exemple');
  await p.waitForFunction(n => document.querySelectorAll('.exemples li').length === n + 1, avant);
  await p.reload();                                             // le ressenti survit au rechargement
  out.pasSurGarde = await p.evaluate(() => { const b = document.querySelector('.bloc button.pas_sur'); return b ? b.getAttribute('aria-pressed') : null; });
  out.autresPasPresses = await p.evaluate(() => document.querySelectorAll('.reagir button[aria-pressed="true"]').length);
  await p.click('button.go');
  out.rappels = [await p.evaluate(() => { const r = document.querySelector('.rappel'); return r ? r.textContent : null; })];
  await p.locator('.choix button').first().click();
  await p.waitForSelector('.retour');
  await p.reload();                                             // rechargé en pleine notion : la question, pas le cours
  out.rang4 = await p.textContent('#rang');
  out.cours4 = await p.evaluate(() => !!document.getElementById('cours-titre'));
  out.rappels.push(await p.evaluate(() => { const r = document.querySelector('.rappel'); return r ? r.textContent : null; }));
  await p.locator('.choix button').first().click();             // la dernière question, puis la fin de séance
  await p.waitForSelector('.retour');
  await p.click('.retour ~ .actions button.go');
  await p.waitForFunction(() => document.getElementById('carte').textContent.includes('Séance terminée'));
  out.fin = await p.textContent('#carte');
  out.largeur = await p.evaluate(() => document.documentElement.scrollWidth);
  out.csp = csp;
  await b.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


SCRIPT_SECU = r"""
const { chromium } = require(process.argv[2]);
const url = process.argv[3];
const out = {};
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport:{ width:375, height:740 }, hasTouch:true })).newPage();
  out.dialogues = 0; p.on('dialog', d => { out.dialogues += 1; d.dismiss(); });
  await p.goto(url);
  await p.waitForSelector('#cours-titre');
  out.injectes = await p.evaluate(() => document.querySelectorAll('#carte img, #carte script, #carte b, #carte iframe').length);
  out.piege = await p.evaluate(() => window.__x || 0);
  out.texteBrut = await p.evaluate(() => document.getElementById('carte').textContent.includes('<img'));
  out.padCas = await p.evaluate(() => parseFloat(getComputedStyle(document.querySelector('.cas')).paddingTop));
  out.groupes = await p.evaluate(() => [...document.querySelectorAll('.reagir[role=group]')].map(g => g.getAttribute('aria-label')));
  out.legende = await p.textContent('.legende');
  // V5/V4 : variante prête → le texte reformulé reçoit le focus (lu par le lecteur d'écran)
  await p.locator('.bloc').first().locator('button.lien').click();
  await p.waitForSelector('.autrement');
  out.focusAutrement = await p.evaluate(() => document.activeElement.className);
  // V3 : la séance coupée — l'erreur s'affiche sous l'encadré cliqué, dans l'écran
  await p.route('**/comprendre', r => r.abort());
  const ligne = p.locator('.exemples li').first().locator('.reagir');
  await ligne.scrollIntoViewIfNeeded();
  await ligne.locator('button.compris').click();
  await p.waitForSelector('.exemples li .reagir + .erreur');
  out.erreurLocale = await p.evaluate(() => {
    const e = document.querySelector('.exemples li .reagir + .erreur'), r = e.getBoundingClientRect();
    return { texte:e.textContent, role:e.getAttribute('role'), visible:r.top >= 0 && r.bottom <= innerHeight };
  });
  await p.unroute('**/comprendre');
  await ligne.locator('button.compris').click();
  await p.waitForFunction(() => !document.querySelector('.exemples li .reagir + .erreur'));
  out.erreurEffacee = true;
  // V4 : plus aucun exemple prêt → la note reçoit le focus, jamais BODY
  await p.click('text=＋ Un autre exemple');
  await p.waitForFunction(n => document.querySelectorAll('.exemples li').length > n, 1);
  await p.click('text=＋ Encore un autre exemple');
  await p.waitForSelector('.reagir ~ .note, .reagir + .note');
  out.focusNote = await p.evaluate(() => document.activeElement.tagName + '.' + document.activeElement.className);
  out.largeur = await p.evaluate(() => document.documentElement.scrollWidth);
  await b.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
"""


@unittest.skipUnless(PW and Path(PW, "package.json").is_file() and shutil.which("node"),
                     "SOLO_PLAYWRIGHT (paquet Node playwright) et node absents : test navigateur sauté")
class Navigateur(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve() / "ada"
        init.appliquer(init.plan(test_init.REP, self.d, J), self.d)
        os.environ["SOLO_DONNEES"] = str(self.d)
        self.f = formation.nouvelle(self.d, "Python", "guide", "lire mes scripts", J)
        poser(self.f)
        self.serveurs = []

    def demarrer(self, o):
        s, url = formation_page.serveur(self.d, "python", o, J)
        threading.Thread(target=s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.serveurs.append(s)
        return url

    def tearDown(self):
        for s in self.serveurs:
            s.shutdown()
            s.server_close()
        os.environ.pop("SOLO_DONNEES", None)
        self.t.cleanup()

    def test_la_page_jouee_dans_chromium(self):
        qcm = self.demarrer(banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1))
        ouv = self.demarrer(banque.ouvrir(self.d, "python", J, n=1, mode="ouvertes", graine=1))
        bonnes = {q["id"]: q["bonne"] for q in QUESTIONS if q["type"] == "qcm"}
        script = Path(self.t.name) / "jouer.cjs"
        script.write_text(SCRIPT, encoding="utf-8")
        r = subprocess.run(["node", str(script), PW, qcm, ouv, json.dumps(bonnes)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(o["titre"], "Python")                                    # la CSP laisse tourner le script
        self.assertEqual(o["csp"], [])
        self.assertIn("La bonne réponse", o["retour"])
        self.assertEqual(o["retourRole"], "status")
        self.assertIn("✓ bonne réponse", o["marqueBonne"])
        self.assertEqual(o["focusApresQcm"], "Continuer")
        self.assertEqual(o["rangApresRechargement"], "question 2 sur 3")
        self.assertIn("La séance ne répond plus", o["erreurCoupe"])
        self.assertTrue(o["boutonsReactives"])
        self.assertIn("Écris ou dicte", o["erreurVide"])
        self.assertTrue(o["cibles"] and min(o["cibles"]) >= 44, o["cibles"])
        self.assertTrue(o["label"])
        self.assertEqual(o["focusApresOuverte"], "Continuer")


    def test_vague2_cours_hostile_erreur_locale_et_focus(self):
        """Vague de sécurisation du 21/11 : un cours écrit avec du HTML partout reste du texte (sans compter sur la
        CSP) ; une séance coupée affiche son erreur sous l'encadré cliqué, dans l'écran ; le focus suit le texte
        reformulé et la note, jamais BODY ; le badge respire ; chaque groupe de ressenti dit son encadré."""
        x = "<img src=x onerror=\"window.__x=1\"><b>gras</b><script>window.__x=2</script>"
        piege = dict(COURS[0], definition="Une liste " + x, analogie="File " + x, mecanisme="Rang " + x, nuance="Zéro " + x,
                     autrement={"definition": "Autrement " + x},
                     exemples=[dict(e, texte=e["texte"] + x, projet="atelier" + x) for e in COURS[0]["exemples"]],
                     exemples_en_plus=[{"projet": "atelier", "cas": "pourrait", "texte": "Plus " + x, "fichier": "a" + x}],
                     glossaire={"rendez-vous": "un moment " + x})
        piege["exemples"][1]["texte"] = "Tes rendez-vous " + x
        piege2 = dict(COURS[1], definition="Un fichier " + x, autrement={"definition": "Autrement " + x},
                      exemples=[dict(e, texte=e["texte"] + x) for e in COURS[1]["exemples"]],
                      exemples_en_plus=[{"projet": "atelier", "cas": "pourrait", "texte": "Plus " + x}])
        ecrire_cours(self.f, [piege, piege2])                                    # les deux notions tirées sont piégées
        url = self.demarrer(banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1))
        script = Path(self.t.name) / "secu.cjs"
        script.write_text(SCRIPT_SECU, encoding="utf-8")
        r = subprocess.run(["node", str(script), PW, url], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual((o["injectes"], o["piege"], o["dialogues"]), (0, 0, 0))
        self.assertTrue(o["texteBrut"])                                           # le HTML est affiché, pas exécuté
        self.assertGreaterEqual(o["padCas"], 2)
        self.assertEqual(len(set(o["groupes"])), len(o["groupes"]))
        self.assertIn("Sous chaque partie du cours", o["legende"])
        self.assertIn("autrement", o["focusAutrement"])
        self.assertEqual((o["erreurLocale"]["role"], o["erreurLocale"]["visible"]), ("alert", True))
        self.assertIn("La séance ne répond plus", o["erreurLocale"]["texte"])
        self.assertTrue(o["focusNote"].startswith("P.note"), o["focusNote"])
        self.assertLessEqual(o["largeur"], 375)


    def test_le_cours_avant_les_questions_dans_chromium(self):
        """FS-4 : le cours d'une notion neuve s'ouvre d'abord (focus sur son titre), revient si la page est rechargée
        avant la première réponse, puis la question porte son rappel et « Revoir le cours » replié ; rechargée en
        pleine notion, la page reprend sur la question. Témoin : sans cours, la page s'ouvre sur l'énoncé."""
        nu = self.demarrer(banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1))
        poser(self.f, [q | {"exemple": "e1"} if q["id"] == "q1" else q for q in QUESTIONS])
        ecrire_cours(self.f, COURS)
        url = self.demarrer(banque.ouvrir(self.d, "python", J, n=3, mode="qcm", graine=1))
        script = Path(self.t.name) / "cours.cjs"
        script.write_text(SCRIPT_COURS, encoding="utf-8")
        r = subprocess.run(["node", str(script), PW, url], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertTrue(o["ecran1"])
        self.assertFalse(o["enonceAvantCours"])
        self.assertIn("le cours, avant la question 1 sur 3", o["rang1"])
        self.assertEqual(o["focus1"], "cours-titre")
        self.assertIn("c’est quoi ?", o["texte1"])
        t1 = o["texte1"]
        self.assertLess(t1.find("c'est une"), t1.find("Dans atelier"))          # la définition, puis le projet nommé
        self.assertIn("ça existe déjà", t1)
        self.assertTrue(o["coursApresRechargement"])
        # FS-5 : sans variante, la demande est notée ; avec : l'étoile, sa définition, le ressenti gardé, la variante
        self.assertEqual((o["notion1"], o["notion3"]), ("fichiers", "listes"))
        self.assertIn("ton assistant le redira autrement", o["noteSansVariante"])
        self.assertTrue(o["etoile"])
        self.assertIn("* rendez-vous : un moment prévu", o["glose"])
        self.assertEqual((o["pasSurGarde"], o["autresPasPresses"]), ("true", 1))
        self.assertIn("Autrement dit : Une liste, c'est des cases", o["autrement"])
        self.assertGreaterEqual(min(o["hauteurs"]), 44)
        self.assertIn("Ta compréhension du cours", o["fin"])
        self.assertIn("pas sur un serveur de solo", o["fin"])
        self.assertEqual(o["rang2"], "question 1 sur 3")
        self.assertTrue(o["enonce2"])
        self.assertEqual(o["revoir"][0], False)                                 # replié
        self.assertGreaterEqual(o["revoir"][1], 44)
        self.assertTrue(o["retourAvantRevoir"])
        self.assertEqual(o["rang3"], "le cours, avant la question 2 sur 3")
        self.assertTrue(o["cours3"])
        self.assertEqual(o["rang4"], "question 3 sur 3")
        self.assertFalse(o["cours4"])
        self.assertIn("Rappel du cours : Ton script de tri", " ".join(filter(None, o["rappels"])))
        self.assertLessEqual(o["largeur"], 375)
        self.assertEqual(o["csp"], [])
        # témoin : la séance ouverte avant le cours, rejouée sans cours.yml, s'ouvre sur l'énoncé
        (self.f / "cours.yml").unlink()
        r = subprocess.run(["node", str(script), PW, nu], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        t = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual((t["ecran1"], t["enonce1"]), (False, True))


if __name__ == "__main__":
    unittest.main()
