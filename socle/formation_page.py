"""La formation dans le navigateur (20/11/2026) : la page d'une séance de questions, servie à CETTE machine seulement, et
le tableau de bord (`_vues/formations.html`, vue générée).

Le serveur est celui de la bibliothèque standard, lié à 127.0.0.1 sur un port libre. L'adresse porte un jeton tiré au
sort, exigé à chaque requête ; l'en-tête `Host` doit être cette machine (une page d'un autre site ne peut pas s'y
adresser). La page ne contient ni les bonnes réponses ni les points attendus : la correction vient du serveur, après la
réponse. Il s'arrête à la fin de la séance, ou seul après le délai de la loi."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import sys
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import tracking  # noqa: E402
import formation_banque as banque  # noqa: E402
from formation_fiche import MODELES, Refus, etat, formations, lire, seances, verrou  # noqa: E402

VUE = "_vues/formations.html"
CORPS_MAX = 65536                    # octets : une réponse ouverte tient largement dedans
DELAI_CONNEXION = 10                 # secondes : une connexion muette ne bloque jamais le serveur (ni son arrêt seul)


def _json_inerte(donnees: dict) -> str:
    """Du JSON valide qui ne peut rien ouvrir dans du HTML : `<`, `>`, `&` en échappements unicode (\\u003c…)."""
    return (json.dumps(donnees, ensure_ascii=False)
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def _empreinte_script(texte: str) -> str:
    """L'empreinte du seul script exécutable du gabarit : la CSP n'autorise que lui (jamais `unsafe-inline`)."""
    scripts = re.findall(r"<script>(.*?)</script>", texte, re.S)
    if len(scripts) != 1:
        raise RuntimeError("le gabarit doit porter un seul script exécutable")
    return "'sha256-" + base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode() + "'"


def csp(gabarit: str) -> str:
    texte = (MODELES / gabarit).read_text(encoding="utf-8")
    return (f"default-src 'none'; script-src {_empreinte_script(texte)}; style-src 'unsafe-inline'; "
            "connect-src 'self'; base-uri 'none'; form-action 'none'")


def _html(gabarit: str, donnees: dict) -> str:
    """Les données entrent dans la page comme du JSON inerte (jamais comme du HTML)."""
    return (MODELES / gabarit).read_text(encoding="utf-8").replace("__CSP__", csp(gabarit)).replace("__DONNEES__", _json_inerte(donnees))


def adresse(url: str) -> str:
    """L'adresse que son navigateur sait ouvrir (sous WSL, celle de Windows)."""
    import formation_ouvrir as ouvrir
    return ouvrir.adresse(url)


def montrer(url: str) -> tuple[bool, str]:
    """Ouvre là où il y a un écran (`formation_ouvrir.py` : macOS, Linux, ou Windows quand on tourne sous WSL) ; rend ce qui
    s'est passé, pour que l'appelant le dise au lieu de laisser l'utilisateur deviner (essai sur PC du 22/12)."""
    import formation_ouvrir as ouvrir
    return ouvrir.montrer(url)


def donnees_seance(racine: Path, nom: str, o: dict) -> dict:
    d = banque.dossier(racine, nom)
    fm, _ = lire(d / "README.md")
    toutes = banque.banque(d)
    qs = {q["id"]: q for q in toutes}
    c = banque.cours(d, toutes)
    chrono = int(banque.loi(racine).get("chrono_entretien") or 0) if fm.get("objectif_type") == "entretien" else 0
    j = banque.journal(d)                                                   # lu une fois (vague 2, Z18)
    rs = banque.reponses(d, j)
    faites = [{"question": r["question"], "notion": r["notion"], "score": r.get("score")}
              for r in rs if r["seance"] == o["seance"]]                        # une page rechargée reprend là où elle était
    questions = [banque.publique(qs[i]) for i in o["questions"] if i in qs]
    notions = {q["notion"] for q in questions}
    # FS-4 : le cours des notions de la séance ; une notion déjà travaillée (réponses d'une autre séance) l'a replié
    return {"sujet": fm.get("sujet", nom), "seance": o["seance"], "oral": bool(o.get("oral")), "chrono": chrono,
            "questions": questions, "faites": faites,
            "cours": None if c is None else {k: v for k, v in c.items() if k in notions},
            "travaillees": sorted({r["notion"] for r in rs if r["seance"] != o["seance"]} & notions),
            "comprehension": [{"notion": x["notion"], "bloc": x["bloc"], "niveau": x["niveau"]}   # FS-5 : rechargée,
                              for x in j if x["k"] == "comprehension"                            # la page garde
                              and x["seance"] == o["seance"]]}                                   # tes clics


def page(racine: Path, nom: str, o: dict) -> str:
    return _html("page.html", donnees_seance(racine, nom, o))


