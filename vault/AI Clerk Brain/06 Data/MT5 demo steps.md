---
tags:
  - data
  - mvp
---
Everyone follows the same steps, so the four sets of files can be tested as one.

## Set up, once
1. Install MetaTrader 5. It runs on Windows, and on a Mac with macOS 10.15.7 or later.
2. Open a demo account: File, then Open an Account. Choose the same broker server, pick the demo option, and fill in your own details.
3. Tick "Use hedge in trading". All four accounts need the same setting.
4. Write down four things: the server name, the hedge setting, the deposit currency and the server's clock. To find the clock, compare the time shown in Market Watch with UTC.

Which server? MetaQuotes, the maker of MT5, runs its own demo server, which is the simple choice. Better still, use the demo server of our contact's firm, if it offers one.

## Trade, over at least three days
Place 20 to 30 small trades in EURUSD, GBPUSD and USDJPY. Include each of these at least once:
- a market buy and a market sell
- a limit order that fills, and one that you cancel
- a position closed in two parts
- a position held overnight

Keep your own log as you go: the time, symbol, side, size, and what you meant to do. That log is the answer key for your file.

## Export
1. Open the Toolbox (View menu, or Ctrl+T) and go to the History tab. Right-click the list and choose All History. Right-click again and choose Report. Save it as HTML, and as Excel if your version offers it.
2. Open the Symbols window (View menu, or Ctrl+U). For each symbol, open the Bars tab, choose M1 and your dates, press Request, then Export Bars.
3. Name the files the same way, for example `mt5_yourname_history.html` and `bars_EURUSD_M1.csv`. Put them in one shared team folder, with your log and your four notes.

These steps make the [[Demo-account files]]. Read [[Known traps]] first. Up: [[Data plan]].
