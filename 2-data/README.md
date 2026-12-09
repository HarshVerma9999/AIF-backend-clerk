# 2. Data

**Owner: Yash Petkar** (trade simulator and break planter, data layers and file formats, hold-outs and the locked test set)

> Source: the project proposal, version 2 (1 December 2026), in [`proposal/`](../proposal/). If this page and the proposal ever disagree, fix both.

What is on this page:

- Why real breaks cannot be the training set, and the four data layers (3.1)
- File formats the system must read (3.2)
- The Trade World Simulator and the seven planted break types (3.3)
- Real files from MetaTrader 5 demo accounts (3.4)
- Splits, hold-outs and the checks against fooling ourselves (3.5)
- Privacy and licences (3.6)

Also in this folder:

- [`samples/`](samples/): two made-up records in real formats (a FIX 4.4 execution report and an MT940 bank statement) and a checker. Run `python3 2-data/samples/verify_samples.py`; it should end with `ALL OK`.
- The longer data plan, with source tables and the step-by-step MetaTrader 5 demo instructions: [`planning/blueprint/03-data-plan-real-and-synthetic.md`](../planning/blueprint/03-data-plan-real-and-synthetic.md)

**Rules for anyone adding data**

- No real client data, account numbers or personal details in this repo.
- An MT5 report has the account owner's name in its header. Blank it before saving the file.
- Raw demo exports and any partner files go in `2-data/private/` or `2-data/raw/`, which Git ignores.
- The person who plants the breaks (Yash) does not write the matcher (Atharva).

**To do next (milestone M1)**

- Build the simulator with every edge case as a switch.
- Generate and lock the test set, and save its checksum in the repo.
- Make the first MetaTrader 5 demo files. The steps come from help pages and have not been run by us yet.

---

## Data
## 3.1 Why real breaks cannot be the training set
No firm publishes its trade breaks, and the public datasets we found contain only made-up ones. Trade confirmations carry client names, accounts and positions, which are confidential and in many cases personal data. We therefore combine four layers of data, shown in Fig. 1 and Table 2. Real public facts form the backbone, the trades and breaks themselves are simulated with an answer key, and real files that we create ourselves on demo trading accounts are used for testing only.

![Data design: real public facts feed a simulator that writes files for both sides and an answer key](fig-data-design.png)

Fig. 1. Data design: real public facts feed a simulator that writes files for both sides and an answer key; real demo-account files test the engine separately.

**Table 2. The four data layers**

| **Layer**                 | **Content**                                                           | **Source**                                                                                           | **Use**                                |
|---------------------------|-----------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|----------------------------------------|
| 1\. Real public facts     | Instruments by ISIN, legal entity names, prices, holidays, fail rates | ESMA and FCA instrument files, GLEIF, MT5 demo prices, GOV.UK bank holidays, ESMA and SEC fails data | Backbone of the simulator              |
| 2\. Simulated trades      | Trades, confirmations, statements, emails, planted breaks, answer key | Our Trade World Simulator                                                                            | Training, calibration, locked test set |
| 3\. Real files we make    | MT5 history reports from demo accounts                                | MetaTrader 5 demo accounts                                                                           | Testing only (first real test)         |
| 4\. Partner files (later) | Header rows, blanked documents, totals                                | A back-office contact, step by step                                                                  | Outside the course scope               |

## 3.2 File formats
The simulator writes each trade in the formats a back office actually receives. These are FIX 4.4 execution reports from the trading side, SWIFT-style confirmation and settlement status messages (MT515 and MT548, with their ISO 15022 reason codes), MT940 cash statements, broker confirmations as PDF and email text in several layouts, and the MetaTrader 5 history report. The MT5 report has seven blocks (header, orders, deals, positions, working orders, summary and details); a deal row carries the time, deal number, symbol, direction, volume, price, commission, swap and profit (MetaQuotes, n.d.). We have already checked two sample records against real parsers: a FIX 4.4 execution report against the QuickFIX data dictionary, and an MT940 statement whose opening balance plus entries equals its closing balance. Both pass.

