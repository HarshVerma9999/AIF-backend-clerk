# Small tools

These made the pictures and the vault in this repo. None of them is part of the product.

## `vault-builder/` : rebuild the Obsidian vault

The vault's notes live as text inside `notes_a.py` to `notes_d.py`. `build.py` writes them out as an Obsidian vault, checks every link, and makes a zip.

```
cd tools/vault-builder
pip install networkx matplotlib pillow
DESIGN_URL="https://claude.ai/artifact/GimaUoA8xUrugHBJE4rnRW" python3 build.py
python3 graph_preview.py
python3 render_canvas.py "vault-out/AI Clerk Brain/Canvas/Project map.canvas" vault-out/project-map-preview.png 0.34
```

The result lands in `tools/vault-builder/vault-out/`. That folder is deleted and rebuilt on every run. To use the new vault, copy `vault-out/AI Clerk Brain` over `vault/AI Clerk Brain`.

A good run ends with `problems: none` and `orphans: none`. On 24 November 2026 it gave 154 notes and 834 links, and the rebuilt vault was the same, file for file, as the one in `vault/`.

## `deck-preview/` : draw the slide pictures

```
pip install playwright
playwright install chromium
python3 tools/deck-preview/render_deck.py decks/dean-deck/source decks/dean-deck/preview
```

For the exact fonts offline, run `npm install @fontsource/space-grotesk @fontsource/inter` somewhere and pass that `node_modules/@fontsource` folder as a third argument. Without it, the fonts load from Google Fonts.

## `design-preview/` : draw the screen pictures

```
cd tools/design-preview
npm install
python3 render.py ../../design/source/Main.dc.html main.png 1440 900
```

The arguments are: source file, output picture, width, height. It also prints layout problems it finds, such as text that is cut off.

Both preview tools copy just enough of Claude's own viewer to draw a page. The live decks and designs are the real ones; see `LINKS.md`.
