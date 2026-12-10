"""La lecture d'une ligne de commande par le verrou du privé (découpé de `verrou_prive.py`, S53, 01/12/2026) : des
mots qui savent ce qui était cité, les heredocs, les expansions vues hors des apostrophes, les accolades développées.
Python 3.9, sans dépendance. Tout ce qui ne se lit pas lève `Refus` : le verrou refuse alors (fail-closed, S26)."""
import os
import re
import unicodedata
from pathlib import Path

SANS_EFFET = {"sudo", "env", "command", "exec", "nohup", "time", "nice", "caffeinate"}
SEPARATEURS = {";", "&&", "||", "|", "&", "(", ")", "\n", "|&", ";;"}
PLAFOND_ACCOLADES = 256


class Refus(Exception):
    pass


def _n(texte):
    return unicodedata.normalize("NFC", str(texte))


def _cf(texte):
    return _n(texte).casefold()


# ── découpe : des mots qui savent ce qui était cité ──

class Mot:
    __slots__ = ("texte", "meta", "brut")

    def __init__(self):
        self.texte, self.meta, self.brut = "", False, ""   # meta : un glob ou une accolade NON cité


DEBUT_CITE = re.compile(r"\$\(\s*cat\s+<<(-?)\s*(['\"])([A-Za-z_]\w*)\2[ \t]*\n")


def _litteral(corps):
    """Le corps, échappé pour un contexte entre guillemets : `$`, accent grave, `\\` et `"` y restent du texte."""
    return re.sub(r'([$`"\\])', r"\\\1", corps)


def heredocs_cites(c):
    """`$(cat <<'EOF' … EOF)` (le message de commit habituel) réécrit en texte, comme le shell le lit : le heredoc se
    ferme à la PREMIÈRE ligne égale au délimiteur, et seule une `)` peut suivre — sinon rien n'est réécrit et le `$(`
    reste une expansion refusée (contre-épreuve de Rex : un second `EOF` cachait une commande exécutée)."""
    out, i = [], 0
    while True:
        m = DEBUT_CITE.search(c, i)
        if not m:
            return "".join(out) + c[i:]
        tirets, delim, j, corps = m.group(1), m.group(3), m.end(), []
        ferme = None
        while j < len(c):
            k = c.find("\n", j)
            ligne = c[j:] if k < 0 else c[j:k]
            fin = len(c) if k < 0 else k + 1
            if (ligne.lstrip("\t") if tirets else ligne) == delim:
                ferme = fin
                break
            corps.append(ligne)
            j = fin
        suite = re.match(r"[ \t\n]*\)", c[ferme:]) if ferme is not None else None
        if not suite:
            out.append(c[i:m.end()])
            i = m.end()
            continue
        out.append(c[i:m.start()] + _litteral("\n".join(corps)))
        i = ferme + suite.end()


def decouper(commande):
    """(mots et séparateurs, corps des heredocs, expansions vues hors des apostrophes). Lève Refus sur ce qu'on ne
    sait pas lire. Un heredoc à délimiteur cité est du texte ; non cité, son corps se développe (expansions)."""
    c = heredocs_cites(commande)       # `git commit -m "$(cat <<'EOF' …)"` : un texte, pas une expansion
    i, nmax = 0, len(c)
    out, expansions, heredocs, en_attente = [], [], [], []
    mot = None

    def fin_mot():
        nonlocal mot
        if mot is not None:
            out.append(mot)
        mot = None

    while i < nmax:
        ch = c[i]
        if ch == "\n" and en_attente:
            fin_mot()
            out.append("\n")
            i += 1
            for delim, cite in en_attente:
                corps = []
                while i < nmax:
                    j = c.find("\n", i)
                    ligne = c[i:] if j < 0 else c[i:j]
                    i = nmax if j < 0 else j + 1
                    if ligne.strip("\t") == delim:
                        break
                    corps.append(ligne)
                texte = "\n".join(corps)
                heredocs.append(texte)
                if not cite:
                    expansions += _expansions_doubles(texte)
            en_attente = []
            continue
        if ch in " \t":
            fin_mot()
            i += 1
            continue
        if ch in "(<" and mot is not None:
            raise Refus(f"« {mot.brut}{ch}… » : une parenthèse ou un chevron collé à un mot est un motif sous zsh")
        if ch in ";&|()\n<>":
            fin_mot()
            for op in ("<<<", "&>>", "<<-", "<<", ">>", ">|", "<>", "&>", ">&", "<&", "&&", "||", "|&", ";;"):
                if c.startswith(op, i):
                    break
            else:
                op = ch
            longueur = len(op)
            if (op in (">", ">>", "<", ">&", "<&") and out and isinstance(out[-1], Mot) and out[-1].brut.isdigit()
                    and i and c[i - 1] not in " \t"):
                op = out.pop().texte + op                                                # 2> fichier, collé
            i += longueur
            if op in ("<<", "<<-"):
                while i < nmax and c[i] in " \t":
                    i += 1
                m = re.match(r"""(['"]?)\\?([A-Za-z_][\w-]*)\1""", c[i:])
                if not m:
                    raise Refus("heredoc illisible")
                en_attente.append((m.group(2), bool(m.group(1)) or c[i] == "\\"))
                i += m.end()
                out.append("<<")
                continue
            out.append(op)
            continue
        if mot is None:
            mot = Mot()
        if ch == "'":
            j = c.find("'", i + 1)
            if j < 0:
                raise Refus("apostrophe non fermée")
            mot.texte += c[i + 1:j]
            mot.brut += c[i:j + 1]
            i = j + 1
            continue
        if ch == '"':
            j = i + 1
            while j < nmax and c[j] != '"':
                j += 2 if c[j] == "\\" else 1
            if j >= nmax:
                raise Refus("guillemet non fermé")
            dedans = c[i + 1:j]
            expansions += _expansions_doubles(dedans)
            mot.texte += re.sub(r'\\(["\\$`])', r"\1", dedans.replace("\\\n", ""))
            mot.brut += c[i:j + 1]
            i = j + 1
            continue
        if ch == "\\" and c[i + 1:i + 2] == "\n":             # suite de ligne : le shell la retire (Rex, A)
            i += 2
            continue
        if ch == "\\":
            mot.texte += c[i + 1:i + 2]
            mot.brut += c[i:i + 2]
            i += 2
            continue
        if ch == "$":
            suite = c[i + 1:i + 2]
            if suite in ("?", "#") and not re.match(r"[\w{(]", c[i + 2:i + 3] or " "):
                mot.texte += c[i:i + 2]
                mot.brut += c[i:i + 2]
                i += 2
                continue
            expansions.append(c[i:i + 3])
        if ch == "`":
            expansions.append("`")
        if ch == "~" and not mot.texte and c[i + 1:i + 2] in ("+", "-"):
            expansions.append(c[i:i + 2])
        if ch in "*?[{":
            mot.meta = True
        mot.texte += ch
        mot.brut += ch
        i += 1
    fin_mot()
    if en_attente:
        raise Refus("heredoc non fermé")
    return out, heredocs, expansions


