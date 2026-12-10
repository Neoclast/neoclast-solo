#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""`solo ranger` — déplacer ce que l'utilisateur a validé, et rien d'autre (rangement, 25/11/2026).

Un seul geste existe : déplacer. Vers un dossier qui existe déjà (un fichier mieux placé ailleurs), ou vers le dossier
de mise de côté (`config/rangement.yml` § mise_de_cote) pour ce qui est proposé à la suppression : l'utilisateur le
vide lui-même. Ce script ne supprime rien, n'écrase rien, ne convertit rien, et ne touche aucun fichier protégé.

  solo ranger --plan [--depuis <f.json>]   le lot proposé : les « mieux placés ailleurs » du dernier scan, plus les lignes
                                           de l'assistant ({"de", "vers" | "cote": true, "pourquoi", "doublon_de"?}) ;
                                           chaque ligne est vérifiée ; rien ne bouge
  solo ranger --valider <n,n,…|tout>       les lignes que l'utilisateur vient d'accepter (son oui, dans la conversation)
  solo ranger --laisser <n,n,…> --pourquoi "…"   il n'en veut pas : la raison est gardée, la ligne n'est plus proposée
  solo ranger --executer                   déplace les lignes validées depuis moins de deux heures, revérifiées une à une
  solo ranger --annuler                    remet à sa place tout ce que le dernier lot exécuté a déplacé

Chaque déplacement est écrit dans `journal/rangement/gestes.jsonl` avant d'être dit fait ; l'annulation le relit.
Fin honnête : `solo done clean-ordinateur` (aucune ligne proposée sans issue, aucune ligne validée non exécutée).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instance  # noqa: E402
import scan  # noqa: E402
import tracking  # noqa: E402,F401  (`done` y lit le jour de référence)

DOSSIER = Path("journal/rangement")
LOT, GESTES, LAISSES = DOSSIER / "lot.json", DOSSIER / "gestes.jsonl", DOSSIER / "laisses.json"
VALIDITE = timedelta(hours=2)
Refus = scan.Refus


def _lire(f: Path, defaut):
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else defaut


