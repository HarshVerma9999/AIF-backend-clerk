# Data plan: real and synthetic

Nov 24, 2026 · @Harsh

## Bottom line

No one publishes real trade breaks, so we build the data in four layers: real public facts, simulated trades, real files from demo accounts, and a partner's files later.

**Decided on 24 November.** MetaTrader 5 is the first platform we read. Shares stay the main course story, and MT5 demo files are the first real test.

- **Public and free:** the file formats, the list of instruments, firms' legal names, prices, holidays, and regulators' totals on failed settlements.

- **Private everywhere:** each firm's own trades, confirmations and breaks. I searched and found only sets with made-up breaks.

- **Real files we can make now:** free demo trading accounts produce real platform reports at live prices, with nobody's private data in them.

- **The easiest real thing to ask your contact for:** the header rows of his daily files, with no data rows.

- **Honest limit, unchanged:** this proves the engine. Proving the business still needs a firm's own files, in shadow mode.

- **Cost:** \$0.

## What is public and what is not

The formats and the facts around a trade are public. The trades themselves are not.

| What we need                                    | Public?                                                           | What we do                                                    |
|-------------------------------------------------|-------------------------------------------------------------------|---------------------------------------------------------------|
| File formats and templates                      | Yes. The standards and vendor guides are open to read             | Use the real ones                                             |
| Instruments, firm identities, holidays          | Yes, from official bodies                                         | Use the real ones                                             |
| Market prices                                   | Yes for testing. Licences limit showing them in a product we sell | Real prices in the prototype, the customer's own prices later |
| How often settlements fail                      | Only as totals from regulators                                    | Set the simulator's rates from them                           |
| One firm's trades, confirmations and statements | No                                                                | Simulate them, and make our own with demo accounts            |
| Breaks and how they were fixed                  | No                                                                | Plant them with an answer key. Real ones come from a partner  |
| Real confirmation documents                     | Almost none. Interactive Brokers, for one, shows samples          | Design our own layouts from what real ones must contain       |

