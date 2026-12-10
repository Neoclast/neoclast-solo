"""Le chantier « photothèque » du ménage de l'ordinateur (27/11/2026), appelé par `solo scan --photos`.

Pourquoi : la photothèque était la seule grande zone de la carte sans chantier, alors que l'utilisateur la voulait
d'abord (« un vrai foutoire »). L'essai de faisabilité du 27/11 (21 858 éléments) a montré trois choses :
- un script lancé tel quel est refusé par macOS SANS fenêtre (aucune raison d'usage déclarée) ; une petite application
  (`.app` qui déclare `NSPhotoLibraryUsageDescription`, signée localement) ouvre la fenêtre d'accès une fois, et le
  clic de l'utilisateur suffit — ni Accès complet au disque, ni Apple Events ;
- PhotoKit compte tout en lecture seule (captures, rafales, vidéos longues, doublons probables) ;
- PhotoKit crée un album et y range des photos : aucune photo déplacée ni supprimée, l'album s'efface d'un clic.

  solo scan --photos            compte, en lecture seule : l'écran des comptes et la place des doublons probables.
  solo scan --photos --album    range les captures d'écran dans l'album « À trier — captures » (sur l'accord de
                                l'utilisateur, après les comptes du jour) ; le total de la photothèque est contrôlé.
  solo scan --photos --relire   l'écran de la dernière trace (moins de 30 min), quand la ligne a tourné dans un Terminal.

Ce module ne supprime rien, ne fusionne rien, ne modifie aucune photo. Il écrit `journal/scan/photos.json` (des
comptes, aucun nom de fichier) et l'application dans `~/Library/Application Support/solo-photos/`, hors de l'instance
(un binaire n'a rien à faire dans git) et commune à toutes les instances (une seule autorisation).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

TRACE = Path("journal/scan/photos.json")
FRAIS = timedelta(minutes=30)
ALBUM = "À trier — captures"
NOM_APP = "Photothèque de solo"
BUNDLE = "local.solo.phototheque"
RAISON = ("Compter les captures, doublons et vidéos de ta photothèque, et ranger les captures dans un album de tri. "
          "Aucune photo n'est déplacée, modifiée ni supprimée.")
NATIF_DOUBLONS = ("Photos a déjà un album « Doublons » (barre latérale → Utilitaires) qui compare le contenu et fusionne "
                  "d'un clic en gardant la meilleure version : c'est là que tu les tries, toi-même.")

SWIFT = r'''
// Photothèque de solo — généré par socle/photos.py. Modes : compter (lecture seule) · album (range les captures).
import Photos
import Foundation
let args = CommandLine.arguments
let mode = args.count > 1 ? args[1] : "compter"
let sortie = args.count > 2 ? args[2] : "/dev/stdout"
let NOM = "__ALBUM__"
func ecrire(_ d: [String: Any]) {
  let j = try! JSONSerialization.data(withJSONObject: d, options: [.sortedKeys])
  FileManager.default.createFile(atPath: sortie, contents: j)
}
func captures() -> [PHAsset] {
  var c: [PHAsset] = []
  PHAsset.fetchAssets(with: .image, options: nil).enumerateObjects { a, _, _ in
    if a.mediaSubtypes.contains(.photoScreenshot) { c.append(a) } }
  return c
}
func compter(_ acces: String) {
  let tout = PHAsset.fetchAssets(with: nil)
  var n: [String: Int] = ["captures": 0, "rafales": 0, "live": 0, "favoris": 0, "masques": 0, "videos_longues": 0, "photos": 0, "videos": 0]
  var parAn: [String: Int] = [:], groupes: [String: [PHAsset]] = [:]
  tout.enumerateObjects { a, _, _ in
    if a.mediaType == .video { n["videos"]! += 1 } else if a.mediaType == .image { n["photos"]! += 1 }
    if a.mediaSubtypes.contains(.photoScreenshot) { n["captures"]! += 1 }
    if a.representsBurst { n["rafales"]! += 1 }
    if a.mediaSubtypes.contains(.photoLive) { n["live"]! += 1 }
    if a.isFavorite { n["favoris"]! += 1 }
    if a.isHidden { n["masques"]! += 1 }
    if a.mediaType == .video && a.duration > 180 { n["videos_longues"]! += 1 }
    if let d = a.creationDate {
      parAn[String(Calendar.current.component(.year, from: d)), default: 0] += 1
      groupes["\(a.mediaType.rawValue)|\(Int(d.timeIntervalSince1970))|\(a.pixelWidth)x\(a.pixelHeight)", default: []].append(a)
    }
  }
  var copies = 0, nGroupes = 0, octets: Int64 = 0
  for g in groupes.values where g.count > 1 {
    nGroupes += 1
    for a in g.dropFirst() {
      copies += 1
      for r in PHAssetResource.assetResources(for: a) where r.type == .photo || r.type == .video {
        if let o = r.value(forKey: "fileSize") as? Int64 { octets += o } }
    }
  }
  let albums = PHAssetCollection.fetchAssetCollections(with: .album, subtype: .albumRegular, options: nil).count
  var d: [String: Any] = ["mode": "compter", "acces": acces, "total": tout.count, "albums": albums, "par_an": parAn,
                          "doublons": ["groupes": nGroupes, "copies": copies, "octets": octets]]
  for (k, v) in n { d[k] = v }
  ecrire(d)
}
func album(_ acces: String) {
  let caps = captures()
  let avant = PHAsset.fetchAssets(with: nil).count
  let o = PHFetchOptions(); o.predicate = NSPredicate(format: "title == %@", NOM)
  var al = PHAssetCollection.fetchAssetCollections(with: .album, subtype: .albumRegular, options: o).firstObject
  var cree = false
  do {
    if al == nil {
      var id = ""
      try PHPhotoLibrary.shared().performChangesAndWait {
        id = PHAssetCollectionChangeRequest.creationRequestForAssetCollection(withTitle: NOM).placeholderForCreatedAssetCollection.localIdentifier }
      al = PHAssetCollection.fetchAssetCollections(withLocalIdentifiers: [id], options: nil).firstObject
      cree = true
    }
    guard let a = al else { ecrire(["mode": "album", "acces": acces, "erreur": "album introuvable après création"]); return }
    var deja = Set<String>()
    PHAsset.fetchAssets(in: a, options: nil).enumerateObjects { x, _, _ in deja.insert(x.localIdentifier) }
    let manquent = caps.filter { !deja.contains($0.localIdentifier) }
    for i in stride(from: 0, to: manquent.count, by: 500) {
      let lot = Array(manquent[i..<min(i + 500, manquent.count)])
      try PHPhotoLibrary.shared().performChangesAndWait { PHAssetCollectionChangeRequest(for: a)?.addAssets(lot as NSArray) }
    }
    ecrire(["mode": "album", "acces": acces, "album": NOM, "cree": cree, "captures": caps.count, "ajoutees": manquent.count,
            "dans_album": PHAsset.fetchAssets(in: a, options: nil).count, "total_avant": avant,
            "total_apres": PHAsset.fetchAssets(with: nil).count])
  } catch { ecrire(["mode": "album", "acces": acces, "erreur": error.localizedDescription]) }
}
func lancer(_ s: PHAuthorizationStatus) {
  let acces = s == .authorized ? "complet" : s == .limited ? "limite" : "refuse"
  if acces == "refuse" { ecrire(["mode": mode, "acces": "refuse", "statut": s.rawValue]); return }
  if mode == "album" { album(acces) } else { compter(acces) }
}
let fin = DispatchSemaphore(value: 0)
let s = PHPhotoLibrary.authorizationStatus(for: .readWrite)
if s == .notDetermined {
  PHPhotoLibrary.requestAuthorization(for: .readWrite) { r in lancer(r); fin.signal() }
} else { lancer(s); fin.signal() }
fin.wait()
'''


def dossier_app() -> Path:
    return Path(os.environ.get("SOLO_PHOTOS_DIR") or Path.home() / "Library/Application Support/solo-photos")


def source() -> str:
    return SWIFT.replace("__ALBUM__", ALBUM)


def _plist() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>{BUNDLE}</string>
<key>CFBundleName</key><string>{NOM_APP}</string>
<key>CFBundleExecutable</key><string>phototheque</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSUIElement</key><true/>
<key>NSPhotoLibraryUsageDescription</key><string>{RAISON}</string>
</dict></plist>
"""