def _ecrire(f: Path, donnee) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f.suffix + ".tmp")
    tmp.write_text(json.dumps(donnee, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, f)


def cote(cfg: dict, jour: date) -> Path:
    return scan.chemin(cfg.get("mise_de_cote") or "~/À vérifier avant suppression") / jour.isoformat()


def _contient_protege(d: Path, cfg: dict) -> str | None:
    for dossier, _, noms in os.walk(d):
        for n in noms:
            if scan.protege(Path(dossier) / n, cfg):
                return n
    return None


def controler(racine: Path, cfg: dict, de: Path, vers: Path, doublon_de: Path | None, a_creer: Path | None) -> str | None:
    """La raison pour laquelle ce déplacement est refusé, ou None. Rejoué à l'identique juste avant d'exécuter."""
    racines = [scan.chemin(r) for r in cfg["racines"]]
    if de.is_symlink() or not de.exists():
        return "introuvable (ou un lien)"
    if not any(r in de.parents for r in racines):
        return "hors des dossiers sondés (config/rangement.yml § racines)"
    if de in racines:
        return "une racine ne se déplace pas"
    if racine == de or racine in de.parents or de in racine.parents:
        return "dans les données de l'assistant"
    if scan.protege(de, cfg):
        return "fichier protégé : aucun geste ne le touche"
    if de.is_dir():
        n = _contient_protege(de, cfg)
        if n:
            return f"ce dossier contient un fichier protégé ({n})"
    if any(scan._dans(de, scan.chemin(x)) for x in cfg["exclure"]):
        return "dans un dossier exclu"
    if vers != a_creer and not vers.is_dir():
        return f"destination absente ({vers}) : un dossier qui existe déjà"
    if vers == de.parent or vers == de or de in vers.parents:
        return "déjà à cet endroit"
    if (vers / de.name).exists() or (vers / de.name).is_symlink():
        return f"« {de.name} » existe déjà à destination : rien ne s'écrase"
    if doublon_de is not None:
        if doublon_de == de or not doublon_de.is_file() or not de.is_file():
            return "le fichier gardé du doublon est introuvable"
        if doublon_de.stat().st_size != de.stat().st_size or scan._empreinte(doublon_de) != scan._empreinte(de):
            return f"n'est pas (ou plus) identique à {doublon_de} : pas un doublon"
    return None


def planifier(racine: Path, jour: date, depuis: Path | None = None) -> dict:
    cfg = scan.config(racine)
    bilan = scan.precedent(racine)
    if bilan is None:
        raise Refus("aucun scan : lancer `scan` avant de ranger")
    a_cote = cote(cfg, jour)
    brutes = [{"de": str(Path(d) / x["fichier"]), "vers": x["vers"], "pourquoi": x["pourquoi"]}
              for d, l in bilan["dossiers"].items() for x in (l.get("verdict") or {}).get("ailleurs", [])]
    if depuis:
        brutes += json.loads(depuis.read_text(encoding="utf-8")).get("lignes") or []
    laisses = {(x["de"], x["vers"]) for x in _lire(racine / LAISSES, [])}
    lignes, refus, vus = [], [], set()
    for b in brutes:
        de = scan.chemin(b.get("de", ""))
        vers = a_cote if b.get("cote") else scan.chemin(b.get("vers", ""))
        doublon = scan.chemin(b["doublon_de"]) if b.get("doublon_de") else None
        cle = (str(de), "cote" if b.get("cote") else str(vers))
        if cle in laisses or str(de) in vus:
            continue
        if not str(b.get("pourquoi") or "").strip():
            refus.append(f"{scan.court(str(de))} : sans `pourquoi`")
            continue
        r = controler(racine, cfg, de, vers, doublon, a_cote)
        if r:
            refus.append(f"{scan.court(str(de))} : {r}")
            continue
        vus.add(str(de))
        s = de.stat()
        lignes.append({"n": len(lignes) + 1, "de": str(de), "vers": str(vers), "cote": bool(b.get("cote")),
                       "pourquoi": str(b["pourquoi"]).strip(), "poids": s.st_size if de.is_file() else None,
                       "mtime": s.st_mtime_ns, "etat": "proposee",
                       **({"doublon_de": str(doublon)} if doublon else {})})
    lot = {"jour": jour.isoformat(), "cree": datetime.now().astimezone().isoformat(timespec="seconds"),
           "mise_de_cote": str(a_cote), "lignes": lignes, "refus": refus}
    _ecrire(racine / LOT, lot)
    return lot


def _lot(racine: Path) -> dict:
    lot = _lire(racine / LOT, None)
    if lot is None:
        raise Refus("aucun lot : lancer `ranger --plan`")
    return lot


def _numeros(lot: dict, brut: str, etats: tuple[str, ...]) -> list[dict]:
    if brut.strip().lower() in ("tout", "tous"):
        return [l for l in lot["lignes"] if l["etat"] in etats]
    try:
        voulus = {int(x) for x in brut.replace(" ", "").split(",") if x}
    except ValueError:
        raise Refus(f"« {brut} » : des numéros de ligne séparés par des virgules, ou `tout`")
    par_n = {l["n"]: l for l in lot["lignes"]}
    inconnus = sorted(voulus - set(par_n))
    if inconnus or not voulus:
        raise Refus(f"ligne(s) inconnue(s) du lot : {inconnus or brut}")
    mauvais = [n for n in sorted(voulus) if par_n[n]["etat"] not in etats]
    if mauvais:
        raise Refus(f"ligne(s) {mauvais} : état « {par_n[mauvais[0]]['etat']} », rien à faire")
    return [par_n[n] for n in sorted(voulus)]


def valider(racine: Path, brut: str, quand: datetime) -> int:
    lot = _lot(racine)
    choisies = _numeros(lot, brut, ("proposee",))
    for l in choisies:
        l["etat"] = "validee"
    lot["valide"] = quand.isoformat(timespec="seconds")
    _ecrire(racine / LOT, lot)
    return len(choisies)


def laisser(racine: Path, brut: str, pourquoi: str, jour: date) -> int:
    if not (pourquoi or "").strip():
        raise Refus("laisser sans `--pourquoi` : la raison de l'utilisateur, pour ne plus le lui proposer")
    lot = _lot(racine)
    choisies = _numeros(lot, brut, ("proposee", "validee"))
    laisses = _lire(racine / LAISSES, [])
    for l in choisies:
        l["etat"], l["raison"] = "laissee", pourquoi.strip()
        laisses.append({"de": l["de"], "vers": "cote" if l["cote"] else l["vers"], "pourquoi": pourquoi.strip(),
                        "le": jour.isoformat()})
    _ecrire(racine / LAISSES, laisses)
    _ecrire(racine / LOT, lot)
    return len(choisies)


def _journal(racine: Path, geste: dict) -> None:
    f = racine / GESTES
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as flux:
        flux.write(json.dumps(geste, ensure_ascii=False) + "\n")
        flux.flush()
        os.fsync(flux.fileno())


def _empreinte(d: Path) -> tuple[int, int]:
    """(nombre de fichiers, poids total) d'un dossier, liens comptés pour eux-mêmes, jamais suivis."""
    n = poids = 0
    for racine, dossiers, fichiers in os.walk(d, followlinks=False):
        for f in fichiers + [x for x in dossiers if os.path.islink(os.path.join(racine, x))]:
            n += 1
            poids += os.lstat(os.path.join(racine, f)).st_size
    return n, poids


def _deplacer(de: Path, vers: Path) -> None:
    """Déplace sans jamais écraser. Entre deux disques : copie, vérification du poids, puis retrait de l'origine."""
    cible = vers / de.name
    if cible.exists() or cible.is_symlink():
        raise OSError(f"{cible} existe déjà")
    try:
        os.rename(de, cible)
    except OSError:
        if de.is_dir():
            shutil.copytree(de, cible, symlinks=True)
            # 27/11 (essai grandeur nature) : un dossier n'est retiré qu'après avoir vérifié sa copie, comme un fichier —
            # même parcours des deux côtés (liens non suivis), même nombre de fichiers, même poids. Sinon on retire la
            # copie qu'on vient de faire, et l'origine reste intacte.
            if _empreinte(cible) != _empreinte(de):
                shutil.rmtree(cible)
                raise OSError("copie du dossier incomplète, origine intacte")
            shutil.rmtree(de)
        else:
            shutil.copy2(de, cible)
            if cible.stat().st_size != de.stat().st_size:
                cible.unlink()
                raise OSError("copie incomplète, origine intacte")
            de.unlink()


def executer(racine: Path, quand: datetime) -> tuple[list[dict], list[str]]:
    lot = _lot(racine)
    validees = [l for l in lot["lignes"] if l["etat"] == "validee"]
    if not validees:
        raise Refus("aucune ligne validée : montrer le lot à l'utilisateur, puis `ranger --valider`")
    age = quand - datetime.fromisoformat(lot["valide"])
    if not timedelta(0) <= age <= VALIDITE:
        raise Refus(f"validation du {lot['valide']} : plus de deux heures — remontrer le lot et revalider")
    cfg, a_cote = scan.config(racine), Path(lot["mise_de_cote"])
    ident = f"{lot['jour']}-{quand:%H%M%S}"
    faits, rates = [], []
    for l in validees:
        de, vers = Path(l["de"]), Path(l["vers"])
        r = controler(racine, cfg, de, vers, Path(l["doublon_de"]) if l.get("doublon_de") else None, a_cote)
        if not r and de.stat().st_mtime_ns != l["mtime"]:
            r = "modifié depuis le plan : à revoir"
        if r:
            l["etat"], l["raison"] = "refusee", r
            rates.append(f"{scan.court(l['de'])} : {r}")
            continue
        vers.mkdir(parents=True, exist_ok=True)                 # seule la mise de côté peut manquer (contrôlé plus haut)
        geste = {"lot": ident, "quand": quand.isoformat(timespec="seconds"), "de": l["de"], "vers": str(vers / de.name)}
        _journal(racine, {**geste, "etat": "debut"})
        try:
            _deplacer(de, vers)
        except OSError as e:
            _journal(racine, {**geste, "etat": "echec", "erreur": str(e)})
            l["etat"], l["raison"] = "refusee", str(e)
            rates.append(f"{scan.court(l['de'])} : {e}")
            continue
        _journal(racine, {**geste, "etat": "fait"})
        l["etat"], l["lot"] = "faite", ident
        faits.append(l)
    lot["execute"] = quand.isoformat(timespec="seconds")
    _ecrire(racine / LOT, lot)
    return faits, rates


def annuler(racine: Path, quand: datetime) -> tuple[int, list[str]]:
    f = racine / GESTES
    gestes = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()] if f.is_file() else []
    annules = {g["de"] + "→" + g["vers"] + "@" + g["lot"] for g in gestes if g["etat"] == "annule"}
    faits = [g for g in gestes if g["etat"] == "fait" and g["de"] + "→" + g["vers"] + "@" + g["lot"] not in annules]
    if not faits:
        raise Refus("rien à annuler : aucun déplacement exécuté qui ne soit déjà annulé")
    dernier = faits[-1]["lot"]
    n, rates = 0, []
    for g in reversed([g for g in faits if g["lot"] == dernier]):
        ici, origine = Path(g["vers"]), Path(g["de"])
        if not ici.exists():
            rates.append(f"{scan.court(g['vers'])} : n'est plus là (déplacé ou vidé depuis)")
            continue
        if origine.exists() or not origine.parent.is_dir():
            rates.append(f"{scan.court(g['de'])} : sa place d'origine est prise, ou son dossier a disparu")
            continue
        try:
            _deplacer(ici, origine.parent) if ici.name == origine.name else os.rename(ici, origine)
        except OSError as e:
            rates.append(f"{scan.court(g['vers'])} : {e}")
            continue
        _journal(racine, {**g, "etat": "annule", "annule_le": quand.isoformat(timespec="seconds")})
        n += 1
    lot = _lire(racine / LOT, None)
    if lot:
        for l in lot["lignes"]:
            if l.get("lot") == dernier and l["etat"] == "faite" and not Path(l["vers"], Path(l["de"]).name).exists():
                l["etat"], l["raison"] = "laissee", "annulée par l'utilisateur"
        _ecrire(racine / LOT, lot)
    return n, rates


