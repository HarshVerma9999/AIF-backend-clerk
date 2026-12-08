# Vault notes, part C: interface, business, roadmap, sources.
from notes_a import N

# ---------------------------------------------------------------- 07 Interface
I = "07 Interface"

N(I, "Terminal UI", ["interface", "hub"], """
What the clerk sees: one dense, dark, keyboard-first screen that updates live. It is in the spirit of a trading terminal, but built for the back office.

- Top: the [[Command bar]] and the [[Deadline strip]]
- Centre: the [[Live blotter]], the [[Break queue]] and the [[Match funnel]]
- Side: the [[Agent trace]], the [[Trust panel]] and [[Feed health]]
- Drill-down: the [[Case view]] with the [[Evidence pack]]
- Time travel: the [[Replay scrubber]]
- First run: the [[Onboarding flow]] and the [[Readiness scan]]
- Outside the app: the [[Website]]

How it should feel: [[Design principles]]. How it is built: [[UI stack]]. What it shows: [[Live data]]. Drawn in the [[Design file]].

Back to [[Start Here]].
""")

N(I, "Command bar", ["interface", "mvp"], """
Type instead of click. Short commands and plain questions go in one box.

- `breaks` opens the break queue. `breaks eur over 1m` filters it.
- `case 4821` opens a case. `why 4821` shows the cause.
- `replay 12 nov` replays a day.
- Or ask: "show fee breaks with provider X this week".

The commands are plain words of our own. We do not copy any other terminal's command language.

#mvp for commands, #v1 for plain questions. Up: [[Terminal UI]].
""")

N(I, "Deadline strip", ["interface"], """
A row of countdown clocks under the top bar: the time left to each of today's deadlines. The nearest deadline is shown inverted (light on dark), so it stands out without using a status colour.

Data from [[Clocks and cut-offs]]. A basic clock is #mvp, the full strip is #v1. Up: [[Terminal UI]].
""")

N(I, "Live blotter", ["interface", "mvp"], """
The stream of records as they arrive: time, source, instrument, side, amount, price, account, and a status chip (matched, not sure, break, waiting). New rows flash once.

Fed by [[Customer flows]] through the [[Event stream]]. Up: [[Terminal UI]].
""")

N(I, "Break queue", ["interface", "mvp"], """
The to-do list, ranked by money at risk and time left.

Each row shows the type, the counterparty, the amount, a countdown, and what the AI has done so far (investigating, cause found, needs a person). False alarms are folded away by the [[False-break filter]].

Opens the [[Case view]]. Filled by [[4 Triage]]. Up: [[Terminal UI]].
""")

N(I, "Match funnel", ["interface", "mvp"], """
Today in five numbers: received, matched by rules, matched by model, not sure, breaks.

The not-sure pile is shown on purpose ([[Three answers]]). Up: [[Terminal UI]].
""")

N(I, "Case view", ["interface", "mvp"], """
One break, and everything about it, on one screen.

- Left: the two records side by side, with the differences highlighted ([[Evidence pack]])
- Middle: the source document, with the fields the reader found
- Right: the [[Agent trace]], the cause, the cited rule and the drafted message
- Bottom: approve, edit or reject ([[Approval gate]])

It works like a code review for the books: a proposed change, a diff, and a reviewer. Up: [[Terminal UI]].
""")

N(I, "Evidence pack", ["interface", "mvp"], """
The proof for one break, in one place: both records, the source document, the difference, the fee schedule or rule used, and the arithmetic.

It is attached to every drafted message and saved in the [[Audit trail]]. Shown in the [[Case view]].
""")

N(I, "Agent trace", ["interface", "mvp"], """
A live list of what the agents are doing, step by step: opened the case, looked up the fee schedule, computed the difference, found the cause, prepared the draft.

Each step can be clicked to see its evidence. Nothing the AI does is hidden.

Comes from the [[Investigator agent]] through the [[Event stream]]. Up: [[Terminal UI]].
""")

N(I, "Trust panel", ["interface"], """
The scoreboard of honesty.

- Wrong automatic matches found today, against the [[Stated error limit]]
- For each break type: its level on the [[Autonomy ladder]], and its progress toward the next level
- Model health and the [[Kill switch]]

#mvp for accuracy, #v1 for autonomy. Up: [[Terminal UI]].
""")

