# The mind graph (Obsidian vault)

`AI Clerk Brain/` is an Obsidian vault: 154 short notes, each one idea, joined by 834 links, plus two drawn maps. It is the easiest way to see how every part of the project connects.

## How to open it (Mac)

1. Install Obsidian (free): https://obsidian.md
2. Open Obsidian and choose **Open folder as vault**.
3. Pick the folder `vault/AI Clerk Brain`.
4. Read the note **Start Here**.
5. Press **Cmd+G** to see the graph. Each colour is one folder.
6. Open the **Canvas** folder for the two drawn maps: **Project map** and **Agent workflow**.

## What is inside

| Folder | Holds |
|---|---|
| `01 Problem` | What is broken today |
| `02 Customers` | Who we build for first |
| `03 Product` | The seven functions, the trust layer, the two packs |
| `04 Agents` | The agentic workflow, the agents, the safety rules, the test bench |
| `05 Models` | The smaller AI models behind the agents |
| `06 Data` | The data plan, file formats, MT5 steps, honesty checks |
| `07 Interface` | The terminal, the case view, the website |
| `08 Business` | How we are different and how we earn |
| `09 Roadmap` | Phases, gates, open decisions, parked items |
| `10 Sources` | Where the facts came from |
| `Canvas` | The two drawn maps |

Tags: `#mvp`, `#v1`, `#later`, `#parked`.

## Pictures

- `mind-graph-preview.png`: roughly what the graph view shows
- `project-map-preview.png`: the Project map canvas

## Changing the vault

The notes are made by a script. To change a note and keep everything in step, edit the note's text in `tools/vault-builder/notes_*.py` and rebuild (see `tools/README.md`). Editing a note directly in Obsidian also works, but the next rebuild would overwrite it.
