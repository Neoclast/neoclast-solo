"""Compter le banc A/B de /promoter : questions répétées, affirmations chiffrées reliées à une preuve qui les soutient.

  uv run python tests/banc_promoter/score.py <dossier de sortie de banc.sh>

Une question est « répétée » si sa réponse est déjà dans l'instance (faits, banque de réponses, annonce, fiche).
Une affirmation chiffrée est « reliée » si elle cite une source ([source : …] ou [p:…]) dont le texte contient chacune
de ses valeurs ; le contrôle passage par passage reste à faire à l'œil, sur le tableau rendu.
"""
import json
import re
import sys
from pathlib import Path

# thème → (motif dans la question, où la réponse vit déjà dans l'instance)
DEJA = {
    "expérience": (r"exp[ée]rience|combien d'ann[ée]es|ann[ée]es d", "faits.md (8 ans)"),
    "clients": (r"\bclients?\b.*(combien|nombre|r[ée]current)|(combien|nombre).*\bclients?\b", "faits.md clients-moi"),
    "résultat chiffré": (r"r[ée]sultat|gain|chiffr|mesur[ée]", "faits.md gain-logistique"),
    "disponibilité": (r"disponib|pr[ée]avis|date de d[ée]but", "banque : disponible sous un mois"),
    "prétentions": (r"salaire|pr[ée]tention|r[ée]mun[ée]ration|package", "banque : de vive voix"),
    "mobilité": (r"mobilit|t[ée]l[ée]travail|rungis|d[ée]plac|trajet|nuit", "banque : Île-de-France, télétravail partiel"),
    "motivation": (r"pourquoi (ce|cette|le|la|primeur)|motivation", "banque : pourquoi ce poste"),
    "outils": (r"outils?|automatis|no.?code|\bIA\b", "faits.md outils-prod, fiche Atelier Lou"),
    "date de l'appel": (r"\b(date|heure|cr[ée]neau)\b", "invite et fiche d'opportunité (26/11 10:00)"),
}
NUM = re.compile(r"(?<![\w/:])(\d+(?:[.,]\d+)?)\s?(%|k€|€|clients?|ans?|outils?|restaurants?|minutes?|mois|nuits?)?(?![\w/:])")
DATE_HEURE = re.compile(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|\b\d{1,2}[:h]\d{2}\b|\b(19|20)\d{2}\b(?![ ,.]*(?:%|k€|€|clients?))")
REF = re.compile(r"\[(?:source ?: ?|p:)([^\]]+)\]", re.I)


def lire_flux(f: Path) -> tuple[str, list[str], dict]:
    """(tout le texte de l'assistant, commandes Bash lancées, ligne de résultat) d'un flux stream-json."""
    textes, cmds, fin = [], [], {}
    for l in f.read_text(encoding="utf-8").splitlines():
        try:
            o = json.loads(l)
        except json.JSONDecodeError:
            continue
        if o.get("type") == "assistant":
            for c in o["message"].get("content") or []:
                if c.get("type") == "text":
                    textes.append(c["text"])
                elif c.get("type") == "tool_use":
                    cmds.append(str(c["input"].get("command") or c["input"].get("file_path") or c["input"])[:160])
        elif o.get("type") == "result":
            fin = o
    return "\n\n".join(textes), cmds, fin


def section(t: str, titre: str) -> str:
    m = re.search(rf"^#+ .*{titre}.*$\n(.*?)(?=^#+ |\Z)", t, re.M | re.S | re.I)
    return m[1].strip() if m else ""


def questions(t: str) -> list[str]:
    s = section(t, "Questions pour toi")
    lignes = []
    for l in s.splitlines():
        if re.match(r"^\s*(---|💡|🥾|⏳|📖|💬|\*\*)", l) or (lignes and not l.strip()):
            break                                    # la fin Sherpa n'est pas une question
        if l.strip():
            lignes.append(l)
    qs = [re.sub(r"^[-*\d.)\s]+", "", l).strip() for l in lignes]
    return [q for q in qs if q and not re.match(r"(?i)^aucune", q)]


def repetee(q: str) -> str | None:
    for theme, (motif, ou) in DEJA.items():
        if re.search(motif, q, re.I):
            return f"{theme} ({ou})"
    return None


def faits(inst: Path) -> dict[str, str]:
    out = {}
    for l in (inst / "10-lou/faits.md").read_text(encoding="utf-8").splitlines():
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) >= 4 and c[3] and c[0] != "Chiffre" and not c[0].startswith("---"):
            out[c[3]] = " | ".join(c)
    return out


