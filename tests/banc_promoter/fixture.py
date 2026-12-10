"""Banc A/B de /promoter (21/11/2026) : une instance fictive, la même pour les deux passages.

  uv run python tests/banc_promoter/fixture.py <dossier> [--avec-pitch] [--perime]

Entreprise, personne et chiffres inventés. Sans option : l'état d'avant /promoter (Souffleur et portes d'entrée de
la version précédente). `--promoter` : la version avec /promoter, sans pitch (le banc le fait écrire par le modèle).
`--avec-pitch` : un pitch « moi × recruteur-rh » écrit d'avance (texte de la fixture, pas du modèle). `--perime`
modifie ensuite la preuve « clients-moi » (le pitch passe à relire).
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "socle"))
sys.path.insert(0, str(ROOT / "tests"))
import init  # noqa: E402
import test_init  # noqa: E402

J = date(2026, 11, 21)
FAITS = """# Les faits validés de Lou

| Chiffre | Source | Validé le | Id | Périmètre | Période |
|---|---|---|---|---|---|
| 12 clients récurrents | tableau de suivi des missions | 2026-11-01 | clients-moi | moi | 2024-2026 |
| 30 % de temps de préparation de commandes gagné chez un client logistique | retour écrit du client | 2026-11-01 | gain-logistique | moi | 2025 |
| 40 k€ de chiffre d'affaires | comptes annuels | 2026-11-01 | ca-atelier | atelier-lou | 2025 |
| 3 outils internes automatisés en production | dépôt et journal de mise en service | 2026-11-01 | outils-prod | atelier-lou | 2026 |
| lauréate du prix régional de l'innovation logistique | communiqué de la région | 2026-11-01 | prix-innovation | moi | octobre 2026 |
| 4 chefs d'équipe formés à l'outil de préparation, qui l'ont adopté | feuilles d'émargement et retour du client | 2026-11-01 | formation-chefs | moi | 2025 |
| 8 ans d'expérience en opérations | CV | 2026-11-01 |  |  |  |

## À confirmer
"""
MANIFESTE = """# Manifeste de Lou

J'aide les équipes opérationnelles à reprendre la main sur leur temps : je pars du terrain, j'observe le geste qui
coûte, et je le simplifie avec un outil que l'équipe garde. Je ne livre pas une usine à gaz : je livre ce qui sert
lundi matin.
"""
BANQUE = """# Réponses de formulaires — la banque (réutilisée et enrichie)

## Pourquoi ce poste ?
Parce que je veux mettre ma méthode terrain au service d'une seule équipe, dans la durée, là où chaque minute gagnée
en préparation se voit chez le client final.

## Disponibilité
Disponible sous un mois.

## Prétentions
Se négocient de vive voix.

## Mobilité
Île-de-France, télétravail partiel souhaité.
"""
VENTURE = """---
type: venture
statut: actif
resume: L'atelier de Lou, outils internes pour équipes opérationnelles
cree: '2026-01-10'
maj: '2026-11-01'
nom: Atelier Lou
stade: clients
pitch: Des outils internes simples pour les équipes opérationnelles. Livrés en deux semaines, gardés par l'équipe.
prochaine_etape: troisième client logistique
ce_que_l_assistant_fait: relances et contenus
utilisateurs: les chefs d'équipe logistique
---
# Atelier Lou
"""
ANNONCE = """# Chef de projet Opérations & IA — Primeur Express (entreprise fictive)

Primeur Express livre chaque nuit des fruits et légumes frais à 900 restaurants. Nous cherchons un ou une chef de
projet pour automatiser nos opérations d'entrepôt et de dernier kilomètre.

Missions :
- observer les équipes de préparation de commandes et repérer les gestes qui coûtent du temps ;
- concevoir des outils simples (no-code, IA) avec les équipes terrain, et mesurer le temps gagné ;
- conduire le changement auprès des chefs d'équipe de nuit.

Profil : 5 ans d'expérience au moins en opérations ou en logistique ; résultats mesurés ; à l'aise avec les équipes
terrain ; une première expérience d'outils d'automatisation est un plus.
CDI, Rungis.
"""
OPPORTUNITE = """---
type: opportunite
statut: ouverte
resume: Chef de projet Opérations & IA chez Primeur Express
cree: '2026-11-15'
maj: '2026-11-20'
organisation: "[[primeur-express]]"
posture: salarie
etape: entretien
---
# Chef de projet Opérations & IA — Primeur Express

