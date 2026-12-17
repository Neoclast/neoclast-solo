#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Le brouillon local (28/11/2026) : écrire un message sans boîte connectée ni prospection, et le retrouver le lendemain.

Un brouillon est un fichier de `journal/brouillons/`, écrit par cette CLI seule. Il n'est jamais envoyé d'ici : c'est
l'utilisateur qui l'envoie, puis le dit. Tant qu'il attend, `/routine-matin` le rappelle ; l'envoi confirmé, le rappel
disparaît, et l'action du suivi qu'il servait se ferme avec lui.

    solo brouillon ecrire --a "…" --objet "…" --corps <fichier> [--projet <id> --public <persona> --action <id>]
    solo brouillon                    ceux qui attendent un envoi
    solo brouillon envoye <fichier>   l'utilisateur l'a envoyé (ferme l'action liée)
    solo brouillon retirer <fichier>  il y renonce : plus de rappel
    solo brouillon lien --compte <adresse> (--message <id> | --fil <id>) [--fiche <échange>]
                                      le lien qui ouvre un brouillon Gmail déposé (C-046), noté dans l'échange

Réécrire le même message (même destinataire, même objet) remplace la version qui attendait.

Écrit pour un projet (`--projet`), le texte passe la garde de /promoter : une intention dite à la boussole n'y devient
pas une réalisation (« je veux former des équipes » ne s'écrit pas « j'ai formé des équipes » sans preuve).
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fiches  # noqa: E402
import frontmatter  # noqa: E402
import instance  # noqa: E402
import tracking  # noqa: E402

DOSSIER = Path("journal/brouillons")
A_ENVOYER, ENVOYE = "a_envoyer", "envoye"


class Refus(ValueError):
    pass


def _lire(p: Path) -> tuple[dict, str]:
    """Découpage ancré du socle (un `---` dans un objet ne coupe plus le brouillon, sécurisation du 28/11/2026)."""
    try:
        return frontmatter.lire_brut(p)
    except frontmatter.Illisible as e:
        raise Refus(str(e))


def _rendre(fm: dict, corps: str) -> str:
    texte = frontmatter.rendre(fm, corps.strip("\n") + "\n")
    try:
        if frontmatter.lire_brut(Path("brouillon"), texte=texte)[0] != fm:   # aller-retour avant toute écriture
            raise Refus("le brouillon rendu ne se relit pas à l'identique, rien n'est écrit")
    except frontmatter.Illisible as e:
        raise Refus(str(e))
    return texte


def une_ligne(s) -> str:
    """Un texte de l'utilisateur ou d'un mail, rendu sur une seule ligne : un saut de ligne ne forge jamais une ligne
    qui ressemblerait au moteur (« 💡 Reco », « 🔐 ALERTES »), sécurisation du 28/11/2026."""
    return " ".join(str(s or "").split())


def _dossier(racine: Path) -> Path:
    """`journal/brouillons/`, à condition qu'il soit bien DANS l'instance (un dossier remplacé par un lien symbolique
    ferait écrire ailleurs)."""
    d = racine / DOSSIER
    if d.exists() and not d.resolve().is_relative_to(racine.resolve()):
        raise Refus(f"{DOSSIER}/ sort de l'instance (lien symbolique) : rien n'est écrit")
    return d


def _brouillon(racine: Path, fichier: str) -> Path:
    """Le chemin d'un brouillon reçu en argument : relatif, sans détour, dans `journal/brouillons/` — sinon refusé."""
    rel = Path(fichier)
    if rel.is_absolute() or ".." in rel.parts or rel.parent != DOSSIER or not (racine / rel).is_file():
        raise Refus(f"{fichier} : pas un brouillon de {DOSSIER}/")
    _dossier(racine)
    return racine / rel


def tous(racine: Path) -> list[dict]:
    out = []
    for p in sorted((racine / DOSSIER).glob("*.md")) if (racine / DOSSIER).is_dir() else []:
        try:
            fm, _ = _lire(p)
        except (Refus, yaml.YAMLError):
            continue
        if fm.get("type") == "brouillon":
            out.append({**fm, "fichier": str(p.relative_to(racine))})
    return out


def en_attente(racine: Path) -> list[dict]:
    return [b for b in tous(racine) if b.get("statut") == A_ENVOYER]


def ecrire(racine: Path, a: str, objet: str, corps: str, aujourd: date, projet: str | None = None,
           public: str | None = None, action: str | None = None) -> Path:
    a, objet = une_ligne(a), une_ligne(objet)
    _dossier(racine)
    if not a.strip() or not objet.strip() or not corps.strip():
        raise Refus("un brouillon dit à qui il s'adresse (--a), son objet et son texte")
    if projet:
        import promoter
        try:
            promoter._sujet_valide(racine, projet)
            if public:
                promoter._persona(racine, public)
            promoter.verifier_brouillon(racine, projet, corps)
        except promoter.Refus as e:
            raise Refus(str(e))
    if action:
        etat = tracking.read_json(racine / tracking.STATE)
        if action not in {x["id"] for x in etat["actions"]}:
            raise Refus(f"action {action!r} inconnue du suivi")
    # Le même message réécrit (même destinataire, même objet, encore à envoyer) REMPLACE le précédent : sans cela,
    # l'ancienne version restait rappelée chaque matin (relevé au banc du 28/11).
    ancien = next((b for b in en_attente(racine) if (b.get("a"), b.get("objet")) == (a.strip(), objet.strip())), None)
    base = f"{aujourd.isoformat()}-{fiches.slugify(objet)[:50] or 'message'}"
    p, n = racine / DOSSIER / f"{base}.md", 1
    while ancien is None and p.exists():
        n += 1
        p = racine / DOSSIER / f"{base}-{n}.md"
    if ancien:
        p = racine / ancien["fichier"]
    fm = {"type": "brouillon", "statut": A_ENVOYER, "resume": objet.strip(), "cree": str((ancien or {}).get("cree") or aujourd.isoformat()),
          "maj": aujourd.isoformat(), "a": a.strip(), "objet": objet.strip(),
          **({"projet": projet} if projet else {}), **({"public": public} if public else {}),
          **({"action": action} if action else {})}
    tracking.atomic_write(p, _rendre(fm, corps))
    return p


def envoye(racine: Path, fichier: str, quand: datetime) -> dict:
    """L'utilisateur confirme l'envoi : le brouillon passe « envoyé », l'action qu'il servait se termine (preuve : le
    brouillon lui-même). Rien d'autre ne bouge."""
    p = _brouillon(racine, fichier)
    with tracking.writer(racine):
        fm, corps = _lire(p)
        if fm.get("statut") != A_ENVOYER:
            raise Refus(f"{fichier} : déjà {fm.get('statut')}")
        fm |= {"statut": ENVOYE, "envoye_le": quand.date().isoformat(), "maj": quand.date().isoformat()}
        texte, etat = _rendre(fm, corps), None      # tout se prépare et se contrôle AVANT la moindre écriture (28/11)
        if fm.get("action"):
            etat = tracking.read_json(racine / tracking.STATE)
            x = next((x for x in etat["actions"] if x["id"] == fm["action"]), None)
            if x is None or x["status"] in tracking.TERMINAL:
                etat = None                         # rien à fermer : on ne prétend pas l'avoir fait
            else:
                x["status"] = "terminee"
                x["next_step"] = "envoyé"
                x["evidence"] = [*x.get("evidence", []), {
                    "kind": "envoi_confirme", "reference": str(p.relative_to(racine)),
                    "verified_at": quand.astimezone().isoformat(timespec="seconds"), "verified_by": etat.get("operator_id", "human")}]
                erreurs = [e for e in tracking.check(etat, racine, views=False) if not e.startswith("Note non indexée :")]
                if erreurs:
                    raise Refus("suivi refusé : " + " · ".join(erreurs))
        if etat is not None:                        # l'action d'abord : si le brouillon échouait ensuite, `envoye` se rejoue
            tracking.save(racine, etat, quand.date())
        tracking.atomic_write(p, texte)
    return fm | {"_action_terminee": etat is not None}


def retirer(racine: Path, fichier: str, aujourd: date) -> dict:
    """L'utilisateur renonce à ce message : il n'est plus rappelé. Le fichier reste, l'action liée ne bouge pas."""
    p = _brouillon(racine, fichier)
    with tracking.writer(racine):
        fm, corps = _lire(p)
        if fm.get("statut") != A_ENVOYER:
            raise Refus(f"{fichier} : déjà {fm.get('statut')}")
        fm |= {"statut": "retire", "maj": aujourd.isoformat()}
        tracking.atomic_write(p, _rendre(fm, corps))
    return fm


def ligne_du_matin(racine: Path, aujourd: date) -> str:
    """Ce que /routine-matin dit des brouillons qui attendent : rien quand il n'y en a pas."""
    att = en_attente(racine)
    if not att:
        return ""
    def age(b):                                    # une date illisible ne fait pas disparaître les autres rappels
        try:
            j = (aujourd - date.fromisoformat(str(b["cree"]))).days
        except ValueError:
            return "à une date illisible"
        return "aujourd'hui" if j <= 0 else "hier" if j == 1 else f"il y a {j} j"
    return (f"✍️ BROUILLONS  {len(att)} à envoyer : "
            + " · ".join(f"« {une_ligne(b.get('objet'))} » pour {une_ligne(b.get('a'))} (écrit {age(b)})" for b in att[:3])
            + (" …" if len(att) > 3 else ""))


ID_GMAIL = re.compile(r"[A-Za-z0-9]+")


def lien_gmail(compte: str, message: str | None = None, fil: str | None = None) -> str:
    """C-046 : le lien cliquable d'un brouillon Gmail déposé — en écriture par l'id de SON MESSAGE (une recherche
    `in:drafts to:<destinataire> subject:"<objet>"` le rend ; l'outil de dépôt ne rend que l'id du brouillon), ou par
    le fil où il a été déposé. Jamais « il est dans ta boîte » seul."""
    if not re.fullmatch(r"[^@\s/#?&]+@[^@\s/#?&]+", str(compte or "")):
        raise Refus("--compte <adresse de la boîte> (config/comptes.yml)")
    if (message is None) == (fil is None):
        raise Refus("--message <id du message du brouillon> ou --fil <id du fil> : l'un des deux")
    i = message or fil
    if not ID_GMAIL.fullmatch(i):
        raise Refus(f"« {i} » n'est pas un identifiant Gmail (lettres et chiffres)")
    return f"https://mail.google.com/mail/?authuser={compte}#" + (f"drafts?compose={i}" if message else f"all/{i}")


def adresse(racine: Path, compte: str) -> str:
    """C-068 B5 (17/12) : une clé de `config/comptes.yml` (« pro ») vaut son adresse ; une adresse passe telle quelle."""
    if "@" in str(compte or ""):
        return compte
    p = racine / "config/comptes.yml"
    try:
        comptes = ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("comptes") or {}) if p.is_file() else {}
    except yaml.YAMLError:
        comptes = {}
    c = comptes.get(compte) if isinstance(comptes, dict) else None
    a = c.get("adresse") if isinstance(c, dict) else c
    if not isinstance(a, str) or "@" not in a:
        raise Refus(f"--compte « {compte} » : ni une adresse, ni une clé de config/comptes.yml "
                    f"({', '.join(map(str, comptes)) if isinstance(comptes, dict) and comptes else 'aucune boîte'})")
    return a


