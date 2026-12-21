"""La vidéo, ses fournisseurs : la voix (niveau guide : `say`, un enregistrement, ElevenLabs) et les visuels générés
(niveau autonome : Fal). Un service externe : le coût estimé et les données envoyées d'abord, l'appel seulement
sur l'accord qui porte ce montant ; HTTP sans redirection, images d'un hôte du fournisseur seulement."""
from __future__ import annotations

import base64
import binascii
import json
import math
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import outils  # noqa: E402  (requis : chaque génération se mesure)
import cles  # noqa: E402  (le seul point de lecture des clés d'API)
import tracking  # noqa: E402
from video_fiche import (  # noqa: E402
    Partiel, Refus, controle, dossier_video, loi, manifest, niveau_atteint, valider_manifest, valider_voix)
from video_rendu import (  # noqa: E402
    _lancer, duree_media, duree_wav)


FOURNISSEURS = {"systeme": "voix-systeme", "enregistrement": "enregistrement", "elevenlabs": "elevenlabs"}   # → id d'outil
FAL = "https://fal.run/{modele}"
ELEVENLABS = "https://api.elevenlabs.io/v1/text-to-speech/{voix}/with-timestamps?output_format=mp3_44100_128"
HOTES_IMAGES = ("fal.media", "fal.run", "fal.ai")   # d'où une image générée peut venir (et leurs sous-domaines)
IMAGE_MAX = 20 * 1024 * 1024                # octets : au-delà, ce n'est pas une image de scène


def mots_depuis_caracteres(al: dict) -> list[dict]:
    """L'alignement d'ElevenLabs est PAR CARACTÈRE (characters, character_start/end_times_seconds) : on regroupe en mots."""
    cs, deb, fin = al.get("characters") or [], al.get("character_start_times_seconds") or [], al.get("character_end_times_seconds") or []
    if not (len(cs) == len(deb) == len(fin)):
        raise Refus("alignement illisible : les trois listes n'ont pas la même longueur")
    mots, cour = [], None
    for c, a, b in zip(cs, deb, fin):
        if c.isspace():
            if cour:
                mots.append(cour)
            cour = None
            continue
        if cour is None:
            cour = {"texte": c, "debut": round(float(a), 3), "fin": round(float(b), 3)}
        else:
            cour["texte"] += c
            cour["fin"] = round(float(b), 3)
    if cour:
        mots.append(cour)
    return mots


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    """Une redirection est une erreur : l'en-tête qui porte la clé ne suit jamais vers un autre hôte."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"redirection refusée ({code})", headers, fp)


_OUVRIR = urllib.request.build_opener(_SansRedirection)


def _http(url: str, entetes: dict, corps: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(corps).encode(), headers=entetes, method="POST")
    with _OUVRIR.open(req, timeout=120) as r:                # adresse fixe du fournisseur choisi
        brut = r.read()
    try:
        rep = json.loads(brut.decode())
    except (UnicodeDecodeError, ValueError):
        raise Refus("réponse du fournisseur illisible (pas du JSON)")
    if not isinstance(rep, dict):
        raise Refus("réponse du fournisseur inattendue (un objet JSON était attendu)")
    return rep


def _cle(o: dict, racine: Path) -> str:
    nom = outils.nom_cle(o)
    try:
        v = cles.cle(nom, racine)
    except cles.CleRefusee as e:
        raise Refus(str(e))
    if not v:
        raise Refus(f"{nom} introuvable : {cles.ou_la_poser(nom)} (`outils compte ouvrir {o['id']}` dit comment l'obtenir)")
    return v


def _accord(accord, estime: float, commande: str) -> None:
    """L'accord porte le montant montré : refusé si l'estimation a changé depuis (manifest retouché, prix relevé)."""
    if isinstance(accord, bool) or not isinstance(accord, (int, float)) or not math.isfinite(accord):
        raise Refus(f"l'accord porte le montant estimé : `{commande} --accord {estime:g}`")
    if abs(float(accord) - estime) > 1e-9:
        raise Refus(f"l'accord porte sur {accord:g} €, l'estimation est maintenant de {estime:g} € : la redire à "
                    f"l'utilisateur, puis `{commande} --accord {estime:g}` sur son oui")


def _say(texte: str, cible: Path) -> None:
    """Le texte passe par un fichier (`say -f`), jamais en argument : un texte qui commence par `-` n'est pas une option."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
        f.write(texte)
    try:
        subprocess.run(["say", "-o", str(cible), "--file-format=WAVE", "--data-format=LEI16@22050", "-f", f.name],
                       check=True, capture_output=True)
    finally:
        Path(f.name).unlink(missing_ok=True)