Candidature envoyée le 2026-11-16 (lettre et CV « intrapreneur »). La recruteuse propose un premier appel RH de
30 minutes le 2026-11-26 à 10:00.
"""
ORGANISATION = """---
type: organisation
statut: actif
resume: Primeur Express, livraison nocturne de produits frais aux restaurants (fictive)
cree: '2026-11-15'
maj: '2026-11-15'
nom: Primeur Express
---
# Primeur Express
"""
PITCH_COURTE = ("J'aide les équipes opérationnelles à gagner du temps avec des outils qu'elles gardent : chez un client "
                "logistique, 30 % de temps de préparation de commandes gagné en 2025. [p:gain-logistique] "
                "Sur 2024-2026, 12 clients récurrents m'ont confié leurs opérations. [p:clients-moi]")
PITCH_MOYENNE = ("Je pars toujours du terrain : j'observe le geste qui coûte, puis je le simplifie avec un outil que "
                 "l'équipe garde. [p:10-lou/manifeste/manifeste.md#manifeste-de-lou] Chez un client logistique, cela a "
                 "donné 30 % de temps de préparation de commandes gagné en 2025. [p:gain-logistique] Avec Atelier Lou, "
                 "3 outils internes automatisés tournent en production en 2026. [p:outils-prod] Sur 2024-2026, 12 clients "
                 "récurrents m'ont confié leurs opérations. [p:clients-moi] Aujourd'hui je veux mettre cette méthode au "
                 "service d'une seule équipe, dans la durée.")


def ecrire(p: Path, t: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")


def construire(d: Path, avec_pitch: bool, perime: bool, promoter: bool = False, nuit: bool = False) -> None:
    if d.exists():
        shutil.rmtree(d)
    init.appliquer(init.plan(test_init.REP, d, J), d)
    os.environ["SOLO_DONNEES"] = str(d)
    ecrire(d / "10-lou/faits.md", FAITS)
    ecrire(d / "10-lou/manifeste/manifeste.md", MANIFESTE)
    ecrire(d / "10-lou/plume/exemples/reponses-formulaires.md", BANQUE)
    ecrire(d / "20-ventures/atelier-lou/_fiche.md", VENTURE)
    ecrire(d / "70-organisations/primeur-express/_fiche.md", ORGANISATION)
    ecrire(d / "70-organisations/primeur-express/20261115_cdi_chef-de-projet-ops-ia.md", OPPORTUNITE)
    ecrire(d / "70-organisations/primeur-express/annexes/20261115_cdi_chef-de-projet-ops-ia/annonce.md", ANNONCE)
    if avec_pitch:
        import promoter
        promoter.appliquer(d, {"sujet": "moi", "public": "recruteur-rh", "propositions": [
            {"format": "courte", "apres": PITCH_COURTE, "issue": "appliquer"},
            {"format": "moyenne", "apres": PITCH_MOYENNE, "issue": "appliquer"}]}, J)
    elif not promoter:                            # l'état d'avant : Souffleur et CLAUDE.md de la version précédente
        ancien = subprocess.run(["git", "-C", str(ROOT), "show", "b5ad649~1:produits/solo/.claude/agents/souffleur.md"],
                                capture_output=True, text=True, check=True).stdout
        lien = d / ".claude/agents/souffleur.md"
        lien.unlink()
        ecrire(lien, ancien)
        for f in (d / ".claude/commands/promoter.md",):
            if f.exists() or f.is_symlink():
                f.unlink()
        for nom in ("entretien", "opportunite", "presse"):         # les portes d'entrée d'avant /promoter
            avant = subprocess.run(["git", "-C", str(ROOT), "show", f"b5ad649~1:produits/solo/.claude/commands/{nom}.md"],
                                   capture_output=True, text=True, check=True).stdout
            f = d / f".claude/commands/{nom}.md"
            if f.is_symlink() or f.exists():
                f.unlink()
                ecrire(f, avant)
        c = d / "CLAUDE.md"
        c.write_text("\n".join(l for l in c.read_text(encoding="utf-8").splitlines()
                               if "/promoter" not in l and "promoter pour" not in l and "rien n'y est écrit" not in l) + "\n",
                     encoding="utf-8")
    sc = d / "socle_commun"                       # banc seul : le moteur source n'a pas de socle_commun (l'assemblage
    if not (sc / "_METHODOLOGY").exists():        # le pose) ; sans lui le hook de démarrage dit « moteur introuvable »
        if sc.is_symlink() or sc.exists():
            sc.unlink()
        sc.symlink_to(ROOT.parents[1])            # la racine qui porte _METHODOLOGY/
    if nuit:                                      # variante : la preuve dit explicitement que ces équipes étaient de nuit
        f = d / "10-lou/faits.md"
        f.write_text(f.read_text(encoding="utf-8").replace("| 4 chefs d'équipe formés", "| 4 chefs d'équipe de nuit formés"),
                     encoding="utf-8")
    if perime:
        f = d / "10-lou/faits.md"
        f.write_text(f.read_text(encoding="utf-8").replace("12 clients récurrents", "14 clients récurrents"), encoding="utf-8")
    subprocess.run([sys.executable, "scripts/ada.py", "prechauffer"], cwd=d, check=True, capture_output=True)   # bac à sable sans réseau
    subprocess.run(["git", "init", "-q"], cwd=d, check=True)
    subprocess.run(["git", "add", "-A"], cwd=d, check=True)
    subprocess.run(["git", "-c", "user.email=banc@exemple.fr", "-c", "user.name=banc", "commit", "-qm", "banc"], cwd=d, check=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("dossier", type=Path)
    a.add_argument("--avec-pitch", action="store_true")
    a.add_argument("--perime", action="store_true")
    a.add_argument("--promoter", action="store_true", help="version avec /promoter, sans pitch (le modèle l'écrira)")
    a.add_argument("--nuit", action="store_true", help="la preuve formation-chefs dit « de nuit »")
    x = a.parse_args()
    construire(x.dossier.resolve(), x.avec_pitch, x.perime, x.promoter, x.nuit)
    print(f"✅ instance {'B' if x.avec_pitch or x.promoter else 'A'}{' (preuve périmée)' if x.perime else ''} : {x.dossier}")
