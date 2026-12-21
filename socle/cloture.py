#!/usr/bin/env python3
"""La clôture du mois du suivi (C-066, solo v0.1.7) : `migrer` puis `cloture AAAA-MM`, chacun avec `--essai`.

Pourquoi : `etat.json` grossissait sans fin (165 actions dont 81 réglées, 308 Ko dans une instance réelle) et
`archive <id>`, un geste un par un, n'avait jamais servi. Cadre : design check Rex du 17/12
(docs/chantiers/2026-12-17-solo-v0-1-7.md § Lot 1).
- Un seul fichier actif. Les archives se rangent par mois (`suivi/archives/AAAA-MM.json`), chaque fichier de mois
  est écrit UNE fois (sha256 dans `archive_files`) ; un règlement tardif part à la clôture suivante, marqué
  `rattrape_de`.
- L'index d'une archive (schéma 2) : id, kind, status, project_id, path (le fichier du mois), closed_on et sa
  source, et seulement ce que le contrôle relit sans ouvrir l'archive : `proof_kinds` (les types de preuves
  complètes, lus par `dependency_met`), `dependencies` non vides (une décision les relit), `note` d'une liaison.
- La migration (schéma 1 → 2) ne supprime rien : copie de l'ancien état dans `snapshots`, fichiers de mois neufs
  seulement, relecture objet par objet, anciens fichiers DÉPLACÉS intacts dans `suivi/archives/v1/` avec leur
  manifeste, un seul `save`, puis le contrôle d'intégrité ; une panne remet tout en place.
- Aucune date inventée : `closed_on` = la dernière date de preuve, sinon `decided_on`, sinon rien (« sans-date »).
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile

import tracking as t

V1 = "suivi/archives/v1"
MOIS = re.compile(r"20\d\d-(0[1-9]|1[0-2])")
KINDS = {"actions": "action", "liaisons": "liaison", "decisions": "decision"}


def _complete(p):
    return isinstance(p, dict) and all(isinstance(p.get(k), str) and p[k].strip()
                                       for k in ("kind", "reference", "verified_at", "verified_by"))


def date_de_cloture(objet):
    """(closed_on, source) : posé au règlement, sinon la dernière preuve, sinon la décision ; jamais inventé."""
    if isinstance(objet.get("closed_on"), str):
        return objet["closed_on"], objet.get("closed_on_source", "reglement")
    preuves = [p["verified_at"][:10] for p in objet.get("evidence", []) if _complete(p)]
    if preuves:
        return max(preuves), "preuve"
    if isinstance(objet.get("decided_on"), str):
        return objet["decided_on"], "decision"
    return None, "inconnu"


def fiche(objet, kind, chemin, closed_on, source):
    """L'enregistrement d'index (schéma 2) d'un objet archivé."""
    r = {"id": objet["id"], "kind": kind, "status": objet["status"], "project_id": objet["project_id"],
         "path": chemin, "closed_on": closed_on, "closed_on_source": source}
    kinds = sorted({p["kind"] for p in objet.get("evidence", []) if _complete(p)})
    if kinds:
        r["proof_kinds"] = kinds
    if objet.get("dependencies"):
        r["dependencies"] = objet["dependencies"]
    if kind == "liaison":
        r["note"] = objet["note"]
    return r


def invariants(state, root):
    """Ce qui ne doit pas bouger quand l'index change : erreurs de validation, blocages, notes connues."""
    return {"erreurs": sorted(t.validate(state, root)),
            "blocages": {a["id"]: t.unresolved(a, state) for a in state["actions"] if a["status"] not in t.TERMINAL},
            "notes": sorted(x["note"] for x in state["archives"] if x.get("note"))}


def _ecrire_neuf(root, relatif, texte, crees):
    """Écrit un fichier qui ne doit pas exister (os.link : exclusif) ; le note pour un retour arrière."""
    cible = t.local(root, relatif)
    cible.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".solo-", dir=cible.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texte)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, cible)
        except FileExistsError as exc:
            raise t.Invalid(f"{relatif} existe déjà : un fichier de mois ne se réécrit jamais.") from exc
    finally:
        os.unlink(tmp)
    crees.append(cible)
    return t.digest(cible)


def _depot_propre(root):
    r = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True)
    if r.returncode:
        raise t.Invalid("Instance hors git : la migration exige un point de retour (git init, puis un commit).")
    if r.stdout.strip():
        raise t.Invalid("Des changements ne sont pas commités : commite d'abord (le point de retour), puis relance.")