def voix(racine: Path, slug: str, fournisseur: str, aujourd: date, fichier: Path | None = None, voix_id: str | None = None,
         lancer=_lancer, transport=_http, dire=None, accord: float | None = None) -> dict:
    """Pose la voix d'une vidéo. Tout contrôle passe avant le moindre appel : niveau, carte, clé, script."""
    l = loi(racine)
    if not niveau_atteint(racine, "guide"):
        raise Refus("la voix s'ouvre au niveau guide (`video niveau`) : au niveau découverte, la vidéo parle par le texte")
    if fournisseur not in FOURNISSEURS:
        raise Refus(f"fournisseur {fournisseur!r} ({' · '.join(FOURNISSEURS)})")
    d = dossier_video(racine, slug)
    m, err = manifest(d)
    err = err or valider_manifest(m, l)
    if err:
        raise Refus(f"{slug} : le script d'abord — {' · '.join(err)}")
    connus = {x["id"]: x for x in outils.registre(racine, aujourd)["lignes"]}
    try:
        o = outils.utilisable(connus.get(FOURNISSEURS[fournisseur]), FOURNISSEURS[fournisseur], "outils choisir voix")
    except outils.Refus as e:
        raise Refus(str(e))
    texte = " ".join(str(s["texte"]).strip() for s in m["scenes"])
    mots, unites, unite, cout = [], 0, "secondes", 0.0
    if fournisseur == "systeme":
        if dire is None and not shutil.which("say"):
            raise Refus("la voix du système passe par `say`, absent ici (macOS seulement) : enregistre ta voix "
                        "(`--fournisseur enregistrement --fichier …`) ou choisis un autre outil (`outils choisir voix`)")
        cible = d / "voix.wav"
        try:
            (dire or _say)(texte, cible)
        except subprocess.CalledProcessError as e:
            raise Refus(f"`say` a échoué (code {e.returncode}) : enregistre ta voix (`--fournisseur enregistrement`)")
        dv = duree_wav(cible)
    elif fournisseur == "enregistrement":
        if not fichier or not Path(fichier).is_file():
            raise Refus("enregistrement : `--fichier` attend ton enregistrement (WAV, ou MP3/M4A après un premier rendu)")
        cible = d / ("voix" + Path(fichier).suffix.lower())
        dv = duree_media(Path(fichier), racine, lancer)
        shutil.copyfile(fichier, cible)
    else:
        if o["a_revoir"]:
            raise Refus(f"{o['nom']} : relevé « à revoir » (plan {o.get('plan')}, {o.get('vu_le')}) — la veille d'abord, "
                        "pour connaître le plan gratuit et le coût avant le premier appel (`/outillage`)")
        cu = o.get("cout_unitaire")
        if cu is None and o.get("plan") != "gratuit":
            raise Refus(f"{o['nom']} : prix par caractère inconnu (plan {o.get('plan')}) — la veille d'abord (`/outillage`) : "
                        "on ne génère rien dont on ne connaît pas le prix")
        cout = round(len(texte) * float(cu or 0), 4)
        estimation = {"estime": cout, "unites": len(texte), "unite": "caracteres", "vu_le": o.get("vu_le"),
                      "envoi": outils.envoi(o, f"le texte du script ({len(texte)} caractères)")}
        if accord is None:
            return estimation | {"fait": False}
        _accord(accord, cout, f"video voix {slug} --fournisseur elevenlabs")
        cle = _cle(o, racine)
        vid = voix_id or ((l.get("voix") or {}).get("elevenlabs") or {}).get("voice_id")
        if not vid:
            raise Refus("aucune voix choisie : `--voix-id`, ou `voix: {elevenlabs: {voice_id: …}}` dans config/video.yml")
        r = transport(ELEVENLABS.format(voix=vid), {"xi-api-key": cle, "Content-Type": "application/json"},
                      {"text": texte, "model_id": "eleven_multilingual_v2"})
        if not isinstance(r.get("audio_base64"), str) or not isinstance(r.get("alignment"), dict):
            raise Refus("réponse du fournisseur sans audio ni alignement")
        mots = mots_depuis_caracteres(r["alignment"])
        try:
            audio = base64.b64decode(r["audio_base64"], validate=True)
        except (binascii.Error, ValueError):
            raise Refus("réponse du fournisseur : audio illisible (base64 invalide)")
        cible = d / "voix.mp3"
        cible.write_bytes(audio)
        dv = mots[-1]["fin"] if mots else 0.0
        unites, unite = len(texte), "caracteres"
    m["voix"] = {"fichier": cible.name, "fournisseur": fournisseur, "duree": round(dv, 3)}
    if mots:
        m["mots"] = mots
    else:
        m.pop("mots", None)
    tracking.atomic_write(d / "manifest.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")
    try:
        outils.mesurer(racine, [{"outil": o["id"], "commande": "video", "unites": unites or round(dv, 2), "unite": unite,
                                 "cout": cout, "detail": f"voix de {slug}"}], aujourd)
    except (outils.Refus, tracking.Invalid, OSError) as e:
        raise Partiel(f"{cible.name} posé et inscrit au manifest, mais la mesure n'a pas pu s'écrire ({e}) : "
                      f"`outils mesure` à la main ({unites or round(dv, 2)} {unite}, {cout:g} €)")
    return {"fichier": cible.name, "duree": round(dv, 3), "mots": len(mots), "tient": not valider_voix(m, d),
            "cout": cout, "fait": True}


