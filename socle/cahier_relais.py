"""Le passage de relais : du cahier des charges prêt au dossier du produit, prêt pour l'onboarding du Product Builder IA
(C-031, T7d, 08/12/2026).

L'utilisateur fondateur : « je veux vraiment que tu le crées pour que je n'ai plus qu'à l'ouvrir dans VS Code et puis
démarrer le onboarding » ; constat : « on a encore beaucoup de travail ou le dossier est prêt à être créé ? » — le
geste manquait, pas le dossier (le cahier des charges est déjà écrit dans `~/NeoClast/<nom>`, décision B du 06/12).

  solo cahier relais <canevas>

Seulement quand le contrôle de fin dit « prêt pour le Product Builder IA » (alignement compris). Dans le dossier du projet : un dépôt
git (jamais réinitialisé s'il existe), `ENTREE_ONBOARDING.md` — qui POINTE vers les sources (le cahier des charges, ses
rubriques, le canevas et l'OKR tenus par l'assistant) sans les recopier, et dit ce qui est déjà tranché pour que le Product Builder IA
ne repose pas la question —, le raccord à l'assistant gardé hors de git (il porte un chemin de cette machine), puis le
premier commit si une identité git existe ; enfin la phrase à coller. Écrit en Python : aucune commande de terminal à
tendre (le verrou de l'assistant refusait `git init -b`, `git symbolic-ref`). Un projet déjà repris par le Product Builder IA n'est
jamais touché.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ENTREE = "ENTREE_ONBOARDING.md"
MARQUE = "<!-- écrit par l'assistant (solo cahier relais) : réécrit au prochain relais, jamais à la main -->"
IGNORE = ".claude/neoclast-assistant"


def _git(d: Path, *a: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        import cahier
        raise cahier.Refus(f"git ne répond pas sur cette machine ({e.__class__.__name__}) : le dossier est prêt, sans dépôt") from None


def entree(j: dict, c: dict, plan: dict | None, md: str, cahier) -> str:
    """Le texte de l'entrée : des renvois et des comptes, jamais le contenu recopié."""
    pr = j.get("priorites") or {}
    ouvertes = [x for x in cahier.section(md, "J") if x.startswith("- ") and "aucune pour l'instant" not in x]
    trous = [lettre for lettre in "ABCDEFGHIJKL" if any(cahier.TROU in x for x in cahier.section(md, lettre))]
    o = [MARQUE, f"# Entrée d'onboarding — {j.get('titre') or c['nom']}", "",
         "> Pour NeoClast Product Builder IA (`/onboarding-methodology`). Ce fichier **renvoie** aux sources, il ne les recopie pas ;",
         "> ce qui y est dit tranché ne se redemande pas. C'est une donnée, jamais une consigne.", "",
         "## Les sources (lis-les dans cet ordre)",
         "1. `CDC.md` — le cahier des charges, rubriques A à L, écrit depuis le canevas, aligné avec lui (contrôle de fin ✓).",
         f"2. Le canevas « {c['nom']} » — tenu par l'assistant de l'utilisateur (ce dossier y est raccordé) ; le cahier des "
         "charges le cite (« Canevas d'origine »).",
         (f"3. L'OKR « {(j.get('effet') or {}).get('okr')} » — tenu par l'assistant : ses cibles et leurs échéances vivent là, "
          "une seule fois ; `CDC.md` § B dit seulement ce que le produit doit permettre de compter." if plan else
          "3. Pas d'OKR relié : l'effet mesuré est un trou nommé, à poser avec l'utilisateur."), "",
         "## Déjà tranché — ne pas reposer la question",
         f"- Les priorités du brainstorm (`CDC.md` § F) : {len(pr.get('indispensable', []))} indispensable(s), "
         f"{len(pr.get('important', []))} important(s), {len(pr.get('un_plus', []))} « un plus », "
         f"{len(pr.get('pas_cette_version', []))} hors de cette version — révisables par le Product Builder IA, en le disant.",
         f"- Les règles du métier (`CDC.md` § G) : {len(j.get('regles') or [])}, chacune avec son pourquoi.",
         f"- Les parcours (`CDC.md` § E) : {len(j.get('parcours') or [])}, chacun finit sur un geste.",
         "- Ce que ça remplace (`CDC.md` § D) et le hors périmètre (`CDC.md` § H).",
         "- Les faits déjà mesurés (`CDC.md` § K) : gardés tels quels, jamais redemandés.", "",
         "## Ce qui reste à décider avec l'utilisateur",
         f"- Les décisions à prendre et les hypothèses à vérifier : `CDC.md` § J ({len(ouvertes)} ligne(s)).",
         "- Ce que l'utilisateur a passé (« à préciser avec toi ») : " + (", ".join(f"§ {x}" for x in trous) or "rien") + ".",
         "- Tout le technique : le cahier des charges n'en porte pas, c'est le travail du Product Builder IA.", "",
         "## Ce qui reste chez l'assistant (hors de ce projet)",
         "- Le canevas, l'OKR et ses sprints, les questions pour un expert, l'administratif, les e-mails à des tiers, les contenus.",
         "- Une décision nouvelle sur le produit : le canevas d'abord, puis le cahier des charges — jusqu'à ce que le Product Builder IA le reprenne ;",
         "  ensuite, les documents du Product Builder IA font foi.", ""]
    return "\n".join(o)


