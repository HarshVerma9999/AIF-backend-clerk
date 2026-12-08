---
tags:
  - data
  - mvp
---
Differences that look like breaks and are not. The simulator must plant each one, and the engine must not call it a break.

- **Pence and pounds**: a UK share price of 431.20 in pence is 4.312 in pounds. A simple check sees two prices 100 times apart ([[FIX execution report]]).
- **Server time**: every time in an MT5 report is on the broker's clock, often two or three hours ahead of UTC. The other side's file may be in UTC.
- **Lots and units**: 1.00 lot and 100,000 units can be the same trade.
- **Hedging and netting**: the same trades are listed as different positions, so two correct files can disagree.
- **Symbol names**: XAUUSD.m, GOLD and XAU/USD are one instrument ([[2 Understand]]).
- **Names in headers**: the MT5 report header carries the account owner's name. Remove it before files leave the team ([[Personal-data blanker]]).

Caught by the [[False-break filter]]. Planted by the [[Trade World Simulator]]. Seen for real in the [[Demo-account files]]. Up: [[Data plan]].
