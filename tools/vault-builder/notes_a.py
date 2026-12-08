# Vault notes, part A: root, problem, customers, product.
# Each entry: (folder, title, tags, body). Bodies use [[wikilinks]] by note title.

NOTES = []


def N(folder, title, tags, body):
    NOTES.append((folder, title, tags, body.strip() + "\n"))


# ---------------------------------------------------------------- root
N("", "Start Here", ["hub"], """
This vault is the mind graph of our project: an AI clerk for the trading back office. Every note is one idea. The links between notes make the graph.

## Read in this order
1. [[Problem]]: what is broken today
2. [[Customers]]: who we build for first
3. [[Product]]: the seven functions and the four layers
4. [[Agentic workflow]]: where AI agents do the work
5. [[Models]]: the smaller AI models behind the agents
6. [[Data]], [[Data plan]] and [[Live data]]: what the system learns from, where that comes from, and what it watches
7. [[Terminal UI]] and [[Website]]: what people see
8. [[Business]]: how we are different and how we earn
9. [[Roadmap]]: phases, gates and open decisions

## Two drawn maps
- [[Project map.canvas|Project map]]: the whole project as a mind map
- [[Agent workflow.canvas|Agent workflow]]: the path of one break through the agents

## Tags
- #mvp: needed for the investor demo with design partners
- #v1: needed before charging customers broadly
- #later: after the first paying customers
- #parked: agreed to do later, not started

New here? Read [[How to use this vault]]. Longer write-ups live in the [[Blueprint doc]] and the [[Design file]].
""")

N("", "How to use this vault", [], """
## See the graph
1. Open this folder in Obsidian: **Open folder as vault**.
2. Press **Cmd+G** (Mac) or **Ctrl+G** (Windows) to open the graph view.
3. Each colour is one folder: red is the problem, orange customers, yellow product, green agents, teal models, blue data, purple interface, pink business, grey roadmap.
4. Click any dot to open its note. Drag dots to rearrange. Scroll to zoom.

## See the drawn maps
Open the **Canvas** folder in the left panel. Start with [[Project map.canvas|Project map]].

## Find things
- Click a tag such as #mvp to list every note with that tag.
- Press **Cmd+O** and type a few letters to jump to a note.

## Change things
Every note is a plain text file. Edit freely. To link to another note, type two square brackets and pick the note.

## For the team (later)
Keep this folder inside the shared code repository, so all four of us see the same notes. See [[Team plan]].

## For AI coding tools
Point the tool at [[For AI coding agents]] before it writes any code.

Back to [[Start Here]].
""")

N("", "For AI coding agents", [], """
Rules for any AI coding tool (for example Claude Code) that reads this vault before writing code.

1. Read [[Start Here]], then the hub note for your task.
2. Build only what is tagged #mvp, unless a person says otherwise.
3. [[What stays plain code]] is binding. Never replace matching or arithmetic with a language model.
4. Every action that changes anything outside the system goes through the [[Approval gate]].
5. When a note and the code disagree, stop and ask a person. Do not guess.
6. Do not invent customers, numbers or test results. Test numbers come only from the [[Agent test bench]] and the [[Twelve simulations]].
7. Use the same words as these notes for the same things: break, case, not sure, approval gate.
8. Real firm names never appear on a demo screen ([[Real backbone]]). Scores on simulated data and scores on real files are reported separately ([[Train on simulated, test on real]]).
""")

# ---------------------------------------------------------------- 01 Problem
P = "01 Problem"

N(P, "Problem", ["problem", "hub"], """
After a trade is done, clerks must check that every record of it agrees. Much of this is still done by hand, in spreadsheets and email. That is slow, and mistakes cost money.

- The work: [[Trade lifecycle]], then [[Reconciliation]], then fixing each [[Break]]
- Why it hurts: [[Manual work today]], [[Why errors are expensive]], [[Settlement fail]]
- Why now: [[T+1 deadline]]
- Who lives with it: [[The clerk]]
- What we build to fix it: [[Product]]

Back to [[Start Here]].
""")

N(P, "Trade lifecycle", ["problem"], """
The steps a trade goes through after the deal is agreed.

1. **Capture**: the trade is booked in our system.
2. **Confirm**: both sides agree the details.
3. **Settle**: cash and the asset change hands.
4. **Reconcile**: our records are checked against the other side, the bank and the trading platform.

A difference found at any step is a [[Break]]. Our product works on steps 2 to 4.

Related: [[Reconciliation]], [[Settlement fail]], [[Problem]].
""")

