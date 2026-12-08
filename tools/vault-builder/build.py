"""Build the Obsidian vault: notes, graph colours, two canvases, checks, zip."""
import hashlib
import json
import math
import os
import re
import shutil
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notes_a  # noqa: E402
import notes_b  # noqa: E402,F401
import notes_c  # noqa: E402,F401
import notes_d  # noqa: E402,F401

NOTES = notes_a.NOTES
DESIGN_URL = os.environ.get("DESIGN_URL", "DESIGN_URL_NOT_SET")
# Where the vault is written. This folder is deleted and rebuilt on every run.
OUT = os.path.abspath(os.environ.get("VAULT_OUT", os.path.join(os.getcwd(), "vault-out")))
VAULT = "AI Clerk Brain"
ROOT = os.path.join(OUT, VAULT)
ZIP = os.path.join(OUT, "AI-Clerk-Brain-vault.zip")

FOLDER_COLOURS = {
    "01 Problem": "#E5484D",
    "02 Customers": "#F76B15",
    "03 Product": "#FFC53D",
    "04 Agents": "#46A758",
    "05 Models": "#12A594",
    "06 Data": "#3E63DD",
    "07 Interface": "#8E4EC6",
    "08 Business": "#D6409F",
    "09 Roadmap": "#8B8D98",
    "10 Sources": "#A18072",
}

LINK = re.compile(r"\[\[([^\]]+)\]\]")


def nid(*parts):
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:16]


def link_targets(text):
    for m in LINK.finditer(text):
        yield m.group(1).split("|")[0].split("#")[0].strip()


# ------------------------------------------------------------------ notes
def write_notes():
    titles = {}
    for folder, title, tags, body in NOTES:
        if title in titles:
            raise SystemExit(f"duplicate title: {title}")
        if re.search(r'[\\/:*?"<>|#^\[\]]', title):
            raise SystemExit(f"bad character in title: {title}")
        titles[title] = folder
        d = os.path.join(ROOT, folder) if folder else ROOT
        os.makedirs(d, exist_ok=True)
        text = body.replace("{{DESIGN_URL}}", DESIGN_URL)
        if tags:
            fm = "---\ntags:\n" + "".join(f"  - {t}\n" for t in tags) + "---\n"
        else:
            fm = ""
        with open(os.path.join(d, title + ".md"), "w", encoding="utf-8") as f:
            f.write(fm + text)
    return titles