def _expansions_doubles(texte):
    out, i = [], 0
    while i < len(texte):
        if texte[i] == "\\":
            i += 2
            continue
        if texte[i] == "$" and not (texte[i + 1:i + 2] in ("?", "#") and not re.match(r"[\w{(]", texte[i + 2:i + 3] or " ")):
            if texte[i + 1:i + 2]:
                out.append(texte[i:i + 3])
        if texte[i] == "`":
            out.append("`")
        i += 1
    return out


def segments(mots):
    seg = []
    for m in mots:
        if isinstance(m, str) and m in SEPARATEURS:
            if seg:
                yield seg
            seg = []
        else:
            seg.append(m)
    if seg:
        yield seg


def segments_sep(mots):
    """(séparateur qui précède, segment) : un `|` dit qu'un segment lit la sortie du précédent."""
    seg, avant = [], None
    for m in mots:
        if isinstance(m, str) and m in SEPARATEURS:
            if seg:
                yield avant, seg
                avant = m
            else:
                avant = m if avant is None else avant
            seg = []
        else:
            seg.append(m)
    if seg:
        yield avant, seg


def _textes(seg):
    """Les mots d'un segment (sans les opérateurs de redirection), et les cibles de redirection à part."""
    mots, redir, saute = [], [], None
    for m in seg:
        if isinstance(m, str):
            if m == "<<":                                    # un heredoc : une redirection entrante, sans cible
                redir.append(("<<", Mot()))
                saute = None
                continue
            saute = m
            continue
        if saute:
            redir.append((saute, m))
        else:
            mots.append(m)
        saute = None
    return mots, redir


def verbe_de(mots):
    for k, m in enumerate(mots):
        t = m.texte
        if t in SANS_EFFET or re.match(r"^\w+=", t) or (t.startswith("-") and k):
            continue
        return os.path.basename(t), k
    return "", len(mots)


def developper(texte, budget=None):
    """Les formes d'un mot à accolades `{a,b}` (imbriquées) ; Refus sur `{x..y}` ou au-delà du plafond."""
    budget = budget if budget is not None else [PLAFOND_ACCOLADES]
    m = re.search(r"\{([^{}]*)\}", texte)
    if not m:
        return [texte]
    corps = m.group(1)
    if ".." in corps:
        raise Refus("accolades en suite ({x..y})")
    if "," not in corps:
        return [t for t in developper(texte[:m.start()] + "\0" + corps + "\1" + texte[m.end():], budget)]
    out = []
    for choix in corps.split(","):
        for t in developper(texte[:m.start()] + choix + texte[m.end():], budget):
            budget[0] -= 1
            if budget[0] < 0:
                raise Refus("trop de développements d'accolades")
            out.append(t)
    return out


def _resoudre(texte, ici):
    try:
        p = Path(os.path.expanduser(texte)) if texte.startswith("~") else Path(texte)
        return Path(_n((p if p.is_absolute() else Path(ici) / p).resolve()))
    except (OSError, RuntimeError, ValueError):
        raise Refus(f"« {texte} » ne se résout pas (boucle de liens ?)")


def _dans(p, base):
    pc, bc = _cf(p), _cf(base)
    return pc == bc or pc.startswith(bc.rstrip("/") + "/")
