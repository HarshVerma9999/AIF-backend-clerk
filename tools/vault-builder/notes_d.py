# Vault notes, part D: the data plan (round three, 24 November 2026).
from notes_a import N

D = "06 Data"
M = "05 Models"

# ---------------------------------------------------------------- hub
N(D, "Data plan", ["data", "hub"], """
Where the data comes from. No one publishes real trade breaks, so we build the data in four layers.

1. Real public facts: [[Real backbone]]
2. Simulated trades: the [[Trade World Simulator]] with [[Planted breaks]]
3. Real files we make ourselves: [[Demo-account files]]
4. A partner's files, later: [[Partner data ladder]]

- What the files look like: [[File formats]]
- What offices really use: [[What back offices use]]
- How we stay honest: [[Train on simulated, test on real]], [[Real or fake check]], [[Public datasets]]
- Real errors as tests: [[Named incident tests]]
- What is settled: [[Data decisions]]

Cost: 0 dollars. Honest limit, unchanged: this proves the engine. Proving the business needs a firm's own files ([[Design partners]]).

The long version is the third tab of the [[Blueprint doc]]. Up: [[Data]].
""")

# ---------------------------------------------------------------- layer 1
N(D, "Real backbone", ["data", "mvp"], """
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
""")

N(D, "Fail rates", ["data", "mvp"], """
Real numbers on failed settlements. We use them to set how often the simulator makes a trade fail, instead of guessing.

- **EU**: for shares in 2024, 7.2% of settlement instructions at central depositories failed, or 5.7% by value (ESMA risk report).
- **US**: the SEC publishes the shares that failed to deliver, per security and day, twice a month. It is a running balance, not each day's new fails.

The SEC files are real data that could train the [[Fail forecaster]] in #v1. They cover the US market, not the EU or the UK.

Related: [[Settlement fail]], [[Planted breaks]]. Links in [[Sources]]. Up: [[Real backbone]].
""")

# ---------------------------------------------------------------- layer 3
N(D, "Demo-account files", ["data", "mvp"], """
Real files we make ourselves. Free demo trading accounts produce real platform reports at live prices, with nobody's private data in them. They are our first real test set.

- Four of us, four demo accounts, four "clients" on a real platform
- How to make them, the same way each: [[MT5 demo steps]]
- What comes out: the [[MT5 history report]] and one-minute prices
- What they teach us: [[Known traps]]
- An idea to try: place the same trades on a second demo account at another broker. One account plays the client, the other plays the hedge. The small differences between them are natural, not planted.
- Shares side, optional: an Alpaca paper account gives fills through an API. It trades US shares, not UK ones.

Limits: demo fills are cleaner than live ones, and nobody books a wrong trade by accident in a demo. Real breaks still come only from a real firm ([[Partner data ladder]]).

Used as test data only ([[Train on simulated, test on real]]). Up: [[Data plan]].
""")

N(D, "MT5 demo steps", ["data", "mvp"], """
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
""")

N(D, "MT5 history report", ["data", "mvp"], """
The first platform format we read ([[Data decisions]]). It is the account statement that MetaTrader 5 saves from the History tab, as HTML or Excel.

- Seven blocks: header, orders, deals, positions, working orders, summary and details
- A deal row holds fields such as time, deal number, symbol, type, direction, volume, price, order number, commission, swap, profit, balance and comment. Read the exact columns from your own export, because they can differ by version.
- An order is an instruction. A deal is an execution. A position is what you hold as a result.

**It is the trader's view.** At a broker, the back office works in the platform's Manager tool, and MT5 can also export straight to a database. So we ask our contact which reports or tables his desk really uses ([[Header-rows ask]]).

Read by the [[Mapper agent]] in [[2 Understand]]. Comes in through [[1 Connect]]. Made with the [[MT5 demo steps]]. Up: [[File formats]].
""")

N(D, "Known traps", ["data", "mvp"], """
Differences that look like breaks and are not. The simulator must plant each one, and the engine must not call it a break.

- **Pence and pounds**: a UK share price of 431.20 in pence is 4.312 in pounds. A simple check sees two prices 100 times apart ([[FIX execution report]]).
- **Server time**: every time in an MT5 report is on the broker's clock, often two or three hours ahead of UTC. The other side's file may be in UTC.
- **Lots and units**: 1.00 lot and 100,000 units can be the same trade.
- **Hedging and netting**: the same trades are listed as different positions, so two correct files can disagree.
- **Symbol names**: XAUUSD.m, GOLD and XAU/USD are one instrument ([[2 Understand]]).
- **Names in headers**: the MT5 report header carries the account owner's name. Remove it before files leave the team ([[Personal-data blanker]]).

Caught by the [[False-break filter]]. Planted by the [[Trade World Simulator]]. Seen for real in the [[Demo-account files]]. Up: [[Data plan]].
""")

# ---------------------------------------------------------------- formats
N(D, "File formats", ["data"], """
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
""")

