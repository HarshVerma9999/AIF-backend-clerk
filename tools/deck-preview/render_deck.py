"""Draw a local preview of a slide deck's source files as PNG images and one PDF.

The live decks open in Claude's own slide viewer, which has its own runtime.
This script copies just enough of it (page size, the arrow shape, the check
icon) to draw each slide in headless Chrome. Use the pictures to read the deck
offline; the live deck is still the real one, and small details may differ.

usage: python3 render_deck.py <deck source folder> <output folder> [fontsource folder]

  <deck source folder>   holds deck.json, deck.css and slides/*.html
  [fontsource folder]    optional: node_modules/@fontsource with space-grotesk
                         and inter installed (npm install @fontsource/space-grotesk
                         @fontsource/inter). Without it, the fonts load from
                         Google Fonts if the machine is online.
"""
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

EXTRA_CSS = """
html, body { margin: 0; background: #888; }
section { position: relative; width: 1920px; height: 1080px; overflow: hidden; margin: 0; }
section aside { display: none; }
.rise { animation: none !important; }
x-shape { display: block; flex: none; }
x-shape[kind="arrow-right"] { clip-path: polygon(0 32%, 62% 32%, 62% 0, 100% 50%, 62% 100%, 62% 68%, 0 68%); }
x-icon { display: block; }
table { border-collapse: collapse; }
th, td { padding: 16px 22px; text-align: left; vertical-align: top; }
"""

CHECK_SVG = ('<svg viewBox="0 0 24 24" width="100%" height="100%" fill="none" stroke="currentColor" '
             'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12l5 5L20 6"/></svg>')


def font_css(fonts_dir, faces):
    css = []
    if fonts_dir and os.path.isdir(fonts_dir):
        for fam, pkg in (("Space Grotesk", "space-grotesk"), ("Inter", "inter")):
            for w in (300, 400, 500, 600, 700):
                f = os.path.join(fonts_dir, pkg, "files", f"{pkg}-latin-{w}-normal.woff2")
                if os.path.exists(f):
                    css.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;"
                               f"src:url('file://{os.path.abspath(f)}') format('woff2');}}")
        return "<style>" + "\n".join(css) + "</style>"
    return "\n".join(f'<link rel="stylesheet" href="{v["href"]}">' for v in faces.values())


def main(src, out, fonts_dir=None):
    deck = json.load(open(os.path.join(src, "deck.json"), encoding="utf-8"))
    css = open(os.path.join(src, "deck.css"), encoding="utf-8").read()
    os.makedirs(out, exist_ok=True)
    slides, notes = [], []
    for sid in deck["order"]:
        html = open(os.path.join(src, "slides", sid + ".html"), encoding="utf-8").read()
        m = re.search(r"<aside>(.*?)</aside>", html, re.S)
        notes.append((sid, m.group(1).strip() if m else ""))
        html = re.sub(r'<x-icon name="Check"([^>]*)></x-icon>', r"<x-icon\1>" + CHECK_SVG + "</x-icon>", html)
        slides.append(html)
    page_html = ("<!doctype html><html><head><meta charset='utf-8'>" + font_css(fonts_dir, deck.get("faces", {}))
                 + "<style>" + css + EXTRA_CSS + "</style>"
                 + "<style>@page{size:1920px 1080px;margin:0} @media print{html,body{background:none} "
                   "section{page-break-after:always;break-after:page}}</style>"
                 + "</head><body>" + "\n".join(slides) + "</body></html>")
    tmp = os.path.join(out, "_deck_preview.html")
    open(tmp, "w", encoding="utf-8").write(page_html)
    with sync_playwright() as p:
        chrome = os.environ.get("CHROME") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
        b = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto("file://" + os.path.abspath(tmp))
        pg.wait_for_timeout(800)
        for i, sid in enumerate(deck["order"], 1):
            el = pg.query_selector(f"section#{sid}")
            over = el.evaluate("s => { let worst = 0; const foot = s.querySelector('.foot');"
                               " const limit = foot ? foot.getBoundingClientRect().top : s.getBoundingClientRect().bottom;"
                               " for (const c of s.children) { if (c === foot || c.tagName === 'ASIDE') continue;"
                               " worst = Math.max(worst, c.getBoundingClientRect().bottom - limit); } return Math.round(worst); }")
            el.screenshot(path=os.path.join(out, f"slide-{i:02d}-{sid}.png"))
            print(f"slide {i:02d} {sid}: content past footer line by {over}px" if over > 0 else f"slide {i:02d} {sid}: fits")
        pg.emulate_media(media="print")
        pg.pdf(path=os.path.join(out, "slides-preview.pdf"), width="1920px", height="1080px", print_background=True)
        b.close()
    os.remove(tmp)
    with open(os.path.join(out, "speaker-notes.md"), "w", encoding="utf-8") as f:
        f.write(f"# Speaker notes: {deck['title']}\n\n")
        for i, (sid, n) in enumerate(notes, 1):
            f.write(f"## Slide {i} ({sid})\n\n{n}\n\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
