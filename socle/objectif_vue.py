"""Ce que `solo objectif` montre (le point à l'écran, la ligne du matin) et ce qui est propre à l'OKR (C-031,
08/12/2026 : plusieurs résultats clés, rattachés à une case du canevas, relevés au journal). Sorti de `objectif.py`
pour tenir son gel de taille (R3) : rien ici n'écrit."""
from __future__ import annotations

from pathlib import Path

from objectif_plan import ID_RC, PLAN, Refus, satisfait

VERROU = "suivi/.writer-lock"                               # celui de `tracking.writer`
VERROU_VIEUX = 120                                          # secondes : un geste en dure quelques-unes
RC_LIBRE = ("mesure", "source", "unite", "compte")
CANEVAS, CANEVAS_ANCIEN = "canevas", "00-boussole/canevas"   # C-056 : hors de la boussole ; l'ancien lu encore                             # où vivent les canevas posés (`canevas.DOSSIER`)                             # le texte libre d'un résultat clé, que `oublier` efface


def faute_rc(x: dict) -> str | None:
    if x["quoi"] == "mesure" and "rc" in x and not (isinstance(x["rc"], str) and ID_RC.fullmatch(x["rc"])):
        return "« rc » de forme inattendue (RC-<nom> ou KR-<nom>)"
    return None


def releve(c: dict, rc: str | None) -> dict:
    """L'entrée d'un relevé (sans sa valeur) : d'un critère chiffré, ou d'un résultat clé nommé d'un OKR. Le plan ne
    porte jamais de valeur courante (C-031, comme NeoClast App) : le dernier relevé fait foi."""
    if c.get("forme") == "okr":
        ids = [r["id"] for r in c["resultats"]]
        if rc not in ids:
            raise Refus(f"--rc : le résultat clé relevé, parmi {', '.join(ids)}")
        return {"quoi": "mesure", "rc": rc}
    if c.get("forme") != "chiffre":
        raise Refus("un relevé suit un critère chiffré ou un OKR d'une version validée")
    if rc:
        raise Refus("--rc : seulement pour un OKR (ce critère est chiffré, d'un seul nombre)")
    return {"quoi": "mesure"}


def ancre_posee(racine: Path, plan: dict) -> None:
    """Le canevas d'abord : un OKR dont le canevas n'est pas posé n'a pas d'ancre. Lu par son fichier (le paquet
    n'emporte pas le module du canevas)."""
    if not plan.get("ancre"):
        return
    poses = sorted({f.stem for d in (CANEVAS, CANEVAS_ANCIEN) for f in (racine / d).glob("*.yml")})
    if plan["ancre"]["canevas"] not in poses:
        raise Refus(f"{PLAN}.ancre.canevas : « {plan['ancre']['canevas']} » n'est pas un canevas posé "
                    f"({', '.join(poses) or 'aucun'}) — le canevas d'abord (skill `canevas`)")


def rc_remplace(x, r):
    if isinstance(x, dict):
        x = dict(x) | {c: r(x[c]) for c in RC_LIBRE if isinstance(x.get(c), str)}
    return x


def derniers(c: dict, mesures: list[dict]) -> dict:
    """Le dernier relevé de chaque résultat clé (l'ordre du journal fait foi)."""
    out = {}
    for m in mesures:
        if m.get("rc"):
            out[m["rc"]] = m
    return {r["id"]: out[r["id"]] for r in c.get("resultats", []) if r["id"] in out}


def lignes_okr(c: dict, mesures: list[dict]) -> list[str]:
    l = [f"À condition que : {c['condition']}"] if c.get("condition") else []
    der = derniers(c, mesures)
    for r in c["resultats"]:
        m = der.get(r["id"])
        obs = f"{m['valeur']:g} (le {m['le']})" if m else "pas encore relevé"
        ok = " ✅" if m and satisfait(r, m["valeur"]) else ""
        u = f" {r['unite']}" if r.get("unite") else ""
        l.append(f"Résultat clé {r['id']} : {r['mesure']} — départ {r['depart']:g} → relevé {obs} → visé "
                 f"{'≥' if r['sens'] == 'au_moins' else '≤'} {r['valeur']:g}{u} ({r['echeance']}){ok}"
                 + (f"\n  ce qui compte : {r['compte']}" if r.get("compte") else ""))
    return l


