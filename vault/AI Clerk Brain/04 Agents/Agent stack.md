---
tags:
  - agents
  - mvp
---
Free tools for the prototype. Decision: use LangGraph.

- **LangGraph** runs the [[Orchestrator]]. It saves the state after each step, and can pause for a person and resume later.
- **Ollama** runs the [[Local LLM]] on our own machines, so no data leaves and nothing is paid.
- **Pydantic** keeps every agent output in a fixed form.
- **A tool server (MCP)** exposes the [[Agent tools]].
- **SQLite** stores the saved states and the [[Audit trail]] in the demo.

Fallback if LangGraph slows us down: a plain Python loop does the same job for one agent.

Up: [[Agentic workflow]]. Screen side: [[UI stack]].
