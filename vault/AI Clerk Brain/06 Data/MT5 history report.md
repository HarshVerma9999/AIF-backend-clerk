---
tags:
  - data
  - mvp
---
The first platform format we read ([[Data decisions]]). It is the account statement that MetaTrader 5 saves from the History tab, as HTML or Excel.

- Seven blocks: header, orders, deals, positions, working orders, summary and details
- A deal row holds fields such as time, deal number, symbol, type, direction, volume, price, order number, commission, swap, profit, balance and comment. Read the exact columns from your own export, because they can differ by version.
- An order is an instruction. A deal is an execution. A position is what you hold as a result.

**It is the trader's view.** At a broker, the back office works in the platform's Manager tool, and MT5 can also export straight to a database. So we ask our contact which reports or tables his desk really uses ([[Header-rows ask]]).

Read by the [[Mapper agent]] in [[2 Understand]]. Comes in through [[1 Connect]]. Made with the [[MT5 demo steps]]. Up: [[File formats]].