The public projects and datasets I found all use made-up breaks. [One of them](https://github.com/hkbuttar/ReconEngine) takes about 11,000 real crypto trades and still plants its mismatches, because firms keep real ones private. I did not find a public benchmark for trade breaks. That is not proof that none exists.

## What back offices really use

A back office mostly matches files that other firms send it, in a few standard formats, with a lot of Excel and email around them.

The message types and report formats below come from the standards bodies' and vendors' own pages. The parts marked \* are common practice that I have not sourced. Your contact can confirm what his desk really gets.

| Desk       | Who sends it              | What arrives                                                                                                                                   | Usual format                                                                                                                    |
|------------|---------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------|
| Shares     | Our own order system \*   | The trade blotter: what we think we did                                                                                                        | CSV export, or FIX messages                                                                                                     |
| Shares     | The broker                | A [confirmation](https://www.iso20022.org/15022/uhb/finmt515.htm) of each trade                                                                | FIX, SWIFT MT515, or a PDF by email \*                                                                                          |
| Shares     | The custodian             | The [status](https://www.iso20022.org/15022/uhb/mt548-12-field-24b.htm) of each settlement, with a reason code when it is unmatched or failing | SWIFT MT548                                                                                                                     |
| Shares     | The custodian             | Statements of holdings, movements and pending items                                                                                            | SWIFT MT535, MT536 and MT537                                                                                                    |
| Both       | The bank                  | The cash statement                                                                                                                             | SWIFT MT940, or camt.053 in XML                                                                                                 |
| FX and CFD | The trading platform      | Client deals, positions and balances                                                                                                           | [MetaTrader report](https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report), saved as HTML or Excel       |
| FX and CFD | The liquidity provider \* | Fills of the hedge trades, and a daily statement                                                                                               | FIX, CSV or PDF                                                                                                                 |
| FX and CFD | Payment providers         | Deposits and withdrawals, batch by batch                                                                                                       | [CSV settlement report](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report) |

**The industry already has words for what went wrong.** The MT548 status message carries a reason code. For an unmatched trade: DQUA (the quantity differs), DDAT (the settlement date differs), DSEC (the instrument differs), CMIS (no matching instruction was found). For a failing one: LACK (not enough securities), MONY (not enough money). We can use these codes as the labels on our planted breaks.

**Tools on the desk**

- **Excel.** In a survey published in February 2025, 250 senior managers at US asset managers, hedge funds and capital-markets firms were asked how they reconcile. 57% used spreadsheets, alone or mixed with in-house and older systems ([AutoRek, reported by Financial IT](https://financialit.net/news/data/four-five-firms-are-breaking-point-reconciliation-data-volumes-new-study-finds)). In [Kani's 2025 survey](https://kanipayments.com/blog/payment-reconciliation/) of payments firms, 56% still relied on spreadsheets. Both surveys come from firms that sell reconciliation software.

- **Email, portals and a reconciliation system.** Shared mailboxes for confirmations and chasers, web portals where people download files by hand, and at larger firms a reconciliation system (the main tab names the vendors). I have not sourced these three this round.

**Three things to ask your contact for**

They hold little or no client data. He should still ask his firm before sharing.

1.  The header row of each daily file, with no data rows.

2.  His list of break types, with a rough count of each per day.

3.  One blanked-out confirmation or statement for each layout he receives.

Two questions go with them, now that we know the platform is MT5. What difference in price or amount is small enough to ignore? What are the daily deadlines?

## What the files look like

Two examples in real formats. Every value is made up, and each example was checked with open-source software that reads the format.

**A broker confirms a trade: a FIX execution report**

8=FIX.4.4\|9=261\|35=8\|49=BROKERX\|56=OURFIRM\|34=215\|52=20261112-14:03:22.118\|37=ORD48213\|11=CL4821\|17=EX990114\|150=F\|39=2\|1=ACC0042\|55=EXMP\|48=GB00EXAMPLE2\|22=4\|54=1\|38=5000\|32=5000\|31=431.20\|151=0\|14=5000\|6=431.20\|15=GBX\|60=20261112-14:03:22.101\|75=20261112\|64=20261116\|30=XLON\|10=073\|

The message is one line of tag=value pairs. A real message separates the pairs with an invisible character, shown here as a bar.

| Tag        | Meaning                                   | In this message                                 |
|------------|-------------------------------------------|-------------------------------------------------|
| 35         | Message type                              | 8, an execution report                          |
| 150 and 39 | What happened, and the state of the order | F and 2: a trade, and the order is fully filled |
| 54         | Side                                      | 1, a buy                                        |
| 32 and 31  | Quantity and price of this fill           | 5,000 at 431.20                                 |
| 15         | Currency                                  | GBX, a market code for pence                    |
| 48 and 22  | The instrument, and the kind of code used | An ISIN (a made-up one)                         |
| 60         | Time of the trade, in UTC                 | 12 Nov 2026, 14:03:22                           |
| 75 and 64  | Trade date and settlement date            | 12 Nov and 16 Nov, two working days apart       |
| 30         | Where it traded                           | XLON, the London Stock Exchange                 |
| 17         | The broker's own id for this fill         | EX990114                                        |

**A false break hides in tag 15.** The price is in pence. If our own record holds 4.312 in pounds, a simple check sees two prices 100 times apart. The trade is fine: 5,000 × 431.20p = £21,560.00. The simulator must plant this case, and the engine must not call it a break.

**A bank reports cash: an MT940 statement**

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

| Line  | Meaning                                                                      | In this statement                                                    |
|-------|------------------------------------------------------------------------------|----------------------------------------------------------------------|
| :25:  | The account                                                                  | A client-money account (made up)                                     |
| :60F: | Opening balance                                                              | Credit, 11 Nov 2026, GBP 1,250,000.00. The comma is the decimal mark |
| :61:  | One movement: dates, in or out, amount, type, our reference, then the bank's | Two credits (C) and one debit (D)                                    |
| :86:  | Free text about the movement above it                                        | Often the only clue to which client paid                             |
| :62F: | Closing balance                                                              | 1,250,000.00 + 48,210.50 + 10,000.00 − 2,500.00 = 1,305,710.50       |

For a broker, this is one side of the daily client-money check. The other side is what the trading platform says clients are owed.

**A platform reports deals: MetaTrader 5.** The [history report](https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report) has seven blocks: header, orders, deals, positions, working orders, summary and details. Each deal row holds [fields](https://www.mql5.com/en/articles/5436) such as time, deal number, symbol, type, direction, volume, price, order number, commission, swap, profit, balance and comment.

**Where each format is described**

| Format                      | What it is for                               | Where to read it                                                                                                                                                                                                  |
|-----------------------------|----------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| FIX 4.4                     | Orders, fills, allocations and confirmations | [QuickFIX dictionary](https://github.com/quickfix/quickfix): 93 message types in one machine-readable file                                                                                                        |
| SWIFT MT515                 | A broker's trade confirmation to its client  | [ISO 15022 field list](https://www.iso20022.org/15022/uhb/finmt515.htm)                                                                                                                                           |
| SWIFT MT548                 | Settlement status and reason codes           | [ISO 15022 code list](https://www.iso20022.org/15022/uhb/mt548-12-field-24b.htm)                                                                                                                                  |
| ISO 20022, such as camt.053 | The newer XML messages                       | [ISO 20022 catalogue](https://www.iso20022.org/iso-20022-message-definitions): reports, schemas, and examples where the author supplied them                                                                      |
| MT940                       | A bank's cash statement                      | [ING's sample file](https://assets.ing.com/m/33b5fb41d9d72026/original/Sample-Files-MT940.pdf) shows 11 payment types. An [open-source reader](https://github.com/WoLpH/mt940) ships with 51 sample statements    |
| Payment provider report     | Deposits and payouts                         | [Adyen's column list](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report)                                                                                     |
| Client trade confirmation   | The fields a firm must send its client       | [Article 59 of EU Regulation 2017/565](https://legislation.gov.uk/eur/2017/565/chapter/III/section/4): trading day and time, order type, venue, instrument, buy or sell, quantity, unit price, total, commissions |

The UK's version of that last rule is in the FCA Handbook, at COBS 16A.3. I could not open that page to check it line by line.

## Where to get real data

Everything here is free to get. The last column says what I could confirm about each one.

**Reference facts**

| Source                                                                                                                                                                        | What it gives                                                             | Our use                                             | Licence                                                               |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|-----------------------------------------------------|-----------------------------------------------------------------------|
| [ESMA's instrument files](https://www.esma.europa.eu/node/93834) and the [FCA's UK version](https://www.fca.org.uk/publication/systems-information/fca-firds-tech-spec_0.pdf) | The instruments active on EU and UK trading venues, by ISIN               | The simulator's list of instruments                 | Official public files. I did not read the reuse terms                 |
| [GLEIF](https://www.gleif.org/en/meta/lei-data-terms-of-use)                                                                                                                  | Legal entity identifiers, with each firm's legal name and its other names | Real name variants, to train and test name matching | CC0, so free for any use. We must not suggest GLEIF backs our product |
| [OpenFIGI](https://www.openfigi.com/api/documentation)                                                                                                                        | Maps an ISIN, ticker, SEDOL or CUSIP to one identifier                    | "Same instrument, different code" cases             | Free API. 25 requests a minute without a key                          |
| [GOV.UK bank holidays](https://api.gov.uk/gds/bank-holidays/)                                                                                                                 | UK bank holidays as one JSON file                                         | Settlement dates and deadlines                      | Public government endpoint                                            |

**Prices**

| Source                                                                                            | What it gives                                                                                      | Our use                                                 | Licence                                                 |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------|---------------------------------------------------------|---------------------------------------------------------|
| A [MetaTrader 5 demo account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open) | One-minute bars and ticks for a symbol, exported as CSV from the Symbols window                    | Check a trade's price against the market at that minute | Comes with the demo. The broker's own terms apply       |
| [Frankfurter](https://frankfurter.dev)                                                            | Daily reference exchange rates                                                                     | Value every break in one currency                       | Free, no key. Already in the plan                       |
| [Deutsche Börse delayed data](https://mds.deutsche-boerse.com/mds-en/real-time-data/Delayed-data) | Real Xetra trades, 15 minutes late, as JSON. Files stay up until midnight of the next business day | Real share trades for the equity side, if we want them  | Free of charge. Read their data usage declaration first |

One-minute prices are enough for our checks. Free tick downloads such as Dukascopy's are popular. We do not need ticks, and I could not confirm their terms.

**Real statistics, to set the simulator's rates**

| Source                                                                                                           | What it gives                                                                                                       | Our use                                                   | Limits                                                                                                       |
|------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| [ESMA risk report](https://www.esma.europa.eu/sites/default/files/2025-09/ESMA50-1949966494-3846_TRV_2_2025.pdf) | EU settlement fails. For shares in 2024, 7.2% of instructions at central depositories failed, or 5.7% by value      | How often a simulated trade fails to settle               | Totals only, no single trades                                                                                |
| [SEC fails-to-deliver files](https://www.sec.gov/data/foiadocsfailsdatahtm)                                      | US shares that failed to deliver, per security and settlement date, from 2004 to October 2026, posted twice a month | Real fail patterns. Could train the fail forecaster in v1 | US market. A running balance, not each day's new fails                                                       |
| [DTCC public swap data](https://pddata.dtcc.com/ppd/cftcdashboard)                                               | Trades reported under US rules, FX derivatives included, as CSV files                                               | See what real trade records look like                     | Derivatives, not spot FX or shares. I could not open DTCC's help page, so this row rests on a search extract |

**Documents and email, for the reader and the drafter**

| Source                                                                                                  | What it gives                                                                                                                                            | Our use                                                                    | Note                                                                         |
|---------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|------------------------------------------------------------------------------|
| [FATURA](https://arxiv.org/abs/2311.11856)                                                              | 10,000 invoice images built from 50 templates. One of its test set-ups holds whole templates out of training                                             | Practise the "layout never seen" test, and compare with published scores   | Invoices, not trade confirmations. Generated, not real                       |
| [DocILE](https://arxiv.org/pdf/2302.05658.pdf)                                                          | 6,680 labelled real business documents, 100,000 generated ones and about 932,000 unlabelled. A quarter of its test set uses layouts absent from training | The same test on real documents                                            | Invoices and orders. The paper states no licence                             |
| [Gretel finance documents](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual) | 55,940 generated finance documents in seven languages, with personal data marked. Trade confirmations are one of the types                               | Test the tool that blanks out personal data before a partner shares a file | Apache 2.0. Generated, not real                                              |
| [Enron emails](https://www.cs.cmu.edu/~enron/)                                                          | About 500,000 real business emails from about 150 people                                                                                                 | Realistic email language for the intake agent and the drafter              | Public, but real people's mail. Its host asks users to respect their privacy |

## The mix: real backbone, simulated trades

Real facts go in, the simulator makes the trades, and every planted problem is written to an answer key.

<img src="./images-03-data-plan-real-and-synthetic/media/image1.png" style="width:6in;height:2.98214in" alt="Data mix · real inputs, one simulator, two test paths" />

Data mix · real inputs, one simulator, two test paths

Shaded boxes hold real data. The simulator is the only made-up part, and the real files at the bottom left test the engine without it.

**How one simulated trade is made**

1.  Pick a real instrument and a real minute of a real trading day.

2.  Make a trade at that minute's real price, and write it to the true record.

3.  Write our side's file and their side's file from the true record, each in its real format.

4.  Add ordinary noise: another reference number, a name spelt differently, pence for pounds, a later time stamp.

5.  In a small share of trades, plant a real problem and write its cause to the answer key.

6.  Take the size of that share from real statistics where they exist, and say so where we guessed.

For documents, [Augraphy](https://github.com/sparkfish/augraphy) makes a clean page look printed, faxed or scanned. It is open source under the MIT licence.

**Real or made up, part by part**

| Part of a record                      | Real or made up                                 | Comes from                                  |
|---------------------------------------|-------------------------------------------------|---------------------------------------------|
| Instrument, ISIN, venue, currency     | Real                                            | ESMA and FCA files                          |
| Price at the minute of the trade      | Real                                            | MetaTrader export, or exchange delayed data |
| Trade date, settlement date, holidays | Real calendar                                   | GOV.UK file and calendar libraries          |
| File layout and field names           | Real                                            | The standards and platform reports          |
| Names of firms and clients            | Made up, in the style of real names             | Patterns from GLEIF                         |
| Quantity, side, account, fees         | Made up                                         | The simulator                               |
| Breaks and their causes               | Made up, at real rates where a real rate exists | The simulator, with ESMA's figures          |

**Keep real firm names off the screen.** A made-up break shown beside a real bank's name says that bank made an error. Use GLEIF's real names to train and test name matching, and invented names in every demo.

## Real files we can make now

Free demo accounts give us real platform files at live prices, with nobody's private data in them.

- **FX and CFD side.** Each of you opens a [MetaTrader 5 demo account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open) and places 20 to 30 small trades over a few days. Export the history report and the one-minute prices. That makes four "clients" on a real platform.

- **Client side against hedge side.** Place the same trades on a second demo account at another broker. One account plays the client, the other plays the hedge. The two records will differ a little in price, time and symbol name. Those differences are natural, not planted. I have not tried this yet.

- **Shares side.** An [Alpaca paper account](https://docs.alpaca.markets/docs/paper-trading) is free and open to anyone with an email address. It returns fills through an API, and it fills orders in parts about 10% of the time. It trades US shares, not UK ones.

- **Layout reference.** Interactive Brokers links to [sample statements and trade confirmation reports](https://www.interactivebrokers.com/en/whyib/reporting.php?menu=B) on its site. Its own reports export as text or XML.

Two limits. Demo fills are cleaner than live ones: Alpaca says its paper account leaves out delay-related slippage, regulatory fees and dividends. And nobody books a wrong trade by accident in a demo, so real breaks still come only from a real firm.

## Making the MT5 demo files

All four of you follow the same steps, so the four sets of files can be tested as one.

**Set up, once**

1.  Install MetaTrader 5. It runs on Windows, and on a [Mac](https://www.metatrader5.com/en/terminal/help/start_advanced/install_mac) with macOS 10.15.7 or later.

2.  [Open a demo account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open): File, then Open an Account. Choose the same broker server, pick the demo option, and fill in your own details.

3.  Tick "Use hedge in trading". All four accounts need the same setting, because it changes how positions are listed.

4.  Write down four things: the server name, the hedge setting, the deposit currency and the server's clock. To find the clock, compare the time shown in Market Watch with UTC.

Which server? MetaQuotes, the maker of MT5, runs its own demo server, which is the simple choice. Better still, use the demo server of your contact's firm, if it offers one.

**Trade, over at least three days**

Place 20 to 30 small trades in EURUSD, GBPUSD and USDJPY. Include each of these at least once:

- a market buy and a market sell

- a limit order that fills, and one that you cancel

- a position closed in two parts

- a position held overnight

Keep your own log as you go: the time, symbol, side, size, and what you meant to do. That log is the answer key for your file.

**Export**

1.  Open the Toolbox (View menu, or Ctrl+T) and go to the History tab. Right-click the list and choose All History. Right-click again and choose Report. Save it as HTML, and as Excel if your version offers it.

2.  Open the Symbols window (View menu, or Ctrl+U). For each symbol, open the Bars tab, choose M1 and your dates, press Request, then Export Bars.

3.  Name the files the same way, for example mt5_yourname_history.html and bars_EURUSD_M1.csv. Put them in one shared team folder, with your log and your four notes.

**Four traps these files will show us**

| Trap                | What happens                                                                             | Why it matters                                   |
|---------------------|------------------------------------------------------------------------------------------|--------------------------------------------------|
| Server time         | Every time in the report is on the broker's clock, often two or three hours ahead of UTC | The other side's file may be in UTC              |
| Lots and units      | The History list can show size in lots or in units                                       | 1.00 lot and 100,000 units can be the same trade |
| Hedging and netting | The same trades are listed as different positions                                        | Two correct files can disagree                   |
| Your name           | The report header carries the account owner's name                                       | Remove it before the files leave the team        |

**What these files are not.** They show the trader's view. At a broker, the back office works in the platform's Manager tool, and MT5 can also export straight to a database ([FXSUPPORT](https://fxsupport.net/en/mt5-server-configuration/)). So the ask to your contact becomes: which Manager reports or database tables does his desk use, and what are their column names?

## How we stop fooling ourselves

A model trained and tested on our own simulator can score very high and still fail on a real file, so real files are used for testing first.

- **Train on simulated, test on real.** Demo-account files, and later a partner's files, are for testing only until we have plenty of them.

- **Two people, two halves.** One of you writes the code that plants breaks. Another writes the matcher. Neither reads the other's code before the test.

- **Hold things out.** Some layouts, some counterparties and one whole break type never appear in training.

- **A "real or fake" check.** Train a small model to tell simulated records from real ones. If it finds that easy, the simulator is unrealistic, and we fix what gave it away.

- **A public yardstick for the reader.** Run the document reader on FATURA's held-out-template test, so our score can sit beside published ones.

- **Two numbers, never one.** Report the simulated score and the real score side by side.

**A bank has published the same idea for documents.** In September 2026 a team at OCBC [described](https://arxiv.org/abs/2609.20110) a confidence layer and a conformal gate for reading financial documents, tested on DocILE, FATURA and a third set. With a 10% error target, the model's own confidence let only 0.1% to 7% of fields through without review. Their method let 49% to 72% through and stayed within the target. This supports our stated error limit as a method, and it shows the method is not ours alone. They also report that a brand-new layout gives the weakest signal and goes to a person, which is our rule too. I read the abstract page, not the full paper.

## Getting partner files safely

Ask for a little at a time, and let nothing with a client's name leave the firm.

| Step | What we ask for                                             | What leaves the firm                                       | Risk to them         |
|------|-------------------------------------------------------------|------------------------------------------------------------|----------------------|
| 1    | Header rows of the daily files, and the list of break types | Column names and category names                            | Very low             |
| 2    | One blanked-out document for each layout                    | Layouts, with the values removed                           | Low                  |
| 3    | They run our small script on their own computer             | Totals only: counts, rates and formats. No rows            | Low                  |
| 4    | Shadow mode on their machine                                | Nothing. The engine runs inside the firm, on a local model | Needs their sign-off |

Steps 1 to 3 belong to Phase 1 of the roadmap. Step 4 is Phase 2.

Three rules. Client names and account numbers are personal data, more so at a broker whose clients are private people. The firm decides what may leave, not us, so your contact needs a yes from his compliance officer. And no partner data goes to a hosted AI model, which is one more reason the plan uses a local one. This is not legal advice.

For step 2 we can hand him a small tool that blanks out personal data, tested first on the Gretel documents listed above.

## What changes in the plan

The phases and gates stay. The data for Phase 0 in the main tab now reads "Real public facts, simulated trades and MT5 demo files".

| Addition                                                                           | Tag |
|------------------------------------------------------------------------------------|-----|
| Real backbone in the simulator: real instruments, prices, calendars and fail rates | MVP |
| Demo-account files as the first real test set                                      | MVP |
| MT548 reason codes as the labels on planted breaks                                 | MVP |
| A "real or fake" check on the simulator                                            | MVP |
| Real incidents as named tests                                                      | MVP |
| The header-rows ask, in the first talk with your contact                           | MVP |
| A totals-only script that a partner runs on his own machine                        | v1  |
| A tool that blanks out personal data, for partners                                 | v1  |
| A fail forecaster trained on the SEC's real fail files                             | v1  |

One piece of the broker pack moves into Phase 0: reading an MT5 history report. The rest of the broker pack still waits for the customer interviews.

Publishing the simulator and test set as an open benchmark is already in the main tab. A real backbone makes that benchmark easier to believe.

**Real incidents make good named tests.** Three errors that a simple check would have flagged:

- **Quantity and price swapped.** In 2005 a Mizuho Securities trader meant to sell 1 share at ¥610,000 and entered 610,000 shares at ¥1. It cost the firm ¥40 billion ([Japan Times](https://www.japantimes.co.jp/news/2005/12/23/business/fsa-gives-mizuho-securities-improvement-order-for-error)).

- **Wrong unit.** In 2018 Samsung Securities paid a dividend of 1,000 shares per share instead of 1,000 won. That created about 2.8 billion shares that did not exist ([Korea JoongAng Daily](https://www.koreajoongangdaily.com/business/samsung-securities-ordered-to-pay-19-billion-won-over-2018-ghost-stock-error/12820504)).

- **Wrong amount.** In 2020 Citibank meant to send about \$7.8 million of interest on a Revlon loan and sent about \$900 million ([Thomson Reuters](https://legal.thomsonreuters.com/blog/erroneous-payment-clauses/)).

**Decided on 24 November**

- **Platform:** MetaTrader 5. Its history report is the first platform format we read.

- **Order of work:** shares stay the main course story. MT5 demo files are the first real test.

**Still open**

- [ ] Will your contact share header rows? Ask before we design the file mapper.

- [ ] Who writes the break planter, and who writes the matcher? They should be different people. This waits for the team plan.

## Sources

Opened and read on 24 November 2026:

- [MetaTrader 5 help: trading report](https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report) and the [MQL5 article on its fields](https://www.mql5.com/en/articles/5436)

- [ISO 15022: MT515](https://www.iso20022.org/15022/uhb/finmt515.htm) and [MT548 reason codes](https://www.iso20022.org/15022/uhb/mt548-12-field-24b.htm)

- [ISO 20022 message catalogue](https://www.iso20022.org/iso-20022-message-definitions)

- [ING: sample MT940 files](https://assets.ing.com/m/33b5fb41d9d72026/original/Sample-Files-MT940.pdf)

- [Adyen: settlement details report](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report)

- [Financial IT on the AutoRek study](https://financialit.net/news/data/four-five-firms-are-breaking-point-reconciliation-data-volumes-new-study-finds) and [Kani on payment reconciliation](https://kanipayments.com/blog/payment-reconciliation/)

- [ESMA: Trends, Risks and Vulnerabilities No. 2, 2025](https://www.esma.europa.eu/sites/default/files/2025-09/ESMA50-1949966494-3846_TRV_2_2025.pdf), first part of the file, and [ESMA on its instrument files](https://www.esma.europa.eu/node/93834)

- [GLEIF: LEI data terms of use](https://www.gleif.org/en/meta/lei-data-terms-of-use), [OpenFIGI API documentation](https://www.openfigi.com/api/documentation) and the [GOV.UK bank holidays API](https://api.gov.uk/gds/bank-holidays/)

- [Deutsche Börse: delayed data](https://mds.deutsche-boerse.com/mds-en/real-time-data/Delayed-data)

- [SEC: fails-to-deliver data](https://www.sec.gov/data/foiadocsfailsdatahtm)

- [FATURA abstract](https://arxiv.org/abs/2311.11856), [DocILE paper](https://arxiv.org/pdf/2302.05658.pdf) and the [OCBC paper's abstract page](https://arxiv.org/abs/2609.20110)

- [Gretel finance documents](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual) and the [Enron email dataset](https://www.cs.cmu.edu/~enron/)

- [Alpaca: paper trading](https://docs.alpaca.markets/docs/paper-trading) and [Interactive Brokers: reporting](https://www.interactivebrokers.com/en/whyib/reporting.php?menu=B)

- [Augraphy](https://github.com/sparkfish/augraphy) and [ReconEngine](https://github.com/hkbuttar/ReconEngine)

- [Japan Times on Mizuho](https://www.japantimes.co.jp/news/2005/12/23/business/fsa-gives-mizuho-securities-improvement-order-for-error), [Korea JoongAng Daily on Samsung Securities](https://www.koreajoongangdaily.com/business/samsung-securities-ordered-to-pay-19-billion-won-over-2018-ghost-stock-error/12820504) and [Thomson Reuters on Citibank](https://legal.thomsonreuters.com/blog/erroneous-payment-clauses/)

Checked by running code: the FIX example against the [QuickFIX dictionary](https://github.com/quickfix/quickfix), and the statement example with the [mt940 reader](https://github.com/WoLpH/mt940).

Used from search extracts, not opened in full:

- [FCA: UK instrument reference files](https://www.fca.org.uk/publication/systems-information/fca-firds-tech-spec_0.pdf)

- [MetaTrader 5 help: open an account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open) and [MetaTrader 5 release note on price history export](https://www.metatrader5.com/en/releasenotes/terminal/1427)

- [DTCC public dashboard](https://pddata.dtcc.com/ppd/cftcdashboard). Its help page refused my request

- [EU Regulation 2017/565, Section 4, on legislation.gov.uk](https://legislation.gov.uk/eur/2017/565/chapter/III/section/4). The FCA Handbook page would not load

- [Frankfurter](https://frankfurter.dev), from the earlier round

Not confirmed: the terms for Dukascopy's free price history.

Added with the MT5 steps, opened and read:

- [MetaTrader 5 help: open an account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open)

- [ProEA: where MT5 keeps trade history](https://proea.app/en/blog/mt5-trade-history)

- [MQL5 blog: broker server time](https://www.mql5.com/en/blogs/post/774934)

- [FXSUPPORT: MT5 server configuration for brokers](https://fxsupport.net/en/mt5-server-configuration/). FXSUPPORT is an independent support firm, not MetaQuotes

Added with the MT5 steps, from search extracts: [MetaTrader 5 help: installing on a Mac](https://www.metatrader5.com/en/terminal/help/start_advanced/install_mac), [EarnForex: opening a demo account](https://www.earnforex.com/guides/how-to-open-a-demo-account-in-metatrader-5), [TradingSocial: what an MT5 statement contains](https://www.tradingsocial.io/blog/what-an-mt5-statement-contains) and [OANDA: downloading MT5 trade history](https://www.oanda.com/uk-en/skills-and-insights/education/platforms-and-tools/metatrader5/downloading-trade-history-on-mt5/).