def _contenu(mois, objets, fiche_mois=None):
    return t.json_text({"mois": mois, **({"fiche": fiche_mois} if fiche_mois else {}), "objets": {o["id"]: o for o in objets}})


def _ouvert(root, etat, mois, chemin):
    """Les objets d'un mois que la migration a rangés sans le clore (C-073 A) : son mois n'était pas fini ce jour-là,
    le fichier n'a pas de fiche ; sa vraie clôture le complète. `None` : le fichier n'existe pas ; sinon il est clos."""
    if not t.local(root, chemin).exists():
        return None
    jours = [re.search(r"(20\d\d-\d\d)-\d\d\.json$", s["path"]) for s in etat.get("snapshots", [])
             if s.get("purpose") == "copie_avant_migration_schema2"]
    contenu = t.read_json(t.local(root, chemin))
    if "fiche" in contenu or not any(j and mois >= j.group(1) for j in jours):
        raise t.Invalid(f"{mois} est déjà clos ({chemin}) : un règlement tardif part à la clôture suivante.")
    return contenu["objets"]


def _decale(mois, n):
    a, m = map(int, mois.split("-"))
    k = a * 12 + m - 1 + n
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def _ouverte_le(a):
    return a.get("opened_on")[:7] if isinstance(a.get("opened_on"), str) else None


def anciennes(actions, mois):
    """Ouvertes, non bloquées, ouvertes au plus tard en mois-2 : reportées à trois fins de mois de suite (C-066 B)."""
    limite = _decale(mois, -2)
    return sorted((a for a in actions if a.get("status") not in t.TERMINAL and a.get("status") != "bloquee"
                   and _ouverte_le(a) and _ouverte_le(a) <= limite), key=lambda a: (a["opened_on"], a["id"]))


def fiche_du_mois(mois, pris, ouvertes):
    """Le compteur du mois : le flux (début, nouvelles, terminées, abandonnées, reportées) et les reportées anciennes."""
    du_mois = [(o, c) for g, k, o, c, _ in pris if k == "action" and c and c[:7] == mois]
    fermees = [o for o, _ in du_mois]
    nouvelles = sum(1 for a in [*ouvertes, *fermees] if _ouverte_le(a) == mois)
    f = {"terminees": sum(o["status"] == "terminee" for o in fermees),
         "abandonnees": sum(o["status"] == "abandonnee" for o in fermees),
         "reportees": len(ouvertes), "nouvelles": nouvelles,
         "rattrapees": sum(1 for g, k, o, c, _ in pris if k == "action" and c and c[:7] < mois),
         "liaisons_closes": sum(1 for g, k, *_ in pris if k == "liaison"),
         "reportees_3_mois": [a["id"] for a in anciennes(ouvertes, mois)]}
    f["ouvertes_debut"] = f["reportees"] + f["terminees"] + f["abandonnees"] - nouvelles
    return f


def bilan(root):
    """La courbe : une ligne par mois clos ; un mois issu de la migration est reconstitué depuis ses objets."""
    etat = t.read_json(t.local(root, t.STATE))
    lignes = []
    for f in sorted(etat.get("archive_files", []), key=lambda x: x["path"]):
        contenu = t.read_json(t.local(root, f["path"]))
        fm = contenu.get("fiche")
        if fm:
            lignes.append(f"{contenu['mois']} · 🟢 {fm['terminees']} terminées · ⚪ {fm['abandonnees']} abandonnées · "
                          f"🔴 {fm['reportees']} reportées (dont {len(fm['reportees_3_mois'])} depuis 3 mois) · "
                          f"{fm['nouvelles']} nouvelles")
        else:
            objets = [o for o in contenu["objets"].values() if "title" in o]
            lignes.append(f"{contenu['mois']} · 🟢 {sum(o['status'] == 'terminee' for o in objets)} terminées · ⚪ "
                          f"{sum(o['status'] == 'abandonnee' for o in objets)} abandonnées (reconstitué, avant la clôture)")
    return {"texte": "\n".join(lignes) or "Aucun mois clos : `migrer --essai`, puis `cloture AAAA-MM --essai`."}


