"""Le plafond des commandes de solo (10/12/2026, consolidation avant la V1 publique, « go reco » de Brieg).

Une commande publiée est une promesse : la retirer après la sortie casse l'assistant de ses utilisateurs ; en ajouter
une ne casse rien, mais grossit le menu qu'un inconnu découvre. Ce test garde donc :

1. chaque fichier de `.claude/commands/` est déclaré (un module, `moteur` ou le socle commun), et chaque déclaration a
   son fichier ;
2. les comptes ne dépassent pas les clés `plafond:` de `modules.yml` (commandes des modules, ce qu'on voit à
   l'installation, skills de l'installation, modules) ; monter un plafond se fait dans un commit à part, avec sa raison ;
3. la liste des 27 noms de la V1 est figée ICI : un nom hors de cette liste doit être la VALEUR d'une ligne de
   `remplace:` (ancien nom → nouveau) dont l'ancien nom est un nom de la V1 disparu du moteur. Monter le plafond ne
   suffit donc pas à faire passer une commande nouvelle : elle doit dire ce qu'elle remplace ;
4. la table `remplace:` : un ancien nom ne revient jamais au moteur, un nouveau nom existe.

Témoins négatifs : une 28ᵉ commande sans `remplace` échoue (même plafond monté) ; une commande qui « remplace » un nom
encore présent échoue ; un ancien nom revenu au moteur échoue ; un fichier non déclaré échoue.
Lecture par `os.listdir` / `os.path.lexists` : dans l'atelier, `problem.md` et `contribute.md` sont des liens vers le
socle absent ; ils comptent quand même.
"""
import copy
import os
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOCLE = {"problem", "contribute"}          # posées dans chaque instance par `init` (COMMANDES_SOCLE), liens vers le socle

# Les 27 commandes de modules promises par la V1 (10/12/2026). Ne se modifie qu'avec une décision écrite au chantier.
V1 = frozenset({
    "routine-matin", "routine-soir", "hebdo", "interview", "boussole", "update-assistant",       # core
    "opportunite", "create-opportunities", "relance", "envoye", "rdv",                          # pipeline (relance, envoye :
    "jobs", "entretien",                                                                        # messages, et jobs rejoint pipeline, 19/12)
    "editorial", "promoter", "presse", "aligner", "veille", "inbox", "experts", "formation",
    "objectif", "outils", "video", "business-plan", "transmettre", "clean-ordinateur",
})


def table() -> dict:
    return yaml.safe_load((ROOT / "modules.yml").read_text(encoding="utf-8"))


def fichiers(dossier: Path = ROOT / ".claude/commands") -> set[str]:
    return {n[:-3] for n in os.listdir(dossier) if n.endswith(".md") and os.path.lexists(dossier / n)}


def des_modules(t: dict) -> list[str]:
    return [c for d in t["modules"].values() for c in d.get("commandes") or []]


def des_skills(t: dict) -> list[str]:
    return [k for d in t["modules"].values() for k in d.get("skills") or []]


def comptes(t: dict) -> dict:
    toujours = [d for d in t["modules"].values() if d.get("toujours")]
    return {"commandes": len(des_modules(t)),
            "installation": sum(len(d.get("commandes") or []) for d in toujours) + len(SOCLE),
            "skills_installation": sum(len(d.get("skills") or []) for d in toujours),
            "modules": len(t["modules"])}


def origine(nom: str, remplace: dict) -> str | None:
    """Le nom de la V1 dont `nom` a pris la place, en remontant la table (ancien → nouveau) ; None sinon."""
    vus = set()
    while nom not in V1:
        anciens = [a for a, n in remplace.items() if n.split()[0] == nom and a not in vus]
        if not anciens:
            return None
        nom = next((a for a in anciens if a in V1), anciens[0])   # 21/12 : plusieurs anciens noms mènent au même nouveau
        vus.add(nom)
    return nom


def ecarts(t: dict, presents: set[str]) -> list[str]:
    out = []
    mods = des_modules(t)
    moteur = list((t.get("moteur") or {}).get("commandes") or [])
    declares = set(mods) | set(moteur) | SOCLE
    out += [f"fichier non déclaré : {c}.md" for c in sorted(presents - declares)]
    out += [f"déclarée sans fichier : {c}" for c in sorted(declares - presents)]
    out += [f"déclarée deux fois : {c}" for c in sorted({c for c in mods if mods.count(c) > 1})]
    plafond = t.get("plafond") or {}
    for cle, n in comptes(t).items():
        if cle not in plafond:
            out.append(f"plafond `{cle}` absent de modules.yml")
        elif n > plafond[cle]:
            out.append(f"plafond `{cle}` dépassé : {n} > {plafond[cle]}")
    remplace = {str(a): str(n) for a, n in (t.get("remplace") or {}).items()}
    for ancien, nouveau in remplace.items():
        if ancien in presents:
            out.append(f"remplace : « {ancien} » est encore au moteur")
        if nouveau.split()[0] not in presents | set(des_skills(t)) and nouveau.split()[0] not in remplace:   # 21/12 : ou un skill natif
            out.append(f"remplace : « {nouveau} » (pour {ancien}) n'existe pas")
    for c in sorted(set(mods) - V1):
        o = origine(c, remplace)
        if o is None:
            out.append(f"« {c} » n'est pas une commande de la V1 et ne dit pas ce qu'elle remplace (`remplace:`)")
        elif o in presents:
            out.append(f"« {c} » remplace « {o} », qui est encore au moteur")
    return out


