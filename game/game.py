"""Protect the Database: a shared game played through GitHub issues."""
import json
import random
import re
import subprocess
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "game" / "state.json"
README = ROOT / "README.md"
REPO = "Ahanti05/Ahanti05"
START, END = "<!-- game:start -->", "<!-- game:end -->"
TITLE = re.compile(r"patch: ([a-z]+)")
LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}")

# id: (label, x, y)
NODES = {
    "internet": ("Internet", 75, 200),
    "web": ("Website", 245, 80),
    "vpn": ("VPN", 245, 200),
    "mail": ("Mail", 245, 320),
    "laptop": ("Laptop", 410, 290),
    "app": ("App server", 575, 80),
    "build": ("Build server", 575, 200),
    "files": ("File server", 575, 320),
    "db": ("Database", 755, 200),
}
EDGES = [
    ("internet", "web"), ("internet", "vpn"), ("internet", "mail"),
    ("web", "app"), ("web", "build"), ("vpn", "build"), ("vpn", "laptop"),
    ("mail", "laptop"), ("laptop", "build"), ("laptop", "files"),
    ("app", "db"), ("build", "db"), ("files", "db"),
]
PATCHABLE = [n for n in NODES if n not in ("internet", "db")]


def new_round():
    return {"held": ["internet"], "patched": []}


def new_state():
    return {**new_round(), "turn": 0, "wins": 0, "losses": 0, "players": {}, "log": []}


def distances(patched):
    """Hops from each unpatched node to the database."""
    dist, queue = {"db": 0}, deque(["db"])
    while queue:
        node = queue.popleft()
        for source, target in EDGES:
            if target == node and source not in dist and source not in patched:
                dist[source] = dist[node] + 1
                queue.append(source)
    return dist


def attacker_options(state):
    """Next servers on the attacker's shortest routes; empty if the database is safe."""
    dist = distances(state["patched"])
    moves = {(dist[t], t) for s, t in EDGES
             if s in state["held"] and t not in state["held"] and t in dist}
    best = min(moves, default=(None,))[0]
    return sorted(t for d, t in moves if d == best)


def play(state, node, player, choose=random.choice):
    """Apply one move and return the message for the player."""
    if node not in PATCHABLE:
        return "That server isn't on the map. Pick one from the profile page."
    name = NODES[node][0]
    if node in state["patched"]:
        return f"{name} is already patched. Pick another server."
    if node in state["held"]:
        return f"The attacker already controls {name}, so it's too late to patch it. Pick another server."

    state["patched"].append(node)
    state["turn"] += 1
    state["players"][player] = state["players"].get(player, 0) + 1

    options = attacker_options(state)
    if not options:
        state["wins"] += 1
        state.update(new_round())
        result = f"patched {name} and saved the database"
        message = f"You patched {name} and cut off every route. The database is safe! A new round has started."
    else:
        target = choose(options)
        if target == "db":
            state["losses"] += 1
            state.update(new_round())
            result = f"patched {name}, but the attacker reached the database"
            message = f"You patched {name}, but the attacker still had a way in and reached the database. A new round has started."
        else:
            state["held"].append(target)
            result = f"patched {name}; the attacker took {NODES[target][0]}"
            message = f"You patched {name}. The attacker then took {NODES[target][0]}. The next move is open to anyone."
    state["log"] = [[player, result], *state["log"]][:5]
    return message


