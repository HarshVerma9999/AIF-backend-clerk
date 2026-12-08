---
tags:
  - agents
  - mvp
---
The conductor. A fixed map of steps (a state machine), not a free-roaming AI.

- Moves each case from step to step, and saves the state after every step.
- Enforces budgets: a limit on steps, time and cost for each case. Over budget means [[Three answers|not sure]].
- Stops at the [[Approval gate]] and waits for a person, for minutes or for days.
- Because every step is saved, any case can be replayed ([[Replay]]).

Built with LangGraph ([[Agent stack]]). Up: [[Agentic workflow]].