N(P, "Reconciliation", ["problem"], """
Checking that two or more records of the same thing agree. Examples: our trade list against the broker's confirmation, or platform balances against the bank statement.

- It is done every day. In the UK, firms that hold client money must check it every business day (FCA rule CASS 7.16).
- The usual way: export two files, line them up in Excel, hunt for differences.
- Our [[3 Match]] function does this step, and [[Three answers]] is how it reports.

Related: [[Break]], [[Manual work today]].
""")

N(P, "Break", ["problem"], """
A break is a difference between two records that should agree. Each break must be explained and fixed.

- The kinds of break: [[Break types]]
- Many breaks are false alarms caused by timing. The [[False-break filter]] handles those.
- Real breaks go to the [[Break queue]], and then to the [[Investigator agent]].

Related: [[Reconciliation]], [[Settlement fail]].
""")

N(P, "Break types", ["problem"], """
The seven kinds of break the system names. The [[Break classifier]] picks one.

- **Price**: the two sides show different prices
- **Quantity**: different amounts
- **Fee**: a commission, swap or charge differs
- **Date**: the trade date or settlement date differs
- **Account**: wrong account or payment details
- **Missing**: one side has no record
- **Duplicate**: the same record appears twice

Our back-office contact should review this list before we build ([[Open decisions]]).

The industry's own labels are in [[Reason codes]].

Related: [[Break]], [[Planted breaks]].
""")

N(P, "Settlement fail", ["problem"], """
A trade that does not settle on the agreed date, often because of an unfixed [[Break]].

- In the EU, fails are fined under the CSDR rules: about 70 million euros a month in 2023 (ECB T2S data, from our earlier research).
- The [[T+1 deadline]] leaves much less time to fix problems.
- The [[Fail forecaster]] predicts fails before they happen (#v1, securities pack).

Related: [[Why errors are expensive]].
""")

N(P, "Manual work today", ["problem"], """
How the job is done in most small firms now.

- Files exported from several systems and compared in Excel
- Emails to the other side to ask about each difference
- Knowledge kept in one senior person's head
- No record of why a break was closed

In one survey of payment firms, 84% said they still rely heavily on manual work and spreadsheets for reconciliation (AutoRek survey, see [[Sources]]).

What arrives each day, and in which format: [[What back offices use]].

This is the gap described in [[Differentiation]]. The person doing this work is [[The clerk]].
""")

N(P, "T+1 deadline", ["problem"], """
From 11 October 2027 the EU and the UK settle trades one day after the trade, not two.

- This removes over 80% of the time firms have to fix errors (The TRADE).
- Surveys show smaller firms are the least ready.
- Honest timing: the date is under a year away. We will most likely reach [[Small buy-side firms]] after it, not before.

Related: [[Settlement fail]], [[Readiness scan]], [[Roadmap]].
""")

N(P, "The clerk", ["problem"], """
The person we build for: an operations analyst in a team of 3 to 20 people.

- Starts the day with a pile of files and emails.
- Is judged on two things: nothing missed, and deadlines met.
- Does not want a robot that guesses. Wants one that does the boring part and says [[Three answers|not sure]] when it is not sure.
- Sees the product through the [[Terminal UI]].

Related: [[Manual work today]], [[Approval gate]].
""")

N(P, "Why errors are expensive", ["problem"], """
A wrong match is worse than no match, because nobody looks at it again.

- **Money**: fines for late settlement ([[Settlement fail]]), interest and trading losses
- **Rules**: client-money checks must be right every day ([[Reconciliation]])
- **Trust**: after one silent error the team stops trusting the tool

This is why the product is built on [[No silent errors]] and a [[Stated error limit]].
""")

# ---------------------------------------------------------------- 02 Customers
C = "02 Customers"

N(C, "Customers", ["customers", "hub"], """
Who we sell to, in order. All of this is a guess until the [[Customer interviews]] confirm it.

1. [[FX and CFD brokers]]: recommended first
2. [[Small buy-side firms]]: second
3. [[Outsourcers and training]]: third
4. [[Later markets]]

The first real users are [[Design partners]]. One engine serves all of them through packs: the [[Broker pack]] and the [[Securities pack]].

Back to [[Start Here]].
""")

N(C, "FX and CFD brokers", ["customers"], """
Option A, recommended first.

- **Pain**: they reconcile trades against the trading platform and the liquidity provider, deposits and withdrawals against payment providers and banks, and partner commissions. Much of it ends up in spreadsheets.
- **Why now**: retail FX and CFD activity is at a record, with 7.4 million active accounts in Q1 2026 (Finance Magnates).
- **Reach**: warm contacts in Dubai. To confirm.
- **Who else sells here**: Aurum Solutions, broker back-office suites, spreadsheets ([[Competitors]]).
- **Risks**: smaller contracts. The pain is unverified until we interview. Sell only to regulated brokers.
- 85.2% of brokers use a MetaTrader platform, so one connector covers most of them ([[1 Connect]]).
- Our contact's firm runs MT5, so MT5 is the first platform we read ([[Data decisions]]).

Built as the [[Broker pack]]. Test first with [[Customer interviews]].
""")

