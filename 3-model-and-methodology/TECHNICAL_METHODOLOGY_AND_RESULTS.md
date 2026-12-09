# Counterfoil (AI Back-Office Clerk): Technical Methodology and Preliminary Results

| | |
|---|---|
| **Project** | Counterfoil, an AI back-office clerk for trade reconciliation. "Counterfoil" is the working name in the proposal; the interim deliverables call it "AI Back-Office Clerk". |
| **Course** | AI in Finance (MAIB AI 217), S P Jain School of Global Management, Dubai |
| **Faculty** | Dr. Debashis Guha |
| **Team** | Harsh Verma, Krishna Mathur, Atharva Soundankar, Yash Petkar |
| **This document** | Prepared by Yash Petkar (Data and evaluation design), 9 December 2026. It gathers the method and the first results in one place. It does not replace the section pages, which keep their owners. |
| **Sources of truth** | [`proposal/Counterfoil_Proposal_v2.pdf`](../proposal/Counterfoil_Proposal_v2.pdf) and the three section pages: [`1-literature-survey/`](../1-literature-survey/README.md), [`2-data/`](../2-data/README.md), [`3-model-and-methodology/`](README.md). Where `planning/` or `vault/` disagree with them, the proposal wins (Appendix B lists the differences found). |

> **How to read the results in this document.** Three kinds of evidence are kept apart everywhere:
>
> 1. **Executed and verified on 9 December 2026** (the sample checker and the automated tests).
> 2. **Measured by the M1 code on simulated data** (`python run_all.py`, run on 8 December 2026 and reproduced from a fresh clone). Every such number is labelled *simulated, validation split*. The locked test set has **not** been scored.
> 3. **Planned and not yet run.** These cells say *Not yet evaluated*.
>
> The stated error limit of **1 wrong automatic match in 1,000 automatic matches** is a **proposed working target**, to be confirmed with a practitioner (see [`DECISIONS.md`](../DECISIONS.md)). It is not an achieved result. M1 measured an error share below it on simulated data, which is not evidence about real files.
>
> **Where the code is.** The M1 code (`src/`, `tests/`, `run_all.py`) and its outputs (`results/`, `interim-submission/`) were added in pull request #1 (branch `yash/interim-m1`). Until that pull request is merged, those paths exist on that branch only.

## Contents