def rappel(root, aujourd):
    """Pour /weekly-routine : le mois d'avant n'est pas clos → la commande à lancer ; sinon rien."""
    try:
        etat = t.read_json(t.local(root, t.STATE))
    except t.Invalid:
        return None
    avant = _decale(aujourd.isoformat()[:7], -1)
    if etat.get("schema_version") != 2:
        return f"le suivi garde tout dans un fichier : `{t.instance.cli()} migrer --essai`, puis la clôture de {avant}"
    if not t.local(root, f"suivi/archives/{avant}.json").exists():
        return f"{avant} n'est pas clos : `{t.instance.cli()} cloture {avant} --essai`"
    return None


def au_matin(root, aujourd, bloc, n=3):
    """Le bloc ③ du matin reçoit les actions reportées depuis trois mois (les plus anciennes), à trancher : faire ou
    abandonner. Le matin ne tombe jamais pour un suivi illisible : il se tait."""
    try:
        etat = t.read_json(t.local(root, t.STATE))
        vieilles = anciennes(etat.get("actions", []), _decale(aujourd.isoformat()[:7], -1))
    except (t.Invalid, KeyError, TypeError, ValueError, AttributeError):
        return bloc
    for a in vieilles[:n]:
        bloc["echeances"].append({"quoi": f"à trancher, ouverte depuis {a['opened_on'][:7]} : {a.get('title', a['id'])[:60]} "
                                          "— faire ou abandonner", "date": aujourd.isoformat(), "dans_j": 0,
                                  "projets": [a["project_id"]], "source": f"suivi/etat.json [{a['id']}]"})
    if len(vieilles) > n:
        bloc["echeances"].append({"quoi": f"et {len(vieilles) - n} autre(s) reportée(s) depuis trois mois : /weekly-routine",
                                  "date": aujourd.isoformat(), "dans_j": 0, "projets": None, "source": "suivi/etat.json"})
    return bloc


def integrite_archives(state, root):
    """Le contrôle des archives seul (une référence déplacée ailleurs n'arrête pas une migration)."""
    return [e for e in t.check(state, root, integrity=True, views=False) if "référence locale introuvable" not in e]


def migrer(root, essai=False, today=None):
    etat = t.read_json(t.local(root, t.STATE))
    if etat.get("schema_version") == 2:
        return {"deja": True, "texte": "Déjà au schéma 2 : rien à migrer."}
    erreurs = integrite_archives(etat, root)
    if erreurs:
        raise t.Invalid("Contrôle avant migration :\n" + "\n".join(erreurs))
    par_mois, anciens = {}, {}
    for r in etat["archives"]:
        objet = t.read_json(t.local(root, r["path"]))
        anciens[r["id"]] = (r["path"], objet)
        closed_on, source = date_de_cloture(objet)
        cle = closed_on[:7] if closed_on else "sans-date"
        par_mois.setdefault(cle, []).append((r, objet, closed_on, source))
    nouveau = deepcopy(etat)
    nouveau["schema_version"], nouveau["archives"], nouveau["archive_files"] = 2, [], []
    for cle in sorted(par_mois):
        chemin = f"suivi/archives/{cle}.json"
        nouveau["archive_files"].append({"path": chemin, "sha256": "", "count": len(par_mois[cle])})
        for r, objet, closed_on, source in par_mois[cle]:
            nouveau["archives"].append(fiche(objet, r["kind"], chemin, closed_on, source))
    avant, apres = invariants(etat, root), invariants(nouveau, root)
    taille = (len(t.json_text(etat["archives"])), len(t.json_text(nouveau["archives"])))
    bilan = {"mois": {k: len(v) for k, v in sorted(par_mois.items())}, "index_avant": taille[0],
             "index_apres": taille[1], "invariants_identiques": avant == apres}
    lignes = [f"Migration du suivi, schéma 1 → 2 : {len(etat['archives'])} archives, index {taille[0] // 1024} Ko → "
              f"{taille[1] // 1024} Ko."] + [f"  {k} : {n}" for k, n in bilan["mois"].items()]
    lignes.append("  Contrôle avant/après (erreurs, blocages, notes) : " + ("identique ✅" if avant == apres else "DIFFÉRENT ❌"))
    if avant != apres:
        raise t.Invalid("\n".join(lignes) + "\nRien n'a été écrit.")
    if essai:
        lignes.append("Essai à blanc : rien n'est écrit. Sans --essai, sur ton oui, après un commit.")
        return {**bilan, "texte": "\n".join(lignes)}
    _depot_propre(root)
    jour = (today or t.paris_today()).isoformat()
    crees, deplaces = [], []
    with t.writer(root):
        try:
            copie = f"suivi/migrations/etat-schema1-{jour}.json"
            sha_copie = _ecrire_neuf(root, copie, t.local(root, t.STATE).read_text(encoding="utf-8"), crees)
            for fichier in nouveau["archive_files"]:
                chemin, cle = fichier["path"], fichier["path"][len("suivi/archives/"):-len(".json")]
                fichier["sha256"] = _ecrire_neuf(root, chemin, _contenu(cle, [o for _, o, _, _ in par_mois[cle]]), crees)
                relu = t.read_json(t.local(root, chemin))["objets"]
                if any(relu.get(r["id"]) != anciens[r["id"]][1] for r, *_ in par_mois[cle]):
                    raise t.Invalid(f"Relecture de {chemin} : un objet diffère de son ancienne archive.")
            manifeste = []
            for ident, (chemin, _) in sorted(anciens.items()):
                source = t.local(root, chemin)
                cible = t.local(root, f"{V1}/{source.name}")
                if cible.exists():
                    raise t.Invalid(f"{V1}/{source.name} existe déjà : rien n'est déplacé par-dessus.")
                sha = t.digest(source)
                cible.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(source, cible)
                deplaces.append((cible, source))
                manifeste.append({"path": f"{V1}/{source.name}", "sha256": sha})
            sha_man = _ecrire_neuf(root, f"{V1}/MANIFESTE.json", t.json_text(manifeste), crees)
            nouveau["snapshots"] = list(nouveau.get("snapshots", [])) + [
                {"path": copie, "sha256": sha_copie, "purpose": "copie_avant_migration_schema2"},
                {"path": f"{V1}/MANIFESTE.json", "sha256": sha_man, "purpose": "archives_schema1_deplacees"}]
            t.save(root, nouveau, today)
        except BaseException:
            _defaire(root, etat, crees, deplaces)
            raise
        reste = integrite_archives(t.read_json(t.local(root, t.STATE)), root)
        if reste:
            _defaire(root, etat, crees, deplaces)
            raise t.Invalid("Contrôle après migration, tout est remis en place :\n" + "\n".join(reste))
    lignes.append(f"Migré : {len(par_mois)} fichier(s) de mois, ancien état copié dans {copie}, "
                  f"{len(anciens)} anciennes archives déplacées intactes dans {V1}/. Rien n'est supprimé.")
    return {**bilan, "texte": "\n".join(lignes)}