N(C, "Small buy-side firms", ["customers"], """
Option B: small and mid-size asset managers, wealth managers and brokers in the EU and UK.

- **Pain**: allocations and confirmations still handled by hand
- **Why now**: the [[T+1 deadline]]
- **Reach**: cold. No contacts, and long security reviews
- **Who else sells here**: DTCC CTM, Xceptor, Taskize, Sellara ([[Competitors]])
- **Risk**: we arrive late and they choose known vendors

Built as the [[Securities pack]], which is also the course prototype.
""")

N(C, "Outsourcers and training", ["customers"], """
Option C: firms that do back-office work for others, and schools that train analysts.

- They hire and train operations analysts in bulk.
- Our [[Trade World Simulator]] could train analysts, and the product could make each one faster.
- **Risk**: they build it themselves, and they buy slowly.

The best-known outsourcer is eClerx ([[Competitors]]).
""")

N(C, "Later markets", ["customers", "later"], """
Markets to look at only after the first paying customers: digital-asset firms, proprietary trading firms and payment firms. Same engine, new packs.

See [[Phase 4 Network and scale]] and [[Customers]].
""")

N(C, "Customer interviews", ["customers"], """
The cheapest test we can run. It decides what the startup builds.

- Hold 10 to 15 interviews with operations or finance heads at brokers.
- Ask: which reconciliation do you do every day? In what tool? How long does it take? What goes wrong? What would you pay to fix it?
- Ask for anonymised sample files. Start smaller, with the [[Header-rows ask]].
- **Go**: at least 3 firms say they would pilot and will share sample files. That is [[Gate B]].
- **No-go**: switch segment before writing segment-specific code.

Runs in [[Phase 1 Discover the customer]]. Also the place to test [[Pricing]].
""")

N(C, "Design partners", ["customers"], """
Two or three real firms that run the MVP on their own data before anyone pays.

- The product runs in [[Shadow mode]] beside their current process.
- We measure the match rate, hours saved and every miss ([[Proof numbers]]).
- Their results are what investors want to see ([[MVP for a VC]]).

Found through [[Customer interviews]]. Their files reach us one step at a time ([[Partner data ladder]]). Used in [[Phase 2 MVP with design partners]].
""")

# ---------------------------------------------------------------- 03 Product
R = "03 Product"

N(R, "Product", ["product", "hub"], """
Seven functions do the clerk's work in order. Four layers sit under all of them.

**Functions**: [[1 Connect]] > [[2 Understand]] > [[3 Match]] > [[4 Triage]] > [[5 Investigate]] > [[6 Resolve]] > [[7 Prove]]

**Layers**: [[Trust layer]], [[Predict and prevent]], [[Learn layer]], [[SaaS platform]]

**Rules that never bend**: [[No silent errors]], [[Three answers]], [[Approval gate]]

**Packs**: the [[Securities pack]] (course prototype) and the [[Broker pack]] (startup MVP), on one engine

What each tag means: [[Feature tags]]. Which parts are agents: [[Agentic workflow]].

Back to [[Start Here]].
""")

N(R, "1 Connect", ["product", "mvp"], """
Get the data in.

- #mvp Shared inbox reader: customers forward emails to one address
- #mvp File upload and secure folder (CSV, Excel, PDF)
- #mvp Duplicate and late-file guard
- #mvp for brokers: trading-platform connector. MT5 comes first ([[Data decisions]]), then MT4 and cTrader
- #v1 Bank and payment feeds
- #later Market messages (SWIFT, ISO 20022, FIX)

Agent here: [[Intake agent]]. Live side: [[Customer flows]], [[Feed health]].

Next: [[2 Understand]]. Up: [[Product]].
""")

N(R, "2 Understand", ["product", "mvp"], """
Turn mess into clean records.

- #mvp The [[Document reader]] pulls fields from PDFs and emails, with a confidence score for each field
- #mvp The auto-mapper works out which column means what ([[Mapper agent]])
- #mvp Name and symbol resolver: XAUUSD.m, GOLD and XAU/USD are one instrument
- #mvp Unit, time-zone and currency normaliser, all in plain code ([[Known traps]])
- #v1 Version handling for amended and cancelled documents
- #later Reading documents in other languages

Next: [[3 Match]]. Up: [[Product]].
""")