N(I, "Feed health", ["interface", "mvp"], """
One light for each data source: arrived on time, late, or missing. A late bank file is often the real cause of fifty "breaks".

From the [[Sentinel]]. Up: [[Terminal UI]].
""")

N(I, "Replay scrubber", ["interface", "mvp"], """
A timeline you can drag to any past moment, to watch the day unfold again with the agents' decisions as they happened.

The screen form of [[Replay]]. Up: [[Terminal UI]].
""")

N(I, "Readiness scan", ["interface", "v1"], """
Upload last month's files. The product replays them under harder conditions (one-day settlement, triple volume, a provider outage) and returns a score, and shows where breaks would pile up.

A weak moat, but our best sales tool. Offered free on the [[Website]]. It reuses the [[Trade World Simulator]]. Up: [[Terminal UI]].
""")

N(I, "Onboarding flow", ["interface"], """
The one-day start: connect an inbox, upload two files, confirm the column mapping ([[Mapper agent]]), and see a first reconciliation the same day.

This is a target, not yet proven. #mvp with us on a call, #v1 self-serve. Up: [[Terminal UI]].
""")

N(I, "Website", ["interface"], """
The public site. It has one job: get an operations head to try the scan or the live demo.

- Top: the promise in one line ("The clerk that never guesses"), and one trade shown with its three possible answers
- The problem in their words ([[Manual work today]])
- How it works, in three steps
- The trust section: [[Three answers]], [[Earned autonomy]] and [[Replay]]
- A live demo on simulated data, in the browser, with no sign-up
- The free [[Readiness scan]]
- Honest proof: test-bench results, clearly marked as simulated until [[Design partners]] report

No invented customer logos, quotes or numbers. Drawn in the [[Design file]]. Up: [[Terminal UI]].
""")

N(I, "Design principles", ["interface"], """
- Dense but calm: lots of data, no decoration
- Colour only means status: blue is fine, amber is not sure or needs attention, red is broken, grey is waiting
- Colour never carries meaning alone: every status also has a word or an icon
- A dotted tear line divides the work from the proof, like the stub of a cheque
- Keyboard first ([[Command bar]])
- Our own look: in the spirit of a live terminal, not a copy of anyone's product
- Show doubt: not sure is a first-class state
- Show the work: every AI claim links to its evidence ([[Agent trace]])
- Money and time decide the order of everything
- The [[Kill switch]] is always one click away

Up: [[Terminal UI]].
""")

N(I, "UI stack", ["interface"], """
Free building blocks for a live terminal screen.

- Next.js and React for the app
- A WebSocket from FastAPI for the [[Event stream]]
- A fast data grid for the blotter: FINOS Perspective, built at J.P. Morgan for streaming data, or AG Grid
- TradingView Lightweight Charts for small price charts (free and open source, and it needs a credit line)
- A dockable panel layout, so users arrange their own screen (#v1)

Server side: [[Agent stack]]. Up: [[Terminal UI]].
""")

# ---------------------------------------------------------------- 08 Business
B = "08 Business"

N(B, "Business", ["business", "hub"], """
How this becomes a company, told plainly.

- Are we different? [[Differentiation]] against [[Competitors]]
- How we earn: [[Pricing]]. What it costs: [[Running costs]]
- What investors need: [[MVP for a VC]], [[Proof numbers]], [[Investor questions]]
- Bold bets: [[Big ideas]] and [[New ideas]]
- Still open: [[Product name]]

Back to [[Start Here]].
""")

N(B, "Differentiation", ["business"], """
Feature by feature we are not different: everything we planned is already sold by someone. Our real differences are four.

1. **Who we serve**: small firms the big vendors skip ([[Customers]])
2. **[[Earned autonomy]] with published numbers**: trust you can measure
3. **One-day start**: a target, not yet proven ([[Onboarding flow]])
4. **Break-pattern network**: later, once we have many customers ([[Big ideas]])

The error-limit method itself is already published for document reading ([[OCBC paper]]). What is ours to prove is using it on trade matching, with our numbers in the open.

Stop claiming these as unique: "AI reads any document", "an AI agent investigates breaks", "we predict fails", "a human stays in the loop". Others say the same ([[Competitors]]).

Up: [[Business]].
""")