def verifier(racine: Path, jour: date) -> tuple[list[str], list[str], dict]:
    """Le contrat de `done clean-ordinateur` (et de son alias `clean-bureau`) : (blocages, réserves, chiffres).
    La carte de l'ordinateur doit avoir été montrée ce jour-là (26/11/2026 : le périmètre se choisit après la mesure).
    Un jour sans lot de rangement est permis quand la carte a été montrée : l'utilisateur a pu choisir un autre
    chantier, ou rien."""
    import carte
    c = carte.derniere(racine)
    vue = c is not None and c.get("jour") == jour.isoformat()
    lot = _lire(racine / LOT, None)
    if lot is None or lot["jour"] != jour.isoformat():
        if not vue:
            return ["ni carte ni lot du jour : lancer `scan --carte`"], [], {}
        return [], ["aucun lot de rangement aujourd'hui : le chantier des dossiers n'a pas été ouvert"], {"carte": "montrée"}
    par = lambda e: [l for l in lot["lignes"] if l["etat"] == e]  # noqa: E731
    blocages = ([] if vue else ["la carte de l'ordinateur n'a pas été montrée aujourd'hui : `scan --carte`"])
    blocages += ([f"ligne {l['n']} proposée sans issue (valider ou laisser) : {scan.court(l['de'])}" for l in par("proposee")]
                + [f"ligne {l['n']} validée mais pas exécutée : {scan.court(l['de'])}" for l in par("validee")])
    reserves = [f"ligne {l['n']} non déplacée ({l['raison']})" for l in par("refusee")]
    return blocages, reserves, {"déplacés": len([l for l in par("faite") if not l["cote"]]),
                                "mis de côté": len([l for l in par("faite") if l["cote"]]),
                                "laissés": len(par("laissee")), "écartés au plan": len(lot["refus"])}