N(R, "3 Match", ["product", "mvp"], """
Pair the records. No agent here, by design ([[What stays plain code]]).

- #mvp Exact rules match the obvious pairs
- #mvp The [[Pair scorer]] scores the rest
- #mvp [[Three answers]]: matched, not matched, or not sure
- #mvp Tolerances and calendars for each customer
- #mvp One order against several fills
- #v1 Netted matching, three-way reconciliation, and cash, position and fee reconciliation

Shown in the [[Match funnel]] and the [[Live blotter]].

Next: [[4 Triage]]. Up: [[Product]].
""")

N(R, "4 Triage", ["product", "mvp"], """
Decide what deserves attention.

- #mvp The [[False-break filter]] separates noise from real problems
- #mvp The [[Break classifier]] names the type ([[Break types]])
- #mvp Ranking by money at risk and time left
- #v1 Pattern grouping: 40 breaks with one cause become one case
- #v1 Deadline clocks and alerts ([[Deadline strip]])

Feeds the [[Break queue]].

Next: [[5 Investigate]]. Up: [[Product]].
""")

N(R, "5 Investigate", ["product", "mvp"], """
Find the cause. This is where the main agent works.

- #mvp The [[Investigator agent]] looks up records, fees, payment details and calendars, and does the arithmetic in code
- #mvp The [[Evidence pack]]: both records, the source document, and the difference highlighted
- #mvp The [[Verifier agent]] checks every claim before a person sees it
- #v1 Rulebook search, similar past cases, and questions in plain English ([[Command bar]])

Shown in the [[Case view]] with the [[Agent trace]].

Next: [[6 Resolve]]. Up: [[Product]].
""")

N(R, "6 Resolve", ["product", "mvp"], """
Fix it, with a person in charge.

- #mvp The [[Drafter agent]] writes the email to the other side. A person sends it.
- #mvp Proposed corrections. A person approves ([[Approval gate]]).
- #v1 Two-person approval for high-value items
- #v1 The [[Chaser agent]] reads replies and follows up
- #v1 Magic link: the other side confirms or corrects a field on a secure page ([[Big ideas]])
- #later Rule proposals ([[Rule proposer]])

Next: [[7 Prove]]. Up: [[Product]].
""")

N(R, "7 Prove", ["product", "mvp"], """
Show it was done right.

- #mvp [[Audit trail]]: every input, model output, tool call and human decision is saved
- #mvp [[Replay]]: re-run any past day exactly as the system saw it
- #mvp Accuracy report: auto-match rate, wrong-match rate against the [[Stated error limit]], and the share sent to people
- #v1 Regulator packs, model cards and drift alarms
- #v1 The [[Daily close writer]] sends the end-of-day brief

Shown in the [[Trust panel]] and the [[Replay scrubber]].

Up: [[Product]].
""")

N(R, "Trust layer", ["product"], """
The layer where we try to be different.

- [[Stated error limit]]: we say how often we may be wrong, and we measure it
- [[Earned autonomy]]: the AI earns the right to act, one break type at a time
- [[Approval gate]]: a person approves every action
- [[Audit trail]] and [[Replay]]
- [[Kill switch]] and [[Shadow mode]]

Honest note: approval checks and audit trails are standard, and rivals have them too. The parts that are ours to prove are the error limit and earned autonomy ([[Differentiation]]).

Up: [[Product]].
""")

N(R, "Predict and prevent", ["product"], """
Catch problems before they become breaks.

- [[Anomaly watch]]: an extra zero, an off-market price, a duplicate booking (#mvp rules, #v1 model)
- Payment-detail and fraud watch: changed bank details, especially by email shortly before a payment (#mvp basic rule, #v1 full)
- [[Fail forecaster]] (#v1, securities pack)

All three run inside the [[Sentinel]] and use [[Live data]].

Up: [[Product]].
""")

N(R, "Learn layer", ["product"], """
The system gets better from daily use.

- [[Active learning]]: the least-sure cases go to people first (#v1)
- Corrections from people retrain the models
- [[Rule proposer]]: repeat breaks become proposed rules (#later)
- Shared patterns across customers: the break-pattern network (#later, see [[Big ideas]])

Up: [[Product]].
""")