## 3.3 Trade World Simulator and planted breaks
The simulator creates a trading day from the real backbone: instruments, venues and prices are real, while quantities, sides, accounts, fees and firm names are invented. It keeps the true record of every trade, writes the firm's blotter and the counterparty's files, and then hides breaks on purpose. Each planted break carries its true cause, which becomes the answer key. Every kind of mess is a switch that can be turned on or off: new layouts, typos, late or duplicate files, time-zone shifts and holidays. Table 3 lists the seven break types. The simulator also plants lookalikes that are not breaks, such as a fee booked a day later or a name written two ways, because these false alarms are much of what wastes a clerk's time.

**Table 3. Break types planted by the simulator**

| **Break type** | **What differs between the two records**   |
|----------------|--------------------------------------------|
| Price          | The two sides show different prices        |
| Quantity       | Different amounts of the instrument        |
| Fee            | A commission, swap or other charge differs |
| Date           | Trade date or settlement date differs      |
| Account        | Wrong account or settlement instructions   |
| Missing        | One side has no record of the trade        |
| Duplicate      | The same trade appears twice               |

## 3.4 Real files: MetaTrader 5 demo accounts
The first real test uses MT5 history reports that we create ourselves by trading on free demo accounts and exporting the report from the History tab. The engine has to read these files without having seen them in training, so they show whether skills learned on simulated data carry over to a real platform's output. A demo report is the trader's view; a broker's back office works in MT5 Manager or a database, so the result is an early test rather than a full one. MT5 report headers include the account owner's name, which we blank before saving any file.

## 3.5 Splits, hold-outs and checks against fooling ourselves
- Simulated data is split into training, calibration and a locked test set. The locked set is run once, for the final numbers.

- Some document layouts, some counterparties and one whole break type are kept out of training and appear only in testing. The held-out break type is chosen by the person who writes the break planter and is not told to the person who writes the matcher.

- The person who writes the code that plants breaks does not write the matcher, and neither reads the other's code before the test.

- Scores on simulated data and scores on real files are always reported separately, never as one number.

- A back-office practitioner will be asked to review whether the simulated files and break types look realistic.

## 3.6 Privacy and licences
No real client data, account numbers or personal identifiers enter the repository. Real firm names from GLEIF are used only to train and test name matching; demo screens use invented names, because a made-up break next to a real bank's name would suggest that bank made an error. We use public data under its published terms and avoid sources whose licences we could not confirm.


## 3.7 Confirmation-note generator (Stage 3)
`src/notegen/` builds a synthetic set of EU/UK cash-equity trades as both sides see them. You get our internal records (`internal/fills.csv`), the counterparty's records and confirmation notes (`counterparty/fills.csv`, `counterparty/notes.csv`), PDF notes in six layouts (`pdf/`), and an answer key kept apart in `key/`. Every switch is in `config/notegen.yaml`.

```
python -m src.notegen --run trial                  # 2,000 parent trades, 50 PDFs, every check
python -m src.notegen --run full --confirm-full    # 250,000 parent trades; refused until the hold-outs are set
```

- **Rows:** one row per fill. `trade_id` is the parent trade, and the run sizes count parent trades.
- **Who's who:** the counterparty issues the note and we receive it. `account_ref` is a client sub-account at the counterparty.
- **Venues:** XLON, XPAR and XETR only; EUR and GBP only; no off-venue (XOFF) trades.
- **Dates:**
  - The main run covers the last 250 UK trading days, at T+2.
  - A separate slice around 11 October 2027 (`t1_slice` in config) is written to `<run>_t1/`. It switches to T+1 by trade date.
  - The UK calendar comes from the GOV.UK file; euro venues use the ECB TARGET closing days.
  - Venue-only closures are in config but switched off, because they are not verified.
