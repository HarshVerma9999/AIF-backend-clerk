---
tags:
  - agents
  - mvp
---
The main agent. Given one break, it finds the cause.

- It works in a loop: think, use a tool, read the result, repeat.
- It uses only read tools ([[Agent tools]]): look up records, fees, payment details, calendars and the price at that time. All arithmetic is done by code.
- Its output is a fixed form: cause, evidence, confidence and suggested fix.
- It may answer not sure. That is a good answer.
- Its steps are shown to the user in the [[Agent trace]].

Checked by the [[Verifier agent]]. Function: [[5 Investigate]]. Up: [[Agentic workflow]].
