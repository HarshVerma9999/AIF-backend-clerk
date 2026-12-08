---
tags:
  - data
  - mvp
---
Real files we make ourselves. Free demo trading accounts produce real platform reports at live prices, with nobody's private data in them. They are our first real test set.

- Four of us, four demo accounts, four "clients" on a real platform
- How to make them, the same way each: [[MT5 demo steps]]
- What comes out: the [[MT5 history report]] and one-minute prices
- What they teach us: [[Known traps]]
- An idea to try: place the same trades on a second demo account at another broker. One account plays the client, the other plays the hedge. The small differences between them are natural, not planted.
- Shares side, optional: an Alpaca paper account gives fills through an API. It trades US shares, not UK ones.

Limits: demo fills are cleaner than live ones, and nobody books a wrong trade by accident in a demo. Real breaks still come only from a real firm ([[Partner data ladder]]).

Used as test data only ([[Train on simulated, test on real]]). Up: [[Data plan]].