class Plafond(unittest.TestCase):
    def test_le_moteur_tient_son_plafond(self):
        self.assertEqual(ecarts(table(), fichiers()), [])

    def test_les_comptes_de_la_v1(self):
        t = table()
        self.assertEqual(comptes(t), {"commandes": 16, "installation": 11, "skills_installation": 12, "modules": 18})   # 21/12, le menu plié
        remplace = {str(a): str(n) for a, n in t["remplace"].items()}       # 21/12 : un nom d'aujourd'hui vaut par celui de la V1 qu'il remplace
        # 21/12 : une commande de la V1 vit encore, sous son nom, un nouveau nom, ou comme skill natif — aucune n'a disparu
        # sauf `jobs`, rentrée dans `opportunity` (la porte unique, décision du 21/12, tri § 25) : sa passe est une page du skill
        # puis `create-opportunities` (page `organismes` du même skill) et `entretien` (page du skill `rendez-vous`), tri § 36
        self.assertEqual({origine(c, remplace) for c in [*des_modules(t), *des_skills(t)]} - {None},
                         V1 - {"jobs", "create-opportunities", "entretien"})
        self.assertEqual(remplace["jobs"], "opportunity")
        self.assertEqual((remplace["create-opportunities"], remplace["entretien"]), ("opportunity organismes", "rendez-vous entretien"))
        self.assertEqual({origine(k, remplace) for k in des_skills(t)} - {None}
                         - {origine(c, remplace) for c in des_modules(t)},              # `press` : commande ET skill
                         {"interview", "transmettre", "envoye", "relance", "promoter", "inbox", "outils", "rdv"})
        self.assertEqual(len(V1), 27)

    def test_la_table_remplace_dit_les_noms_retires(self):
        r = table()["remplace"]
        for ancien, nouveau in {"courrier": "inbox tout", "clean-bureau": "clean-computer",   # la porte exacte, mode compris
                                "scan": "clean-computer scan", "merci-rdv": "rendez-vous next", "rdv": "rendez-vous", "medias": "press media",
                                "veille": "digest", "presse": "press", "clean-ordinateur": "clean-computer",
                                "retours": "editorial retour", "infra": "outillage compte", "routine": "morning-routine",
                                "postuler": "opportunity", "emails-perso": "inbox --compte perso",
                                "matin": "morning-routine", "soir": "evening-routine",
                                "routine-matin": "morning-routine", "routine-soir": "evening-routine", "hebdo": "weekly-routine",   # 21/12 : les deux langues
                                "boussole": "focus-board", "objectif": "okr", "formation": "training", "aligner": "align",
                                "opportunite": "opportunity", "jobs": "opportunity", "relance": "follow-up", "envoye": "sent", "promoter": "pitch",
                                "transmettre": "handoff", "outils": "outillage", "inbox": "inbox", "interview": "interview"}.items():   # → skills
            with self.subTest(ancien=ancien):
                self.assertEqual(r.get(ancien), nouveau)

    def test_video_reste_au_moteur_mais_pas_publiee_en_v1(self):
        v = table()["modules"]["video"]
        self.assertEqual(v.get("commandes"), ["video"])                    # la plus réversible : un drapeau, pas un retrait
        self.assertIs(v.get("publie"), False)


class Temoins(unittest.TestCase):
    """Chaque garde rougit sur son cas : le test ne passe pas parce qu'il ne regarde rien."""

    def setUp(self):
        self.t, self.f = copy.deepcopy(table()), set(fichiers())

    def test_une_28e_commande_sans_remplace_echoue(self):
        self.t["modules"]["core"]["commandes"].append("nouvelle")
        self.f.add("nouvelle")
        e = ecarts(self.t, self.f)
        self.assertIn("« nouvelle » n'est pas une commande de la V1 et ne dit pas ce qu'elle remplace (`remplace:`)", e)
        self.assertIn("plafond `commandes` dépassé : 17 > 16", e)

    def test_monter_le_plafond_ne_suffit_pas(self):
        self.t["modules"]["core"]["commandes"].append("nouvelle")
        self.f.add("nouvelle")
        self.t["plafond"]["commandes"] = 21
        self.t["plafond"]["installation"] = 15
        self.assertEqual(ecarts(self.t, self.f),
                         ["« nouvelle » n'est pas une commande de la V1 et ne dit pas ce qu'elle remplace (`remplace:`)"])

    def test_remplacer_un_nom_encore_present_echoue(self):
        self.t["modules"]["core"]["commandes"].append("nouvelle")
        self.f.add("nouvelle")
        self.t["remplace"]["update-assistant"] = "nouvelle"
        e = ecarts(self.t, self.f)
        self.assertIn("remplace : « update-assistant » est encore au moteur", e)
        self.assertIn("« nouvelle » remplace « update-assistant », qui est encore au moteur", e)

    def test_un_renommage_dit_passe(self):
        mods = self.t["modules"]["core"]["commandes"]
        mods[mods.index("update-assistant")] = "semaine"
        self.f = (self.f - {"update-assistant"}) | {"semaine"}
        self.t["remplace"]["update-assistant"] = "semaine bilan"                   # avec son mode : le premier mot compte
        self.assertEqual(ecarts(self.t, self.f), [])                     # témoin positif : le compte net reste égal

    def test_un_ancien_nom_revenu_echoue(self):
        self.f.add("courrier")
        self.assertIn("remplace : « courrier » est encore au moteur", ecarts(self.t, self.f))

    def test_un_fichier_non_declare_echoue(self):
        self.f.add("orpheline")
        self.assertIn("fichier non déclaré : orpheline.md", ecarts(self.t, self.f))

    def test_un_plafond_absent_echoue(self):
        del self.t["plafond"]["modules"]
        self.assertIn("plafond `modules` absent de modules.yml", ecarts(self.t, self.f))


if __name__ == "__main__":
    unittest.main()
