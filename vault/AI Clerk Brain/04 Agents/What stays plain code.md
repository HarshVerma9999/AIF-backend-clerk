---
tags:
  - agents
  - mvp
---
Not everything should be an agent. These parts must give the same answer every time, so they are code or small trained models, never a language model.

- Matching ([[3 Match]], [[Pair scorer]])
- All arithmetic
- Thresholds and the [[Stated error limit]]
- Deadlines and calendars ([[Clocks and cut-offs]])
- Sending, booking and closing ([[Approval gate]])
- The [[Audit trail]]

Rule of thumb: if two runs could give two answers, it does not belong in the matching path.

Up: [[Agentic workflow]].