def _defaire(root, etat, crees, deplaces):
    for cible, source in reversed(deplaces):
        if cible.exists() and not source.exists():
            shutil.move(cible, source)
    t.atomic_write(t.local(root, t.STATE), t.json_text(etat))
    for chemin in crees:
        if chemin.exists():
            chemin.unlink()


def cloture(root, mois, essai=False, today=None):
    if not MOIS.fullmatch(mois or ""):
        raise t.Invalid("Mois attendu au format AAAA-MM (ex. 2026-12).")
    etat = t.read_json(t.local(root, t.STATE))
    if etat.get("schema_version") != 2:
        raise t.Invalid(f"Le suivi est encore au schéma 1 : lance d'abord `{t.instance.cli()} migrer --essai`.")
    chemin = f"suivi/archives/{mois}.json"
    ouvert = _ouvert(root, etat, mois, chemin)
    if mois > (today or t.paris_today()).isoformat()[:7]:
        raise t.Invalid(f"{mois} n'est pas encore commencé : rien à clore.")
    erreurs = integrite_archives(etat, root)
    if erreurs:
        raise t.Invalid("Contrôle avant clôture :\n" + "\n".join(erreurs))
    pris, restent = [], 0
    for groupe, kind in KINDS.items():
        for o in etat[groupe]:
            statut = o.get("status")
            if statut not in t.TERMINAL:
                continue
            closed_on, source = date_de_cloture(o)
            if closed_on and closed_on[:7] > mois:
                restent += 1
                continue
            pris.append((groupe, kind, o, closed_on, source))
    nouveau = deepcopy(etat)
    deja = [(None, r["kind"], ouvert[r["id"]], r["closed_on"], r["closed_on_source"])
            for r in etat["archives"] if ouvert is not None and r["path"] == chemin]
    if ouvert is not None:
        nouveau["archive_files"] = [f for f in nouveau["archive_files"] if f["path"] != chemin]
    nouveau["archive_files"].append({"path": chemin, "sha256": "", "count": len(pris) + len(deja)})
    objets = [o for _, _, o, _, _ in deja]
    for groupe, kind, o, closed_on, source in pris:
        nouveau[groupe] = [x for x in nouveau[groupe] if x["id"] != o["id"]]
        r = fiche(o, kind, chemin, closed_on, source)
        if closed_on and closed_on[:7] < mois:
            r["rattrape_de"] = closed_on[:7]
        nouveau["archives"].append(r)
        objets.append(o)
    compte = {k: sum(1 for _, kd, *_ in pris if kd == k) for k in KINDS.values()}
    rattrapes = sum(1 for r in nouveau["archives"][len(etat["archives"]):] if r.get("rattrape_de"))
    lignes = [f"Clôture de {mois} : {len(pris)} à archiver ({compte['action']} actions, {compte['liaison']} liaisons, "
              f"{compte['decision']} décisions), dont {rattrapes} réglées avant {mois} ; {restent} réglées après restent."]
    if deja:
        lignes.append(f"{len(deja)} déjà rangées par la migration, avant la fin du mois : la clôture complète {chemin}.")
    if not pris and not deja:
        return {"archives": 0, "texte": lignes[0] + "\nRien à archiver : aucun fichier n'est écrit."}
    avant, apres = invariants(etat, root), invariants(nouveau, root)
    if avant["blocages"] != apres["blocages"] or apres["erreurs"]:
        raise t.Invalid("\n".join(lignes) + "\nLe contrôle change après la clôture : rien n'est écrit.\n"
                        + "\n".join(apres["erreurs"]))
    fm = fiche_du_mois(mois, deja + pris, [a for a in nouveau["actions"] if a.get("status") not in t.TERMINAL])
    lignes.append(f"Fiche du mois : 🟢 {fm['terminees']} terminées · ⚪ {fm['abandonnees']} abandonnées · 🔴 "
                  f"{fm['reportees']} reportées (dont {len(fm['reportees_3_mois'])} depuis trois mois) · "
                  f"{fm['nouvelles']} nouvelles · {fm['ouvertes_debut']} ouvertes au début du mois.")
    if essai:
        return {"archives": len(pris), "fiche": fm, "texte": "\n".join(lignes) + "\nEssai à blanc : rien n'est écrit."}
    crees = []
    with t.writer(root):
        avant_texte = t.local(root, chemin).read_text(encoding="utf-8") if deja else None
        try:
            if deja:                                    # C-073 A : le fichier ouvert de la migration, complété une fois
                t.atomic_write(t.local(root, chemin), _contenu(mois, objets, fm))
                nouveau["archive_files"][-1]["sha256"] = t.digest(t.local(root, chemin))
            else:
                nouveau["archive_files"][-1]["sha256"] = _ecrire_neuf(root, chemin, _contenu(mois, objets, fm), crees)
            t.save(root, nouveau, today)
        except BaseException:
            if avant_texte is not None:
                t.atomic_write(t.local(root, chemin), avant_texte)
            _defaire(root, etat, crees, [])
            raise
    return {"archives": len(pris), "texte": "\n".join(lignes) + f"\nClos : {chemin} (écrit une fois)."}


