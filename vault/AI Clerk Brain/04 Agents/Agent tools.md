---
tags:
  - agents
  - mvp
---
Agents can only do what their tools allow. There are three groups.

- **Read tools** (free to use): get record, get document fields, get fee schedule, get payment details, get calendar, get price at a time, search rulebook, similar past cases, calculator
- **Draft tools** (free to use): draft message, propose correction
- **Act tools** (locked): send message, apply correction, close break. Only the [[Orchestrator]] may call these, and only after the [[Approval gate]].

Tools are served through one tool server ([[Agent stack]]), so the same tools work with any model. Data behind the tools: [[Reference data]], [[Market prices]].