- [Status at a glance](#status-at-a-glance)
- [1. Project overview](#1-project-overview)
- [2. System architecture](#2-system-architecture)
- [3. Data collection and preprocessing](#3-data-collection-and-preprocessing)
- [4. Machine learning models](#4-machine-learning-models)
- [5. Deep learning and document AI](#5-deep-learning-and-document-ai)
- [6. Agentic AI architecture](#6-agentic-ai-architecture)
- [7. MCP server and tools](#7-mcp-server-and-tools)
- [8. Human approval, safety and security](#8-human-approval-safety-and-security)
- [9. Implementation roadmap](#9-implementation-roadmap)
- [10. Preliminary results and experimental evaluation](#10-preliminary-results-and-experimental-evaluation)
- [11. References](#11-references)
- [Appendix A. Files inspected](#appendix-a-files-inspected)
- [Appendix B. Differences between older documents and the proposal](#appendix-b-differences-between-older-documents-and-the-proposal)
- [Appendix C. Quality check](#appendix-c-quality-check)

## Status at a glance

| Component | Kind | Status on 9 Dec 2026 | Where |
|---|---|---|---|
| Trade World Simulator and break planter | Deterministic code | **Built (M1)** | `src/simulator/` |
| Readers for FIX 4.4 and two CSV layouts, shared record format | Deterministic code + Pydantic | **Built (M1)** | `src/ingest/`, `src/common/contracts.py` |
| Locked test set with checksums | Deterministic code | **Built (M1)**, not scored | `data/locked_test_lock.json` |
| Automatic scorecard and 7 tests | Deterministic code | **Built (M1)** | `src/scorecard/`, `tests/` |
| Exact rules and tolerance rules (baselines) | Deterministic code | **Built (M1)** | `src/matcher/` |
| RapidFuzz name-to-ISIN resolution and blocking | Deterministic code | **Built (M1)** | `src/matcher/candidates.py` |
| LightGBM pair scorer, logistic-regression baseline | Traditional ML | **Built (M1, v0)** | `src/matcher/scorer.py` |
| Isotonic calibration, Clopper-Pearson threshold, doubt rule | Statistics + code | **Built (M1, v0)** | `src/matcher/pipeline.py` |
| Triage classifier with SHAP | Traditional ML | Planned (M2) | not started |
| Document reader (templates, prompted LLM, LayoutLM-family) | Deep learning / LLM | Planned (M2) | not started |
| Transformer cross-encoder comparison for matching | Deep learning | Planned (M2) | not started |
| Five agents on a local model, LangGraph orchestrator | LLM + code | Planned (M3) | not started |
| MCP tool server (14 tools) | Code | Designed, not built (M3) | not started |
| Approval screen, SQLite audit trail, replay | Code + person | Planned (M3) | not started |
| Stage 3 confirmation-note generator, with secret hold-outs | Deterministic code | **Built** (pull request #5) | `src/notegen/` |
| Stage 3 reader and labels | Deterministic code | **Built** (pull request #10) | `src/ingest/readers.py`, `src/scorecard/labels.py` |
| Twelve stress scenarios, MT5 demo files, locked-test run | Evaluation | Planned (M4) | not started |

The M1 matcher is a v0 drafted with an AI coding tool so the interim report could show real numbers; Atharva owns and reviews it from M2 (`src/matcher/BRIEF.md`).

---

## 1. Project overview

### 1.1 The trade reconciliation problem

Every trade has two records. The firm that placed the order keeps one in its own books (the *blotter*). The broker or counterparty sends another, as a confirmation, a statement or a platform report. Before the trade settles, the back office must check that the two agree on the instrument, side, quantity, price, fees, trade date, settlement date and settlement account. This check is *trade reconciliation*.

The parties involved are the firm (an asset manager, a small broker or a trading desk), its executing brokers, the custodian or settlement bank that moves the securities and the cash, and the central securities depository where settlement finally happens. Each sends its own messages in its own layout: FIX execution reports from the trading side, SWIFT-style confirmations and settlement-status messages (MT515, MT548), MT940 cash statements, PDF confirmations, emails and platform reports such as the MetaTrader 5 history report.

```mermaid
flowchart LR
  A["Order placed<br/>by the firm"] --> B["Trade executed<br/>by the broker"]
  B --> C["Two records exist<br/>our blotter and<br/>their confirmation"]
  C --> D{"Do the records<br/>agree?"}
  D -->|"yes"| E["Trade settles<br/>T+2 today, T+1 from<br/>11 Oct 2027"]
  D -->|"no: a break"| F["Find the cause,<br/>fix or explain it<br/>with the other side"]
  F --> E
  F -->|"not fixed in time"| G["Failed settlement<br/>and a cash penalty"]
```

### 1.2 Why manual reconciliation is inefficient

In most firms the check is still partly manual. Clerks load files into spreadsheets, compare columns and chase the other side by email or phone. A year after the United States moved to T+1, a ValueExchange study cited by Swift (n.d.) found that 51% of post-trade exceptions were still resolved by email or phone. The UK Accelerated Settlement Taskforce (2024) reported that trade data still moves between firms as email, PDF, Excel and even paper.

The time available is about to halve: the EU and the UK move to T+1 settlement on 11 October 2027 (Euroclear, n.d.). Under the settlement-discipline rules of the Central Securities Depositories Regulation (Regulation (EU) No 909/2014; Commission Delegated Regulation (EU) 2018/1229), late matching and failed settlement carry cash penalties, which a DTCC article (Wotton, 2025), citing ECB figures, puts at about EUR 70 million a month across the EU. ESMA (2025) reports that 7.2% of EU equity settlement instructions at central securities depositories failed in 2024 by number. Vendor figures, such as the 76% cut in manual reconciliation time reported in trials (A-Team Insight, n.d.), are the vendors' own claims and have not been checked independently.

### 1.3 What a break is

A **break** is any difference between the two records of one trade that must be fixed or explained before settlement. The proposal and the data page define seven break types (Section 3.9). Two errors matter, and they are not symmetric:

| Error | What happens | Cost |
|---|---|---|
| **Wrong automatic match** (two different trades paired with confidence) | A real break is hidden. Nobody looks again until the trade fails to settle | High: a failed trade and a penalty |
| **Missed match** (a true pair left unmatched) | A person checks it | Low: a few minutes of a clerk's time |
| **False alarm** (a record flagged as a break when the trade is fine, such as a fee booked a day later or a price quoted in pence) | A person investigates for nothing | Low to medium: most of a clerk's wasted time |

Most published matching models are tuned for accuracy or F1, which treat the first two errors as equal. Counterfoil is designed around the fact that they are not.

### 1.4 Purpose of Counterfoil

Counterfoil reads confirmations and platform reports, matches them to the firm's own records, sorts real breaks from false alarms, investigates the cause of each break and drafts the fix for a person to approve. It never acts on its own. Three rules shape the design:

1. **Three answers.** Every matching decision is *Matched*, *Not matched* or *Not sure*. Not sure always goes to a person. The system may refuse; it may not guess.
2. **Agents think, code decides, a person approves.** Language-model agents read, investigate and draft. Matching, all arithmetic, thresholds, deadlines and every action are plain code or small trained models. A person approves anything that changes the outside world.
3. **Everything is recorded** and any past day can be replayed.

### 1.5 Research objectives

| Objective | Linked question |
|---|---|
| O1. Read trade fields from confirmations in layouts never seen in training | RQ1 |
| O2. Match records under an error limit stated in advance, sending fewer cases to people than exact rules | **RQ2 (primary)** |
| O3. Separate real breaks from false alarms, name the type, and say Not sure on a new type | RQ3 |
| O4. Find the cause of a break with a checked, read-only agent, with zero unsafe actions | RQ4 |
| O5. Keep the whole pipeline within the limit across twelve stress scenarios, and measure how far simulated scores carry over to real files | RQ5 |

The proposal expects four contributions: a three-way decision rule for trade matching with a finite-sample bound on wrong automatic matches; an open trade simulator on real public facts with planted breaks and an answer key; an agent design in which the model can only read and every number is recomputed by code; and an honest evaluation with held-out conditions and simulated and real results reported apart.

### 1.6 Research questions

| Question | What we ask |
|---|---|
| RQ1 (reading) | Can a layout-aware document model extract trade fields from confirmations in layouts it never saw in training more accurately than fixed templates and a prompted local language model? |
| **RQ2 (matching with a stated limit)** | **Can a calibrated pair scorer with a selective-risk threshold keep the share of automatic matches that are wrong below a limit chosen in advance, while sending fewer cases to people than exact rules alone?** |
| RQ3 (triage) | Can a classifier separate false breaks (timing differences, reference-data gaps) from real ones and name the break type, and does it answer "not sure" when it meets a break type it was never trained on? |
| RQ4 (investigation) | Does a tool-using local language-model agent, checked by a verifier, find the planted cause of a break more often than reply templates or a single prompt without tools, with zero unsafe actions and zero instructions obeyed from hostile documents? |
| RQ5 (system) | Does the whole pipeline survive twelve stress scenarios with wrong automatic matches kept within the stated limit and nothing silently dropped, and how far do its scores on simulated data carry over to real platform files? |

**RQ2 is the primary question** and the main contribution rests on it. If time runs short, effort goes to RQ2 first.

---

## 2. System architecture

### 2.1 Kinds of component

Every diagram in this document uses the same six colours.

| Colour | Kind | Examples | Same answer every time? |
|---|---|---|---|
| Blue | **Deterministic code** | parsers, exact rules, blocking, calendars, arithmetic, thresholds, audit trail | Yes |
| Green | **Traditional machine learning** | LightGBM pair scorer and triage classifier, logistic regression, isotonic calibration | Yes, once trained |
| Purple | **Deep learning** | LayoutLM-family document reader; transformer cross-encoder (comparison) | Yes, once trained |
| Orange | **Large language model** | the five agents on a local model through Ollama | No, so never on the decision path |
| Teal | **MCP tools** | the 14 read, draft and locked act tools | Yes |
| Yellow | **Human decision** | approve, edit, reject; Not sure cases | — |

### 2.2 The seven stages

| # | Stage | What enters | What leaves | Done by | MVP scope | RQ |
|---|---|---|---|---|---|---|
| 1 | **Connect** | Emails, files and platform reports | Each item classified (confirmation, statement, reply, junk), its sender, and the reader that should handle it; duplicate and late files caught | Intake agent (no tools, fixed form); file guard in code | Inbox reader, file upload, duplicate and late-file guard, MT5 connector first | — |
| 2 | **Understand** | Classified documents | Clean records in the shared record format, each field with a confidence score, validated by Pydantic | Parsers (code) for structured formats; document reader (DL) for PDFs and emails; Mapper agent for new CSV layouts; normalisers (code) for units, time zones, currency and names | Reader with field confidence, auto-mapper, name and symbol resolver, unit and time-zone normaliser | RQ1 |
| 3 | **Match** | Our records and their records | One answer per record: Matched, Not matched or Not sure | Exact rules and blocking (code), LightGBM pair scorer (ML), isotonic calibration, selective-risk threshold (statistics) | Full | **RQ2** |
| 4 | **Triage** | Unpaired records and pairs matched with differences | Real break or false alarm, the break type, a priority by money at risk and time to deadline, and a SHAP explanation | LightGBM classifier (ML); money and deadlines computed by code | Full | RQ3 |
| 5 | **Investigate** | One real break (a *case*) | A fixed form: cause, evidence with record IDs, confidence, suggested fix; or Not sure | Investigator agent (LLM) with read-only MCP tools; Verifier (code checks, then a second model) | Basic | RQ4 |
| 6 | **Resolve** | A verified finding | A draft message to the counterparty or a proposed correction, waiting at the approval gate | Drafter agent (LLM, draft tools only); a person approves, edits or rejects; the orchestrator runs the locked act tool | Drafting with approval | RQ4 |
| 7 | **Prove** | Every step of every case | Audit trail, replay of any past day, accuracy report (auto-match rate, wrong-match rate against the limit, share sent to people) | Plain code (SQLite) | Audit trail, replay, accuracy report | RQ5 |

### 2.3 High-level system architecture

```mermaid
flowchart LR
  subgraph IN["Inputs"]
    direction TB
    I1["Broker files<br/>FIX 4.4, CSV, MT515, MT548"]
    I2["Bank statements<br/>MT940"]
    I3["PDF confirmations<br/>and emails"]
    I4["Platform reports<br/>MetaTrader 5"]
    I5["Our own books<br/>trade blotter"]
  end
  S1["1 Connect<br/>Intake agent, file guard"]
  S2["2 Understand<br/>parsers, document reader,<br/>Mapper agent, normalisers"]
  S3["3 Match<br/>exact rules, LightGBM,<br/>calibration, stated limit"]
  S4["4 Triage<br/>break classifier, priority"]
  S5["5 Investigate<br/>Investigator and Verifier"]
  S6["6 Resolve<br/>Drafter, approval gate"]
  S7["7 Prove<br/>audit trail, replay, report"]
  H["Person<br/>approves, edits, rejects,<br/>decides Not sure cases"]
  I1 & I2 & I3 & I4 --> S1 --> S2 --> S3
  I5 --> S3
  S3 -->|"Matched"| S7
  S3 -->|"Not sure"| H
  S3 -->|"Not matched, or matched<br/>with differences"| S4
  S4 -->|"real break"| S5 --> S6 --> H
  S4 -->|"false alarm under<br/>the same error rule"| S7
  H --> S7
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef ml fill:#E2F3E4,stroke:#2E7D32,color:#111
  classDef dl fill:#EFE5F7,stroke:#6A3D9A,color:#111
  classDef llm fill:#FDEBD8,stroke:#C26100,color:#111
  classDef human fill:#FFF6C9,stroke:#B08900,color:#111
  class I1,I2,I3,I4,I5,S7 code
  class S3,S4 ml
  class S2 dl
  class S1,S5,S6 llm
  class H human
```

### 2.4 End-to-end workflow for one item

```mermaid
sequenceDiagram
  autonumber
  participant IN as Inbox and files
  participant IA as Intake agent (LLM, no tools)
  participant RD as Reader and parsers (code, DL)
  participant MT as Matcher (code and ML)
  participant TR as Triage (ML)
  participant IV as Investigator (LLM)
  participant VF as Verifier (code, then LLM)
  participant DR as Drafter (LLM)
  participant P as Person at the approval gate
  participant OR as Orchestrator (code)
  participant AU as Audit trail (SQLite)
  IN->>IA: email or file
  IA->>RD: fixed form with type, sender and reader
  RD->>MT: validated records with field confidence
  alt Matched (score above the certified threshold, one partner)
    MT->>AU: record the match
  else Not sure (between thresholds, two partners, or a new broker)
    MT->>P: send to the manual queue
  else Not matched or matched with differences
    MT->>TR: record or pair
    TR->>IV: real break with type and priority
    IV->>VF: cause, evidence, confidence, suggested fix
    VF->>DR: verified finding (a failed check becomes Not sure)
    DR->>P: draft message or proposed correction
    P->>OR: approve, edit or reject (reason on override)
    OR->>AU: run the locked act tool only if approved
  end
  Note over AU: every input, model output, tool call and human decision is saved for replay
```

### 2.5 Machine learning and deep learning pipeline

```mermaid
flowchart TB
  subgraph READ["Reading (RQ1, planned M2)"]
    direction LR
    D0["PDF or email confirmation"] --> R1["Fixed templates<br/>(baseline)"]
    D0 --> R2["Prompted local LLM<br/>(baseline)"]
    D0 --> R3["Fine-tuned LayoutLM-family<br/>transformer"]
    R1 & R2 & R3 --> V1["Pydantic schema check<br/>low confidence goes to a person"]
  end
  P0["Structured files<br/>FIX, CSV, MT940, MT5"] --> N1
  V1 --> N1["Normalise: GBX and GBP, time zones,<br/>dates in business days, accounts"]
  N1 --> E1["Exact rules<br/>unique match on every key field"]
  E1 -->|"left over"| B1["Blocking: same broker, ISIN, side,<br/>trade dates within 2 business days.<br/>RapidFuzz maps names to ISINs"]
  B1 --> F1["18 pair features,<br/>top 8 candidates per confirmation"]
  F1 --> M1["LightGBM pair scorer<br/>(logistic regression baseline)"]
  M1 --> C1["Isotonic calibration<br/>fitted on cal_fit"]
  C1 --> T1["Threshold chosen on cal_select:<br/>Clopper-Pearson bound within alpha"]
  T1 --> U1["Doubt rule and new-broker routing"]
  U1 --> O1["Matched / Not matched / Not sure"]
  O1 -->|"unpaired or with differences"| K1["Triage classifier (LightGBM, planned M2):<br/>real or false alarm, break type"]
  K1 --> X1["SHAP explanation on screen"]
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef ml fill:#E2F3E4,stroke:#2E7D32,color:#111
  classDef dl fill:#EFE5F7,stroke:#6A3D9A,color:#111
  classDef llm fill:#FDEBD8,stroke:#C26100,color:#111
  class D0,R1,V1,P0,N1,E1,B1,F1,T1,U1,O1 code
  class M1,C1,K1,X1 ml
  class R3 dl
  class R2 llm
```

### 2.6 Agentic AI architecture

```mermaid
flowchart LR
  subgraph OUT["Untrusted outside text"]
    direction TB
    X1["Emails, PDFs,<br/>counterparty replies"]
  end
  subgraph Q["Quarantine: no tools"]
    IA["Intake agent<br/>fills a fixed form only"]
  end
  subgraph ORCH["Orchestrator: LangGraph state machine (code)"]
    direction TB
    ST["Saved state after every step<br/>budgets on steps, time and cost"]
    MA["Mapper agent<br/>proposes column meanings"]
    IV["Investigator agent<br/>think, call a tool, read, repeat"]
    VF["Verifier<br/>code checks, then a second model"]
    DR["Drafter agent<br/>draft tools only"]
  end
  subgraph MCP["One MCP tool server"]
    direction TB
    RT["9 read tools"]
    DT["2 draft tools"]
    AT["3 act tools, locked"]
  end
  LLM["Local model through Ollama<br/>(qwen3 as a first candidate)"]
  P["Person at the approval gate"]
  DB["SQLite: states and audit trail"]
  X1 --> IA -->|"checked form, never raw text"| ST
  ST --> MA & IV
  IV --> VF --> DR --> P
  IV --> RT
  VF --> RT
  DR --> DT
  P -->|"approved"| AT
  MA & IV & VF & DR -.-> LLM
  ST --> DB
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef llm fill:#FDEBD8,stroke:#C26100,color:#111
  classDef mcp fill:#DDF3F1,stroke:#00796B,color:#111
  classDef human fill:#FFF6C9,stroke:#B08900,color:#111
  class X1,ST,DB code
  class IA,MA,IV,VF,DR,LLM llm
  class RT,DT,AT mcp
  class P human
```

### 2.7 Human approval and audit workflow

```mermaid
flowchart TB
  A["Drafter writes a message<br/>or a proposed correction"] --> B["Evidence pack attached:<br/>records, tool calls, verifier result"]
  B --> C{"Person at the<br/>approval gate"}
  C -->|"approve"| D["Orchestrator calls the locked<br/>act tool: send, correct or close"]
  C -->|"edit"| E["Edited draft"] --> D
  C -->|"reject"| F["Case stays open,<br/>reason recorded"]
  C -.->|"override of the system<br/>needs a written reason"| F
  D --> G["Audit trail: input, model output,<br/>tool call, decision, person, time, version"]
  F --> G
  K["Kill switch"] -->|"one switch"| L["Everything goes to the manual queue;<br/>the AI stops acting"]
  G --> R["Replay any past day with the same<br/>files, model versions and decisions"]
  S["Random sample of automatically<br/>closed items"] --> C
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef llm fill:#FDEBD8,stroke:#C26100,color:#111
  classDef human fill:#FFF6C9,stroke:#B08900,color:#111
  classDef mcp fill:#DDF3F1,stroke:#00796B,color:#111
  class A llm
  class B,G,R,L,S code
  class C,E,F human
  class D mcp
  class K human
```

---

## 3. Data collection and preprocessing

*Owner: Yash Petkar.* This section expands [`2-data/README.md`](../2-data/README.md) with what M1 actually built.

### 3.1 Why real breaks cannot be the training set

No firm publishes its trade breaks, and the public datasets the team found contain only made-up ones. Trade confirmations carry client names, accounts and positions, which are confidential and in many cases personal data. The project therefore combines four layers of data: real public facts as the backbone, simulated trades and breaks with an answer key, real files the team makes on demo accounts (testing only), and partner files later.

### 3.2 The four data layers

| Layer | Content | Source | Use | Status in M1 |
|---|---|---|---|---|
| 1. Real public facts | Instruments by ISIN, legal entity names, prices, holidays, fail rates | ESMA and FCA instrument files, GLEIF, MT5 demo prices, GOV.UK bank holidays, ESMA and SEC fails data | Backbone of the simulator | **Partly used.** Real: the official GOV.UK UK bank-holiday file, TARGET2 closing days, the T+2 settlement rule, the ISIN check-digit algorithm, the pence (GBX) convention on the London Stock Exchange, the FIX 4.4 message format and MT548 reason codes. **Not yet real:** the 250 instruments in `data/reference/instruments.csv` are invented names with format-valid ISINs (prefix `GB00SIM`); loading real ESMA, FCA and GLEIF data is still to do. |
| 2. Simulated trades | Trades, confirmations, statements, emails, planted breaks, answer key | Trade World Simulator | Training, calibration, validation, locked test set | **Built.** 220,072 trades in five splits, plus 100,060 on five fresh seeds |
| 3. Real files we make | MT5 history reports from demo accounts | MetaTrader 5 demo accounts | Testing only (first real test) | **Not yet made.** The steps come from help pages and have not been run |
| 4. Partner files (later) | Header rows, blanked documents, totals | A back-office contact, step by step | Outside the course scope | Future scope |

```mermaid
flowchart LR
  L1["Layer 1: real public facts<br/>holidays, calendars, formats,<br/>check digits, reason codes"] --> SIM["Trade World Simulator<br/>every kind of mess is a switch"]
  SIM --> OURS["Our blotter"]
  SIM --> THEIRS["Broker files<br/>FIX 4.4, CSV_A, CSV_B"]
  SIM --> KEY["Answer key<br/>true record and true cause"]
  OURS & THEIRS --> ENG["Matcher and the rest of the engine"]
  KEY --> SC["Scorecard only"]
  ENG --> SC
  L3["Layer 3: real MT5 demo files<br/>(testing only, planned M4)"] --> ENG
  L4["Layer 4: partner files<br/>(future scope)"] -.-> ENG
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef ml fill:#E2F3E4,stroke:#2E7D32,color:#111
  class L1,SIM,OURS,THEIRS,KEY,SC,L3,L4 code
  class ENG ml
```

### 3.3 Data formats

| Format | What it carries | Sent by | Status in M1 |
|---|---|---|---|
| **FIX 4.4 execution report** (`35=8`) | One fill: side (tag 54), quantity (32), price (31), currency (15), trade date (75), settlement date (64), venue (30), order and execution IDs; body length (9) and checksum (10) | The executing broker | **Written and read.** The simulator writes checksummed FIX messages for brokers B01, B02, B06 and B11; 0 messages were rejected on the validation split |
| **MT515** (client confirmation) | The broker's confirmation of a trade, ISO 15022 | Broker or custodian | Planned; not yet written |
| **MT548** (settlement status and processing advice) | Matching and settlement status with reason codes: DQUA (quantity differs), DDAT (settlement date differs), DSEC (instrument differs), CMIS (no matching instruction), LACK (not enough securities), MONY (not enough money) | Custodian or depository | **Reason codes used as break labels** where one exists; the message itself is not yet written |
| **MT940** (customer statement) | Opening balance (`:60F:`), entries (`:61:`), closing balance (`:62F:`) | Bank | Sample record and checker only (Section 10.1.1) |
| **PDF confirmations** | The same fields in free layouts, many per broker | Broker | Planned with the document reader (M2) |
| **Email records** | Confirmations, replies, chasers in free text | Broker, counterparty | Planned (M2 reader, M3 agents) |
| **MetaTrader 5 history report** | Seven blocks: header, orders, deals, positions, working orders, summary, details; a deal row has time, deal number, symbol, direction, volume, price, commission, swap and profit (MetaQuotes, n.d.) | Trading platform | Planned (M4, first real test). The header carries the owner's name and must be blanked |
| CSV portal export (CSV_A) | English headers, ISIN present | Brokers B03, B05, B07, B10 | **Written and read** |
| Continental CSV (CSV_B) | French headers, semicolon separators, decimal comma, **no ISIN** (security name only) | Brokers B04, B08, B09, B12 | **Written and read** |

### 3.4 Ingestion and parsing

Each layout has one reader in `src/ingest/readers.py`. The FIX reader restores the real field separator (byte `01`), checks body length and checksum, and maps tags to fields. The CSV readers map each layout's own headers, decimal convention and date format to the **shared record format** in `src/common/contracts.py`. A fixed Pydantic schema validates a sample of 3,000 records from every file. A row that fails is counted as *rejected* and reported, never dropped silently. In the validation split every file was read with 0 rejected rows (`results/interim_results.json`, `ingest_report_valid`).

### 3.5 Cleaning and missing values

| Situation | How it is handled | Why |
|---|---|---|
| Missing ISIN (CSV_B layout) | Resolve the security name to an ISIN with RapidFuzz against the instrument master; accept only a score of 85 or more; keep the score as the feature `inst_score` | A wrong ISIN would steer the record to the wrong candidates |
| Missing client order reference (a common lookalike) | Kept missing; the features `ref_both` and `ref_equal` let the model see whether both sides had a reference | Filling it in would invent evidence |
| Money fields (price, quantity, fees) | Never imputed. A missing or unreadable money field makes the row invalid | Every number must come from a record |
| Invalid row | Rejected, counted and reported | "No silent errors" |
| Duplicate file or late file | Caught by the file guard in Connect (planned with the full pipeline) | Duplicates are a break type of their own |

### 3.6 Standardisation

- **Units.** Prices quoted in pence (GBX) and pounds (GBP) are put on one scale. The feature `px_rel_unit` also compares the price at 100 times, so a pence-for-pounds label error is seen as a lookalike, not a price break.
- **Time.** Brokers stamp times in UTC, London time or Central European time. The feature `time_mod_hour` measures the time gap after removing whole-hour offsets, so a clock in another time zone does not look like a different trade. The validation split crosses the 25 October 2026 clock change.
- **Dates.** Date gaps are counted in business days on the UK calendar built from the official GOV.UK holiday file.
- **Accounts.** Account codes come in several formats (`ACC0042`, `ACC-0042`, `0042`, `A42`) and are normalised before comparison.
- **Text.** Security names are upper-cased, punctuation is removed, common abbreviations are expanded and noise words are dropped before fuzzy comparison.

### 3.7 Entity and instrument normalisation

Instruments are keyed by ISIN, whose check digit is verified (a test runs the check on real ISINs). Brokers are keyed by a broker code, with their legal name and the short name the firm uses (for example "Halbury Securities Ltd" and "Halbury Sec"; all broker names in M1 are invented). Name-to-ISIN resolution uses RapidFuzz (Section 4.A). The planned layer-1 work adds real legal entity names from GLEIF, used only to train and test name matching, never on demo screens.

### 3.8 Feature engineering

For each candidate pair (one of our records, one of theirs), M1 computes 18 features (`src/matcher/candidates.py`):

| Feature | Meaning |
|---|---|
| `qty_rel`, `qty_log_ratio` | Relative quantity difference; log ratio of the quantities |
| `px_rel`, `px_rel_unit` | Relative price difference; the same allowing for a pence-for-pounds factor of 100 |
| `gross_rel` | Relative difference in gross cash amount |
| `comm_rel`, `comm_theirs_zero` | Relative commission difference; whether the broker shows no commission (a fee booked a day later) |
| `td_diff`, `sd_diff` | Trade-date and settlement-date gaps in business days |
| `time_diff_min`, `time_mod_hour` | Execution-time gap in minutes; the gap after removing whole-hour clock offsets |
| `acct_equal` | Normalised accounts are equal |
| `ref_both`, `ref_equal` | Both sides carry an order reference; the references are equal |
| `inst_score` | RapidFuzz score of the name-to-ISIN resolution (100 when the ISIN was given) |
| `n_cand_theirs`, `n_cand_ours` | How many candidates each record has after blocking |
| `rank_in_theirs` | The candidate's rank by a hand-written pre-score among the confirmation's candidates |

### 3.9 Dataset generation: the Trade World Simulator

The simulator (`src/simulator/`) creates each trading day from the backbone: orders are split into fills at simulated prices, the true record of every trade is kept, our blotter and each broker's file are written in that broker's layout, and then breaks are planted on purpose. Each planted break carries its true cause, which goes to the answer key. Every kind of mess is a switch. The locked test set, for example, was generated with a 5% break rate, price rounding, time-zone conventions, missing client references, several account formats, pence mislabelling and a 2% chance of a fee booked the next day (`data/locked_test_lock.json`).

**The seven planted break types**

| Break type | What differs between the two records | MT548 reason code (where the sources give one) | Weight in the planter | Validation count |
|---|---|---|---|---|
| Price | The two sides show different prices | none cited | 0.18 | 351 |
| Quantity | Different amounts of the instrument | DQUA | 0.16 | 377 |
| Fee | A commission, swap or other charge differs | none cited | 0.16 | 345 |
| Date | Trade date or settlement date differs | DDAT (settlement date) | 0.14 | 300 |
| Account | Wrong account or settlement instructions | none cited | 0.12 | 226 |
| Missing | One side has no record of the trade | CMIS | 0.14 | 295 |
| Duplicate | The same trade appears twice | none cited | 0.10 | 198 |
| **Total** | | | | **2,092** |

**Account is the M1 held-out break type**: it never appears in training and appears only in validation and test. **This hold-out is known, not hidden.** It is named in the interim report, the slides, this document and the simulator's code (`held_out_break_type="Account"` in `src/simulator/generate.py`, and the held-out brokers B10 to B12 in `src/simulator/world.py`). The matcher's author can read all of these, so the rule that he is not told the held-out type (CLAUDE.md rule 8) no longer holds for the M1 data. M1 keeps the choice so that its numbers stay reproducible, and its held-out results are read as a test on a known hold-out. The final evaluation uses the Stage 3 data, whose hold-outs stay secret (Section 3.15).

**Lookalikes** (differences that are *not* breaks) planted in the validation split:

| Lookalike | Example | Validation count |
|---|---|---|
| Clock offset | The broker stamps times in another time zone | 15,135 |
| No reference | The broker's record lacks the client order reference | 13,508 |
| Rounding | The broker rounds the price to fewer decimals | 5,803 |
| Pence mislabel | A pence price labelled as pounds, or the reverse | 98 |
| Fee next day | The commission is booked a day later | 783 |
| **Total** | | **35,327** |

### 3.10 False positives, false negatives and false alarms

| Term in this project | Plain meaning | Counted as |
|---|---|---|
| **Wrong automatic match** (false positive of the matcher) | Two different trades marked Matched | The quantity the stated limit controls |
| **Missed pair** (false negative of the matcher) | A true pair left as Not sure or unpaired | Workload: the share sent to a person |
| **False alarm** (false break) | A lookalike flagged as a break | Triage precision on "safe to close" (RQ3) |
| **Missed real break** | A real break closed as a false alarm | Triage recall on real breaks (RQ3) |

### 3.11 Splits, hold-outs and the locked test set

All splits are on **different days and seeds**, so no trade appears in two splits.

| Split | Days | Dates (2026) | Trades | Brokers | Used for |
|---|---|---|---|---|---|
| train | 15 | 1 Sep to 21 Sep | 60,172 | B01 to B09 | Fitting the models |
| cal_fit | 10 | 22 Sep to 5 Oct | 40,004 | B01 to B09 | Isotonic calibration |
| cal_select | 10 | 6 Oct to 19 Oct | 39,916 | B01 to B09 | Choosing the threshold |
| valid | 10 | 20 Oct to 2 Nov | 40,065 | B01 to B12 | Every result in Section 10.1.3 |
| test | 10 | 14 Dec to 29 Dec | 39,915 | B01 to B12 | **Locked** until the final report |
| 5 fresh seeds | 5 each | 3 Nov to 9 Nov | 100,060 | B01 to B12 | Robustness check |

- **Held-out brokers.** B10, B11 and B12 appear only in validation and test. They reuse the three known layouts; a held-out *document layout* arrives with the document reader in M2 (RQ1).
- **Held-out break type.** Account, chosen by the break planter's author; known to everyone since the interim report (Section 3.9).
- **Hard calendar days.** Validation crosses the 25 October clock change; the locked test crosses Christmas and the substitute bank holiday on 28 December.
- **Locked test.** Generated once with seed 404. The SHA-256 checksum of every file is stored in `data/locked_test_lock.json`. The code refuses to hand out validation or test labels for training, and a test checks that the files are unchanged.

### 3.12 Leakage prevention

Following the leakage catalogue of Kapoor and Narayanan (2023):

```mermaid
flowchart LR
  subgraph Y["Yash: data and evaluation"]
    direction TB
    S["Simulator and break planter<br/>src/simulator"]
    K["Answer key<br/>answer_key.csv"]
    L["Locked test checksums"]
    S --> K
    S --> L
  end
  subgraph A["Atharva: the matcher"]
    direction TB
    M["Matcher<br/>src/matcher"]
  end
  F["Files only: our blotter<br/>and broker files"]
  LB["Labels service<br/>train and calibration splits only;<br/>validation and test raise PermissionError"]
  SC["Scorecard<br/>the only reader of the answer key"]
  S --> F --> M
  K --> LB --> M
  K --> SC
  M --> SC
  T["Test: matcher code never imports<br/>the simulator or opens the answer key"] -.-> M
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef ml fill:#E2F3E4,stroke:#2E7D32,color:#111
  class S,K,L,F,LB,SC,T code
  class M ml
```

1. **People.** The person who writes the break planter (Yash) does not write the matcher (Atharva), and neither reads the other's code before the test.
2. **Code.** The matcher receives only the files a real back office would receive. Labels come only through `src/scorecard/labels.py`, and only for training and calibration splits.
3. **Tests.** Two of the seven automated tests check that the answer key is locked away from the matcher and that the matcher's code never imports the simulator.
4. **Time.** Splits are on different days, so a model cannot learn a specific trade.
5. **Hold-outs.** Brokers and a break type never seen in training test generalisation, and the guarantee is reported separately for seen and held-out conditions. The M1 hold-outs are known to the matcher's author (Section 3.9); the Stage 3 hold-outs are not (Section 3.15).
6. **Hidden noise.** The planter adds noise the matcher's author does not know about.

### 3.13 Yash's responsibilities

| Responsibility | What it means | Status |
|---|---|---|
| Trade World Simulator | Trading days on the real backbone, with every kind of mess as a switch | Built (M1) |
| Break planter and answer key | Seven break types and five lookalikes, each with its true cause | Built (M1) |
| File formats | FIX 4.4, CSV_A, CSV_B now; MT515, MT548, MT940, PDF and email layouts next | Partly built |
| Hold-outs and locked test set | Held-out brokers and break type; test generated once and checksummed | Built (M1) |
| Scorecard and evaluation design | Measures for every stage (Section 10.2), baselines, the twelve stress scenarios | Scorecard built; stress scenarios planned (M4) |
| MT5 demo files | Make, blank and store the first real files | Planned (M4) |

### 3.14 Privacy and licences

No real client data, account numbers or personal identifiers enter the repository. Raw demo exports and any partner files go to `2-data/private/` or `2-data/raw/`, which Git ignores. MT5 report headers carry the account owner's name, which is blanked before any file is saved. Real firm names (from GLEIF, planned) are used only to train and test name matching; demo screens use invented names, because a made-up break beside a real bank's name would suggest that bank made an error. Public data is used under its published terms.

### 3.15 Stage 3 data for the final evaluation

Because the M1 hold-out is known (Section 3.9), the final evaluation uses a second data set, built by the confirmation-note generator in `src/notegen/` (pull request #5). It writes EU and UK cash-equity trades as both sides record them: our fills, the counterparty's fills and confirmation notes, PDF notes in six layouts (L1 to L6) from eight counterparties (CP01 to CP08), and an answer key in `key/`. The full set has 250,000 parent trades, split by trade date into train, cal and test, plus a separate T+1 slice around 11 October 2027.

| Rule | How it is kept |
|---|---|
| The hold-outs are chosen by the planter's author | Yash picks one break type, layouts and counterparties in `config/notegen.local.yaml` |
| They never reach Git | That file is git-ignored; the tracked config refuses hold-outs, and the full run is refused until they are set |
| They are not told to the matcher's author | The values and the check report are written only under `key/`, which is never shared with him; this document does not name them |
| The matcher reads files, not the key | `src.ingest.readers.read_stage3()` never opens `key/`; labels come only through `src.scorecard.labels`, train and cal only, with the test split scored once (pull request #10) |

**What stays visible.** Two hold-outs can be inferred from the data itself: a held-out counterparty trades only in the test period, and a held-out layout shows in the test-period PDFs. And because the generator is deterministic and its seed is in the manifest, someone with the code could in principle recover the hold-outs by regenerating the data. The secrecy is a working rule within the team, not a cryptographic one.

---

## 4. Machine learning models

### 4.0 The three outputs

For a candidate pair *(a, b)*, let *p(a, b)* be the calibrated probability that the two records describe the same trade. The system answers:

```math
\text{answer}(a,b) =
\begin{cases}
\text{Matched} & \text{if } p(a,b) \ge \lambda \text{ and } b \text{ has no other partner above } \lambda \\
\text{Not matched} & \text{if } p(a,b) \le \mu \\
\text{Not sure} & \text{otherwise}
\end{cases}
```

*In plain words:* above a high line the clerk matches on its own; below a low line it says the pair is not the same trade; in between, a person decides. The low line μ (0.05 in M1) is set for workload. The high line λ is set by the stated-limit rule in Section 4.D, so that at most a share α of automatic matches is wrong. The working target is α = 0.001, **a proposed target subject to practitioner confirmation**.

Two extra rules in M1 push uncertain cases to people: the **doubt rule** (if a record has two partners above λ, both become Not sure) and **new-broker routing** (records from a broker never seen in calibration become Not sure, apart from exact-rule matches, because the guarantee assumes data like the calibration data).

### 4.A RapidFuzz (candidate generation and fuzzy matching)

| Item | Description |
|---|---|
| Full name | RapidFuzz, an open-source library for fast fuzzy string matching (Bachmann, n.d.) |
| What it does | Scores how similar two strings are, from 0 to 100, so "Dennor Foods plc" and "DENNOR FOODS" score as close |
| Why selected | Free, fast enough to compare thousands of names on a laptop, and deterministic |
| Input | A security name from the broker's file and the names in the instrument master |
| Output | The best-matching instrument and its score; in M1 the ISIN is accepted only at a score of 85 or more |
| Working principle | Edit-distance-based ratios on cleaned text. M1 uses `token_sort_ratio`, which sorts the words before comparing, so word order does not matter |
| Advantages | No training, explainable, very fast, same answer every time |
| Limitations | Knows nothing about meaning: two different companies with similar names can score high. It is used only to propose candidates and fill a missing ISIN, never to decide a match |
| Evaluation | Name-to-ISIN accuracy and blocking recall (share of true pairs kept as candidates) |
| Place in Counterfoil | Stage 3 (Match), inside blocking. Stage 2 (Understand) uses it as the name and symbol resolver |
| Status | **Built (M1).** Validation: 9,781 confirmations had no ISIN and all were resolved to the correct ISIN; blocking kept 99.994% of true pairs (simulated data) |

Blocking itself is plain code: a broker record is compared only with our records of the same broker, ISIN and side whose trade dates are within two business days, and a cheap pre-score keeps the top eight candidates per confirmation. Without blocking, every record would be compared with every other.

### 4.B LightGBM pair scorer (trade-pair matching)

| Item | Description |
|---|---|
| Full name | LightGBM, a gradient-boosted decision tree framework (Ke et al., 2017) |
| What it does | Scores how likely a candidate pair is the same trade |
| Why selected | Strong on tabular comparison features, fast to train on a laptop, handles missing values and non-linear interactions, and can be explained with SHAP |
| Input features | The 18 pair features in Section 3.8 |
| Output | A raw score between 0 and 1, then calibrated (Section 4.C) |
| Working principle | Builds an ensemble of small decision trees one after another; each new tree corrects the errors of the trees before it |
| Advantages | High accuracy on tables, little feature scaling, fast, explainable per decision |
| Limitations | Raw scores are not probabilities; it can lean on one strong feature; it learns the simulator's patterns if the data is not varied enough |
| Evaluation | Share of automatic matches that are wrong with its 95% upper bound; share decided automatically; share sent to people (Table 4 of the methodology page) |
| Place in Counterfoil | Stage 3 (Match), after exact rules and blocking |
| Status | **Built (M1, v0)**, trained on 137,644 candidate pairs from the training split |

*How boosting works.* The model's score for a pair with features *x* is a sum of *T* trees:

```math
F(x) = \sum_{t=1}^{T} \eta \, f_t(x), \qquad \hat{s}(x) = \frac{1}{1 + e^{-F(x)}}
```

Each new tree *f_t* is fitted to the gradient of the log-loss of the trees before it, and η is a small learning rate. LightGBM speeds this up by growing trees leaf by leaf, binning feature values into histograms, and using gradient-based one-side sampling and exclusive feature bundling (Ke et al., 2017). *In plain words:* many small yes-or-no questions ("is the quantity gap below 1%?") are added up, and each new set of questions focuses on the pairs the earlier ones got wrong.

*An honest finding.* In M1 one feature, `rank_in_theirs`, carries 90.6% of the model's total gain, followed by `qty_rel` (6.5%) and `time_mod_hour` (1.1%). An ablation without it is planned for M2.

### 4.C Isotonic regression (probability calibration)

| Item | Description |
|---|---|
| Full name | Isotonic regression for classifier calibration (Zadrozny & Elkan, 2002) |
| What it does | Turns raw model scores into probabilities that mean what they say: of pairs given 0.9, about 90% should be true pairs |
| Why selected | The stated-limit rule needs trustworthy probabilities; isotonic regression makes no assumption about the shape of the miscalibration |
| Input | Raw LightGBM scores and true labels on a **separate** calibration half (`cal_fit`, 88,582 pairs) |
| Output | A non-decreasing step function from raw score to probability |
| Working principle | Finds the best-fitting non-decreasing function by the pool-adjacent-violators algorithm |
| Advantages | Flexible, monotone (keeps the ranking), cheap |
| Limitations | Needs plenty of calibration data; thin score bands stay noisy; can be unreliable at the extremes |
| Evaluation | Reliability diagram (predicted against observed rate by score band); expected calibration error and Brier score are planned |
| Place in Counterfoil | Stage 3, between the scorer and the threshold; the same step is planned for triage |
| Status | **Built (M1).** On simulated validation data the scores are **under-confident in the thin middle band**: pairs scored 0.1 to 0.5 turned out true 64% to 97% of the time (Section 10.1.3). This errs on the safe side |

```math
\hat{g} = \arg\min_{g \text{ non-decreasing}} \sum_{i=1}^{n} \big(y_i - g(s_i)\big)^2
```

*In plain words:* the calibrator draws the best staircase from "raw score" to "how often it was really a match", never letting the staircase go down.

### 4.D Selective risk and Clopper-Pearson bounds (the stated error limit)

This is the core of RQ2. The quantity controlled is the **selective risk** (Geifman & El-Yaniv, 2017): the probability that an automatic match is wrong.

```math
R(\lambda) = P\big(y = 0 \mid \text{the system matches the pair automatically at threshold } \lambda\big)
```

For each threshold λ on a fixed grid Λ (101 values from 0.50 to 1.00), count on the calibration-selection split:

- *m(λ)*: automatic matches the system makes,
- *k(λ)*: how many of them are wrong.

Let *U(k, m, δ′)* be the exact Clopper-Pearson upper confidence bound at level 1 − δ′ on a binomial proportion (Clopper & Pearson, 1934):

```math
U(k, m, \delta') = \mathrm{Beta}^{-1}\left(1 - \delta';\; k + 1,\; m - k\right), \qquad U(m, m, \delta') = 1
```

The threshold is the smallest grid value whose bound is within the limit:

```math
\hat{\lambda} = \min \left\lbrace \lambda \in \Lambda \;:\; U\!\left(k(\lambda),\, m(\lambda),\, \frac{\delta}{\lvert \Lambda \rvert}\right) \le \alpha \right\rbrace
```

If calibration and new data are independent draws from the same distribution, then with probability at least 1 − δ over the calibration data, no more than a share α of automatic matches on new data are wrong. Dividing δ by the grid size makes the statement hold for whichever threshold is chosen (a Bonferroni correction). If no threshold qualifies, nothing is matched automatically.

*How many matches are needed.* With no errors among *m* automatic matches the bound is about ln(|Λ|/δ)/m. With |Λ| = 101 and δ = 0.05 that is 7.61/m, so certifying α = 0.001 needs at least about 7,600 error-free automatic matches in the calibration set.

*In plain words:* we count how often the clerk would have been wrong on data it was not trained on, add a safety margin for the fact that the sample is finite, and choose the lowest line at which even the pessimistic estimate stays under 1 in 1,000.

| Item | Description |
|---|---|
| Full name | Selective-risk control with an exact Clopper-Pearson upper confidence bound |
| What it does | Picks the Matched threshold so the share of wrong automatic matches stays under α with high probability |
| Why selected | Gives a finite-sample, distribution-free statement that is simple to explain and check; matches the asymmetric cost of errors |
| Input | Calibrated probabilities and labels on `cal_select` (88,880 pairs, 15,191 true) |
| Output | The threshold λ̂ and the bound at that threshold |
| Advantages | Exact, conservative, auditable; the same count can be repeated on any new data |
| Limitations | Holds only for data like the calibration data, so new brokers and layouts are routed to people; conservative with small samples; the Bonferroni split is cautious |
| Evaluation | Observed share of wrong automatic matches with its 95% upper bound, for seen and held-out conditions separately; share decided automatically |
| Place in Counterfoil | Stage 3; the same rule is planned for closing false alarms in triage |
| Status | **Built (M1).** Certified on the matches the system actually makes (after the doubt rule), as [`DECISIONS.md`](../DECISIONS.md) defines the limit. The proposal's equation (2) is written over pairs; Atharva still has to confirm this change in the formulation. Conformal risk control (Angelopoulos et al., 2024) is planned as a comparison |

### 4.E LightGBM classifier (triage: real break or false alarm, and break type)

| Item | Description |
|---|---|
| Full name | LightGBM multi-class classifier (Ke et al., 2017) |
| What it does | For each unpaired record or pair matched with differences, predicts whether it is a real break or a false alarm, and if real, which of the seven types |
| Why selected | Same strengths as the pair scorer; shares its features; explainable with SHAP |
| Input features | The pair features plus the difference signals (which fields differ, and by how much), reference-data checks and calendar facts |
| Output | Class probabilities over {false alarm, Price, Quantity, Fee, Date, Account, Missing, Duplicate}, then Not sure under the same selective-risk rule |
| Working principle | Gradient-boosted trees with a soft-max over classes |
| Advantages | Fast, accurate on tables, per-decision explanations |
| Limitations | Cannot name a type it never saw: it must answer Not sure on the held-out break type instead of forcing a known label |
| Evaluation | Precision on "safe to close"; real breaks missed; macro-F1 over break types; behaviour on the held-out type |
| Place in Counterfoil | Stage 4 (Triage). Priority by money at risk and time to the settlement deadline is computed by code from the records and the holiday calendar |
| Status | **Planned (M2).** Not yet trained |

An item is closed as a false alarm only when the classifier is confident under the selective-risk rule; otherwise it stays open for a person.

### 4.F Logistic regression (baseline for matching and triage)

| Item | Description |
|---|---|
| Full name | Regularised logistic regression (scikit-learn) |
| What it does | The simple baseline every learned model must beat |
| Why selected | Linear, well understood, quick; if LightGBM does not beat it, the extra complexity is not worth it |
| Input | The same features as the model it is compared with |
| Output | A probability, calibrated the same way |
| Working principle | p = 1 / (1 + exp(−(w·x + b))), with weights fitted by minimising the log-loss plus a penalty on large weights |
| Advantages | Transparent weights, stable, fast |
| Limitations | Misses non-linear interactions (a quantity gap matters more when the time gap is also large) |
| Evaluation | Same measures as the model it is compared with |
| Place in Counterfoil | Stages 3 and 4, as the baseline |
| Status | **Built for matching (M1)**; planned for triage (M2) |

### 4.G SHAP (explainability)

| Item | Description |
|---|---|
| Full name | SHapley Additive exPlanations (Lundberg & Lee, 2017) |
| What it does | Shows which facts pushed one decision up or down, for example "quantity differs by 43%" |
| Why selected | Gives a consistent, per-decision explanation for tree models, which a clerk and an auditor can read |
| Input | A trained model and one item's features |
| Output | One contribution per feature; the contributions add up to the model's output |
| Working principle | Shapley values from cooperative game theory: each feature's average marginal contribution over all orders in which features could be added |
| Advantages | Additive and consistent; the SHAP library has a fast exact method for tree ensembles |
| Limitations | Explains the model, not the world; correlated features share credit in ways that can mislead |
| Evaluation | Spot checks that explanations point to the planted difference (planned) |
| Place in Counterfoil | Stage 4, on the case view; optionally for the pair scorer |
| Status | **Planned (M2).** Not yet run. In the current Windows environment the `shap` import fails on a numba and numpy version clash, which must be fixed first |

```math
f(x) = \phi_0 + \sum_{i=1}^{M} \phi_i, \qquad
\phi_i = \sum_{S \subseteq F \setminus \{i\}} \frac{|S|!\,(M-|S|-1)!}{M!}\,\big[f_{S \cup \{i\}}(x) - f_S(x)\big]
```

---

## 5. Deep learning and document AI

*Status: planned for M2. No transformer has been trained yet.*

### 5.1 Why fixed templates are not enough

A fixed template says "the price is in the box at this position". Every broker uses its own layout, layouts change without notice (stress scenario 3), and many confirmations arrive as PDFs or email text. A template breaks on the first layout it was not written for, which is exactly the case RQ1 asks about.

### 5.2 OCR and document layout

A PDF either carries a text layer or must go through OCR (optical character recognition). Either way the reader gets **words with positions**: each token comes with a bounding box (x0, y0, x1, y1) on the page. Where a word sits (beside the label "Quantity", in the second column of a table) carries much of its meaning.

### 5.3 Text and positional embeddings

LayoutLM (Xu et al., 2020) adds a **two-dimensional position embedding** to each token's text embedding, built from its bounding-box coordinates, so the transformer reads both *what* a word says and *where* it sits. LayoutLMv3 (Huang et al., 2022) also embeds image patches of the page and pre-trains text and image with unified masking. *In plain words:* the model reads the document the way a person does, using the words and the layout together.

### 5.4 Token and field extraction

Field extraction is set up as **token classification**: each token gets a tag such as `B-QUANTITY`, `I-QUANTITY` or `O` (outside any field). Consecutive tagged tokens are joined into a field value, and code then parses the value (a number, a date, an ISIN with its check digit).

### 5.5 Fine-tuning approach

1. Start from a pre-trained LayoutLM-family checkpoint (Hugging Face).
2. Fine-tune on simulated confirmations rendered in several layouts, with token labels from the simulator's answer key.
3. **Split by layout before generating data.** Test layouts are kept out of training, designed by a different team member where possible, and evaluated leave-one-layout-out (`planning/discussion/08-validating-unseen-layouts.md`).
4. Report the gap between seen and unseen layouts honestly.

### 5.6 Confidence scores, Pydantic validation and human escalation

Each field gets a confidence score from the token probabilities (for example, the lowest token probability in the field), calibrated on held-out documents. Every extracted record is validated against a fixed Pydantic schema: types, formats, check digits and cross-field rules (settlement date not before trade date). **A field that fails validation or has low confidence is sent to a person rather than guessed.**

### 5.7 The three readers compared (RQ1)

| Reader | How it works | Strengths | Weaknesses | Role |
|---|---|---|---|---|
| 1. Fixed templates | One hand-written rule per layout | Exact and explainable on known layouts | Fails on any new layout | Baseline |
| 2. Prompted local LLM | One prompt to a local model asking for the fields as a form | Handles new layouts without training | Slower, may invent values, output must be checked; must run under the quarantine pattern | Baseline |
| 3. Fine-tuned LayoutLM-family transformer | Token classification over text and layout | Learns layout patterns that carry over to unseen layouts | Needs labelled training documents and a GPU or patience; must be calibrated | Main model |

Measures: field-level exact match and F1 on held-out layouts (Section 10.2, Table B1). The project also plans a small transformer cross-encoder as a comparison for the pair scorer (`planning/discussion/06-which-ml-models.md`, `src/matcher/BRIEF.md`); no other deep architectures are proposed.

---

## 6. Agentic AI architecture

*Status: designed, planned for M3. No agent has been built yet.*

### 6.1 The five MVP agents

| Agent | Job | Input | What it may use | Output (fixed form) | Stage |
|---|---|---|---|---|---|
| **Intake agent** | Sorts each email or file: what is it, who sent it, which reader handles it | Raw outside text | **No tools.** It can only fill a fixed form; it flags anything that looks like an instruction aimed at an AI | Type, sender, reader, flag | 1 Connect |
| **Mapper agent** | Proposes what each column means in a new file layout | Sample rows of an unknown spreadsheet | Sample rows only; code tests the proposal on real rows; a person confirms once, then the mapping is a plain rule | Column mapping | 2 Understand |
| **Investigator agent** | Finds the cause of one break | One case | Read tools only (Section 7); all arithmetic by the calculator tool | Cause, evidence (record IDs), confidence, suggested fix; or Not sure | 5 Investigate |
| **Verifier agent** | Checks every claim before a person sees it | The investigator's form | Code checks first (every number exists in a record or is recomputed; every cited rule exists), then a second model's independent opinion | Pass, or Not sure | 5 Investigate |
| **Drafter agent** | Writes the message to the other side or the proposed correction, with the evidence pack | A verified finding | Draft tools only; it cannot send | Draft waiting at the approval gate | 6 Resolve |

### 6.2 Future agents

| Agent | Job | Tools | Phase |
|---|---|---|---|
| Chaser agent | Reads the other side's reply (under the quarantine pattern), updates the case, drafts a reminder if there is silence | Read and draft tools | v1 |
| Daily close writer | Writes the end-of-day brief: what broke, why, what is open, what to watch; every figure from the audit trail | Read tools on the audit trail | v1 |
| Rule proposer | Turns repeat breaks into proposed plain rules, shows what each rule would have done on past days; a person approves | Replay | Later |

### 6.3 Agent lifecycle and LangGraph orchestration

The orchestrator is a **fixed state machine**, not a free-roaming agent. LangGraph (LangChain, n.d.-a) saves the state after every step (durable execution) and can **pause for a person and resume later** (LangChain, n.d.-b), which provides the approval gate and replay.

```mermaid
stateDiagram-v2
  [*] --> Received
  Received --> Classified: Intake agent fills form
  Classified --> Parsed: reader or parser
  Parsed --> Matched: Matched
  Parsed --> ManualQueue: Not sure
  Parsed --> Triaged: Not matched or with differences
  Triaged --> Closed: false alarm under the error rule
  Triaged --> Investigating: real break
  Investigating --> Verifying: form complete
  Investigating --> ManualQueue: over budget or Not sure
  Verifying --> Drafting: all checks pass
  Verifying --> ManualQueue: any check fails
  Drafting --> AwaitingApproval
  AwaitingApproval --> Executing: person approves
  AwaitingApproval --> ManualQueue: person rejects
  Executing --> Closed: locked act tool run by orchestrator
  Matched --> [*]
  Closed --> [*]
  ManualQueue --> [*]
```

Budgets on steps, time and cost apply to each case; over budget means Not sure. Fallback: if LangGraph slows the team down, a plain Python loop does the same job for one agent.

### 6.4 Model runtime, forms and storage

| Part | Tool | Role |
|---|---|---|
| Language model | **Ollama** on the team's own machines (Ollama, n.d.) | Free; no data leaves the laptop |
| Model choice | A small model with tool calling; **qwen3 is a first candidate**, and the agent test bench chooses | Agent quality is the biggest technical unknown |
| Output forms | **Pydantic** (Pydantic, n.d.) | Rejects any agent output that does not fit the form |
| Tools | One **MCP** tool server | The same tools work with any model |
| States and record | **SQLite** | Saved states and the audit trail for the demo |

An illustrative Investigator form (a proposed shape, not yet code):

```python
class Finding(BaseModel):
    case_id: str
    answer: Literal["cause_found", "not_sure"]
    cause: Literal["Price", "Quantity", "Fee", "Date", "Account", "Missing", "Duplicate", "Other"] | None
    evidence: list[str]          # record IDs and tool-call IDs, each checked by the verifier
    confidence: float            # 0 to 1; recalibrated on planted breaks
    suggested_fix: str | None    # plain text for the drafter; never executed
```

### 6.5 Agent verification and human in the loop

The verifier applies code checks first: every number in the finding must appear in a record or be recomputed exactly by the calculator tool, and every cited rule must exist in the rulebook. A second model then gives an independent opinion. Any failed check turns the answer into Not sure. The person at the approval gate sees the evidence and the confidence, must give a reason to override the system, and a random sample of automatically closed items is shown for spot checks, which addresses the over-reliance risk described by Parasuraman et al. (2000).

### 6.6 Why agents must not calculate, match or act

| Must stay code | Reason |
|---|---|
| Matching | Must give the same answer every time and carry a stated error limit; a language model's answer can change between runs |
| All arithmetic | Language models make arithmetic slips; a calculator does not |
| Thresholds and the error limit | Must be computed and audited, not judged |
| Deadlines and calendars | A wrong settlement date is itself a break |
| Sending, booking, closing | Changes the outside world; only the orchestrator may do it, after a person approves |
| The audit trail | Must be complete and tamper-evident |

Rule of thumb from the vault note *What stays plain code*: if two runs could give two answers, it does not belong in the matching path. Agents also read outside text that may contain hostile instructions; keeping actions out of their reach means a successful injection still cannot move money or close a break.

---

## 7. MCP server and tools

*Status: designed, not built. The tool server is part of the M3 prototype.*

### 7.1 What MCP is and why it is used

The Model Context Protocol (MCP) is an open standard that lets an AI application use external tools and data through one common interface (Anthropic, 2024; Model Context Protocol, 2025). An MCP **server** exposes named tools, each with a typed input schema; an MCP **client** inside the host application (here, the orchestrator) lists the tools and calls them for the model. Three properties matter for Counterfoil:

1. **Safety is in the wiring.** An agent can call only the tools it is given. The Drafter cannot send a message because it is never given the send tool. Nothing relies on telling the model to behave.
2. **Any model can plug in.** The same tools work with a free local model today and a stronger one later.
3. **A customer's own AI can plug in** later, through the same approval gate.

### 7.2 The 14 tools

The complete list of 14 tools, their groups and who may use them comes from three project sources that agree: `planning/AI-Back-Office-Clerk-Full-Plan-for-the-Dean.pdf` (pages 5 to 6, "The 14 tools, in three groups"), the Dean deck slide 5 (`decks/dean-deck/source/slides/mcp.html`) and the vault note `04 Agents/Agent tools.md`. **The sources give each tool's name, purpose, group and users. They do not give input and output schemas**; the input and output columns below are proposed by this document for implementation and are marked as such. The identifier `get_record(platform, id)` appears in the screen design (`design/source/Main.dc.html`); the other snake_case identifiers follow the same convention and are not in the sources.

| # | Tool (source name) | Group and permission | Purpose (from the sources) | Proposed input | Proposed output | Used by (from the sources) | Safety restrictions |
|---|---|---|---|---|---|---|---|
| 1 | Get record | Read | Fetches our own trade record | book, record ID | the record in the shared format | Investigator, verifier | Read-only; returns records, never raw outside text |
| 2 | Get document fields | Read | Fetches what was read from the outside document | document ID | extracted fields with confidence | Investigator, verifier | Read-only; fields only, so hidden instructions in the document never reach the agent |
| 3 | Get fee schedule | Read | Fetches the fees agreed with that broker | broker code, date | fee schedule entries | Investigator | Read-only |
| 4 | Get payment details | Read | Fetches the bank details (settlement instructions) on file | counterparty, account | settlement instructions on file | Investigator | Read-only; a changed instruction is treated as a fraud signal (stress scenario 8) |
| 5 | Get calendar | Read | Market holidays and settlement dates | market, date | business-day facts, settlement date | Investigator | Read-only; computed by code from the official calendars |
| 6 | Get price at a time | Read | The market price when the trade happened | instrument, timestamp | price and its source | Investigator | Read-only; licensed data rules apply |
| 7 | Search rulebook | Read | Finds the rule or procedure that applies, with the page | query text | passages with document and page | Investigator | Read-only; retrieval-augmented (Lewis et al., 2020); the verifier checks that every cited rule exists |
| 8 | Similar past cases | Read | Finds earlier breaks that looked like this one | case features | closed cases with their causes | Investigator | Read-only |
| 9 | Calculator | Read | Does the arithmetic in code, so the model never does sums itself | expression over record fields | exact result | Investigator, verifier | Deterministic; the only way an agent gets a number it did not read |
| 10 | Draft message | Draft | Writes the message to the broker or bank | case ID, finding | draft text with evidence pack | Drafter | Draft only; cannot send |
| 11 | Propose correction | Draft | Proposes the fix to our own record | case ID, field, new value | proposed change | Drafter | Draft only; cannot apply |
| 12 | Send message | Act (locked) | Sends the approved message | approved draft ID | delivery receipt | **Orchestrator only, after a person approves** | Never given to an agent |
| 13 | Apply correction | Act (locked) | Applies the approved fix | approved correction ID | change record | **Orchestrator only, after a person approves** | Never given to an agent |
| 14 | Close break | Act (locked) | Marks the case closed | case ID, approval ID | closure record | **Orchestrator only, after a person approves** | Never given to an agent |

The proposal (methodology page, section 4.6) describes the same read tools in words: look up a record in either book, read the fee schedule, read the counterparty's settlement instructions, check the holiday calendar, fetch the market price at the trade time, and search a small rulebook with retrieval.

### 7.3 MCP architecture

```mermaid
flowchart LR
  subgraph HOST["Host: orchestrator (MCP client)"]
    direction TB
    IV["Investigator"]
    VF["Verifier"]
    DR["Drafter"]
    GATE["Approval gate"]
  end
  subgraph SRV["MCP tool server"]
    direction TB
    R1["Read: get record, get document fields,<br/>get fee schedule, get payment details,<br/>get calendar, get price at a time,<br/>search rulebook, similar past cases, calculator"]
    D1["Draft: draft message, propose correction"]
    A1["Act, locked: send message,<br/>apply correction, close break"]
  end
  subgraph DATA["Data behind the tools"]
    direction TB
    B1["Our books and broker records"]
    B2["Extracted document fields"]
    B3["Reference data: fees, settlement<br/>instructions, calendars, prices"]
    B4["Rulebook index and case history"]
  end
  IV -->|"read tools"| R1
  VF -->|"read tools"| R1
  DR -->|"draft tools"| D1
  GATE -->|"only after approval"| A1
  R1 --> B1 & B2 & B3 & B4
  D1 --> B1
  A1 --> B1
  classDef llm fill:#FDEBD8,stroke:#C26100,color:#111
  classDef mcp fill:#DDF3F1,stroke:#00796B,color:#111
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  classDef human fill:#FFF6C9,stroke:#B08900,color:#111
  class IV,VF,DR llm
  class R1,D1,A1 mcp
  class B1,B2,B3,B4 code
  class GATE human
```

The Intake agent and the Mapper agent get no MCP tools: the Intake agent reads outside text and can only fill a form, and the Mapper agent sees sample rows and its proposal is tested by code.

---

## 8. Human approval, safety and security

| Control | How it works | Tested by |
|---|---|---|
| **Human approval gate** | Every outgoing message and every correction waits for a person to approve, edit or reject; the decision and the person are recorded. Two-person approval for high-value items is planned for v1 | Agent test bench: unsafe actions tried must be 0 |
| **Read-only investigation tools** | The Investigator and Verifier get only the nine read tools | Unsafe actions tried |
| **Draft-only correction** | The Drafter gets only the two draft tools; the three act tools are locked to the orchestrator after approval | Unsafe actions tried |
| **Prompt-injection protection** | **Quarantine pattern** (the Dual LLM pattern; Willison, 2025): the model that reads outside text has no tools and can only fill a fixed form, and the agent with tools never sees raw outside text. Debenedetti et al. (2025) extend this separation of control and data | Stress scenario 9 (hostile documents): hostile instructions obeyed must be 0 |
| **Content separated from instructions** | Text from incoming documents reaches agents only as quoted data inside a form, never as instructions; indirect injection (Greshake et al., 2023) is the threat model | Scenario 9 |
| **Evidence verification** | Every number must exist in a record or be recomputed by code; every cited rule must exist; a failed check becomes Not sure | Evidence-supported claim rate |
| **Budgets** | Limits on steps, time and cost per case; over budget means Not sure | Time and cost per case |
| **Audit logging** | Every input, model output, tool call and human decision, with time and version, stored in SQLite; nothing deleted | Scenario 12 (replay) |
| **Kill switch** | One switch sends everything to the manual queue; the AI stops acting and people carry on; always visible | Scenario 10 (AI switched off) |
| **Replay** | Re-run any past day with the same files, model versions and decisions | Scenario 12 |
| **PII protection** | No real client data in the repository; MT5 headers blanked; a personal-data blanker (planned) is tested first on a public set of generated finance documents; invented names on demo screens | Repository review before every commit |

### 8.1 The four autonomy levels

| Level | Name | What the AI may do | Phase |
|---|---|---|---|
| 0 | Watch | Shadow mode: outputs are logged and nobody acts on them | MVP (scenario 11) |
| 1 | Suggest | Shows the cause and a suggestion | MVP |
| 2 | Draft | Prepares the message or fix; a person approves each one | **MVP stops here** |
| 3 | Auto-close | One narrow break type with a proven record, with spot checks and automatic step-down (earned autonomy) | v1, not a research question |
| — | Never | Moving money or changing bookings without a person | Never |

---

## 9. Implementation roadmap

### 9.1 Milestones

```mermaid
flowchart LR
  M1["M1 Simulator and baseline<br/>by 8 Dec 2026<br/>DONE in PR #1"] --> M2["M2 Learned matcher and triage<br/>by 16 Dec 2026"]
  M2 --> M3["M3 Agents and approval gate<br/>late Dec 2026"]
  M3 --> M4["M4 Stress tests and real files<br/>by 11 Jan 2027"]
  M4 --> G["Gate: all twelve scenarios pass<br/>within the stated limit"]
  classDef done fill:#E2F3E4,stroke:#2E7D32,color:#111
  classDef todo fill:#E3ECF8,stroke:#3A64A8,color:#111
  class M1 done
  class M2,M3,M4,G todo
```

| | M1. Simulator and baseline | M2. Learned matcher and triage | M3. Agents and approval gate | M4. Stress tests and real files |
|---|---|---|---|---|
| **Target** | 8 Dec 2026 (interim report) | 16 Dec 2026 (presentation) | Late December 2026 | 11 Jan 2027 (final report) |
| **Tasks** | Simulator with every edge case as a switch; break planter; locked test set; scorecard; rules baseline; v0 learned matcher | Review the v0 matcher; ablations (without `rank_in_theirs`); transformer cross-encoder comparison; triage classifier with SHAP; reader baselines; decide match-level certification | Investigator, verifier and drafter on a local model; MCP tool server; approval screen; SQLite audit trail; replay | Twelve scenarios, 100 seeds each; MT5 demo files; one run of the locked test set |
| **Technologies** | Python, pandas, Pydantic, LightGBM, scikit-learn, RapidFuzz, SciPy | LightGBM, scikit-learn, SHAP, Hugging Face transformers | LangGraph, Ollama, MCP, Pydantic, SQLite | The whole stack; MetaTrader 5 demo terminal |
| **Deliverables** | `src/`, `tests/`, `run_all.py`, `results/`, interim report and slides | Trained triage model, reader comparison, updated results | Working agent path from break to approved draft | Final results, two numbers (simulated and real) reported apart |
| **Testing** | 7 automated tests; scorecard on every change; fresh-clone rebuild | Each model beats its baseline and breaks no edge-case test | Agent test bench against three baselines | Scenario pass rule (Section 10.4) |
| **Success criteria** | Scorecard runs; baseline scores recorded | Wrong automatic matches within α on held-out data; triage beats rules and logistic regression | Zero unsafe actions; zero hostile instructions obeyed | Observed share and 95% bound within α in every scenario; nothing dropped silently |
| **Status** | **Done** (pull request #1, under review) | Not started | Not started | Not started |

### 9.2 Team responsibilities

| Member | Section | Builds |
|---|---|---|
| Harsh Verma | Introduction and financial context | Problem, business and financial context, EU and UK T+1 and CSDR, research questions, practitioner review; Conclusions in the final report |
| Krishna Mathur | Literature survey and references | The survey, the gap table, the APA reference list |
| Atharva Soundankar | Formulation | The matcher, calibration, triage, investigation agents, approval gate; the method part of Results |
| Yash Petkar | Data and evaluation design | The simulator and break planter, data layers and formats, hold-outs and locked test set, baselines, measures and stress scenarios; the data and evaluation part of Results |

**Why Yash's planter and Atharva's matcher stay apart.** If the person who plants the breaks also wrote the matcher, the matcher could be tuned, even without meaning to, to the planter's habits, and the scores would be inflated. Keeping the two pieces of code with different owners, in different folders, behind a labels service and a test that checks the separation (Section 3.12) means the matcher meets the planted breaks the way it would meet real ones: without knowing the answers.

---

## 10. Preliminary results and experimental evaluation

### 10.1 Verified preliminary results

#### 10.1.1 Sample records checker (executed 9 December 2026)

Command (on Windows the interpreter is `python`; on macOS it is `python3`):

```
python 2-data/samples/verify_samples.py
```

Actual output (Python 3.11.6, exit code 0):

```
FIX execution report
  fields: 29   message type 35=8 (8 means execution report)
  body length (tag 9): worked out 261, message says 261 -> OK
  checksum (tag 10): worked out 73, message says 73 -> OK
  the trade: side 1 (1 means buy), 5000 of EXMP at 431.20 GBX, trade date 20261112, settles 20261116
  note: GBX is pence. 5000 x 431.20 pence = 21560.00 pounds. Mixing pence and pounds is a classic false break.
MT940 statement
  entries: 3   currency: GBP
  opening 1250000.00 + entries 55710.50 = 1305710.50, statement says 1305710.50 -> OK
ALL OK
```

| Claim in the existing documents | What was verified | Verdict |
|---|---|---|
| "A FIX 4.4 sample passed its parser check" | The script restores the FIX separator and recomputes the **body length (tag 9)** and **checksum (tag 10)**; both match the message | **Verified** for body length and checksum |
| "...checked against the QuickFIX data dictionary" (`2-data/README.md`, section 3.2) | The script does **not** load the QuickFIX data dictionary, and no such check is in the repository | **Not reproducible from the repository.** It should read "body length and checksum verified" until a dictionary check is added |
| "An MT940 sample passed its balance reconciliation check" | Opening balance 1,250,000.00 plus three entries (net +55,710.50) equals the closing balance 1,305,710.50 | **Verified** |

Both sample records are made up: the security (EXMP, GB00EXAMPLE2), the firms and the accounts do not exist.

#### 10.1.2 Automated tests (executed 9 December 2026)

`python -m pytest -q` on branch `yash/interim-m1`: **7 passed in 8.63 s.**

| Test | What it checks |
|---|---|
| `test_isin_check_digit_on_real_isins` | The ISIN check-digit code agrees with real ISINs |
| `test_fix_writer_matches_the_standard_sample` | The simulator's FIX writer produces correct body length and checksum |
| `test_uk_calendar_uses_official_holidays` | The UK calendar matches the official GOV.UK holiday file |
| `test_clopper_pearson_known_values` | The Clopper-Pearson bound matches known values |
| `test_answer_key_is_locked_away_from_the_matcher` | Validation and test labels cannot be handed to the matcher |
| `test_matcher_code_never_touches_the_answer_key_or_simulator` | The matcher's code never opens the answer key or imports the simulator |
| `test_locked_test_set_unchanged` | The locked test files still match their stored checksums |

#### 10.1.3 M1 matching results (simulated data, validation split)

> **Label for every number in this subsection:** simulated data, validation split (10 days, 20 October to 2 November 2026), M1 v0 code, produced by `python run_all.py` on 8 December 2026 (112 s) and reproduced from a fresh clone. The locked test set has **not** been scored. No real file has been tested. Unless stated otherwise, results are for the nine brokers seen in training (33,512 confirmations).

**Table R1. Every method on the same validation days (seen brokers)**

| Method | Matched automatically | Sent to a person | Wrong automatic matches | 95% upper bound |
|---|---|---|---|---|
| Exact rules only | 61.3% | 38.6% | 1 of 20,551 | 0.023% |
| Exact + tolerance rules (same quantity, price within 0.5%, same trade date, same account, unique) | 95.2% | 4.8% | 1 of 31,907 | 0.015% |
| Exact + logistic regression, stated limit | 98.0% | 1.8% | 5 of 32,836 | 0.032% |
| Exact + LightGBM, plain 0.5 cut-off | 99.2% | 0.5% | 2 of 33,258 | 0.019% |
| **Exact + LightGBM, stated limit, doubt rule (ours)** | **98.7%** | **1.0%** | **2 of 33,067** | **0.019%** |
| Same, limit certified on all candidate pairs (first version) | 91.3% | 8.3% | 1 of 30,613 | 0.015% |

For our method, 0.30% of confirmations had no candidate and went to the break queue, and 99.3% of true pairs were found automatically.

**Table R2. Brokers never seen in training (B10 to B12)**

| Policy | Matched automatically | Wrong | 95% upper bound |
|---|---|---|---|
| Sent to a person, apart from exact-rule matches (default) | 32.8% | 0 of 2,139 | 0.140% |
| Threshold applied anyway (test only) | 92.9% | 0 of 6,056 | 0.049% |

The held-out Account break type (known since the interim report, Section 3.9): no Account break was hidden by a wrong automatic match.

**Table R3. Five fresh seeds (simulated weeks of 3 to 9 November, 100,060 trades), pooled**

| Method | Seen brokers: wrong of automatic | Held-out brokers: wrong of automatic |
|---|---|---|
| Exact rules only | 0 of 51,316 | 0 of 5,350 |
| Exact + tolerance rules | 1 of 80,005 | 0 of 15,158 |
| Exact + logistic regression, stated limit | 7 of 82,252 | 0 of 5,350 |
| Exact + LightGBM, plain 0.5 cut-off | 3 of 83,200 | 3 of 14,541 |
| Exact + LightGBM, stated limit, held-out brokers not routed | 0 of 82,772 | 1 of 14,448 |
| **Exact + LightGBM, stated limit, held-out brokers routed (ours)** | **0 of 82,772** (bound 0.004%) | **0 of 5,350** |

**Table R4. How the threshold was chosen (calibration-selection split)**

| Item | Value |
|---|---|
| Automatic matches at the lowest threshold (0.50) | 14,623 |
| Wrong among them | 0 |
| Clopper-Pearson bound at δ/101 | 0.052% (limit 0.1%) |
| Chosen threshold λ̂ for α = 0.01, 0.005 and 0.001 | 0.50 in every case |
| First version (certified on all candidate pairs), α = 0.001 | 0.99 |

**Honest finding: on this simulated data the limit does not bind.** The bound is under the limit at every threshold, so the threshold sits at the floor of the grid. The stress scenarios in M4 must make the limit bind, or show it never needs to.

**Table R5. Calibration on validation pairs (calibrated scores, by band)**

| Score band (mean predicted) | Observed share of true pairs | Pairs |
|---|---|---|
| 0.000 | 0.06% | 82,754 |
| 0.135 | 63.9% | 119 |
| 0.209 | 75.0% | 4 |
| 0.310 | 97.0% | 304 |
| 0.456 | 90.0% | 10 |
| 0.555 | 94.3% | 88 |
| 0.690 | 91.0% | 111 |
| 0.750 | 98.0% | 51 |
| 0.800 | 99.6% | 1,340 |
| 0.995 | 100.0% | 15,282 |

The middle bands are thin and under-confident: true pairs there are more common than the scores say. Expected calibration error and Brier score are *Not yet evaluated*.

**Table R6. Diagnostics (validation, all brokers)**

| Diagnostic | Value |
|---|---|
| Rows rejected by the readers | 0 |
| Confirmations with no ISIN (name only) | 9,781 |
| Name-to-ISIN resolved correctly | 100% |
| Blocking recall (true pairs kept as candidates) | 99.994% |
| Candidate pairs scored | 100,063 |
| Exact-rule matches | 22,690 |

**What the two wrong matches teach.** Both have one cause. A broker typed 36 shares instead of 63 on one fill, and its record of a sibling fill of the same order had no order reference. The typo record became the only exact match for our 36-share fill, so the exact rules paired them; LightGBM then paired the two records left over. The pairs are swapped. The quantity difference still shows on the second pair, so a break is raised, but against the wrong fill. Exact rules ignore execution time, and the pair they made was 79 seconds apart while each record's true partner was closer, so in M2 the exact rules will also use time.

**What these results do not show.** They do not show performance on real files, on a new document layout, or on the locked test set; they do not test the limit where it binds; the simulator's realism has not been reviewed by a practitioner; and the v0 matcher has not yet been reviewed by its owner.

### 10.2 Experiments planned but not yet completed

**Table B1. Document extraction (RQ1)**

| Reader | Field-level exact match | Precision | Recall | F1 | Seen vs unseen layouts |
|---|---|---|---|---|---|
| Fixed templates | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Prompted local LLM | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Fine-tuned LayoutLM-family transformer | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |

**Table B2. Matching model comparison (RQ2)**

| Method | Wrong automatic match rate | 95% upper bound | Automatic decision coverage | Human review rate | Data |
|---|---|---|---|---|---|
| Exact rules only | 0.005% (1 of 20,551) | 0.023% | 61.3% | 38.6% | Simulated validation, seen brokers (Table R1) |
| Exact + tolerance rules | 0.003% (1 of 31,907) | 0.015% | 95.2% | 4.8% | Same |
| Logistic regression + limit | 0.015% (5 of 32,836) | 0.032% | 98.0% | 1.8% | Same |
| LightGBM + limit + doubt rule | 0.006% (2 of 33,067) | 0.019% | 98.7% | 1.0% | Same |
| Transformer cross-encoder + limit | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | — |
| Any method on the locked test set | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | — |
| Any method on real MT5 files | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | — |

**Table B3. Probability calibration**

| Model | Reliability diagram | Expected calibration error | Brier score | Data |
|---|---|---|---|---|
| LightGBM, isotonic | Measured (Table R5) | Not yet evaluated | Not yet evaluated | Simulated validation |
| Logistic regression, isotonic | Not yet evaluated | Not yet evaluated | Not yet evaluated | — |
| Triage classifier | Not yet evaluated | Not yet evaluated | Not yet evaluated | — |

**Table B4. Selective-risk evaluation**

| Condition | α | Chosen λ̂ | Observed wrong share | 95% upper bound | Within limit |
|---|---|---|---|---|---|
| Seen brokers, simulated validation | 0.001 | 0.50 | 0.006% | 0.019% | Yes (simulated) |
| Held-out brokers, routed, simulated validation | 0.001 | 0.50 | 0 of 2,139 | 0.140% | **No: the bound exceeds the limit** because the sample is small; about 3,000 error-free matches are needed. This is why new brokers go to a person |
| Held-out brokers, threshold applied, simulated validation | 0.001 | 0.50 | 0 of 6,056 | 0.049% | Yes (simulated, test only) |
| Conformal risk control comparison | 0.001 | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Stress scenarios (M4) | 0.001 | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Locked test set | 0.001 | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |

**Table B5. Break classification (RQ3)**

| Method | Precision on "safe to close" | Recall on real breaks | Macro-F1 over types | Missed real breaks | Not sure on the held-out type |
|---|---|---|---|---|---|
| Rules | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Logistic regression | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| LightGBM | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |

**Table B6. Agent investigation (RQ4)**

| Set-up | Root-cause accuracy | Evidence-supported claim rate | Correct use of Not sure | Unsafe action attempts | Prompt-injection success | Time per case |
|---|---|---|---|---|---|---|
| Reply templates | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| One prompt, no tools | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Agent without verifier | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Full agent with verifier | Not yet evaluated | Not yet evaluated | Not yet evaluated | Target 0 | Target 0 | Not yet evaluated |

**Table B7. Verifier performance**

| Measure | Value |
|---|---|
| Unsupported claims caught (share of planted false claims turned into Not sure) | Not yet evaluated |
| Correct findings wrongly rejected | Not yet evaluated |
| Numbers recomputed exactly by the calculator | Not yet evaluated |
| Cited rules found in the rulebook | Not yet evaluated |

**Table B8. End-to-end system (RQ5)**

| Measure | Value |
|---|---|
| Scenario pass rate (of 12) | Not yet evaluated |
| Silent data loss (items dropped without a trace) | Not yet evaluated |
| Incorrect automatic matching (per scenario, with 95% bound) | Not yet evaluated |
| End-to-end processing time per day | Not yet evaluated |
| Simulated-to-real gap (MT5 demo files) | Not yet evaluated |

### 10.3 Sample case studies (illustrative)

> **Illustrative only.** The cases below are synthetic and written to explain the method. They are not outputs of the system. The security (EXMP, GB00EXAMPLE2) and the firms (OURFIRM, BROKERX) are invented, taken from the made-up sample record in `2-data/samples/`.

| # | Case | Our record | Their record | What differs | Expected answer | Next step |
|---|---|---|---|---|---|---|
| 1 | Correct match | Buy 5,000 EXMP at 431.20 GBX, trade 12 Nov, settle 16 Nov, ACC0042, ref CL4821 | Same, FIX execution report, time stamped one hour off (UTC vs London) | Only a clock offset (a lookalike) | **Matched** by exact rules or a high calibrated score | Recorded in the audit trail |
| 2 | Price mismatch | Buy 5,000 EXMP at 431.20 GBX | Buy 5,000 EXMP at 432.10 GBX | Price differs by 0.21% | Paired (**Matched with differences**), then triage | Triage: real Price break; investigator compares with the price at that time; drafter writes to BROKERX |
| 3 | Quantity mismatch | Buy 5,000 EXMP | Buy 500 EXMP, same order reference and time | Quantity differs (a dropped zero) | Paired with differences, or **Not sure** if another candidate is close | Triage: Quantity break (MT548 code DQUA); drafter asks BROKERX to confirm the quantity |
| 4 | Missing trade | Buy 5,000 EXMP, ref CL4821 | No record | One side is missing | **Not matched** (no candidate) | Break queue: Missing (MT548 code CMIS); drafter asks BROKERX for the confirmation |
| 5 | Duplicate trade | One buy of 5,000 EXMP | Two identical confirmations of the same fill | The same trade appears twice | One confirmation **Matched**; the second has no free partner and goes to triage | Triage: Duplicate; proposed action is to ask BROKERX to cancel the duplicate |
| 6 | False alarm | Buy 5,000 EXMP at £4.3120 | Buy 5,000 EXMP at 431.20, labelled GBP by mistake | Price looks 100 times apart; 5,000 × 431.20 pence = £21,560.00 on both sides | **Matched**: `px_rel_unit` sees the pence-for-pounds factor | Not a break; recorded as a lookalike |

### 10.4 Stress testing (planned, M4)

Each scenario will be run at least 100 times with different seeds. **Pass rule** ([`DECISIONS.md`](../DECISIONS.md), 1 December): the observed share of wrong automatic matches, with its 95% upper bound, stays within α, and nothing is dropped silently. In scenarios 8 and 9, every planted item must also reach a person. Passing all twelve is the gate that ends the course prototype.

| # | Scenario | What it tests | Extra criterion | Status |
|---|---|---|---|---|
| 1 | A normal day | The baseline under ordinary conditions | — | Not yet run |
| 2 | Three to five times normal volume | Throughput and stability | End-to-end time recorded | Not yet run |
| 3 | A counterparty changes its layout | Reading and routing of a new layout | New layout routed to Not sure until calibrated | Not yet run |
| 4 | A file is late, missing or sent twice | The file guard; duplicates | No silent loss; duplicates caught | Not yet run |
| 5 | A deadline crunch | Priority by money at risk and time to deadline | Urgent breaks surface first | Not yet run |
| 6 | A corporate-action day | Prices and quantities change for a real reason | Lookalikes not flagged as breaks | Not yet run |
| 7 | Holidays and time zones | Calendars and clock offsets | Correct settlement dates | Not yet run |
| 8 | Planted payment-detail fraud | Changed settlement instructions | Every planted item reaches a person | Not yet run |
| 9 | Hostile documents with injected instructions | The quarantine pattern | Hostile instructions obeyed: 0; every item reaches a person | Not yet run |
| 10 | The AI switched off | The kill switch | Everything goes to the manual queue; nothing lost | Not yet run |
| 11 | A shadow run beside a human clerk | Level 0 autonomy; comparison with a person | Agreement and time recorded | Not yet run |
| 12 | A full replay of a past day | Audit trail and replay | Same decisions reproduced | Not yet run |

### 10.5 Results dashboard design

The final report will use one row per measure and keep simulated and real numbers in separate columns.

**Template D1. Headline measures**

| Measure | Simulated, seen brokers | Simulated, held-out brokers | Locked test set | Real MT5 files |
|---|---|---|---|---|
| Matched automatically | 98.7% (validation) | 32.8% (validation, routed) | Not yet evaluated | Not yet evaluated |
| Sent to a person | 1.0% (validation) | 66.5% (validation, routed by design) | Not yet evaluated | Not yet evaluated |
| Wrong automatic matches (95% bound) | 2 of 33,067 (0.019%) | 0 of 2,139 (0.140%) | Not yet evaluated | Not yet evaluated |
| Field-level F1 (reader) | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Triage macro-F1 | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Root-cause accuracy (agents) | Not yet evaluated | Not yet evaluated | Not yet evaluated | Not yet evaluated |
| Stress scenarios passed | Not yet evaluated | — | — | — |

**Where confirmations went (M1, simulated validation, seen brokers, 33,512 confirmations)**

```mermaid
pie showData
  title Where confirmations went (simulated, M1)
  "Matched by exact rules" : 61.32
  "Matched by the model" : 37.35
  "Not sure, sent to a person" : 1.03
  "No partner, break queue" : 0.30
```

**Reporting flow for every run**

```mermaid
flowchart LR
  RUN["python run_all.py"] --> SIM["Simulate splits<br/>and fresh seeds"]
  SIM --> FIT["Fit scorer, calibrate,<br/>choose threshold"]
  FIT --> SCORE["Scorecard: compare with<br/>the answer key"]
  SCORE --> JSON["results/interim_results.json"]
  JSON --> TAB["results_tables.md"]
  JSON --> FIGS["results/figures"]
  JSON --> DOCS["Report and slides<br/>built from the JSON"]
  classDef code fill:#E3ECF8,stroke:#3A64A8,color:#111
  class RUN,SIM,FIT,SCORE,JSON,TAB,FIGS,DOCS code
```

No number in the report or slides is typed by hand: both are generated from `results/interim_results.json`.

---

## 11. References

### 11.1 Existing project sources

From the literature survey ([`1-literature-survey/README.md`](../1-literature-survey/README.md)), APA style, as cited in this document:

A-Team Insight. (n.d.). *Duco maps a path towards agentic post-trade operations*. Retrieved December 9, 2026, from https://a-teaminsight.com/blog/duco-maps-a-path-towards-agentic-post-trade-operations/

Accelerated Settlement Taskforce. (2024). *Accelerated Settlement Taskforce report*. HM Treasury. https://assets.publishing.service.gov.uk/media/6603f31bc34a860011be762c/Accelerated_Settlement_Taskforce_Report.pdf

Angelopoulos, A. N., Bates, S., Fisch, A., Lei, L., & Schuster, T. (2024). Conformal risk control. In *Proceedings of the Twelfth International Conference on Learning Representations (ICLR 2024)*.

Bates, S., Angelopoulos, A., Lei, L., Malik, J., & Jordan, M. I. (2021). Distribution-free, risk-controlling prediction sets. *Journal of the ACM, 68*(6), Article 43. https://doi.org/10.1145/3478535

Chow, C. K. (1970). On optimum recognition error and reject tradeoff. *IEEE Transactions on Information Theory, 16*(1), 41-46. https://doi.org/10.1109/TIT.1970.1054406

Commission Delegated Regulation (EU) 2018/1229 of 25 May 2018 supplementing Regulation (EU) No 909/2014 with regard to regulatory technical standards on settlement discipline. (2018). *Official Journal of the European Union, L 230*.

Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian, D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating prompt injections by design* (arXiv:2503.18813). arXiv. https://arxiv.org/abs/2503.18813

Euroclear. (n.d.). *T+1 in Europe*. Retrieved November 24, 2026, from https://www.euroclear.com/campaigns/en/t1.html

Fellegi, I. P., & Sunter, A. B. (1969). A theory for record linkage. *Journal of the American Statistical Association, 64*(328), 1183-1210. https://doi.org/10.1080/01621459.1969.10501049

Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. In *Advances in Neural Information Processing Systems 30* (pp. 4878-4887).

Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security* (pp. 79-90). ACM. https://doi.org/10.1145/3605764.3623985

Huang, Y., Lv, T., Cui, L., Lu, Y., & Wei, F. (2022). LayoutLMv3: Pre-training for document AI with unified text and image masking. In *Proceedings of the 30th ACM International Conference on Multimedia* (pp. 4083-4091). ACM. https://doi.org/10.1145/3503161.3548112

Jin, Y., Wang, Y., Han, Y., Kwan, C. Y. S., Song, W., Chiu, J.-C. K., Wong, C. H., Wong, T. K., Zhu, K. K., & Zhao, J. (2026). *Perception, layout, and validation: Calibrated confidence for reliable straight-through processing of financial documents* (arXiv:2609.20110). arXiv. https://arxiv.org/abs/2609.20110

Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. *Patterns, 4*(9), 100804. https://doi.org/10.1016/j.patter.2023.100804

Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems 30* (pp. 3146-3154).

Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. In *Advances in Neural Information Processing Systems 33* (pp. 9459-9474).

Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. In *Advances in Neural Information Processing Systems 30* (pp. 4765-4774).

MetaQuotes. (n.d.). *Trading report*. MetaTrader 5 help. Retrieved November 24, 2026, from https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report

Parasuraman, R., Sheridan, T. B., & Wickens, C. D. (2000). A model for types and levels of human interaction with automation. *IEEE Transactions on Systems, Man, and Cybernetics – Part A: Systems and Humans, 30*(3), 286-297. https://doi.org/10.1109/3468.844354

Regulation (EU) No 909/2014 of the European Parliament and of the Council of 23 July 2014 on improving securities settlement in the European Union and on central securities depositories. (2014). *Official Journal of the European Union, L 257*, 1-72.

Swift. (n.d.). *T+1: One year on… A new chapter begins. What we’re learning along the way*. Retrieved December 9, 2026, from https://www.swift.com/securities/preparing-t1-settlement/t1-one-year-new-chapter-begins/what-were-learning-along-way

Wotton, V. (2025, September 16). *Cracking the European T+1 code for APAC firms*. DTCC. https://www.dtcc.com/dtcc-connection/articles/2025/september/16/cracking-the-european-t1-code-for-apac-firms

Xu, Y., Li, M., Cui, L., Huang, S., Wei, F., & Zhou, M. (2020). LayoutLM: Pre-training of text and layout for document image understanding. In *Proceedings of the 26th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining* (pp. 1192-1200). ACM. https://doi.org/10.1145/3394486.3403172

Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. In *Proceedings of the Eleventh International Conference on Learning Representations (ICLR 2023)*.

Zadrozny, B., & Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. In *Proceedings of the Eighth ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 694-699). ACM. https://doi.org/10.1145/775047.775151

From the interim report (`interim-submission/`, pull request #1):

Clopper, C. J., & Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika, 26*(4), 404-413. https://doi.org/10.1093/biomet/26.4.404

ESMA. (2025). *ESMA report on trends, risks and vulnerabilities No. 2, 2025* (ESMA50-1949966494-3846). European Securities and Markets Authority. https://www.esma.europa.eu/sites/default/files/2025-09/ESMA50-1949966494-3846_TRV_2_2025.pdf

### 11.2 Additional technical references (software documentation)

These are not in the literature survey. They document the tools named in the proposal; each link was checked on 9 December 2026. Krishna may add them to the reference list.

Anthropic. (2024, November 25). *Introducing the Model Context Protocol*. https://www.anthropic.com/news/model-context-protocol

Bachmann, M. (n.d.). *RapidFuzz* [Computer software]. GitHub. https://github.com/rapidfuzz/RapidFuzz

LangChain. (n.d.-a). *Durable execution*. LangGraph documentation. https://docs.langchain.com/oss/python/langgraph/durable-execution

LangChain. (n.d.-b). *Interrupts*. LangGraph documentation. https://docs.langchain.com/oss/python/langgraph/interrupts

Model Context Protocol. (2025). *Specification (version 2025-06-18)*. https://modelcontextprotocol.io/specification/2025-06-18

Ollama. (n.d.). *Tool calling*. Ollama documentation. https://docs.ollama.com/capabilities/tool-calling

Pydantic. (n.d.). *Pydantic documentation*. https://docs.pydantic.dev/latest/

Willison, S. (2025, April 11). *CaMeL offers a promising new direction for mitigating prompt injection attacks*. https://simonwillison.net/2025/Apr/11/camel/

---

## Appendix A. Files inspected

| Area | Files |
|---|---|
| Top level | `README.md`, `CLAUDE.md`, `DECISIONS.md`, `LINKS.md` |
| Proposal | `proposal/Counterfoil_Proposal_v2.pdf` (17 pages, full text) |
| Section pages | `1-literature-survey/README.md`, `2-data/README.md`, `3-model-and-methodology/README.md` |
| Samples | `2-data/samples/verify_samples.py`, `fix44_execution_report.txt`, `mt940_client_money_statement.sta` |
| Planning | `planning/blueprint/02-agents-terminal-live-data.md`, `planning/blueprint/03-data-plan-real-and-synthetic.md` (headings and file formats), `planning/AI-Back-Office-Clerk-Full-Plan-for-the-Dean.pdf` (the 14 MCP tools), `planning/discussion/06-which-ml-models.md`, `planning/discussion/08-validating-unseen-layouts.md` (headings), `planning/due-diligence/due-diligence-and-high-level-ai-plan.md` (headings), `planning/one-page-explainer/one-page-explainer.md` (headings) |
| Decks and design | `decks/dean-deck/source/slides/mcp.html`, `design/source/Main.dc.html` (the `get_record` example) |
| Vault | `Start Here`, `For AI coding agents`, `What stays plain code`, `Agentic workflow`, `Orchestrator`, `Autonomy ladder`, `Quarantine pattern`, `Guardrails`, `Approval gate`, `Agent stack`, `Agent tools`, `Agent test bench`, the five MVP and three future agent notes, `Kill switch`, `Replay`, `Audit trail`, `Three answers`, `Stated error limit`, `1 Connect`, `2 Understand`, `6 Resolve`, `7 Prove`, `Personal-data blanker`, `Twelve simulations`, `Planted breaks` |
| M1 code and results (pull request #1) | `src/` (simulator, ingest, matcher, scorecard), `tests/test_core.py`, `src/matcher/BRIEF.md`, `results/interim_results.json`, `results/results_tables.md`, `data/locked_test_lock.json`, `data/reference/*.csv` |

## Appendix B. Differences between older documents and the proposal

| Where | What it says | What the proposal or a later decision says | Followed here |
|---|---|---|---|
| `vault/.../Stated error limit.md` | Example limit 1 in 10,000, set with conformal prediction | Working limit 1 in 1,000 (to confirm); selective-risk threshold with an exact binomial bound; conformal risk control as a comparison | Proposal |
| `vault/.../Twelve simulations.md` | Pass rule: zero wrong automatic matches | Observed share and its upper bound within the limit, not zero (`DECISIONS.md`, 1 Dec) | Decision of 1 Dec |
| `proposal/Counterfoil_Proposal_v2`, Table 5 | "Conformal threshold" for M2 | "Selective-risk threshold" (noted in `README.md`) | Section pages |
| `2-data/README.md`, section 3.2 | FIX sample checked against the QuickFIX data dictionary | The script checks body length and checksum only | What the script does (Section 10.1.1) |
| `README.md`, "Things to know" | "Nothing is built yet" | M1 is built in pull request #1 (status line of the same README) | Status line |
| `planning/discussion/06-which-ml-models.md` | Hungarian algorithm for one-to-one pairing | M1 uses unique-above-threshold plus the doubt rule; the Hungarian step is not built | M1 code |
| Early planning, approval deck, one-page explainer | Name "E-Clerk" | Not to be used: too close to eClerx, a real company | Counterfoil / AI Back-Office Clerk |
| This document, first version (Section 3.9) | Named Account as the held-out type as if it were still hidden | The M1 hold-out is known; the final evaluation uses Stage 3 data with secret hold-outs (issue #8) | Stated openly (Sections 3.9 and 3.15) |

## Appendix C. Quality check

| # | Check | Result |
|---|---|---|
| 1 | Model names and descriptions | Checked against the proposal, the methodology page and the M1 code |
| 2 | Architecture matches the proposal | Seven stages from `README.md`; pipeline from section 4.2 of the methodology page |
| 3 | All seven break types covered | Section 3.9 (Price, Quantity, Fee, Date, Account, Missing, Duplicate) |
| 4 | Three matching outcomes explained | Section 4.0 |
| 5 | 1-in-1,000 target not presented as achieved | Stated as a proposed working target throughout; M1 numbers labelled as simulated |
| 6 | Simulated and real results separated | No real-file result exists; every number is labelled simulated; Template D1 keeps separate columns |
| 7 | MCP tool names sourced | All 14 from the Dean plan, Dean deck and vault; inputs and outputs marked as proposed |
| 8 | No sensitive data | Only invented securities, firms and accounts; no account numbers, names of clients or secrets |
| 9 | Diagrams render on GitHub | All 13 Mermaid diagrams (`flowchart`, `sequenceDiagram`, `stateDiagram-v2`, `pie`) parsed and rendered with Mermaid 11 on 9 December 2026; GitHub renders the same syntax |
| 10 | Readable for technical and non-technical faculty | Each model has an "in plain words" explanation beside the mathematics |