# ─────────────────────────── la séance en lien privé (06/12/2026) ───────────────────────────
# Séance d'essai du 06/12 : sous Claude Code, le bac à sable refuse le port de la page locale ; la session était passée
# au terminal (« faut pas déconner […] je le veux pas dans mon terminal »). La même séance, en page à publier avec
# l'outil de pages du harnais : ni bonne réponse ni explication dedans, les réponses dans la base de la page
# (`reponses/<séance>`), relues par la session puis rangées par `formation recevoir`. Un lien par formation, republié
# à la même adresse (comme `canevas lien`).

LIEN = "page-lien.yml"               # dans le dossier de la formation : {url, depuis}
DB_REGLES = {"db": {"rules": [{"path": "", "read": "admin", "write": "admin"}]}}   # celle qui a marché le 06/12


def vue_lien(nom: str) -> str:
    return f"_vues/formation-{nom}-lien.html"


def page_lien(racine: Path, nom: str, o: dict, assistant: str) -> Path:
    """La page de la séance `o`, à publier en lien privé. Pas de CSP par empreinte : l'hôte des pages pose la sienne."""
    d = donnees_seance(racine, nom, o)
    donnees = {"sujet": d["sujet"], "assistant": assistant, "seance": d["seance"],
               "questions": [{k: q[k] for k in ("id", "type", "notion", "enonce", "choix") if q.get(k) is not None}
                             for q in d["questions"]],
               "cours": {k: {c: v[c] for c in ("definition", "analogie") if v.get(c)} for k, v in (d["cours"] or {}).items()}}
    f = racine / vue_lien(nom)
    f.parent.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(f, (MODELES / "page-lien.html").read_text(encoding="utf-8").replace("__DONNEES__", _json_inerte(donnees)))
    return f


def lien_publie(racine: Path, nom: str) -> str:
    f = banque.dossier(racine, nom) / LIEN
    if not f.is_file():
        return ""
    for ligne in f.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("url:"):
            return ligne.split(":", 1)[1].strip()
    return ""


def garder_lien(racine: Path, nom: str, url: str, aujourd: date) -> None:
    if not re.fullmatch(r"https://[^\s]+", url or ""):
        raise Refus("lien : une adresse https://… (celle que l'outil de pages a rendue)")
    tracking.atomic_write(banque.dossier(racine, nom) / LIEN, f"url: {url}\ndepuis: {aujourd.isoformat()}\n")


# ─────────────────────────────── le tableau de bord ───────────────────────────────

def donnees_tableau(racine: Path, aujourd: date) -> dict:
    regles = banque.loi(racine)
    etats = {x["slug"]: x for x in etat(racine, aujourd)}
    out = []
    for fm, _, d in formations(racine):
        x = dict(etats[d.name]) | {"objectif": fm.get("objectif"), "scores": [s["score"] for s in seances(d)],
                                   "notions": None, "banque": None, "dues": 0, "gardees": 0, "attente": 0}
        try:
            questions = banque.banque(d)
            x["notions"] = banque.maitrise(d, regles, aujourd, questions)
            x["dues"] = sum(n["due"] for n in x["notions"])
            rs = banque.reponses(d)
            x["gardees"] = sum(r["garde"] for r in rs)
            x["attente"] = sum(r["type"] == "ouverte" and r.get("score") is None for r in rs)
        except (Refus, tracking.Invalid, OSError) as e:          # une formation abîmée ne fait pas tomber le tableau
            x["banque"] = str(e)
        out.append(x)
    return {"date": f"{aujourd:%d/%m/%Y}", "formations": out}


def tableau(racine: Path, aujourd: date) -> Path:
    p = racine / VUE
    with verrou(racine):
        p.parent.mkdir(parents=True, exist_ok=True)
        tracking.atomic_write(p, _html("tableau.html", donnees_tableau(racine, aujourd)))
    return p


# ─────────────────────────────── le serveur d'une séance ───────────────────────────────