N(D, "FIX execution report", ["data"], """
How a broker tells us a trade was done. It is one line of tag=value pairs. A real message separates the pairs with an invisible character, shown here as a bar.

Every value below is made up. The message was checked against the FIX 4.4 dictionary.

```text
8=FIX.4.4|9=261|35=8|49=BROKERX|56=OURFIRM|34=215|52=20261112-14:03:22.118|37=ORD48213|11=CL4821|17=EX990114|150=F|39=2|1=ACC0042|55=EXMP|48=GB00EXAMPLE2|22=4|54=1|38=5000|32=5000|31=431.20|151=0|14=5000|6=431.20|15=GBX|60=20261112-14:03:22.101|75=20261112|64=20261116|30=XLON|10=073|
```

- **35=8**: an execution report
- **150=F and 39=2**: a trade, and the order is fully filled
- **54=1**: a buy
- **32 and 31**: quantity and price of this fill, 5,000 at 431.20
- **15=GBX**: the price is in pence
- **48 and 22=4**: the instrument, as an ISIN (a made-up one)
- **60**: the time of the trade, in UTC
- **75 and 64**: trade date and settlement date, two working days apart
- **30=XLON**: it traded on the London Stock Exchange
- **17**: the broker's own id for this fill

The pence trap sits in tag 15 ([[Known traps]]). The trade itself is fine: 5,000 × 431.20p = £21,560.00.

Up: [[File formats]].
""")

N(D, "MT940 statement", ["data"], """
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
""")

N(D, "Reason codes", ["data", "mvp"], """
The industry already has words for what went wrong. The MT548 settlement status message carries a reason code. We use these codes as labels on our [[Planted breaks]].

Unmatched:
- **DQUA**: the quantity differs
- **DDAT**: the settlement date differs
- **DSEC**: the instrument differs
- **CMIS**: no matching instruction was found

Failing:
- **LACK**: not enough securities
- **MONY**: not enough money

They sit beside our own [[Break types]] and feed the [[Break classifier]]. Related: [[Settlement fail]]. Up: [[File formats]].
""")

N(D, "What back offices use", ["data"], """
A back office mostly matches files that other firms send it, in a few standard formats, with a lot of Excel and email around them.

**Shares desk**
- Own order system: the trade blotter, as a CSV export or FIX messages
- Broker: a confirmation of each trade, as FIX, SWIFT MT515 or a PDF by email
- Custodian: the status of each settlement (MT548), and statements of holdings and movements (MT535 to MT537)
- Bank: the cash statement, as MT940 or camt.053

**FX and CFD desk**
- Trading platform: client deals, positions and balances ([[MT5 history report]])
- Liquidity provider: fills of the hedge trades, and a daily statement
- Payment providers: deposits and withdrawals, as a CSV report
- Bank: the cash statement

**Tools**: Excel first. In a 2025 survey of 250 senior managers at US asset managers, hedge funds and capital-markets firms, 57% ran reconciliation in spreadsheets, alone or mixed with older systems (AutoRek). Around Excel sit shared mailboxes, web portals and, at larger firms, a reconciliation system ([[Competitors]]).

Part of this is common practice that we have not sourced. Our contact should confirm it ([[Header-rows ask]]).

Why it hurts: [[Manual work today]]. The layouts: [[File formats]]. It all comes in through [[1 Connect]]. Up: [[Data plan]].
""")

# ---------------------------------------------------------------- layer 4
N(D, "Header-rows ask", ["data", "mvp"], """
The easiest real thing to ask a firm for. Column names hold little or no client data.

Ask our contact for three things:
1. The header row of each daily file, with no data rows
2. His list of break types, with a rough count of each per day
3. One blanked-out confirmation or statement for each layout he receives

His firm uses MT5, so also ask: which Manager reports or database tables does the desk use, and what are their column names?

Two more questions: what difference in price or amount is small enough to ignore? What are the daily deadlines?

He should ask his firm before sharing anything. This is step 1 of the [[Partner data ladder]].

The answers shape the [[Mapper agent]] and the [[Break types]]. Tracked in [[Open decisions]]. Up: [[Data plan]].
""")

N(D, "Partner data ladder", ["data"], """
How to get a firm's real files safely: ask for a little at a time, and let nothing with a client's name leave the firm.

1. **Header rows and break types**: only column names and category names leave ([[Header-rows ask]])
2. **One blanked-out document per layout**: layouts with the values removed ([[Personal-data blanker]])
3. **They run our small script on their own computer**: only totals leave ([[Totals-only script]])
4. **[[Shadow mode]] on their machine**: nothing leaves. The engine runs inside the firm, on a [[Local LLM]]

Steps 1 to 3 belong to [[Phase 1 Discover the customer]]. Step 4 is [[Phase 2 MVP with design partners]].

Rules: client names and account numbers are personal data. The firm decides what may leave, not us. No partner data goes to a hosted AI model. This is not legal advice.

It leads to [[Design partners]]. Up: [[Data plan]].
""")

N(D, "Totals-only script", ["data", "v1"], """
A small script that a partner runs on his own computer. It reads his files and writes out totals only: how many records, how many breaks of each kind, which formats and date styles appear. No rows and no names leave the firm.

We use the totals to set the simulator's rates ([[Real backbone]], [[Planted breaks]]).

Step 3 of the [[Partner data ladder]]. Up: [[Data plan]].
""")