N(R, "SaaS platform", ["product", "v1"], """
What turns a working engine into a product firms can buy.

- #v1 Customer separation, each with its own encryption key
- #v1 Sign-in and four roles: analyst, approver, admin and read-only auditor
- #mvp Onboarding with us on a call, #v1 self-serve ([[Onboarding flow]])
- #mvp [[Kill switch]] and [[Shadow mode]]
- #v1 Monitoring, public API, billing, security proof and legal basics
- #later Agent access: a tool server so a customer's own AI agents use our functions through the same [[Approval gate]]

Costs: [[Running costs]]. Prices: [[Pricing]]. Up: [[Product]].
""")

N(R, "Three answers", ["product", "mvp"], """
Every match gets one of three answers: **Matched**, **Not matched**, or **Not sure**.

- Not sure always goes to a person.
- The system is allowed to refuse. It is never allowed to guess.
- Two thresholds on the calibrated score decide the answer ([[Calibration]]).
- The size of the not-sure pile is shown openly in the [[Match funnel]].

This is how [[No silent errors]] works in practice.
""")

N(R, "No silent errors", ["product"], """
Our main promise. Zero errors is impossible, so we do not promise that. We promise that the system never hides a doubt.

- If it is not sure, it says so ([[Three answers]]).
- If it acts, a person approved it ([[Approval gate]]).
- If it was wrong, we can see exactly why ([[Audit trail]], [[Replay]]).
- How often it may be wrong is written down ([[Stated error limit]]).

Tested by the [[Twelve simulations]]. Part of the [[Trust layer]].
""")

N(R, "Earned autonomy", ["product", "v1"], """
The AI starts in suggest-only mode. It earns more freedom one narrow break type at a time.

- After a measured run of correct calls on one type, the customer may switch on auto-close for that type.
- It comes with a [[Stated error limit]], random spot-checks, and automatic switch-off if accuracy drifts.
- The steps are the [[Autonomy ladder]].
- Progress is shown in the [[Trust panel]].

One of our real differences ([[Differentiation]]). Part of the [[Trust layer]].
""")

N(R, "Stated error limit", ["product"], """
A number we publish: the highest rate of wrong automatic matches we accept. For example 1 in 10,000 (an example, not a measured figure).

- Set with [[Conformal prediction]] on held-out data
- Checked every day against real outcomes
- If the measured rate goes above the limit, the [[Kill switch]] for that part trips
- The same method is already published for document reading ([[OCBC paper]])

Part of the [[Trust layer]].
""")

N(R, "Kill switch", ["product", "mvp"], """
One switch sends everything to the manual queue. The AI stops acting, and people carry on.

- Tested in the [[Twelve simulations]] (the "AI switched off" run)
- Always visible in the [[Terminal UI]]

Part of the [[Trust layer]].
""")

N(R, "Shadow mode", ["product", "mvp"], """
The product runs beside the current process and changes nothing. We compare its answers with what the clerks did.

- Every new model also runs in shadow before it goes live.
- This is level 0 of the [[Autonomy ladder]].
- It is how [[Design partners]] start.

Part of the [[Trust layer]].
""")

N(R, "Audit trail", ["product", "mvp"], """
A complete record: every input, model output, tool call and human decision, with the time and the version. Nothing is deleted.

It makes [[Replay]] possible and is the base of [[7 Prove]]. Part of the [[Trust layer]].
""")

N(R, "Replay", ["product", "mvp"], """
Re-run any past day exactly as the system saw it then: the same files, the same model versions, the same decisions.

Used to answer an auditor, to test a new rule on old days before switching it on, and in the demo.

See the [[Replay scrubber]] and the [[Audit trail]]. Function: [[7 Prove]].
""")

N(R, "Securities pack", ["product"], """
Settings and connectors for cash equities and FX at EU and UK firms. This is the course prototype, built on simulated trades from the [[Trade World Simulator]] with a [[Real backbone]].

Customer: [[Small buy-side firms]]. Built in [[Phase 0 Prove the engine]]. Sister pack: [[Broker pack]].
""")

N(R, "Broker pack", ["product"], """
Settings and connectors for [[FX and CFD brokers]]: the trading-platform connector, liquidity-provider statements, payment-provider reports and partner commissions.

This would be the startup MVP on real partner data. It is real extra work, so we build it only if the [[Customer interviews]] say yes.

One piece moved into Phase 0 on 24 November 2026: reading the [[MT5 history report]] ([[Data decisions]]).

Built in [[Phase 2 MVP with design partners]]. Sister pack: [[Securities pack]].
""")

N(R, "Feature tags", ["product"], """
- #mvp: needed for the investor demo with design partners. Built in Phase 2, and most of the engine is already built in Phase 0.
- #v1: needed before charging customers broadly. Phase 3.
- #later: after the first paying customers. Phase 4.
- #parked: agreed to do later, not started.

See the [[Roadmap]] and the [[Product]] hub.
""")
