"""Draw a preview of the vault's link graph (what Obsidian's graph view will show, roughly)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notes_a, notes_b, notes_c, notes_d  # noqa
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from build import FOLDER_COLOURS, link_targets, OUT

G = nx.Graph()
folder_of = {}
for folder, title, tags, body in notes_a.NOTES:
    G.add_node(title); folder_of[title] = folder
for folder, title, tags, body in notes_a.NOTES:
    for t in link_targets(body):
        if t in folder_of and t != title:
            G.add_edge(title, t)
pos = nx.spring_layout(G, k=0.42, iterations=400, seed=7)
deg = dict(G.degree())
fig, ax = plt.subplots(figsize=(16, 11), dpi=110)
fig.patch.set_facecolor("#16181d"); ax.set_facecolor("#16181d")
nx.draw_networkx_edges(G, pos, ax=ax, edge_color="#5b6170", width=0.5, alpha=0.45)
for folder, colour in list(FOLDER_COLOURS.items()) + [("", "#d9d9d9")]:
    nodes = [n for n in G if folder_of[n] == folder]
    nx.draw_networkx_nodes(G, pos, nodelist=nodes, ax=ax, node_color=colour,
                           node_size=[30 + 16 * deg[n] for n in nodes], linewidths=0)
hubs = {t for f, t, tags, b in notes_a.NOTES if "hub" in tags}
labels = {n: n for n in G if n in hubs or deg[n] >= 9}
for n, (x, y) in pos.items():
    if n in labels:
        ax.text(x, y + 0.028, n, color="#f2f2f2", fontsize=9.5 if n in hubs else 7.5,
                fontweight="bold" if n in hubs else "normal", ha="center", va="bottom")
handles = [plt.Line2D([0], [0], marker="o", color="none", markerfacecolor=c, markersize=9, label=f[3:])
           for f, c in FOLDER_COLOURS.items()]
leg = ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=10, labelcolor="#e6e6e6")
ax.set_title(f"Preview of the mind graph: {G.number_of_nodes()} notes, one colour per folder (Obsidian draws it live and lets you drag it)",
             color="#e6e6e6", fontsize=12, loc="left")
ax.axis("off"); plt.tight_layout()
out = os.path.join(OUT, "mind-graph-preview.png")
plt.savefig(out, facecolor=fig.get_facecolor()); print(out, G.number_of_nodes(), G.number_of_edges())