def main(argv=None):
    """`<cli> migrer [--essai]` · `<cli> cloture AAAA-MM [--essai]` (routés par scripts/solo.py)."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", type=Path, default=t.instance.racine())
    p.add_argument("--date", help="Date de référence ISO ; sinon Europe/Paris")
    subs = p.add_subparsers(dest="command", required=True)
    subs.add_parser("migrer", help="Passer le suivi au schéma 2 (archives par mois), rien de supprimé").add_argument(
        "--essai", action="store_true")
    clore = subs.add_parser("cloture", help="Clore un mois : ses réglés partent dans suivi/archives/AAAA-MM.json")
    clore.add_argument("mois", nargs="?")
    clore.add_argument("--essai", action="store_true")
    clore.add_argument("--bilan", action="store_true", help="La courbe des mois clos")
    args = p.parse_args(argv)
    today = date.fromisoformat(args.date) if args.date else t.paris_today()
    try:
        bilan_ = (migrer(args.root.resolve(), essai=args.essai, today=today) if args.command == "migrer"
                  else bilan(args.root.resolve()) if args.bilan
                  else cloture(args.root.resolve(), args.mois, essai=args.essai, today=today))
    except (t.Invalid, OSError, KeyError, ValueError) as exc:
        print(f"STOP · {exc}", file=sys.stderr)
        return 1
    print(bilan_["texte"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