def compilateur() -> list[str] | None:
    """La commande qui compile, ou None : l'écran le dira, jamais un échec muet. Toujours par `xcrun` quand il existe :
    le `swiftc` de la boîte à outils appelé directement ne trouve pas le kit d'Apple (« unable to load standard
    library », vu au test du 27/11) ; `xcrun` le lui fournit."""
    if shutil.which("xcrun"):
        r = subprocess.run(["xcrun", "--find", "swiftc"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return ["xcrun", "swiftc"]
    return [s] if (s := shutil.which("swiftc")) else None


def construire(dossier: Path | None = None) -> Path:
    """L'application, construite seulement si sa source a changé : un binaire identique garde la même signature, donc
    l'autorisation déjà donnée (une reconstruction redemande l'accès une fois)."""
    d = dossier or dossier_app()
    app = d / f"{NOM_APP}.app"
    empreinte = hashlib.sha256((source() + _plist()).encode()).hexdigest()
    marque = d / "empreinte"
    if (app / "Contents/MacOS/phototheque").is_file() and marque.is_file() and marque.read_text().strip() == empreinte:
        return app
    swiftc = compilateur()
    if not swiftc:
        raise OutilsManquants()
    (app / "Contents/MacOS").mkdir(parents=True, exist_ok=True)
    (app / "Contents/Info.plist").write_text(_plist(), encoding="utf-8")
    src = d / "phototheque.swift"
    src.write_text(source(), encoding="utf-8")
    r = subprocess.run([*swiftc, "-O", str(src), "-o", str(app / "Contents/MacOS/phototheque")], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("la compilation a échoué : " + (r.stderr.strip().splitlines() or ["?"])[-1])
    subprocess.run(["codesign", "--force", "--sign", "-", str(app)], capture_output=True, check=True)
    marque.write_text(empreinte + "\n", encoding="utf-8")
    return app


class OutilsManquants(RuntimeError):
    def __str__(self) -> str:
        return ("les outils de ligne de commande d'Apple manquent (ils fabriquent la petite application qui lit la "
                "photothèque). Pour les installer : `xcode-select --install`, une fenêtre d'Apple s'ouvre, environ 5 min. "
                "Ensuite, relance le chantier photothèque.")


def lancer(mode: str, dossier: Path | None = None, delai: int = 600) -> dict:
    """Construit si besoin, ouvre l'application (la fenêtre d'accès Photos du système s'ouvre la première fois) et rend
    ce qu'elle a écrit."""
    app = construire(dossier)
    with tempfile.TemporaryDirectory() as t:
        sortie = Path(t) / "r.json"
        p = subprocess.Popen(["open", "-W", "-n", str(app), "--args", mode, str(sortie)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            p.wait(timeout=delai)
        except subprocess.TimeoutExpired:
            p.kill()                                                       # 27/11 : personne devant le Mac pour cliquer
            subprocess.run(["pkill", "-f", f"{NOM_APP}.app/Contents/MacOS/phototheque"], capture_output=True)
            raise
        if p.returncode:
            raise RuntimeError(f"`open` a échoué (code {p.returncode})")
        if not sortie.is_file():
            raise RuntimeError("l'application n'a rien écrit")
        return json.loads(sortie.read_text(encoding="utf-8"))


def verifier(r: dict, jour: date | None = None) -> dict:
    """Date la trace et, pour l'album, contrôle que le total de la photothèque n'a pas bougé."""
    r = dict(r, jour=(jour or date.today()).isoformat(), fait_a=datetime.now().isoformat(timespec="seconds"))
    if r.get("mode") == "album" and "erreur" not in r and r.get("acces") != "refuse":
        r["intact"] = r.get("total_avant") == r.get("total_apres")
    return r


def garder(racine: Path, r: dict) -> None:
    f = racine / TRACE
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def comptes_du_jour(racine: Path, jour: date | None = None) -> dict | None:
    """Les comptes montrés à l'utilisateur ce jour-là (avant l'album), pour que l'écran de l'album explique un total qui a
    bougé entre-temps (28/11, essai rejoué : −70 éléments, des doublons fusionnés par l'utilisateur entre les deux)."""
    f = racine / TRACE
    try:
        r = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if r.get("mode") == "album" or r.get("jour") != (jour or date.today()).isoformat() or "total" not in r:
        return None
    return {"total": r["total"], "fait_a": r.get("fait_a", "")}


def relire(racine: Path, maintenant: datetime | None = None) -> dict:
    f = racine / TRACE
    if not f.is_file():
        raise ValueError("aucune trace : la ligne du Terminal n'a pas encore été lancée")
    r = json.loads(f.read_text(encoding="utf-8"))
    age = (maintenant or datetime.now()) - datetime.fromisoformat(r.get("fait_a", "2000-01-01T00:00:00"))
    if age > FRAIS:
        raise ValueError(f"trace trop ancienne ({int(age.total_seconds() // 60)} min) : relancer la ligne du Terminal")
    return r


def peut_ranger(racine: Path, jour: date | None = None) -> str | None:
    """L'album ne se propose qu'après les comptes du jour, montrés à l'utilisateur : None si c'est le cas, sinon la
    raison du refus."""
    f = racine / TRACE
    if not f.is_file():
        return "compter d'abord (`scan --photos`) : l'album se décide sur les comptes, montrés à l'utilisateur"
    r = json.loads(f.read_text(encoding="utf-8"))
    if r.get("mode") == "album":
        return None if r.get("jour") == (jour or date.today()).isoformat() else "compter d'abord : la dernière trace n'est pas d'aujourd'hui"
    if r.get("jour") != (jour or date.today()).isoformat():
        return "compter d'abord : les comptes datent d'un autre jour"
    if r.get("acces") == "refuse":
        return "l'accès à Photos est refusé : rien ne peut être rangé"
    if not r.get("captures"):
        return "aucune capture d'écran à ranger"
    return None


def _n(x: int) -> str:
    return f"{x:,}".replace(",", " ")


def _go(o: int) -> str:
    return f"{o / 1e9:.2f} Go".replace(".", ",") if o >= 1e8 else f"{o / 1e6:.0f} Mo"


def ecran(r: dict) -> str:
    if r.get("acces") == "refuse":
        return ("⛔ PHOTOTHÈQUE — accès refusé : rien n'est lu. Pour l'autoriser : Réglages Système → Confidentialité et "
                f"sécurité → Photos → « {NOM_APP} » → Accès complet, puis relancer.")
    if r.get("erreur"):
        return f"⛔ PHOTOTHÈQUE — {r['erreur']} : rien n'a été rangé."
    limite = ("\n⚠️ Accès limité : seules les photos choisies sont vues ; pour tout compter, Réglages Système → "
              f"Confidentialité et sécurité → Photos → « {NOM_APP} » → Accès complet." if r.get("acces") == "limite" else "")
    if r.get("mode") == "album":
        etat = ("✅ total de la photothèque inchangé ({} éléments) : aucune photo déplacée ni supprimée".format(_n(r["total_apres"]))
                if r.get("intact") else
                f"⛔ le total a changé ({_n(r.get('total_avant', 0))} → {_n(r.get('total_apres', 0))}) : s'arrêter et le dire")
        c, entre = r.get("comptes") or {}, []
        if c.get("total") is not None and r.get("total_avant") is not None and c["total"] != r["total_avant"]:
            ecart = r["total_avant"] - c["total"]
            entre = [f"• Entre les comptes ({c.get('fait_a', '')[11:16] or 'plus tôt'}) et l'album, la photothèque est passée de "
                     f"{_n(c['total'])} à {_n(r['total_avant'])} éléments ({'+' if ecart > 0 else '−'}{_n(abs(ecart))}) : un "
                     "changement fait dans Photos entre-temps (doublons fusionnés, photos supprimées ou importées) — pas par "
                     "le rangement, qui est contrôlé juste au-dessous."]
        return "\n".join([
            f"🗂️ ALBUM DE TRI — « {r['album']} » " + ("créé" if r.get("cree") else
                                                      "retrouvé (créé lors d'un passage précédent : seules les nouvelles captures s'y ajoutent)"),
            f"• {_n(r['ajoutees'])} capture(s) ajoutée(s) · {_n(r['dans_album'])} dans l'album · {_n(r['captures'])} captures au total",
            "• " + etat, *entre,
            "• À toi : ouvre l'album dans Photos, supprime ce qui ne sert plus (Photos les garde 30 jours dans « Suppressions "
            "récentes »). Supprimer l'album ne supprime aucune photo." + limite])
    d = r["doublons"]
    ans = sorted(r.get("par_an", {}).items())
    L = [f"📷 PHOTOTHÈQUE — {r['jour']} (lecture seule, rien n'a été touché)",
         f"• {_n(r['total'])} éléments : {_n(r['photos'])} photos · {_n(r['videos'])} vidéos · {_n(r['albums'])} albums",
         f"• Captures d'écran : {_n(r['captures'])}"
         + (f" ({round(100 * r['captures'] / r['total'])} %)" if r["total"] else "")
         + " → peuvent être rangées dans l'album « " + ALBUM + " », pour les trier toi-même",
         f"• Doublons probables : {_n(d['copies'])} copie(s) en trop dans {_n(d['groupes'])} groupe(s), {_go(d['octets'])} "
         "(même seconde, mêmes dimensions : probables, pas prouvés ; si la photothèque garde ses originaux sur iCloud, "
         "une partie n'est pas sur ce disque)",
         f"  {NATIF_DOUBLONS}",
         f"• Vidéos de plus de 3 min : {_n(r['videos_longues'])} · rafales : {_n(r['rafales'])} · favoris : {_n(r['favoris'])}"]
    if ans:
        L.append("• Par année : " + " · ".join(f"{a} : {_n(n)}" for a, n in ans))
    return "\n".join(L) + limite