N(B, "Competitors", ["business"], """
Who already sells what.

- Reading confirmations: Xceptor
- Matching and reconciliation: Duco, SmartStream, DTCC CTM
- AI agents for breaks: SmartStream, Duco, Broadridge OpsGPT
- Predicting fails: Broadridge, Clearstream, AccessFintech
- Chasing counterparties: Taskize
- Broker reconciliation: Aurum Solutions
- New AI startups: Sellara, FopsAI, Five Bells, Nomerra
- People doing the work for you: eClerx and other outsourcers

Their weak spot is the long tail of small firms ([[Differentiation]]). Links are in the [[Blueprint doc]]. Up: [[Business]].
""")

N(B, "Pricing", ["business"], """
Three models to test in interviews. We do not know the right price yet.

- Subscription by volume band
- Usage: a price for each matched record or document
- Outcome: a price for each break resolved

First to test: a monthly base plus a fee for each resolved break. Anchor the price on time saved.

Asked in [[Customer interviews]]. Up: [[Business]].
""")

N(B, "Running costs", ["business"], """
The AI is the cheap part. Security proof and people's time are the real costs.

- Course prototype: 0 dollars (free local models and open-source tools)
- Hosted AI, if ever used: about 0.001 to 0.02 dollars for each investigation (an estimate that must be measured)
- Hosting at MVP scale: tens to low hundreds of dollars a month (rough)
- Security report (SOC 2 Type 1): 15,000 to 40,000 dollars, the first big bill
- Market data: 0 dollars if we follow [[Bring your own data]]

By phase: see the [[Roadmap]]. Up: [[Business]].
""")

N(B, "MVP for a VC", ["business", "mvp"], """
One painful reconciliation, done end to end on a real firm's data, with numbers that prove it.

- One workflow for one segment, chosen after the [[Customer interviews]]
- Inbox and upload, reader, mapper, matching with [[Three answers]], triage, a basic [[Investigator agent]], drafted messages, the [[Approval gate]], the [[Audit trail]], [[Replay]] and the accuracy report
- Run in [[Shadow mode]] with [[Design partners]]
- Not in the MVP: the fail forecaster, network features, single sign-on, billing, any automatic action

Simulated data alone will not raise money. The evidence is the [[Proof numbers]]. Ready at [[Gate C]]. Up: [[Business]].
""")

N(B, "Proof numbers", ["business"], """
What to measure with [[Design partners]].

- Design partners running it: 2 to 3
- Wrong automatic matches on real data: 0, within the [[Stated error limit]]
- Time from sign-up to first reconciliation: under one day
- Partners who say they would pay: at least 2, with a signed letter of intent
- Auto-match rate, hours saved a week, cost to serve one customer: to measure
- Simulated scores and real scores, reported separately ([[Train on simulated, test on real]])

Used in the [[MVP for a VC]]. Up: [[Business]].
""")

N(B, "Investor questions", ["business"], """
The hard ones, with today's honest answers.

- **Why won't the big vendors crush you?** They sell to the largest firms, and we sell to firms they skip. They could still move down-market.
- **What is the moat?** None yet. The plan: an earned-autonomy track record, counterparties joining through links, and break-pattern data.
- **How big is the market?** Unknown today. We count it bottom-up after the interviews.
- **Is the AI safe?** It never acts alone, it states its error limit, and any day can be replayed.

See the [[MVP for a VC]] and [[Differentiation]]. Up: [[Business]].
""")

N(B, "Big ideas", ["business"], """
The fifteen bold bets from the blueprint, in rank order.

1. [[Earned autonomy]]
2. Counterparty magic link
3. [[Readiness scan]]
4. Open benchmark
5. Break-pattern network
6. Pay per result, refund our mistakes
7. Counterparty scorecards
8. Agent firewall
9. Dispute pack
10. Fix the cause, not the break ([[Rule proposer]])
11. Operations memory
12. Clerk flight simulator
13. Multilingual desk
14. Approve from chat
15. Practice-data product

Rejected: AI that books or pays on its own, blockchain settlement, training our own large language model, and anything front-office.

Newer ideas: [[New ideas]]. The full table is in the [[Blueprint doc]]. Up: [[Business]].
""")

