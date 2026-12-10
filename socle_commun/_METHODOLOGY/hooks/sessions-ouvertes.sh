#!/usr/bin/env bash
# sessions-ouvertes.sh — des sessions d'agents oubliées pèsent trop sur la mémoire du Mac : le dire, une fois.
#
# POURQUOI (tour de contrôle, 10/11/2026 — `_INCIDENTS/CAS.md`, famille 4) : 9 sessions `claude` ouvertes de 3 à 8 jours,
# chacune avec son serveur MCP Playwright (13 en tout), faisaient monter le swap sans coupable unique. Sans dégât sur
# 48 Go ; une session avec ses MCP pèse 0,5 à 0,7 Go (mesuré le 28/11), sur 8 Go le gel devient plausible. Règle de
# le fondateur du 10/11 : « une session d'agent inactive depuis plus de 24 h se ferme, et ses MCP avec ; c'est l'utilisateur
# qui ferme, l'agent ne tue jamais une session d'un autre ». Encodée le 28/11 à sa demande (« éviter à tout prix
# qu'ils arrivent chez les utilisateurs de nos produits »).
#
# Ce que ça fait : liste les sessions d'agents EN LIGNE DE COMMANDE (`claude`, `codex` hors `app-server`) autres que
# la session courante, leur mémoire (avec leurs descendants) et leurs serveurs MCP (une paire `npm exec` + `node`
# compte pour un). Inactive = aucun échange depuis plus de 24 h dans son projet (transcripts Claude) ; à défaut de
# transcript lisible, l'âge de la session, et la ligne le dit. N'affiche RIEN tant que les sessions inactives
# pèsent moins de 10 % de la mémoire du Mac (8 Go → 0,8 Go · 16 Go → 1,6 Go · 48 Go → 4,8 Go).
# Ne ferme, ne tue, ne signale rien à une autre session : c'est l'utilisateur qui ferme.
# Limite dite : une session de l'app Codex ou de l'extension VS Code vit dans un processus partagé (`app-server`) :
# elle n'est pas comptée (on ne sait pas l'isoler).
#
# Appel : `contexte-gate.sh` (hook Stop, déjà déclaré sous Claude et sous Codex : aucune approbation nouvelle), une
# fois par session. À la main : `bash sessions-ouvertes.sh` (lecture seule).
# EXIT 0 = rien à dire · 1 = le rappel (stdout).
# Bancs : SO_PS (sortie de `ps -axo pid=,ppid=,etime=,rss=,command=`), SO_RAM_GO, SO_ACTIVITE (lignes « pid epoch »),
# SO_MOI (pid de la session courante), SO_MAINTENANT (epoch).
set -uo pipefail
command -v python3 >/dev/null 2>&1 || exit 0
PS_TXT="${SO_PS:+$(cat "$SO_PS" 2>/dev/null)}"
[ -n "$PS_TXT" ] || PS_TXT="$(ps -axo pid=,ppid=,etime=,rss=,command= 2>/dev/null)"
[ -n "$PS_TXT" ] || exit 0
RAM="${SO_RAM_GO:-$(sysctl -n hw.memsize 2>/dev/null | awk '{printf "%.1f", $1/2^30}')}"
[ -n "$RAM" ] || RAM="$(awk '/MemTotal/ {printf "%.1f", $2/2^20}' /proc/meminfo 2>/dev/null)"
[ -n "$RAM" ] || exit 0
export SO_RAM="$RAM" SO_PPID_HOOK="$PPID" SO_PS_TXT="$PS_TXT"
exec python3 -I - <<'PY'
import os, re, sys, glob, time, subprocess, collections
ram = float(os.environ["SO_RAM"]); maintenant = float(os.environ.get("SO_MAINTENANT") or time.time())
rows = {}
for l in os.environ["SO_PS_TXT"].splitlines():
    p = l.split(None, 4)
    if len(p) < 5 or not p[0].isdigit():
        continue
    rows[int(p[0])] = (int(p[1]), p[2], int(p[3]) if p[3].isdigit() else 0, p[4].strip())
kids = collections.defaultdict(list)
for pid, r in rows.items():
    kids[r[0]].append(pid)