def ecran(lot: dict) -> str:
    if not lot["lignes"]:
        L = ["✅ rien à ranger : aucun fichier mieux placé ailleurs, aucune ligne proposée"]
    else:
        gain = sum(l["poids"] or 0 for l in lot["lignes"] if l["cote"])
        L = [f"Lot du {lot['jour']} : {len(lot['lignes'])} déplacement(s) proposé(s)"
             + (f", dont {scan.poids(gain)} mis de côté" if gain else ""), "",
             "| n° | Fichier | Va dans | Pourquoi |", "|---|---|---|---|"]
        L += [f"| {l['n']} | `{scan.court(l['de'])}` | {'🗂 mise de côté' if l['cote'] else '`' + scan.court(l['vers']) + '`'} "
              f"| {l['pourquoi']} |" for l in lot["lignes"]]
        L += ["", f"Mise de côté : `{scan.court(lot['mise_de_cote'])}` — rien n'y est supprimé, l'utilisateur le vide lui-même."]
    if lot["refus"]:
        L += ["", f"Écartés ({len(lot['refus'])}) :"] + [f"- {r}" for r in lot["refus"]]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ranger")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true")
    g.add_argument("--valider")
    g.add_argument("--laisser")
    g.add_argument("--executer", action="store_true")
    g.add_argument("--annuler", action="store_true")
    p.add_argument("--depuis", type=Path)
    p.add_argument("--pourquoi")
    p.add_argument("--racine", type=Path, default=instance.racine())
    p.add_argument("--date")
    p.add_argument("--maintenant", help="heure de référence ISO (tests)")
    a = p.parse_args(argv)
    racine = a.racine.resolve()
    quand = datetime.fromisoformat(a.maintenant) if a.maintenant else datetime.now().astimezone()
    jour = date.fromisoformat(a.date) if a.date else quand.date()
    try:
        if a.plan:
            print(ecran(planifier(racine, jour, a.depuis)))
        elif a.valider:
            print(f"✅ {valider(racine, a.valider, quand)} ligne(s) validée(s) — `ranger --executer` dans les deux heures")
        elif a.laisser:
            print(f"✅ {laisser(racine, a.laisser, a.pourquoi, jour)} ligne(s) laissée(s) : elles ne seront plus proposées")
        elif a.executer:
            faits, rates = executer(racine, quand)
            print(f"✅ {len(faits)} déplacement(s) fait(s) — `ranger --annuler` remet tout à sa place")
            for l in faits:
                print(f"• {scan.court(l['de'])} → {scan.court(l['vers'])}")
            for r in rates:
                print(f"⚠️ non déplacé — {r}")
        else:
            n, rates = annuler(racine, quand)
            print(f"✅ {n} fichier(s) remis à leur place")
            for r in rates:
                print(f"⚠️ non remis — {r}")
            return 1 if rates else 0
    except (Refus, FileNotFoundError, json.JSONDecodeError) as e:
        print(f"⛔ {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