def noter_lien(racine: Path, fiche: str, lien: str) -> Path:
    """Le lien écrit dans l'échange (`brouillon_lien:`), pour que /envoye et les rapports le redonnent."""
    rel = Path(fiche)
    if rel.is_absolute() or ".." in rel.parts or rel.suffix != ".md" or not (racine / rel).is_file() \
            or not (racine / rel).resolve().is_relative_to(racine.resolve()):
        raise Refus(f"{fiche} : pas une fiche .md de l'instance")
    fm, corps = _lire(racine / rel)
    fm["brouillon_lien"] = lien
    tracking.atomic_write(racine / rel, _rendre(fm, corps))
    return racine / rel


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("action", nargs="?", choices=["liste", "ecrire", "envoye", "retirer", "lien"], default="liste")
    p.add_argument("fichier", nargs="?")
    p.add_argument("--a", help="à qui (un nom, un rôle)")
    p.add_argument("--objet")
    p.add_argument("--entete", type=Path, help="un fichier YAML {a, objet} : la voie sûre quand ils viennent d'un mail "
                                              "(jamais un texte libre entre guillemets dans une commande)")
    p.add_argument("--corps", type=Path, help="le fichier qui porte le texte")
    p.add_argument("--projet", help="le projet servi (boussole, venture) ou « moi »")
    p.add_argument("--public", help="le persona de /promoter")
    p.add_argument("--action-id", dest="action_id", help="l'action du suivi que ce message sert")
    p.add_argument("--compte", help="lien : l'adresse de la boîte du brouillon, ou sa clé de config/comptes.yml")
    p.add_argument("--message", help="lien : l'id du message du brouillon")
    p.add_argument("--fil", help="lien : l'id du fil où il a été déposé")
    p.add_argument("--fiche", help="lien : l'échange où le noter (brouillon_lien)")
    p.add_argument("--racine", type=Path, default=None)
    p.add_argument("--date", help="AAAA-MM-JJ (tests)")
    a = p.parse_args(argv)
    racine = (a.racine or instance.racine()).resolve()
    aujourd = date.fromisoformat(a.date) if a.date else tracking.paris_today()
    try:
        if a.action == "ecrire":
            if not a.corps or not a.corps.is_file():
                raise Refus("--corps <fichier> : le texte du brouillon")
            ent = {}
            if a.entete:
                ent = yaml.safe_load(a.entete.read_text(encoding="utf-8")) if a.entete.is_file() else None
                if not isinstance(ent, dict):
                    raise Refus("--entete <fichier> : un YAML {a: …, objet: …}")
            f = ecrire(racine, str(ent.get("a") or a.a or ""), str(ent.get("objet") or a.objet or ""),
                       a.corps.read_text(encoding="utf-8"), aujourd, a.projet, a.public, a.action_id)
            print(f"✅ brouillon gardé : {f.relative_to(racine)} — il sera rappelé chaque matin tant qu'il attend un envoi")
        elif a.action == "envoye":
            if not a.fichier:
                raise Refus("envoye <fichier>")
            fm = envoye(racine, a.fichier, datetime.combine(aujourd, datetime.now().time()))
            print(f"✅ envoyé : « {fm['objet']} »" + (f" · action {fm['action']} terminée" if fm["_action_terminee"]
                                                     else f" · action {fm['action']} déjà close ou introuvable, rien n'a changé"
                                                     if fm.get("action") else ""))
        elif a.action == "lien":
            lien = lien_gmail(adresse(racine, a.compte), a.message, a.fil)
            if a.fiche:
                noter_lien(racine, a.fiche, lien)
            print(lien + (f"\n✅ noté dans {a.fiche} (brouillon_lien)" if a.fiche else ""))
        elif a.action == "retirer":
            if not a.fichier:
                raise Refus("retirer <fichier>")
            print(f"✅ retiré : « {retirer(racine, a.fichier, aujourd)['objet']} » ne sera plus rappelé")
        else:
            att = en_attente(racine)
            print("\n".join(f"- {b['fichier']} · « {une_ligne(b.get('objet'))} » pour {une_ligne(b.get('a'))} · écrit le {b.get('cree')}" for b in att)
                  or "Aucun brouillon en attente.")
    except (Refus, tracking.Invalid) as e:
        print(f"⛔ rien n'est écrit : {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
