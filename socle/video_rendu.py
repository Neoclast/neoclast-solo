"""La vidéo, son rendu sur la machine : le gabarit Remotion posé dans l'instance (`rendu-video/`), Node.js, `npm ci`,
le MP4, et la durée d'un média (WAV lu tel quel, le reste par le ffprobe de Remotion). Tout sous-processus passe
par `lancer` (injectable par les bancs)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import wave
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "socle"))
import outils  # noqa: E402  (requis : chaque rendu se mesure)
import tracking  # noqa: E402
from video_fiche import (  # noqa: E402
    RESSOURCES, DOSSIER, MP4, Partiel, Refus, controle, dossier_video, duree, lire, loi, rendre)


RENDU = "rendu-video"                       # le projet Remotion de l'instance (copié du moteur au premier rendu)
GABARIT = RESSOURCES / "video/remotion-app"
NODE_MIN = (20, 19)


def _lancer(cmd: list[str], cwd: Path) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr)[-1500:]


def version_node(lancer=_lancer) -> tuple[int, int] | None:
    try:
        code, out = lancer(["node", "--version"], Path.cwd())
    except FileNotFoundError:
        return None
    m = re.search(r"v(\d+)\.(\d+)", out)
    return (int(m.group(1)), int(m.group(2))) if code == 0 and m else None


def _empreinte(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def installe(projet: Path) -> bool:
    """Le moteur de rendu est installé : `npm install` est allé au bout (son lockfile est écrit en dernier), pas
    seulement commencé — un téléchargement interrompu se relance."""
    return (projet / "node_modules/remotion/package.json").is_file() and (projet / "node_modules/.package-lock.json").is_file()


def poser_gabarit(racine: Path) -> dict[str, list[str]]:
    """Pose le gabarit du moteur dans `rendu-video/` et le tient à jour : un fichier que l'utilisateur n'a pas touché
    (son empreinte est celle posée) suit le moteur ; un fichier retouché est gardé tel quel, et dit."""
    projet = racine / RENDU
    registre_p = projet / ".gabarit.json"
    try:
        poses = json.loads(registre_p.read_text(encoding="utf-8")) if registre_p.is_file() else {}
    except ValueError:
        poses = {}                                            # illisible : rien n'est cru intact, tout retouché est gardé
    if not isinstance(poses, dict):
        poses = {}
    out = {"poses": [], "mis_a_jour": [], "gardes": []}
    for f in sorted(GABARIT.rglob("*")):
        if f.is_dir() or "node_modules" in f.parts:
            continue
        rel = str(f.relative_to(GABARIT))
        cible = projet / rel
        neuf = _empreinte(f)
        if not cible.exists():
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, cible)
            out["poses"].append(rel)
        elif _empreinte(cible) == neuf:
            pass
        elif poses.get(rel) == _empreinte(cible):            # intact depuis la pose : il suit le moteur
            shutil.copyfile(f, cible)
            out["mis_a_jour"].append(rel)
        else:
            out["gardes"].append(rel)                         # retouché par l'utilisateur : jamais écrasé
            continue
        poses[rel] = neuf
    projet.mkdir(parents=True, exist_ok=True)
    tracking.atomic_write(registre_p, json.dumps(poses, indent=1, sort_keys=True) + "\n")
    ignore = racine / ".gitignore"
    lignes = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    if f"{RENDU}/node_modules/" not in lignes:
        tracking.atomic_write(ignore, "\n".join(lignes + [f"{RENDU}/node_modules/"]) + "\n")   # les MP4 se gardent
    return out


def props(m: dict, l: dict) -> dict:
    fmt = l["formats"][m["format"]]
    return {"titre": m.get("titre") or "", "fps": m.get("fps", l.get("fps", 30)), "largeur": fmt["largeur"],
            "hauteur": fmt["hauteur"], "couleurs": (l.get("couleurs") or {}) | (m.get("couleurs") or {}),
            "scenes": m["scenes"], "voix": (m.get("voix") or {}).get("fichier"), "mots": m.get("mots") or []}


def rendu(racine: Path, slug: str, aujourd: date, installer: bool = False, lancer=_lancer) -> Path:
    """Script validé → MP4. L'ordre des refus est celui du moins coûteux : rien n'est lancé tant qu'un contrôle échoue."""
    l = loi(racine)
    d = dossier_video(racine, slug)
    f = d / "video.md"
    if not f.is_file():
        raise Refus(f"{slug} : aucune vidéo de ce nom dans {DOSSIER}/")
    fm, corps = lire(f)
    if fm.get("statut") not in ("script_valide", "rendue"):
        raise Refus(f"{slug} : on rend un script validé par l'utilisateur (elle est {fm.get('statut')})")
    m, err = controle(d, l)
    if err:
        raise Refus(f"{slug} : le manifest ne passe pas — {' · '.join(err)}")
    v = version_node(lancer)
    if v is None or v < NODE_MIN:
        raise Refus(f"Node.js {NODE_MIN[0]}.{NODE_MIN[1]} ou plus est requis pour le rendu "
                    f"({'absent' if v is None else f'{v[0]}.{v[1]} trouvé'}) : nodejs.org, version LTS")
    projet = racine / RENDU
    if not installe(projet):
        if not installer:
            raise Refus("premier rendu : le moteur de rendu (Remotion et un navigateur sans interface, quelques centaines "
                        f"de Mo) n'est pas installé — `video rendu {slug} --installer` le télécharge dans {RENDU}/")
        g = poser_gabarit(racine)
        # le lockfile du gabarit fige chaque dépendance (transitives comprises) : `npm ci` installe exactement celles-là
        cmd = ["npm", "ci"] if (projet / "package-lock.json").is_file() else ["npm", "install"]
        code, out = lancer(cmd + ["--no-audit", "--no-fund"], projet)
        if code:
            raise Refus(f"npm install a échoué :\n{out}")
    else:
        g = poser_gabarit(racine)
    if g["gardes"]:
        print(f"⚠️ gabarit retouché, gardé tel quel (le moteur a changé) : {', '.join(g['gardes'])}")
    tracking.atomic_write(d / "props.json", json.dumps(props(m, l), ensure_ascii=False, indent=1) + "\n")
    sortie = d / MP4
    code, out = lancer(["npx", "remotion", "render", "src/index.ts", "ShortVertical", str(sortie),
                        f"--props={d / 'props.json'}", f"--public-dir={d}"], projet)   # la voix se lit dans le dossier
    if code or not sortie.is_file() or sortie.stat().st_size == 0:
        raise Refus(f"le rendu a échoué (aucun MP4 écrit) :\n{out}")
    fm |= {"statut": "rendue", "rendu": f"{DOSSIER}/{slug}/{MP4}", "rendu_le": aujourd.isoformat(),
           "duree_rendue": duree(m), "maj": aujourd.isoformat()}
    with tracking.writer(racine):
        tracking.atomic_write(f, rendre(fm, corps))
    try:                                                     # rendu local : aucun prix (licence dans la fiche)
        outils.mesurer(racine, [{"outil": "remotion", "commande": "video", "unites": duree(m), "unite": "secondes rendues",
                                 "cout": 0, "detail": f"rendu de {slug}"}], aujourd)
    except (outils.Refus, tracking.Invalid, OSError) as e:
        raise Partiel(f"{sortie.name} rendu et la fiche passée à « rendue », mais la mesure n'a pas pu s'écrire ({e})")
    return sortie


def duree_wav(p: Path) -> float:
    with wave.open(str(p), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def duree_media(p: Path, racine: Path, lancer=_lancer) -> float:
    """Un WAV se mesure sans rien ; un autre format, par le ffprobe que Remotion embarque (installé au premier rendu)."""
    if p.suffix.lower() == ".wav":
        return duree_wav(p)
    projet = racine / RENDU
    if not installe(projet):
        raise Refus(f"{p.name} : seul un WAV se mesure avant le premier rendu ; convertis-le en WAV ou rends une vidéo d'abord")
    code, out = lancer(["npx", "remotion", "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(p.resolve())], projet)   # absolu : jamais lu comme une option
    try:
        return float(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise Refus(f"{p.name} : durée illisible ({out[-200:]})")