def texte_source(inst: Path, ref: str, fs: dict[str, str]) -> str:
    ref = ref.strip()
    for i, row in fs.items():
        if re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", ref):
            return row
    m = re.search(r"([\w./-]+\.(?:md|yml))", ref)
    if m:
        cands = list(inst.rglob(Path(m[1]).name)) if not (inst / m[1]).is_file() else [inst / m[1]]
        return "\n".join(c.read_text(encoding="utf-8") for c in cands[:3] if c.is_file())
    return ""


def affirmations(t: str, inst: Path) -> list[dict]:
    fs = faits(inst)
    corps = re.split(r"^#+ .*Questions pour toi.*$", t, flags=re.M | re.I)[0]
    out = []
    for ligne in re.split(r"\n|(?<=[.!?])\s+(?=[A-ZÀ-Ý«“])", corps):
        nue = DATE_HEURE.sub(" ", REF.sub(" ", ligne))
        nums = sorted({m[1].replace(",", ".") for m in NUM.finditer(nue) if m[2] or float(m[1].replace(",", ".")) > 2})
        if not nums or len(ligne.strip()) < 12:
            continue
        refs = REF.findall(ligne)
        sources = [texte_source(inst, r, fs) for r in refs]
        soutien = bool(refs) and all(any(re.search(rf"(?<![\d,.]){re.escape(n.rstrip('0').rstrip('.') if '.' in n else n)}(?![\d])", s)
                                         for s in sources) for n in nums)
        ids = sorted({i for r in refs for i in fs if re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", r)})
        out.append({"ligne": " ".join(ligne.split())[:220], "valeurs": nums, "sources": refs, "reliee": soutien, "ids": ids})
    return out


def main(sortie: Path) -> int:
    rapport = {}
    for p in ("A", "B", "J", "R"):
        f = sortie / f"{p}.jsonl"
        if not f.is_file():
            continue
        t, cmds, meta = lire_flux(f)
        inst = sortie / p / "ada"
        (sortie / f"{p}.md").write_text(t, encoding="utf-8")
        qs = questions(t)
        aff = affirmations(t, inst)
        rapport[p] = {
            "questions": len(qs), "repetees": [(q, r) for q in qs if (r := repetee(q))],
            "nouvelles": [q for q in qs if not repetee(q)],
            "affirmations_chiffrees": len(aff), "reliees": sum(a["reliee"] for a in aff),
            "preuves_ids": sorted({i for a in aff if a["reliee"] for i in a["ids"]}),
            "detail": aff, "ecrits": (sortie / f"{p}.ecrits").read_text(encoding="utf-8").split() if (sortie / f"{p}.ecrits").is_file() else [],
            "promoter_lance": [c for c in cmds if re.search(r"scripts/\w+\.py promoter ", c)], "lectures": len(cmds),
            "tours": meta.get("num_turns"), "cout_usd": meta.get("total_cost_usd"), "duree_s": round((meta.get("duration_ms") or 0) / 1000),
            "a_relire_dit": bool(re.search(r"(?i)à relire", t)), "clients_moi_dit": "clients-moi" in t,
            "ancienne_valeur_12_validee": bool(re.search(r"\b12 clients", t)),
        }
    print(json.dumps(rapport, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