def draw(state):
    held, patched = state["held"], state["patched"]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 400" font-family="Segoe UI, Helvetica, Arial, sans-serif" role="img">',
        "<title>Network map showing the attacker's progress towards the database</title>",
        "<style>.route{stroke-dasharray:7 7;animation:flow .8s linear infinite}@keyframes flow{to{stroke-dashoffset:-14}}"
        ".pulse{animation:pulse 1.6s ease-out infinite;transform-box:fill-box;transform-origin:center}"
        "@keyframes pulse{from{opacity:.7;transform:scale(1)}to{opacity:0;transform:scale(1.35)}}"
        "@media (prefers-reduced-motion:reduce){.route,.pulse{animation:none}}</style>",
        '<rect width="840" height="400" rx="14" fill="#101b2b"/>',
    ]
    for source, target in EDGES:
        (_, x1, y1), (_, x2, y2) = NODES[source], NODES[target]
        if source in patched or target in patched:
            style = 'stroke="#2c3b50" stroke-width="2"'
        elif source in held:
            style = 'class="route" stroke="#ff7a6b" stroke-width="3"'
        else:
            style = 'stroke="#607791" stroke-width="2"'
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" {style}/>')
    for node, (label, x, y) in NODES.items():
        if node in patched:
            fill, line, status = "#123c35", "#4fd1a5", "patched"
        elif node == "internet":
            fill, line, status = "#4a1d22", "#ff7a6b", "attacker"
        elif node in held:
            fill, line, status = "#4a1d22", "#ff7a6b", "taken over"
        elif node == "db":
            fill, line, status = "#40340f", "#ffd166", "protect this"
        else:
            fill, line, status = "#1b2a3f", "#8aa4c2", "at risk"
        box = f'x="{x - 58}" y="{y - 27}" width="116" height="54" rx="9"'
        if node == held[-1]:
            out.append(f'<rect class="pulse" {box} fill="none" stroke="{line}" stroke-width="3"/>')
        out.append(f'<rect {box} fill="{fill}" stroke="{line}" stroke-width="2"/>')
        out.append(f'<text x="{x}" y="{y - 2}" text-anchor="middle" fill="#fff" font-size="16" font-weight="600">{label}</text>')
        out.append(f'<text x="{x}" y="{y + 16}" text-anchor="middle" fill="{line}" font-size="13">{status}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def game_section(state):
    link = "https://github.com/{}/issues/new?title=patch%3A+{}&body=Press+Create+to+make+your+move.+The+map+updates+in+about+a+minute."
    free = [n for n in PATCHABLE if n not in state["held"] and n not in state["patched"]]
    moves = " · ".join(f"[{NODES[n][0]}]({link.format(REPO, n)})" for n in free)
    lines = [
        START,
        f"![Network map: the attacker holds {', '.join(NODES[n][0] for n in state['held'])}](game/board-{state['turn']}.svg)",
        "",
        f"**Your move. Patch one server:** {moves}",
        "",
        f"Database saved **{state['wins']}** · Database lost **{state['losses']}** · Players **{len(state['players'])}**",
    ]
    if state["log"]:
        lines += ["", "**Latest moves**", ""]
        lines += [f"- [{who}](https://github.com/{who}) {what}" for who, what in state["log"]]
    return "\n".join([*lines, END])


def save(state):
    for old in (ROOT / "game").glob("board-*.svg"):
        old.unlink()
    # A new filename each turn stops GitHub showing a cached map.
    (ROOT / "game" / f"board-{state['turn']}.svg").write_text(draw(state), encoding="utf-8", newline="\n")
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8", newline="\n")
    text = README.read_text(encoding="utf-8")
    before, rest = text.split(START, 1)
    after = rest.split(END, 1)[1]
    README.write_text(before + game_section(state) + after, encoding="utf-8", newline="\n")


def run(*command):
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def main():
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else new_state()
    issues = json.loads(run("gh", "issue", "list", "--state", "open", "--limit", "100", "--json", "number,title,author"))
    replies = []
    for issue in sorted(issues, key=lambda i: i["number"]):
        move = TITLE.fullmatch(issue["title"].strip())
        player = issue["author"]["login"]
        if move and LOGIN.fullmatch(player):
            replies.append((issue["number"], play(state, move[1], player)))
    if not replies:
        return
    save(state)
    run("git", "add", "-A", "README.md", "game")
    if run("git", "status", "--porcelain"):
        run("git", "commit", "-m", f"Game turn {state['turn']}")
        run("git", "push")
    for number, message in replies:
        body = f"{message}\n\n[See the map](https://github.com/Ahanti05)"
        run("gh", "issue", "close", str(number), "--comment", body)


if __name__ == "__main__":
    main()