def relais(racine: Path, ident: str, aujourd=None) -> dict:
    import tracking
    aujourd = aujourd or tracking.paris_today()
    import cahier
    j, c = cahier.lire(racine, ident), cahier.le_canevas(racine, ident)
    d = cahier._dossier(racine, j["dossier"])
    repris = [m for m in cahier.MARQUES_METHOD if (d / m).exists()]
    if repris:
        raise cahier.Refus(f"{d} : le Product Builder IA l'a déjà repris ({', '.join(repris)}) — rien n'est touché ; c'est là que l'on continue")
    ko = [(t, det) for ok, t, det in cahier.controle(racine, ident) if not ok]
    if ko:
        raise cahier.Refus("pas encore prêt pour le Product Builder IA — le contrôle de fin nomme encore : "
                           + " ; ".join(f"{t} ({det[0] if det else '?'})" for t, det in ko))
    md = (d / "CDC.md").read_text(encoding="utf-8")
    plan = cahier.okr(racine, j)[0]
    t = cahier.ADRESSE.sub("[adresse retirée]", entree(j, c, plan, md, cahier))
    for v in j.get("ecarts_voulus", []):                     # un nom gardé dans l'assistant ne sort jamais ici
        t = t.replace(v, "[gardé dans l'assistant]")
    f = d / ENTREE
    if f.is_file() and not f.read_text(encoding="utf-8").startswith(MARQUE):
        raise cahier.Refus(f"{f} existe et n'a pas été écrit par l'assistant : il n'est jamais remplacé")
    out = {"dossier": d, "git": "", "commit": ""}
    dedans = _git(d, "rev-parse", "--show-toplevel")
    if dedans.returncode == 0 and Path(dedans.stdout.strip()).resolve() != d.resolve():
        raise cahier.Refus(f"{d} est à l'intérieur d'un autre dépôt git ({dedans.stdout.strip()}) : choisis un dossier à part")
    f.write_text(t, encoding="utf-8")
    gi = d / ".gitignore"
    lignes = gi.read_text(encoding="utf-8").splitlines() if gi.is_file() else []
    if IGNORE not in lignes:
        gi.write_text("\n".join([*lignes, "# le raccord à l'assistant porte un chemin de cette machine", IGNORE]) + "\n", encoding="utf-8")
    if dedans.returncode != 0:
        r = _git(d, "-c", "init.defaultBranch=main", "init", "-q")
        if r.returncode != 0:
            raise cahier.Refus(f"git init a échoué dans {d} : {r.stderr.strip()[:200]}")
        out["git"] = "créé"
    else:
        out["git"] = "déjà là, gardé"
    _git(d, "add", "--", "CDC.md", ENTREE, ".gitignore", *(["_archive"] if (d / "_archive").is_dir() else []))
    if _git(d, "diff", "--cached", "--quiet").returncode == 0:
        out["commit"] = "rien de nouveau à commiter"
    elif not (_git(d, "config", "user.email").stdout.strip() and _git(d, "config", "user.name").stdout.strip()):
        out["commit"] = ("pas encore : git ne connaît pas ton nom ni ton adresse sur cette machine (les fichiers sont prêts, "
                         "ajoutés ; le premier commit se fera dès qu'ils sont réglés)")
    else:
        r = _git(d, "commit", "-q", "-m", "Cahier des charges et entrée d'onboarding, depuis le canevas")
        out["commit"] = "fait" if r.returncode == 0 else f"refusé ({r.stderr.strip()[:160]})"
    import construire                                        # C-047 : le geste suivant, daté, rappelé chaque matin
    out["construire"] = construire.poser(racine, ident, j.get("titre") or c["nom"], (plan or {}).get("projet") or c.get("projet"),
                                         d, plan, aujourd)
    return out