N(B, "New ideas", ["business"], """
Ideas from the terminal, agents and live-data brainstorm.

1. **Glass-box agents**: every agent step visible and clickable ([[Agent trace]]) #mvp
2. **Review like code**: each fix is a proposed change with a diff and a reviewer ([[Case view]]) #mvp
3. **Try it in the browser**: a live demo on simulated data on the [[Website]], with no sign-up #mvp
4. **Rule backtest**: any new rule is replayed on past days before it goes live ([[Replay]]) #v1
5. **Fire drills**: plant a fake outage or fraud and score the team and the AI ([[Trade World Simulator]]) #v1
6. **Daily close brief** ([[Daily close writer]]) #v1
7. **Public trust page**: our measured error rate, published like a status page ([[Stated error limit]]) #v1
8. **Second opinion**: two different models must agree before any auto-close ([[Autonomy ladder]]) #v1
9. **Explain mode**: plain-English notes on each break type for new analysts ([[Break types]]) #v1
10. **Counterparty weather**: which providers are late today, across all customers, anonymised ([[Feed health]]) #later

From the data round: [[Data plan]], [[Named incident tests]] and the [[Real or fake check]].

Older ideas: [[Big ideas]]. Up: [[Business]].
""")

N(B, "Product name", ["business", "decision"], """
An open decision. "E-Clerk" is too close to eClerx, a large outsourcer.

The design file uses a working name, **Counterfoil**: the part of a cheque or receipt that is kept as proof. It fits a product whose promise is that every match leaves a record.

A quick web search found no obvious clash. That is not a trademark check. Pick three candidates and check trademarks and web domains ([[Open decisions]]).

Up: [[Business]].
""")

# ---------------------------------------------------------------- 09 Roadmap
O = "09 Roadmap"

N(O, "Roadmap", ["roadmap", "hub"], """
Five phases. A phase ends when its gate is passed, not on a date.

- [[Phase 0 Prove the engine]] and [[Phase 1 Discover the customer]] start now, side by side. They end at [[Gate A]] and [[Gate B]].
- [[Phase 2 MVP with design partners]] ends at [[Gate C]].
- [[Phase 3 SaaS v1]] ends at [[Gate D]].
- [[Phase 4 Network and scale]]

Also: [[Open decisions]]. Parked for later: the [[Team plan]] and the [[Three-slide deck]].

The one outside date is the [[T+1 deadline]]. Tags are explained in [[Feature tags]].

Back to [[Start Here]].
""")

N(O, "Phase 0 Prove the engine", ["roadmap"], """
The course prototype, on real public facts, simulated trades and MT5 demo files ([[Data plan]]): simulator, reader, matcher, triage, agents, approval screen and test bench.

Cost: 0 dollars. It builds the [[Securities pack]] and most of the #mvp engine.

Ends at [[Gate A]]. Runs beside [[Phase 1 Discover the customer]]. Up: [[Roadmap]].
""")

N(O, "Phase 1 Discover the customer", ["roadmap"], """
[[Customer interviews]]: 10 to 15 conversations with operations heads. Collect anonymised sample files. Pick one segment and the one reconciliation it hates most. Start with the [[Header-rows ask]] and climb the [[Partner data ladder]].

Cost: time only. Ends at [[Gate B]]. Up: [[Roadmap]].
""")

N(O, "Phase 2 MVP with design partners", ["roadmap"], """
Build the pack for that one workflow (the [[Broker pack]], if the interviews confirm it) and run it in [[Shadow mode]] beside the partners' current process.

Measure the match rate, the hours saved and every miss ([[Proof numbers]]). Cost: hosting only.

Ends at [[Gate C]]. Up: [[Roadmap]].
""")

N(O, "Phase 3 SaaS v1", ["roadmap"], """
Paying customers. Build everything tagged #v1: the [[SaaS platform]], roles, billing, the security report, magic links and [[Earned autonomy]].

The free [[Readiness scan]] is the way in. Approach accelerators and angel investors. The first big bill is the security report ([[Running costs]]).

Ends at [[Gate D]]. Up: [[Roadmap]].
""")

N(O, "Phase 4 Network and scale", ["roadmap", "later"], """
Everything tagged #later: the break-pattern network, counterparty scorecards, the agent firewall and more packs ([[Later markets]]).

Add the small buy-side pack (EU and UK T+1 is live from 11 October 2027, see [[T+1 deadline]]). Raise a seed round.

Up: [[Roadmap]].
""")

N(O, "Gate A", ["roadmap"], """
All [[Twelve simulations]] pass with zero wrong automatic matches, and the course signs off.

Ends [[Phase 0 Prove the engine]]. Up: [[Roadmap]].
""")