N(D, "Personal-data blanker", ["data", "v1"], """
A small tool that blanks out names, account numbers and other personal data in a document before a partner shares it.

- We test it first on a public set of 55,940 generated finance documents with the personal data marked ([[Public datasets]]).
- We also use it on our own [[Demo-account files]] before they leave the team, because the report header carries the owner's name ([[Known traps]]).

Step 2 of the [[Partner data ladder]]. Up: [[Data plan]].
""")

# ---------------------------------------------------------------- honesty
N(D, "Train on simulated, test on real", ["data", "mvp"], """
The rule that stops us fooling ourselves. A model trained and tested on our own simulator can score very high and still fail on a real file.

- **Real files are for testing first**: the [[Demo-account files]] now, a partner's files later.
- **Two people, two halves**: one of us writes the code that plants breaks, another writes the matcher. Neither reads the other's code before the test ([[Team plan]]).
- **Hold things out**: some layouts, some counterparties and one whole break type never appear in training ([[Held-out layouts]]).
- **Two numbers, never one**: the simulated score and the real score are reported side by side ([[Proof numbers]]).

Works with the [[Locked test set]] and the [[Real or fake check]]. Up: [[Data plan]].
""")

N(D, "Real or fake check", ["data", "mvp"], """
A test of the simulator itself. Train a small model to tell simulated records from real ones.

- If it finds that easy, the simulator is unrealistic. Fix what gave it away, then test again.
- If it cannot tell them apart, results on simulated data mean more.

The real records come from the [[Demo-account files]]. It tests the [[Trade World Simulator]]. Up: [[Data plan]].
""")

N(D, "Public datasets", ["data"], """
Free sets that help, though none of them holds real trade breaks.

- **FATURA**: 10,000 generated invoice images from 50 templates. One of its test set-ups holds whole templates out of training, like our [[Held-out layouts]].
- **DocILE**: 6,680 labelled real business documents. A quarter of its test set uses layouts absent from training.
- **Gretel finance documents**: 55,940 generated documents in seven languages, with the personal data marked. Trade confirmations are one of the types. For the [[Personal-data blanker]].
- **Enron emails**: about 500,000 real business emails. Realistic language for the [[Intake agent]] and the [[Drafter agent]]. It is real people's mail, so handle it with care.
- **SEC fails-to-deliver files** and **ESMA reports**: see [[Fail rates]].
- **DTCC public swap data**: real trade records for US-reported derivatives. Not spot FX or shares.

FATURA and DocILE give the [[Document reader]] a public yardstick, so our score can sit beside published ones. Links in [[Sources]]. Up: [[Data plan]].
""")

N(D, "Named incident tests", ["data", "mvp"], """
Three real errors that a simple check would have flagged. Each becomes a named test.

- **Quantity and price swapped**: in 2005 a Mizuho Securities trader meant to sell 1 share at 610,000 yen and entered 610,000 shares at 1 yen. It cost the firm 40 billion yen.
- **Wrong unit**: in 2018 Samsung Securities paid a dividend of 1,000 shares per share instead of 1,000 won. That created about 2.8 billion shares that did not exist.
- **Wrong amount**: in 2020 Citibank meant to send about 7.8 million dollars of interest on a Revlon loan and sent about 900 million.

Run by the [[Anomaly watch]] inside the [[Sentinel]]. They sit beside the [[Twelve simulations]]. Links in [[Sources]]. Up: [[Data plan]].
""")

# ---------------------------------------------------------------- decisions
N(D, "Data decisions", ["data", "decision"], """
Decided on 24 November 2026.

- **Platform**: MetaTrader 5. The [[MT5 history report]] is the first platform format we read.
- **Order of work**: shares stay the main course story ([[Securities pack]]). MT5 [[Demo-account files]] are the first real test.
- **What moves**: one piece of the [[Broker pack]] comes into [[Phase 0 Prove the engine]]: reading an MT5 history report. The rest of the broker pack still waits for the [[Customer interviews]].

Still open:
- [ ] Will our contact share header rows? ([[Header-rows ask]])
- [ ] Who writes the break planter, and who writes the matcher? Two different people. This waits for the [[Team plan]].

Every other open item is in [[Open decisions]]. Up: [[Data plan]].
""")

# ---------------------------------------------------------------- 05 Models
N(M, "OCBC paper", ["models"], """
Published support for our error-limit method, and a reminder that the method is not ours alone.

In September 2026 a research team at the bank OCBC described a confidence layer and a conformal gate for reading financial documents.

- With a 10% error target, the model's own confidence let only 0.1% to 7% of fields through without a person.
- Their method let 49% to 72% through and stayed within the target.
- A brand-new layout gave the weakest signal, so those fields went to a person. That is our rule too ([[Three answers]]).

What it means for us: the [[Stated error limit]] is a credible promise. Our difference is applying it to matching trades and breaks, with our numbers in the open ([[Differentiation]]).

We read the abstract page, not the full paper. It uses [[Conformal prediction]] and [[Calibration]], and it was tested on sets listed in [[Public datasets]]. Up: [[Models]].
""")