VERROU_DIT = {
    "en_cours": f"✍️ écriture en cours ({VERROU} posé il y a moins de {VERROU_VIEUX // 60} min) : une autre session ou "
                "routine écrit — réessaie dans un instant, ne retire rien",
    "residuel": f"🔒 verrou résiduel {VERROU} (plus de {VERROU_VIEUX // 60} min) : un geste a été coupé net — vérifier "
                f"qu'aucun ne tourne, retirer le dossier, puis rejouer le geste (`valider --reprendre` si le point le "
                f"dit) ; une « Vue périmée » ensuite : `solo render` après examen de son diff",
}


def ecran(p: dict) -> str:
    l = [f"🎯 {p['slug']}" + (f" · v{p['version']}" if p["version"] else " · pas encore validé")]
    if p.get("verrou"):
        l.append(VERROU_DIT[p["verrou"]])
    if v := p["validation_a_terminer"]:
        l.append(f"⏸️ validation de la v{v['version']} interrompue — la v{v['version'] - 1 or '—'} fait foi ; "
                 f"`objectif valider {p['slug']} --reprendre` termine la mise à jour ({len(v['jalons'])} jalons)")
    if t := p["trajectoire"]:
        e = t["ecart"]
        l.append(f"⚖️ trajectoire v{t['version']} à trancher : {t['explication']}")
        l.append(f"   ajoutés {e['ajoutes'] or '—'} · retirés {e['retires'] or '—'} · modifiés {e['modifies'] or '—'} · "
                 f"déplacés {e['deplaces'] or '—'}" + (" · ⚠️ le critère change" if e["critere_change"] else "")
                 + (f" · rouverts {e['rouverts']}" if e.get("rouverts") else ""))
        l.append(f"   suspendus : {', '.join(t['suspendus']) or 'aucun'} — le reste avance")
    if p["objectif"]:
        l.append(f"Objectif : {p['objectif']}")
        c = p["critere"]
        if p.get("ancre"):
            l.append(f"Rattaché au canevas « {p['ancre']['canevas']} », case {p['ancre']['case']}"
                     + (f" (sert aussi : {', '.join(p['ancre']['aussi'])})" if p["ancre"].get("aussi") else ""))
        if c["forme"] == "chiffre":
            obs = p["mesures"][-1]["valeur"] if p["mesures"] else "—"
            l.append(f"Critère : {c['mesure']} — départ {c.get('depart', '—')} → observé {obs} → visé {c['valeur']}")
        elif c["forme"] == "okr":
            l += lignes_okr(c, p["mesures"])
        else:
            l.append(f"Critère : {c['qui']} {c['fait_quoi']} ({'seul' if c['seul'] else 'aidé'}, {c['ou_on_observe']})")
    if p.get("sprint"):
        l.append(p["sprint"])
    for v in p["versions"]:
        l.append(f"🗂 v{v['version']} ({v['decision']}) : {v['explication']}")
    if p["atteint"]:
        l.append("✅ objectif atteint — le critère porte sa preuve" + (f" (⚠️ {p['reserve']})" if p.get("reserve") else ""))
    for j in p["verifies"]:
        src = f" · sources : {', '.join(s['source'] + ' (' + s['passage'] + ')' for s in j['sources'])}" if j["sources"] else ""
        l.append(f"✔ {j['id']} — {j['titre']} · preuve : {', '.join(j['preuves'])}{src}")
    if n := p["prochain"]:
        l.append(f"▶ prochain geste : {n['id']} — {n['titre']} ({'à toi' if n['qui'] == 'utilisateur' else n['qui']})")
    if p["restant"]:
        l.append(f"Chemin restant ({len(p['restant'])}) : " + " → ".join(f"{j['id']} [{j['statut']}]" for j in p["restant"]))
    for x in p["detours"]:
        l.append(f"↪ détour {x['date']} : {x['declencheur']} — appris : {x['appris']} — reprise : {x['reprise']}"
                 + (" (change le plan)" if x["change_plan"] else ""))
    if p["prolongement_en_attente"]:
        l.append(f"➕ prolongement proposé, en attente : {p['prolongement_en_attente']}")
    return "\n".join(l) + "\n"