# ─────────────────────────────── les visuels (niveau autonome) ───────────────────────────────

def url_image_sure(url) -> bool:
    """Une image ne se télécharge que d'un hôte du fournisseur, en https : ni `file://`, ni une adresse interne."""
    if not isinstance(url, str):
        return False
    u = urllib.parse.urlsplit(url)
    hote = (u.hostname or "").lower()
    return u.scheme == "https" and any(hote == h or hote.endswith("." + h) for h in HOTES_IMAGES)


def nature_image(octets: bytes) -> str | None:
    """L'extension que disent les premiers octets (PNG, JPEG, WebP), jamais celle de l'adresse."""
    if octets.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if octets.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if octets[:4] == b"RIFF" and octets[8:12] == b"WEBP":
        return ".webp"
    return None


def _telecharger(url: str) -> bytes:
    with _OUVRIR.open(url, timeout=120) as r:                 # sans redirection : l'hôte vérifié est celui servi
        octets = r.read(IMAGE_MAX + 1)
    if len(octets) > IMAGE_MAX:
        raise Refus(f"image de plus de {IMAGE_MAX // (1024 * 1024)} Mo : refusée")
    return octets


def visuels(racine: Path, slug: str, aujourd: date, accord: float | None = None, transport=_http,
            telecharger=_telecharger) -> dict:
    """Le coût estimé d'abord ; la génération seulement sur accord. Tout contrôle passe avant le moindre appel."""
    l = loi(racine)
    if not niveau_atteint(racine, "autonome"):
        raise Refus("les visuels générés s'ouvrent au niveau autonome (`video niveau`)")
    d = dossier_video(racine, slug)
    m, err = controle(d, l)
    if err:
        raise Refus(f"{slug} : le script d'abord — {' · '.join(err)}")
    a_faire = [i for i, s in enumerate(m["scenes"]) if (s.get("visuel") or {}).get("prompt") and not s["visuel"].get("fichier")]
    if not a_faire:
        raise Refus(f"{slug} : aucune scène n'a de `visuel.prompt` sans image")
    try:
        o = outils.utilisable({x["id"]: x for x in outils.registre(racine, aujourd)["lignes"]}.get("fal-ai"), "fal-ai",
                              "outils choisir visuels")
    except outils.Refus as e:
        raise Refus(str(e))
    if o["a_revoir"] or o.get("cout_unitaire") is None:
        raise Refus(f"{o['nom']} : coût par image inconnu ou relevé à revoir — la veille d'abord (`/outillage`) : on ne "
                    "génère rien dont on ne connaît pas le prix")
    estime = round(len(a_faire) * float(o["cout_unitaire"]), 4)
    resultat = {"images": len(a_faire), "cout_unitaire": o["cout_unitaire"], "unite": o.get("unite_cout") or "image",
                "estime": estime, "vu_le": o.get("vu_le"), "generees": 0,
                "envoi": outils.envoi(o, f"le prompt de {len(a_faire)} image(s)")}
    if accord is None:
        return resultat
    _accord(accord, estime, f"video visuels {slug}")
    cle = _cle(o, racine)
    reglage = (l.get("visuels") or {}).get("fal-ai") or {}
    modele = reglage.get("modele") or "fal-ai/flux/schnell"
    taille = (reglage.get("tailles") or {}).get(m["format"], "portrait_16_9")
    for i in a_faire:
        fait = f"{resultat['generees']} image(s) générée(s) avant, payées et gardées au manifest"
        try:
            r = transport(FAL.format(modele=modele), {"Authorization": f"Key {cle}", "Content-Type": "application/json"},
                          {"prompt": m["scenes"][i]["visuel"]["prompt"], "image_size": taille, "num_images": 1})
            images = r.get("images") if isinstance(r, dict) else None
            url = (images[0] or {}).get("url") if isinstance(images, list) and images and isinstance(images[0], dict) else None
            if not url:
                raise Refus("réponse sans image")
            if not url_image_sure(url):
                raise Refus(f"adresse d'image refusée ({urllib.parse.urlsplit(str(url)).scheme or '?'}://…) : https et "
                            f"un hôte du fournisseur ({' · '.join(HOTES_IMAGES)}) seulement")
            octets = telecharger(url)
            ext = nature_image(octets or b"")
            if not ext:
                raise Refus("le fichier reçu n'est pas une image (PNG, JPEG ou WebP)")
        except (Refus, OSError) as e:
            raise (Partiel if resultat["generees"] else Refus)(f"scène {i + 1} : {e} ({fait})")
        nom = f"scene-{i + 1}{ext}"
        (d / nom).write_bytes(octets)
        m["scenes"][i]["visuel"]["fichier"] = nom
        tracking.atomic_write(d / "manifest.json", json.dumps(m, ensure_ascii=False, indent=1) + "\n")   # une image payée n'est jamais perdue
        resultat["generees"] += 1
        try:
            outils.mesurer(racine, [{"outil": "fal-ai", "commande": "video", "unites": 1, "unite": "image",
                                     "cout": float(o["cout_unitaire"]), "detail": f"visuel scène {i + 1} de {slug}"}], aujourd)
        except (outils.Refus, tracking.Invalid, OSError) as e:
            raise Partiel(f"scène {i + 1} : image posée mais non mesurée ({e}) ; {resultat['generees']} image(s) générée(s)")
    return resultat
