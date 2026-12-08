---
tags:
  - data
  - mvp
---
The real, public facts inside the simulator. Only the trades are made up.

- **Instruments**: the files that ESMA and the FCA publish, by ISIN ([[Reference data]])
- **Firm names**: GLEIF's list of legal names and other names, to train and test name matching
- **Prices**: one-minute prices from our own MT5 demo account, and daily reference rates ([[Market prices]])
- **Holidays**: the GOV.UK bank-holiday file and calendar libraries
- **How often trades fail**: [[Fail rates]]
- **File layouts**: the real standards and platform reports ([[File formats]])

Still made up: quantities, sides, accounts, fees, the names of firms and clients, and every break.

**Keep real firm names off the screen.** A made-up break beside a real bank's name says that bank made an error. Real names are for training and testing only. Demos use invented names.

Feeds the [[Trade World Simulator]]. Up: [[Data plan]].