def secs(et):
    j = 0
    if "-" in et:
        j, et = et.split("-", 1); j = int(j)
    h = [int(x) for x in et.split(":")]
    while len(h) < 3: h.insert(0, 0)
    return j * 86400 + h[0] * 3600 + h[1] * 60 + h[2]
def agent(cmd):
    # une session en ligne de commande : l’exécutable s’appelle exactement `claude` ou `codex`. Jamais un processus d’une
    # application de bureau (Claude.app, ChatGPT.app : leurs aides s’appellent « Codex (…) », mesuré le 28/11), ni le
    # serveur partagé de l’app Codex ou de l’extension VS Code (`app-server`, `exec-server`).
    if ".app/Contents/" in cmd or " app-server" in cmd or " exec-server" in cmd:
        return False
    exe = cmd.split()[0] if cmd.split() else ""
    return exe.rsplit("/", 1)[-1] in ("claude", "codex")
def descendants(pid):
    out, pile = [], [pid]
    while pile:
        for k in kids.get(pile.pop(), []):
            out.append(k); pile.append(k)
    return out
moi = set()                                                # la session courante et ses ancêtres
x = int(os.environ.get("SO_MOI") or os.environ.get("SO_PPID_HOOK") or 0)
while x in rows and x not in moi:
    moi.add(x); x = rows[x][0]
sessions = [p for p, r in rows.items() if agent(r[3]) and not agent(rows.get(r[0], (0, "", 0, ""))[3]) and p not in moi]
activite = {}
if os.environ.get("SO_ACTIVITE"):
    for l in open(os.environ["SO_ACTIVITE"]):
        a = l.split()
        if len(a) >= 2: activite[int(a[0])] = (float(a[1]), a[2] if len(a) > 2 else "")
def cwd(pid):
    try:
        o = subprocess.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True, timeout=3).stdout
        return next((l[1:] for l in o.splitlines() if l.startswith("n")), "")
    except Exception:
        return ""
racines = [os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")] + glob.glob(os.path.expanduser("~/.claude-*"))
def derniere(pid):
    if pid in activite: return activite[pid]
    if os.environ.get("SO_ACTIVITE"): return None, ""          # banc : jamais la vraie machine
    c = cwd(pid)
    if not c: return None, ""
    slug = re.sub(r"[^A-Za-z0-9]", "-", c)
    t = [os.path.getmtime(f) for r in racines for f in glob.glob(os.path.join(r, "projects", slug, "*.jsonl"))]
    return (max(t) if t else None), c
inactives = []
for p in sessions:
    d = descendants(p)
    mem = (rows[p][2] + sum(rows[k][2] for k in d)) / 2**20
    mcp = sum(1 for k in d if re.search(r"mcp", rows[k][3], re.I) and not re.search(r"(^|/)npm( |$)|npm exec|npx ", rows[k][3]))
    quand, c = derniere(p)
    age = secs(rows[p][1])
    calme = (maintenant - quand) if quand else age
    if calme > 86400:
        inactives.append((mem, p, c, calme, quand is None, mcp))
total = sum(i[0] for i in inactives)
if not inactives or total < 0.10 * ram:
    sys.exit(0)
g = lambda v: f"{v:.1f}".replace(".", ",")
print(f"🧹 Sessions d’agents inactives depuis plus de 24 h : {len(inactives)}, {g(total)} Go sur {g(ram)} Go de mémoire ({round(100 * total / ram)} %).")
for mem, p, c, calme, sans, mcp in sorted(inactives, reverse=True):
    projet = os.path.basename(c.rstrip("/")) or f"pid {p}"
    etat = "ouverte" if sans else "inactive"
    serveurs = f" ({mcp} serveur{'s' if mcp > 1 else ''} MCP)" if mcp else ""
    print(f"  • {projet} — {etat} depuis {g(calme / 86400)} j — {g(mem)} Go{serveurs}")
print("Sur un Mac de 8 ou 16 Go, ces sessions poussent la machine vers le gel. Dis-le à l’utilisateur en une ligne, "
      "avec cette liste : il ferme lui-même celles qui ne servent plus (onglet, fenêtre ou terminal) — tu ne fermes ni "
      "ne tues jamais une session. Un seul rappel par session.")
sys.exit(1)
PY
