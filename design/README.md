# Screen designs

Four screens, drawn on 24 November 2026 with simulated data and the working name "Counterfoil".
Live version (press Play on a screen to see it run): https://claude.ai/artifact/GimaUoA8xUrugHBJE4rnRW

| Screen | Source file | Pictures in `screenshots/` |
|---|---|---|
| Terminal: live day | `source/Main.dc.html` | `01-terminal-live-day.png`, `…-stop-switch-on.png`, `…-phone.png` |
| Case view: one break | `source/Case.dc.html` | `02-case-view.png`, `…-approved.png`, `…-phone.png` |
| Trust and replay | `source/Trust.dc.html` | `03-trust-and-replay.png`, `…-phone.png` |
| Website | `source/Website.dc.html` | `04-website-full.png`, `…-hero.png`, `…-part-1/2/3.png`, `…-break-demo.png`, `…-break-demo-crop.png`, `…-phone.png`, `…-phone-top.png` |

`source/canvas.json` places the four screens on one canvas.

What is in the MVP and what is not, from the note on the canvas: in the MVP are the funnel, break queue, live blotter, agent trace, case view, approval and accuracy. Planned for v1 are the full deadline strip, autonomy levels and plain-language questions.

The source files are written for Claude's design canvas, which has its own runtime. They are a picture of what to build, not code to ship. The real front end will be written fresh. The pictures were drawn by `tools/design-preview/render.py`.

Rule for any demo screen: no real firm names.