- **Prices are fully synthetic:** a random walk from a plausible starting level per instrument. No market data is used.
- **Taxes:** only verified regimes are on: UK SDRT (0.5% on purchases of UK shares), the UK PTM levy (GBP 1.50 per trade above GBP 10,000), and no tax for Germany. France, Italy, Spain, Belgium and Ireland are in config with `enabled: false, verified: false`, and the loader refuses to switch on an unverified regime.
- **Harmless differences:**
  - prices printed in pence (GBX) instead of pounds
  - prices rounded to the counterparty's decimals
  - optional Article 59 items left out (order type, itemised commission)
  - a 1-minor-unit gap between the note's net amount and its printed parts
  
  A x100 pence/pounds error is a Price break, not a harmless difference.
- **Breaks:** the seven types listed above. An Account break changes one of `account_ref`, `place_of_settlement`, `deliverer_participant_id` or `receiver_participant_id`, and the key's `break_field` says which.
- **Hold-outs:** the planter's author sets the held-out break type, layouts and counterparties in `config/notegen.local.yaml`. Copy it from `notegen.local.example.yaml`. Git ignores this file, so the choices never reach the repo, and the tracked config refuses hold-outs. The generator never chooses them. Held-out items appear only in the `test` split, or in the T+1 slice.
  - The values, each note's layout and the check report (whose per-type counts would reveal the held-out type) are written only under `key/`, which the matcher never reads.
  - One thing stays visible in the data itself: a held-out counterparty only trades in the test period.
- **Identifiers are invented:** firm names carry "(SIM)", LEIs start with `SIMU`, and ISINs have the form `cc00SM#####`. Check digits are valid, so a clash with a real code is unlikely but not impossible.

Each run writes `key/checks.json` covering:
- schema
- arithmetic
- dates
- answer key
- the PDF round trip
- hold-outs
- leakage
- volume

It also writes `manifest.json` with a SHA-256 for every file and the config.

**Reading Stage 3 data.** `src.ingest.readers.read_stage3(run_dir)` returns our fills, the counterparty's fills and its notes. The two fill tables are in the shared record format (`src/common/contracts.py`), followed by the Stage 3 fields in `STAGE3_COLUMNS`. The reader never opens `key/`.

| Record field | Our side (`internal/fills.csv`) | Their side (`counterparty/fills.csv`) |
|---|---|---|
| `record_id` | `internal_record_id` | `cpty_record_id` |
| `broker_code` | `counterparty_id` (CP01 to CP08) | `counterparty_id` |
| `account` | `account_ref` | `account_ref` |
| `side` | `BUY` / `SELL` become `B` / `S` | same |
| `price`, `currency` | `price` (major units), `price_currency` | `price`, divided by 100 when `price_unit` is `MINOR` (GBX); `price_currency` |
| `gross_amount` | absolute value of `gross_consideration_signed` (buys are negative in the file) | same |
| `commission` | `commission_amount` | `commission_amount` |
| `settle_date` | `intended_settlement_date` | `intended_settlement_date` |
| `exec_time` | `execution_time_utc`, as UTC without a zone | same |
| `client_ref` | `order_id` | `order_id` |

The extra fields keep what the shared format has no slot for: `trade_id` (our side only), `fill_seq`, `venue_mic`, `venue_trade_id`, `price_unit` (as printed), `consideration_signed`, fees, taxes and levies, the settlement instruction, place of settlement and participant IDs, and `note_id` and `cpty_trade_ref` (their side only). The note-level totals come as the third table, keyed by `note_id`.

Labels go through `src.scorecard.labels`, the same door as M1. `label_pairs_stage3()` gives labels for the train and cal splits only; the test split is scored once, with `final=True`, after its files are checked against `manifest.json`. `stage3_splits()` gives each record's split and nothing else from the key. The matcher's code must not import the generator, and an existing test fails if the matcher's code mentions it.
