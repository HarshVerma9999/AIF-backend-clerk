---
tags:
  - data
---
The real file layouts the system must read. The formats are public, even though the trades are not.

- [[FIX execution report]]: a broker tells us a trade was done
- [[MT940 statement]]: a bank reports cash
- [[MT5 history report]]: a trading platform reports deals
- SWIFT MT515: a broker's trade confirmation to its client
- SWIFT MT548: settlement status, with [[Reason codes]]
- ISO 20022, such as camt.053: the newer XML messages
- Payment provider report: deposits and payouts, as CSV
- Client trade confirmation: regulation lists the fields it must hold, such as trading day and time, venue, instrument, buy or sell, quantity, unit price and total

Free sample files exist. An open-source MT940 reader ships with 51 sample statements, and the QuickFIX project publishes the FIX dictionaries.

Read by the [[Document reader]] and the [[Mapper agent]]. Who sends which file: [[What back offices use]]. Links in [[Sources]]. Up: [[Data plan]].