def resume(p: dict) -> str:
    if p.get("verrou"):
        return f"🎯 {p['slug']} : {VERROU_DIT[p['verrou']]}"
    if p["validation_a_terminer"]:
        return f"🎯 {p['slug']} : validation interrompue, à terminer (`objectif valider {p['slug']} --reprendre`)"
    if p["trajectoire"]:
        return f"🎯 {p['slug']} : ⚖️ trajectoire v{p['trajectoire']['version']} à trancher"
    if p["atteint"] or not p["version"]:
        return ""
    n = p["prochain"]
    suite = f"{n['titre']} ({n['qui']})" if n else "rien d'exécutable"
    if (p.get("sprint") or "").startswith("🏁"):
        suite += f" · {p['sprint']}"
    c = p.get("critere") or {}
    if c.get("forme") == "okr":                               # 09/12 : le matin disait « 0/7 » — on compte ce qu'on vise
        der = derniers(c, p.get("mesures", []))
        ok = sum(1 for r in c["resultats"] if r["id"] in der and satisfait(r, der[r["id"]]["valeur"]))
        tete = f"{ok}/{len(c['resultats'])} résultat(s) clé(s) à leur cible ({len(der)} relevé(s))"
    else:
        tete = f"{len(p['verifies'])} vérifié(s)"
    return f"🎯 {p['slug']} : {tete} · prochain : {suite} · {len(p['restant'])} restant(s)"


def dire_oubli(b: dict) -> str:
    ou = [f"{b['journal']} entrée(s) du journal" if b["journal"] else "", PLAN if b["plan"] else "",
          f"{len(b['preuves'])} fichier(s) de preuve" if b["preuves"] else "",
          f"{len(b['suivi'])} jalon(s) du suivi" if b["suivi"] else ""]
    ou = ", ".join(x for x in ou if x)
    suite = []
    if b["restent"]:
        suite.append(f"   Restent (des noms de structure — slug, id de jalon, rôle, chemin — ne s'effacent pas : renommer par "
                     f"une trajectoire) : {', '.join(b['restent'])}")
    if b["hors"]:
        suite.append(f"   Hors du dossier, non touchés (fichiers cités, notes déposées : à relire toi-même) : "
                     f"{', '.join(b['hors'])}")
    if b.get("ailleurs"):
        suite.append(f"   Ailleurs dans l'instance, le même texte — non touché, hors de cet objectif : {', '.join(b['ailleurs'])}")
    if not ou:
        return "\n".join([f"✅ « {b['texte']} » n'apparaît nulle part dans le texte libre de {b['slug']}.", *suite])
    if not b["efface"]:
        return "\n".join([f"⚠️ rien n'est effacé encore. Partirait : « {b['texte']} », remplacé par « {b['marque']} » "
                          f"dans {ou} — la structure et les décisions restent.",
                          f"   Pour effacer : la même commande avec --oui (sans retour possible ; l'historique git de "
                          f"l'instance, s'il existe, en garde une trace).", *suite])
    return "\n".join([f"✅ effacé : « {b['texte']} » → « {b['marque']} » dans {ou} ; décisions inchangées. Si l'instance "
                      f"est versionnée par git, son historique garde une trace des versions d'avant : solo ne le "
                      f"réécrit pas.", *suite])


def scan_avant(plan: dict) -> str:
    """C-032 : dès qu'un objectif s'attache à un canevas, le scan de division d'abord (« ce chiffre mesure-t-il le
    produit, ou l'entreprise qui le porte ? ») — un renvoi en texte, le paquet n'importe pas le canevas."""
    a = plan.get("ancre")
    return (f"\n→ rattaché au canevas « {a['canevas']} » : avant de le faire valider, `canevas scan {a['canevas']}` — mesure-t-il "
            "ce canevas, ou l'entreprise qui le porte ?") if a else ""