# ------------------------------------------------------------------ obsidian config
def write_config():
    d = os.path.join(ROOT, ".obsidian")
    os.makedirs(d, exist_ok=True)
    groups = [
        {"query": f'path:"{folder}"', "color": {"a": 1, "rgb": int(hexc[1:], 16)}}
        for folder, hexc in FOLDER_COLOURS.items()
    ]
    graph = {
        "collapse-filter": True,
        "search": "",
        "showTags": False,
        "showAttachments": False,
        "hideUnresolved": True,
        "showOrphans": True,
        "collapse-color-groups": False,
        "colorGroups": groups,
        "collapse-display": True,
        "showArrow": False,
        "textFadeMultiplier": -0.6,
        "nodeSizeMultiplier": 1.15,
        "lineSizeMultiplier": 1,
        "collapse-forces": True,
        "centerStrength": 0.45,
        "repelStrength": 12,
        "linkStrength": 1,
        "linkDistance": 190,
        "scale": 0.6,
        "close": False,
    }
    with open(os.path.join(d, "graph.json"), "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2)
    with open(os.path.join(d, "app.json"), "w", encoding="utf-8") as f:
        json.dump({"alwaysUpdateLinks": True}, f, indent=2)


# ------------------------------------------------------------------ canvas 1: project map
RIGHT = [
    ("Problem", "01 Problem", "What is broken today",
     ["Reconciliation", "Break", "Manual work today", "Why errors are expensive", "T+1 deadline", "The clerk"]),
    ("Customers", "02 Customers", "Who we build for first",
     ["FX and CFD brokers", "Small buy-side firms", "Outsourcers and training", "Customer interviews", "Design partners"]),
    ("Product", "03 Product", "Seven functions, four layers",
     ["1 Connect", "2 Understand", "3 Match", "4 Triage", "5 Investigate", "6 Resolve", "7 Prove",
      "Trust layer", "No silent errors"]),
    ("Agentic workflow", "04 Agents", "Agents think, code decides, people approve",
     ["Orchestrator", "Intake agent", "Mapper agent", "Investigator agent", "Verifier agent", "Drafter agent",
      "Approval gate", "Autonomy ladder", "Guardrails", "Agent test bench", "What stays plain code", "Agent stack"]),
    ("Models", "05 Models", "Small models for exact jobs",
     ["Document reader", "Pair scorer", "Calibration", "Break classifier", "False-break filter", "Local LLM"]),
]
LEFT = [
    ("Data", "06 Data", "What the system learns from",
     ["Trade World Simulator", "Planted breaks", "Held-out layouts", "Twelve simulations"]),
    ("Data plan", "06 Data", "Where the data comes from",
     ["Real backbone", "Demo-account files", "MT5 demo steps", "File formats", "Known traps",
      "Partner data ladder", "Header-rows ask", "Train on simulated, test on real", "Data decisions"]),
    ("Live data", "06 Data", "What the system watches",
     ["Customer flows", "Market prices", "Reference data", "Clocks and cut-offs", "Event stream",
      "Bring your own data"]),
    ("Terminal UI", "07 Interface", "What people see",
     ["Command bar", "Deadline strip", "Live blotter", "Break queue", "Case view", "Agent trace",
      "Trust panel", "Replay scrubber", "Website"]),
    ("Business", "08 Business", "How we differ and how we earn",
     ["Differentiation", "Competitors", "Pricing", "MVP for a VC", "Proof numbers", "New ideas"]),
    ("Roadmap", "09 Roadmap", "Phases, gates, decisions",
     ["Phase 0 Prove the engine", "Phase 1 Discover the customer", "Phase 2 MVP with design partners",
      "Phase 3 SaaS v1", "Phase 4 Network and scale", "Open decisions", "Team plan", "Three-slide deck"]),
]

CW, CH, GAP, COLS = 320, 64, 20, 3
PAD, HEAD = 24, 100
GW = COLS * CW + (COLS - 1) * GAP + 2 * PAD
BR_GAP = 70


def group_height(n):
    rows = math.ceil(n / COLS)
    return PAD + HEAD + GAP + rows * CH + (rows - 1) * GAP + PAD


def project_map():
    nodes, edges = [], []
    centre = {
        "id": nid("centre"), "type": "text", "x": -220, "y": -100, "width": 440, "height": 200,
        "text": "# Back-Office AI Clerk\nAn AI clerk for the trading back office.\n\nBegin at [[Start Here]].",
    }

    def side(branches, right):
        total = sum(group_height(len(c)) for *_x, c in branches) + BR_GAP * (len(branches) - 1)
        y = -total / 2
        gx = 420 if right else -420 - GW
        for hub, folder, tagline, children in branches:
            colour = FOLDER_COLOURS[folder]
            gh = group_height(len(children))
            gid = nid("group", hub)
            nodes.append({"id": gid, "type": "group", "x": int(gx), "y": int(y), "width": GW, "height": gh,
                          "label": hub, "color": colour})
            nodes.append({"id": nid("head", hub), "type": "text", "x": int(gx + PAD), "y": int(y + PAD),
                          "width": GW - 2 * PAD, "height": HEAD, "color": colour,
                          "text": f"## [[{hub}]]\n{tagline}"})
            for i, child in enumerate(children):
                r, c = divmod(i, COLS)
                nodes.append({"id": nid("child", hub, child), "type": "text",
                              "x": int(gx + PAD + c * (CW + GAP)),
                              "y": int(y + PAD + HEAD + GAP + r * (CH + GAP)),
                              "width": CW, "height": CH, "color": colour, "text": f"[[{child}]]"})
            edges.append({"id": nid("edge", hub), "fromNode": centre["id"],
                          "fromSide": "right" if right else "left", "toNode": gid,
                          "toSide": "left" if right else "right", "color": colour})
            y += gh + BR_GAP

    side(RIGHT, True)
    side(LEFT, False)
    nodes.append(centre)
    return {"nodes": nodes, "edges": edges}


# ------------------------------------------------------------------ canvas 2: agent workflow
def agent_workflow():
    W, H, STEP = 300, 200, 430
    GREEN, YELLOW, RED, CYAN, PURPLE = "4", "3", "1", "5", "6"
    row = [
        ("in", CYAN, "### In\nEmails and files arrive.\n[[1 Connect]]"),
        ("intake", GREEN, "### Intake agent\n[[Intake agent]]\nSorts each item. Has no tools."),
        ("read", GREEN, "### Reader and mapper\n[[Document reader]] and [[Mapper agent]]\nClean records with confidence scores."),
        ("match", YELLOW, "### Match\n[[3 Match]]: rules, then the [[Pair scorer]]\nGives one of [[Three answers]]."),
        ("triage", YELLOW, "### Triage\n[[4 Triage]]\nFilters noise, names the break, ranks by risk."),
        ("invest", GREEN, "### Investigator agent\n[[Investigator agent]]\nFinds the cause with read tools."),
        ("verify", GREEN, "### Verifier agent\n[[Verifier agent]]\nChecks every claim."),
        ("draft", GREEN, "### Drafter agent\n[[Drafter agent]]\nWrites the message or the fix."),
        ("gate", RED, "### Approval gate\n[[Approval gate]]\nA person approves, edits or rejects."),
        ("act", YELLOW, "### Act\nSend, correct, close.\nLocked tools ([[Agent tools]])."),
        ("chase", PURPLE, "### Chaser agent\n[[Chaser agent]]\nReads replies and follows up."),
    ]
    nodes, edges = [], []
    pos = {}
    for i, (key, colour, text) in enumerate(row):
        pos[key] = i * STEP
        nodes.append({"id": nid("wf", key), "type": "text", "x": i * STEP, "y": 0, "width": W, "height": H,
                      "color": colour, "text": text})
    labels = {("match", "triage"): "not matched", ("triage", "invest"): "real break",
              ("verify", "draft"): "checks pass", ("gate", "act"): "approved"}
    for (a, _c, _t), (b, _c2, _t2) in zip(row, row[1:]):
        e = {"id": nid("wfe", a, b), "fromNode": nid("wf", a), "fromSide": "right",
             "toNode": nid("wf", b), "toSide": "left"}
        if (a, b) in labels:
            e["label"] = labels[(a, b)]
        edges.append(e)

    row_w = (len(row) - 1) * STEP + W
    # group = the orchestrator around the main row
    nodes.insert(0, {"id": nid("wf", "orch"), "type": "group", "x": -50, "y": -80, "width": row_w + 100,
                     "height": H + 160, "label": "Orchestrator: saves every step, enforces budgets, waits for people"})

    def extra(key, x, y, w, h, colour, text):
        nodes.append({"id": nid("wf", key), "type": "text", "x": int(x), "y": int(y), "width": w, "height": h,
                      "color": colour, "text": text})

    mid = (pos["match"] + pos["gate"] + W) / 2
    extra("human", mid - 220, 460, 440, 190, RED,
          "### Human queue\nEverything marked not sure lands here.\nA person decides ([[The clerk]]).")
    for src, label in (("match", "not sure"), ("invest", "not sure"),
                       ("verify", "check failed"), ("gate", "rejected")):
        edges.append({"id": nid("wfe", src, "human"), "fromNode": nid("wf", src), "fromSide": "bottom",
                      "toNode": nid("wf", "human"), "toSide": "top", "label": label})

    extra("sentinel", pos["triage"], -440, W, H, YELLOW,
          "### Sentinel\n[[Sentinel]]\nWatches feeds and clocks. Raises alerts.")
    edges.append({"id": nid("wfe", "sentinel", "triage"), "fromNode": nid("wf", "sentinel"), "fromSide": "bottom",
                  "toNode": nid("wf", "triage"), "toSide": "top", "label": "alerts"})

    extra("audit", 0, 760, row_w, 130, CYAN,
          "### Audit trail\n[[Audit trail]]: every step above is recorded, so any day can be replayed ([[Replay]]).")
    extra("daily", row_w / 2 - 370, 1000, 350, 190, PURPLE,
          "### Daily close writer\n[[Daily close writer]]\nWrites the end-of-day brief from the record.")
    extra("rules", row_w / 2 + 20, 1000, 350, 190, PURPLE,
          "### Rule proposer\n[[Rule proposer]]\nTurns repeat breaks into proposed rules.")
    for dst in ("daily", "rules"):
        edges.append({"id": nid("wfe", "audit", dst), "fromNode": nid("wf", "audit"), "fromSide": "bottom",
                      "toNode": nid("wf", dst), "toSide": "top"})

    legend = [("lg1", GREEN, "**Green**: an agent (language model)"),
              ("lg2", YELLOW, "**Yellow**: plain code and small models"),
              ("lg3", RED, "**Red**: people"),
              ("lg4", PURPLE, "**Purple**: planned after the MVP"),
              ("lg5", CYAN, "**Blue**: data")]
    for i, (key, colour, text) in enumerate(legend):
        extra(key, i * 380, -700, 360, 64, colour, text)
    extra("title", 0, -860, 1400, 120, None,
          "# The path of one break\nSee [[Agentic workflow]] for the words behind this map.")
    for n in nodes:
        if n.get("color") is None:
            n.pop("color", None)
    return {"nodes": nodes, "edges": edges}


# ------------------------------------------------------------------ checks
def overlaps(a, b):
    return not (a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"])


def check(titles, canvases):
    problems = []
    inbound = {t: 0 for t in titles}
    canvas_names = {name for name in canvases}
    for folder, title, _tags, body in NOTES:
        for target in link_targets(body):
            if target.endswith(".canvas"):
                if target not in canvas_names:
                    problems.append(f"{title}: missing canvas {target}")
            elif target not in titles:
                problems.append(f"{title}: broken link [[{target}]]")
            elif target != title:
                inbound[target] += 1
    for name, canvas in canvases.items():
        ids = [n["id"] for n in canvas["nodes"]]
        if len(ids) != len(set(ids)):
            problems.append(f"{name}: duplicate node ids")
        for e in canvas["edges"]:
            if e["fromNode"] not in ids or e["toNode"] not in ids:
                problems.append(f"{name}: edge to unknown node")
        for n in canvas["nodes"]:
            for target in link_targets(n.get("text", "")):
                if target not in titles:
                    problems.append(f"{name}: broken link [[{target}]]")
        cards = [n for n in canvas["nodes"] if n["type"] != "group"]
        for i, a in enumerate(cards):
            for b in cards[i + 1:]:
                if overlaps(a, b):
                    problems.append(f"{name}: overlap {a.get('text','')[:30]!r} / {b.get('text','')[:30]!r}")
    orphans = [t for t, n in inbound.items() if n == 0 and t != "Start Here"]
    return problems, orphans, inbound


# ------------------------------------------------------------------ main
def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(ROOT)
    titles = write_notes()
    write_config()
    canvases = {"Project map.canvas": project_map(), "Agent workflow.canvas": agent_workflow()}
    os.makedirs(os.path.join(ROOT, "Canvas"), exist_ok=True)
    for name, canvas in canvases.items():
        with open(os.path.join(ROOT, "Canvas", name), "w", encoding="utf-8") as f:
            json.dump(canvas, f, indent=1)
        json.load(open(os.path.join(ROOT, "Canvas", name), encoding="utf-8"))
    problems, orphans, inbound = check(titles, canvases)

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _dirs, files in os.walk(ROOT):
            for fn in sorted(files):
                full = os.path.join(base, fn)
                z.write(full, os.path.relpath(full, OUT))

    words = sum(len(b.split()) for *_x, b in NOTES)
    links = sum(len(list(link_targets(b))) for *_x, b in NOTES)
    print(f"notes: {len(NOTES)}  words: {words}  links: {links}")
    for name, c in canvases.items():
        print(f"{name}: {len(c['nodes'])} nodes, {len(c['edges'])} edges")
    print("problems:", problems or "none")
    print("orphans:", orphans or "none")
    top = sorted(inbound.items(), key=lambda kv: -kv[1])[:8]
    print("most linked:", top)
    print("design url set:", DESIGN_URL != "DESIGN_URL_NOT_SET")
    print("zip:", ZIP, os.path.getsize(ZIP), "bytes")
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
