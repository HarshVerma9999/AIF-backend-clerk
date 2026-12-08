---
tags:
  - data
---
How a bank reports the cash on an account.

Every value below is made up. The statement was checked with an open-source MT940 reader.

```text
:20:STMT20261112
:25:GB00EXAMPLECLIENT001
:28C:00316/001
:60F:C261111GBP1250000,00
:61:2611121112C48210,50NTRFPSP-BATCH-7731//BK99120045
:86:PSP PAYOUT BATCH 7731 CLIENT DEPOSITS
:61:2611121112C10000,00NTRFACC0042 DEP//BK99120051
:86:CLIENT DEPOSIT ACC0042
:61:2611121112D2500,00NTRFWD-88213//BK99120077
:86:CLIENT WITHDRAWAL ACC0017
:62F:C261112GBP1305710,50
```

- **:25:** the account
- **:60F:** opening balance: credit, 11 Nov 2026, GBP 1,250,000.00. The comma is the decimal mark
- **:61:** one movement: dates, in (C) or out (D), amount, type, our reference, then the bank's
- **:86:** free text about the movement above it. Often the only clue to which client paid
- **:62F:** closing balance: 1,250,000.00 + 48,210.50 + 10,000.00 − 2,500.00 = 1,305,710.50

For a broker this is one side of the daily client-money check. The other side is what the trading platform says clients are owed ([[Broker pack]]).

Up: [[File formats]].