def serveur(racine: Path, nom: str, o: dict, aujourd: date, port: int = 0) -> tuple[HTTPServer, str]:
    """Le serveur d'UNE séance et son adresse. `serveur.fini` passe à vrai quand la page a rendu la séance."""
    jeton = secrets.token_urlsafe(18)
    page(racine, nom, o)                                     # une banque refusée l'est avant d'ouvrir le serveur
    politique = csp("page.html") + "; frame-ancestors 'none'"
    sid = o["seance"]

    class Page(BaseHTTPRequestHandler):
        server_version = "solo-formation"
        timeout = DELAI_CONNEXION

        def log_message(self, *a):  # silencieux : rien dans le terminal de l'utilisateur
            pass

        def _rendre(self, code: int, corps: bytes, genre: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", genre)
            self.send_header("Content-Length", str(len(corps)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", politique)
            self.end_headers()
            self.wfile.write(corps)

        def _json(self, code: int, d: dict) -> None:
            self._rendre(code, json.dumps(d, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _chez_soi(self) -> bool:
            ici = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origine = self.headers.get("Origin")
            return self.headers.get("Host") in ici and (origine is None or origine in {f"http://{h}" for h in ici})

        def _action(self) -> str | None:
            """`/<jeton>/<action>` : l'action, ou None si le jeton ou la machine ne sont pas les bons."""
            morceaux = self.path.split("?", 1)[0].strip("/").split("/")
            if not self._chez_soi() or len(morceaux) > 2 or not secrets.compare_digest(
                    morceaux[0].encode("latin-1", "replace"), jeton.encode()):
                return None
            return morceaux[1] if len(morceaux) == 2 else ""

        def do_GET(self):
            if self._action() != "":
                return self._json(404, {"erreur": "adresse inconnue"})
            self.server.vu = time.monotonic()
            try:
                contenu = page(racine, nom, o).encode("utf-8")
            except (Refus, tracking.Invalid, OSError) as e:
                return self._json(500, {"erreur": str(e)})
            self._rendre(200, contenu, "text/html; charset=utf-8")

        def do_POST(self):
            action = self._action()
            if action not in ("repondre", "garder", "comprendre", "demande", "fin"):
                return self._json(404, {"erreur": "adresse inconnue"})
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
                return self._json(415, {"erreur": "requête JSON attendue"})
            try:
                taille = int(self.headers.get("Content-Length") or 0)
                if not 0 <= taille <= CORPS_MAX:
                    return self._json(413, {"erreur": "réponse trop longue"})
                c = json.loads(self.rfile.read(taille) or b"{}")
                if not isinstance(c, dict):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                return self._json(400, {"erreur": "requête illisible"})
            self.server.vu = time.monotonic()
            try:
                if action == "repondre":
                    r = banque.repondre(racine, nom, sid, str(c.get("question")), c.get("reponse"), aujourd,
                                        "oral" if c.get("oral") else "ecrit")
                elif action == "comprendre":
                    x = banque.comprendre(racine, nom, sid, str(c.get("notion")), str(c.get("bloc")), str(c.get("niveau")),
                                          aujourd)
                    r = {"niveau": x["niveau"]}
                elif action == "demande":
                    banque.demander(racine, nom, sid, str(c.get("notion")), str(c.get("bloc")), str(c.get("quoi")),
                                    c.get("servie") is True, aujourd)
                    r = {"notee": True}
                elif action == "garder":
                    rid = str(c.get("reponse"))
                    if not rid.startswith(sid + "-"):
                        raise Refus("cette réponse n'est pas de cette séance")
                    r = {"exemple": str(banque.garder(racine, nom, rid, aujourd).relative_to(racine.resolve()))}
                else:
                    r = fin(racine, nom, sid, aujourd)
                    self.server.fini = True
            except (Refus, tracking.Invalid, OSError) as e:
                return self._json(400, {"erreur": str(e)})
            except Exception:  # noqa: BLE001 — jamais de trace dans le terminal ni de connexion coupée sans réponse
                return self._json(500, {"erreur": "la séance a rencontré une erreur : relance-la depuis ton assistant"})
            self._json(200, r)

    s = HTTPServer(("127.0.0.1", port), Page)
    s.fini, s.vu = False, time.monotonic()
    return s, f"http://127.0.0.1:{s.server_port}/{jeton}/"


def fin(racine: Path, nom: str, sid: str, aujourd: date) -> dict:
    """La page a fini : la séance se clôt si tout est noté ; sinon elle reste ouverte, en attente des notes."""
    d = banque.dossier(racine, nom)
    rs = [r for r in banque.reponses(d) if r["seance"] == sid]
    attente = sum(r.get("score") is None for r in rs)
    if not rs:
        return {"reponses": 0, "en_attente": 0}
    if attente:
        return {"reponses": len(rs), "en_attente": attente}
    return banque.cloturer(racine, nom, sid, aujourd) | {"en_attente": 0}


def servir(racine: Path, nom: str, o: dict, aujourd: date, ouvrir: bool = True) -> int:
    s, url = serveur(racine, nom, o, aujourd)
    delai = 60 * float(banque.loi(racine).get("page_delai_min") or 45)
    print(f"🎓 séance {o['seance']} ouverte ({len(o['questions'])} questions) : {url}\n"
          f"   Elle n'écoute que cette machine et s'arrête à la fin de la séance, ou après {delai / 60:.0f} min sans réponse.", flush=True)
    if ouvrir:
        ouvert, phrase = montrer(url)
        if not ouvert:
            print(phrase, flush=True)
    s.timeout = 0.5
    try:
        while not s.fini and time.monotonic() - s.vu < delai:
            s.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        s.server_close()
    d = banque.dossier(racine, nom)
    rs = [r for r in banque.reponses(d) if r["seance"] == o["seance"]]
    attente = sum(r.get("score") is None for r in rs)
    clos = o["seance"] not in banque.seances_ouvertes(d)
    print(f"{'✅' if s.fini else '⏹'} séance {o['seance']} {'rendue' if s.fini else 'interrompue'} : {len(rs)} réponse(s)"
          + (f", {attente} ouverte(s) à noter (`formation noter {nom}`), puis `formation clore {nom} --seance {o['seance']}`" if attente else "")
          + (" · close, sa ligne est au journal" if clos else "" if attente or not rs else f" · à clore : `formation clore {nom} --seance {o['seance']}`"))
    return 0