N(O, "Gate B", ["roadmap"], """
At least 3 firms agree to pilot and share sample data. If not, switch segment.

Ends [[Phase 1 Discover the customer]]. Gates A and B together open [[Phase 2 MVP with design partners]]. Up: [[Roadmap]].
""")

N(O, "Gate C", ["roadmap"], """
On real data: zero wrong automatic matches, measured hours saved, and 2 firms ready to pay.

This is the point where the [[MVP for a VC]] is ready to show investors. Ends [[Phase 2 MVP with design partners]]. Up: [[Roadmap]].
""")

N(O, "Gate D", ["roadmap"], """
The first paying customers renew, and the security audit is passed.

Ends [[Phase 3 SaaS v1]]. Up: [[Roadmap]].
""")

N(O, "Open decisions", ["roadmap", "decision"], """
Decisions waiting for the team.

- [ ] Rename the product ([[Product name]])
- [ ] Who continues beyond the course: hours, roles, and a simple written founders' agreement
- [ ] Check the school's policy on who owns work built for a course
- [ ] Confirm the course scope stays the [[Securities pack]], now with MT5 demo files as a real test
- [ ] First segment to interview. Default: regulated [[FX and CFD brokers]]
- [ ] List 15 people to interview and book the first five ([[Customer interviews]])
- [ ] Ask the back-office contact to review [[Break types]] before the build
- [ ] Model policy for the MVP: local only, or an optional hosted model ([[Local LLM]])
- [ ] Adopt the agent design in [[Agentic workflow]] for the course build?
- [ ] Adopt the terminal look in [[Terminal UI]] for the course demo?
- [ ] Will our contact share header rows? ([[Header-rows ask]])
- [ ] Who writes the break planter, and who writes the matcher? ([[Train on simulated, test on real]])

## Decided on 24 November 2026
- Platform: MetaTrader 5 comes first
- Order of work: shares stay the main course story, and MT5 demo files are the first real test

Details are in [[Data decisions]].

Up: [[Roadmap]].
""")

N(O, "Team plan", ["roadmap", "parked"], """
Parked on 24 November 2026, to do after the brainstorm.

A work plan for the group of four: Yash, Harsh, Krishna and Atharva. Nothing is assigned yet.

When we write it, plan by milestones, not by weeks ([[Roadmap]]). The hubs of this vault are natural work areas: [[Product]], [[Agentic workflow]], [[Models]], [[Data]] and [[Terminal UI]].

One rule is already set: the person who writes the break planter is not the person who writes the matcher ([[Train on simulated, test on real]]).
""")

N(O, "Three-slide deck", ["roadmap", "parked"], """
Parked on 24 November 2026, to do after all the discussion.

1. The problem, and the exact gap ([[Problem]], [[Differentiation]])
2. The solution, and what it does that is not on the market today ([[Product]], [[Trust layer]], [[Agentic workflow]])
3. Future enhancements ([[Big ideas]], [[New ideas]], [[Roadmap]])
""")

# ---------------------------------------------------------------- 10 Sources
S = "10 Sources"

N(S, "Sources", ["sources"], """
Where the facts in this vault come from. The full list for the market research is at the end of the [[Blueprint doc]].

## Problem and market
- [FCA Handbook, CASS 7.16: daily client-money reconciliation](https://handbook.fca.org.uk/handbook/CASS/7/16.html)
- [The TRADE: T+1 removes most of the time to fix errors](https://www.thetradenews.com/?p=102629)
- [PwC: EU T+1, from roadmap to execution](https://blogs.pwc.de/en/regulatory/article/253440/eu-t1-from-roadmap-to-execution/)
- [Treasury Today: AutoRek reconciliation survey](https://treasurytoday.com/?p=95464)
- [Finance Magnates: 7.4 million active retail FX and CFD accounts](https://www.financemagnates.com/forex/analysis/74-million-active-accounts-retail-fxcfd-client-base-hits-new-high-in-q1-2026/)
- [FX News Group: platforms brokers use](https://fxnewsgroup.com/forex-news/platforms/what-platforms-are-brokers-using-in-2025)

## Live data
- [Koyfin: what a Bloomberg Terminal costs](https://www.koyfin.com/blog/bloomberg-terminal-cost/)
- [Frankfurter: free exchange-rate API](https://frankfurter.dev/)
- [Binance: market-data-only addresses, no key needed](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only)
- [GLEIF: free API for legal entity identifiers](https://www.gleif.org/en/lei-data/gleif-api)
- [Twelve Data: plans and what the free plan allows](https://twelvedata.com/pricing-business)

## Agents
- [LangGraph: interrupts, for pausing until a person approves](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph: durable execution, for saving every step](https://docs.langchain.com/oss/python/langgraph/durable-execution)
- [Ollama: tool calling with local models](https://docs.ollama.com/capabilities/tool-calling)
- [Simon Willison on the Dual LLM pattern and CaMeL](https://simonwillison.net/2025/Apr/11/camel/)
- [Google DeepMind: Defeating Prompt Injections by Design (CaMeL)](https://arxiv.org/abs/2503.18813)

## Screen
- [FINOS Perspective: streaming data grid](https://github.com/finos/perspective)
- [TradingView Lightweight Charts](https://www.tradingview.com/lightweight-charts/)

## Data plan
- [MetaTrader 5 help: the history report](https://www.metatrader5.com/en/terminal/help/trading_advanced/history_report)
- [MetaTrader 5 help: open an account](https://www.metatrader5.com/en/terminal/help/startworking/acc_open)
- [FXSUPPORT: how brokers set up MT5](https://fxsupport.net/en/mt5-server-configuration/)
- [ISO 15022: MT548 reason codes](https://www.iso20022.org/15022/uhb/mt548-12-field-24b.htm)
- [QuickFIX: the FIX dictionaries](https://github.com/quickfix/quickfix)
- [mt940: open-source reader with sample statements](https://github.com/WoLpH/mt940)
- [ESMA risk report No. 2, 2025: settlement fails](https://www.esma.europa.eu/sites/default/files/2025-09/ESMA50-1949966494-3846_TRV_2_2025.pdf)
- [SEC: fails-to-deliver data](https://www.sec.gov/data/foiadocsfailsdatahtm)
- [GLEIF: LEI data terms of use](https://www.gleif.org/en/meta/lei-data-terms-of-use)
- [OpenFIGI API](https://www.openfigi.com/api/documentation)
- [GOV.UK bank holidays API](https://api.gov.uk/gds/bank-holidays/)
- [FATURA](https://arxiv.org/abs/2311.11856) and [DocILE](https://arxiv.org/pdf/2302.05658.pdf)
- [Gretel finance documents](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual)
- [Enron email dataset](https://www.cs.cmu.edu/~enron/)
- [OCBC paper on calibrated confidence](https://arxiv.org/abs/2609.20110)
- [Financial IT: the AutoRek 2025 study](https://financialit.net/news/data/four-five-firms-are-breaking-point-reconciliation-data-volumes-new-study-finds)
- [Japan Times on Mizuho](https://www.japantimes.co.jp/news/2005/12/23/business/fsa-gives-mizuho-securities-improvement-order-for-error), [Korea JoongAng Daily on Samsung Securities](https://www.koreajoongangdaily.com/business/samsung-securities-ordered-to-pay-19-billion-won-over-2018-ghost-stock-error/12820504) and [Thomson Reuters on Citibank](https://legal.thomsonreuters.com/blog/erroneous-payment-clauses/)

The full list, with what was opened and what was not, is in the data tab of the [[Blueprint doc]].

## This vault
- [JSON Canvas: the open format of the drawn maps](https://jsoncanvas.org/spec/1.0/)
- [Obsidian CLI: lets AI tools read and write a vault](https://obsidian.md/cli)

Back to [[Start Here]].
""")

N(S, "Blueprint doc", ["sources"], """
The long write-up: where we are different, every feature with its tag, pricing and costs, the MVP for a VC, the phases, and all sources. A second tab covers agents, the terminal and live data. A third tab covers the data plan.

- [Open the blueprint](https://claude.ai/artifact/SuwMykseWZCouGQVsDxSMv)
- [Open the data plan tab](https://claude.ai/artifact/SuwMykseWZCouGQVsDxSMv#900c831e-9ca4)

Back to [[Start Here]]. See also [[Sources]] and [[Data plan]].
""")

N(S, "Design file", ["sources"], """
Four drawn screens: the live terminal, the case view, the trust and replay view, and the website. Press Play on a screen to see it run on simulated data.

[Open the design file]({{DESIGN_URL}})

The working name on the screens is a placeholder ([[Product name]]). All figures on the screens are made up for illustration.

Back to [[Start Here]]. See also [[Terminal UI]] and [[Website]].
""")
